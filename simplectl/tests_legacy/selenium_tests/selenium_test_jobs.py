# Path: simplectl/tests_legacy/selenium_tests/selenium_test_jobs.py
# Description: Job lifecycle Selenium tests covering UI creation, cancellation, and streaming flows.
"""Job lifecycle Selenium tests."""

from __future__ import annotations

import json
import time
import unittest
from datetime import timedelta

import requests
from django.utils import timezone
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions
from simplectl_server.models import Credential, Job, LlmApi, TargetHost
from tests.selenium_tests import locators
from tests.selenium_tests.base import (
    SELENIUM_AVAILABLE,
    BaseSeleniumTestCase,
    ElementNotInteractableException,
    NoSuchElementException,
    TimeoutException,
    _new_unique,
)
from tests.test_simplectl_server_views_shared import SIMPLECTL_SERVER_RUNNER_TOKEN


@unittest.skipUnless(SELENIUM_AVAILABLE, "Selenium is not available")
class JobTests(BaseSeleniumTestCase):
    """Cover job creation, cancellation, validation, and streaming flows."""

    def test_job_creation(self) -> None:
        """Test the job creation process."""
        self._login_via_ui(self.username, self.password)

        dependencies = self.create_core_job_dependencies()
        llm_api = dependencies["llm_api"]
        credential = dependencies["credential"]
        target_host = dependencies["target_host"]

        self.go("/add/job")
        self.select_by_visible_text(By.NAME, "llm_api", llm_api.base_url)
        self.click_locator(locators.target_host_checkbox_locator(target_host.id))
        self.select_by_visible_text(
            By.NAME,
            "credentials_for_target_host",
            credential.credential_name,
        )
        instructions = "Test instructions"
        self.type(By.NAME, "instructions", instructions)
        self.click_locator(locators.add_submit_locator("job"))

        self.wait.until(expected_conditions.url_contains("/job_list"))
        self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.ID, "job_list_table_info")
            )
        )
        job = Job.objects.get(instructions=instructions)
        expected_cancel_url = f"/cancel_job/{job.id}"
        self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.XPATH, f"//form[@action='{expected_cancel_url}']"),
            ),
        )

    def test_shift_click_selects_target_host_range(self) -> None:
        """Shift-clicking target hosts selects the full contiguous range."""
        self._login_via_ui(self.username, self.password)

        llm_api = self.create_llm_api()
        credential = self.create_password_credential(
            name=_new_unique("multi-select-cred"),
        )
        hosts = [
            self.create_target_host(hostname=_new_unique("range-a.example.com")),
            self.create_target_host(hostname=_new_unique("range-b.example.com")),
            self.create_target_host(hostname=_new_unique("range-c.example.com")),
        ]

        self.go("/add/job")
        self.select_by_visible_text(By.NAME, "llm_api", llm_api.base_url)
        self.select_by_visible_text(
            By.NAME,
            "credentials_for_target_host",
            credential.credential_name,
        )

        def _checkboxes_present(driver):
            elements = driver.find_elements(
                By.CSS_SELECTOR,
                "input[name='target_host']",
            )
            return elements if len(elements) >= len(hosts) else False

        checkboxes = self.wait.until(_checkboxes_present)
        first_checkbox = checkboxes[0]
        last_checkbox = checkboxes[2]

        self.driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});",
            last_checkbox,
        )
        first_checkbox.click()
        ActionChains(self.driver).key_down(Keys.SHIFT).click(last_checkbox).key_up(
            Keys.SHIFT,
        ).perform()

        self.assertTrue(first_checkbox.is_selected())
        self.assertTrue(checkboxes[1].is_selected())
        self.assertTrue(last_checkbox.is_selected())

    def test_job_cancellation_and_retry(self) -> None:
        """Test cancelling and retrying a job."""
        self._login_via_ui(self.username, self.password)

        dependencies = self.create_core_job_dependencies()
        job = self.create_job(
            llm_api=dependencies["llm_api"],
            credential=dependencies["credential"],
            target_hosts=[dependencies["target_host"]],
            instructions="Test instructions",
        )

        self.go("/job_list")
        self.click_locator(locators.job_cancel_button_locator(job.id))
        self.wait_for_job_status(job.id, "Canceled")

        self.click_locator(locators.job_retry_button_locator(job.id))
        self.wait_for_job_status(job.id, "Pending")

    def test_job_log_streaming(self) -> None:
        """Verify log streaming by posting log events through the runner endpoint."""
        self._login_via_ui(self.username, self.password)

        dependencies = self.create_core_job_dependencies()
        job = self.create_job(
            llm_api=dependencies["llm_api"],
            credential=dependencies["credential"],
            target_hosts=[dependencies["target_host"]],
            instructions="Test instructions",
        )

        self.go(f"/view_job/{job.id}")

        session = requests.Session()
        csrf_token = self.driver.get_cookie("csrftoken")["value"]
        session.cookies.set("csrftoken", csrf_token)

        login_payload = {
            "username": self.username,
            "password": self.password,
            "csrfmiddlewaretoken": csrf_token,
        }
        login_url = f"{self.live_server_url}/accounts/login/"
        session.post(
            login_url,
            data=login_payload,
            headers={"Referer": login_url},
            timeout=10,
        )

        post_url = f"{self.live_server_url}/log_job_data/{job.id}"
        headers = {
            "Authorization": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
            "Content-Type": "application/json",
        }
        payload_one = json.dumps({"log": "STREAM TEST LINE 1"})
        response_one = session.post(
            post_url,
            headers=headers,
            data=payload_one,
            timeout=10,
        )
        self.assertEqual(200, response_one.status_code)

        payload_two = json.dumps({"log": "STREAM TEST LINE 2"})
        response_two = session.post(
            post_url,
            headers=headers,
            data=payload_two,
            timeout=10,
        )
        self.assertEqual(200, response_two.status_code)

        full_log_url = f"{self.live_server_url}/view_job/{job.id}/log/full"
        time.sleep(1)
        log_response = session.get(full_log_url, timeout=10)
        self.assertEqual(200, log_response.status_code)
        log_content = log_response.text
        self.assertIn("STREAM TEST LINE 1", log_content)
        self.assertIn("STREAM TEST LINE 2", log_content)

    def test_job_list_orders_newest_first(self) -> None:
        """Verify the jobs list orders newest jobs first."""
        self._login_via_ui(self.username, self.password)
        llm_api = self.create_llm_api()
        older_credential = self.create_password_credential(
            name=_new_unique("cred-old"),
            password="oldpass",
        )
        newer_credential = self.create_password_credential(
            name=_new_unique("cred-new"),
            password="newpass",
        )
        older_host = self.create_target_host(
            hostname=_new_unique("host-old.example.com"),
        )
        newer_host = self.create_target_host(
            hostname=_new_unique("host-new.example.com"),
        )

        older_job = self.create_job(
            llm_api=llm_api,
            credential=older_credential,
            target_hosts=[older_host],
            instructions="Run diagnostics on older host.",
        )
        newer_job = self.create_job(
            llm_api=llm_api,
            credential=newer_credential,
            target_hosts=[newer_host],
            instructions="Run diagnostics on newer host.",
        )

        older_timestamp = timezone.now() - timedelta(days=1)
        newer_timestamp = timezone.now()
        Job.objects.filter(pk=older_job.pk).update(created_at=older_timestamp)
        Job.objects.filter(pk=newer_job.pk).update(created_at=newer_timestamp)

        self._login_via_ui(self.username, self.password)
        self.go("/job_list")

        self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.CSS_SELECTOR, "#job_list_table_wrapper")
            ),
        )

        def table_shows_newest_first(driver):
            rows = driver.find_elements(By.CSS_SELECTOR, "#job_list_table tbody tr")
            if len(rows) < 2:
                return False
            return newer_host.hostname in rows[0].text

        self.wait.until(table_shows_newest_first)

        rows = self.driver.find_elements(By.CSS_SELECTOR, "#job_list_table tbody tr")
        self.assertIn(older_host.hostname, rows[1].text)

    def test_create_job_no_target_hosts_shows_error_ui(self) -> None:
        """Creating a job without selecting target hosts should show validation error."""
        self._login_via_ui(self.username, self.password)
        TargetHost.objects.filter(user=self.user).delete()
        self.go("/add/job")
        self.assert_text_present(
            "No Target Hosts have been created yet. "
            "Please create at least one Target Host before creating a Job.",
        )

    def test_create_job_no_credentials_shows_error_ui(self) -> None:
        """Creating a job without selecting credentials should show validation error."""
        self._login_via_ui(self.username, self.password)
        Credential.objects.filter(user=self.user).delete()
        TargetHost.objects.create(
            user=self.user,
            hostname=_new_unique("temp-target.example.com"),
            port="22",
        )
        LlmApi.objects.create(
            user=self.user,
            base_url=_new_unique("https://temp-llm.example.com/v1"),
            api_key="tempkey",
        )
        self.go("/add/job")
        self.assert_text_present(
            "No Credentials have been created yet. "
            "Please create at least one Credential before creating a Job.",
        )

    def test_create_job_no_llm_apis_shows_error_ui(self) -> None:
        """Creating a job without selecting an LLM API should show validation error."""
        self._login_via_ui(self.username, self.password)
        LlmApi.objects.filter(user=self.user).delete()
        TargetHost.objects.create(
            user=self.user,
            hostname=_new_unique("temp-target.example.com"),
            port="22",
        )
        Credential.objects.create(
            user=self.user,
            credential_name=_new_unique("temp-cred"),
            username="tempuser",
            password="temppassword",
        )
        self.go("/add/job")
        self.assert_text_present(
            "No LLM APIs have been created yet. "
            "Please create at least one LLM API before creating a job.",
        )

    def test_create_job_with_bastion_but_no_bastion_credential_ui(self) -> None:
        """Attempt job creation selecting a bastion host without providing its credential."""
        self._login_via_ui(self.username, self.password)

        unique_llm = self.create_llm_api()
        cred_target = self.create_password_credential(
            name=_new_unique("ui-cred-target"),
        )
        bastion = self.create_bastion_host(
            hostname=_new_unique("ui-bastion.example.com"),
        )
        target = self.create_target_host(
            hostname=_new_unique("target-for-job.example.com"),
        )

        self.go("/add/job")
        self.select_by_visible_text(By.NAME, "bastion_host", bastion.hostname)
        self.select_by_visible_text(By.NAME, "llm_api", unique_llm.base_url)
        self.click_locator(locators.target_host_checkbox_locator(target.id))

        try:
            self.click(By.NAME, "credentials_for_target_host")
            self.select_by_visible_text(
                By.NAME,
                "credentials_for_target_host",
                cred_target.credential_name,
            )
        except (
            TimeoutException,
            NoSuchElementException,
            ElementNotInteractableException,
        ):
            pass

        self.type(By.NAME, "instructions", "Run something on target")
        self.click_locator(locators.add_submit_locator("job"))
        self.wait.until(expected_conditions.url_contains("/add/job"))
        self.wait.until(
            expected_conditions.presence_of_element_located(
                (
                    By.XPATH,
                    "//*[contains(., 'This field is required') or contains(@class, 'errorlist') or "
                    "contains(., 'required')]",
                ),
            ),
        )

    def test_create_job_with_bastion_credential_but_no_bastion_host_ui(self) -> None:
        """Attempt job creation selecting a bastion credential without choosing a host."""
        self._login_via_ui(self.username, self.password)

        unique_llm = self.create_llm_api()
        cred_bastion = self.create_password_credential(
            name=_new_unique("ui-cred-bastion"),
        )
        cred_target = self.create_password_credential(
            name=_new_unique("ui-cred-target"),
        )
        target = self.create_target_host(
            hostname=_new_unique("target-for-job2.example.com"),
        )

        self.go("/add/job")
        self.wait.until(
            expected_conditions.text_to_be_present_in_element(
                (By.NAME, "llm_api"), unique_llm.base_url
            ),
        )
        self.select_by_visible_text(By.NAME, "llm_api", unique_llm.base_url)

        try:
            self.wait.until(
                expected_conditions.presence_of_element_located(
                    (By.NAME, "credentials_for_bastion_host"),
                ),
            )
            self.click(By.NAME, "credentials_for_bastion_host")
            self.wait.until(
                expected_conditions.text_to_be_present_in_element(
                    (By.NAME, "credentials_for_bastion_host"),
                    cred_bastion.credential_name,
                ),
            )
            self.select_by_visible_text(
                By.NAME,
                "credentials_for_bastion_host",
                cred_bastion.credential_name,
            )
        except (
            TimeoutException,
            NoSuchElementException,
            ElementNotInteractableException,
        ):
            pass

        self.click_locator(locators.target_host_checkbox_locator(target.id))
        try:
            self.wait.until(
                expected_conditions.presence_of_element_located(
                    (By.NAME, "credentials_for_target_host")
                ),
            )
            self.click(By.NAME, "credentials_for_target_host")
            self.wait.until(
                expected_conditions.text_to_be_present_in_element(
                    (By.NAME, "credentials_for_target_host"),
                    cred_target.credential_name,
                ),
            )
            self.select_by_visible_text(
                By.NAME,
                "credentials_for_target_host",
                cred_target.credential_name,
            )
        except (
            TimeoutException,
            NoSuchElementException,
            ElementNotInteractableException,
        ):
            pass

        self.type(
            By.NAME,
            "instructions",
            "Run something on target without bastion host",
        )
        self.click_locator(locators.add_submit_locator("job"))
        self.wait.until(expected_conditions.url_contains("/add/job"))
        self.wait.until(
            expected_conditions.presence_of_element_located(
                (
                    By.XPATH,
                    "//*[contains(., 'Bastion host must be selected') or "
                    "contains(@class, 'errorlist') or contains(., 'required')]",
                ),
            ),
        )
