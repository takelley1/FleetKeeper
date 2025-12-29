# Path: simplectl/tests/test_server_models.py
# Description: Validate core Simplectl model behaviors.
"""Tests for the Simplectl server data models."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from simplectl_server import models


class HostModelTests(TestCase):
    """Validate host and group model helpers."""

    def setUp(self) -> None:
        """Create a baseline user for model relations."""
        self.user = get_user_model().objects.create_user(
            username="fleet-admin",
            email="fleet@example.com",
            password="strong-password-123",
        )

    def test_host_str_returns_hostname(self) -> None:
        """Return the hostname for display."""
        host = models.Host.objects.create(
            user=self.user,
            hostname="edge-01.example.com",
        )

        self.assertEqual(str(host), "edge-01.example.com")

    def test_host_group_str_returns_name(self) -> None:
        """Return the group name for display."""
        group = models.HostGroup.objects.create(
            user=self.user,
            name="Edge",
            description="",
        )

        self.assertEqual(str(group), "Edge")
        self.assertEqual(group.host_count, 0)

    def test_host_metric_labels(self) -> None:
        """Render metric labels with defaults when missing."""
        host = models.Host.objects.create(
            user=self.user,
            hostname="edge-04.example.com",
        )

        self.assertEqual(host.cpu_percent_label, "-")
        self.assertEqual(host.memory_percent_label, "-")
        self.assertEqual(host.packages_pending_updates_label, "-")
        self.assertEqual(host.disk_percent_label, "-")
        self.assertEqual(host.os_version_label, "-")
        self.assertEqual(host.cpu_cores_label, "-")
        self.assertEqual(host.total_memory_label, "-")
        self.assertEqual(host.disk_usage_label, "-")
        self.assertEqual(host.disk_read_bytes_label, "-")
        self.assertEqual(host.disk_write_bytes_label, "-")

        host.last_cpu_percent = 12.5
        host.last_memory_percent = 44.2
        host.packages_pending_updates = 3
        host.last_disk_percent = 55.5
        host.os_version = "Ubuntu 24.04"
        host.cpu_cores = 8
        host.total_memory_bytes = 17179869184
        host.disk_total_bytes = 107374182400
        host.disk_used_bytes = 53687091200
        host.disk_read_bytes = 4096
        host.disk_write_bytes = 8192

        self.assertEqual(host.cpu_percent_label, "12.5")
        self.assertEqual(host.memory_percent_label, "44.2")
        self.assertEqual(host.packages_pending_updates_label, "3")
        self.assertEqual(host.disk_percent_label, "55.5")
        self.assertEqual(host.os_version_label, "Ubuntu 24.04")
        self.assertEqual(host.cpu_cores_label, "8")
        self.assertEqual(host.total_memory_label, "16.0 GiB")
        self.assertEqual(host.disk_usage_label, "50.0 GiB / 100.0 GiB")
        self.assertEqual(host.disk_read_bytes_label, "4.0 KiB")
        self.assertEqual(host.disk_write_bytes_label, "8.0 KiB")

    def test_host_byte_labels_show_raw_bytes(self) -> None:
        """Format byte counts under a kilobyte without scaling."""
        host = models.Host.objects.create(
            user=self.user,
            hostname="edge-05.example.com",
            disk_read_bytes=512,
        )

        self.assertEqual(host.disk_read_bytes_label, "512 B")


class EnrollmentTokenModelTests(TestCase):
    """Validate enrollment token behaviors."""

    def setUp(self) -> None:
        """Create a user and host for token tests."""
        self.user = get_user_model().objects.create_user(
            username="token-admin",
            email="token@example.com",
            password="strong-password-123",
        )

    def test_enrollment_token_str_and_mark_used(self) -> None:
        """Render a readable label and update last_used_at."""
        token = models.EnrollmentToken.objects.create(
            user=self.user,
            token_value="plaintext",
            token_hash="hash",
            token_prefix="prefix",
        )

        self.assertIn("prefix", str(token))
        self.assertIsNone(token.last_used_at)
        token.mark_used()
        token.refresh_from_db()
        self.assertIsNotNone(token.last_used_at)


class JobModelTests(TestCase):
    """Validate job defaults and helper properties."""

    def setUp(self) -> None:
        """Create baseline user and host."""
        self.user = get_user_model().objects.create_user(
            username="job-admin",
            email="job@example.com",
            password="strong-password-123",
        )
        self.host = models.Host.objects.create(
            user=self.user,
            hostname="api-01.example.com",
        )

    def test_job_default_status_is_pending(self) -> None:
        """Default job status to pending."""
        job = models.Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=models.Job.JobType.RUN_COMMAND,
        )

        self.assertEqual(job.status, models.Job.Status.PENDING)

    def test_job_str_includes_type(self) -> None:
        """Expose a readable identifier for jobs."""
        job = models.Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=models.Job.JobType.RESTART_SERVICE,
        )

        self.assertIn("restart_service", str(job))

    def test_job_execution_and_metric_labels(self) -> None:
        """Expose readable labels for job executions and metrics."""
        job = models.Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=models.Job.JobType.RUN_COMMAND,
        )
        execution = models.JobExecution.objects.create(job=job)
        metric = models.Metric.objects.create(host=self.host)
        audit = models.AuditLogEntry.objects.create(
            user=self.user,
            action="job_created",
            target_type="Job",
            target_identifier=str(job.id),
        )

        self.assertIn(str(job.id), str(execution))
        self.assertIn("Metrics", str(metric))
        self.assertIn(str(job.id), str(audit))
