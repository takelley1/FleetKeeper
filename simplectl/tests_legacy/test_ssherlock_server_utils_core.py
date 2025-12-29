# Path: simplectl/tests_legacy/test_ssherlock_server_utils_core.py
# Description: Cover Simplectl server utility helpers with Django-focused unit tests.
"""Tests for all classes in utils.py."""

import os
import tempfile
from pathlib import Path
from unittest import mock

import zstandard
from django.http import JsonResponse
from django.test import RequestFactory, TestCase, override_settings
from simplectl_server.models import Job
from simplectl_server.services.job_streams import (
    ACTIVE_STATUS_POLL_SECONDS,
    _emit_log_blob,
    _emit_status_fragments,
    build_initial_log_entries,
    build_job_status_metadata,
    derive_log_line_classes,
    normalise_job_status,
    render_log_line_fragment,
    stream_job_log_generator,
    stream_job_status_generator,
)
from simplectl_server.utils import (
    JobIdTooShortError,
    build_qr_code_data_uri,
    check_private_key,
    ensure_job_finished_marker,
    generate_totp_token,
    get_job_log_path,
    get_job_log_root,
    is_totp_token_valid,
    read_full_job_log,
    split_log_timestamp,
)
from tests import factories


class SleepInterruptError(Exception):
    """Signal to interrupt generator loops during polling assertions."""


class CheckPrivateKeyTests(TestCase):
    """Test suite for the `check_private_key` decorator."""

    def setUp(self):
        """Set up the test case."""
        self.factory = RequestFactory()
        self.token = "secure-token"
        self.env_patcher = mock.patch.dict(
            os.environ,
            {"SIMPLECTL_SERVER_RUNNER_TOKEN": self.token},
            clear=True,
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

    def test_no_authorization_header(self):
        """Ensure a 400 is returned when the Authorization header is missing."""
        request = self.factory.get("/request_job")
        response = check_private_key(request)
        expected_response = JsonResponse(
            {"message": "Authorization header not provided."},
            status=400,
        )

        self.assertEqual(response.status_code, expected_response.status_code)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            expected_response.content.decode("utf-8"),
        )

    def test_invalid_authorization_header_format(self):
        """Ensure a 400 is returned when the Authorization header has an invalid format."""
        request = self.factory.get("/request_job", HTTP_AUTHORIZATION="InvalidFormat")
        response = check_private_key(request)
        expected_response = JsonResponse(
            {"message": "Invalid Authorization header format."},
            status=400,
        )

        self.assertEqual(response.status_code, expected_response.status_code)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            expected_response.content.decode("utf-8"),
        )

    def test_incorrect_authorization_token(self):
        """Ensure a 404 is returned when the Authorization token is incorrect."""
        request = self.factory.get(
            "/request_job",
            HTTP_AUTHORIZATION="Bearer wrongtoken",
        )
        response = check_private_key(request)
        expected_response = JsonResponse(
            {"message": "Authorization token incorrect."},
            status=404,
        )

        self.assertEqual(response.status_code, expected_response.status_code)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            expected_response.content.decode("utf-8"),
        )

    def test_correct_authorization_token(self):
        """Ensure the decorator returns None when the token is correct."""
        request = self.factory.get(
            "/request_job",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        response = check_private_key(request)

        self.assertIsNone(response)

    @override_settings(DEBUG=False)
    def test_rejects_default_token_when_not_configured(self):
        """Ensure the default runner token cannot be used without explicit configuration."""
        default_env_patcher = mock.patch.dict(os.environ, {}, clear=True)
        default_env_patcher.start()
        self.addCleanup(default_env_patcher.stop)
        request = self.factory.get(
            "/request_job",
            HTTP_AUTHORIZATION="Bearer myprivatekey",
        )

        response = check_private_key(request)

        self.assertEqual(response.status_code, 401)
        self.assertJSONEqual(
            response.content.decode("utf-8"),
            JsonResponse(
                {"message": "Runner token is not configured securely."},
                status=401,
            ).content.decode("utf-8"),
        )


class JobLogUtilityTests(TestCase):
    """Test suite for job log utility functions."""

    def test_split_log_timestamp_extracts_components(self):
        """Ensure `split_log_timestamp` correctly extracts the timestamp and message."""
        timestamp, message = split_log_timestamp("2024-01-02 03:04:05 Sample output")
        self.assertEqual(timestamp, "2024-01-02 03:04:05")
        self.assertEqual(message, "Sample output")
        no_timestamp, remainder = split_log_timestamp("No timestamp present")
        self.assertIsNone(no_timestamp)
        self.assertEqual(remainder, "No timestamp present")

    def test_derive_log_line_classes_applies_markers(self):
        """Ensure `derive_log_line_classes` applies the correct CSS classes."""
        with_markers = derive_log_line_classes(
            "2024-01-02 03:04:05 LLM running: test error",
            error=False,
        )
        self.assertEqual(with_markers, "log-line error llm-line")
        summary_line = derive_log_line_classes(
            "2024-01-02 03:04:05 SSH reply was summarized to output",
            error=False,
        )
        self.assertEqual(summary_line, "log-line summary")
        explicit_error = derive_log_line_classes("plain line", error=True)
        self.assertEqual(explicit_error, "log-line error")

    def test_derive_log_line_classes_marks_security_profile_denial(self):
        """Ensure `derive_log_line_classes` marks security profile denials."""
        denied_line = derive_log_line_classes(
            "2024-01-02 03:04:05 Security profile denied command: sudo rm -rf /tmp/*",
            error=False,
        )
        self.assertIn("security-profile-denied", denied_line)

    def test_build_initial_log_entries_structures_lines(self):
        """Ensure `build_initial_log_entries` correctly structures log lines."""
        log_blob = (
            "2024-01-02 03:04:05 First message\n"
            "Unstructured line\n"
            "\n"
            "2024-01-02 03:04:06 SSH reply was summarized to snippet"
        )
        entries = build_initial_log_entries(log_blob)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0]["timestamp"], "2024-01-02 03:04:05")
        self.assertEqual(entries[0]["message"], "First message")
        self.assertEqual(entries[0]["classes"], "log-line")
        self.assertIn('<p class="log-line">', entries[0]["html"])
        self.assertIsNone(entries[1]["timestamp"])
        self.assertEqual(entries[1]["message"], "Unstructured line")
        self.assertEqual(entries[1]["classes"], "log-line")
        self.assertIn(">Unstructured line</p>", entries[1]["html"])
        self.assertIn("summary", entries[2]["classes"])
        self.assertEqual(entries[2]["timestamp"], "2024-01-02 03:04:06")
        self.assertIn(
            'job-log-message ml-2">SSH reply was summarized to snippet',
            entries[2]["html"],
        )

    def test_build_initial_log_entries_handles_empty_blob(self):
        """Ensure `build_initial_log_entries` handles an empty log blob."""
        self.assertEqual(build_initial_log_entries(""), [])

    def test_get_job_log_path_validates_identifier_length(self):
        """Ensure job log path generation validates short identifiers."""
        with self.assertRaisesMessage(JobIdTooShortError, "Job ID too short"):
            get_job_log_path("short")

    def test_get_job_log_path_stays_under_base_dir(self):
        """Ensure job log paths live under BASE_DIR for mounted persistence."""
        with tempfile.TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir) / "app"
            base_dir.mkdir(parents=True, exist_ok=True)
            job_id = "1122334455667788"
            with override_settings(BASE_DIR=base_dir):
                log_dir, log_file_path = get_job_log_path(job_id)
                log_root = get_job_log_root()

            expected_dir = (
                base_dir.parent / "simplectl_runner_job_logs" / "11" / "22" / "33"
            )
            expected_file = expected_dir / "4455667788.log"
            expected_root = base_dir.parent / "simplectl_runner_job_logs"
            self.assertEqual(log_root, expected_root)
            self.assertEqual(log_dir, str(expected_dir))
            self.assertEqual(log_file_path, str(expected_file))

    def test_read_full_job_log_loads_compressed_logs(self):
        """Ensure compressed job logs are transparently decompressed."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "aabbccddee112233"
            log_dir, log_file_path = get_job_log_path(job_id)
            Path(log_dir).mkdir(parents=True, exist_ok=True)
            compressed_path = Path(f"{log_file_path}.zst")
            compressor = zstandard.ZstdCompressor(level=1)
            compressed_path.write_bytes(
                compressor.compress(b"entry one\nentry two\n---JOB-FINISHED---\n"),
            )

            content = read_full_job_log(job_id)

            self.assertEqual(content, "entry one\nentry two\n---JOB-FINISHED---\n")
            self.assertFalse(Path(log_file_path).exists())

    def test_read_full_job_log_handles_corrupt_compressed_logs(self):
        """Ensure decompression errors fall back to empty content."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "corrupt"
            _, log_file_path = get_job_log_path(job_id)
            Path(log_file_path).parent.mkdir(parents=True, exist_ok=True)
            compressed_path = Path(f"{log_file_path}.zst")
            compressed_path.write_bytes(b"not zstd")

            with (
                mock.patch(
                    "simplectl_server.utils._decompress_job_log",
                    side_effect=zstandard.ZstdError("bad frame"),
                ),
                mock.patch("simplectl_server.utils.logger") as mock_logger,
            ):
                content = read_full_job_log(job_id)

        self.assertEqual(content, "")
        mock_logger.warning.assert_called_once()

    def test_stream_job_log_generator_yields_htmx_events(self):
        """Ensure `stream_job_log_generator` yields HTMX events."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "aabbccddeeff0011"
            _, log_file_path = get_job_log_path(job_id)
            log_path = Path(log_file_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8"):
                pass

            events_to_write = ["line 1\n", "---JOB-FINISHED---\n"]

            def fake_sleep(_):
                if events_to_write:
                    with log_path.open("a", encoding="utf-8") as log_file:
                        log_file.write(events_to_write.pop(0))

            generator = stream_job_log_generator(job_id)

            with mock.patch(
                "simplectl_server.services.job_streams.time.sleep",
                side_effect=fake_sleep,
            ):
                first_event = next(generator)
                self.assertTrue(first_event.startswith("event: log-line\n"))
                self.assertIn('<p class="log-line">', first_event)
                self.assertIn(">line 1</p>", first_event)
                with self.assertRaises(StopIteration):
                    next(generator)

    def test_stream_job_log_generator_skips_blank_lines(self):
        """Ensure `stream_job_log_generator` skips blank lines."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "9988776655443322"
            _, log_file_path = get_job_log_path(job_id)
            log_path = Path(log_file_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8"):
                pass

            events_to_write = ["line 1\n", "\n", "line 2\n", "---JOB-FINISHED---\n"]

            def fake_sleep(_):
                if events_to_write:
                    with log_path.open("a", encoding="utf-8") as log_file:
                        log_file.write(events_to_write.pop(0))

            generator = stream_job_log_generator(job_id)

            with mock.patch(
                "simplectl_server.services.job_streams.time.sleep",
                side_effect=fake_sleep,
            ):
                first_event = next(generator)
                self.assertTrue(first_event.startswith("event: log-line\n"))
                self.assertIn(">line 1</p>", first_event)
                second_event = next(generator)
                self.assertTrue(second_event.startswith("event: log-line\n"))
                self.assertIn(">line 2</p>", second_event)
                with self.assertRaises(StopIteration):
                    next(generator)

    def test_stream_job_log_generator_handles_missing_file(self):
        """Ensure `stream_job_log_generator` handles a missing log file."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "1122334455667788"
            events = list(stream_job_log_generator(job_id))
            self.assertTrue(events[0].startswith("event: log-line\n"))
            self.assertIn("Log file not found for job ID", events[0])
            self.assertIn("log-line error", events[0])

    def test_stream_job_log_generator_handles_compressed_log(self):
        """Ensure the log stream yields decompressed lines from zstd archives."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "ccddee8899007766"
            _, log_file_path = get_job_log_path(job_id)
            Path(log_file_path).parent.mkdir(parents=True, exist_ok=True)
            compressed_path = Path(f"{log_file_path}.zst")
            compressor = zstandard.ZstdCompressor(level=1)
            compressed_path.write_bytes(
                compressor.compress(b"line 1\nline 2\n---JOB-FINISHED---\n"),
            )

            events = list(stream_job_log_generator(job_id))

        self.assertEqual(len(events), 2)
        self.assertIn(">line 1</p>", events[0])
        self.assertIn(">line 2</p>", events[1])

    def test_stream_job_log_generator_reports_missing_compressed_log(self):
        """Ensure missing compressed logs emit an error fragment."""
        with tempfile.TemporaryDirectory() as temp_dir:
            job_id = "compressed-missing"
            log_dir = Path(temp_dir) / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            compressed_path = log_dir / f"{job_id}.log.zst"
            compressed_path.write_text("", encoding="utf-8")

            with (
                mock.patch(
                    "simplectl_server.services.job_streams.get_job_log_path",
                    return_value=(str(log_dir), str(log_dir / f"{job_id}.log")),
                ),
                mock.patch(
                    "simplectl_server.services.job_streams.get_compressed_job_log_path",
                    return_value=(str(log_dir), str(compressed_path)),
                ),
                mock.patch(
                    "simplectl_server.services.job_streams.read_full_job_log",
                    return_value="",
                ),
            ):
                events = list(stream_job_log_generator(job_id))

        self.assertEqual(len(events), 1)
        self.assertIn("Log file not found for job ID compressed-missing", events[0])
        self.assertIn("log-line error", events[0])

    def test_ensure_job_finished_marker_appends_once(self):
        """Ensure `ensure_job_finished_marker` appends the finished marker only once."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "ffeeddccbbaa0099"
            log_dir, log_file_path = get_job_log_path(job_id)
            log_dir_path = Path(log_dir)
            log_dir_path.mkdir(parents=True, exist_ok=True)
            log_path = Path(log_file_path)
            with log_path.open("w", encoding="utf-8") as log_file:
                log_file.write("line 1\n")
            ensure_job_finished_marker(job_id)
            content = log_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(content[-1], "---JOB-FINISHED---")

        ensure_job_finished_marker(job_id)
        content_again = log_path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(content_again.count("---JOB-FINISHED---"), 1)

    def test_ensure_job_finished_marker_returns_when_marker_present(self):
        """Ensure the helper exits early when the marker already exists."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            override_settings(BASE_DIR=Path(temp_dir)),
        ):
            job_id = "with-marker"
            _, log_file_path = get_job_log_path(job_id)
            Path(log_file_path).parent.mkdir(parents=True, exist_ok=True)
            Path(log_file_path).write_text("---JOB-FINISHED---\n", encoding="utf-8")

            ensure_job_finished_marker(job_id)

            content = Path(log_file_path).read_text(encoding="utf-8").splitlines()
            self.assertEqual(content, ["---JOB-FINISHED---"])


class JobStreamFormattingTests(TestCase):
    """Cover helpers that format job status information."""

    def test_normalise_job_status_handles_none(self):
        """Ensure None inputs normalise to an empty string."""
        self.assertEqual(normalise_job_status(None), "")

    def test_render_log_line_fragment_handles_timestamp_only(self):
        """Ensure log lines with only a timestamp render without message span."""
        fragment = render_log_line_fragment("2024-06-01 00:00:00 ")
        self.assertIn("job-log-timestamp", fragment)
        self.assertNotIn("job-log-message", fragment)


class JobStreamFragmentTests(TestCase):
    """Ensure SSE fragments render the correct events."""

    @mock.patch("simplectl_server.services.job_streams.render_to_string")
    def test_emit_status_fragments_without_csrf_skips_actions(self, mock_render):
        """Ensure the helper omits action fragments when no CSRF token is supplied."""
        mock_render.side_effect = ["indicator", "status"]
        status_meta = build_job_status_metadata("Pending")

        events = list(_emit_status_fragments("job-1", status_meta, csrf_token=None))

        self.assertEqual(len(events), 2)
        self.assertTrue(events[0].startswith("event: job-stream-indicator"))
        self.assertTrue(events[1].startswith("event: job-status"))
        mock_render.assert_has_calls(
            [
                mock.call(
                    "objects/partials/job_stream_indicator.html",
                    {"status_meta": status_meta},
                ),
                mock.call(
                    "objects/partials/job_status_badge.html",
                    {"status_meta": status_meta},
                ),
            ],
        )

    @mock.patch("simplectl_server.services.job_streams.render_to_string")
    def test_emit_status_fragments_with_csrf_includes_actions(self, mock_render):
        """Ensure the helper prepends job action fragments when CSRF tokens exist."""
        mock_render.side_effect = ["actions", "indicator", "status"]
        status_meta = build_job_status_metadata("Completed")

        events = list(_emit_status_fragments("job-2", status_meta, csrf_token="token"))

        self.assertEqual(len(events), 3)
        self.assertTrue(events[0].startswith("event: job-actions"))
        self.assertTrue(events[1].startswith("event: job-stream-indicator"))
        self.assertTrue(events[2].startswith("event: job-status"))
        actions_call = mock_render.call_args_list[0]
        self.assertEqual(actions_call.args[1]["csrf_token_value"], "token")


class JobStatusStreamingTests(TestCase):
    """Test suite for job status streaming."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="statususer",
            email="statususer@example.com",
        )
        self.job = factories.create_job(
            user=self.user,
            instructions="Check status",
            status="Pending",
        )

    def test_stream_job_status_generator_reports_updates(self):
        """Ensure `stream_job_status_generator` reports job status updates."""
        generator = stream_job_status_generator(str(self.job.id), csrf_token="token123")
        actions_event = next(generator)
        indicator_event = next(generator)
        status_event = next(generator)

        self.assertTrue(actions_event.startswith("event: job-actions\n"))
        self.assertIn('data-job-status="Pending"', actions_event)
        self.assertIn('data-action="cancel"', actions_event)
        self.assertIn('data-action="retry"', actions_event)
        self.assertIn(
            'data-action="retry"      class="hidden inline-flex',
            actions_event,
        )
        self.assertTrue(indicator_event.startswith("event: job-stream-indicator\n"))
        self.assertIn("bg-green-500", indicator_event)
        self.assertTrue(status_event.startswith("event: job-status\n"))
        self.assertIn(">Pending<", status_event)

        self.job.status = "Failed"
        self.job.save(update_fields=["status"])
        remaining_events = list(generator)

        joined = "".join(remaining_events)
        self.assertIn('data-job-status="Failed"', joined)
        self.assertIn(
            'data-action="retry"      class="inline-flex items-center', joined
        )
        self.assertIn("bg-gray-500", joined)
        self.assertIn(">Failed<", joined)

    def test_emit_log_blob_skips_blank_lines_and_stops_at_finished(self):
        """Ensure log blob rendering ignores blanks and stops after finish marker."""
        log_blob = "line 1\n\nline 2\n---JOB-FINISHED---\nline 3\n"

        events = list(_emit_log_blob(log_blob, job_status=None))

        self.assertEqual(len(events), 2)
        self.assertIn(">line 1</p>", events[0])
        self.assertIn(">line 2</p>", events[1])

    def test_emit_log_blob_completes_without_finished_marker(self):
        """Ensure the log blob iterator exhausts cleanly without a finish sentinel."""
        log_blob = "line 1\nline 2\n"

        events = list(_emit_log_blob(log_blob, job_status=None))

        self.assertEqual(len(events), 2)
        self.assertTrue(events[-1].startswith("event: log-line"))

    def test_stream_job_status_generator_handles_missing_job(self):
        """Ensure `stream_job_status_generator` handles a missing job."""
        generator = stream_job_status_generator(
            "00000000-0000-0000-0000-000000000000",
            csrf_token="token123",
        )
        actions_event = next(generator)
        indicator_event = next(generator)
        status_event = next(generator)
        self.assertTrue(actions_event.startswith("event: job-actions\n"))
        self.assertIn('data-job-status="Job not found"', actions_event)
        self.assertTrue(indicator_event.startswith("event: job-stream-indicator\n"))
        self.assertIn("bg-gray-500", indicator_event)
        self.assertTrue(status_event.startswith("event: job-status\n"))
        self.assertIn("Job not found", status_event)
        with self.assertRaises(StopIteration):
            next(generator)


class TotpUtilityTests(TestCase):
    """Validate the MFA token helpers."""

    def setUp(self):
        """Create a job used by the status stream tests."""
        self.user = factories.create_user(
            username="totp-user@example.com",
            email="totp-user@example.com",
        )
        self.job = factories.create_job(user=self.user)

    def test_generate_totp_token_requires_secret(self):
        """Ensure a missing secret triggers a validation error."""
        with self.assertRaisesRegex(
            ValueError,
            "Secret is required to generate a TOTP token.",
        ):
            generate_totp_token("")

    def test_is_totp_token_valid_handles_invalid_secret_gracefully(self):
        """Ensure invalid Base32 secrets do not raise and simply fail validation."""
        self.assertFalse(is_totp_token_valid("invalid***secret", "123456"))

    def test_stream_job_status_generator_uses_active_poll_interval(self):
        """Ensure the status stream uses the active poll cadence while running."""
        generator = stream_job_status_generator(str(self.job.id), csrf_token="token123")
        sleep_calls = []

        def fake_sleep(seconds: float) -> None:
            sleep_calls.append(seconds)
            raise SleepInterruptError

        with mock.patch(
            "simplectl_server.services.job_streams.time.sleep",
            side_effect=fake_sleep,
        ):
            next(generator)
            next(generator)
            next(generator)
            with self.assertRaises(SleepInterruptError):
                next(generator)

        self.assertEqual(sleep_calls, [ACTIVE_STATUS_POLL_SECONDS])

    def test_stream_job_status_generator_uses_terminal_poll_interval(self):
        """Ensure the status stream ends immediately after a terminal status."""
        self.job.status = "Completed"
        self.job.save(update_fields=["status"])
        generator = stream_job_status_generator(str(self.job.id), csrf_token="token123")

        with mock.patch(
            "simplectl_server.services.job_streams.time.sleep",
            side_effect=AssertionError("sleep should not be invoked after terminal"),
        ):
            terminal_events = list(generator)

        self.assertTrue(any(">Completed<" in event for event in terminal_events))

    def test_stream_job_status_generator_skips_duplicate_status_events(self):
        """Ensure duplicate status payloads do not trigger redundant renders."""
        statuses = iter(["Pending", "Pending", "Running", None])
        emitted_statuses: list[str] = []
        sleep_calls: list[float] = []

        def fake_fetch(_job_id: str):
            return next(statuses)

        def fake_build(status: str | None):
            if status is None:
                status = "Unknown"
            return {"status": status, "is_terminal": status == "Job not found"}

        def fake_emit(_job_id: str, status_meta: dict, _csrf_token: str | None):
            emitted_statuses.append(status_meta["status"])
            return ["fragment"]

        def fake_sleep(seconds: float) -> None:
            sleep_calls.append(seconds)

        generator = stream_job_status_generator("job-stream", csrf_token=None)

        with (
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                side_effect=fake_fetch,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.build_job_status_metadata",
                side_effect=fake_build,
            ),
            mock.patch(
                "simplectl_server.services.job_streams._emit_status_fragments",
                side_effect=fake_emit,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.time.sleep",
                side_effect=fake_sleep,
            ),
        ):
            events = list(generator)

        self.assertEqual(events, ["fragment", "fragment", "fragment"])
        self.assertEqual(emitted_statuses, ["Pending", "Running", "Job not found"])
        self.assertEqual(
            sleep_calls,
            [
                ACTIVE_STATUS_POLL_SECONDS,
                ACTIVE_STATUS_POLL_SECONDS,
                ACTIVE_STATUS_POLL_SECONDS,
            ],
        )

    def test_build_initial_log_entries_appends_terminal_message(self):
        """Ensure terminal marker renders a status-appropriate line."""
        log_blob = "2025-01-01 00:00:00 Started\n---JOB-FINISHED---\nignored"
        entries = build_initial_log_entries(log_blob, job_status=Job.Status.CANCELED)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[-1]["message"], "Job canceled")


class BuildQrCodeDataUriTests(TestCase):
    """Tests for generating QR code data URIs."""

    def test_build_qr_code_data_uri_returns_data_uri(self):
        """Ensure QR code generation returns a PNG data URI."""
        otpauth = (
            "otpauth://totp/Simplectl:demo?secret=JBSWY3DPEHPK3PXP&issuer=Simplectl"
        )
        data_uri = build_qr_code_data_uri(otpauth)
        self.assertTrue(data_uri.startswith("data:image/png;base64,"))
        self.assertGreater(len(data_uri), len("data:image/png;base64,"))

    def test_build_qr_code_data_uri_returns_empty_for_blank_content(self):
        """Return an empty string when no QR content is provided."""
        self.assertEqual(build_qr_code_data_uri(""), "")
