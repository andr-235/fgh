import logging
from pathlib import Path
from typing import Any, Optional

from playwright.sync_api import Page, Playwright

from .authentication import AuthenticationManager
from .browser_manager import BrowserManager
from .config import MaxConfig
from .contact_info import ContactInfoExtractor
from .contact_searcher import ContactSearcher
from .element_finder import ElementFinder
from .image_loader import ImageLoader
from .user_id_extractor import UserIdExtractor
from .wait_helper import WaitHelper
from .websocket_interceptor import WebSocketInterceptor


def setup_max_messenger_logging(storage_dir: Path | None = None) -> None:
    """Настраивает логирование в файл для max_messenger."""
    if storage_dir is None:
        current_file = Path(__file__)
        project_root = current_file.parent.parent.parent
        logs_dir = project_root / "logs"
    else:
        logs_dir = storage_dir.parent / "logs"

    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / "max_messenger.log"

    max_logger = logging.getLogger(__name__)
    has_file_handler = any(
        isinstance(h, logging.FileHandler) and h.baseFilename == str(log_file.resolve())
        for h in max_logger.handlers
    )

    if not has_file_handler:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        file_handler.setFormatter(formatter)
        max_logger.addHandler(file_handler)
        max_logger.setLevel(logging.DEBUG)


class MaxChecker:
    def __init__(
        self,
        storage_dir: Path,
        config: Optional[MaxConfig] = None,
        playwright_instance: Optional[Playwright] = None,
        logger: Optional[logging.Logger] = None,
    ):
        setup_max_messenger_logging(storage_dir)
        self.config = config or MaxConfig()
        self.logger = logger or logging.getLogger(__name__)
        self.manager = BrowserManager(storage_dir, self.config, playwright_instance)
        self.page: Optional[Page] = None
        self._finder: Optional[ElementFinder] = None
        self._waiter: Optional[WaitHelper] = None
        self._loader: Optional[ImageLoader] = None
        self._ws_interceptor: Optional[WebSocketInterceptor] = None
        self._user_id_extractor: Optional[UserIdExtractor] = None

    def __enter__(self) -> "MaxChecker":
        self.manager.start()
        self.page = self.manager.page
        if self.page:
            self._ws_interceptor = WebSocketInterceptor(self.page, self.config, self.logger)
            self._ws_interceptor.setup()
        self._reset_helpers()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.manager.stop()

    def _reset_helpers(self) -> None:
        self._finder = None
        self._waiter = None
        self._loader = None
        self._user_id_extractor = None

    @property
    def finder(self) -> ElementFinder:
        if self._finder is None:
            if not self.page:
                raise RuntimeError("Browser not started - call __enter__ first")
            self._finder = ElementFinder(self.page, self.logger)
        return self._finder

    @property
    def waiter(self) -> WaitHelper:
        if self._waiter is None:
            if not self.page:
                raise RuntimeError("Browser not started - call __enter__ first")
            self._waiter = WaitHelper(self.page, self.logger)
        return self._waiter

    @property
    def loader(self) -> ImageLoader:
        if self._loader is None:
            if not self.page:
                raise RuntimeError("Browser not started - call __enter__ first")
            self._loader = ImageLoader(self.page, self.logger)
        return self._loader

    @property
    def user_id_extractor(self) -> UserIdExtractor:
        if self._user_id_extractor is None:
            if not self.page or not self._ws_interceptor:
                raise RuntimeError("Browser not started - call __enter__ first")
            self._user_id_extractor = UserIdExtractor(self.page, self._ws_interceptor, self.config, self.logger)
        return self._user_id_extractor

    @property
    def playwright(self) -> Optional[Playwright]:
        return self.manager.playwright

    def ensure_authenticated(self) -> bool:
        """Проверяет авторизацию в Max."""
        if not self.page:
            return False
        auth = AuthenticationManager(self.page, self.finder, self.waiter, self.config, self.logger)
        result = auth.ensure_authenticated()
        if result:
            try:
                self.manager.save_session()
            except Exception as e:
                self.logger.warning(f"Не удалось сохранить сессию: {e}")
        return result

    def check_number(self, phone: str) -> dict[str, Any] | None:
        """Проверяет номер в Max."""
        if not self.page:
            return None

        try:
            self.logger.info(f"Max: поиск номера {phone}...")

            if not self.ensure_authenticated():
                return {"found": False}

            searcher = ContactSearcher(self.page, self.finder, self.waiter, self.config, self.logger)
            contacts = searcher.search(phone)

            if not contacts:
                return self._check_websocket_and_url(phone)

            target = searcher.match_contact(contacts, phone)
            if not target:
                return self._check_websocket_and_url(phone)

            url_before = self.page.url
            info = ContactInfoExtractor(
                self.page,
                self.finder,
                self.loader,
                self.waiter,
                self.user_id_extractor,
                self.config,
                self.logger,
            )

            result = info.extract(target, phone, url_before)

            search_input = searcher.find_search_input()
            if search_input:
                try:
                    search_input.fill("")
                    self.waiter.pause(self.config.timeouts.short)
                except Exception as e:
                    self.logger.debug(f"Max: ошибка при очистке поиска: {e}")

            return {
                "name": result["name"],
                "avatar_data": result["avatar_data"],
                "found": result["found"],
                "user_id": result.get("user_id"),
            }

        except Exception as e:
            self.logger.error(f"Max: ошибка при проверке номера {phone}: {e}")
            return None

    def _check_websocket_and_url(self, phone: str) -> dict[str, Any]:
        """Проверяет ID в WebSocket и URL, если контакт не найден в DOM."""
        if not self._ws_interceptor:
            return {"found": False}

        self.waiter.pause(self.config.timeouts.medium)
        user_id = self.user_id_extractor.extract_from_websocket(phone)
        if user_id:
            self.logger.info(f"Max: ID найден в WebSocket, хотя контакт не найден в DOM: {user_id}")
            return {
                "found": False,
                "user_id": user_id,
            }

        user_id = self.user_id_extractor.extract_from_url()
        if user_id:
            self.logger.info(f"Max: ID найден в URL: {user_id}")
            return {
                "found": False,
                "user_id": user_id,
            }

        self.logger.warning(f"Max: контакт {phone} не найден")
        return {"found": False}

