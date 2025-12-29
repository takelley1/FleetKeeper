# Path: simplectl/tests/test_services.py
# Description: Validate Simplectl service-layer behaviors.
"""Tests for Simplectl service helpers."""

from datetime import datetime
from datetime import timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from simplectl_server import constants
from simplectl_server.models import EnrollmentToken, Host, Job
from simplectl_server.services import (
    audit_log,
    enrollment_tokens,
    job_queue,
    metrics_ingest,
)


class ServiceLayerTests(TestCase):
    """Exercise service helpers for tokens, jobs, and metrics."""

    def setUp(self) -> None:
        """Create a baseline user and host."""
        self.user = get_user_model().objects.create_user(
            username="service-admin",
            email="service@example.com",
            password="strong-password-123",
        )
        self.host = Host.objects.create(
            user=self.user,
            hostname="api-01.example.com",
        )

    def test_audit_log_event(self) -> None:
        """Record a generic audit log entry."""
        entry = audit_log.log_event(
            user=self.user,
            action="host_created",
            target=self.host,
            metadata={"note": "ok"},
        )

        self.assertEqual(entry.action, "host_created")
        self.assertEqual(entry.target_identifier, str(self.host.pk))
        empty_entry = audit_log.log_event(
            user=self.user,
            action="noop",
            target=None,
            metadata=None,
        )
        self.assertEqual(empty_entry.target_type, "unknown")

    def test_enrollment_token_creation_and_auth(self) -> None:
        """Create an enrollment token and authenticate it."""
        plaintext, token = enrollment_tokens.create_enrollment_token(user=self.user)

        self.assertIsInstance(token, EnrollmentToken)
        self.assertTrue(plaintext)
        self.assertEqual(token.token_value, plaintext)
        authenticated = enrollment_tokens.authenticate_enrollment_token(plaintext)
        self.assertEqual(authenticated, token)
        self.assertIsNotNone(authenticated.last_used_at)
        self.assertIsNone(
            enrollment_tokens.authenticate_enrollment_token(f"{plaintext}x")
        )

    def test_get_or_create_enrollment_token_creates_new(self) -> None:
        """Create a token record when one does not exist."""
        token_record = enrollment_tokens.get_or_create_enrollment_token(user=self.user)

        self.assertEqual(token_record.user, self.user)
        self.assertTrue(token_record.token_value)
        self.assertEqual(EnrollmentToken.objects.filter(user=self.user).count(), 1)

    def test_get_or_create_enrollment_token_rotates_missing_value(self) -> None:
        """Rotate tokens that are missing plaintext values."""
        EnrollmentToken.objects.create(
            user=self.user,
            token_value="",
            token_hash="old-hash",
            token_prefix="prefix",
        )

        token_record = enrollment_tokens.get_or_create_enrollment_token(user=self.user)

        self.assertNotEqual(token_record.token_hash, "old-hash")
        self.assertTrue(token_record.token_value)

    def test_job_queue_claim_and_complete(self) -> None:
        """Claim a pending job, append logs, and complete it."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
            spec={"command": "echo hi"},
        )

        claimed = job_queue.claim_next_job(self.host)
        self.assertIsNotNone(claimed)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.RUNNING)

        execution = job.executions.first()
        job_queue.append_job_log(execution, "step 1")
        execution.refresh_from_db()
        self.assertIn("step 1", execution.logs)
        job_queue.append_job_log(execution, "step 2")

        job_queue.append_job_log(execution, "")

        job_queue.complete_job(
            job=job,
            execution=execution,
            status=Job.Status.COMPLETED,
            exit_code=0,
            evidence={"ok": True},
            error_message="",
        )
        job.refresh_from_db()
        execution.refresh_from_db()
        self.assertEqual(job.status, Job.Status.COMPLETED)
        self.assertEqual(execution.exit_code, 0)

    def test_job_queue_handles_empty_and_trims_logs(self) -> None:
        """Handle missing jobs and truncate oversized logs."""
        self.assertIsNone(job_queue.claim_next_job(self.host))

        Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )
        _, execution = job_queue.claim_next_job(self.host)
        filler = "x" * (constants.JOB_LOG_MAX_BYTES + 50)
        job_queue.append_job_log(execution, filler)
        execution.refresh_from_db()
        self.assertLessEqual(
            len(execution.logs.encode("utf-8")), constants.JOB_LOG_MAX_BYTES
        )

    def test_metrics_ingest_updates_host(self) -> None:
        """Persist metrics and update host status."""
        metric = metrics_ingest.record_metrics(
            self.host,
            {
                "cpu_percent": 1.5,
                "memory_percent": 2.5,
                "disk_percent": 3.5,
                "load_1": 0.2,
                "packages_pending_updates": 12,
                "os_version": "Ubuntu 24.04",
                "cpu_cores": 8,
                "total_memory_bytes": 17179869184,
                "disk_total_bytes": 107374182400,
                "disk_used_bytes": 53687091200,
                "disk_read_bytes": 1024,
                "disk_write_bytes": 2048,
                "package_versions": {"openssh-server": "1:9.6p1-1"},
                "agent_version": "1.2.3",
                "last_update_at": timezone.now().isoformat(),
            },
        )

        self.host.refresh_from_db()
        self.assertEqual(metric.cpu_percent, 1.5)
        self.assertEqual(metric.packages_pending_updates, 12)
        self.assertEqual(self.host.status, Host.Status.ONLINE)
        self.assertEqual(self.host.agent_version, "1.2.3")
        self.assertEqual(self.host.last_cpu_percent, 1.5)
        self.assertEqual(self.host.last_memory_percent, 2.5)
        self.assertEqual(self.host.last_disk_percent, 3.5)
        self.assertEqual(self.host.packages_pending_updates, 12)
        self.assertEqual(self.host.os_version, "Ubuntu 24.04")
        self.assertEqual(self.host.cpu_cores, 8)
        self.assertEqual(self.host.total_memory_bytes, 17179869184)
        self.assertEqual(self.host.disk_total_bytes, 107374182400)
        self.assertEqual(self.host.disk_used_bytes, 53687091200)
        self.assertEqual(self.host.disk_read_bytes, 1024)
        self.assertEqual(self.host.disk_write_bytes, 2048)
        self.assertEqual(self.host.package_versions, {"openssh-server": "1:9.6p1-1"})
        empty_metric = metrics_ingest.record_metrics(self.host, {})
        self.assertIsNone(empty_metric.last_update_at)

    def test_metrics_ingest_handles_invalid_timestamp(self) -> None:
        """Ignore invalid timestamps in metrics payloads."""
        metric = metrics_ingest.record_metrics(
            self.host,
            {"last_update_at": "not-a-timestamp"},
        )

        self.assertIsNone(metric.last_update_at)

    def test_metrics_ingest_normalizes_naive_timestamp(self) -> None:
        """Convert naive timestamps to timezone-aware values."""
        metric = metrics_ingest.record_metrics(
            self.host,
            {
                "last_update_at": datetime(2024, 1, 1, 12, 0, 0, tzinfo=dt_timezone.utc)
                .replace(tzinfo=None)
                .isoformat(),
            },
        )

        self.assertIsNotNone(metric.last_update_at)
        self.assertTrue(timezone.is_aware(metric.last_update_at))
