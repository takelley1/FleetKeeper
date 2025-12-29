# Path: simplectl/tests_legacy/selenium_tests/selenium_test_authentication.py
# Description: Validate authentication, navigation, and email verification Selenium flows.
"""Authentication and navigation Selenium tests."""

from __future__ import annotations

import unittest

from django.contrib.auth.models import User
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions
from simplectl_server.models import (
    BastionHost,
    Credential,
    LlmApi,
    TargetHost,
)
from simplectl_server.views.account import EMAIL_VERIFICATION_REQUIRED_MESSAGE
from tests.selenium_tests import locators
from tests.selenium_tests.base import (
    SELENIUM_AVAILABLE,
    BaseSeleniumTestCase,
    _new_unique,
)


@unittest.skipUnless(SELENIUM_AVAILABLE, "Selenium is not available")
class AuthenticationTests(BaseSeleniumTestCase):
    """Cover signup, login, and related navigation flows."""

    def test_signup_and_login(self) -> None:
        """Test that a new user sees verification prompt and can log in after verification."""
        username = _new_unique("signup-user")
        email = f"{username}@example.com"
        password = "ValidPassw0rd!"
        self._sign_up_via_ui(username, email, password)
        self.wait.until(expected_conditions.url_contains("/email_verification_pending"))
        self.assert_text_present("Verify your email")
        self.assert_text_present(
            "Check your email for the verification link to finish onboarding.",
        )
        self.wait_for_input_value(By.ID, "verification-email", email)

        self._verify_user_email(username)

        self._login_via_ui(username, password)
        self.assert_text_present("Dashboard")

    def test_auth_redirect_when_logged_out(self) -> None:
        """Visiting a protected URL when logged out should redirect to login."""
        self.driver.delete_all_cookies()
        self.go("/credential_list")
        self.wait.until(expected_conditions.url_contains("/accounts/login/"))

    def test_signup_password_mismatch(self) -> None:
        """Sign up should fail when passwords do not match."""
        self.driver.delete_all_cookies()
        username = _new_unique("user-mismatch")
        email = f"{username}@example.com"
        self._submit_signup_form(
            username,
            email,
            "ValidPassw0rd!",
            confirm="DifferentPassw0rd!",
        )
        self.wait.until(expected_conditions.url_contains("/signup"))
        self.assert_text_present("The two password fields didn't match.")
        self.wait.until(
            expected_conditions.presence_of_element_located(locators.SIGNUP_FORM)
        )

    def test_signup_duplicate_username(self) -> None:
        """Sign up should fail if username already exists."""
        self.driver.delete_all_cookies()
        existing = _new_unique("dupeuser")
        User.objects.create_user(existing, f"{existing}@example.com", "StrongPassw0rd!")

        self.go("/signup/")
        self.type(By.ID, "username", existing)
        self.type(By.ID, "email", f"{existing}+new@example.com")
        self.type(By.ID, "password1", "ValidPassw0rd!")
        self.type(By.ID, "password2", "ValidPassw0rd!")
        self.click_locator(locators.SIGNUP_SUBMIT_BUTTON)
        self.wait.until(expected_conditions.url_contains("/signup"))
        self.assert_text_present("A user with that username already exists.")
        self.wait.until(
            expected_conditions.presence_of_element_located(locators.SIGNUP_FORM)
        )

    def test_signup_password_too_short(self) -> None:
        """Sign up should fail when password is shorter than 12 characters."""
        self.driver.delete_all_cookies()
        username = _new_unique("shortpw")
        email = f"{username}@example.com"
        password = "short123!"
        self._submit_signup_form(username, email, password)
        self.wait.until(expected_conditions.url_contains("/signup"))
        self.assert_text_present("at least 12 characters")

    def test_signup_password_too_long(self) -> None:
        """Sign up should fail when password is longer than 256 characters."""
        self.driver.delete_all_cookies()
        username = _new_unique("longpw")
        email = f"{username}@example.com"
        password = "Abc123!x" * 40
        self._submit_signup_form(username, email, password)
        self.wait.until(expected_conditions.url_contains("/signup"))
        self.assert_text_present("Password cannot be longer than 256 characters.")

    def test_login_invalid_credentials(self) -> None:
        """Login should fail with invalid credentials."""
        self.driver.delete_all_cookies()
        self.go("/accounts/login/")
        self.type(By.ID, "username", "not-a-user")
        self.type(By.ID, "password", "wrong-password")
        self.click_locator(locators.LOGIN_SUBMIT_BUTTON)
        self.wait.until(expected_conditions.url_contains("/accounts/login/"))
        self.assert_text_present("Invalid username or password.")

    def test_login_requires_verified_email(self) -> None:
        """Login should prompt for verification when the account email is unverified."""
        username = _new_unique("unverified-user")
        email = f"{username}@example.com"
        password = "ValidPassw0rd!"
        User.objects.create_user(
            username=username,
            password=password,
            email=email,
        )

        self.go("/accounts/login/")
        self.type(By.ID, "username", username)
        self.type(By.ID, "password", password)
        self.click_locator(locators.LOGIN_SUBMIT_BUTTON)

        self.wait.until(expected_conditions.url_contains("/accounts/login/"))
        self.assert_text_present(EMAIL_VERIFICATION_REQUIRED_MESSAGE)
        self.wait.until(
            expected_conditions.presence_of_element_located(locators.LOGIN_FORM)
        )

    def test_signup_cancel_navigates_to_landing(self) -> None:
        """Cancel on the signup page should navigate to the landing page."""
        self.driver.delete_all_cookies()
        self.go("/signup/")
        self.click_locator(locators.SIGNUP_CANCEL_LINK)
        self.wait.until(expected_conditions.url_to_be(f"{self.live_server_url}/"))

    def test_login_cancel_navigates_to_landing(self) -> None:
        """Cancel on the login page should navigate to the landing page."""
        self.driver.delete_all_cookies()
        self.go("/accounts/login/")
        self.click_locator(locators.LOGIN_CANCEL_LINK)
        self.wait.until(expected_conditions.url_to_be(f"{self.live_server_url}/"))

    def test_logo_navigation_logged_in(self) -> None:
        """Logo should navigate to dashboard when authenticated."""
        self.driver.delete_all_cookies()
        username = _new_unique("logo-user")
        email = f"{username}@example.com"
        password = "VeryStr0ngPass!"
        self._sign_up_via_ui(username, email, password)
        self._verify_user_email(username)
        self._login_via_ui(username, password)

        self.go("/bastion_host_list")
        self.click(By.CSS_SELECTOR, "a[aria-label='Go to dashboard']")
        self.wait.until(expected_conditions.url_contains("/home"))

    def test_logo_navigation_logged_out(self) -> None:
        """Logo should navigate to landing when not authenticated."""
        self.driver.delete_all_cookies()
        self.go("/")
        self.click(By.CSS_SELECTOR, "a[aria-label='Simplectl home']")
        self.wait.until(expected_conditions.url_to_be(f"{self.live_server_url}/"))

    def test_signup_duplicate_username_via_ui_flow(self) -> None:
        """Sign up twice with the same username and verify the UI rejects the duplicate."""
        self.driver.delete_all_cookies()
        username = _new_unique("dupeflow")
        email = f"{username}@example.com"
        password = "ValidPassw0rd!"

        self._sign_up_via_ui(username, email, password)
        self.wait.until(expected_conditions.url_contains("/email_verification_pending"))

        self._submit_signup_form(
            username,
            f"{username}+second@example.com",
            password,
        )
        self.wait.until(expected_conditions.url_contains("/signup"))
        self.assert_text_present("already exists")

    def test_object_isolation_between_users(self) -> None:
        """Ensure objects created by one user are not visible to another user."""
        self.driver.delete_all_cookies()

        user1 = _new_unique("iso-user1")
        email1 = f"{user1}@example.com"
        password1 = "ValidPassw0rd!"
        user1_obj = User.objects.create_user(
            username=user1,
            password=password1,
            email=email1,
        )
        self._verify_user_email(user1)
        self._login_via_ui(user1, password1)

        credential_name = _new_unique("iso-cred")
        credential = Credential.objects.create(
            user=user1_obj,
            credential_name=credential_name,
            username="ubuntu",
            password="10s10sd10ssssssjdh011adksasjdk",
            credential_type=Credential.CREDENTIAL_TYPE_PASSWORD,
        )
        llm_base_url = _new_unique("https://api.iso.example.com/v1")
        llm_api = LlmApi.objects.create(
            user=user1_obj,
            base_url=llm_base_url,
            api_key="key-abc",
        )
        bastion_hostname = _new_unique("iso-bastion.example.com")
        bastion = BastionHost.objects.create(
            user=user1_obj,
            hostname=bastion_hostname,
            port=22,
        )
        target_hostname = _new_unique("iso-target.example.com")
        target_host = TargetHost.objects.create(
            user=user1_obj,
            hostname=target_hostname,
            port=22,
        )

        self._logout_via_ui()

        user2 = _new_unique("iso-user2")
        email2 = f"{user2}@example.com"
        password2 = "ValidPassw0rd!"
        User.objects.create_user(
            username=user2,
            password=password2,
            email=email2,
        )
        self._verify_user_email(user2)
        self._login_via_ui(user2, password2)

        for list_url, text in [
            ("/credential_list", credential.credential_name),
            ("/llm_api_list", llm_api.base_url),
            ("/bastion_host_list", bastion.hostname),
            ("/target_host_list", target_host.hostname),
        ]:
            self._assert_not_present_in_list(list_url, text)
