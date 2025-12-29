# Path: simplectl/tests_legacy/test_ssherlock_server_signals.py
# Description: Validate Django signal behaviors for Simplectl server models.
"""Tests covering Django signal integrations."""

import shutil
from pathlib import Path
from unittest import mock

from django.test import TestCase
from simplectl_server import signals
from simplectl_server import utils as server_utils
from tests import factories


class JobLogSignalTests(TestCase):
    """Ensure signals clean up filesystem artifacts."""

    def setUp(self):
        """Create a user for the tests."""
        self.user = factories.create_user()
        self.log_root = server_utils.get_job_log_root()
        self.addCleanup(lambda: shutil.rmtree(self.log_root, ignore_errors=True))

    def test_deleting_user_removes_owned_job_logs(self):
        """Ensure job logs are deleted when their owning user is removed."""
        job = factories.create_job(user=self.user)
        log_dir, log_file = server_utils.get_job_log_path(str(job.id))
        log_dir_path = Path(log_dir)
        log_dir_path.mkdir(parents=True, exist_ok=True)
        log_file_path = Path(log_file)
        with log_file_path.open("w", encoding="utf-8") as file_handle:
            file_handle.write("seed entry\n")
        self.assertTrue(log_file_path.exists())

        self.user.delete()

        self.assertFalse(log_file_path.exists())


class SocialSignalTests(TestCase):
    """Ensure social account signals handle verification toggles correctly."""

    def test_mark_social_email_verified_noops_without_provider_confirmation(self):
        """Avoid marking email verified when provider metadata omits verification."""
        user = factories.create_user()
        factories.create_onboarding_profile(user=user, email_verified_at=None)
        with mock.patch.object(signals.onboarding, "mark_email_verified") as mock_mark:
            signals._mark_social_email_verified(user, {"email_verified": False})

        mock_mark.assert_not_called()
