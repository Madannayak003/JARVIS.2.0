import time
import unittest
from unittest.mock import Mock, patch

from skills.browser.browser_controller import BrowserWorker
from skills.browser.navigation import NavigationEngine


class BrowserNavigationTests(unittest.TestCase):
    def setUp(self):
        self.navigation = NavigationEngine()

    def test_google_url_is_normalized_and_open_result_is_returned(self):
        browser = Mock()
        browser.open.return_value = True
        with patch("skills.browser.navigation.browser", browser):
            result = self.navigation.open("https://www.google.com")

        self.assertTrue(result)
        browser.open.assert_called_once_with("https://www.google.com")

    def test_youtube_url_is_normalized_without_changing_valid_https(self):
        browser = Mock()
        browser.open.return_value = True
        with patch("skills.browser.navigation.browser", browser):
            result = self.navigation.open("www.youtube.com")

        self.assertTrue(result)
        browser.open.assert_called_once_with("https://www.youtube.com")

    def test_valid_http_url_is_preserved(self):
        browser = Mock()
        browser.open.return_value = True
        with patch("skills.browser.navigation.browser", browser):
            self.navigation.open("http://localhost:3000/page")

        browser.open.assert_called_once_with("http://localhost:3000/page")

    def test_failed_browser_launch_is_not_reported_as_success(self):
        browser = Mock()
        browser.open.return_value = False
        with patch("skills.browser.navigation.browser", browser):
            result = self.navigation.open("https://www.google.com")

        self.assertFalse(result)

    def test_worker_exceptions_are_propagated(self):
        worker = BrowserWorker(operation_timeout_seconds=1.0)
        try:
            with self.assertRaisesRegex(RuntimeError, "launch failed"):
                worker.run(lambda: (_ for _ in ()).throw(RuntimeError("launch failed")))
        finally:
            worker.shutdown()

    def test_worker_timeout_is_bounded(self):
        worker = BrowserWorker(operation_timeout_seconds=0.01)
        try:
            started = time.monotonic()
            with self.assertRaises(TimeoutError):
                worker.run(lambda: time.sleep(0.2))
            self.assertLess(time.monotonic() - started, 0.15)
        finally:
            worker.shutdown()


if __name__ == "__main__":
    unittest.main()
