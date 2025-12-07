from dataclasses import dataclass

PHONE_SUFFIX_LENGTH = 10


@dataclass(frozen=True)
class Timeouts:
    short: int = 1000
    medium: int = 3000
    long: int = 5000
    network: int = 15000
    navigation: int = 60000
    qr_wait: int = 300000


@dataclass(frozen=True)
class Urls:
    base: str = "https://web.whatsapp.com"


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
    qr: str = 'div[data-ref], canvas[aria-label*="QR"], canvas[data-ref], canvas[data-ref*="QR"]'
    side_panel: str = 'div[id="side"]'
    chat_list: str = 'div[data-testid="chatlist"]'
    search_fields: tuple[str, ...] = (
        'div[role="textbox"][contenteditable="true"][data-tab="3"]',
        'div[aria-label="Текстовое поле поиска"][contenteditable="true"]',
        'div[role="textbox"][contenteditable="true"][aria-label*="поиск"]',
        'div[aria-label*="Текстовое поле поиска"]',
        'div[id="side"] div[contenteditable="true"]',
        'div[contenteditable="true"][data-tab="3"]',
        'div[role="textbox"][contenteditable="true"]',
        'div[contenteditable="true"]',
    )
    contacts: tuple[str, ...] = (
        'div[class*="_ak72"]',
        'div[role="listitem"]',
        'div[data-testid="cell-frame-container"]',
        'div[data-testid="chat"]',
        'div[class*="chat"]',
        'div[class*="x1n2onr6"]',
    )
    info_panel: tuple[str, ...] = (
        'div[data-testid="drawer-right"]',
        'div[role="complementary"]',
        'aside',
        'div[class*="drawer"]',
    )
    profile_button: str = 'div[role="button"][title*="профиля"], div[role="button"][title*="Profile"]'
    menu_button: str = 'header button[aria-label*="меню"], header button[aria-label*="Menu"], header [data-testid="menu"]'
    contact_info_menu: str = (
        'div[role="menuitem"]:has-text("Информация"), '
        'div[role="menuitem"]:has-text("Данные"), '
        'div[role="menuitem"]:has-text("Contact info")'
    )
    header_avatar: str = "header img"
    header_name: str = "header span[title]"
    profile_photo_button: str = 'div[role="button"][aria-label*="фото"] img, div[role="button"][aria-label="Посмотреть фото"] img'
    pps_img: str = 'img[src*="pps.whatsapp.net"]'


@dataclass(frozen=True)
class WhatsAppConfig:
    timeouts: Timeouts = Timeouts()
    urls: Urls = Urls()
    browser: BrowserSettings = BrowserSettings()
    selectors: Selectors = Selectors()

