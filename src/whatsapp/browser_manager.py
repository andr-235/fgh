from pathlib import Path
from typing import Any, Optional, Type

from playwright.sync_api import BrowserContext, Page, Playwright, sync_playwright

from .config import WhatsAppConfig


class BrowserManager:
    def __init__(self, storage_dir: Path, config: WhatsAppConfig):
        self.storage_dir = storage_dir
        self.user_data_dir = storage_dir / "whatsapp_profile"
        self.config = config
        self.playwright: Optional[Playwright] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

    def __enter__(self) -> "BrowserManager":
        self.start()
        return self

    def __exit__(self, exc_type: Optional[Type[BaseException]], exc: Optional[BaseException], tb: Optional[Any]) -> None:
        self.stop()

    def start(self) -> None:
        self.playwright = sync_playwright().start()
        self.user_data_dir.mkdir(parents=True, exist_ok=True)
        
        launch_args = list(self.config.browser.launch_args)
        context_options: dict[str, Any] = {
            "headless": False,
            "args": launch_args,
            "chromium_sandbox": False,
            "viewport": {
                "width": self.config.browser.viewport_width,
                "height": self.config.browser.viewport_height,
            },
            "user_agent": self.config.browser.user_agent,
            "locale": self.config.browser.locale,
            "timezone_id": self.config.browser.timezone,
        }
        
        self.context = self.playwright.chromium.launch_persistent_context(
            user_data_dir=str(self.user_data_dir),
            **context_options,
        )
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self._disable_automation()

    def stop(self) -> None:
        if self.context:
            self.context.close()
        if self.playwright:
            self.playwright.stop()

    def save_session(self) -> None:
        """Сохраняет состояние сессии в файл."""
        if not self.context:
            return
        session_file = self.storage_dir / "whatsapp_session.json"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.context.storage_state(path=str(session_file))

    def _disable_automation(self) -> None:
        if not self.page:
            return
        self.page.add_init_script(
            """
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['ru-RU','ru','en-US','en'] });
            window.chrome = { runtime: {} };
            """
        )
