import logging
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

logger = logging.getLogger(__name__)

# Настройка логирования в файл для max_messenger
def setup_max_messenger_logging(storage_dir: Path | None = None):
    """Настраивает логирование в файл для max_messenger."""
    if storage_dir is None:
        # Пытаемся найти корень проекта
        current_file = Path(__file__)
        project_root = current_file.parent.parent
        logs_dir = project_root / "logs"
    else:
        logs_dir = storage_dir.parent / "logs"
    
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "max_messenger.log"
    
    # Проверяем, не добавлен ли уже FileHandler
    max_logger = logging.getLogger(__name__)
    has_file_handler = any(isinstance(h, logging.FileHandler) and h.baseFilename == str(log_file.resolve()) 
                          for h in max_logger.handlers)
    
    if not has_file_handler:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        file_handler.setFormatter(formatter)
        max_logger.addHandler(file_handler)
        max_logger.setLevel(logging.DEBUG)


class MaxMessengerChecker:
    def __init__(self, storage_dir: Path, playwright_instance=None):
        # Настраиваем логирование в файл
        setup_max_messenger_logging(storage_dir)
        
        self.storage_dir = storage_dir
        self.session_file = storage_dir / "max_session.json"
        self.playwright = playwright_instance
        self.owns_playwright = playwright_instance is None  # Мы владеем playwright только если создали его сами
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None
        self.ws_messages: list[dict[str, Any]] = []  # Хранилище WebSocket сообщений

    def __enter__(self):
        if self.playwright is None:
            self.playwright = sync_playwright().start()
            self.owns_playwright = True
        
        launch_args = [
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled",
            "--disable-infobars",
            "--disable-extensions",
            "--window-size=1920,1080",
        ]
        
        self.browser = self.playwright.chromium.launch(
            headless=False,
            args=launch_args,
            chromium_sandbox=False,
        )

        context_options: dict[str, Any] = {
            "viewport": {"width": 1920, "height": 1080},
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "locale": "ru-RU",
            "timezone_id": "Europe/Moscow",
        }

        if self.session_file.exists():
            try:
                file_size = self.session_file.stat().st_size
                if file_size < 100:
                    logger.warning(f"Файл сессии Max слишком маленький ({file_size} байт), удаляем")
                    self.session_file.unlink()
                else:
                    import json
                    with open(self.session_file, 'r', encoding='utf-8') as f:
                        session_data = json.load(f)
                        if session_data.get('cookies'):
                            logger.info(f"Загрузка сессии Max из {self.session_file} ({file_size} байт)")
                            context_options["storage_state"] = str(self.session_file)
            except Exception as e:
                logger.warning(f"Ошибка при проверке сессии Max: {e}")

        self.context = self.browser.new_context(**context_options)
        self.page = self.context.new_page()
        
        # Обход детектирования автоматизации
        self.page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['ru-RU', 'ru', 'en-US', 'en'] });
            window.chrome = { runtime: {} };
        """)
        
        # Настраиваем перехват WebSocket сообщений через CDP
        self._setup_websocket_interception()
        
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        # Закрываем playwright только если мы его создали
        if self.playwright and self.owns_playwright:
            self.playwright.stop()

    def ensure_authenticated(self) -> bool:
        """Проверяет авторизацию в Max."""
        if not self.page:
            return False

        try:
            logger.info("Max: переход на https://web.max.ru/...")
            self.page.goto("https://web.max.ru/", timeout=60000, wait_until="domcontentloaded")
            
            # Ждем, пока страница отрендерится - ищем body или любой контент
            try:
                self.page.wait_for_selector("body", timeout=10000, state="attached")
                logger.debug("Max: body найден, страница загружается")
            except Exception as e:
                logger.warning(f"Max: body не найден: {e}")
            
            try:
                self.page.wait_for_load_state("networkidle", timeout=30000)
            except:
                logger.debug("Max: networkidle не сработал, продолжаем")
            
            # Даем время на загрузку и рендеринг JavaScript
            try:
                self.page.wait_for_timeout(5000)
            except Exception as e:
                logger.error(f"Max: ошибка при ожидании загрузки: {e}")
                return False
            
            if not self.page or self.page.is_closed():
                logger.error("Max: страница закрыта после загрузки")
                return False
            
            # Проверяем, что страница действительно загрузилась
            try:
                current_url = self.page.url
                logger.debug(f"Max: текущий URL: {current_url}")
                
                # Пытаемся получить title страницы для проверки, что она отрендерилась
                try:
                    title = self.page.title()
                    logger.debug(f"Max: заголовок страницы: {title[:50] if title else 'нет'}")
                except:
                    logger.debug("Max: не удалось получить заголовок страницы")
            except Exception as e:
                logger.error(f"Max: ошибка при проверке URL: {e}")
                return False

            # Проверяем, авторизованы ли мы - ищем список чатов слева
            try:
                is_authenticated = self.page.evaluate("""
                    () => {
                        // Ищем признаки авторизации в Max
                        const chatList = document.querySelector('[class*="ChatList"], [class*="chat-list"], [class*="dialogs"]');
                        const leftColumn = document.querySelector('[class*="LeftColumn"], [class*="left-column"]');
                        const searchInput = document.querySelector('input[placeholder*="Поиск"], input[placeholder*="Search"]');
                        // Проверяем что НЕТ формы входа
                        const loginForm = document.querySelector('[class*="auth"], [class*="login"], button[class*="primary"]');
                        
                        // Авторизованы если есть чаты/поиск И нет формы входа
                        const hasChats = !!(chatList || leftColumn || searchInput);
                        const hasLogin = !!loginForm;
                        
                        return hasChats && !hasLogin;
                    }
                """)
            except Exception as e:
                logger.error(f"Max: ошибка при проверке авторизации: {e}")
                return False
            
            if is_authenticated:
                logger.info("Max: авторизация подтверждена!")
                self._save_session()
                return True

            # Не авторизованы - ждем авторизации от пользователя
            logger.warning("=" * 50)
            logger.warning("Max: ТРЕБУЕТСЯ АВТОРИЗАЦИЯ")
            logger.warning("Войдите в Max в открывшемся браузере")
            logger.warning("Ожидание до 5 минут...")
            logger.warning("=" * 50)
            
            # Ждем авторизации (до 5 минут = 60 попыток по 5 секунд)
            for attempt in range(60):
                # Проверяем, что страница еще открыта
                if not self.page or self.page.is_closed():
                    logger.error("Max: страница закрыта во время ожидания авторизации")
                    return False
                
                try:
                    self.page.wait_for_timeout(5000)
                except Exception as e:
                    logger.error(f"Max: ошибка при ожидании (попытка {attempt}): {e}")
                    return False
                
                if attempt % 6 == 0:  # Каждые 30 секунд
                    logger.info(f"Max: ожидание авторизации... ({attempt * 5} сек)")
                
                # Проверяем, что страница еще открыта перед evaluate
                if not self.page or self.page.is_closed():
                    logger.error("Max: страница закрыта перед проверкой авторизации")
                    return False
                
                try:
                    is_auth_now = self.page.evaluate("""
                        () => {
                            const chatList = document.querySelector('[class*="ChatList"], [class*="chat-list"], [class*="dialogs"]');
                            const leftColumn = document.querySelector('[class*="LeftColumn"], [class*="left-column"]');
                            const searchInput = document.querySelector('input[placeholder*="Поиск"], input[placeholder*="Search"]');
                            return !!(chatList || leftColumn || searchInput);
                        }
                    """)
                except Exception as e:
                    logger.debug(f"Max: ошибка при проверке авторизации (попытка {attempt}): {e}")
                    continue  # Продолжаем попытки
                
                if is_auth_now:
                    logger.info("Max: авторизация успешна!")
                    self._save_session()
                    return True
            
            logger.error("Max: таймаут ожидания авторизации (5 минут)")
            return False
            
        except Exception as e:
            logger.error(f"Max: ошибка при авторизации: {e}")
            return False

    def _setup_websocket_interception(self):
        """Настраивает перехват WebSocket сообщений через CDP."""
        try:
            if not self.page:
                return
            # Используем CDP для перехвата WebSocket
            cdp_session = self.page.context.new_cdp_session(self.page)
            
            # Включаем Network domain
            cdp_session.send("Network.enable")
            
            # Обработчик входящих WebSocket сообщений
            def handle_ws_received(params: dict[str, Any]):
                try:
                    response = params.get("response", {})
                    payload = response.get("payloadData", "")
                    if payload:
                        self.ws_messages.append({
                            "type": "received",
                            "payload": payload,
                            "timestamp": params.get("timestamp", 0),
                        })
                        # Логируем полное сообщение (для больших сообщений показываем первые 500 символов в DEBUG)
                        if len(payload) > 1000:
                            logger.debug(f"Max: WebSocket получено ({len(payload)} байт): {payload[:500]}... (обрезано, полное сообщение сохранено)")
                        else:
                            logger.debug(f"Max: WebSocket получено ({len(payload)} байт): {payload}")
                except Exception as e:
                    logger.debug(f"Max: ошибка при обработке входящего WebSocket: {e}")
            
            # Обработчик исходящих WebSocket сообщений
            def handle_ws_sent(params: dict[str, Any]):
                try:
                    response = params.get("response", {})
                    payload = response.get("payloadData", "")
                    if payload:
                        self.ws_messages.append({
                            "type": "sent",
                            "payload": payload,
                            "timestamp": params.get("timestamp", 0),
                        })
                        # Логируем полное сообщение (для больших сообщений показываем первые 500 символов в DEBUG)
                        if len(payload) > 1000:
                            logger.debug(f"Max: WebSocket отправлено ({len(payload)} байт): {payload[:500]}... (обрезано, полное сообщение сохранено)")
                        else:
                            logger.debug(f"Max: WebSocket отправлено ({len(payload)} байт): {payload}")
                except Exception as e:
                    logger.debug(f"Max: ошибка при обработке исходящего WebSocket: {e}")
            
            # Подписываемся на события
            cdp_session.on("Network.webSocketFrameReceived", handle_ws_received)
            cdp_session.on("Network.webSocketFrameSent", handle_ws_sent)
            
            logger.debug("Max: перехват WebSocket сообщений настроен через CDP")
        except Exception as e:
            logger.warning(f"Max: не удалось настроить перехват WebSocket: {e}")
            # Продолжаем работу без перехвата WebSocket

    def _contact_matches_phone(self, contact: dict, phone_clean: str) -> bool:
        """Проверяет, соответствует ли контакт номеру телефона."""
        import json
        if not isinstance(contact, dict):
            return False
        
        # Ищем номер телефона в различных полях контакта
        phone_fields = ["phone", "phoneNumber", "phone_number", "tel", "mobile"]
        for field in phone_fields:
            if field in contact:
                contact_phone = str(contact[field]).replace("+", "").replace(" ", "").replace("-", "")
                if phone_clean in contact_phone or contact_phone in phone_clean:
                    return True
        
        # Проверяем в строковом представлении всего контакта
        try:
            contact_str = json.dumps(contact, default=str)
            contact_phone_clean = contact_str.replace("+", "").replace(" ", "").replace("-", "")
            if phone_clean in contact_phone_clean:
                return True
        except:
            pass
        
        return False

    def _extract_user_id_from_websocket(self, phone: str) -> str | None:
        """Извлекает ID пользователя из WebSocket сообщений."""
        try:
            import json
            import re
            
            phone_clean = phone.replace("+", "").replace(" ", "").replace("-", "")
            
            # Находим индекс последнего поискового запроса с нашим номером
            search_query_index = -1
            for i, msg in enumerate(self.ws_messages):
                payload = msg.get("payload", "")
                if payload and phone in payload:
                    # Проверяем, что это поисковый запрос (opcode 68, 60)
                    try:
                        data = json.loads(payload)
                        if data.get("opcode") in [68, 60] and phone in str(data.get("payload", {}).get("query", "")):
                            search_query_index = i
                            logger.debug(f"Max: Найден поисковый запрос на индексе {i}")
                            break
                    except:
                        pass
            
            # Ищем в сообщениях после поискового запроса (приоритет) или во всех сообщениях
            search_range = self.ws_messages[search_query_index:] if search_query_index >= 0 else self.ws_messages[-100:]
            logger.debug(f"Max: Ищем ID в {len(search_range)} сообщениях после поиска (индекс {search_query_index})")
            
            # Собираем все найденные ID для отладки
            found_ids = []
            
            for msg in search_range:
                payload = msg.get("payload", "")
                if not payload:
                    continue
                
                try:
                    # Пытаемся распарсить как JSON
                    data = json.loads(payload)
                    
                    # Проверяем opcode для поисковых запросов (68, 60) и контактов (32, 35, 130, 131)
                    opcode = data.get("opcode")
                    payload_data = data.get("payload", {})
                    
                    # Ищем в ответах на поисковые запросы (opcode 68, 60)
                    if opcode in [68, 60] and isinstance(payload_data, dict):
                        result_list = payload_data.get("result", [])
                        if isinstance(result_list, list) and result_list:
                            # Берем первый результат поиска
                            first_result = result_list[0]
                            if isinstance(first_result, dict):
                                # Проверяем, что результат соответствует номеру
                                if self._contact_matches_phone(first_result, phone_clean):
                                    # Ищем ID в различных полях результата
                                    for id_key in ["id", "userId", "user_id", "contactId", "contact_id"]:
                                        if id_key in first_result:
                                            val = first_result[id_key]
                                            val_str = str(val)
                                            if val_str.isdigit() and len(val_str) >= 6:
                                                found_ids.append((val_str, f"результат поиска opcode {opcode}"))
                                                logger.debug(f"Max: ID найден в результате поиска (opcode {opcode}): {val_str}")
                                                return val_str
                                # Даже если номер не совпадает, собираем ID для отладки
                                for id_key in ["id", "userId", "user_id", "contactId", "contact_id"]:
                                    if id_key in first_result:
                                        val = first_result[id_key]
                                        val_str = str(val)
                                        if val_str.isdigit() and len(val_str) >= 6:
                                            found_ids.append((val_str, f"результат поиска (не совпадает) opcode {opcode}"))
                    
                    # Ищем в сообщениях с контактами (opcode 32, 35)
                    if opcode in [32, 35] and isinstance(payload_data, dict):
                        # Проверяем массив contacts
                        contacts = payload_data.get("contacts", [])
                        if isinstance(contacts, list):
                            for contact in contacts:
                                if isinstance(contact, dict) and self._contact_matches_phone(contact, phone_clean):
                                    # Ищем ID в контакте
                                    for id_key in ["id", "userId", "user_id", "contactId", "contact_id"]:
                                        if id_key in contact:
                                            val = contact[id_key]
                                            val_str = str(val)
                                            if val_str.isdigit() and len(val_str) >= 6:
                                                found_ids.append((val_str, f"контакт opcode {opcode}"))
                                                logger.debug(f"Max: ID найден в контакте (opcode {opcode}): {val_str}")
                                                return val_str
                    
                    # Ищем в сообщениях с данными контакта (opcode 131) - приоритет!
                    if opcode == 131 and isinstance(payload_data, dict):
                        contact_data = payload_data.get("contact", {})
                        if isinstance(contact_data, dict):
                            # Проверяем соответствие номера
                            matches = self._contact_matches_phone(contact_data, phone_clean)
                            if matches:
                                # Ищем ID в различных полях контакта
                                for id_key in ["id", "userId", "user_id", "contactId", "contact_id"]:
                                    if id_key in contact_data:
                                        val = contact_data[id_key]
                                        val_str = str(val)
                                        if val_str.isdigit() and len(val_str) >= 6:
                                            found_ids.append((val_str, "данные контакта opcode 131"))
                                            logger.debug(f"Max: ID найден в данных контакта (opcode 131): {val_str}")
                                            return val_str
                            else:
                                # Если не совпадает, но это сообщение после поиска - логируем для отладки
                                if search_query_index >= 0:
                                    logger.debug(f"Max: opcode 131 найден, но контакт не соответствует номеру {phone_clean}")
                                    # Проверяем, есть ли ID в контакте (может быть правильный ID, но номер в другом формате)
                                    for id_key in ["id", "userId", "user_id", "contactId", "contact_id"]:
                                        if id_key in contact_data:
                                            val = contact_data[id_key]
                                            val_str = str(val)
                                            if val_str.isdigit() and len(val_str) >= 6:
                                                logger.debug(f"Max: ID {val_str} найден в opcode 131, но номер не совпадает. Проверяем дальше...")
                                                # Возвращаем ID, если это единственное сообщение после поиска
                                                if len([m for m in search_range if m.get("payload", "").find('"opcode":131') >= 0]) == 1:
                                                    logger.debug(f"Max: Возвращаем ID {val_str} из единственного opcode 131 после поиска")
                                                    return val_str
                    
                    # Общий поиск по всей структуре - только в сообщениях после поиска
                    # чтобы не брать случайные ID из других контактов
                    if search_query_index >= 0:
                        def find_id(obj, path=""):
                            if isinstance(obj, dict):
                                for key, value in obj.items():
                                    # Проверяем ключи, которые могут содержать ID
                                    key_lower = key.lower()
                                    if any(id_key in key_lower for id_key in ["userid", "user_id", "contactid", "contact_id", "id"]):
                                        if isinstance(value, (int, str)):
                                            val_str = str(value)
                                            # Более строгая проверка - ID должен быть 7-9 цифр (типичный формат Max)
                                            if val_str.isdigit() and 7 <= len(val_str) <= 9 and phone_clean not in val_str:
                                                logger.debug(f"Max: Найден потенциальный ID {val_str} в {path}.{key}")
                                                return val_str
                                    # Рекурсивно ищем вложенные объекты
                                    result = find_id(value, f"{path}.{key}")
                                    if result:
                                        return result
                            elif isinstance(obj, list):
                                for i, item in enumerate(obj):
                                    result = find_id(item, f"{path}[{i}]")
                                    if result:
                                        return result
                            return None
                        
                        user_id = find_id(data)
                        if user_id:
                            found_ids.append((user_id, f"общий поиск opcode {opcode}"))
                            logger.debug(f"Max: ID найден в WebSocket сообщении (общий поиск после запроса): {user_id}")
                            return user_id
                    
                except (json.JSONDecodeError, ValueError):
                    # Если не JSON, ищем числовой ID в тексте
                    patterns = [
                        r'["\']userId["\']\s*:\s*["\']?(\d{6,})',  # "userId":"123801710"
                        r'["\']user_id["\']\s*:\s*["\']?(\d{6,})',  # "user_id":"123801710"
                        r'["\']id["\']\s*:\s*["\']?(\d{6,})',  # "id":"123801710"
                        r'/(\d{6,})',  # /123801710
                    ]
                    
                    for pattern in patterns:
                        matches = re.findall(pattern, payload, re.IGNORECASE)
                        for match in matches:
                            if match and match.isdigit() and phone_clean not in match:
                                if len(match) >= 6:
                                    logger.debug(f"Max: ID найден в WebSocket (regex): {match}")
                                    return match
            
            # Если ничего не нашли, выводим все найденные ID для отладки
            if found_ids:
                logger.debug(f"Max: Найдено {len(found_ids)} потенциальных ID: {found_ids}")
            else:
                logger.debug(f"Max: ID не найден в WebSocket сообщениях после поиска")
            
            return None
        except Exception as e:
            logger.debug(f"Max: ошибка при извлечении ID из WebSocket: {e}")
            return None

    def _save_session(self):
        """Сохраняет сессию."""
        try:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            self.context.storage_state(path=str(self.session_file))
            file_size = self.session_file.stat().st_size if self.session_file.exists() else 0
            logger.info(f"Max: сессия сохранена ({file_size} байт)")
        except Exception as e:
            logger.warning(f"Max: не удалось сохранить сессию: {e}")

    def check_number(self, phone: str) -> dict[str, Any] | None:
        """Проверяет номер в Max."""
        if not self.page:
            return None

        try:
            logger.info(f"Max: поиск номера {phone}...")
            
            # Пытаемся открыть раздел "Контакты" для поиска в записной книге
            # Ищем кнопку/пункт "Контакты" в боковой панели
            contacts_button_selectors = [
                'button:has-text("Контакты")',
                'div:has-text("Контакты")',
                '[aria-label*="Контакты"]',
                '[title*="Контакты"]',
                'a:has-text("Контакты")',
                'span:has-text("Контакты")',
            ]
            
            for selector in contacts_button_selectors:
                try:
                    contacts_btn = self.page.locator(selector).first
                    if contacts_btn.is_visible(timeout=2000):
                        logger.debug(f"Max: найдена кнопка Контакты через {selector}")
                        contacts_btn.click()
                        self.page.wait_for_timeout(1000)
                        logger.debug("Max: открыт раздел Контакты")
                        break
                except:
                    continue
            
            # Ищем поле поиска
            search_selectors = [
                'input[type="search"]',
                'input[placeholder*="Поиск"]',
                'input[placeholder*="поиск"]',
                'input[placeholder*="Search"]',
                '[contenteditable="true"][data-placeholder*="Поиск"]',
            ]
            
            search_input = None
            for selector in search_selectors:
                try:
                    elem = self.page.locator(selector).first
                    if elem.is_visible(timeout=2000):
                        search_input = elem
                        logger.debug(f"Max: поле поиска найдено через {selector}")
                        break
                except:
                    continue
            
            if not search_input:
                logger.warning("Max: поле поиска не найдено")
                return None

            # Очищаем поле поиска перед вводом
            try:
                search_input.click()
                self.page.wait_for_timeout(500)
                search_input.fill("")  # Очищаем поле
                self.page.wait_for_timeout(500)
            except Exception as e:
                logger.debug(f"Max: ошибка при очистке поля поиска: {e}")
            
            # Вводим номер
            logger.debug(f"Max: вводим номер в поиск: {phone}")
            search_input.fill(phone)
            self.page.wait_for_timeout(2000)  # Ждем отправки поискового запроса
            
            # Проверяем, что поисковый запрос был отправлен через WebSocket
            search_sent = False
            for msg in self.ws_messages[-10:]:  # Проверяем последние 10 сообщений
                payload = msg.get("payload", "")
                if phone in payload and ("opcode" in payload or '"opcode":68' in payload or '"opcode":60' in payload):
                    search_sent = True
                    logger.debug(f"Max: поисковый запрос отправлен через WebSocket")
                    break
            
            if not search_sent:
                logger.warning("Max: поисковый запрос не найден в WebSocket сообщениях, ждем еще...")
                self.page.wait_for_timeout(2000)  # Ждем еще
            
            # Ждем появления результатов поиска
            self.page.wait_for_timeout(2000)

            # Ищем результаты
            contact_selectors = [
                'div[class*="search-result"]',
                'div[class*="dialog"]',
                'div[class*="chat-item"]',
                'div[class*="user-item"]',
                'div[role="listitem"]',
                'li[class*="contact"]',
            ]
            
            for contact_sel in contact_selectors:
                try:
                    contacts = self.page.locator(contact_sel).all()
                    if contacts:
                        logger.debug(f"Max: найдено {len(contacts)} контактов через {contact_sel}")
                        
                        # Нормализуем номер для сравнения
                        phone_clean = phone.replace("+", "").replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
                        phone_last_10 = phone_clean[-10:] if len(phone_clean) >= 10 else phone_clean
                        
                        # Сохраняем текущий URL перед кликом
                        url_before = self.page.url
                        
                        for contact in contacts[:5]:
                            contact_text = contact.text_content() or ""
                            contact_clean = contact_text.replace("+", "").replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
                            
                            # Проверяем совпадение (более гибкая проверка)
                            matches = (
                                phone_clean in contact_clean or 
                                phone_last_10 in contact_clean or
                                (len(phone_clean) >= 9 and phone_clean[-9:] in contact_clean) or
                                (len(phone_clean) >= 8 and phone_clean[-8:] in contact_clean)
                            )
                            
                            if matches:
                                logger.info(f"Max: найден контакт по номеру!")
                                
                                # Пытаемся извлечь ID из DOM элемента перед кликом
                                user_id = self._extract_user_id_from_element(contact)
                                
                                # Кликаем на контакт
                                contact.click()
                                
                                # Ждем изменения URL (может содержать ID)
                                self.page.wait_for_timeout(3000)
                                
                                # Проверяем, изменился ли URL и содержит ли ID
                                url_after = self.page.url
                                if url_after != url_before:
                                    url_id = self._extract_user_id_from_url()
                                    if url_id:
                                        user_id = url_id
                                        logger.debug(f"Max: ID извлечен из URL после клика: {user_id}")
                                
                                # Если ID не нашли в DOM/URL, пытаемся извлечь из WebSocket
                                if not user_id:
                                    user_id = self._extract_user_id_from_websocket(phone)
                                
                                # Извлекаем данные
                                name = self._extract_name(contact_text)
                                avatar_data = self._extract_avatar()
                                
                                # Очищаем поиск
                                try:
                                    search_input.fill("")
                                    self.page.wait_for_timeout(1000)
                                except:
                                    pass
                                
                                result = {
                                    "name": name,
                                    "avatar_data": avatar_data,
                                    "found": True,
                                }
                                
                                if user_id:
                                    result["user_id"] = user_id
                                    logger.info(f"Max: ID пользователя: {user_id}")
                                else:
                                    logger.warning("Max: не удалось извлечь ID пользователя")
                                
                                return result
                        
                        # Если не нашли точного совпадения, но есть контакты - ищем контакт с номером
                        if contacts:
                            logger.debug(f"Max: точное совпадение не найдено, ищем контакт с номером среди {len(contacts)} контактов")
                            
                            # Логируем тексты всех найденных контактов для отладки
                            for i, contact in enumerate(contacts[:5]):
                                try:
                                    contact_text = contact.text_content() or ""
                                    logger.debug(f"Max: контакт {i+1}: {contact_text[:100]}")
                                except:
                                    pass
                            
                            # Пробуем найти контакт, который содержит номер в тексте или атрибутах
                            found_contact = None
                            for contact in contacts:
                                try:
                                    contact_text = contact.text_content() or ""
                                    contact_clean_text = contact_text.replace("+", "").replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
                                    
                                    # Проверяем, есть ли номер в тексте контакта
                                    if phone_clean in contact_clean_text or phone_last_10 in contact_clean_text:
                                        found_contact = contact
                                        logger.debug(f"Max: найден контакт с номером в тексте: {contact_text[:100]}")
                                        break
                                    
                                    # Проверяем атрибуты элемента
                                    try:
                                        href = contact.get_attribute("href") or ""
                                        onclick = contact.get_attribute("onclick") or ""
                                        data_attrs = contact.evaluate("""
                                            (el) => {
                                                const attrs = {};
                                                for (let attr of el.attributes) {
                                                    attrs[attr.name] = attr.value;
                                                }
                                                return attrs;
                                            }
                                        """) or {}
                                        
                                        all_attrs = str(href) + str(onclick) + str(data_attrs)
                                        if phone_clean in all_attrs or phone_last_10 in all_attrs:
                                            found_contact = contact
                                            logger.debug(f"Max: найден контакт с номером в атрибутах: {contact_text[:100]}")
                                            break
                                    except Exception as e:
                                        logger.debug(f"Max: ошибка при проверке атрибутов: {e}")
                                        pass
                                except Exception as e:
                                    logger.debug(f"Max: ошибка при проверке контакта: {e}")
                                    continue
                            
                            # Если нашли контакт с номером, кликаем на него
                            if found_contact:
                                contact_text = found_contact.text_content() or ""
                                logger.info(f"Max: найден контакт с номером: {contact_text[:50]}")
                                
                                # Пытаемся извлечь ID из DOM элемента перед кликом
                                user_id = self._extract_user_id_from_element(found_contact)
                                
                                # Кликаем на контакт
                                logger.debug(f"Max: URL до клика: {url_before}")
                                found_contact.click()
                                
                                # Ждем изменения URL
                                self.page.wait_for_timeout(3000)
                                
                                # Проверяем URL на наличие ID
                                url_after = self.page.url
                                logger.debug(f"Max: URL после клика: {url_after}")
                                
                                if url_after != url_before:
                                    url_id = self._extract_user_id_from_url()
                                    if url_id:
                                        user_id = url_id
                                        logger.info(f"Max: ID извлечен из URL после клика: {user_id}")
                                else:
                                    logger.warning("Max: URL не изменился после клика на контакт")
                                
                                # Если ID не нашли, пытаемся извлечь из WebSocket
                                if not user_id:
                                    user_id = self._extract_user_id_from_websocket(phone)
                                
                                # Извлекаем данные
                                name = self._extract_name(contact_text)
                                avatar_data = self._extract_avatar()
                                
                                # Очищаем поиск
                                try:
                                    search_input.fill("")
                                    self.page.wait_for_timeout(1000)
                                except:
                                    pass
                                
                                result = {
                                    "name": name,
                                    "avatar_data": avatar_data,
                                    "found": True,
                                }
                                
                                if user_id:
                                    result["user_id"] = user_id
                                    logger.info(f"Max: ID пользователя: {user_id}")
                                else:
                                    logger.warning("Max: не удалось извлечь ID пользователя")
                                
                                return result
                            else:
                                logger.debug(f"Max: контакт с номером {phone} не найден среди {len(contacts)} контактов")
                except Exception as e:
                    logger.debug(f"Max: ошибка при поиске через {contact_sel}: {e}")
                    continue

            # Очищаем поиск
            try:
                search_input.fill("")
                self.page.wait_for_timeout(1000)
            except:
                pass

            # Даже если контакт не найден в DOM, пытаемся извлечь ID из WebSocket
            # Ждем немного, чтобы получить все WebSocket сообщения после поиска
            self.page.wait_for_timeout(2000)
            user_id = self._extract_user_id_from_websocket(phone)
            if user_id:
                logger.info(f"Max: ID найден в WebSocket, хотя контакт не найден в DOM: {user_id}")
                return {
                    "found": False,
                    "user_id": user_id,
                }
            
            # Если не нашли в WebSocket, пытаемся извлечь из URL (может быть открыт профиль)
            user_id = self._extract_user_id_from_url()
            if user_id:
                logger.info(f"Max: ID найден в URL: {user_id}")
                return {
                    "found": False,
                    "user_id": user_id,
                }

            logger.warning(f"Max: контакт {phone} не найден")
            return {"found": False}
            
        except Exception as e:
            logger.error(f"Max: ошибка при проверке номера {phone}: {e}")
            return None

    def _extract_name(self, contact_text: str) -> str | None:
        """Извлекает имя из текста контакта."""
        if not contact_text:
            return None
        
        # Берем первую строку как имя
        lines = [l.strip() for l in contact_text.split('\n') if l.strip()]
        if lines:
            name = lines[0]
            # Пропускаем если это время или служебный текст
            skip_patterns = [":", "сегодня", "вчера", "онлайн", "был"]
            if not any(p in name.lower() for p in skip_patterns):
                return name
            elif len(lines) > 1:
                return lines[1]
        return None

    def _extract_user_id_from_url(self) -> str | None:
        """Извлекает ID пользователя из текущего URL."""
        try:
            url = self.page.url
            # Формат URL: https://web.max.ru/123801710
            if "web.max.ru/" in url:
                parts = url.split("web.max.ru/")
                if len(parts) > 1:
                    path = parts[1].split("?")[0].split("#")[0].strip()
                    # Проверяем, что это числовой ID
                    if path and path.isdigit():
                        return path
            return None
        except Exception as e:
            logger.debug(f"Max: ошибка при извлечении ID из URL: {e}")
            return None

    def _extract_user_id_from_element(self, element) -> str | None:
        """Извлекает ID пользователя из DOM элемента контакта."""
        try:
            # Пытаемся извлечь ID из различных источников
            user_id = self.page.evaluate("""
                (element) => {
                    // Проверяем data-атрибуты
                    const dataAttrs = ['data-user-id', 'data-id', 'data-userid', 'data-user'];
                    for (const attr of dataAttrs) {
                        const value = element.getAttribute(attr);
                        if (value && /^\\d+$/.test(value)) {
                            return value;
                        }
                    }
                    
                    // Проверяем href в ссылках внутри элемента
                    const links = element.querySelectorAll('a[href]');
                    for (const link of links) {
                        const href = link.getAttribute('href');
                        if (href) {
                            const match = href.match(/\\/(\\d+)(?:\\?|#|$)/);
                            if (match && match[1]) {
                                return match[1];
                            }
                        }
                    }
                    
                    // Проверяем dataset
                    if (element.dataset) {
                        for (const key in element.dataset) {
                            const value = element.dataset[key];
                            if (value && /^\\d+$/.test(value)) {
                                return value;
                            }
                        }
                    }
                    
                    // Проверяем onclick или другие обработчики событий
                    const onclick = element.getAttribute('onclick');
                    if (onclick) {
                        const match = onclick.match(/\\/(\\d+)/);
                        if (match && match[1]) {
                            return match[1];
                        }
                    }
                    
                    return null;
                }
            """, element)
            
            return user_id if user_id else None
        except Exception as e:
            logger.debug(f"Max: ошибка при извлечении ID из элемента: {e}")
            return None

    def _extract_avatar(self) -> bytes | None:
        """Извлекает аватар из открытого профиля."""
        try:
            # Ищем большое фото профиля
            avatar_info = self.page.evaluate("""
                () => {
                    // Ищем фото профиля в правой панели или в заголовке чата
                    const selectors = [
                        'img[class*="avatar"][src*="http"]',
                        'img[class*="profile"][src*="http"]',
                        'img[alt*="фото"][src*="http"]',
                        'img[alt*="avatar"][src*="http"]',
                    ];
                    
                    for (const sel of selectors) {
                        const imgs = document.querySelectorAll(sel);
                        for (const img of imgs) {
                            const rect = img.getBoundingClientRect();
                            if (rect.width >= 50 && rect.height >= 50) {
                                return { src: img.src, width: rect.width, height: rect.height };
                            }
                        }
                    }
                    
                    // Fallback: любое большое изображение
                    const allImgs = document.querySelectorAll('img[src*="http"]');
                    let largest = null;
                    let maxSize = 0;
                    
                    for (const img of allImgs) {
                        const rect = img.getBoundingClientRect();
                        const size = rect.width * rect.height;
                        if (size > maxSize && rect.width >= 50 && rect.height >= 50) {
                            maxSize = size;
                            largest = { src: img.src, width: rect.width, height: rect.height };
                        }
                    }
                    
                    return largest;
                }
            """)
            
            if avatar_info and avatar_info.get('src'):
                logger.debug(f"Max: найдено фото {avatar_info['width']}x{avatar_info['height']}")
                avatar_src = avatar_info['src']
                
                if avatar_src.startswith("data:image"):
                    import base64
                    if "," in avatar_src:
                        _, encoded = avatar_src.split(",", 1)
                        return base64.b64decode(encoded)
                elif avatar_src.startswith("http"):
                    response = self.page.request.get(avatar_src)
                    if response.ok:
                        return response.body()
            
            return None
        except Exception as e:
            logger.debug(f"Max: ошибка при извлечении аватара: {e}")
            return None
