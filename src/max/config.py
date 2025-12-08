from dataclasses import dataclass

PHONE_SUFFIX_LENGTH = 10


@dataclass(frozen=True)
class Timeouts:
    short: int = 500
    medium: int = 2000
    long: int = 5000
    network: int = 30000
    navigation: int = 60000
    auth_wait: int = 300000  # 5 минут
    auth_check_interval: int = 5000  # 5 секунд
    auth_check_attempts: int = 60  # 60 попыток по 5 секунд = 5 минут


@dataclass(frozen=True)
class Urls:
    base: str = "https://web.max.ru/"


@dataclass(frozen=True)
class BrowserSettings:
    viewport_width: int = 1920
    viewport_height: int = 1080
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    locale: str = "ru-RU"
    timezone: str = "Europe/Moscow"
    launch_args: tuple[str, ...] = (
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--disable-dev-shm-usage",
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--disable-extensions",
        "--window-size=1920,1080",
    )


@dataclass(frozen=True)
class Selectors:
    contacts_button: tuple[str, ...] = (
        'button:has-text("Контакты")',
        'div:has-text("Контакты")',
        '[aria-label*="Контакты"]',
        '[title*="Контакты"]',
        'a:has-text("Контакты")',
        'span:has-text("Контакты")',
    )
    search_fields: tuple[str, ...] = (
        'input[type="search"]',
        'input[placeholder*="Поиск"]',
        'input[placeholder*="поиск"]',
        'input[placeholder*="Search"]',
        '[contenteditable="true"][data-placeholder*="Поиск"]',
    )
    contacts: tuple[str, ...] = (
        'div[class*="search-result"]',
        'div[class*="dialog"]',
        'div[class*="chat-item"]',
        'div[class*="user-item"]',
        'div[role="listitem"]',
        'li[class*="contact"]',
    )
    avatar: tuple[str, ...] = (
        'img[class*="avatar"][src*="http"]',
        'img[class*="profile"][src*="http"]',
        'img[alt*="фото"][src*="http"]',
        'img[alt*="avatar"][src*="http"]',
    )


@dataclass(frozen=True)
class WebSocketConfig:
    min_session_file_size: int = 100
    search_opcodes: tuple[int, ...] = (68, 60)
    contact_opcodes: tuple[int, ...] = (32, 35)
    contact_data_opcode: int = 131
    min_user_id_length: int = 6
    max_user_id_length: int = 9
    search_messages_limit: int = 100


@dataclass(frozen=True)
class MaxConfig:
    timeouts: Timeouts = Timeouts()
    urls: Urls = Urls()
    browser: BrowserSettings = BrowserSettings()
    selectors: Selectors = Selectors()
    websocket: WebSocketConfig = WebSocketConfig()

