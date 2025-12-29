# Path: simplectl/tests_legacy/test_ssherlock_selenium_environment.py
# Description: Validate Selenium test environment bootstrap utilities.
"""Tests for the shared Selenium testing environment helpers."""

import importlib
from unittest import TestCase, mock

from .selenium_environment_setup import configure_selenium_environment

configure_selenium_environment()


class SeleniumEnvironmentTests(TestCase):
    """Validate the Selenium test environment helper behavior."""

    def test_start_and_stop_manage_singleton_driver(self) -> None:
        """Ensure the Selenium environment reuses and resets the shared driver."""
        module = importlib.import_module("tests.selenium_tests.base")
        importlib.reload(module)

        with (
            mock.patch.object(module.webdriver, "Chrome", autospec=True) as chrome_cls,
            mock.patch.object(module, "WebDriverWait", autospec=True) as wait_cls,
        ):
            chrome_instance = mock.Mock()
            chrome_instance.quit = mock.Mock()
            wait_instance = mock.Mock()
            chrome_cls.return_value = chrome_instance
            wait_cls.return_value = wait_instance

            driver, wait = module.SeleniumTestEnvironment.start(
                browser="chrome",
                headless=True,
            )
            self.assertIs(driver, chrome_instance)
            self.assertIs(wait, wait_instance)
            chrome_cls.assert_called_once()
            wait_cls.assert_called_once_with(
                chrome_instance,
                module.DEFAULT_WAIT_TIMEOUT,
            )

            chrome_cls.reset_mock()
            wait_cls.reset_mock()

            same_driver, same_wait = module.SeleniumTestEnvironment.start(
                browser="chrome",
                headless=True,
            )
            self.assertIs(same_driver, driver)
            self.assertIs(same_wait, wait)
            chrome_cls.assert_not_called()
            wait_cls.assert_not_called()

            module.SeleniumTestEnvironment.stop()
            chrome_instance.quit.assert_called_once_with()

        # After stopping, a new driver should be created on the next start call.
        importlib.reload(module)
        with (
            mock.patch.object(module.webdriver, "Chrome", autospec=True) as chrome_cls,
            mock.patch.object(module, "WebDriverWait", autospec=True) as wait_cls,
        ):
            chrome_instance = mock.Mock()
            chrome_instance.quit = mock.Mock()
            wait_instance = mock.Mock()
            chrome_cls.return_value = chrome_instance
            wait_cls.return_value = wait_instance

            module.SeleniumTestEnvironment.start(browser="chrome", headless=True)
            chrome_cls.assert_called_once()
            wait_cls.assert_called_once()
