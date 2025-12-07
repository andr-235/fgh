import logging
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

logger = logging.getLogger(__name__)


class MaxMessengerChecker:
    def __init__(self, storage_dir: Path, playwright_instance=None):
        self.storage_dir = storage_dir
        self.session_file = storage_dir / "max_session.json"
        self.playwright = playwright_instance
        self.owns_playwright = playwright_instance is None  # Мы владеем playwright только если создали его сами
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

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
            
            try:
                self.page.wait_for_load_state("networkidle", timeout=30000)
            except:
                logger.debug("Max: networkidle не сработал")
            
            # Даем время на загрузку
            self.page.wait_for_timeout(5000)
            logger.debug(f"Max: текущий URL: {self.page.url}")

            # Проверяем, авторизованы ли мы - ищем список чатов слева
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
                self.page.wait_for_timeout(5000)
                
                if attempt % 6 == 0:  # Каждые 30 секунд
                    logger.info(f"Max: ожидание авторизации... ({attempt * 5} сек)")
                
                is_auth_now = self.page.evaluate("""
                    () => {
                        const chatList = document.querySelector('[class*="ChatList"], [class*="chat-list"], [class*="dialogs"]');
                        const leftColumn = document.querySelector('[class*="LeftColumn"], [class*="left-column"]');
                        const searchInput = document.querySelector('input[placeholder*="Поиск"], input[placeholder*="Search"]');
                        return !!(chatList || leftColumn || searchInput);
                    }
                """)
                
                if is_auth_now:
                    logger.info("Max: авторизация успешна!")
                    self._save_session()
                    return True
            
            logger.error("Max: таймаут ожидания авторизации (5 минут)")
            return False
            
        except Exception as e:
            logger.error(f"Max: ошибка при авторизации: {e}")
            return False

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

            # Вводим номер
            search_input.click()
            self.page.wait_for_timeout(500)
            search_input.fill(phone)
            self.page.wait_for_timeout(3000)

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
                        phone_clean = phone.replace("+", "").replace(" ", "").replace("-", "")
                        
                        for contact in contacts[:5]:
                            contact_text = contact.text_content() or ""
                            contact_clean = contact_text.replace("+", "").replace(" ", "").replace("-", "")
                            
                            # Проверяем совпадение
                            if phone_clean in contact_clean or phone_clean[-10:] in contact_clean:
                                logger.info(f"Max: найден контакт!")
                                contact.click()
                                self.page.wait_for_timeout(2000)
                                
                                # Извлекаем данные
                                name = self._extract_name(contact_text)
                                avatar_data = self._extract_avatar()
                                
                                # Очищаем поиск
                                try:
                                    search_input.fill("")
                                    self.page.wait_for_timeout(1000)
                                except:
                                    pass
                                
                                return {
                                    "name": name,
                                    "avatar_data": avatar_data,
                                    "found": True,
                                }
                except Exception as e:
                    logger.debug(f"Max: ошибка при поиске через {contact_sel}: {e}")
                    continue

            # Очищаем поиск
            try:
                search_input.fill("")
                self.page.wait_for_timeout(1000)
            except:
                pass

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
