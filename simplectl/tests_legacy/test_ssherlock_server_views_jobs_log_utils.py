# Path: simplectl/tests_legacy/test_ssherlock_server_views_jobs_log_utils.py
# Description: Verify job log restoration helpers handle decompression safely.
"""Ensure job log restoration handles missing or compressed logs correctly."""

from unittest import mock

from django.test import TestCase
from simplectl_server.views import jobs_log_utils


class JobLogUtilsTests(TestCase):
    """Validate behavior of job log restoration utilities."""

    def test_restore_job_log_attempts_decompression(self):
        """Call decompress_job_log with the provided job identifier."""
        with mock.patch(
            "simplectl_server.views.jobs_log_utils.job_log_service.decompress_job_log",
        ) as mock_decompress:
            jobs_log_utils.restore_job_log("job-123")
            mock_decompress.assert_called_once_with("job-123")

    def test_restore_job_log_warns_on_failure(self):
        """Log a warning when decompression fails."""
        with (
            mock.patch(
                "simplectl_server.views.jobs_log_utils.job_log_service.decompress_job_log",
                side_effect=jobs_log_utils.job_log_service.JobLogCompressionError(
                    "job-456",
                ),
            ),
            mock.patch(
                "simplectl_server.views.jobs_log_utils.job_log_service.logger",
            ) as mock_logger,
        ):
            jobs_log_utils.restore_job_log("job-456")
            mock_logger.warning.assert_called_once()
