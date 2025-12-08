import logging

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout

from .config import MaxConfig
from .element_finder import ElementFinder
from .wait_helper import WaitHelper


class AuthenticationManager:
    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        waiter: WaitHelper,
        config: MaxConfig,
        logger: logging.Logger | None = None,
    ):
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.config = config
        self.logger = logger or logging.getLogger(__name__)

    def ensure_authenticated(self) -> bool:
        """Проверяет авторизацию в Max."""
        if not self.page:
            return False

        try:
            self.logger.info("Max: переход на https://web.max.ru/...")
            self.page.goto(
                self.config.urls.base,
                timeout=self.config.timeouts.navigation,
                wait_until="domcontentloaded",
            )

            self._wait_for_page_load()

            if not self._is_page_valid():
                return False

            is_authenticated = self._check_authentication()
            if is_authenticated:
                self.logger.info("Max: авторизация подтверждена!")
                return True

            return self._wait_for_manual_authentication()

        except Exception as e:
            self.logger.error(f"Max: ошибка при авторизации: {e}")
            return False

    def _wait_for_page_load(self) -> None:
        """Ждёт загрузки страницы."""
        try:
            self.page.wait_for_selector("body", timeout=10000, state="attached")
            self.logger.debug("Max: body найден, страница загружается")
        except Exception as e:
            self.logger.warning(f"Max: body не найден: {e}")

        try:
            self.waiter.wait_for("networkidle", self.config.timeouts.network)
        except Exception:
            self.logger.debug("Max: networkidle не сработал, продолжаем")

        try:
            self.waiter.pause(self.config.timeouts.long)
        except Exception as e:
            self.logger.error(f"Max: ошибка при ожидании загрузки: {e}")

    def _is_page_valid(self) -> bool:
        """Проверяет, что страница валидна."""
        if not self.page or self.page.is_closed():
            self.logger.error("Max: страница закрыта после загрузки")
            return False

        try:
            current_url = self.page.url
            self.logger.debug(f"Max: текущий URL: {current_url}")

            try:
                title = self.page.title()
                self.logger.debug(f"Max: заголовок страницы: {title[:50] if title else 'нет'}")
            except Exception:
                self.logger.debug("Max: не удалось получить заголовок страницы")
        except Exception as e:
            self.logger.error(f"Max: ошибка при проверке URL: {e}")
            return False

        return True

    def _check_authentication(self) -> bool:
        """Проверяет, авторизован ли пользователь."""
        try:
            is_authenticated = self.page.evaluate("""
                () => {
                    const chatList = document.querySelector('[class*="ChatList"], [class*="chat-list"], [class*="dialogs"]');
                    const leftColumn = document.querySelector('[class*="LeftColumn"], [class*="left-column"]');
                    const searchInput = document.querySelector('input[placeholder*="Поиск"], input[placeholder*="Search"]');
                    const loginForm = document.querySelector('[class*="auth"], [class*="login"], button[class*="primary"]');
                    
                    const hasChats = !!(chatList || leftColumn || searchInput);
                    const hasLogin = !!loginForm;
                    
                    return hasChats && !hasLogin;
                }
            """)
            return bool(is_authenticated)
        except Exception as e:
            self.logger.error(f"Max: ошибка при проверке авторизации: {e}")
            return False

    def _wait_for_manual_authentication(self) -> bool:
        """Ждёт ручной авторизации от пользователя."""
        self.logger.warning("=" * 50)
        self.logger.warning("Max: ТРЕБУЕТСЯ АВТОРИЗАЦИЯ")
        self.logger.warning("Войдите в Max в открывшемся браузере")
        self.logger.warning("Ожидание до 5 минут...")
        self.logger.warning("=" * 50)

        for attempt in range(self.config.timeouts.auth_check_attempts):
            if not self.page or self.page.is_closed():
                self.logger.error("Max: страница закрыта во время ожидания авторизации")
                return False

            try:
                self.waiter.pause(self.config.timeouts.auth_check_interval)
            except Exception as e:
                self.logger.error(f"Max: ошибка при ожидании (попытка {attempt}): {e}")
                return False

            if attempt % 6 == 0:
                self.logger.info(f"Max: ожидание авторизации... ({attempt * 5} сек)")

            if not self.page or self.page.is_closed():
                self.logger.error("Max: страница закрыта перед проверкой авторизации")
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
                self.logger.debug(f"Max: ошибка при проверке авторизации (попытка {attempt}): {e}")
                continue

            if is_auth_now:
                self.logger.info("Max: авторизация успешна!")
                return True

        self.logger.error("Max: таймаут ожидания авторизации (5 минут)")
        return False

