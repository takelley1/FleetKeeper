# Path: simplectl/tests_legacy/test_ssherlock_server_services_job_template_runs.py
# Description: Validate template run service throttling and initialization behaviors.
"""Ensure job template run service honors throttling and guardrails."""

from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone
from simplectl_server.models import Job
from simplectl_server.services import job_template_runs
from tests import factories


class JobTemplateRunServiceTests(TestCase):
    """Cover throttling and log initialization edge cases."""

    def setUp(self):
        """Prepare a user, template, target, and credit balance."""
        self.user = factories.create_user(
            username="service-user@example.com",
            email="service-user@example.com",
        )
        self.target = factories.create_target_host(user=self.user)
        self.template = factories.create_job_template(
            user=self.user,
            target_hosts=[self.target],
        )

    def test_launch_template_jobs_throttles_when_recent_job_exists(self):
        """Skip launches when the template ran within the last hour and throttle is on."""
        recent_job = factories.create_job(
            user=self.user,
            job_template=self.template,
            status=Job.Status.COMPLETED,
        )
        recent_job.created_at = timezone.now() - timedelta(minutes=10)
        recent_job.save(update_fields=["created_at"])

        result = job_template_runs.launch_template_jobs(
            template=self.template,
            user=self.user,
            now=timezone.now(),
            enforce_throttle=True,
        )

        self.assertEqual(
            result.status,
            job_template_runs.TemplateRunStatus.TOO_FREQUENT,
        )
        self.assertEqual(result.jobs, [])

    def test_launch_template_jobs_ignores_throttle_when_disabled(self):
        """Allow launches even when a recent job exists if throttling is off."""
        recent_job = factories.create_job(
            user=self.user,
            job_template=self.template,
            status=Job.Status.COMPLETED,
        )
        recent_job.created_at = timezone.now() - timedelta(minutes=10)
        recent_job.save(update_fields=["created_at"])

        result = job_template_runs.launch_template_jobs(
            template=self.template,
            user=self.user,
            now=timezone.now(),
            enforce_throttle=False,
        )

        self.assertEqual(
            result.status,
            job_template_runs.TemplateRunStatus.LAUNCHED,
        )
        self.assertGreaterEqual(len(result.jobs), 1)

    def test_launch_template_jobs_handles_log_initialization_failure(self):
        """Return LOG_INITIALIZATION_FAILED when initialization raises."""

        def _create_jobs_with_credits(*_, **__):
            return [factories.create_job(user=self.user, job_template=self.template)]

        with (
            mock.patch(
                "simplectl_server.services.job_template_runs.job_creation.initialize_job_logs",
                side_effect=job_template_runs.job_log_service.JobLogInitializationError(
                    "job-id",
                ),
            ),
            mock.patch(
                "simplectl_server.services.job_template_runs.job_creation.create_jobs_with_credits",
                side_effect=_create_jobs_with_credits,
            ),
        ):
            result = job_template_runs.launch_template_jobs(
                template=self.template,
                user=self.user,
                now=timezone.now(),
                enforce_throttle=True,
            )
        self.assertEqual(
            result.status,
            job_template_runs.TemplateRunStatus.LOG_INITIALIZATION_FAILED,
        )
