from logging import Logger

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout

from .config import WhatsAppConfig
from .element_finder import ElementFinder
from .wait_helper import WaitHelper


class AuthenticationManager:
    def __init__(self, page: Page, finder: ElementFinder, waiter: WaitHelper, config: WhatsAppConfig, logger: Logger):
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.config = config
        self.logger = logger

    def ensure_authenticated(self) -> bool:
        self.page.goto(self.config.urls.base, timeout=self.config.timeouts.navigation, wait_until="domcontentloaded")
        self.waiter.wait_for("networkidle", self.config.timeouts.network)
        self.waiter.pause(self.config.timeouts.medium)
        if "post_logout" in self.page.url:
            return False
        qr = self.page.locator(self.config.selectors.qr).first
        try:
            if qr.is_visible(timeout=self.config.timeouts.medium):
                return False
        except PlaywrightTimeout:
            self.logger.debug("QR check timeout - assuming no QR visible")
        side = self.finder.find_first((self.config.selectors.side_panel,), timeout=self.config.timeouts.long)
        if side:
            return True
        return False


