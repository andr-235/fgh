import logging
from typing import Any, Optional, TypedDict

from playwright.sync_api import Locator, Page

from .config import MaxConfig
from .element_finder import ElementFinder
from .image_loader import ImageLoader
from .user_id_extractor import UserIdExtractor
from .wait_helper import WaitHelper


class ContactResult(TypedDict):
    name: Optional[str]
    avatar_data: Optional[bytes]
    found: bool
    user_id: Optional[str]


class ContactInfoExtractor:
    def __init__(
        self,
        page: Page,
        finder: ElementFinder,
        loader: ImageLoader,
        waiter: WaitHelper,
        user_id_extractor: UserIdExtractor,
        config: MaxConfig,
        logger: logging.Logger | None = None,
    ):
        self.page = page
        self.finder = finder
        self.loader = loader
        self.waiter = waiter
        self.user_id_extractor = user_id_extractor
        self.config = config
        self.logger = logger or logging.getLogger(__name__)

    def extract_name(self, contact_text: str) -> Optional[str]:
        """Извлекает имя из текста контакта."""
        if not contact_text:
            return None

        lines = [l.strip() for l in contact_text.split('\n') if l.strip()]
        if lines:
            name = lines[0]
            skip_patterns = [":", "сегодня", "вчера", "онлайн", "был"]
            if not any(p in name.lower() for p in skip_patterns):
                return name
            elif len(lines) > 1:
                return lines[1]
        return None

    def extract_avatar(self) -> Optional[bytes]:
        """Извлекает аватар из открытого профиля."""
        try:
            avatar_info = self.page.evaluate("""
                () => {
                    const selectors = [
                        'img[class*="avatar"][src*="http"]',
                        'img[class*="profile"][src*="http"]',
                        'img[alt*="фото"][src*="http"]',
                        'img[alt*="avatar"][src*="http"]',
                    ];
                    
                    for (const sel of selectors) {
                        const imgs = document.querySelectorAll(sel);
                        for (const img of imgs) {
                            const rect = img.getBoundingClientRect();
                            if (rect.width >= 50 && rect.height >= 50) {
                                return { src: img.src, width: rect.width, height: rect.height };
                            }
                        }
                    }
                    
                    const allImgs = document.querySelectorAll('img[src*="http"]');
                    let largest = null;
                    let maxSize = 0;
                    
                    for (const img of allImgs) {
                        const rect = img.getBoundingClientRect();
                        const size = rect.width * rect.height;
                        if (size > maxSize && rect.width >= 50 && rect.height >= 50) {
                            maxSize = size;
                            largest = { src: img.src, width: rect.width, height: rect.height };
                        }
                    }
                    
                    return largest;
                }
            """)

            if avatar_info and avatar_info.get('src'):
                self.logger.debug(
                    f"Max: найдено фото {avatar_info['width']}x{avatar_info['height']}"
                )
                avatar_src = avatar_info['src']
                return self.loader.from_src(avatar_src)

            return None
        except Exception as e:
            self.logger.debug(f"Max: ошибка при извлечении аватара: {e}")
            return None

    def extract(self, contact: Optional[Locator], phone: str, url_before: str) -> ContactResult:
        """Извлекает информацию о контакте."""
        result: ContactResult = {
            "name": None,
            "avatar_data": None,
            "found": True,
            "user_id": None,
        }

        contact_text = ""
        if contact:
            try:
                contact_text = contact.text_content() or ""
            except Exception as e:
                self.logger.debug(f"Max: ошибка при получении текста контакта: {e}")

        if contact:
            user_id = self.user_id_extractor.extract_from_element(contact)
            if user_id:
                result["user_id"] = user_id
                self.logger.debug(f"Max: ID извлечен из элемента: {user_id}")

        if contact:
            try:
                contact.click()
                self.waiter.pause(self.config.timeouts.long)
            except Exception as e:
                self.logger.debug(f"Max: ошибка при клике на контакт: {e}")

        url_after = self.page.url
        if url_after != url_before:
            url_id = self.user_id_extractor.extract_from_url()
            if url_id:
                result["user_id"] = url_id
                self.logger.debug(f"Max: ID извлечен из URL после клика: {url_id}")

        if not result["user_id"]:
            ws_id = self.user_id_extractor.extract_from_websocket(phone)
            if ws_id:
                result["user_id"] = ws_id
                self.logger.debug(f"Max: ID извлечен из WebSocket: {ws_id}")

        result["name"] = self.extract_name(contact_text)
        result["avatar_data"] = self.extract_avatar()

        if result["user_id"]:
            self.logger.info(f"Max: ID пользователя: {result['user_id']}")
        else:
            self.logger.warning("Max: не удалось извлечь ID пользователя")

        return result

