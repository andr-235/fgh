import logging
from typing import Any

from playwright.sync_api import CDPSession, Page

from .config import MaxConfig


class WebSocketInterceptor:
    def __init__(self, page: Page, config: MaxConfig, logger: logging.Logger | None = None):
        self.page = page
        self.config = config
        self.logger = logger or logging.getLogger(__name__)
        self.ws_messages: list[dict[str, Any]] = []
        self._cdp_session: CDPSession | None = None

    def setup(self) -> None:
        """Настраивает перехват WebSocket сообщений через CDP."""
        try:
            self._cdp_session = self.page.context.new_cdp_session(self.page)
            self._cdp_session.send("Network.enable")
            self._cdp_session.on("Network.webSocketFrameReceived", self._handle_received)
            self._cdp_session.on("Network.webSocketFrameSent", self._handle_sent)
            self.logger.debug("Max: перехват WebSocket сообщений настроен через CDP")
        except Exception as e:
            self.logger.warning(f"Max: не удалось настроить перехват WebSocket: {e}")

    def _handle_received(self, params: dict[str, Any]) -> None:
        """Обработчик входящих WebSocket сообщений."""
        try:
            response = params.get("response", {})
            payload = response.get("payloadData", "")
            if payload:
                self.ws_messages.append({
                    "type": "received",
                    "payload": payload,
                    "timestamp": params.get("timestamp", 0),
                })
                if len(payload) > 1000:
                    self.logger.debug(
                        f"Max: WebSocket получено ({len(payload)} байт): "
                        f"{payload[:500]}... (обрезано, полное сообщение сохранено)"
                    )
                else:
                    self.logger.debug(f"Max: WebSocket получено ({len(payload)} байт): {payload}")
        except Exception as e:
            self.logger.debug(f"Max: ошибка при обработке входящего WebSocket: {e}")

    def _handle_sent(self, params: dict[str, Any]) -> None:
        """Обработчик исходящих WebSocket сообщений."""
        try:
            response = params.get("response", {})
            payload = response.get("payloadData", "")
            if payload:
                self.ws_messages.append({
                    "type": "sent",
                    "payload": payload,
                    "timestamp": params.get("timestamp", 0),
                })
                if len(payload) > 1000:
                    self.logger.debug(
                        f"Max: WebSocket отправлено ({len(payload)} байт): "
                        f"{payload[:500]}... (обрезано, полное сообщение сохранено)"
                    )
                else:
                    self.logger.debug(f"Max: WebSocket отправлено ({len(payload)} байт): {payload}")
        except Exception as e:
            self.logger.debug(f"Max: ошибка при обработке исходящего WebSocket: {e}")

    def get_messages(self) -> list[dict[str, Any]]:
        """Возвращает список перехваченных сообщений."""
        return self.ws_messages.copy()

    def clear_messages(self) -> None:
        """Очищает список сообщений."""
        self.ws_messages.clear()

