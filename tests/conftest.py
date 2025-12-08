import json
from pathlib import Path
from unittest.mock import MagicMock, Mock
from typing import Any

import pytest


@pytest.fixture
def temp_storage_dir(tmp_path: Path) -> Path:
    """Временная директория для хранения сессий."""
    return tmp_path / "storage"


@pytest.fixture
def mock_playwright():
    """Мок для sync_playwright."""
    playwright = MagicMock()
    playwright.chromium = MagicMock()
    return playwright


@pytest.fixture
def mock_browser(mock_playwright):
    """Мок для Browser."""
    browser = MagicMock()
    mock_playwright.chromium.launch.return_value = browser
    return browser


@pytest.fixture
def mock_context(mock_browser):
    """Мок для BrowserContext."""
    context = MagicMock()
    mock_browser.new_context.return_value = context
    context.new_cdp_session = MagicMock()
    return context


@pytest.fixture
def mock_page(mock_context):
    """Мок для Page."""
    page = MagicMock()
    mock_context.new_page.return_value = page
    page.url = "https://web.whatsapp.com"
    page.context = mock_context
    return page


@pytest.fixture
def mock_locator():
    """Фабрика для создания моков Locator."""
    def _create_locator(
        is_visible: bool = True,
        text_content: str = "",
        get_attribute: dict[str, str] | None = None,
        all_return: list | None = None,
        click_ok: bool = True,
        fill_ok: bool = True,
        type_ok: bool = True,
    ):
        locator = MagicMock()
        locator.is_visible.return_value = is_visible
        locator.text_content.return_value = text_content
        locator.get_attribute = lambda attr: (get_attribute or {}).get(attr, "")
        locator.all.return_value = all_return or []
        locator.first = locator
        locator.locator.return_value = locator
        
        if click_ok:
            locator.click.return_value = None
        else:
            locator.click.side_effect = Exception("Click failed")
            
        if fill_ok:
            locator.fill.return_value = None
        else:
            locator.fill.side_effect = Exception("Fill failed")
            
        if type_ok:
            locator.type.return_value = None
        else:
            locator.type.side_effect = Exception("Type failed")
            
        locator.press.return_value = None
        locator.inner_text.return_value = text_content
        locator.inner_html.return_value = f"<div>{text_content}</div>"
        locator.element_handle.return_value = MagicMock()
        locator.screenshot.return_value = b"fake_image_data"
        
        return locator
    return _create_locator


@pytest.fixture
def valid_session_file(temp_storage_dir: Path) -> Path:
    """Создает валидный файл сессии."""
    session_file = temp_storage_dir / "whatsapp_session.json"
    temp_storage_dir.mkdir(parents=True, exist_ok=True)
    
    session_data = {
        "cookies": [
            {
                "name": "test_cookie",
                "value": "test_value",
                "domain": ".whatsapp.com",
                "path": "/",
            }
        ],
        "origins": []
    }
    
    with open(session_file, 'w', encoding='utf-8') as f:
        json.dump(session_data, f)
    
    return session_file


@pytest.fixture
def invalid_session_file(temp_storage_dir: Path) -> Path:
    """Создает невалидный файл сессии (маленький размер)."""
    session_file = temp_storage_dir / "whatsapp_session.json"
    temp_storage_dir.mkdir(parents=True, exist_ok=True)
    
    with open(session_file, 'w', encoding='utf-8') as f:
        f.write("{}")
    
    return session_file


@pytest.fixture
def empty_session_file(temp_storage_dir: Path) -> Path:
    """Создает файл сессии без cookies."""
    session_file = temp_storage_dir / "whatsapp_session.json"
    temp_storage_dir.mkdir(parents=True, exist_ok=True)
    
    session_data = {"cookies": [], "origins": []}
    
    with open(session_file, 'w', encoding='utf-8') as f:
        json.dump(session_data, f)
    
    return session_file


@pytest.fixture
def max_valid_session_file(temp_storage_dir: Path) -> Path:
    """Создает валидный файл сессии для Max."""
    session_file = temp_storage_dir / "max_session.json"
    temp_storage_dir.mkdir(parents=True, exist_ok=True)

    session_data = {
        "cookies": [
            {
                "name": "max_cookie",
                "value": "max_value",
                "domain": ".max.ru",
                "path": "/",
                "expires": "1735689600",
                "httpOnly": True,
            }
        ],
        "origins": []
    }

    with open(session_file, 'w', encoding='utf-8') as f:
        json.dump(session_data, f)

    return session_file


@pytest.fixture
def max_invalid_session_file(temp_storage_dir: Path) -> Path:
    """Создает невалидный файл сессии Max (маленький размер)."""
    session_file = temp_storage_dir / "max_session.json"
    temp_storage_dir.mkdir(parents=True, exist_ok=True)

    with open(session_file, 'w', encoding='utf-8') as f:
        f.write("{}")

    return session_file


@pytest.fixture
def max_empty_session_file(temp_storage_dir: Path) -> Path:
    """Создает файл сессии Max без cookies."""
    session_file = temp_storage_dir / "max_session.json"
    temp_storage_dir.mkdir(parents=True, exist_ok=True)

    session_data = {"cookies": [], "origins": []}

    with open(session_file, 'w', encoding='utf-8') as f:
        json.dump(session_data, f)

    return session_file


@pytest.fixture
def mock_cdp_session():
    """Мок для CDP сессии."""
    cdp = MagicMock()
    cdp.send.return_value = None
    return cdp




