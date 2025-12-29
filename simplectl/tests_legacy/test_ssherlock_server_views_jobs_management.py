# Path: simplectl/tests_legacy/test_ssherlock_server_views_jobs_management.py
# Description: Validate Simplectl server job management views beyond creation.
"""Test job management views such as audit logging and runner coordination."""
# Django model managers are dynamic and these tests intentionally mirror flows,
# so pylint requires disabling the related warnings.

import json
import logging
from pathlib import Path
from unittest.mock import patch

from django.db import DatabaseError
from django.test import Client, TestCase
from django.urls import reverse
from simplectl_server.models import (
    AuditLogEntry,
    BastionHost,
    Credential,
    Job,
    LlmApi,
    RunnerHeartbeat,
    SecurityProfile,
    TargetHost,
)
from simplectl_server.services import credit_ledger, job_log_service
from simplectl_server.utils import get_job_log_path, read_full_job_log
from tests import factories

from .test_simplectl_server_views_shared import SIMPLECTL_SERVER_RUNNER_TOKEN


class TestAuditLogging(TestCase):
    """Tests for credential and job audit logging."""

    def setUp(self):
        """Provision shared data for audit logging assertions."""
        self.client = Client()
        self.user = factories.create_user(
            username="audit-user",
            email="audit@example.com",
            password="Password123!",
        )
        self.client.login(username="audit-user", password="Password123!")
        self.llm_api = factories.create_llm_api(user=self.user)
        self.credential = factories.create_credential(user=self.user)
        self.target_host = factories.create_target_host(user=self.user)
        credit_ledger.credit_wallet(user=self.user, amount=10, reason="Audit tests")

    def test_credential_creation_generates_audit_log(self):
        """Ensure credential creation writes an audit log entry."""
        data = {
            "credential_name": "audit-credential",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "username": "audit-username",
            "password": "audit-password",
            "user": self.user.id,
        }
        response = self.client.post(reverse("add_object", args=["credential"]), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/credential_list")

        log_entry = AuditLogEntry.objects.filter(
            event_type=AuditLogEntry.EventType.CREDENTIAL_CREATED,
        ).latest("created_at")
        self.assertEqual(log_entry.user, self.user)
        self.assertEqual(log_entry.target_type, "credential")
        self.assertIn("audit-credential", log_entry.metadata["credential_name"])

    def test_job_creation_generates_audit_log(self):
        """Ensure job creation inserts audit entries."""
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host": [self.target_host.id],
            "instructions": "Audit job",
        }
        response = self.client.post(reverse("create_job"), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/job_list")

        logs = AuditLogEntry.objects.filter(
            event_type=AuditLogEntry.EventType.JOB_CREATED,
        )
        self.assertEqual(logs.count(), 1)
        log = logs.first()
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.target_type, "job")
        self.assertIn("Audit job", log.metadata["instructions"])

    def test_job_creation_persists_custom_max_steps(self):
        """Ensure job creation saves a custom max-step value per job."""
        payload = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host": [self.target_host.id],
            "instructions": "Custom limit job",
            "max_steps": 12,
        }
        response = self.client.post(reverse("create_job"), payload)
        self.assertEqual(response.status_code, 302)
        job = Job.objects.filter(user=self.user).latest("created_at")
        self.assertEqual(job.max_steps, 12)


class TestRequestJob(TestCase):
    """Tests for the request_job view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            email="testuser@example.com",
            username="testuser@example.com",
        )
        self.llm_api = LlmApi.objects.create(
            base_url="http://api.example.com",
            api_key="apikey123",
            user=self.user,
        )
        self.bastion_host = BastionHost.objects.create(
            hostname="bastion.example.com",
            user=self.user,
            port=22,
        )
        self.credential = Credential.objects.create(
            credential_name="admin",
            user=self.user,
            username="admin",
            password="password",
            sudo_password="sudo-password",
        )
        self.target_host = TargetHost.objects.create(
            hostname="target.example.com",
            user=self.user,
            port=22,
        )
        self.security_profile = SecurityProfile.objects.create(
            user=self.user,
            name="Prod Safeguards",
            rules="Block destructive commands.",
        )

        self.job1 = Job.objects.create(
            status="Running",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 1 instructions",
            user=self.user,
        )
        self.job1.target_host.add(self.target_host)

        self.job2 = Job.objects.create(
            status="Pending",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 2 instructions",
            user=self.user,
            security_profile=self.security_profile,
        )
        self.job2.target_host.add(self.target_host)

        self.job3 = Job.objects.create(
            status="Pending",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 3 instructions",
            user=self.user,
        )
        self.job3.target_host.add(self.target_host)

        credit_ledger.credit_wallet(
            user=self.user,
            amount=10,
            reason="Request job funding",
        )

    def test_no_private_key_provided(self):
        """Test that 400 is returned if no private key is provided."""
        response = self.client.get(reverse("request_job"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["message"],
            "Authorization header not provided.",
        )

    def test_incorrect_private_key(self):
        """Test that 404 is returned if an incorrect private key is provided."""
        headers = {"HTTP_AUTHORIZATION": "Bearer wrongprivatekey"}
        response = self.client.get(reverse("request_job"), **headers)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["message"], "Authorization token incorrect.")

    def test_oldest_pending_job_is_returned(self):
        """Test that the oldest pending job is returned."""
        headers = {"HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}"}
        response = self.client.get(reverse("request_job"), **headers)
        self.assertEqual(response.status_code, 200)
        job_data = json.loads(response.content)

        self.assertEqual(job_data["id"], str(self.job2.id))
        self.assertEqual(job_data["instructions"], self.job2.instructions)
        self.assertEqual(job_data["llm_api_baseurl"], self.llm_api.base_url)
        self.assertEqual(job_data["llm_api_api_key"], self.llm_api.api_key)
        self.assertEqual(job_data["bastion_host_hostname"], self.bastion_host.hostname)
        self.assertEqual(job_data["bastion_host_port"], self.bastion_host.port)
        self.assertEqual(
            job_data["credentials_for_bastion_host_username"],
            self.credential.username,
        )
        self.assertEqual(job_data["target_host_hostname"], self.target_host.hostname)
        self.assertEqual(job_data["target_host_port"], self.target_host.port)
        self.assertEqual(
            job_data["credentials_for_target_host_username"],
            self.credential.username,
        )
        self.assertEqual(
            job_data["credentials_for_target_host_sudo_password"],
            self.credential.sudo_password,
        )
        self.assertEqual(job_data["security_profile_id"], str(self.security_profile.id))
        self.assertEqual(
            job_data["security_profile_rules"],
            self.security_profile.rules,
        )
        self.assertEqual(job_data["max_steps"], Job.DEFAULT_MAX_STEPS)

    def test_no_pending_jobs(self):
        """Return a 200 response with a friendly message when no jobs exist."""
        Job.objects.all().delete()
        headers = {"HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}"}
        response = self.client.get(reverse("request_job"), **headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], "No pending jobs found.")

    @patch("simplectl_server.views.runner_api.logger")
    @patch(
        "simplectl_server.views.runner_api._claim_next_pending_job",
        side_effect=DatabaseError("Test exception"),
    )
    def test_request_job_exception_handling(self, mock_claim_job, mock_logger):
        """Test that a database error when fetching jobs returns a 500."""
        headers = {"HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}"}
        request_logger = logging.getLogger("django.request")
        original_state = request_logger.disabled
        request_logger.disabled = True
        try:
            response = self.client.get(reverse("request_job"), **headers)
        finally:
            request_logger.disabled = original_state
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["message"], "Failed to load pending jobs.")
        mock_claim_job.assert_called_once()
        mock_logger.exception.assert_called_once()

    def test_request_job_records_runner_heartbeat(self):
        """Ensure the runner heartbeat is updated when a job is requested."""
        headers = {
            "HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
            "HTTP_X_RUNNER_ID": "runner-123",
            "HTTP_USER_AGENT": "pytest-agent",
        }
        response = self.client.get(reverse("request_job"), **headers)
        self.assertEqual(response.status_code, 200)
        heartbeat = RunnerHeartbeat.objects.get(runner_identifier="runner-123")
        self.assertEqual(heartbeat.last_ip_address, "127.0.0.1")
        self.assertEqual(heartbeat.last_user_agent, "pytest-agent")

    def test_request_job_marks_job_running(self):
        """Ensure jobs transition to running when provided to a runner."""
        headers = {"HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}"}
        response = self.client.get(reverse("request_job"), **headers)
        self.assertEqual(response.status_code, 200)

        self.job2.refresh_from_db()
        self.assertEqual(self.job2.status, "Running")
        self.assertIsNotNone(self.job2.started_at)

        self.job3.refresh_from_db()
        self.assertEqual(self.job3.status, "Pending")


class JobOwnershipTests(TestCase):
    """Ensure job actions remain scoped to the owning user."""

    def setUp(self):
        """Create job owner, non-owner, and sample jobs."""
        self.owner = factories.create_user(
            username="job-owner",
            email="job.owner@example.com",
            password="password123",
        )
        self.other_user = factories.create_user(
            username="job-observer",
            email="job.observer@example.com",
            password="password123",
        )
        self.failed_job = factories.create_job(user=self.owner, status="Failed")
        self.running_job = factories.create_job(user=self.owner, status="Running")

    def test_retry_job_returns_404_for_non_owner(self):
        """Return 404 when retrying another user's job."""
        self.client.login(username="job-observer", password="password123")
        response = self.client.get(reverse("retry_job", args=[str(self.failed_job.id)]))
        self.assertEqual(response.status_code, 404)
        self.failed_job.refresh_from_db()
        self.assertEqual(self.failed_job.status, "Failed")

    def test_cancel_job_returns_404_for_non_owner(self):
        """Return 404 when canceling another user's job."""
        self.client.login(username="job-observer", password="password123")
        response = self.client.get(
            reverse("cancel_job", args=[str(self.running_job.id)]),
        )
        self.assertEqual(response.status_code, 404)
        self.running_job.refresh_from_db()
        self.assertEqual(self.running_job.status, "Running")

    def test_view_job_returns_404_for_non_owner(self):
        """Return 404 when viewing another user's job details."""
        self.client.login(username="job-observer", password="password123")
        response = self.client.get(reverse("view_job", args=[str(self.running_job.id)]))
        self.assertEqual(response.status_code, 404)


class TestViewJobObjectLinks(TestCase):
    """Ensure job detail pages surface edit links for related resources."""

    def setUp(self):
        """Create a user, related objects, and authenticate for view access."""
        self.user = factories.create_user(
            username="job-viewer",
            email="job.viewer@example.com",
            password="Password123!",
        )
        self.client.login(username="job-viewer", password="Password123!")
        self.llm_api = factories.create_llm_api(user=self.user)
        self.bastion_host = factories.create_bastion_host(user=self.user)
        self.bastion_credential = factories.create_credential(
            user=self.user,
            credential_name="bastion-creds",
        )
        self.target_credential = factories.create_credential(
            user=self.user,
            credential_name="target-creds",
        )
        self.target_host = factories.create_target_host(user=self.user)
        self.security_profile = factories.create_security_profile(user=self.user)
        self.job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.bastion_credential,
            credentials_for_target_host=self.target_credential,
            target_hosts=[self.target_host],
            security_profile=self.security_profile,
        )

    def test_job_detail_links_to_related_edit_forms(self):
        """Render edit links for each object referenced in the job view."""
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertEqual(response.status_code, 200)
        object_urls = [
            reverse("edit_object", args=["target_host", str(self.target_host.id)]),
            reverse("edit_object", args=["credential", str(self.target_credential.id)]),
            reverse(
                "edit_object",
                args=["credential", str(self.bastion_credential.id)],
            ),
            reverse("edit_object", args=["bastion_host", str(self.bastion_host.id)]),
            reverse("edit_object", args=["llm_api", str(self.llm_api.id)]),
            reverse(
                "edit_object",
                args=["security_profile", str(self.security_profile.id)],
            ),
        ]
        for url in object_urls:
            self.assertContains(response, f'href="{url}"')
        self.assertContains(response, "text-sky-400")


class TestRetryJob(TestCase):
    """Tests for the retry_job view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        self.llm_api = factories.create_llm_api(
            base_url="http://api.example.com",
            api_key="apikey123",
            user=self.user,
        )
        self.bastion_host = factories.create_bastion_host(
            hostname="bastion.example.com",
            user=self.user,
            port=22,
        )
        self.credential = factories.create_credential(
            credential_name="admin",
            user=self.user,
            username="admin",
            password="password",
        )
        self.target_host = factories.create_target_host(
            hostname="target.example.com",
            user=self.user,
            port=22,
        )

        self.failed_job = factories.create_job(
            status="Failed",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 1 instructions",
            user=self.user,
            target_hosts=[self.target_host],
        )

        self.completed_job = factories.create_job(
            status="Completed",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 2 instructions",
            user=self.user,
            target_hosts=[self.target_host],
        )

    def test_retry_failed_job_authenticated(self):
        """Test retrying a failed job while authenticated changes its status to Pending."""
        self.client.login(username="testuser", password="password")
        self.assertEqual(self.failed_job.status, "Failed")
        response = self.client.get(reverse("retry_job", args=[self.failed_job.pk]))
        self.failed_job.refresh_from_db()
        self.assertEqual(self.failed_job.status, "Pending")
        self.assertEqual(response.status_code, 302)

    def test_retry_failed_job_not_authenticated(self):
        """Test retrying a failed job while not authenticated redirects to login page."""
        response = self.client.get(reverse("retry_job", args=[self.failed_job.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/retry/job/{self.failed_job.pk}",
        )

    def test_retry_completed_job_authenticated(self):
        """Test retrying a completed job resets its status to Pending."""
        self.client.login(username="testuser", password="password")
        self.assertEqual(self.completed_job.status, "Completed")
        response = self.client.get(reverse("retry_job", args=[self.completed_job.pk]))
        self.completed_job.refresh_from_db()
        self.assertEqual(self.completed_job.status, "Pending")
        self.assertEqual(response.status_code, 302)

    def test_retry_job_non_existent_job(self):
        """Test retrying a non-existent job returns 404."""
        self.client.login(username="testuser", password="password")
        invalid_uuid = "00000000-0000-0000-0000-000000000000"
        response = self.client.get(reverse("retry_job", args=[invalid_uuid]))
        self.assertEqual(response.status_code, 404)

    def test_retry_job_correct_response(self):
        """Test retrying a job returns the correct response."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("retry_job", args=[self.failed_job.pk]))
        self.assertEqual(response.status_code, 302)

    def test_retry_job_restores_compressed_log(self):
        """Ensure retrying a job restores the compressed log back to plaintext."""
        self.client.login(username="testuser", password="password")
        log_dir, log_file_path = get_job_log_path(self.failed_job.id)
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        Path(log_file_path).write_text(
            "2025-12-08 10:00:00 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n",
            encoding="utf-8",
        )
        compressed_path = job_log_service.compress_job_log(str(self.failed_job.id))
        self.assertFalse(Path(log_file_path).exists())
        self.assertTrue(Path(compressed_path).exists())

        response = self.client.get(reverse("retry_job", args=[self.failed_job.pk]))
        self.failed_job.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.failed_job.status, Job.Status.PENDING)

        # After retry the log should be restored to plaintext so the UI can render it.
        self.assertTrue(Path(log_file_path).exists())
        content = read_full_job_log(str(self.failed_job.id))
        self.assertIn("Waiting for runner to pick up job", content)

    def test_retry_job_skips_non_retryable_statuses(self):
        """Do not change status when the job cannot be retried."""
        self.client.login(username="testuser", password="password")
        running_job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job running",
            target_hosts=[self.target_host],
            status=Job.Status.RUNNING,
        )

        response = self.client.get(reverse("retry_job", args=[running_job.pk]))

        running_job.refresh_from_db()
        self.assertEqual(running_job.status, Job.Status.RUNNING)
        self.assertEqual(response.status_code, 302)


class TestCancelJob(TestCase):
    """Tests for the cancel_job view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        self.llm_api = factories.create_llm_api(
            base_url="http://api.example.com",
            api_key="apikey123",
            user=self.user,
        )
        self.bastion_host = factories.create_bastion_host(
            hostname="bastion.example.com",
            user=self.user,
            port=22,
        )
        self.credential = factories.create_credential(
            credential_name="admin",
            user=self.user,
            username="admin",
            password="password",
        )
        self.target_host = factories.create_target_host(
            hostname="target.example.com",
            user=self.user,
            port=22,
        )

        self.running_job = factories.create_job(
            status="Running",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 1 instructions",
            user=self.user,
            target_hosts=[self.target_host],
        )

        self.completed_job = factories.create_job(
            status="Completed",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 2 instructions",
            user=self.user,
            target_hosts=[self.target_host],
        )

    def test_cancel_running_job_authenticated(self):
        """Test canceling a running job while authenticated changes status to Canceled."""
        self.client.login(username="testuser", password="password")
        self.assertEqual(self.running_job.status, "Running")
        response = self.client.get(
            reverse("cancel_job", args=[self.running_job.pk]),
            HTTP_REFERER="/job_list",
        )
        self.running_job.refresh_from_db()
        self.assertEqual(self.running_job.status, "Canceled")
        self.assertEqual(response.status_code, 302)

    def test_cancel_running_job_not_authenticated(self):
        """Test canceling a running job while not authenticated redirects to login page."""
        response = self.client.get(reverse("cancel_job", args=[self.running_job.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/cancel_job/{self.running_job.pk}",
        )

    def test_cancel_completed_job_authenticated(self):
        """Test canceling a completed job while authenticated does not change status."""
        self.client.login(username="testuser", password="password")
        self.assertEqual(self.completed_job.status, "Completed")
        response = self.client.get(
            reverse("cancel_job", args=[self.completed_job.pk]),
            HTTP_REFERER="/job_list",
        )
        self.completed_job.refresh_from_db()
        self.assertEqual(self.completed_job.status, "Completed")
        self.assertEqual(response.status_code, 302)

    def test_cancel_completed_job_not_authenticated(self):
        """Test canceling a completed job while not authenticated redirects to login page."""
        response = self.client.get(reverse("cancel_job", args=[self.completed_job.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/cancel_job/{self.completed_job.pk}",
        )

    def test_cancel_non_existent_job_authenticated(self):
        """Test canceling a non-existent job while authenticated returns 404."""
        self.client.login(username="testuser", password="password")
        invalid_uuid = "00000000-0000-0000-0000-000000000000"
        response = self.client.get(reverse("cancel_job", args=[invalid_uuid]))
        self.assertEqual(response.status_code, 404)

    def test_cancel_job_no_http_referer(self):
        """Test canceling a job without HTTP_REFERER redirects to job list."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("cancel_job", args=[self.running_job.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/job_list")

    def test_cancel_job_appends_canceled_log_entry(self):
        """Ensure canceling a job writes a canceled line to the job log."""
        self.client.login(username="testuser", password="password")
        log_dir, log_file_path = get_job_log_path(self.running_job.id)
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        Path(log_file_path).write_text(
            "2025-12-08 10:00:00 Waiting for runner to pick up job...\n",
            encoding="utf-8",
        )

        response = self.client.get(
            reverse("cancel_job", args=[self.running_job.pk]),
            HTTP_REFERER="/view_job",
        )
        self.assertEqual(response.status_code, 302)

        content = read_full_job_log(str(self.running_job.id))
        self.assertIn("Waiting for runner to pick up job", content)
        self.assertIn("Job canceled", content)
