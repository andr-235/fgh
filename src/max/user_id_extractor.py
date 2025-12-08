import json
import logging
import re
from typing import Any, Optional

from playwright.sync_api import Locator, Page

from .config import MaxConfig
from .phone_normalizer import PhoneNormalizer
from .websocket_interceptor import WebSocketInterceptor


class UserIdExtractor:
    def __init__(
        self,
        page: Page,
        ws_interceptor: WebSocketInterceptor,
        config: MaxConfig,
        logger: logging.Logger | None = None,
    ):
        self.page = page
        self.ws_interceptor = ws_interceptor
        self.config = config
        self.logger = logger or logging.getLogger(__name__)

    def extract_from_url(self) -> Optional[str]:
        """Извлекает ID пользователя из текущего URL."""
        try:
            url = self.page.url
            if "web.max.ru/" in url:
                parts = url.split("web.max.ru/")
                if len(parts) > 1:
                    path = parts[1].split("?")[0].split("#")[0].strip()
                    if path and path.isdigit():
                        return path
            return None
        except Exception as e:
            self.logger.debug(f"Max: ошибка при извлечении ID из URL: {e}")
            return None

    def extract_from_element(self, element: Locator) -> Optional[str]:
        """Извлекает ID пользователя из DOM элемента контакта."""
        try:
            user_id = self.page.evaluate("""
                (element) => {
                    const dataAttrs = ['data-user-id', 'data-id', 'data-userid', 'data-user'];
                    for (const attr of dataAttrs) {
                        const value = element.getAttribute(attr);
                        if (value && /^\\d+$/.test(value)) {
                            return value;
                        }
                    }
                    
                    const links = element.querySelectorAll('a[href]');
                    for (const link of links) {
                        const href = link.getAttribute('href');
                        if (href) {
                            const match = href.match(/\\/(\\d+)(?:\\?|#|$)/);
                            if (match && match[1]) {
                                return match[1];
                            }
                        }
                    }
                    
                    if (element.dataset) {
                        for (const key in element.dataset) {
                            const value = element.dataset[key];
                            if (value && /^\\d+$/.test(value)) {
                                return value;
                            }
                        }
                    }
                    
                    const onclick = element.getAttribute('onclick');
                    if (onclick) {
                        const match = onclick.match(/\\/(\\d+)/);
                        if (match && match[1]) {
                            return match[1];
                        }
                    }
                    
                    return null;
                }
            """, element)
            return user_id if user_id else None
        except Exception as e:
            self.logger.debug(f"Max: ошибка при извлечении ID из элемента: {e}")
            return None

    def extract_from_websocket(self, phone: str) -> Optional[str]:
        """Извлекает ID пользователя из WebSocket сообщений."""
        try:
            phone_clean = PhoneNormalizer.normalize(phone)
            messages = self.ws_interceptor.get_messages()
            
            search_query_index = self._find_search_query_index(messages, phone)
            search_range = (
                messages[search_query_index:]
                if search_query_index >= 0
                else messages[-self.config.websocket.search_messages_limit:]
            )
            
            self.logger.debug(
                f"Max: Ищем ID в {len(search_range)} сообщениях после поиска (индекс {search_query_index})"
            )
            
            found_ids = []
            
            for msg in search_range:
                payload = msg.get("payload", "")
                if not payload:
                    continue
                
                user_id = self._extract_from_payload(payload, phone_clean, search_query_index >= 0)
                if user_id:
                    return user_id
            
            if found_ids:
                self.logger.debug(f"Max: Найдено {len(found_ids)} потенциальных ID: {found_ids}")
            else:
                self.logger.debug("Max: ID не найден в WebSocket сообщениях после поиска")
            
            return None
        except Exception as e:
            self.logger.debug(f"Max: ошибка при извлечении ID из WebSocket: {e}")
            return None

    def _find_search_query_index(self, messages: list[dict[str, Any]], phone: str) -> int:
        """Находит индекс последнего поискового запроса с номером."""
        search_query_index = -1
        for i, msg in enumerate(messages):
            payload = msg.get("payload", "")
            if payload and phone in payload:
                try:
                    data = json.loads(payload)
                    if (
                        data.get("opcode") in self.config.websocket.search_opcodes
                        and phone in str(data.get("payload", {}).get("query", ""))
                    ):
                        search_query_index = i
                        self.logger.debug(f"Max: Найден поисковый запрос на индексе {i}")
                        break
                except (json.JSONDecodeError, ValueError):
                    pass
        return search_query_index

    def _extract_from_payload(self, payload: str, phone_clean: str, after_search: bool) -> Optional[str]:
        """Извлекает ID из payload сообщения."""
        try:
            data = json.loads(payload)
            opcode = data.get("opcode")
            payload_data = data.get("payload", {})
            
            if opcode in self.config.websocket.search_opcodes and isinstance(payload_data, dict):
                result_list = payload_data.get("result", [])
                if isinstance(result_list, list) and result_list:
                    first_result = result_list[0]
                    if isinstance(first_result, dict):
                        if self._contact_matches_phone(first_result, phone_clean):
                            user_id = self._extract_id_from_contact(first_result)
                            if user_id:
                                self.logger.debug(
                                    f"Max: ID найден в результате поиска (opcode {opcode}): {user_id}"
                                )
                                return user_id
            
            if opcode in self.config.websocket.contact_opcodes and isinstance(payload_data, dict):
                contacts = payload_data.get("contacts", [])
                if isinstance(contacts, list):
                    for contact in contacts:
                        if isinstance(contact, dict) and self._contact_matches_phone(contact, phone_clean):
                            user_id = self._extract_id_from_contact(contact)
                            if user_id:
                                self.logger.debug(f"Max: ID найден в контакте (opcode {opcode}): {user_id}")
                                return user_id
            
            if opcode == self.config.websocket.contact_data_opcode and isinstance(payload_data, dict):
                contact_data = payload_data.get("contact", {})
                if isinstance(contact_data, dict):
                    matches = self._contact_matches_phone(contact_data, phone_clean)
                    if matches:
                        user_id = self._extract_id_from_contact(contact_data)
                        if user_id:
                            self.logger.debug(f"Max: ID найден в данных контакта (opcode 131): {user_id}")
                            return user_id
                    elif after_search:
                        user_id = self._extract_id_from_contact(contact_data)
                        if user_id:
                            ws_messages = self.ws_interceptor.get_messages()
                            search_range = ws_messages[-self.config.websocket.search_messages_limit:]
                            opcode_131_count = sum(
                                1
                                for m in search_range
                                if m.get("payload", "").find('"opcode":131') >= 0
                            )
                            if opcode_131_count == 1:
                                self.logger.debug(
                                    f"Max: Возвращаем ID {user_id} из единственного opcode 131 после поиска"
                                )
                                return user_id
            
            if after_search:
                user_id = self._find_id_in_structure(data, phone_clean)
                if user_id:
                    self.logger.debug(f"Max: ID найден в WebSocket сообщении (общий поиск): {user_id}")
                    return user_id
            
        except (json.JSONDecodeError, ValueError):
            return self._extract_from_text(payload, phone_clean)
        except Exception as e:
            self.logger.debug(f"Max: ошибка при извлечении из payload: {e}")
        
        return None

    def _extract_from_text(self, payload: str, phone_clean: str) -> Optional[str]:
        """Извлекает ID из текста payload с помощью regex."""
        patterns = [
            r'["\']userId["\']\s*:\s*["\']?(\d{6,})',
            r'["\']user_id["\']\s*:\s*["\']?(\d{6,})',
            r'["\']id["\']\s*:\s*["\']?(\d{6,})',
            r'/(\d{6,})',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, payload, re.IGNORECASE)
            for match in matches:
                if match and match.isdigit() and phone_clean not in match:
                    if len(match) >= self.config.websocket.min_user_id_length:
                        self.logger.debug(f"Max: ID найден в WebSocket (regex): {match}")
                        return match
        return None

    def _find_id_in_structure(self, obj: Any, phone_clean: str, path: str = "") -> Optional[str]:
        """Рекурсивно ищет ID в структуре данных."""
        if isinstance(obj, dict):
            for key, value in obj.items():
                key_lower = key.lower()
                if any(id_key in key_lower for id_key in ["userid", "user_id", "contactid", "contact_id", "id"]):
                    if isinstance(value, (int, str)):
                        val_str = str(value)
                        if (
                            val_str.isdigit()
                            and self.config.websocket.min_user_id_length
                            <= len(val_str)
                            <= self.config.websocket.max_user_id_length
                            and phone_clean not in val_str
                        ):
                            self.logger.debug(f"Max: Найден потенциальный ID {val_str} в {path}.{key}")
                            return val_str
                result = self._find_id_in_structure(value, phone_clean, f"{path}.{key}")
                if result:
                    return result
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                result = self._find_id_in_structure(item, phone_clean, f"{path}[{i}]")
                if result:
                    return result
        return None

    def _contact_matches_phone(self, contact: dict, phone_clean: str) -> bool:
        """Проверяет, соответствует ли контакт номеру телефона."""
        if not isinstance(contact, dict):
            return False
        
        phone_fields = ["phone", "phoneNumber", "phone_number", "tel", "mobile"]
        for field in phone_fields:
            if field in contact:
                contact_phone = PhoneNormalizer.normalize(str(contact[field]))
                if phone_clean in contact_phone or contact_phone in phone_clean:
                    return True
        
        try:
            contact_str = json.dumps(contact, default=str)
            contact_phone_clean = PhoneNormalizer.normalize(contact_str)
            if phone_clean in contact_phone_clean:
                return True
        except Exception:
            pass
        
        return False

    def _extract_id_from_contact(self, contact: dict) -> Optional[str]:
        """Извлекает ID из контакта."""
        id_keys = ["id", "userId", "user_id", "contactId", "contact_id"]
        for id_key in id_keys:
            if id_key in contact:
                val = contact[id_key]
                val_str = str(val)
                if (
                    val_str.isdigit()
                    and len(val_str) >= self.config.websocket.min_user_id_length
                ):
                    return val_str
        return None

