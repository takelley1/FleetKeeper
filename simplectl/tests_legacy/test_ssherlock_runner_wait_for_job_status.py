# Path: simplectl/tests_legacy/test_ssherlock_runner_wait_for_job_status.py
# Description: Validate Selenium wait helper behavior for job status polling.
"""Test wait_for_job_status resilience to transient DOM states."""

from unittest import TestCase, mock

from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
)

from .selenium_tests import base as selenium_base


class WaitForJobStatusTests(TestCase):
    """Tests for the wait_for_job_status helper."""

    def test_wait_for_job_status_retries_on_stale_rows(self) -> None:
        """Ensure wait_for_job_status retries when encountering stale rows."""
        driver = mock.MagicMock()

        row = mock.Mock()
        row.text = "Job status: Canceled"

        driver.find_element.side_effect = [
            StaleElementReferenceException(),
            row,
        ]

        wait_instance = mock.Mock()

        def until_side_effect(predicate):
            for _ in range(2):
                if predicate(driver):
                    return True
            raise TimeoutException

        wait_instance.until.side_effect = until_side_effect

        with mock.patch.object(
            selenium_base,
            "WebDriverWait",
            return_value=wait_instance,
        ):
            selenium_base.wait_for_job_status(driver, "job-identifier", "Canceled")

        self.assertEqual(driver.find_element.call_count, 2)
