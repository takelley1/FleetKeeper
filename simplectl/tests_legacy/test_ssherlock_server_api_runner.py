# Path: simplectl/tests_legacy/test_ssherlock_server_api_runner.py
# Description: Validate runner API views handle edge cases and error flows.
"""Tests for runner API behaviours and helper utilities."""

import datetime
import importlib
import json
import os
import tempfile
import uuid
from pathlib import Path
from unittest import mock

from django.db import DatabaseError, IntegrityError
from django.db.utils import NotSupportedError
from django.http import HttpResponse, JsonResponse
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from simplectl_server import constants
from simplectl_server.models import CreditTransaction, Job
from simplectl_server.services import credit_ledger, job_log_service
from simplectl_server.utils import get_job_log_path, read_full_job_log
from tests import factories

from .test_simplectl_server_views_shared import SIMPLECTL_SERVER_RUNNER_TOKEN

runner_api = importlib.import_module("simplectl_server.views.runner_api")


class RunnerApiErrorHandlingTests(TestCase):
    """Exercise error-handling paths in runner API views."""

    def setUp(self):
        """Set up shared fixtures."""
        self.factory = RequestFactory()
        self.user = factories.create_user(
            email="runner@example.com",
            username="runner@example.com",
        )
        self.llm_api = factories.create_llm_api(
            user=self.user,
            base_url="https://api.example.com",
            api_key="key",
        )
        self.job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="loggable",
            status=Job.Status.RUNNING,
        )

    def test_request_job_handles_heartbeat_error(self):
        """Ensure heartbeat persistence errors surface as 500 responses."""
        request = self.factory.get("/request_job")
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.record_runner_heartbeat_from_request",
                side_effect=IntegrityError("db-failure"),
            ),
            mock.patch("simplectl_server.views.runner_api.logger") as mock_logger,
        ):
            response = runner_api.request_job(request)
        self.assertEqual(response.status_code, 500)
        self.assertIn("Failed to record runner heartbeat", response.content.decode())
        mock_logger.exception.assert_called_once()

    def test_request_job_handles_pending_job_lookup_error(self):
        """Ensure errors fetching pending jobs are reported."""
        request = self.factory.get("/request_job")
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.record_runner_heartbeat_from_request",
            ),
            mock.patch(
                "simplectl_server.views.runner_api._claim_next_pending_job",
                side_effect=DatabaseError("boom"),
            ),
            mock.patch("simplectl_server.views.runner_api.logger") as mock_logger,
        ):
            response = runner_api.request_job(request)
        self.assertEqual(response.status_code, 500)
        self.assertIn("Failed to load pending jobs", response.content.decode())
        mock_logger.exception.assert_called_once()

    def test_request_job_paused_for_draining_returns_service_unavailable(self):
        """Ensure runners receive a maintenance response when dispatch is paused."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(JOB_DISPATCH_PAUSE_FILE=Path(temp_dir) / "drain.lock"),
        ):
            pause_flag = Path(temp_dir) / "drain.lock"
            pause_flag.write_text("paused", encoding="utf-8")
            request = self.factory.get("/request_job")

            with (
                mock.patch(
                    "simplectl_server.views.runner_api.check_private_key",
                    return_value=None,
                ),
                mock.patch(
                    "simplectl_server.views.runner_api.record_runner_heartbeat_from_request",
                ) as mock_heartbeat,
                mock.patch(
                    "simplectl_server.views.runner_api._claim_next_pending_job",
                ) as mock_claim,
                mock.patch(
                    "simplectl_server.views.runner_api.server_metrics.record_job_request",
                ) as mock_metric,
            ):
                response = runner_api.request_job(request)

        self.assertEqual(response.status_code, 503)
        self.assertIn("Job dispatch is paused", response.content.decode())
        mock_heartbeat.assert_called_once()
        mock_claim.assert_not_called()
        mock_metric.assert_called_once_with("draining")

    def test_request_job_fallback_skips_wallet_lock_when_unsupported(self):
        """Ensure request_job returns empty queue when wallet locks unsupported."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="lockless",
            status=Job.Status.PENDING,
        )
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = 0
        wallet.save(update_fields=["balance", "updated_at"])
        request = self.factory.get("/request_job")

        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.record_runner_heartbeat_from_request",
            ),
            mock.patch(
                "simplectl_server.views.runner_api._claim_job_with_row_lock",
                side_effect=NotSupportedError("row locks unsupported"),
            ),
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.lock_wallet_for_user",
                side_effect=NotSupportedError("wallet lock unsupported"),
            ),
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.get_or_create_wallet",
                return_value=wallet,
            ) as mock_wallet_reader,
        ):
            response = runner_api.request_job(request)

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.FAILED)
        self.assertEqual(response.status_code, 200)
        self.assertIn("No pending jobs found", response.content.decode())
        mock_wallet_reader.assert_called_once_with(self.user)

    def test_ensure_job_is_funded_handles_not_supported_lock(self):
        """Fallback to get_or_create_wallet when locks are unsupported."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.PENDING,
        )
        wallet = credit_ledger.get_or_create_wallet(self.user)
        with (
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.lock_wallet_for_user",
                side_effect=runner_api.NotSupportedError("no lock"),
            ) as mock_lock,
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.get_or_create_wallet",
                return_value=wallet,
            ) as mock_get_wallet,
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.ensure_wallet_has_credits",
            ) as mock_ensure,
        ):
            funded = runner_api._ensure_job_is_funded(job)

        self.assertTrue(funded)
        mock_lock.assert_called_once()
        mock_get_wallet.assert_called_once_with(job.user)
        mock_ensure.assert_called_once_with(wallet, constants.COMMAND_CREDIT_COST)

    def test_update_job_status_noop_for_terminal_status_calls_finished_marker(self):
        """Ensure terminal status replays trigger the finished marker helper."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job = factories.create_job(
                user=self.user,
                llm_api=self.llm_api,
                instructions="noop",
                status=Job.Status.COMPLETED,
            )
            request = self.factory.post(
                "/update_job_status",
                data=json.dumps({"status": Job.Status.COMPLETED}),
                content_type="application/json",
            )
            with mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ):
                response = runner_api.update_job_status(request, job.id)

            self.assertEqual(response.status_code, 200)
            _, log_path = get_job_log_path(str(job.id))
            compressed_path = Path(f"{log_path}.zst")
            self.assertTrue(compressed_path.exists())
            self.assertIn("---JOB-FINISHED---", read_full_job_log(str(job.id)))

    def test_update_job_status_terminal_repeat_short_circuits(self):
        """Ensure terminal updates short-circuit and call the finished marker helper."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="repeat",
            status=Job.Status.FAILED,
        )
        request = self.factory.post(
            "/update_job_status",
            data=json.dumps({"status": Job.Status.FAILED}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.ensure_job_finished_marker",
            ) as mock_finished,
        ):
            response = runner_api.update_job_status(request, job.id)

        self.assertEqual(response.status_code, 200)
        mock_finished.assert_called_once_with(job.id)

    def test_update_job_status_repeat_running_returns_ok(self):
        """Ensure repeated non-terminal statuses return early without finished markers."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="repeat",
            status=Job.Status.RUNNING,
        )
        request = self.factory.post(
            "/update_job_status",
            data=json.dumps({"status": Job.Status.RUNNING}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.ensure_job_finished_marker",
            ) as mock_finished,
        ):
            response = runner_api.update_job_status(request, job.id)

        self.assertEqual(response.status_code, 200)
        mock_finished.assert_not_called()

    def test_update_job_status_handles_persistence_failure(self):
        """Ensure persistence errors produce a 500 response."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="update",
            status=Job.Status.PENDING,
        )
        request = self.factory.post(
            "/update_job_status",
            data=json.dumps({"status": Job.Status.RUNNING}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch.object(Job, "save", side_effect=DatabaseError("persist")),
            mock.patch("simplectl_server.views.runner_api.logger") as mock_logger,
        ):
            response = runner_api.update_job_status(request, job.id)
        self.assertEqual(response.status_code, 500)
        payload = json.loads(response.content.decode())
        self.assertEqual(payload["message"], "Failed to update job status.")
        mock_logger.exception.assert_called_once()

    def test_update_job_status_terminal_transition_triggers_finished_marker(self):
        """Ensure transitions into a terminal state call the finished marker helper."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job = factories.create_job(
                user=self.user,
                llm_api=self.llm_api,
                instructions="complete",
                status=Job.Status.RUNNING,
            )
            job.started_at = timezone.now() - datetime.timedelta(seconds=30)
            job.save(update_fields=["status", "started_at"])
            request = self.factory.post(
                "/update_job_status",
                data=json.dumps({"status": Job.Status.COMPLETED}),
                content_type="application/json",
            )
            with mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ):
                response = runner_api.update_job_status(request, job.id)

            self.assertEqual(response.status_code, 200)
            job.refresh_from_db()
            self.assertEqual(job.status, Job.Status.COMPLETED)
            _, log_path = get_job_log_path(str(job.id))
            compressed_path = Path(f"{log_path}.zst")
            self.assertTrue(compressed_path.exists())
            self.assertIn("---JOB-FINISHED---", read_full_job_log(str(job.id)))

    def test_update_job_status_compresses_completed_log(self):
        """Ensure terminal transitions compress the associated job log."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="compress",
            status=Job.Status.RUNNING,
        )
        request = self.factory.post(
            "/update_job_status",
            data=json.dumps({"status": Job.Status.COMPLETED}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.compress_job_log",
            ) as mock_compress,
            mock.patch("simplectl_server.views.runner_api.ensure_job_finished_marker"),
        ):
            response = runner_api.update_job_status(request, job.id)

        self.assertEqual(response.status_code, 200)
        mock_compress.assert_called_once_with(str(job.id))

    def test_log_job_data_rejects_non_mapping_payload(self):
        """Ensure non-dict payloads are rejected."""
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps(["log line"]),
            content_type="application/json",
        )
        with mock.patch(
            "simplectl_server.views.runner_api.check_private_key",
            return_value=None,
        ):
            response = runner_api.log_job_data(request, self.job.id)
        self.assertEqual(response.status_code, 400)

    def test_ensure_job_is_funded_uses_wallet_lock(self):
        """Ensure funding checks use a locked wallet to avoid race conditions."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="funded",
            status=Job.Status.PENDING,
        )
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = constants.COMMAND_CREDIT_COST
        wallet.save(update_fields=["balance"])

        lock_calls: list[int] = []

        def fake_lock_wallet(_user):
            lock_calls.append(1)
            return wallet

        def unexpected_get(*_args, **_kwargs):
            raise AssertionError

        with (
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.lock_wallet_for_user",
                side_effect=fake_lock_wallet,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.get_or_create_wallet",
                side_effect=unexpected_get,
            ),
        ):
            self.assertTrue(runner_api._ensure_job_is_funded(job))

        self.assertEqual(len(lock_calls), 1)

    def test_log_job_data_appends_via_service(self):
        """Ensure valid payloads delegate to the job log service."""
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": "Runner output"}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
            ) as mock_append,
        ):
            response = runner_api.log_job_data(request, self.job.id)
        self.assertEqual(response.status_code, 200)
        mock_append.assert_called_once_with(str(self.job.id), "Runner output")

    def test_log_job_data_rejects_oversized_payload(self):
        """Ensure oversized log payloads are rejected to prevent disk abuse."""
        log_entry = "x" * (runner_api.LOG_ENTRY_MAX_BYTES + 1)
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": log_entry}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
            ) as mock_append,
        ):
            response = runner_api.log_job_data(request, self.job.id)
        self.assertEqual(response.status_code, 413)
        self.assertIn(
            "Log content exceeds the maximum allowed size",
            response.content.decode(),
        )
        mock_append.assert_not_called()

    def test_log_job_data_allows_payload_at_size_limit(self):
        """Ensure log payloads at the boundary are accepted."""
        log_entry = "y" * runner_api.LOG_ENTRY_MAX_BYTES
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": log_entry}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
            ) as mock_append,
        ):
            response = runner_api.log_job_data(request, self.job.id)
        self.assertEqual(response.status_code, 200)
        mock_append.assert_called_once_with(str(self.job.id), log_entry)

    def test_log_job_data_returns_not_found_for_missing_job(self):
        """Ensure log writes for unknown jobs return 404 and do not hit disk."""
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": "orphaned"}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
            ) as mock_append,
        ):
            response = runner_api.log_job_data(request, uuid.uuid4())
        self.assertEqual(response.status_code, 404)
        self.assertIn("Job not found", response.content.decode())
        mock_append.assert_not_called()

    def test_log_job_data_rejects_terminal_jobs(self):
        """Ensure logs are rejected once a job reaches a terminal status."""
        terminal_job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.COMPLETED,
        )
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": "too late"}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
            ) as mock_append,
        ):
            response = runner_api.log_job_data(request, terminal_job.id)
        self.assertEqual(response.status_code, 409)
        self.assertIn("not accepting log updates", response.content.decode())
        mock_append.assert_not_called()

    def test_log_job_data_rejects_when_log_file_exceeds_cap(self):
        """Ensure log appends are rejected once the log file is too large."""
        _, log_path = get_job_log_path(self.job.id)
        log_file = Path(log_path)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        log_file.write_bytes(b"a" * (runner_api.LOG_FILE_MAX_BYTES + 1))

        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": "too big"}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
            ) as mock_append,
        ):
            response = runner_api.log_job_data(request, self.job.id)

        self.assertEqual(response.status_code, 413)
        self.assertIn("Job log size limit exceeded", response.content.decode())
        mock_append.assert_not_called()

    def test_request_job_rejects_default_token_and_preserves_pending_job(self):
        """Ensure request_job refuses default tokens to avoid leaking job payloads."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="do-not-leak",
            status=Job.Status.PENDING,
        )
        request = self.factory.get(
            "/request_job",
            HTTP_AUTHORIZATION="Bearer myprivatekey",
        )

        with (
            mock.patch.dict(
                os.environ,
                {"SIMPLECTL_SERVER_RUNNER_TOKEN": "myprivatekey"},
                clear=True,
            ),
            override_settings(
                SIMPLECTL_SERVER_RUNNER_TOKEN="myprivatekey",
                DEBUG=False,
            ),
        ):
            response = runner_api.request_job(request)

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.PENDING)
        self.assertEqual(response.status_code, 401)
        body = response.content.decode()
        self.assertNotIn(str(job.id), body)
        self.assertNotIn("do-not-leak", body)

    def test_request_job_without_authorization_header_returns_error(self):
        """Ensure missing authorization headers do not expose job payloads."""
        factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="auth-required",
            status=Job.Status.PENDING,
        )
        request = self.factory.get("/request_job")

        with override_settings(DEBUG=False):
            response = runner_api.request_job(request)

        self.assertEqual(response.status_code, 400)
        body = response.content.decode()
        self.assertIn("Authorization header not provided", body)

    def test_request_job_handles_serialization_error(self):
        """Return a 500 when job serialization fails."""
        request = self.factory.get("/request_job")

        class BadJob:
            id = "bad-id"

            def dict(self):
                raise ValueError

        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api._claim_next_pending_job",
                return_value=BadJob(),
            ),
        ):
            response = runner_api.request_job(request)

        self.assertEqual(response.status_code, 500)
        self.assertIn("Failed to load pending jobs", response.content.decode())

    def test_request_job_requeues_when_pause_is_toggled_after_claim(self):
        """Return a pause response if dispatch pauses after a job was claimed."""
        pending_job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="pause-me",
            status=Job.Status.PENDING,
        )
        request = self.factory.get(
            "/request_job",
            HTTP_AUTHORIZATION="Bearer runnerkey",
        )

        with (
            override_settings(SIMPLECTL_SERVER_RUNNER_TOKEN="runnerkey"),
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.record_runner_heartbeat_from_request",
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_dispatch_control.is_job_dispatch_paused",
                side_effect=[False, True],
            ),
            mock.patch(
                "simplectl_server.views.runner_api._claim_next_pending_job",
                return_value=pending_job,
            ),
            mock.patch("simplectl_server.views.runner_api.server_metrics"),
        ):
            response = runner_api.request_job(request)

        pending_job.refresh_from_db()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(pending_job.status, Job.Status.PENDING)

    def test_log_job_data_returns_500_on_service_failure(self):
        """Ensure service errors are surfaced with diagnostic logging."""
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": "Runner output"}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
                side_effect=job_log_service.JobLogWriteError("io failure"),
            ) as mock_append,
            mock.patch("simplectl_server.views.runner_api.logger") as mock_logger,
        ):
            response = runner_api.log_job_data(request, self.job.id)
        self.assertEqual(response.status_code, 500)
        self.assertIn("Failed to persist job log entry.", response.content.decode())
        mock_append.assert_called_once()
        mock_logger.exception.assert_called_once()

    def test_log_job_data_handles_oserror_on_size_check(self):
        """Return 500 when log size cannot be inspected."""
        request = self.factory.post(
            "/log_job_data",
            data=json.dumps({"log": "content"}),
            content_type="application/json",
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.views.runner_api.Path.exists", return_value=True
            ),
            mock.patch(
                "simplectl_server.views.runner_api.Path.stat",
                side_effect=OSError("stat fail"),
            ),
        ):
            response = runner_api.log_job_data(request, self.job.id)
        self.assertEqual(response.status_code, 500)
        self.assertIn("Failed to persist job log entry", response.content.decode())

    def test_compress_job_log_logs_warning_on_failure(self):
        """Ensure compression failures are logged but do not propagate."""
        with (
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.compress_job_log",
                side_effect=job_log_service.JobLogCompressionError("boom"),
            ),
            mock.patch("simplectl_server.views.runner_api.logger") as mock_logger,
        ):
            runner_api._compress_job_log("job-id")
        mock_logger.warning.assert_called_once()

    def test_get_job_status_returns_not_found(self):
        """Ensure missing jobs return a 404."""
        request = self.factory.get("/get_job_status")
        with mock.patch(
            "simplectl_server.views.runner_api.check_private_key",
            return_value=None,
        ):
            response = runner_api.get_job_status(
                request,
                "00000000-0000-0000-0000-000000000000",
            )
        self.assertEqual(response.status_code, 404)


class RunnerCreditGateTests(TestCase):
    """Ensure runner job claiming enforces ledger requirements."""

    def setUp(self):
        """Create shared fixtures for credit enforcement tests."""
        self.user = factories.create_user(
            email="ledger-runner@example.com",
            username="ledger-runner@example.com",
        )
        self.llm_api = factories.create_llm_api(user=self.user)

    def test_claim_job_without_funding_marks_job_failed(self):
        """Ensure unfunded jobs are not handed to runners."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.PENDING,
        )
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = 0
        wallet.save(update_fields=["balance"])

        claimed = runner_api._claim_next_pending_job()

        self.assertIsNone(claimed)
        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.FAILED)

    def test_claim_job_with_funding_succeeds(self):
        """Ensure runners receive jobs once credits are debited."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.PENDING,
        )
        credit_ledger.get_or_create_wallet(self.user)
        credit_ledger.credit_wallet(
            user=self.user,
            amount=constants.COMMAND_CREDIT_COST,
            reason="Runner funding",
        )

        claimed = runner_api._claim_next_pending_job()

        self.assertIsNotNone(claimed)
        self.assertEqual(claimed.id, job.id)
        self.assertEqual(claimed.status, Job.Status.RUNNING)

    def test_apply_job_status_update_logs_when_cancel_append_fails(self):
        """Warn when cancel log write fails but still update status."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.RUNNING,
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
                side_effect=job_log_service.JobLogWriteError("fail"),
            ),
            mock.patch("simplectl_server.views.runner_api.logger") as mock_logger,
            mock.patch(
                "simplectl_server.views.runner_api.ensure_job_finished_marker",
            ) as mock_finished,
        ):
            runner_api.apply_job_status_update(job, Job.Status.CANCELED)
        self.assertEqual(job.status, Job.Status.CANCELED)
        mock_logger.warning.assert_called_once()
        mock_finished.assert_called_once_with(job.id)

    def test_derive_job_status_updates_sets_stop_time(self):
        """Ensure canceled updates set stopped_at even without start time."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.RUNNING,
        )
        updates = runner_api._derive_job_status_updates(job, Job.Status.CANCELED)
        self.assertIn("stopped_at", updates)
        self.assertNotIn("duration", updates)

    def test_ensure_job_is_funded_falls_back_without_row_lock(self):
        """Ensure wallet retrieval falls back when row locks are unsupported."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.PENDING,
        )
        wallet = mock.Mock()
        with (
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.lock_wallet_for_user",
                side_effect=NotSupportedError("no lock"),
            ),
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.get_or_create_wallet",
                return_value=wallet,
            ) as mock_wallet,
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.ensure_wallet_has_credits",
            ) as mock_ensure,
        ):
            funded = runner_api._ensure_job_is_funded(job)
        self.assertTrue(funded)
        mock_wallet.assert_called_once_with(job.user)
        mock_ensure.assert_called_once_with(wallet, constants.COMMAND_CREDIT_COST)

    def test_derive_job_status_updates_sets_duration_for_terminal_jobs(self):
        """Ensure terminal updates compute durations when available."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.RUNNING,
        )
        job.started_at = timezone.now() - datetime.timedelta(seconds=10)
        updates = runner_api._derive_job_status_updates(job, Job.Status.FAILED)

        self.assertIn("stopped_at", updates)
        self.assertIn("duration", updates)
        self.assertGreater(updates["duration"].total_seconds(), 0)

    def test_derive_job_status_updates_sets_stop_time_without_duration(self):
        """Ensure terminal updates still capture stopped_at when start is missing."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.RUNNING,
        )

        updates = runner_api._derive_job_status_updates(job, Job.Status.FAILED)

        self.assertIn("stopped_at", updates)
        self.assertNotIn("duration", updates)

    def test_derive_job_status_updates_handles_canceled_state(self):
        """Ensure canceled jobs capture stopped_at even without durations."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.RUNNING,
        )

        updates = runner_api._derive_job_status_updates(job, Job.Status.CANCELED)

        self.assertIn("stopped_at", updates)


class RunnerApiParserTests(TestCase):
    """Validate parsing helpers reject malformed payloads."""

    def setUp(self):
        """Prepare a request factory for parser tests."""
        self.factory = RequestFactory()

    def test_parse_json_body_handles_invalid_json(self):
        """Ensure invalid JSON payloads surface a consistent error."""
        request = self.factory.post(
            "/parse",
            data="{invalid",
            content_type="application/json",
        )

        payload, response = runner_api.parse_json_body(
            request,
            {"status": str},
        )

        self.assertIsNone(payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid JSON payload.", response.content.decode())

    def test_parse_json_body_handles_missing_fields(self):
        """Ensure required fields are enforced by the parser."""
        request = self.factory.post(
            "/parse",
            data=json.dumps({}),
            content_type="application/json",
        )

        payload, response = runner_api.parse_json_body(
            request,
            {"status": str},
        )

        self.assertIsNone(payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Status not provided.", response.content.decode())

    def test_parse_json_body_handles_wrong_types(self):
        """Ensure fields with incorrect types are rejected."""
        request = self.factory.post(
            "/parse",
            data=json.dumps({"status": 123}),
            content_type="application/json",
        )

        payload, response = runner_api.parse_json_body(
            request,
            {"status": str},
        )

        self.assertIsNone(payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Status not provided.", response.content.decode())

    def test_parse_status_update_request_rejects_non_dict_payload(self):
        """Ensure status updates validate dictionary payloads."""
        request = self.factory.post(
            "/update_status",
            data=json.dumps(["invalid"]),
            content_type="application/json",
        )

        status, response = runner_api._parse_status_update_request(request)

        self.assertIsNone(status)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid JSON payload", response.content.decode())

    def test_parse_command_charge_request_handles_invalid_json(self):
        """Ensure invalid JSON payloads raise parsing errors."""
        request = self.factory.post(
            "/charge",
            data="{invalid",
            content_type="application/json",
        )

        command, response = runner_api._parse_command_charge_request(request)

        self.assertIsNone(command)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid JSON payload", response.content.decode())

    def test_parse_command_charge_request_rejects_non_dict_payload(self):
        """Ensure command charge parsing enforces dictionary payloads."""
        request = self.factory.post(
            "/charge",
            data=json.dumps(["ls -la"]),
            content_type="application/json",
        )

        command, response = runner_api._parse_command_charge_request(request)

        self.assertIsNone(command)
        self.assertEqual(response.status_code, 400)

    def test_parse_command_charge_request_requires_string_command(self):
        """Ensure command payloads must include a string command."""
        request = self.factory.post(
            "/charge",
            data=json.dumps({"command": 123}),
            content_type="application/json",
        )

        command, response = runner_api._parse_command_charge_request(request)

        self.assertIsNone(command)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Command not provided", response.content.decode())


class RunnerCommandChargeTests(TestCase):
    """Ensure command charge endpoint debits wallets correctly."""

    def setUp(self):
        """Create a funded user and job for charge tests."""
        self.user = factories.create_user(
            email="command@example.com",
            username="command@example.com",
        )
        self.job = factories.create_job(
            user=self.user,
            status=Job.Status.RUNNING,
        )
        self.wallet = credit_ledger.get_or_create_wallet(self.user)
        self.url = reverse("charge_command", args=[self.job.id])
        self.headers = {
            "HTTP_AUTHORIZATION": f"Bearer {SIMPLECTL_SERVER_RUNNER_TOKEN}",
        }
        self.factory = RequestFactory()

    def _post(self, payload):
        """Issue a POST request with shared headers."""
        return self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type="application/json",
            **self.headers,
        )

    def test_charge_command_debits_wallet_and_logs_transaction(self):
        """Ensure command charges subtract credits and record command details."""
        starting_balance = self.wallet.balance
        credit_ledger.credit_wallet(
            user=self.user,
            amount=5,
            reason="Command funding",
        )

        response = self._post({"command": "ls -la"})

        self.assertEqual(response.status_code, 200)
        self.wallet.refresh_from_db()
        expected_balance = starting_balance + 5 - constants.COMMAND_CREDIT_COST
        self.assertEqual(self.wallet.balance, expected_balance)
        # Pylint cannot infer Django's dynamic manager attributes in tests.

        transaction = CreditTransaction.objects.get(
            transaction_type=CreditTransaction.TransactionType.COMMAND_DEBIT,
        )
        self.assertEqual(transaction.job, self.job)
        self.assertIn("ls -la", transaction.description)

    def test_charge_command_returns_402_when_credits_missing(self):
        """Ensure insufficient credits fail the command and mark the job failed."""
        self.wallet.balance = 0
        self.wallet.save(update_fields=["balance"])
        response = self._post({"command": "apt update"})

        self.assertEqual(response.status_code, 402)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.FAILED)
        payload = json.loads(response.content.decode())
        self.assertIn("Insufficient credits", payload["message"])

    def test_charge_command_respects_private_key_failure(self):
        """Ensure private key validation short-circuits the charge view."""
        failure_response = HttpResponse(status=401)
        with mock.patch(
            "simplectl_server.views.runner_api.check_private_key",
            return_value=failure_response,
        ):
            response = self._post({"command": "whoami"})

        self.assertIs(response, failure_response)

    def test_charge_command_returns_parser_error_response(self):
        """Ensure parser errors bubble up without invoking ledger logic."""
        parser_error = JsonResponse({"message": "bad payload"}, status=400)
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api._parse_command_charge_request",
                return_value=(None, parser_error),
            ),
        ):
            response = self._post({"command": "pwd"})

        self.assertIs(response, parser_error)

    def test_charge_command_handles_value_error_from_credit_ledger(self):
        """Ensure validation errors from the ledger propagate as 400 responses."""
        with (
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api._parse_command_charge_request",
                return_value=("ls -la", None),
            ),
            mock.patch(
                "simplectl_server.views.runner_api.credit_ledger.debit_for_command",
                side_effect=ValueError("invalid command"),
            ),
        ):
            response = self._post({"command": "ls -la"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("invalid command", response.content.decode())

    def test_charge_command_rejects_whitespace_only_commands(self):
        """Ensure blank commands are rejected before hitting the ledger."""
        with mock.patch(
            "simplectl_server.views.runner_api.credit_ledger.debit_for_command",
            side_effect=AssertionError("debit should not be invoked"),
        ):
            response = self._post({"command": "  \n\t "})

        self.assertEqual(response.status_code, 400)
        self.assertIn("Command not provided", response.content.decode())

    def test_charge_command_rejects_terminal_job_status(self):
        """Ensure terminal jobs refuse command charges."""
        self.job.status = Job.Status.COMPLETED
        self.job.save(update_fields=["status"])
        with mock.patch(
            "simplectl_server.views.runner_api.credit_ledger.debit_for_command",
            side_effect=AssertionError("debit should not be invoked"),
        ):
            response = self._post({"command": "ls -la"})

        self.assertEqual(response.status_code, 409)
        self.assertIn("not accepting command charges", response.content.decode())

    def test_charge_command_returns_not_found_for_missing_job(self):
        """Ensure missing jobs return a JSON 404 response."""
        missing_job_id = uuid.uuid4()
        url = reverse("charge_command", args=[missing_job_id])
        response = self.client.post(
            url,
            data=json.dumps({"command": "ls"}),
            content_type="application/json",
            **self.headers,
        )

        self.assertEqual(response.status_code, 404)
        self.assertIn("Job not found", response.content.decode())

    def test_request_job_respects_pause_after_claim(self):
        """Ensure pause toggles mid-request return 503 and leave job pending."""
        llm_api = factories.create_llm_api(user=self.user)
        job = factories.create_job(
            user=self.user,
            llm_api=llm_api,
            status=Job.Status.PENDING,
        )
        pause_file = Path(tempfile.mkdtemp()) / "drain.lock"

        def pause_side_effect():
            pause_file.write_text("paused", encoding="utf-8")
            return True

        with (
            override_settings(JOB_DISPATCH_PAUSE_FILE=pause_file),
            mock.patch(
                "simplectl_server.views.runner_api.check_private_key",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.views.runner_api.record_runner_heartbeat_from_request",
            ),
            mock.patch(
                "simplectl_server.views.runner_api.job_dispatch_control.is_job_dispatch_paused",
                side_effect=[False, True],
            ),
            mock.patch(
                "simplectl_server.views.runner_api._claim_next_pending_job",
                return_value=job,
            ),
        ):
            response = runner_api.request_job(self.factory.get("/request_job"))

        job.refresh_from_db()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(job.status, Job.Status.PENDING)


class RunnerApiHelperTests(TestCase):
    """Cover smaller helper functions."""

    def setUp(self):
        """Set up fixtures."""
        self.user = factories.create_user(
            email="helper@example.com",
            username="helper@example.com",
        )
        self.llm_api = factories.create_llm_api(
            user=self.user,
            base_url="https://api.example.com",
            api_key="key",
        )

    def test_derive_job_status_updates_sets_stopped_at(self):
        """Ensure terminal transitions set stopped_at and duration."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="terminal",
            status=Job.Status.PENDING,
            started_at=timezone.now() - datetime.timedelta(minutes=5),
        )
        updates = runner_api._derive_job_status_updates(job, Job.Status.FAILED)
        self.assertIn("stopped_at", updates)
        self.assertIn("duration", updates)
        self.assertGreater(updates["duration"], datetime.timedelta())

    def test_derive_job_status_updates_sets_completed_fields(self):
        """Ensure completed transitions populate completion metadata."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="complete",
            status=Job.Status.RUNNING,
            started_at=timezone.now() - datetime.timedelta(seconds=10),
        )
        updates = runner_api._derive_job_status_updates(job, Job.Status.COMPLETED)
        self.assertIn("completed_at", updates)
        self.assertIn("duration", updates)

    def test_derive_job_status_updates_handles_terminal_without_start_time(self):
        """Ensure terminal transitions handle missing start timestamps."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="cancel",
            status=Job.Status.PENDING,
            started_at=None,
        )

        updates = runner_api._derive_job_status_updates(job, Job.Status.CANCELED)

        self.assertIn("stopped_at", updates)
        self.assertNotIn("duration", updates)

    def test_derive_job_status_updates_includes_duration_for_canceled_jobs(self):
        """Ensure canceled jobs with a start time include duration measurements."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="cancel",
            status=Job.Status.RUNNING,
            started_at=timezone.now() - datetime.timedelta(seconds=30),
        )

        updates = runner_api._derive_job_status_updates(job, Job.Status.CANCELED)

        self.assertIn("stopped_at", updates)
        self.assertIn("duration", updates)

    def test_derive_job_status_updates_noops_for_pending_status(self):
        """Return an empty update set when the status transition is ignored."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="pending",
            status=Job.Status.PENDING,
        )

        updates = runner_api._derive_job_status_updates(job, Job.Status.PENDING)

        self.assertEqual(updates, {})

    def test_claim_job_with_optimistic_update_marks_job_running(self):
        """Ensure the optimistic fallback claims a pending job."""
        factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="optimistic",
            status=Job.Status.PENDING,
            target_hosts=[],
        )
        credit_ledger.credit_wallet(
            user=self.user,
            amount=5,
            reason="Optimistic claim funding",
        )
        claimed = runner_api._claim_job_with_optimistic_update()
        self.assertIsNotNone(claimed)
        self.assertEqual(claimed.status, Job.Status.RUNNING)

    def test_claim_job_with_optimistic_update_skips_unfunded_jobs(self):
        """Ensure unfunded jobs are skipped until the retry budget is exhausted."""
        factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            instructions="optimistic",
            status=Job.Status.PENDING,
        )
        with mock.patch(
            "simplectl_server.views.runner_api._ensure_job_is_funded",
            side_effect=[False] * 5,
        ) as mock_funded:
            claimed = runner_api._claim_job_with_optimistic_update()

        self.assertIsNone(claimed)
        self.assertEqual(mock_funded.call_count, 5)

    def test_claim_job_with_optimistic_update_retries_until_success(self):
        """Ensure the optimistic strategy retries when concurrent updates occur."""
        job_mock = mock.Mock()
        job_mock.pk = uuid.uuid4()
        job_mock.status = Job.Status.PENDING
        job_mock.refresh_from_db.side_effect = lambda: setattr(
            job_mock,
            "status",
            Job.Status.RUNNING,
        )

        pending_queryset = mock.Mock()
        ordered_queryset = mock.Mock()
        ordered_queryset.first.return_value = job_mock
        pending_queryset.order_by.return_value = ordered_queryset

        update_queryset = mock.Mock()
        update_queryset.update.side_effect = [0, 1]

        job_manager = mock.Mock()

        def filter_side_effect(*_args, **kwargs):
            if kwargs == {"status": Job.Status.PENDING}:
                return pending_queryset
            if kwargs == {
                "pk": job_mock.pk,
                "status": Job.Status.PENDING,
            }:
                return update_queryset
            raise AssertionError

        job_manager.filter.side_effect = filter_side_effect

        with (
            mock.patch(
                "simplectl_server.views.runner_api._ensure_job_is_funded",
                return_value=True,
            ),
            mock.patch("simplectl_server.views.runner_api.Job") as job_model,
        ):
            job_model.objects = job_manager
            job_model.Status = Job.Status
            claimed = runner_api._claim_job_with_optimistic_update()

        self.assertIs(claimed, job_mock)
        self.assertEqual(update_queryset.update.call_count, 2)
        job_mock.refresh_from_db.assert_called_once()

    def test_claim_job_with_optimistic_update_returns_none_with_no_jobs(self):
        """Ensure the optimistic strategy returns None when no jobs exist."""
        # Ensure no jobs exist in the database for this scenario.
        self.assertIsNone(runner_api._claim_job_with_optimistic_update())

    def test_claim_job_with_optimistic_update_skips_many_unfunded_jobs(self):
        """Ensure unfunded jobs do not exhaust the optimistic retry budget."""
        jobs = [
            factories.create_job(
                user=self.user,
                llm_api=self.llm_api,
                instructions=f"optimistic-{index}",
                status=Job.Status.PENDING,
            )
            for index in range(6)
        ]
        funded_job = jobs[-1]

        call_count = 0

        def fake_ensure(job, use_row_lock=True):
            nonlocal call_count
            _ = use_row_lock
            call_count += 1
            if call_count <= 5:
                job.status = Job.Status.FAILED
                job.save(update_fields=["status"])
                return False
            return True

        with mock.patch(
            "simplectl_server.views.runner_api._ensure_job_is_funded",
            side_effect=fake_ensure,
        ):
            claimed = runner_api._claim_job_with_optimistic_update()

        self.assertEqual(claimed.id, funded_job.id)
        self.assertEqual(call_count, 6)
        self.assertEqual(
            Job.objects.filter(status=Job.Status.FAILED).count(),
            5,
        )

    def test_claim_next_pending_job_falls_back_to_optimistic_strategy(self):
        """Ensure the fallback strategy is used when row locks unsupported."""
        sentinel = object()
        with (
            mock.patch(
                "simplectl_server.views.runner_api._claim_job_with_row_lock",
                side_effect=runner_api.NotSupportedError("no lock"),
            ),
            mock.patch(
                "simplectl_server.views.runner_api._claim_job_with_optimistic_update",
                return_value=sentinel,
            ) as mock_optimistic,
        ):
            claimed = runner_api._claim_next_pending_job()
        self.assertIs(claimed, sentinel)
        mock_optimistic.assert_called_once()

    def test_fail_job_for_insufficient_credit_logs_warning_when_log_write_fails(self):
        """Ensure log write failures emit a warning but still mark the job failed."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.PENDING,
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
                side_effect=job_log_service.JobLogWriteError("disk full"),
            ),
            mock.patch("simplectl_server.views.runner_api.logger") as mock_logger,
        ):
            runner_api._fail_job_for_insufficient_credit(job, detail="detail")

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.FAILED)
        mock_logger.warning.assert_called_once()

    def test_fail_job_for_insufficient_credit_marks_log_finished(self):
        """Ensure insufficient-credit failures finalize the job log lifecycle."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            status=Job.Status.PENDING,
        )
        with (
            mock.patch(
                "simplectl_server.views.runner_api.job_log_service.append_job_log_entry",
            ) as mock_append,
            mock.patch(
                "simplectl_server.views.runner_api.ensure_job_finished_marker",
            ) as mock_marker,
            mock.patch(
                "simplectl_server.views.runner_api._compress_job_log",
            ) as mock_compress,
        ):
            runner_api._fail_job_for_insufficient_credit(job)

        job.refresh_from_db()
        self.assertEqual(job.status, Job.Status.FAILED)
        mock_append.assert_called_once()
        mock_marker.assert_called_once_with(job.id)
        mock_compress.assert_called_once_with(job.id)

    def test_summarize_command_for_log_truncates_long_commands(self):
        """Ensure command summaries trim long entries."""
        long_command = "cmd " + "a" * 100

        snippet = runner_api._summarize_command_for_log(long_command)

        self.assertTrue(snippet.endswith("..."))
        self.assertEqual(len(snippet), 80)
