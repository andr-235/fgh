import logging
from typing import Optional

from playwright.sync_api import Locator, Page

from .config import WhatsAppConfig
from .element_finder import ElementFinder
from .phone_normalizer import PhoneNormalizer
from .wait_helper import WaitHelper


class ContactSearcher:
    def __init__(self, page: Page, finder: ElementFinder, waiter: WaitHelper, config: WhatsAppConfig, logger: logging.Logger | None = None):
        self.page = page
        self.finder = finder
        self.waiter = waiter
        self.config = config
        self.logger = logger or logging.getLogger(__name__)

    def _find_search_input(self) -> Optional[Locator]:
        return self.finder.find_first(self.config.selectors.search_fields, timeout=self.config.timeouts.long)

    def search(self, phone: str) -> list[Locator]:
        search_input = self._find_search_input()
        if not search_input:
            return []
        search_input.click()
        try:
            search_input.fill("")
        except Exception as e:
            self.logger.debug("Failed to clear search input: %s", e)
        self.waiter.pause(self.config.timeouts.short)
        search_input.type(phone, delay=50)
        self.waiter.pause(self.config.timeouts.medium)
        contacts = self.finder.find_all_visible(self.config.selectors.contacts, timeout=500)
        return contacts

    def match_contact(self, contacts: list[Locator], phone: str) -> Optional[Locator]:
        variants = PhoneNormalizer.variants(phone)
        for contact in contacts:
            try:
                text = contact.text_content() or ""
                clean = PhoneNormalizer.normalize(text)
                if any(v in clean for v in variants):
                    return contact
            except Exception as e:
                self.logger.debug("Failed to extract contact text: %s", e)
                continue
        return None


