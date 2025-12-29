# Path: simplectl/tests_legacy/test_ssherlock_server_management_job_drain.py
# Description: Validate management command support for draining runner job dispatch.
"""Tests for the job drain management command used during upgrades."""

import shutil
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings


class JobDrainCommandTests(TestCase):
    """Ensure the upgrade drain command pauses dispatch and resumes cleanly."""

    def setUp(self):
        """Prepare shared fixtures."""
        self.stdout = StringIO()
        temp_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, temp_dir)
        self.pause_file = Path(temp_dir) / "drain.lock"

    def test_pause_command_waits_for_running_jobs(self):
        """Ensure the pause command sets the drain flag and waits for job completion."""
        with (
            override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file),
            mock.patch(
                "simplectl_server.services.job_dispatch_control.pause_job_dispatch",
            ) as mock_pause,
            mock.patch(
                "simplectl_server.services.job_dispatch_control.wait_for_running_jobs",
                return_value=True,
            ) as mock_wait,
        ):
            call_command(
                "drain_jobs_for_upgrade",
                timeout=12,
                poll_interval=4,
                stdout=self.stdout,
            )

        mock_pause.assert_called_once()
        mock_wait.assert_called_once_with(timeout_seconds=12, poll_interval_seconds=4)
        self.assertIn("Job dispatch paused", self.stdout.getvalue())

    def test_resume_flag_removes_pause_marker(self):
        """Ensure the resume flag clears the pause marker for new dispatching."""
        with (
            override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file),
            mock.patch(
                "simplectl_server.services.job_dispatch_control.resume_job_dispatch",
            ) as mock_resume,
        ):
            call_command("drain_jobs_for_upgrade", "--resume", stdout=self.stdout)

        mock_resume.assert_called_once()
        self.assertIn("Job dispatch resumed", self.stdout.getvalue())

    def test_timeout_raises_command_error(self):
        """Ensure the command surfaces timeouts when jobs fail to finish."""
        with (
            override_settings(JOB_DISPATCH_PAUSE_FILE=self.pause_file),
            mock.patch(
                "simplectl_server.services.job_dispatch_control.pause_job_dispatch",
            ),
            mock.patch(
                "simplectl_server.services.job_dispatch_control.wait_for_running_jobs",
                return_value=False,
            ),
            self.assertRaises(CommandError),
        ):
            call_command(
                "drain_jobs_for_upgrade",
                timeout=1,
                poll_interval=1,
                stdout=self.stdout,
            )
