import logging
from pathlib import Path
from typing import Any, Optional

from playwright.sync_api import Page

from .authentication import AuthenticationManager
from .browser_manager import BrowserManager
from .config import WhatsAppConfig
from .contact_info import ContactInfoExtractor
from .contact_searcher import ContactSearcher
from .element_finder import ElementFinder
from .image_loader import ImageLoader
from .wait_helper import WaitHelper


class WhatsAppChecker:
    def __init__(self, storage_dir: Path, config: Optional[WhatsAppConfig] = None, logger: Optional[logging.Logger] = None):
        self.config = config or WhatsAppConfig()
        self.logger = logger or logging.getLogger(__name__)
        self.manager = BrowserManager(storage_dir, self.config)
        self.page: Optional[Page] = None
        self._finder: Optional[ElementFinder] = None
        self._waiter: Optional[WaitHelper] = None
        self._loader: Optional[ImageLoader] = None

    def __enter__(self) -> "WhatsAppChecker":
        self.manager.start()
        self.page = self.manager.page
        self._reset_helpers()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.manager.stop()

    def _reset_helpers(self) -> None:
        self._finder = None
        self._waiter = None
        self._loader = None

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
    def playwright(self):
        return self.manager.playwright

    def ensure_authenticated(self) -> bool:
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
        if not self.page:
            return None
        if not self.ensure_authenticated():
            return {"found": False}
        searcher = ContactSearcher(self.page, self.finder, self.waiter, self.config, self.logger)
        info = ContactInfoExtractor(self.page, self.finder, self.loader, self.waiter, self.config, self.logger)

        contacts = searcher.search(phone)
        if not contacts:
            return {"found": False}
        target = searcher.match_contact(contacts, phone)
        if not target:
            return {"found": False}
        try:
            target.click()
            self.waiter.pause(self.config.timeouts.medium)
        except Exception:
            return {"found": False}

        return info.extract()

