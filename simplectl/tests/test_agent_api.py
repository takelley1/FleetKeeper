# Path: simplectl/tests/test_agent_api.py
# Description: Validate Simplectl agent API endpoints.
"""Tests for agent-facing API endpoints."""

import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from simplectl_server.models import Host, Job, Metric
from simplectl_server.services import enrollment_tokens


class AgentApiTests(TestCase):
    """Exercise agent API endpoints with token authentication."""

    def setUp(self) -> None:
        """Create a user, host, and token for API tests."""
        self.user = get_user_model().objects.create_user(
            username="agent-admin",
            email="agent@example.com",
            password="strong-password-123",
        )
        self.host = Host.objects.create(
            user=self.user,
            hostname="node-1.example.com",
        )
        self.token_value, self.token_record = enrollment_tokens.create_enrollment_token(
            user=self.user,
        )
        self.auth_header = {"HTTP_AUTHORIZATION": f"Bearer {self.token_value}"}

    def test_register_agent_requires_auth(self) -> None:
        """Reject registration without a token."""
        response = self.client.post(
            "/api/agents/register",
            data=json.dumps({"hostname": "node-1"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)

    def test_register_agent_updates_host(self) -> None:
        """Accept registration and update host metadata."""
        response = self.client.post(
            "/api/agents/register",
            data=json.dumps(
                {
                    "hostname": self.host.hostname,
                    "agent_version": "1.0.0",
                    "environment": "staging",
                }
            ),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        self.host.refresh_from_db()
        self.assertEqual(self.host.agent_version, "1.0.0")
        self.assertEqual(self.host.environment, "staging")

    def test_register_agent_creates_host(self) -> None:
        """Create a new host during registration when missing."""
        response = self.client.post(
            "/api/agents/register",
            data=json.dumps({"hostname": "node-2.local"}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Host.objects.filter(hostname="node-2.local", user=self.user).exists()
        )

    def test_register_agent_accepts_payload_token(self) -> None:
        """Allow token authentication via the JSON payload."""
        response = self.client.post(
            "/api/agents/register",
            data=json.dumps(
                {
                    "token": self.token_value,
                    "hostname": "payload-host",
                },
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)

    def test_register_agent_requires_hostname(self) -> None:
        """Reject registration without a hostname."""
        response = self.client.post(
            "/api/agents/register",
            data=json.dumps({"agent_version": "1.0.0"}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_register_agent_rejects_hostname_collision(self) -> None:
        """Reject enrollment when a hostname already belongs to another user."""
        other_user = get_user_model().objects.create_user(
            username="other-user",
            email="other@example.com",
            password="strong-password-123",
        )
        Host.objects.create(user=other_user, hostname="collision.local")

        response = self.client.post(
            "/api/agents/register",
            data=json.dumps({"hostname": "collision.local"}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 409)

    def test_register_agent_rejects_invalid_json(self) -> None:
        """Reject malformed JSON payloads."""
        response = self.client.post(
            "/api/agents/register",
            data="{bad-json",
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_register_agent_rejects_non_object_json(self) -> None:
        """Reject JSON payloads that are not objects."""
        response = self.client.post(
            "/api/agents/register",
            data=json.dumps(["invalid"]),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_register_agent_rejects_invalid_token(self) -> None:
        """Reject invalid tokens during registration."""
        response = self.client.post(
            "/api/agents/register",
            data=json.dumps({"hostname": "node-1"}),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer invalid",
        )

        self.assertEqual(response.status_code, 401)

    def test_heartbeat_handles_invalid_json(self) -> None:
        """Allow heartbeats even with malformed JSON payloads."""
        response = self.client.post(
            f"/api/agents/heartbeat?hostname={self.host.hostname}",
            data="invalid-json",
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        self.host.refresh_from_db()
        self.assertIsNotNone(self.host.last_seen)

    def test_heartbeat_requires_auth(self) -> None:
        """Reject heartbeats without authentication."""
        response = self.client.post(
            "/api/agents/heartbeat",
            data=json.dumps({"hostname": self.host.hostname}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)

    def test_heartbeat_updates_status_when_valid(self) -> None:
        """Accept status updates when they are valid choices."""
        response = self.client.post(
            "/api/agents/heartbeat",
            data=json.dumps(
                {"hostname": self.host.hostname, "status": Host.Status.DEGRADED}
            ),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        self.host.refresh_from_db()
        self.assertEqual(self.host.status, Host.Status.DEGRADED)

    def test_heartbeat_requires_hostname(self) -> None:
        """Require hostnames for heartbeats."""
        response = self.client.post(
            "/api/agents/heartbeat",
            data=json.dumps({"status": Host.Status.ONLINE}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_heartbeat_rejects_unknown_host(self) -> None:
        """Reject heartbeats for hosts that do not exist."""
        response = self.client.post(
            "/api/agents/heartbeat",
            data=json.dumps(
                {"hostname": "missing.local", "status": Host.Status.ONLINE}
            ),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 404)

    def test_ingest_metrics_requires_json(self) -> None:
        """Reject invalid JSON when ingesting metrics."""
        response = self.client.post(
            "/api/agents/metrics",
            data="invalid",
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_ingest_metrics_requires_auth(self) -> None:
        """Reject metrics when authentication is missing."""
        response = self.client.post(
            "/api/agents/metrics",
            data=json.dumps({}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)

    def test_ingest_metrics_records_metric(self) -> None:
        """Persist metrics when authenticated."""
        response = self.client.post(
            "/api/agents/metrics",
            data=json.dumps(
                {
                    "hostname": self.host.hostname,
                    "cpu_percent": 1.2,
                    "memory_percent": 2.3,
                    "disk_percent": 4.5,
                    "load_1": 0.1,
                    "packages_pending_updates": 7,
                    "os_version": "Ubuntu 24.04",
                    "cpu_cores": 4,
                    "total_memory_bytes": 8589934592,
                    "disk_total_bytes": 21474836480,
                    "disk_used_bytes": 10737418240,
                    "disk_read_bytes": 4096,
                    "disk_write_bytes": 8192,
                    "package_versions": {"curl": "7.88.1"},
                },
            ),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        metric_id = response.json().get("metric_id")
        self.assertIsNotNone(metric_id)
        metric = Metric.objects.get(id=metric_id)
        self.assertEqual(metric.packages_pending_updates, 7)
        self.assertEqual(metric.os_version, "Ubuntu 24.04")
        self.assertEqual(metric.cpu_cores, 4)
        self.assertEqual(metric.total_memory_bytes, 8589934592)
        self.assertEqual(metric.disk_total_bytes, 21474836480)
        self.assertEqual(metric.disk_used_bytes, 10737418240)
        self.assertEqual(metric.disk_read_bytes, 4096)
        self.assertEqual(metric.disk_write_bytes, 8192)
        self.assertEqual(metric.package_versions, {"curl": "7.88.1"})
        self.host.refresh_from_db()
        self.assertEqual(self.host.packages_pending_updates, 7)
        self.assertEqual(self.host.os_version, "Ubuntu 24.04")
        self.assertEqual(self.host.cpu_cores, 4)
        self.assertEqual(self.host.total_memory_bytes, 8589934592)
        self.assertEqual(self.host.disk_total_bytes, 21474836480)
        self.assertEqual(self.host.disk_used_bytes, 10737418240)
        self.assertEqual(self.host.disk_read_bytes, 4096)
        self.assertEqual(self.host.disk_write_bytes, 8192)
        self.assertEqual(self.host.package_versions, {"curl": "7.88.1"})

    def test_poll_job_returns_empty(self) -> None:
        """Return a friendly response when no jobs are pending."""
        response = self.client.get(
            f"/api/agents/jobs/poll?hostname={self.host.hostname}",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("No pending jobs", response.json().get("message", ""))

    def test_poll_job_requires_auth(self) -> None:
        """Reject job polling without authentication."""
        response = self.client.get("/api/agents/jobs/poll")

        self.assertEqual(response.status_code, 401)

    def test_poll_job_claims_job(self) -> None:
        """Claim a job and return the signed payload."""
        Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
            spec={"command": "echo hi"},
        )

        response = self.client.get(
            f"/api/agents/jobs/poll?hostname={self.host.hostname}",
            **self.auth_header,
        )

        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertIn("signature", payload)
        self.assertEqual(payload["type"], Job.JobType.RUN_COMMAND)

    def test_ack_job_updates_status(self) -> None:
        """Mark job as running when acknowledged."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/ack",
            data=json.dumps({"hostname": self.host.hostname}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.RUNNING)

    def test_ack_job_rejects_invalid_payload(self) -> None:
        """Reject acknowledgements with invalid JSON payloads."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/ack",
            data="{bad-json",
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_ack_job_requires_auth(self) -> None:
        """Reject acknowledgements without authentication."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/ack",
            data=json.dumps({"hostname": self.host.hostname}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)

    def test_append_job_log_requires_execution(self) -> None:
        """Return 404 when execution is missing."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/logs",
            data=json.dumps({"hostname": self.host.hostname, "log": "hello"}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 404)

    def test_append_job_log_returns_not_found_for_unknown_job(self) -> None:
        """Return 404 when the job does not exist."""
        response = self.client.post(
            "/api/agents/jobs/11111111-1111-1111-1111-111111111111/logs",
            data=json.dumps({"hostname": self.host.hostname, "log": "missing"}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 404)

    def test_append_job_log_records_output(self) -> None:
        """Append logs for the latest execution."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )
        self.client.get(
            f"/api/agents/jobs/poll?hostname={self.host.hostname}",
            **self.auth_header,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/logs",
            data=json.dumps({"hostname": self.host.hostname, "log": "line"}),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertIn("line", job.executions.first().logs)

    def test_append_job_log_requires_auth(self) -> None:
        """Reject job log posts without authentication."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )
        self.client.get(
            f"/api/agents/jobs/poll?hostname={self.host.hostname}",
            **self.auth_header,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/logs",
            data=json.dumps({"hostname": self.host.hostname, "log": "line"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)

    def test_append_job_log_rejects_invalid_payload(self) -> None:
        """Reject malformed JSON payloads."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/logs",
            data="{bad-json",
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_complete_job_handles_missing_execution(self) -> None:
        """Return 404 when no execution exists."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/complete",
            data=json.dumps(
                {"hostname": self.host.hostname, "status": Job.Status.COMPLETED}
            ),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 404)

    def test_complete_job_rejects_invalid_payload(self) -> None:
        """Reject malformed JSON payloads on completion."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/complete",
            data="{bad-json",
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 400)

    def test_complete_job_returns_not_found_for_unknown_job(self) -> None:
        """Return 404 when the job does not exist."""
        response = self.client.post(
            "/api/agents/jobs/11111111-1111-1111-1111-111111111111/complete",
            data=json.dumps(
                {"hostname": self.host.hostname, "status": Job.Status.COMPLETED}
            ),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 404)

    def test_complete_job_requires_auth(self) -> None:
        """Reject job completion without authentication."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/complete",
            data=json.dumps(
                {"hostname": self.host.hostname, "status": Job.Status.COMPLETED}
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 401)

    def test_complete_job_updates_job(self) -> None:
        """Mark a job as completed with evidence."""
        job = Job.objects.create(
            user=self.user,
            host=self.host,
            job_type=Job.JobType.RUN_COMMAND,
        )
        self.client.get(
            f"/api/agents/jobs/poll?hostname={self.host.hostname}",
            **self.auth_header,
        )

        response = self.client.post(
            f"/api/agents/jobs/{job.id}/complete",
            data=json.dumps(
                {
                    "hostname": self.host.hostname,
                    "status": Job.Status.COMPLETED,
                    "exit_code": 0,
                }
            ),
            content_type="application/json",
            **self.auth_header,
        )

        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.COMPLETED)
