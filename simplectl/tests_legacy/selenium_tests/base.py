# Path: simplectl/tests_legacy/selenium_tests/base.py
# Description: Provide Selenium base test infrastructure and reusable UI helpers.
"""Shared Selenium testing utilities, environment management, and base classes."""

from __future__ import annotations

import atexit
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime
from types import SimpleNamespace
from typing import Any

from django.contrib.auth.models import User
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from simplectl_server.models import BastionHost, Credential, Job, LlmApi, TargetHost
from simplectl_server.services import onboarding
from tests.selenium_tests import locators

try:
    from selenium import webdriver
    from selenium.common.exceptions import (
        ElementClickInterceptedException,
        ElementNotInteractableException,
        NoSuchElementException,
        StaleElementReferenceException,
        TimeoutException,
    )
    from selenium.webdriver.common.by import By
    from selenium.webdriver.remote.webdriver import WebDriver
    from selenium.webdriver.remote.webelement import WebElement
    from selenium.webdriver.support import expected_conditions
    from selenium.webdriver.support.ui import Select, WebDriverWait

    SELENIUM_AVAILABLE = True
except ImportError:  # pragma: no cover - allows running without Selenium locally
    SELENIUM_AVAILABLE = False

    class _SeleniumPlaceholderError(Exception):
        """Fallback base exception when Selenium is unavailable."""

    def _placeholder(name: str) -> type[Exception]:
        return type(name, (_SeleniumPlaceholderError,), {})

    WebDriver = Any  # type: ignore[assignment]
    WebElement = Any  # type: ignore[assignment]
    WebDriverWait = Any  # type: ignore[assignment]
    Select = Any  # type: ignore[assignment]
    expected_conditions = Any  # type: ignore[assignment]
    By = Any  # type: ignore[assignment]
    ElementClickInterceptedException = _placeholder("ElementClickInterceptedException")
    ElementNotInteractableException = _placeholder("ElementNotInteractableException")
    NoSuchElementException = _placeholder("NoSuchElementException")
    StaleElementReferenceException = _placeholder("StaleElementReferenceException")
    TimeoutException = _placeholder("TimeoutException")
    webdriver = SimpleNamespace()  # type: ignore[assignment]


class SeleniumUnavailableError(RuntimeError):
    """Raised when Selenium dependencies are not installed."""

    def __init__(self) -> None:
        """Initialize the exception with the default availability message."""
        super().__init__("Selenium is not available")


DEFAULT_PAGE_LOAD_TIMEOUT = 30
DEFAULT_WAIT_TIMEOUT = 20
DEFAULT_WINDOW_SIZE = (1920, 1080)

logger = logging.getLogger(__name__)


def _new_unique(value: str) -> str:
    """Return a unique value by appending a timestamp."""
    return (
        f"{value}-{datetime.now(tz=datetime.timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
    )


def wait_for_job_status(
    driver: WebDriver,
    job_id: str,
    status: str,
    *,
    timeout: int = 20,
    wait_class: type[WebDriverWait] = WebDriverWait,
) -> None:
    """Wait until the job row reflects the expected status."""
    locator = locators.job_row_locator(job_id)

    def _row_has_status(active_driver: WebDriver) -> bool:
        try:
            row = active_driver.find_element(*locator)
            row_text = row.text
        except (NoSuchElementException, StaleElementReferenceException):
            return False
        return status.lower() in row_text.lower()

    wait_class(driver, timeout).until(_row_has_status)


@dataclass
class _StartupOptions:
    """Configuration used when starting a Selenium driver."""

    browser: str
    headless: bool


def _resolve_startup_options(
    browser: str | None = None,
    headless: bool | None = None,
) -> _StartupOptions:
    """Resolve the browser and headless options from arguments or environment."""
    resolved_browser = (browser or os.getenv("SELENIUM_BROWSER", "chrome")).lower()
    resolved_headless = (
        headless if headless is not None else os.getenv("SELENIUM_HEADLESS", "1") != "0"
    )
    return _StartupOptions(browser=resolved_browser, headless=resolved_headless)


def _build_driver(options: _StartupOptions):
    """Instantiate a Selenium WebDriver for the requested browser."""
    if options.browser == "firefox":
        firefox_options = webdriver.FirefoxOptions()
        if options.headless:
            firefox_options.add_argument("-headless")
        return webdriver.Firefox(options=firefox_options)

    chrome_options = webdriver.ChromeOptions()
    if options.headless:
        chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--window-size=1280,900")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    return webdriver.Chrome(options=chrome_options)


class SeleniumTestEnvironment:
    """Manage a shared Selenium driver instance for the test suite."""

    _driver: WebDriver | None = None
    _wait: WebDriverWait | None = None

    @classmethod
    def start(
        cls,
        browser: str | None = None,
        headless: bool | None = None,
    ) -> tuple[WebDriver, WebDriverWait]:
        """Start or reuse the shared Selenium driver."""
        if cls._driver and cls._wait:
            return cls._driver, cls._wait

        if not SELENIUM_AVAILABLE:  # pragma: no cover - exercised in integration
            raise SeleniumUnavailableError

        options = _resolve_startup_options(browser, headless)
        driver = _build_driver(options)
        driver.set_page_load_timeout(DEFAULT_PAGE_LOAD_TIMEOUT)
        wait = WebDriverWait(driver, DEFAULT_WAIT_TIMEOUT)

        cls._driver = driver
        cls._wait = wait
        return driver, wait

    @classmethod
    def stop(cls) -> None:
        """Stop the shared Selenium driver if it is currently running."""
        if cls._driver is None:
            return

        try:
            cls._driver.quit()
        finally:
            cls._driver = None
            cls._wait = None


atexit.register(SeleniumTestEnvironment.stop)


class BaseSeleniumTestCase(StaticLiveServerTestCase):
    """Base class providing shared Selenium driver wiring and helpers."""

    driver: WebDriver
    wait: WebDriverWait
    username: str
    email: str
    password: str
    new_email: str
    credential_name: str
    credential_user: str
    credential_pass: str
    credential_name_2: str
    credential_name_key: str
    credential_key: str
    bastion_hostname: str
    bastion_port: str
    target_hostname: str
    target_port: str
    target_hostname_2: str
    llm_base_url: str
    llm_api_key: str
    job_instructions: str
    latest_job_id: str | None
    created_object_ids: dict[str, dict[str, str]]

    @classmethod
    def setUpClass(cls) -> None:
        """Prepare the shared Selenium driver for the test case."""
        super().setUpClass()
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )

        driver, wait = SeleniumTestEnvironment.start()
        cls.driver = driver
        cls.wait = wait
        cls.driver.set_window_size(*DEFAULT_WINDOW_SIZE)

        cls.username = _new_unique("seleniumuser")
        cls.email = f"{cls.username}@example.com"
        cls.password = "S3lenium!Passw0rd1029120s9dasd10s0911s0"
        cls.new_email = f"{cls.username}+new@example.com"

        cls.credential_name = _new_unique("cred")
        cls.credential_user = "ubuntu"
        cls.credential_pass = "S3lenium!Passw0rd1029120s9dasd10s0911s0"
        cls.credential_name_2 = _new_unique("cred-key")
        cls.credential_name_key = cls.credential_name_2
        cls.credential_key = "FAKE_PRIVATE_KEY"

        cls.bastion_hostname = _new_unique("bastion.example.com")
        cls.bastion_port = "22"
        cls.target_hostname = _new_unique("target.example.com")
        cls.target_port = "22"
        cls.target_hostname_2 = _new_unique("target2.example.com")

        cls.llm_base_url = "https://api.example.com/v1"
        cls.llm_api_key = _new_unique("key")
        cls.job_instructions = "Install nginx and ensure service is enabled."
        cls.latest_job_id = None

    def setUp(self) -> None:
        """Reset per-test state and create a fresh user."""
        super().setUp()
        self.driver.set_window_size(*DEFAULT_WINDOW_SIZE)
        self.user = User.objects.create_user(
            username=self.username,
            password=self.password,
            email=self.email,
        )
        self._verify_user_email(self.user)
        self.latest_job_id = None
        self.created_object_ids = {
            "credential": {},
            "llm_api": {},
            "bastion_host": {},
            "target_host": {},
        }

    # ---------- Navigation helpers ----------

    def go(self, path: str) -> None:
        """Navigate to a path on the live server."""
        self.driver.get(f"{self.live_server_url}{path}")

    def click(self, by: By, selector: str) -> None:
        """Click an element when it becomes clickable."""
        element = self.wait.until(
            expected_conditions.element_to_be_clickable((by, selector))
        )
        element.click()

    def type(self, by: By, selector: str, text: str, clear: bool = True) -> None:
        """Type text into an input once it is interactable."""

        def _locate(driver: WebDriver):
            try:
                element = driver.find_element(by, selector)
            except (NoSuchElementException, StaleElementReferenceException):
                return False
            else:
                if element.is_displayed() and element.is_enabled():
                    return element
                return False

        for attempt in range(3):
            element = WebDriverWait(self.driver, 10).until(_locate)
            try:
                if clear:
                    element.clear()
                element.send_keys(text)
            except (StaleElementReferenceException, ElementNotInteractableException):
                if attempt == 2:
                    self.driver.execute_script(
                        "const el=arguments[0]; el.value=''; el.value=arguments[1];"
                        "el.dispatchEvent(new Event('input',{bubbles:true}));"
                        "el.dispatchEvent(new Event('change',{bubbles:true}));",
                        element,
                        text,
                    )
                    return
                time.sleep(0.1)
            else:
                return

    def select_by_visible_text(self, by: By, selector: str, text: str) -> None:
        """Select an option in a select element by visible text."""
        element = self.wait.until(
            expected_conditions.presence_of_element_located((by, selector))
        )
        Select(element).select_by_visible_text(text)

    def find_with_locator(self, locator: locators.Locator) -> WebElement:
        """Return an element located by the provided locator."""
        return self.wait.until(expected_conditions.presence_of_element_located(locator))

    def click_locator(self, locator: locators.Locator) -> None:
        """Click an element once it is clickable."""
        element = self.wait.until(expected_conditions.element_to_be_clickable(locator))
        element.click()

    def click_test_id(self, test_id: str) -> None:
        """Click an element addressed by its data-testid."""
        self.click_locator(locators.test_id_locator(test_id))

    def assert_text_present(self, text: str) -> None:
        """Assert that given text appears somewhere in the page."""
        self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.XPATH, f"//*[contains(., '{text}')]")
            ),
        )

    def wait_for_input_value(self, by: str, selector: str, expected: str) -> None:
        """Wait until the specified input holds the expected value."""
        self.wait.until(
            lambda driver: driver.find_element(by, selector).get_attribute("value")
            == expected,
        )

    def wait_for_job_status(self, job_id: str, status: str, timeout: int = 20) -> None:
        """Wait until the job row reflects the expected status."""
        wait_for_job_status(self.driver, job_id, status, timeout=timeout)

    def wait_for_log_line(self, text: str, timeout: int = 5) -> None:
        """Wait for a specific log line to appear within the job log container."""
        WebDriverWait(self.driver, timeout).until(
            expected_conditions.presence_of_element_located(
                (By.XPATH, f"//div[@id='job-log']//*[contains(., '{text}')]"),
            ),
        )

    def wait_for_table_wrapper(self, table_id: str) -> None:
        """Wait for a DataTables wrapper to be present before interacting."""
        self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.CSS_SELECTOR, f"#{table_id}_wrapper")
            ),
        )

    def wait_for_row_text(
        self,
        model_type: str,
        object_id: str,
        expected: str,
        timeout: int = 20,
    ) -> None:
        """Wait until the specified row contains the expected text."""
        locator = locators.list_row_locator(model_type, object_id)

        def _row_contains_text(driver: WebDriver) -> bool:
            try:
                row = driver.find_element(*locator)
            except NoSuchElementException:
                return False
            return expected in row.text

        WebDriverWait(self.driver, timeout).until(_row_contains_text)

    def wait_for_text_absent(self, text: str, timeout: int = 10) -> None:
        """Wait until the provided text no longer appears in the DOM."""
        WebDriverWait(self.driver, timeout).until(
            lambda driver: text not in driver.page_source,
        )

    def open_first_job_detail(self) -> None:
        """Open the first job detail row from the jobs table."""
        self.click_locator(locators.JOBS_TABLE_FIRST_DETAIL)
        self.wait.until(expected_conditions.url_contains("/view_job/"))

    def click_row_by_text(self, text: str) -> None:
        """Click a table row by matching text, using JS fallbacks for DataTables."""
        xpath = f"//tr[.//span[contains(., '{text}')]]"
        row = self.wait.until(
            expected_conditions.presence_of_element_located((By.XPATH, xpath))
        )
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});",
            row,
        )
        try:
            self.wait.until(
                expected_conditions.element_to_be_clickable((By.XPATH, xpath))
            )
            self.driver.execute_script("arguments[0].click();", row)
        except (
            ElementClickInterceptedException,
            ElementNotInteractableException,
            TimeoutException,
        ):
            pass
        else:
            return

        onclick = row.get_attribute("onclick") or ""
        match = re.search(r"window\.location=['\"]([^'\"]+)['\"]", onclick)
        if match:
            url = match.group(1)
            if url.startswith("/"):
                self.driver.get(f"{self.live_server_url}{url}")
            else:
                self.driver.get(url)
            return

        try:
            cell = row.find_element(By.XPATH, ".//span")
            self.driver.execute_script("arguments[0].click();", cell)
        except (NoSuchElementException, ElementClickInterceptedException):
            pass

    def _wait_for_fragment_idle(self, timeout: int = 5) -> None:
        """Wait for the LLM API fragment indicator to disappear."""
        try:
            WebDriverWait(self.driver, timeout).until(
                expected_conditions.invisibility_of_element_located(
                    (By.ID, "llm-api-auth-loading")
                ),
            )
        except TimeoutException:
            logger.warning("Timed out waiting for fragment idle; continuing anyway.")

    # ---------- Account helpers ----------

    def _sign_up_via_ui(
        self,
        username: str,
        email: str,
        password: str,
        *,
        verify_email: bool = False,
    ) -> None:
        """Register a new user via the public sign-up form."""
        self._submit_signup_form(username, email, password)
        self.wait.until(expected_conditions.url_contains("/email_verification_pending"))
        self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.CSS_SELECTOR, "[data-testid='resend-verification-form']"),
            ),
        )
        self.assert_text_present("Verify your email")
        if verify_email:
            self._verify_user_email(username)

    def _login_via_ui(
        self,
        username: str,
        password: str,
        *,
        ensure_verified: bool = True,
    ) -> None:
        """Log in via the UI using the provided credentials."""
        if ensure_verified:
            self._verify_user_email(username)
        self.go("/accounts/login/")
        self.type(By.ID, "username", username)
        self.type(By.ID, "password", password)
        self.click_locator(locators.LOGIN_SUBMIT_BUTTON)
        self.wait.until(expected_conditions.url_contains("/home"))

    def _submit_signup_form(
        self,
        username: str,
        email: str,
        password: str,
        confirm: str | None = None,
    ) -> None:
        """Fill and submit the sign-up form with provided credentials."""
        self.go("/signup/")
        self.type(By.ID, "username", username)
        self.type(By.ID, "email", email)
        self.type(By.ID, "password1", password)
        self.type(By.ID, "password2", confirm if confirm is not None else password)
        self.click_locator(locators.SIGNUP_SUBMIT_BUTTON)

    def _logout_via_ui(self) -> None:
        """Log out through the UI account menu."""
        self.go("/home")
        self.wait.until(
            expected_conditions.element_to_be_clickable((By.ID, "accountButton"))
        ).click()
        time.sleep(0.5)
        try:
            self.click_locator(locators.NAV_LOGOUT_BUTTON)
        except TimeoutException:
            logout_form = self.wait.until(
                expected_conditions.visibility_of_element_located(
                    (By.XPATH, "//form[@action='/accounts/logout/']"),
                ),
            )
            logout_form.submit()
        self.wait.until(expected_conditions.url_to_be(f"{self.live_server_url}/"))

    def _login_new_user(self, prefix: str) -> None:
        """Create and authenticate a fresh user for Selenium flows."""
        username = _new_unique(prefix)
        email = f"{username}@example.com"
        password = "BedrockPassw0rd!"
        User.objects.create_user(username, email, password)
        self._verify_user_email(username)
        self.go("/accounts/login/")
        self.type(By.ID, "username", username)
        self.type(By.ID, "password", password)
        self.click_locator(locators.LOGIN_SUBMIT_BUTTON)
        self.wait.until(expected_conditions.url_contains("/home"))

    def _dismiss_account_success_popup(self) -> None:
        """Dismiss the account success toast if it appears."""
        short_wait = WebDriverWait(self.driver, 2)
        try:
            short_wait.until(
                expected_conditions.presence_of_element_located(
                    locators.ACCOUNT_SUCCESS_POPUP
                ),
            )
        except TimeoutException:
            return
        self.click_locator(locators.ACCOUNT_SUCCESS_POPUP_OK)
        short_wait.until(
            expected_conditions.invisibility_of_element_located(
                locators.ACCOUNT_SUCCESS_POPUP
            ),
        )

    def _assert_not_present_in_list(self, list_url: str, text: str) -> None:
        """Navigate to a list URL and ensure the given text is absent."""
        self.go(list_url)
        self.wait_for_text_absent(text, timeout=5)

    def _assert_radio_selected(self, name: str, value: str) -> None:
        """Assert that a radio option is selected."""
        element = self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.CSS_SELECTOR, f"input[name='{name}'][value='{value}']"),
            ),
        )
        self.assertTrue(element.is_selected())

    def _assert_field_value(self, name: str, expected: str) -> None:
        """Assert that an input holds the expected value."""
        element = self.wait.until(
            expected_conditions.presence_of_element_located((By.NAME, name))
        )
        self.assertEqual(expected, element.get_attribute("value"))

    def _assert_textarea_json(self, name: str, expected: dict) -> None:
        """Assert that a textarea contains JSON matching the expected dict."""
        element = self.wait.until(
            expected_conditions.presence_of_element_located((By.NAME, name))
        )
        current_value = element.get_attribute("value") or "{}"
        self.assertEqual(expected, json.loads(current_value))

    def _verify_user_email(self, user_or_username: User | str) -> None:
        """Mark the provided user as email verified so UI login succeeds."""
        user = (
            user_or_username
            if isinstance(user_or_username, User)
            else User.objects.get(username=user_or_username)
        )
        profile = onboarding.ensure_onboarding_profile(user)
        onboarding.mark_email_verified(profile)

    # ---------- Object factory helpers ----------

    def create_password_credential(
        self,
        *,
        name: str | None = None,
        username: str = "ubuntu",
        password: str | None = None,
    ) -> Credential:
        """Create a password-based credential for the current user."""
        credential_name = name or _new_unique("cred")
        credential_password = password or "S3lenium!Passw0rd1029120s9dasd10s0911s0"
        credential = Credential.objects.create(
            user=self.user,
            credential_name=credential_name,
            username=username,
            password=credential_password,
            credential_type=Credential.CREDENTIAL_TYPE_PASSWORD,
        )
        self.created_object_ids["credential"][credential.credential_name] = str(
            credential.id,
        )
        return credential

    def create_key_credential(
        self,
        *,
        name: str | None = None,
        username: str = "ubuntu",
        private_key: str = "FAKE_PRIVATE_KEY",
    ) -> Credential:
        """Create an SSH key credential for the current user."""
        credential_name = name or _new_unique("cred-key")
        credential = Credential.objects.create(
            user=self.user,
            credential_name=credential_name,
            username=username,
            private_key=private_key,
            credential_type=Credential.CREDENTIAL_TYPE_KEY,
        )
        self.created_object_ids["credential"][credential.credential_name] = str(
            credential.id,
        )
        return credential

    def create_llm_api(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> LlmApi:
        """Create an LLM API for the current user."""
        resolved_base_url = base_url or _new_unique("https://api.example.com/v1")
        resolved_api_key = api_key or _new_unique("key")
        llm_api = LlmApi.objects.create(
            user=self.user,
            base_url=resolved_base_url,
            api_key=resolved_api_key,
        )
        self.created_object_ids["llm_api"][llm_api.base_url] = str(llm_api.id)
        return llm_api

    def create_bastion_host(
        self,
        *,
        hostname: str | None = None,
        port: str = "22",
    ) -> BastionHost:
        """Create a bastion host for the current user."""
        resolved_hostname = hostname or _new_unique("bastion.example.com")
        bastion = BastionHost.objects.create(
            user=self.user,
            hostname=resolved_hostname,
            port=port,
        )
        self.created_object_ids["bastion_host"][bastion.hostname] = str(bastion.id)
        return bastion

    def create_target_host(
        self,
        *,
        hostname: str | None = None,
        port: str = "22",
    ) -> TargetHost:
        """Create a target host for the current user."""
        resolved_hostname = hostname or _new_unique("target.example.com")
        target = TargetHost.objects.create(
            user=self.user,
            hostname=resolved_hostname,
            port=port,
        )
        self.created_object_ids["target_host"][target.hostname] = str(target.id)
        return target

    def create_job(
        self,
        *,
        llm_api: LlmApi | None = None,
        credential: Credential | None = None,
        target_hosts: list[TargetHost] | None = None,
        instructions: str | None = None,
    ) -> Job:
        """Create a job for the current user with the provided components."""
        job_llm_api = llm_api or self.create_llm_api()
        job_credential = credential or self.create_password_credential()
        job_instructions = instructions or self.job_instructions
        job = Job.objects.create(
            user=self.user,
            llm_api=job_llm_api,
            credentials_for_target_host=job_credential,
            instructions=job_instructions,
        )
        for host in target_hosts or []:
            job.target_host.add(host)
        self.latest_job_id = str(job.id)
        return job

    def create_core_job_dependencies(self) -> dict[str, Any]:
        """Create a credential, LLM API, and target host for job flows."""
        credential = self.create_password_credential()
        llm_api = self.create_llm_api()
        target_host = self.create_target_host()
        return {
            "credential": credential,
            "llm_api": llm_api,
            "target_host": target_host,
        }


__all__ = [
    "DEFAULT_PAGE_LOAD_TIMEOUT",
    "DEFAULT_WAIT_TIMEOUT",
    "SELENIUM_AVAILABLE",
    "BaseSeleniumTestCase",
    "By",
    "Select",
    "SeleniumTestEnvironment",
    "WebDriverWait",
    "WebElement",
    "_new_unique",
    "expected_conditions",
    "wait_for_job_status",
]
