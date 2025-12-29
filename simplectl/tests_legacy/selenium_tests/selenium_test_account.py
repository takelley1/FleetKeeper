# Path: simplectl/tests_legacy/selenium_tests/selenium_test_account.py
# Description: Validate account management Selenium flows including credential updates and deletion.
"""Account management Selenium tests."""

from __future__ import annotations

import unittest

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions
from tests.selenium_tests import locators
from tests.selenium_tests.base import (
    SELENIUM_AVAILABLE,
    BaseSeleniumTestCase,
    _new_unique,
)


@unittest.skipUnless(SELENIUM_AVAILABLE, "Selenium is not available")
class AccountTests(BaseSeleniumTestCase):
    """Cover account update and validation flows."""

    def test_account_settings(self) -> None:
        """Test that a user can change their email and password."""
        self._login_via_ui(self.username, self.password)
        self.click(By.ID, "accountButton")
        self.click_locator(locators.NAV_SETTINGS_LINK)
        self.wait.until(expected_conditions.url_contains("/account/"))
        self.assert_text_present("Account")

        new_email = f"new-{self.email}"
        self.type(By.ID, "new_email", new_email)
        self.click_locator(locators.ACCOUNT_CHANGE_EMAIL_SUBMIT)
        self.wait.until(expected_conditions.url_contains("/account/"))
        self.assert_text_present("Account")
        self._dismiss_account_success_popup()

        new_password = self.password + "X"
        self.type(By.ID, "new_password", new_password)
        self.type(By.ID, "confirm_password", new_password)
        self.click_locator(locators.ACCOUNT_CHANGE_PASSWORD_SUBMIT)
        self.assert_text_present("Account")
        self._dismiss_account_success_popup()

        self._logout_via_ui()
        self.wait.until(expected_conditions.url_to_be(f"{self.live_server_url}/"))

        self._login_via_ui(self.username, new_password)
        self.assert_text_present("Home")

        self.click(By.ID, "accountButton")
        self.click_locator(locators.NAV_SETTINGS_LINK)
        self.wait.until(expected_conditions.url_contains("/account/"))
        self.assert_text_present(new_email)

    def test_change_password_validation(self) -> None:
        """Change password should show validation errors for mismatch and weak passwords."""
        self.driver.delete_all_cookies()
        username = _new_unique("pwd-validate-user")
        email = f"{username}@example.com"
        password = "ValidPassw0rd!"
        self._sign_up_via_ui(username, email, password)
        self._verify_user_email(username)
        self._login_via_ui(username, password)

        self.click(By.ID, "accountButton")
        self.click_locator(locators.NAV_SETTINGS_LINK)
        self.wait.until(expected_conditions.url_contains("/account/"))

        self.type(By.ID, "new_password", "10s10sd10ssssssjdh011adksasjdk")
        self.type(By.ID, "confirm_password", "DifferentPassw0rd!")
        self.click_locator(locators.ACCOUNT_CHANGE_PASSWORD_SUBMIT)
        self.assert_text_present("Passwords do not match.")

        self.type(By.ID, "new_password", "short")
        self.type(By.ID, "confirm_password", "short")
        self.click_locator(locators.ACCOUNT_CHANGE_PASSWORD_SUBMIT)
        self.assert_text_present("too short")

    def test_account_deletion_flow(self) -> None:
        """User can delete their account and is redirected; login should then fail."""
        self.driver.delete_all_cookies()
        username = _new_unique("delete-user")
        email = f"{username}@example.com"
        password = "An0therVal1dPass!"
        self._sign_up_via_ui(username, email, password)
        self._verify_user_email(username)
        self._login_via_ui(username, password)

        self.go("/account/")
        self.click_locator(locators.ACCOUNT_DELETE_TRIGGER)
        self.click_locator(locators.ACCOUNT_DELETE_CONFIRM)
        self.wait.until(expected_conditions.url_to_be(f"{self.live_server_url}/"))

        self.wait.until(
            expected_conditions.presence_of_element_located(locators.NAV_LOGIN_LINK)
        )
        self.click_locator(locators.NAV_LOGIN_LINK)
        self.wait.until(expected_conditions.url_contains("/accounts/login/"))
        self.type(By.ID, "username", username)
        self.type(By.ID, "password", password)
        self.click_locator(locators.LOGIN_SUBMIT_BUTTON)
        self.wait.until(expected_conditions.url_contains("/accounts/login/"))
        self.assert_text_present("Invalid username or password.")
