# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownLambdaType=false
import base64
import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, Mock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from max.authentication import AuthenticationManager  # type: ignore[import]
from max.browser_manager import BrowserManager  # type: ignore[import]
from max.config import MaxConfig  # type: ignore[import]
from max.contact_info import ContactInfoExtractor  # type: ignore[import]
from max.contact_searcher import ContactSearcher  # type: ignore[import]
from max.element_finder import ElementFinder  # type: ignore[import]
from max.image_loader import ImageLoader  # type: ignore[import]
from max.max_checker import MaxChecker  # type: ignore[import]
from max.phone_normalizer import PhoneNormalizer  # type: ignore[import]
from max.user_id_extractor import UserIdExtractor  # type: ignore[import]
from max.wait_helper import WaitHelper  # type: ignore[import]
from max.websocket_interceptor import WebSocketInterceptor  # type: ignore[import]


def test_phone_normalizer() -> None:
    cases = [
        ("+7 (999) 123-45-67", "79991234567"),
        ("", ""),
        ("abc", ""),
        ("Phone: +7-999-123-45-67!", "79991234567"),
    ]
    for src, expected in cases:
        assert PhoneNormalizer.normalize(src) == expected
    assert "79991234567" in PhoneNormalizer.variants("+7 999 123 45 67")
    assert PhoneNormalizer.collect("+7 999", "8-800", "") == ["7999", "8800"]


@patch("max.max_checker.BrowserManager")
def test_max_checker(mock_manager_cls: Any, temp_storage_dir: Path) -> None:
    manager = MagicMock()
    manager.page = MagicMock()
    mock_manager_cls.return_value = manager
    checker = MaxChecker(temp_storage_dir)
    checker.manager.save_session = Mock()
    checker.__enter__()
    with patch("max.max_checker.AuthenticationManager.ensure_authenticated", return_value=True):
        assert checker.ensure_authenticated() is True
    checker.manager.save_session.assert_called_once()
    checker.__exit__(None, None, None)
    assert MaxChecker(temp_storage_dir).check_number("+7999") is None


def test_searcher_and_finder(mock_page: Any, mock_locator: Any) -> None:
    loc = mock_locator(text_content="7999")
    searcher = ContactSearcher(mock_page, ElementFinder(mock_page), WaitHelper(mock_page), MaxConfig())
    assert searcher.match_contact([loc], "+7999") == loc
    mock_page.locator.return_value.first = loc
    finder = ElementFinder(mock_page)
    assert finder.find_first([".a"]) == loc
    mock_page.locator.return_value.all.return_value = [loc]
    assert finder.find_all_visible([".a"]) == [loc]
    mock_page.evaluate.return_value = True
    auth = AuthenticationManager(mock_page, finder, WaitHelper(mock_page), MaxConfig())
    helper = WaitHelper(mock_page)
    assert helper.wait_condition(lambda: True, attempts=2, delay_ms=1) and auth._check_authentication()
    assert helper.wait_condition(lambda: False, attempts=1, delay_ms=1) is False


@patch("max.browser_manager.sync_playwright")
def test_browser_manager(mock_sync: Any, temp_storage_dir: Path, max_valid_session_file: Path) -> None:
    pl = MagicMock()
    mock_sync.return_value.start.return_value = pl
    browser = MagicMock()
    context = MagicMock()
    page = MagicMock()
    pl.chromium.launch.return_value = browser
    browser.new_context.return_value = context
    context.new_page.return_value = page
    mgr = BrowserManager(temp_storage_dir, MaxConfig())
    mgr.start()
    mgr.save_session()
    assert mgr.page == page
    context.storage_state.assert_called_once()
def test_contact_info_extractor(mock_page: Any, mock_locator: Any) -> None:
    assert ImageLoader(mock_page).from_src("data:image/png;base64," + base64.b64encode(b"abc").decode()) == b"abc"
    loader = MagicMock(spec=ImageLoader)
    loader.from_src.return_value = None
    user_extractor = MagicMock(spec=UserIdExtractor)
    user_extractor.extract_from_element.return_value = "123"
    user_extractor.extract_from_url.return_value = None
    user_extractor.extract_from_websocket.return_value = None
    extractor = ContactInfoExtractor(mock_page, ElementFinder(mock_page), loader, WaitHelper(mock_page), user_extractor, MaxConfig())
    loc = mock_locator(text_content="User\n7999")
    res = extractor.extract(loc, "+7999", "https://web.max.ru/")
    assert res["user_id"] == "123"


def test_user_id_extractor(mock_page: Any, mock_locator: Any, mock_cdp_session: Any) -> None:
    mock_page.url = "https://web.max.ru/123456"
    extractor = UserIdExtractor(mock_page, MagicMock(), MaxConfig())
    assert extractor.extract_from_url() == "123456"
    loc = mock_locator()
    mock_page.evaluate.return_value = "777777"
    assert extractor.extract_from_element(loc) == "777777"
    ws = MagicMock()
    payload = json.dumps({"opcode": 68, "payload": {"query": "7999", "result": [{"id": 111111}]}})
    ws.get_messages.return_value = [{"payload": payload}]
    extractor = UserIdExtractor(mock_page, ws, MaxConfig())
    assert extractor.extract_from_websocket("+7999") == "111111"
    mock_page.context.new_cdp_session.return_value = mock_cdp_session
    interceptor = WebSocketInterceptor(mock_page, MaxConfig())
    interceptor.setup()
    interceptor._handle_received({"response": {"payloadData": "data"}})
    assert interceptor.get_messages()[0]["payload"] == "data"
    interceptor.clear_messages()
    assert interceptor.get_messages() == []

