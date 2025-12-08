import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, Mock, patch, call

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from whatsapp import WhatsAppChecker
from whatsapp.phone_normalizer import PhoneNormalizer


class TestPhoneNormalizer:
    """Тесты PhoneNormalizer."""

    def test_normalize_removes_non_digits(self):
        assert PhoneNormalizer.normalize("+7 (999) 123-45-67") == "79991234567"

    def test_normalize_empty_string(self):
        assert PhoneNormalizer.normalize("") == ""

    def test_normalize_only_letters(self):
        assert PhoneNormalizer.normalize("abc") == ""

    def test_normalize_mixed(self):
        assert PhoneNormalizer.normalize("Phone: +7-999-123-45-67!") == "79991234567"

    def test_variants_full_number(self):
        result = PhoneNormalizer.variants("+7 999 123 45 67")
        assert "79991234567" in result
        assert "9991234567" in result

    def test_variants_short_number(self):
        result = PhoneNormalizer.variants("12345")
        assert "12345" in result

    def test_variants_empty(self):
        result = PhoneNormalizer.variants("")
        assert result == []

    def test_collect_multiple_phones(self):
        result = PhoneNormalizer.collect("+7 999 111", "8-800-555", "")
        assert "7999111" in result
        assert "8800555" in result
        assert len(result) == 2

    def test_collect_duplicates_removed(self):
        result = PhoneNormalizer.collect("79991234567", "+7 999 123 45 67")
        assert len(result) == 1

    def test_collect_empty_inputs(self):
        result = PhoneNormalizer.collect("", None, "")
        assert result == []


class TestWhatsAppCheckerInit:
    """Тесты инициализации WhatsAppChecker."""

    def test_init(self, temp_storage_dir: Path):
        """Тест базовой инициализации."""
        checker = WhatsAppChecker(temp_storage_dir)

        assert checker.config is not None
        assert checker.manager is not None
        assert checker.page is None
        assert checker._finder is None
        assert checker._waiter is None
        assert checker._loader is None


class TestWhatsAppCheckerContextManager:
    """Тесты контекстного менеджера."""

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_enter_without_session(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест __enter__ без существующей сессии."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        checker = WhatsAppChecker(temp_storage_dir)
        result = checker.__enter__()

        assert result == checker
        assert checker.page == mock_page
        mock_playwright.chromium.launch.assert_called_once()
        mock_browser.new_context.assert_called_once()
        mock_context.new_page.assert_called_once()
        mock_page.add_init_script.assert_called_once()

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_enter_with_valid_session(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        valid_session_file: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест __enter__ с валидной сессией."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()

        call_args = mock_browser.new_context.call_args
        assert 'storage_state' in call_args.kwargs
        assert str(valid_session_file) in call_args.kwargs['storage_state']

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_enter_with_invalid_session(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        invalid_session_file: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест __enter__ с невалидной сессией (маленький файл)."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()

        call_args = mock_browser.new_context.call_args
        assert 'storage_state' not in call_args.kwargs

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_exit(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест __exit__."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()
        checker.__exit__(None, None, None)

        mock_context.close.assert_called_once()
        mock_browser.close.assert_called_once()
        mock_playwright.stop.assert_called_once()


class TestEnsureAuthenticated:
    """Тесты метода ensure_authenticated."""

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_ensure_authenticated_success(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест успешной авторизации с валидной сессией."""
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        mock_page.url = "https://web.whatsapp.com"

        qr_locator = MagicMock()
        qr_locator.is_visible.side_effect = PlaywrightTimeout("no QR")
        side_locator = MagicMock()
        side_locator.is_visible.return_value = True

        def locator_side_effect(selector):
            loc = MagicMock()
            if "data-ref" in selector or "QR" in selector:
                loc.first = qr_locator
            else:
                loc.first = side_locator
            return loc

        mock_page.locator.side_effect = locator_side_effect
        mock_page.wait_for_load_state.return_value = None
        mock_page.wait_for_timeout.return_value = None
        mock_context.pages = [mock_page]
        mock_playwright.chromium.launch_persistent_context.return_value = mock_context

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()
        checker.manager.save_session = Mock()

        result = checker.ensure_authenticated()

        assert result is True
        mock_page.goto.assert_called_once_with(
            "https://web.whatsapp.com",
            timeout=60000,
            wait_until="domcontentloaded"
        )
        checker.manager.save_session.assert_called_once()

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_ensure_authenticated_qr_visible(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест когда виден QR-код - не авторизован."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        mock_page.url = "https://web.whatsapp.com"
        qr_locator = MagicMock()
        qr_locator.is_visible.return_value = True
        mock_page.locator.return_value.first = qr_locator

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()

        result = checker.ensure_authenticated()

        assert result is False

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_ensure_authenticated_post_logout(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест обработки post_logout URL."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        mock_page.url = "https://web.whatsapp.com/post_logout"

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()

        result = checker.ensure_authenticated()

        assert result is False

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_ensure_authenticated_no_page(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path
    ):
        """Тест без запущенного браузера."""
        checker = WhatsAppChecker(temp_storage_dir)

        result = checker.ensure_authenticated()

        assert result is False

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_ensure_authenticated_save_session_error(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест обработки ошибки при сохранении сессии."""
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        mock_sync_playwright.return_value.start.return_value = mock_playwright
        mock_context.pages = [mock_page]
        mock_playwright.chromium.launch_persistent_context.return_value = mock_context

        mock_page.url = "https://web.whatsapp.com"

        qr_locator = MagicMock()
        qr_locator.is_visible.side_effect = PlaywrightTimeout("no QR")
        side_locator = MagicMock()
        side_locator.is_visible.return_value = True

        def locator_side_effect(selector):
            loc = MagicMock()
            if "data-ref" in selector or "QR" in selector or "qr" in selector.lower():
                loc.first = qr_locator
            elif "side" in selector.lower() or 'id="side"' in selector:
                loc.first = side_locator
            else:
                loc.first = qr_locator
            return loc

        mock_page.locator.side_effect = locator_side_effect
        mock_page.wait_for_load_state.return_value = None
        mock_page.wait_for_timeout.return_value = None

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()
        checker.manager.save_session = Mock(side_effect=Exception("Ошибка сохранения сессии"))

        result = checker.ensure_authenticated()

        assert result is True
        checker.manager.save_session.assert_called_once()


class TestCheckNumber:
    """Тесты метода check_number."""

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_check_number_not_authenticated(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        """Тест когда не авторизован."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright
        mock_page.url = "https://web.whatsapp.com"
        mock_page.locator.return_value.first.is_visible.return_value = False

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()
        checker.ensure_authenticated = Mock(return_value=False)

        result = checker.check_number("+79991234567")

        assert result == {"found": False}

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_check_number_no_contacts_found(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page,
        mock_locator
    ):
        """Тест когда контакты не найдены."""
        mock_sync_playwright.return_value.start.return_value = mock_playwright
        mock_page.url = "https://web.whatsapp.com"
        mock_page.locator.return_value.first.is_visible.return_value = False
        mock_page.locator.return_value.all.return_value = []

        checker = WhatsAppChecker(temp_storage_dir)
        checker.__enter__()
        checker.ensure_authenticated = Mock(return_value=True)

        result = checker.check_number("+79991234567")

        assert result == {"found": False}

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_check_number_no_page(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path
    ):
        """Тест без запущенного браузера."""
        checker = WhatsAppChecker(temp_storage_dir)

        result = checker.check_number("+79991234567")

        assert result is None


class TestBrowserManager:
    """Тесты BrowserManager."""

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_start_creates_page(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        from whatsapp.browser_manager import BrowserManager
        from whatsapp.config import WhatsAppConfig

        manager = BrowserManager(temp_storage_dir, WhatsAppConfig())
        manager.start()

        assert manager.page == mock_page
        assert manager.context == mock_context
        assert manager.browser == mock_browser

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_stop_closes_resources(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        mock_sync_playwright.return_value.start.return_value = mock_playwright

        from whatsapp.browser_manager import BrowserManager
        from whatsapp.config import WhatsAppConfig

        manager = BrowserManager(temp_storage_dir, WhatsAppConfig())
        manager.start()
        manager.stop()

        mock_context.close.assert_called_once()
        mock_browser.close.assert_called_once()
        mock_playwright.stop.assert_called_once()

    @patch('whatsapp.browser_manager.sync_playwright')
    def test_save_session(
        self,
        mock_sync_playwright,
        temp_storage_dir: Path,
        mock_playwright,
        mock_browser,
        mock_context,
        mock_page
    ):
        mock_sync_playwright.return_value.start.return_value = mock_playwright
        mock_context.pages = [mock_page]
        mock_playwright.chromium.launch_persistent_context.return_value = mock_context

        from whatsapp.browser_manager import BrowserManager
        from whatsapp.config import WhatsAppConfig

        manager = BrowserManager(temp_storage_dir, WhatsAppConfig())
        manager.start()
        manager.save_session()

        mock_context.storage_state.assert_called_once()

    def test_save_session_no_context(self, temp_storage_dir: Path):
        from whatsapp.browser_manager import BrowserManager
        from whatsapp.config import WhatsAppConfig

        manager = BrowserManager(temp_storage_dir, WhatsAppConfig())
        manager.save_session()


class TestElementFinder:
    """Тесты ElementFinder."""

    def test_find_first_found(self, mock_page):
        from whatsapp.element_finder import ElementFinder

        mock_locator = MagicMock()
        mock_locator.is_visible.return_value = True
        mock_page.locator.return_value.first = mock_locator

        finder = ElementFinder(mock_page)
        result = finder.find_first(["div.test"], timeout=100)

        assert result == mock_locator

    def test_find_first_not_found(self, mock_page):
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        from whatsapp.element_finder import ElementFinder

        mock_page.locator.return_value.first.is_visible.side_effect = PlaywrightTimeout("timeout")

        finder = ElementFinder(mock_page)
        result = finder.find_first(["div.test"], timeout=100)

        assert result is None

    def test_find_all_visible(self, mock_page):
        from whatsapp.element_finder import ElementFinder

        mock_loc1 = MagicMock()
        mock_loc1.is_visible.return_value = True
        mock_loc2 = MagicMock()
        mock_loc2.is_visible.return_value = False
        mock_page.locator.return_value.all.return_value = [mock_loc1, mock_loc2]

        finder = ElementFinder(mock_page)
        result = finder.find_all_visible(["div.test"], timeout=100)

        assert len(result) == 1
        assert result[0] == mock_loc1


class TestWaitHelper:
    """Тесты WaitHelper."""

    def test_wait_for_success(self, mock_page):
        from whatsapp.wait_helper import WaitHelper

        waiter = WaitHelper(mock_page)
        waiter.wait_for("networkidle", 1000)

        mock_page.wait_for_load_state.assert_called_once_with("networkidle", timeout=1000)

    def test_wait_for_timeout(self, mock_page):
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
        from whatsapp.wait_helper import WaitHelper

        mock_page.wait_for_load_state.side_effect = PlaywrightTimeout("timeout")

        waiter = WaitHelper(mock_page)
        waiter.wait_for("networkidle", 100)

    def test_pause(self, mock_page):
        from whatsapp.wait_helper import WaitHelper

        waiter = WaitHelper(mock_page)
        waiter.pause(500)

        mock_page.wait_for_timeout.assert_called_once_with(500)

    def test_wait_condition_success(self, mock_page):
        from whatsapp.wait_helper import WaitHelper

        waiter = WaitHelper(mock_page)
        result = waiter.wait_condition(lambda: True, attempts=3, delay_ms=10)

        assert result is True

    def test_wait_condition_fail(self, mock_page):
        from whatsapp.wait_helper import WaitHelper

        waiter = WaitHelper(mock_page)
        result = waiter.wait_condition(lambda: False, attempts=2, delay_ms=10)

        assert result is False


class TestImageLoader:
    """Тесты ImageLoader."""

    def test_from_src_base64(self, mock_page):
        from whatsapp.image_loader import ImageLoader
        import base64

        data = b"test_image_data"
        encoded = base64.b64encode(data).decode()
        src = f"data:image/png;base64,{encoded}"

        loader = ImageLoader(mock_page)
        result = loader.from_src(src)

        assert result == data

    def test_from_src_empty(self, mock_page):
        from whatsapp.image_loader import ImageLoader

        loader = ImageLoader(mock_page)

        assert loader.from_src("") is None
        assert loader.from_src("data:,") is None

    def test_from_src_http(self, mock_page):
        from whatsapp.image_loader import ImageLoader

        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.body.return_value = b"image_data"
        mock_page.request.get.return_value = mock_response

        loader = ImageLoader(mock_page)
        result = loader.from_src("https://example.com/image.png")

        assert result == b"image_data"

    def test_from_src_blob_not_supported(self, mock_page):
        from whatsapp.image_loader import ImageLoader

        loader = ImageLoader(mock_page)
        result = loader.from_src("blob:https://example.com/123")

        assert result is None

    def test_from_element_with_src(self, mock_page):
        from whatsapp.image_loader import ImageLoader
        import base64

        data = b"test"
        encoded = base64.b64encode(data).decode()

        mock_elem = MagicMock()
        mock_elem.is_visible.return_value = True
        mock_elem.get_attribute.return_value = f"data:image/png;base64,{encoded}"
        mock_page.locator.return_value.first = mock_elem

        loader = ImageLoader(mock_page)
        result = loader.from_element("img.test", timeout=100)

        assert result == data

    def test_from_element_screenshot_fallback(self, mock_page):
        from whatsapp.image_loader import ImageLoader

        mock_elem = MagicMock()
        mock_elem.is_visible.return_value = True
        mock_elem.get_attribute.return_value = None
        mock_elem.screenshot.return_value = b"screenshot_data"
        mock_page.locator.return_value.first = mock_elem

        loader = ImageLoader(mock_page)
        result = loader.from_element("img.test", timeout=100)

        assert result == b"screenshot_data"

