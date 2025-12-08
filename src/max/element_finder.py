import logging
from typing import Optional, Sequence

from playwright.sync_api import Locator, Page, TimeoutError as PlaywrightTimeout


class ElementFinder:
    def __init__(self, page: Page, logger: logging.Logger | None = None):
        self.page = page
        self.logger = logger or logging.getLogger(__name__)

    def find_first(self, selectors: Sequence[str], timeout: int = 3000) -> Optional[Locator]:
        for selector in selectors:
            try:
                loc = self.page.locator(selector).first
                if loc.is_visible(timeout=timeout):
                    return loc
            except PlaywrightTimeout:
                self.logger.debug("Selector %s not visible within %dms", selector, timeout)
            except Exception as e:
                self.logger.debug("Error finding element with selector %s: %s", selector, e)
        return None

    def find_all_visible(self, selectors: Sequence[str], timeout: int = 500) -> list[Locator]:
        for selector in selectors:
            try:
                found = self.page.locator(selector).all()
                visible = []
                for loc in found:
                    try:
                        if loc.is_visible(timeout=timeout):
                            visible.append(loc)
                    except PlaywrightTimeout:
                        continue
                    except Exception as e:
                        self.logger.debug("Error checking visibility: %s", e)
                if visible:
                    return visible
            except Exception as e:
                self.logger.debug("Error finding elements with selector %s: %s", selector, e)
        return []

