# Path: simplectl/tests_legacy/test_ssherlock_server_services_job_dispatch_control.py
# Description: Validate job dispatch pausing helpers used during upgrades.
"""Test job dispatch control helpers for draining runner jobs."""

import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.test import TestCase, override_settings
from simplectl_server.models import Job
from simplectl_server.services import job_dispatch_control
from tests import factories


class JobDispatchControlTests(TestCase):
    """Cover pause/resume helpers and draining logic."""

    def setUp(self):
        """Prepare shared fixtures."""
        temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, temp_dir)
        self.pause_file = Path(temp_dir) / "drain.lock"

    def test_pause_and_resume_toggle_marker(self):
        """Ensure pause and resume helpers manage the sentinel file."""
        with override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file):
            job_dispatch_control.pause_job_dispatch()
            self.assertTrue(self.pause_file.exists())
            self.assertTrue(job_dispatch_control.is_job_dispatch_paused())

            job_dispatch_control.resume_job_dispatch()

        self.assertFalse(self.pause_file.exists())
        self.assertFalse(job_dispatch_control.is_job_dispatch_paused())

    def test_wait_for_running_jobs_short_circuits_when_idle(self):
        """Ensure draining returns immediately when no jobs are running."""
        with override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file):
            result = job_dispatch_control.wait_for_running_jobs(
                timeout_seconds=1,
                poll_interval_seconds=1,
            )

        self.assertTrue(result)

    def test_wait_for_running_jobs_times_out_when_job_active(self):
        """Ensure draining stops waiting when the timeout elapses."""
        factories.create_job(status=Job.Status.RUNNING)

        with override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file):
            result = job_dispatch_control.wait_for_running_jobs(
                timeout_seconds=0,
                poll_interval_seconds=1,
            )

        self.assertFalse(result)

    def test_resume_handles_missing_pause_file(self):
        """Ensure resume does not raise when the sentinel has already been removed."""
        with override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file):
            job_dispatch_control.resume_job_dispatch()

        self.assertFalse(self.pause_file.exists())

    @mock.patch("simplectl_server.services.job_dispatch_control.time")
    @mock.patch("simplectl_server.services.job_dispatch_control.Job.objects.filter")
    def test_wait_for_running_jobs_sleeps_until_jobs_clear(
        self,
        mock_filter,
        mock_time,
    ):
        """Ensure draining loops and sleeps while jobs remain running."""
        mock_filter.return_value.exists.side_effect = [True, False]
        mock_time.monotonic.side_effect = [0.0, 0.5, 1.5]

        with override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file):
            result = job_dispatch_control.wait_for_running_jobs(
                timeout_seconds=1,
                poll_interval_seconds=1,
            )

        self.assertTrue(result)
        mock_time.sleep.assert_called_once()
