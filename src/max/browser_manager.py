import json
import logging
from pathlib import Path
from typing import Any, Optional, Type

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from .config import MaxConfig


class BrowserManager:
    def __init__(self, storage_dir: Path, config: MaxConfig, playwright_instance: Optional[Playwright] = None):
        self.storage_dir = storage_dir
        self.session_file = storage_dir / "max_session.json"
        self.config = config
        self.playwright: Optional[Playwright] = playwright_instance
        self.owns_playwright = playwright_instance is None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.logger = logging.getLogger(__name__)

    def __enter__(self) -> "BrowserManager":
        self.start()
        return self

    def __exit__(self, exc_type: Optional[Type[BaseException]], exc: Optional[BaseException], tb: Optional[Any]) -> None:
        self.stop()

    def start(self) -> None:
        if self.playwright is None:
            self.playwright = sync_playwright().start()
            self.owns_playwright = True

        self.browser = self.playwright.chromium.launch(
            headless=False,
            args=list(self.config.browser.launch_args),
            chromium_sandbox=False,
        )

        context_options: dict[str, Any] = {
            "viewport": {
                "width": self.config.browser.viewport_width,
                "height": self.config.browser.viewport_height,
            },
            "user_agent": self.config.browser.user_agent,
            "locale": self.config.browser.locale,
            "timezone_id": self.config.browser.timezone,
        }

        if self.session_file.exists():
            try:
                file_size = self.session_file.stat().st_size
                if file_size < self.config.websocket.min_session_file_size:
                    self.logger.warning(
                        f"Файл сессии Max слишком маленький ({file_size} байт), удаляем"
                    )
                    self.session_file.unlink()
                else:
                    with open(self.session_file, 'r', encoding='utf-8') as f:
                        session_data = json.load(f)
                        if session_data.get('cookies'):
                            self.logger.info(
                                f"Загрузка сессии Max из {self.session_file} ({file_size} байт)"
                            )
                            context_options["storage_state"] = str(self.session_file)
            except Exception as e:
                self.logger.warning(f"Ошибка при проверке сессии Max: {e}")

        self.context = self.browser.new_context(**context_options)
        self.page = self.context.new_page()
        self._disable_automation()

    def stop(self) -> None:
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright and self.owns_playwright:
            self.playwright.stop()

    def save_session(self) -> None:
        """Сохраняет состояние сессии в файл."""
        if not self.context:
            return
        try:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            self.context.storage_state(path=str(self.session_file))
            file_size = self.session_file.stat().st_size if self.session_file.exists() else 0
            self.logger.info(f"Max: сессия сохранена ({file_size} байт)")
        except Exception as e:
            self.logger.warning(f"Max: не удалось сохранить сессию: {e}")

    def _disable_automation(self) -> None:
        if not self.page:
            return
        self.page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['ru-RU', 'ru', 'en-US', 'en'] });
            window.chrome = { runtime: {} };
        """)

