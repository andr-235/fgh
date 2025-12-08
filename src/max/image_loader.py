import base64
import logging
from typing import Optional

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout


class ImageLoader:
    def __init__(self, page: Page, logger: logging.Logger | None = None):
        self.page = page
        self.logger = logger or logging.getLogger(__name__)

    def from_src(self, src: str) -> Optional[bytes]:
        if not src or src == "data:,":
            return None
        if src.startswith("data:image") and "," in src:
            _, encoded = src.split(",", 1)
            return base64.b64decode(encoded)
        if src.startswith("http"):
            try:
                response = self.page.request.get(src)
                if response.ok:
                    return response.body()
                self.logger.debug("Failed to fetch image from %s: status %d", src, response.status)
            except Exception as e:
                self.logger.debug("Error fetching image from %s: %s", src, e)
            return None
        if src.startswith("blob:"):
            self.logger.debug("Blob URLs not supported: %s", src)
            return None
        return None

    def from_element(self, selector: str, timeout: int = 1000) -> Optional[bytes]:
        elem = self.page.locator(selector).first
        try:
            if not elem.is_visible(timeout=timeout):
                return None
        except PlaywrightTimeout:
            self.logger.debug("Image element %s not visible within %dms", selector, timeout)
            return None
        except Exception as e:
            self.logger.debug("Error checking image element visibility: %s", e)
            return None
        
        src = elem.get_attribute("src")
        if src:
            data = self.from_src(src)
            if data:
                return data
        try:
            return elem.screenshot()
        except Exception as e:
            self.logger.debug("Screenshot failed for %s: %s", selector, e)
            return None

