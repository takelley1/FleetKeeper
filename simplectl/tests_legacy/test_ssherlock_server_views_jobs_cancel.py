# Path: simplectl/tests_legacy/test_ssherlock_server_views_jobs_cancel.py
# Description: Validate cancel job view updates timestamps and duration.
"""Test cancellation flows for jobs and their timestamp handling."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from simplectl_server.models import Job
from tests import factories


class CancelJobTimestampTests(TestCase):
    """Ensure canceling jobs sets completion timestamps."""

    def setUp(self):
        """Prepare a logged-in user and minimal job relationships."""
        self.user = factories.create_user()
        self.client.force_login(self.user)

    def test_cancel_job_sets_stopped_at_and_duration(self):
        """Canceling a running job should mark stop time and duration."""
        job = factories.create_job(user=self.user, status=Job.Status.RUNNING)
        started_at = timezone.now() - timedelta(minutes=5)
        job.started_at = started_at
        job.save(update_fields=["started_at"])

        response = self.client.get(reverse("cancel_job", args=[job.id]))

        self.assertEqual(response.status_code, 302)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.CANCELED)
        self.assertIsNotNone(job.stopped_at)
        self.assertIsNotNone(job.duration)
        self.assertGreater(job.duration.total_seconds(), 0)
        self.assertGreaterEqual(job.stopped_at, started_at)
