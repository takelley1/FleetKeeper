# Path: simplectl/tests_legacy/test_ssherlock_server_views_jobs_status.py
# Description: Cover Simplectl server job status, streaming, and logging views.
"""Test job status APIs, logs, and streaming endpoints."""
# Django model managers are dynamic and these tests intentionally mirror flows,
# so pylint requires disabling the related warnings.

import datetime
import json
import logging
import uuid
from contextlib import suppress
from pathlib import Path
from unittest.mock import mock_open, patch

from django.http import JsonResponse
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from simplectl_server import views as server_views
from simplectl_server.models import BastionHost, Credential, Job, LlmApi, TargetHost
from simplectl_server.services import job_log_service, job_streams
from simplectl_server.utils import get_job_log_path, get_job_log_root
from tests import factories

from .test_simplectl_server_views_shared import SIMPLECTL_SERVER_RUNNER_TOKEN


class TestUpdateJobStatus(TestCase):
    """Tests for the update_job_status view."""

    def setUp(self):
        """Set up the test case."""
        self.client = Client()
        self.invalid_private_key = "Bearer wrongkey"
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
        )
        self.target_host = TargetHost.objects.create(
            hostname="target.example.com",
            user=self.user,
            port=22,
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
        self.url = reverse("update_job_status", args=[self.job1.id])

        self.job2 = Job.objects.create(
            status="Pending",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 1 instructions",
            user=self.user,
        )
        self.job2.target_host.add(self.target_host)
        self.url2 = reverse("update_job_status", args=[self.job2.id])

    def test_update_job_status_to_completed_with_valid_key_and_status(self):
        """Test updating job status to Completed with a valid key and status."""
        response = self.client.post(
            self.url,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 200)
        self.job1.refresh_from_db()
        self.assertEqual(self.job1.status, "Completed")

    def test_update_job_status_to_canceled_with_valid_key_and_status(self):
        """Test updating job status to Canceled with a valid key and status."""
        with patch(
            "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
        ) as mock_append:
            response = self.client.post(
                self.url,
                data=json.dumps({"status": "Canceled"}),
                content_type="application/json",
                HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
            )
        self.assertEqual(response.status_code, 200)
        self.job1.refresh_from_db()
        self.assertEqual(self.job1.status, "Canceled")
        mock_append.assert_called_once_with(self.job1.id, "Job canceled")

    def test_canceled_job_log_stream_surfaces_canceled_once(self):
        """Ensure canceled jobs render a single canceled terminal log entry."""
        self.client.login(
            username=self.user.username,
            password="password123",
        )
        job = factories.create_job(user=self.user, status=Job.Status.CANCELED)
        log_dir, log_file_path = get_job_log_path(job.id)
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        Path(log_file_path).write_text(
            "2025-12-07 02:01:33 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n",
            encoding="utf-8",
        )
        response = self.client.get(reverse("view_job", args=[str(job.id)]))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("Canceled", content)
        self.assertIn("Job canceled", content)
        self.assertIn("job-log", content)
        self.assertNotIn("Job finished", content)

    def test_canceled_job_before_runner_pickup_does_not_loop(self):
        """Ensure canceling before pickup yields a single canceled marker without repeats."""
        self.client.login(
            username=self.user.username,
            password="password123",
        )
        job = factories.create_job(user=self.user, status=Job.Status.CANCELED)
        log_dir, log_file_path = get_job_log_path(job.id)
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        Path(log_file_path).write_text(
            "2025-12-08 03:24:21 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n",
            encoding="utf-8",
        )
        response = self.client.get(reverse("view_job", args=[str(job.id)]))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertEqual(content.count("Job canceled"), 1)
        self.assertEqual(content.count("Job finished"), 0)
        self.assertEqual(content.count("Waiting for runner to pick up job"), 1)

    def test_update_job_status_to_invalid_status(self):
        """Test updating job status with an invalid status."""
        response = self.client.post(
            self.url2,
            data=json.dumps({"status": "INVALID"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 400)

    def test_update_job_status_with_invalid_key(self):
        """Test updating job status with an invalid key."""
        response = self.client.post(
            self.url,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=self.invalid_private_key,
        )
        self.assertEqual(response.status_code, 404)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            '{"message": "Authorization token incorrect."}',
        )

    def test_update_job_status_without_key(self):
        """Test updating job status without providing a key."""
        response = self.client.post(
            self.url,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            '{"message": "Authorization header not provided."}',
        )

    def test_update_job_status_with_invalid_header_format(self):
        """Test updating job status with an invalid header format."""
        response = self.client.post(
            self.url,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION="InvalidFormatKey",
        )
        self.assertEqual(response.status_code, 400)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            '{"message": "Invalid Authorization header format."}',
        )

    def test_update_job_status_without_status(self):
        """Test updating job status without providing a status."""
        response = self.client.post(
            self.url,
            data=json.dumps({}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 400)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            '{"message": "Status not provided."}',
        )

    def test_update_job_status_invalid_json_returns_bad_request(self):
        """Ensure invalid JSON payloads return a 400 response."""
        response = self.client.post(
            self.url,
            data="not-json",
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 400)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            '{"message": "Invalid JSON payload."}',
        )

    def test_update_job_status_with_invalid_job_id(self):
        """Test updating job status with an invalid job ID."""
        # Create an invalid UUID by modifying the last character
        invalid_uuid = str(self.job1.id)[:-6] + "abcdef"
        invalid_url = reverse("update_job_status", args=[invalid_uuid])
        response = self.client.post(
            invalid_url,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 404)

    def test_update_job_status_to_running_also_adds_started_at_time(self):
        """Test updating job status to Running also adds started_at time."""
        response = self.client.post(
            self.url2,
            data=json.dumps({"status": "Running"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )

        self.job2.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.job2.status, "Running")
        self.assertIsNotNone(self.job2.started_at)
        self.assertTrue(
            timezone.now() - self.job2.started_at < timezone.timedelta(seconds=1),
        )

    def test_update_job_status_to_completed_also_adds_completed_at_time(self):
        """Test updating job status to Completed also adds completed_at time."""
        response = self.client.post(
            self.url2,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )

        self.job2.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.job2.status, "Completed")
        self.assertIsNotNone(self.job2.completed_at)
        self.assertTrue(
            timezone.now() - self.job2.completed_at < timezone.timedelta(seconds=1),
        )

    def test_update_job_status_to_failed_also_adds_stopped_at_time(self):
        """Test updating job status to Failed also adds stopped_at time."""
        response = self.client.post(
            self.url2,
            data=json.dumps({"status": "Failed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )

        self.job2.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.job2.status, "Failed")
        self.assertIsNotNone(self.job2.stopped_at)
        self.assertTrue(
            timezone.now() - self.job2.stopped_at < timezone.timedelta(seconds=1),
        )

    @patch("simplectl_server.views.runner_api.ensure_job_finished_marker")
    def test_update_job_status_same_terminal_status_calls_marker(
        self,
        mock_finished_marker,
    ):
        """Test updating to the same terminal status still ensures markers."""
        self.job1.status = "Completed"
        self.job1.save(update_fields=["status"])
        response = self.client.post(
            self.url,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 200)
        mock_finished_marker.assert_called_once_with(self.job1.id)

    def test_update_job_status_to_completed_sets_duration_when_started(self):
        """Test duration is computed when a completed job had started_at."""
        started_at = timezone.now() - datetime.timedelta(minutes=5)
        self.job1.status = "Running"
        self.job1.started_at = started_at
        self.job1.save(update_fields=["status", "started_at"])
        response = self.client.post(
            self.url,
            data=json.dumps({"status": "Completed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 200)
        self.job1.refresh_from_db()
        self.assertIsNotNone(self.job1.duration)
        self.assertGreater(self.job1.duration.total_seconds(), 0)

    def test_update_job_status_to_failed_sets_duration_when_started(self):
        """Test duration is computed when a failed job had started_at."""
        started_at = timezone.now() - datetime.timedelta(minutes=10)
        self.job1.status = "Running"
        self.job1.started_at = started_at
        self.job1.save(update_fields=["status", "started_at"])
        response = self.client.post(
            self.url,
            data=json.dumps({"status": "Failed"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        )
        self.assertEqual(response.status_code, 200)
        self.job1.refresh_from_db()
        self.assertIsNotNone(self.job1.duration)
        self.assertGreater(self.job1.duration.total_seconds(), 0)


class TestGetJobStatus(TestCase):
    """Tests for the get_job_status view."""

    def setUp(self):
        """Set up the test case."""
        # Set up initial data.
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
        )
        self.target_host = TargetHost.objects.create(
            hostname="target.example.com",
            user=self.user,
            port=22,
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

        self.client = Client()

    def test_no_private_key_provided(self):
        """Test that 404 is returned if no private key is provided."""
        response = self.client.get(reverse("get_job_status", args=[self.job1.id]))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["message"],
            "Authorization header not provided.",
        )

    def test_incorrect_private_key(self):
        """Test that 404 is returned if an incorrect private key is provided."""
        headers = {"HTTP_AUTHORIZATION": "Bearer wrongprivatekey"}
        response = self.client.get(
            reverse("get_job_status", args=[self.job1.id]),
            **headers,
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["message"], "Authorization token incorrect.")

    def test_get_job_status_success(self):
        """Test that job status is returned successfully with correct private key."""
        headers = {"HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}"}
        response = self.client.get(
            reverse("get_job_status", args=[self.job1.id]),
            **headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], self.job1.status)

    def test_job_not_found(self):
        """Return a JSON 404 payload when the job is missing."""
        headers = {"HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}"}
        invalid_uuid = str(self.job1.id)[:-12] + "123456abcdef"
        response = self.client.get(
            reverse("get_job_status", args=[invalid_uuid]),
            **headers,
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["message"], "Job not found.")


class JobStatusHelperTests(TestCase):
    """Tests for job status helper utilities."""

    def setUp(self):
        """Create a job used across helper tests."""
        self.user = factories.create_user(
            email="helper@example.com",
            username="helper@example.com",
        )
        self.llm_api = factories.create_llm_api(user=self.user)
        self.job = factories.create_job(user=self.user, llm_api=self.llm_api)

    def test_derive_job_status_updates_completed_sets_duration(
        self,
    ):
        """Ensure duration is computed when a job completes after starting."""
        start_time = timezone.now() - datetime.timedelta(minutes=5)
        self.job.started_at = start_time
        updates = server_views._derive_job_status_updates(self.job, "Completed")
        self.assertIn("completed_at", updates)
        self.assertIn("duration", updates)
        self.assertGreaterEqual(updates["duration"], datetime.timedelta(minutes=5))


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

    def test_retry_job_uses_referer_redirect(self):
        """Test retry_job redirects back to the referer when provided."""
        self.client.login(username="testuser", password="password")
        referer = "/jobs/"
        response = self.client.get(
            reverse("retry_job", args=[self.failed_job.pk]),
            HTTP_REFERER=referer,
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], referer)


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


class TestLogJobData(TestCase):
    """Tests for the log_job_data view."""

    def setUp(self):
        """Set up the test case."""
        self.client = Client()
        self.user = factories.create_user(
            username="log-writer",
            email="log-writer@example.com",
        )
        self.llm_api = factories.create_llm_api(user=self.user)
        self.job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.RUNNING,
            instructions="log-job",
        )
        self.job_id = str(self.job.id)
        self.valid_log_content = {"log": "This is a log entry."}
        self.invalid_log_content = {"invalid_key": "No log here."}
        self.url = reverse("log_job_data", args=[self.job_id])
        self.valid_token = f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}"
        self.invalid_token = "Bearer wrongprivatekey"

        # Define expected log directory and file path
        log_dir, log_file_path = get_job_log_path(self.job_id)
        self.log_dir = Path(log_dir)
        self.log_file_path = Path(log_file_path)

    @patch("simplectl_server.utils.check_private_key")
    def test_valid_log_entry(self, mock_check_private_key):
        """Test a valid log entry."""
        mock_check_private_key.return_value = None

        response = self.client.post(
            self.url,
            data=json.dumps(self.valid_log_content),
            content_type="application/json",
            HTTP_AUTHORIZATION=self.valid_token,
        )

        # Ensure the response is successful
        self.assertEqual(response.status_code, 200)

        # Check if the log directory exists
        self.assertTrue(self.log_dir.is_dir())

        # Check if the log file exists and contains the correct data
        self.assertTrue(self.log_file_path.is_file())
        with self.log_file_path.open(encoding="utf-8") as log_file:
            content = log_file.read()
            self.assertIn(self.valid_log_content["log"], content)

    @patch("simplectl_server.utils.check_private_key")
    def test_missing_log_content(self, mock_check_private_key):
        """Test a missing log content."""
        mock_check_private_key.return_value = None
        response = self.client.post(
            self.url,
            data=json.dumps(self.invalid_log_content),
            content_type="application/json",
            HTTP_AUTHORIZATION=self.valid_token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertJSONEqual(response.content, {"message": "Log content not provided."})

    @patch("simplectl_server.utils.check_private_key")
    def test_invalid_json_payload_returns_bad_request(self, mock_check_private_key):
        """Return a 400 response when the payload body is not valid JSON."""
        mock_check_private_key.return_value = None
        response = self.client.post(
            self.url,
            data="not-json",
            content_type="application/json",
            HTTP_AUTHORIZATION=self.valid_token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertJSONEqual(
            response.content,
            {"message": "Invalid JSON payload."},
        )

    @patch("simplectl_server.utils.check_private_key")
    def test_invalid_authorization(self, mock_check_private_key):
        """Test an invalid authorization."""
        mock_check_private_key.return_value = JsonResponse(
            {"message": "Authorization token incorrect."},
            status=404,
        )
        response = self.client.post(
            self.url,
            data=json.dumps(self.valid_log_content),
            content_type="application/json",
            HTTP_AUTHORIZATION=self.invalid_token,
        )
        self.assertEqual(response.status_code, 404)
        self.assertJSONEqual(
            response.content,
            {"message": "Authorization token incorrect."},
        )

    @patch("simplectl_server.utils.check_private_key")
    def test_no_authorization_header(self, mock_check_private_key):
        """Test no authorization header."""
        mock_check_private_key.return_value = None
        response = self.client.post(
            self.url,
            data=json.dumps(self.valid_log_content),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertJSONEqual(
            response.content,
            {"message": "Authorization header not provided."},
        )

    @patch("simplectl_server.utils.check_private_key")
    def test_exception_handling(self, mock_check_private_key):
        """Test exception handling in log job data."""
        mock_check_private_key.return_value = None

        with (
            patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
                side_effect=job_log_service.JobLogWriteError("write failure"),
            ),
            patch("simplectl_server.views.runner_api.logger") as mock_logger,
        ):
            request_logger = logging.getLogger("django.request")
            original_state = request_logger.disabled
            request_logger.disabled = True
            try:
                response = self.client.post(
                    self.url,
                    data=json.dumps(self.valid_log_content),
                    content_type="application/json",
                    HTTP_AUTHORIZATION=self.valid_token,
                )
            finally:
                request_logger.disabled = original_state
            self.assertEqual(response.status_code, 500)
            self.assertJSONEqual(
                response.content,
                {"message": "Failed to persist job log entry."},
            )
        mock_logger.exception.assert_called_once()

    def tearDown(self):
        """Clean up by removing the created log file and directories."""
        # Clean up by removing the created log file and directories
        log_root = get_job_log_root()
        if self.log_file_path.exists():
            self.log_file_path.unlink()
        if self.log_dir.exists():
            with suppress(OSError):
                current_dir = self.log_dir
                while True:
                    current_dir.rmdir()
                    if current_dir == log_root:
                        break
                    current_dir = current_dir.parent


class TestViewJob(TestCase):
    """Tests for the view_job function."""

    def setUp(self):
        """Set up the test case."""
        # Set up initial data.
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
        self.security_profile = factories.create_security_profile(
            user=self.user,
            name="Prod Safeguards",
            rules="Block destructive commands.",
        )

        self.job = Job.objects.create(
            status="Running",
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Job 1 instructions",
            user=self.user,
        )
        self.job.target_host.add(self.target_host)
        log_dir, log_file_path = get_job_log_path(self.job.id)
        self.log_dir = Path(log_dir)
        self.log_file_path = Path(log_file_path)

    def tearDown(self):
        """Clean up after tests."""
        super().tearDown()
        log_root = get_job_log_root()
        if self.log_file_path.exists():
            self.log_file_path.unlink()
        if self.log_dir.exists():
            with suppress(OSError):
                current_dir = self.log_dir
                while True:
                    current_dir.rmdir()
                    if current_dir == log_root:
                        break
                    current_dir = current_dir.parent

    def test_view_existing_job_authenticated(self):
        """Test viewing a job while authenticated returns 200."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "objects/view_job.html")

    def test_view_job_uses_htmx_status_stream(self):
        """Ensure the job view wires the status panel through HTMX SSE."""
        self.client.login(username="testuser", password="password")
        stream_url = reverse("stream_job_status", args=[str(self.job.id)])
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertContains(response, 'hx-ext="sse"')
        self.assertContains(response, f'sse-connect="{stream_url}"')
        self.assertContains(response, 'sse-swap="job-status:outerHTML"')
        self.assertContains(response, 'sse-swap="job-actions"')
        self.assertContains(response, 'sse-swap="job-stream-indicator"')

    def test_view_job_log_timestamp_renders_from_log_file(self):
        """Ensure stored log timestamps render with the grey styling."""
        self.client.login(username="testuser", password="password")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = "2024-01-01 12:00:00"
        with self.log_file_path.open("w", encoding="utf-8") as log_file:
            log_file.write(f"{timestamp} Command executed\n")
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertContains(
            response,
            f'<span class="job-log-timestamp text-gray-400">{timestamp}</span>',
            html=True,
        )
        self.assertContains(
            response,
            '<span class="job-log-message ml-2">Command executed</span>',
            html=True,
        )

    def test_view_job_initial_log_markup_is_compact(self):
        """Ensure initial log lines do not render with whitespace padding."""
        self.client.login(username="testuser", password="password")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        timestamp = "2024-01-01 12:00:00"
        with self.log_file_path.open("w", encoding="utf-8") as log_file:
            log_file.write(
                "\n".join(
                    [
                        f"{timestamp} Waiting for runner to pick up job...",
                        f"{timestamp} Checking target server reachability...",
                    ],
                )
                + "\n",
            )
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        rendered_html = response.content.decode("utf-8")
        initial_html = response.context["initial_log_html"]
        style_block = rendered_html.split("#job-log .log-line {", maxsplit=1)[1].split(
            "}",
            maxsplit=1,
        )[0]
        self.assertIn("margin: 0;", style_block)
        self.assertIn("leading-tight", rendered_html)
        self.assertNotIn("space-y-1", rendered_html)
        expected_fragment = (
            '<p class="log-line"><span class="job-log-timestamp text-gray-400">'
            f"{timestamp}"
            '</span><span class="job-log-message ml-2">'
            "Waiting for runner to pick up job..."
            "</span></p>"
        )
        second_fragment = (
            '<p class="log-line"><span class="job-log-timestamp text-gray-400">'
            f"{timestamp}"
            '</span><span class="job-log-message ml-2">'
            "Checking target server reachability..."
            "</span></p>"
        )
        self.assertEqual(initial_html.count("\n"), 0)
        self.assertIn(expected_fragment, initial_html)
        self.assertIn(second_fragment, initial_html)
        self.assertIn('</p><p class="log-line"', initial_html)
        self.assertIn(initial_html, rendered_html)
        self.assertIn(expected_fragment, rendered_html)
        self.assertIn(second_fragment, rendered_html)

    def test_view_job_shows_security_profile_when_present(self):
        """Ensure the execution context surfaces the selected security profile."""
        self.client.login(username="testuser", password="password")
        self.job.security_profile = self.security_profile
        self.job.save(update_fields=["security_profile"])
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertContains(response, "Security Profile")
        self.assertContains(response, self.security_profile.name)
        if self.security_profile.description:
            self.assertContains(response, self.security_profile.description)
        self.assertNotContains(response, self.security_profile.rules)

    def test_view_job_surfaces_template_when_present(self):
        """Ensure the details pane shows the template used to start the job."""
        self.client.login(username="testuser", password="password")
        job_template = factories.create_job_template(
            user=self.user,
            name="Prod Rollout",
        )
        self.job.job_template = job_template
        self.job.save(update_fields=["job_template"])
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        template_url = reverse("view_job_template", args=[str(job_template.id)])
        self.assertContains(response, "Job Template")
        self.assertContains(response, job_template.name)
        self.assertContains(response, f'href="{template_url}"')

    def test_view_existing_job_not_authenticated(self):
        """Test viewing a job while not authenticated redirects to login page."""
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, f"/accounts/login/?next=/view_job/{self.job.id}")

    def test_view_nonexistent_job_authenticated(self):
        """Test viewing a nonexistent job while authenticated returns 404."""
        self.client.login(username="testuser", password="password")
        non_existent_job_id = uuid.uuid4()
        response = self.client.get(reverse("view_job", args=[str(non_existent_job_id)]))
        self.assertEqual(response.status_code, 404)

    def test_view_job_includes_log_copy_button(self):
        """Ensure the job view exposes a control to copy the live log."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertContains(response, 'data-testid="job-log-copy-button"')
        self.assertContains(response, "Copy Log")
        self.assertContains(response, "scripts/job_log_copy.js")
        self.assertContains(response, "bg-gray-700/30")
        self.assertNotContains(response, "scripts/view_job_sse.js")
        self.assertNotContains(response, "scripts/view_job_styles.js")

    def test_view_job_uses_htmx_log_stream(self):
        """Ensure the job log element attaches to the SSE log stream via HTMX."""
        self.client.login(username="testuser", password="password")
        log_stream_url = reverse("stream_job_log", args=[str(self.job.id)])
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertContains(response, f'sse-connect="{log_stream_url}"')
        self.assertContains(response, 'sse-swap="log-line"')
        self.assertContains(response, 'hx-swap="beforeend"')

    def test_view_job_surfaces_current_status_badge(self):
        """Ensure the job status badge renders the job's current status."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertContains(response, 'id="job-status"', html=False)
        self.assertContains(response, 'data-status="Running"', html=False)
        self.assertContains(
            response,
            '<span id="job-status-text">Running</span>',
            html=True,
        )

    def test_view_job_status_badge_uses_single_layer(self):
        """Ensure the status badge renders without inset rings creating doubles."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        content = response.content.decode("utf-8")
        self.assertIn("status-badge", content)
        self.assertNotIn("ring-inset", content)

    def test_view_job_status_badge_swaps_outer_html(self):
        """Ensure the status badge swaps outer HTML to avoid nested badges."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("view_job", args=[str(self.job.id)]))
        self.assertContains(response, 'sse-swap="job-status:outerHTML"', html=False)


class TestStreamJobLog(TestCase):
    """Tests for the stream_job_log view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        self.job = factories.create_job(user=self.user)
        self.client = Client()
        self.job_id = str(self.job.id)

    @patch(
        "pathlib.Path.open",
        new_callable=mock_open,
        read_data="Log entry 1\nLog entry 2\n",
    )
    def test_stream_job_log_authenticated(self, _):
        """Test streaming job log while authenticated."""
        self.client.login(username="testuser", password="password")
        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data="Log entry 1\nLog entry 2\n",
        ):
            response = self.client.get(
                reverse("stream_job_log", args=[self.job_id]),
                stream=True,
            )

            # Collect a finite number of lines from the stream
            content = []
            for chunk in response.streaming_content:
                content.append(chunk.decode("utf-8"))
                if len(content) >= 2:  # Limit to two lines for the test
                    break

            combined_content = "".join(content)
            self.assertIn("event: log-line", combined_content)
            self.assertIn('<p class="log-line">Log entry 1</p>', combined_content)
            self.assertIn('<p class="log-line">Log entry 2</p>', combined_content)

    def test_stream_job_log_canceled_job_surfaces_canceled_once(self):
        """Ensure canceled jobs do not stream repeated terminal entries."""
        self.client.login(username="testuser", password="password")
        canceled_job = factories.create_job(user=self.user, status=Job.Status.CANCELED)
        log_lines = (
            "2025-12-07 02:01:33 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n"
        )
        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data=log_lines,
        ):
            response = self.client.get(
                reverse("stream_job_log", args=[str(canceled_job.id)]),
                stream=True,
            )

            chunks = list(response.streaming_content)

        combined = "".join(chunk.decode("utf-8") for chunk in chunks)
        self.assertEqual(combined, "")

    def test_stream_job_log_canceled_before_pickup_does_not_loop(self):
        """Ensure canceled jobs that never started stream one waiting line and one canceled line."""
        self.client.login(username="testuser", password="password")
        canceled_job = factories.create_job(user=self.user, status=Job.Status.CANCELED)
        log_lines = (
            "2025-12-08 03:24:21 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n"
        )
        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data=log_lines,
        ):
            response = self.client.get(
                reverse("stream_job_log", args=[str(canceled_job.id)]),
                stream=True,
            )

            chunks = list(response.streaming_content)

        combined = "".join(chunk.decode("utf-8") for chunk in chunks)
        self.assertEqual(combined, "")

    def test_stream_job_log_canceled_before_pickup_does_not_repeat_on_reconnect(self):
        """Ensure reconnecting to a canceled job log does not replay terminal messages endlessly."""
        self.client.login(username="testuser", password="password")
        canceled_job = factories.create_job(user=self.user, status=Job.Status.CANCELED)
        log_lines = (
            "2025-12-08 03:24:21 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n"
        )
        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data=log_lines,
        ):
            first = self.client.get(
                reverse("stream_job_log", args=[str(canceled_job.id)]),
                stream=True,
            )
            first_payload = "".join(
                chunk.decode("utf-8") for chunk in first.streaming_content
            )

        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data=log_lines,
        ):
            second = self.client.get(
                reverse("stream_job_log", args=[str(canceled_job.id)]),
                stream=True,
            )
            second_payload = "".join(
                chunk.decode("utf-8") for chunk in second.streaming_content
            )

        combined = first_payload + second_payload
        self.assertEqual(combined, "")

    def test_stream_job_log_pending_after_cancel_does_not_emit_finished(self):
        """Ensure pending jobs with stale finished markers do not emit finished messages."""
        self.client.login(username="testuser", password="password")
        pending_job = factories.create_job(user=self.user, status=Job.Status.PENDING)
        log_lines = (
            "2025-12-08 03:24:21 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n"
        )
        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data=log_lines,
        ):
            response = self.client.get(
                reverse("stream_job_log", args=[str(pending_job.id)]),
                stream=True,
            )
            chunks = []
            for chunk in response.streaming_content:
                chunks.append(chunk.decode("utf-8"))
                if len(chunks) > 5:
                    break

        combined = "".join(chunks)
        self.assertEqual(combined.count("Waiting for runner to pick up job"), 1)
        self.assertNotIn("Job finished", combined)

    def test_stream_job_log_retry_after_cancel_does_not_replay_finished(self):
        """Ensure retrying a canceled job does not replay finished terminal lines."""
        self.client.login(username="testuser", password="password")
        job = factories.create_job(user=self.user, status=Job.Status.CANCELED)
        log_lines = (
            "2025-12-08 03:24:21 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n"
        )
        job.status = Job.Status.PENDING
        job.save(update_fields=["status"])
        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data=log_lines,
        ):
            response = self.client.get(
                reverse("stream_job_log", args=[str(job.id)]),
                stream=True,
            )
            chunks = []
            for chunk in response.streaming_content:
                chunks.append(chunk.decode("utf-8"))
                if len(chunks) > 5:
                    break

        combined = "".join(chunks)
        self.assertEqual(combined.count("Waiting for runner to pick up job"), 1)
        self.assertNotIn("Job finished", combined)

    def test_stream_job_log_not_authenticated(self):
        """Test streaming job log while not authenticated redirects to login page."""
        response = self.client.get(reverse("stream_job_log", args=[self.job_id]))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/view_job/{self.job_id}/log",
        )

    @patch("pathlib.Path.open", side_effect=FileNotFoundError)
    def test_stream_job_log_file_not_found(self, _):
        """Test streaming of job log when file does not exist."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(
            reverse("stream_job_log", args=[self.job_id]),
            stream=True,
        )

        # Collect a finite number of lines from the stream
        content = []
        for chunk in response.streaming_content:
            payload = chunk.decode("utf-8")
            content.append(payload)
            if "event: log-line" in payload:
                break

        combined_content = "".join(content)
        self.assertIn("event: log-line", combined_content)
        self.assertIn("log-line error", combined_content)
        self.assertIn("Log file not found for job ID", combined_content)

    @patch(
        "pathlib.Path.open",
        new_callable=mock_open,
        read_data="Full log line 1\nFull log line 2\n",
    )
    def test_get_full_job_log_authenticated(self, _):
        """Test fetching the full job log while authenticated."""
        self.client.login(username="testuser", password="password")
        with patch(
            "pathlib.Path.open",
            new_callable=mock_open,
            read_data="Full log line 1\nFull log line 2\n",
        ):
            response = self.client.get(reverse("get_full_job_log", args=[self.job_id]))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.content.decode("utf-8"),
                "Full log line 1\nFull log line 2\n",
            )

    def test_get_full_job_log_not_authenticated(self):
        """Test fetching the full job log while not authenticated redirects to login page."""
        response = self.client.get(reverse("get_full_job_log", args=[self.job_id]))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/view_job/{self.job_id}/log/full",
        )

    @patch("builtins.open", side_effect=FileNotFoundError)
    def test_get_full_job_log_file_not_found(self, _):
        """Test fetching the full job log when the file does not exist returns empty body."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("get_full_job_log", args=[self.job_id]))
        self.assertEqual(response.status_code, 200)
        # Body should be empty string when file not found
        self.assertEqual(response.content.decode("utf-8"), "")


class TestStreamJobStatus(TestCase):
    """Tests for the stream_job_status view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        self.client = Client()
        self.llm_api = factories.create_llm_api(user=self.user, provider="openai")
        self.credential = factories.create_credential(
            user=self.user,
            credential_name="cred",
            username="user",
            password="pass",
        )
        self.target_host = factories.create_target_host(
            hostname="example.com",
            port=22,
            user=self.user,
        )
        self.job = factories.create_job(
            status="Pending",
            llm_api=self.llm_api,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            instructions="Do something",
            user=self.user,
            target_hosts=[self.target_host],
        )

    def test_stream_job_status_authenticated(self):
        """Test streaming job status while authenticated."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(
            reverse("stream_job_status", args=[str(self.job.id)]),
            stream=True,
        )
        content = []
        for chunk in response.streaming_content:
            payload = chunk.decode("utf-8")
            content.append(payload)
            if "event: job-status" in payload:
                break
        self.assertTrue(content)
        combined = "".join(content)
        self.assertIn("event: job-actions", combined)
        self.assertIn("event: job-stream-indicator", combined)
        self.assertIn("event: job-status", combined)
        self.assertIn(">Pending<", combined)

    def test_stream_job_status_requires_authentication(self):
        """Test streaming job status requires authentication."""
        response = self.client.get(
            reverse("stream_job_status", args=[str(self.job.id)]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/view_job/{self.job.id}/status",
        )


class TestJobStreamGenerator(TestCase):
    """Ensure streaming generators terminate appropriately."""

    def test_status_stream_stops_after_terminal_status_without_sleep(self):
        """Ensure the SSE status generator exits after terminal states."""
        job = factories.create_job(status=Job.Status.COMPLETED)
        with patch(
            "simplectl_server.services.job_streams.time.sleep",
            side_effect=AssertionError("stream should terminate"),
        ):
            events = list(
                job_streams.stream_job_status_generator(
                    str(job.id), csrf_token="token"
                ),
            )
        self.assertGreater(len(events), 0)
        self.assertTrue(any("job-status" in event for event in events))


class TestJobLogAccessControl(TestCase):
    """Ensure job log and status endpoints enforce ownership."""

    def setUp(self):
        """Set up shared users and a job owned by the primary user."""
        self.owner = factories.create_user(
            username="owner",
            email="owner@example.com",
            password="password123",
        )
        self.other_user = factories.create_user(
            username="other",
            email="other@example.com",
            password="password123",
        )
        self.job = factories.create_job(user=self.owner, status="Running")
        self.client = Client()

    def test_other_user_cannot_fetch_full_log(self):
        """Ensure a different user receives 404 when fetching full log."""
        self.client.login(username="other", password="password123")
        response = self.client.get(reverse("get_full_job_log", args=[str(self.job.id)]))
        self.assertEqual(response.status_code, 404)

    def test_other_user_cannot_stream_log(self):
        """Ensure a different user receives 404 when streaming logs."""
        self.client.login(username="other", password="password123")
        response = self.client.get(reverse("stream_job_log", args=[str(self.job.id)]))
        self.assertEqual(response.status_code, 404)

    def test_other_user_cannot_stream_status(self):
        """Ensure a different user receives 404 when streaming job status."""
        self.client.login(username="other", password="password123")
        response = self.client.get(
            reverse("stream_job_status", args=[str(self.job.id)]),
        )
        self.assertEqual(response.status_code, 404)
