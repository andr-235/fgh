import logging
from typing import Optional, TypedDict

from playwright.sync_api import Locator, Page, TimeoutError as PlaywrightTimeout

from .config import WhatsAppConfig
from .element_finder import ElementFinder
from .image_loader import ImageLoader
from .wait_helper import WaitHelper


class ContactResult(TypedDict):
    name: Optional[str]
    avatar_data: Optional[bytes]
    found: bool


class ContactInfoExtractor:
    def __init__(self, page: Page, finder: ElementFinder, loader: ImageLoader, waiter: WaitHelper, config: WhatsAppConfig, logger: logging.Logger | None = None):
        self.page = page
        self.finder = finder
        self.loader = loader
        self.waiter = waiter
        self.config = config
        self.logger = logger or logging.getLogger(__name__)

    def _safe_click(self, locator: Locator, timeout: int) -> bool:
        try:
            if locator.is_visible(timeout=timeout):
                locator.click()
                self.waiter.pause(timeout)
                return True
        except PlaywrightTimeout:
            self.logger.debug("Element not visible for click within %dms", timeout)
        except Exception as e:
            self.logger.debug("Click failed: %s", e)
        return False

    def open_info_panel(self) -> None:
        btn = self.page.locator(self.config.selectors.profile_button).first
        if self._safe_click(btn, self.config.timeouts.medium):
            return
        avatar = self.page.locator(self.config.selectors.header_avatar).first
        self._safe_click(avatar, self.config.timeouts.medium)

    def extract_name(self) -> Optional[str]:
        header = self.page.locator(self.config.selectors.header_name).first
        try:
            if header.is_visible(timeout=self.config.timeouts.medium):
                text = header.get_attribute("title") or header.text_content()
                if text and text.strip():
                    return text.strip()
        except PlaywrightTimeout:
            self.logger.debug("Header name not visible")
        except Exception as e:
            self.logger.debug("Failed to extract name: %s", e)
        return None

    def extract_avatar(self) -> Optional[bytes]:
        panel = self.finder.find_first(self.config.selectors.info_panel, timeout=self.config.timeouts.long)
        if not panel:
            return None
        img = self.loader.from_element(self.config.selectors.profile_photo_button)
        if img:
            return img
        return self.loader.from_element(self.config.selectors.pps_img)

    def extract(self) -> ContactResult:
        self.open_info_panel()
        name = self.extract_name()
        avatar = self.extract_avatar()
        return {"name": name, "avatar_data": avatar, "found": True}

