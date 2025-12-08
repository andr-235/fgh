import logging
from typing import Optional

from playwright.sync_api import Locator, Page

from .config import MaxConfig
from .element_finder import ElementFinder
from .phone_normalizer import PhoneNormalizer
from .wait_helper import WaitHelper


class ContactSearcher:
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

    def open_contacts_section(self) -> None:
        """Открывает раздел 'Контакты'."""
        for selector in self.config.selectors.contacts_button:
            try:
                contacts_btn = self.page.locator(selector).first
                if contacts_btn.is_visible(timeout=2000):
                    self.logger.debug(f"Max: найдена кнопка Контакты через {selector}")
                    contacts_btn.click()
                    self.waiter.pause(self.config.timeouts.short)
                    self.logger.debug("Max: открыт раздел Контакты")
                    return
            except Exception as e:
                self.logger.debug(f"Max: ошибка при поиске кнопки Контакты через {selector}: {e}")
                continue

    def find_search_input(self) -> Optional[Locator]:
        """Находит поле поиска."""
        return self.finder.find_first(self.config.selectors.search_fields, timeout=self.config.timeouts.medium)

    def search(self, phone: str) -> list[Locator]:
        """Выполняет поиск контакта по номеру."""
        self.open_contacts_section()
        
        search_input = self.find_search_input()
        if not search_input:
            self.logger.warning("Max: поле поиска не найдено")
            return []

        try:
            search_input.click()
            self.waiter.pause(self.config.timeouts.short)
            search_input.fill("")
            self.waiter.pause(self.config.timeouts.short)
        except Exception as e:
            self.logger.debug(f"Max: ошибка при очистке поля поиска: {e}")

        self.logger.debug(f"Max: вводим номер в поиск: {phone}")
        search_input.fill(phone)
        self.waiter.pause(self.config.timeouts.medium)

        contacts = self.finder.find_all_visible(self.config.selectors.contacts, timeout=500)
        if contacts:
            self.logger.debug(f"Max: найдено {len(contacts)} контактов")
        return contacts

    def match_contact(self, contacts: list[Locator], phone: str) -> Optional[Locator]:
        """Находит контакт, соответствующий номеру."""
        variants = PhoneNormalizer.variants(phone)
        phone_clean = PhoneNormalizer.normalize(phone)
        phone_last_10 = phone_clean[-10:] if len(phone_clean) >= 10 else phone_clean

        for contact in contacts[:5]:
            try:
                contact_text = contact.text_content() or ""
                contact_clean = PhoneNormalizer.normalize(contact_text)

                matches = (
                    any(v in contact_clean for v in variants)
                    or phone_clean in contact_clean
                    or phone_last_10 in contact_clean
                    or (len(phone_clean) >= 9 and phone_clean[-9:] in contact_clean)
                    or (len(phone_clean) >= 8 and phone_clean[-8:] in contact_clean)
                )

                if matches:
                    self.logger.info("Max: найден контакт по номеру!")
                    return contact
            except Exception as e:
                self.logger.debug(f"Max: ошибка при проверке контакта: {e}")
                continue

        return self._find_contact_in_attributes(contacts, phone_clean, phone_last_10)

    def _find_contact_in_attributes(self, contacts: list[Locator], phone_clean: str, phone_last_10: str) -> Optional[Locator]:
        """Ищет контакт по атрибутам элемента."""
        for contact in contacts:
            try:
                contact_text = contact.text_content() or ""
                contact_clean_text = PhoneNormalizer.normalize(contact_text)

                if phone_clean in contact_clean_text or phone_last_10 in contact_clean_text:
                    self.logger.debug(f"Max: найден контакт с номером в тексте: {contact_text[:100]}")
                    return contact

                try:
                    href = contact.get_attribute("href") or ""
                    onclick = contact.get_attribute("onclick") or ""
                    data_attrs = contact.evaluate("""
                        (el) => {
                            const attrs = {};
                            for (let attr of el.attributes) {
                                attrs[attr.name] = attr.value;
                            }
                            return attrs;
                        }
                    """) or {}

                    all_attrs = str(href) + str(onclick) + str(data_attrs)
                    if phone_clean in all_attrs or phone_last_10 in all_attrs:
                        self.logger.debug(f"Max: найден контакт с номером в атрибутах: {contact_text[:100]}")
                        return contact
                except Exception as e:
                    self.logger.debug(f"Max: ошибка при проверке атрибутов: {e}")
            except Exception as e:
                self.logger.debug(f"Max: ошибка при проверке контакта: {e}")
                continue

        return None

