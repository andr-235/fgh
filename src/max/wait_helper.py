import logging
from typing import Callable

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout


class WaitHelper:
    def __init__(self, page: Page, logger: logging.Logger | None = None):
        self.page = page
        self.logger = logger or logging.getLogger(__name__)

    def wait_for(self, state: str, timeout: int) -> None:
        try:
            self.page.wait_for_load_state(state, timeout=timeout)
        except PlaywrightTimeout:
            self.logger.debug("Wait for %s timed out after %dms", state, timeout)
        except Exception as e:
            self.logger.debug("Error waiting for %s: %s", state, e)

    def pause(self, timeout: int) -> None:
        try:
            self.page.wait_for_timeout(timeout)
        except Exception as e:
            self.logger.debug("Error during pause: %s", e)

    def wait_condition(self, condition: Callable[[], bool], attempts: int, delay_ms: int) -> bool:
        for _ in range(attempts):
            try:
                if condition():
                    return True
            except Exception as e:
                self.logger.debug("Condition check failed: %s", e)
            self.pause(delay_ms)
        return False

