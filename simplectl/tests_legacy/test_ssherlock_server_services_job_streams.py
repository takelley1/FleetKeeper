# Path: simplectl/tests_legacy/test_ssherlock_server_services_job_streams.py
# Description: Cover SSE log/status streaming terminal and error behaviors.
"""Ensure job stream helpers handle terminal states and file errors."""

import contextlib
import tempfile
from pathlib import Path
from unittest import mock

from django.test import TestCase
from simplectl_server.models import Job
from simplectl_server.services import job_streams


class JobStreamServiceTests(TestCase):
    """Validate job stream generators emit correct fragments."""

    class ReadlineOnlyLog:
        """Provide a readline-only log handle for streaming tests."""

        def __init__(self, lines=None):
            """Initialize the iterator with optional preloaded lines."""
            self.lines = lines or ["line1\n", ""]
            self.index = 0

        def seek(self, *_args, **_kwargs):
            """Reset the iterator position."""
            return

        def readline(self):
            """Return the next line or an empty string when exhausted."""
            if self.index >= len(self.lines):
                return ""
            line = self.lines[self.index]
            self.index += 1
            return line

        def __enter__(self):
            """Return self for context manager entry."""
            return self

        def __exit__(self, exc_type, exc, tb):
            """Signal that exceptions are not suppressed."""
            return False

    def _readline_stream_patches(self, log_lines):
        """Return patches that exercise the readline-based streaming path."""
        return [
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                autospec=True,
                side_effect=lambda self: str(self).endswith("log"),
            ),
            mock.patch(
                "pathlib.Path.open",
                return_value=self.ReadlineOnlyLog(log_lines),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value=Job.Status.RUNNING,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"FRAG:{line}",
            ),
            mock.patch(
                "simplectl_server.services.job_streams._sleep_until_file_changes",
                side_effect=[mock.Mock(st_size=0), None],
            ),
        ]

    def test_stream_job_log_generator_returns_when_terminal_before_tail(self):
        """Short-circuit log streaming when status is already terminal."""
        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value="Completed",
            ),
        ):
            generator = job_streams.stream_job_log_generator("job-id")
            self.assertEqual(list(generator), [])

    def test_stream_job_log_generator_handles_missing_file(self):
        """Yield an error fragment when neither log nor archive exists."""
        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/missing.log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/missing.log.zst"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value=Job.Status.RUNNING,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"ERR:{line}",
            ),
        ):
            generator = job_streams.stream_job_log_generator("job-id")
            fragments = list(generator)
        self.assertTrue(any("ERR:" in frag for frag in fragments))

    def test_stream_job_log_generator_handles_rotation_mid_stream(self):
        """Emit an error fragment when the log becomes unreadable during streaming."""

        class RotatingLog:
            """Raise FileNotFound after the first readline call to mimic rotation."""

            def __init__(self):
                self.calls = 0

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def seek(self, *_args, **_kwargs):
                return None

            def readline(self):
                self.calls += 1
                if self.calls == 1:
                    return "line1\n"
                raise FileNotFoundError("rotated")

        rotating_log = RotatingLog()

        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value=Job.Status.RUNNING,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.Path.open",
                return_value=rotating_log,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"FRAG:{line}",
            ),
        ):
            fragments = list(job_streams.stream_job_log_generator("job-id"))

        self.assertTrue(any("FRAG:line1" in frag for frag in fragments))
        self.assertTrue(
            any(
                "Log file not readable" in frag or "Log file not found" in frag
                for frag in fragments
            ),
        )

    def test_stream_job_log_generator_handles_os_error(self):
        """Yield an error fragment when the log cannot be read due to OS errors."""
        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value=Job.Status.RUNNING,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.Path.open",
                side_effect=OSError("permission denied"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"ERR:{line}",
            ),
        ):
            fragments = list(job_streams.stream_job_log_generator("job-id"))

        self.assertTrue(any("Log file not readable" in frag for frag in fragments))

    def test_stream_job_log_generator_streams_chunked_lines(self):
        """Stream multiple lines from chunked reads without relying on readline."""

        class DummyStat:
            def __init__(self, size: int):
                self.st_size = size

        class ChunkedLog:
            """Return buffered text with chunked reads."""

            def __init__(self):
                self.reads = 0

            def seek(self, *_args, **_kwargs):
                return None

            def read(self, _size: int):
                if self.reads == 0:
                    self.reads += 1
                    return "line1\nline2\n---JOB-FINISHED---\n"
                return ""

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch("pathlib.Path.exists", return_value=True),
            mock.patch(
                "pathlib.Path.open",
                return_value=ChunkedLog(),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.Path.stat",
                side_effect=[DummyStat(12), DummyStat(12)],
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"FRAG:{line}",
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value=Job.Status.RUNNING,
            ),
        ):
            fragments = list(job_streams.stream_job_log_generator("job-id"))

        self.assertTrue(any("FRAG:line1" in frag for frag in fragments))
        self.assertTrue(any("FRAG:line2" in frag for frag in fragments))

    def test_stream_job_log_generator_streams_compressed_after_missing_mid_stream(self):
        """Fall back to compressed logs when the active log disappears mid-stream."""

        class DisappearingChunkedLog:
            """Stop returning content after the first read to mimic removal."""

            def __init__(self):
                self.reads = 0

            def seek(self, *_args, **_kwargs):
                return None

            def read(self, _size: int):
                if self.reads == 0:
                    self.reads += 1
                    return "line1\n"
                return ""

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        def fake_exists(*args, **_kwargs):
            path = args[0] if args else ""
            path_str = str(path)
            if path_str.endswith(".zst"):
                return True
            return path_str.endswith("log")

        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                autospec=True,
                side_effect=fake_exists,
            ),
            mock.patch(
                "pathlib.Path.open",
                return_value=DisappearingChunkedLog(),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._sleep_until_file_changes",
                return_value=None,
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value=Job.Status.RUNNING,
            ),
            mock.patch(
                "simplectl_server.services.job_streams.read_full_job_log",
                return_value="line1\nline2\n---JOB-FINISHED---\n",
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"FRAG:{line}",
            ),
        ):
            fragments = list(job_streams.stream_job_log_generator("job-id"))

        self.assertTrue(any("FRAG:line1" in frag for frag in fragments))
        self.assertTrue(any("FRAG:line2" in frag for frag in fragments))

    def test_stream_job_log_generator_readline_path_stops_when_stat_missing(self):
        """Use the readline streaming path and stop when stat polling fails."""
        log_lines = ["\n", "line1\n", "", ""]
        patches = self._readline_stream_patches(log_lines)
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            fragments = list(job_streams.stream_job_log_generator("job-id"))

        self.assertTrue(any("FRAG:line1" in frag for frag in fragments))

    def test_stream_job_log_generator_waits_for_growth_before_emitting(self):
        """Poll an idle log until the file grows and then emit new content."""

        class DummyStat:
            def __init__(self, size: int):
                self.st_size = size

        class IdleThenWritesLog:
            """Stay empty until the third read yields content."""

            def __init__(self):
                self.reads = 0

            def seek(self, *_args, **_kwargs):
                return None

            def read(self, _size: int):
                self.reads += 1
                if self.reads < 3:
                    return ""
                if self.reads == 3:
                    return "line1\n---JOB-FINISHED---\n"
                return ""

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch("pathlib.Path.exists", return_value=True),
            mock.patch("pathlib.Path.open", return_value=IdleThenWritesLog()),
            mock.patch(
                "simplectl_server.services.job_streams.Path.stat",
                side_effect=[DummyStat(0), DummyStat(0), DummyStat(12)],
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                side_effect=[Job.Status.RUNNING, Job.Status.COMPLETED],
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"FRAG:{line}",
            ),
            mock.patch(
                "simplectl_server.services.job_streams._sleep_until_file_changes",
                side_effect=[DummyStat(0), DummyStat(12)],
            ) as sleep_mock,
        ):
            fragments = list(job_streams.stream_job_log_generator("job-id"))

        self.assertTrue(any("FRAG:line1" in frag for frag in fragments))
        self.assertTrue(any("Job finished" in frag for frag in fragments))
        self.assertGreaterEqual(sleep_mock.call_count, 2)

    def test_sleep_until_file_changes_returns_none_when_stat_fails(self):
        """Return None from sleep helper when stat lookup fails."""
        with (
            mock.patch("simplectl_server.services.job_streams.time.sleep"),
            mock.patch(
                "simplectl_server.services.job_streams._safe_stat",
                return_value=None,
            ),
        ):
            result = job_streams._sleep_until_file_changes(Path("/tmp/missing"))

        self.assertIsNone(result)

    def test_sleep_until_file_changes_returns_last_stat_when_size_matches(self):
        """Return prior stat when file size has not changed."""

        class DummyStat:
            def __init__(self, size: int):
                self.st_size = size

        last_stat = DummyStat(10)
        with (
            mock.patch("simplectl_server.services.job_streams.time.sleep"),
            mock.patch(
                "simplectl_server.services.job_streams._safe_stat",
                return_value=DummyStat(10),
            ),
        ):
            result = job_streams._sleep_until_file_changes(Path("/tmp/log"), last_stat)

        self.assertEqual(result, last_stat)

    def test_stream_job_log_generator_uses_compressed_when_plain_missing(self):
        """Emit events from compressed logs when plaintext is absent."""
        with (
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=("/tmp", "/tmp/log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=("/tmp", "/tmp/log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                side_effect=[False, True],
            ),
            mock.patch(
                "simplectl_server.services.job_streams.read_full_job_log",
                return_value="line-one\n---JOB-FINISHED---\n",
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
                side_effect=lambda line, **_unused: f"FRAG:{line}",
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                return_value=Job.Status.RUNNING,
            ),
        ):
            fragments = list(job_streams.stream_job_log_generator("job-id"))

        self.assertTrue(any("FRAG:line-one" in frag for frag in fragments))

    def test_emit_log_blob_appends_terminal_fragment(self):
        """Emit a terminal fragment when a finished marker is present."""
        log_blob = "line1\n---JOB-FINISHED---\nextra\n"
        with mock.patch(
            "simplectl_server.services.job_streams.render_log_line_fragment",
            side_effect=lambda line, **_unused: f"FRAG:{line}",
        ):
            fragments = list(job_streams._emit_log_blob(log_blob, "Completed"))
        self.assertTrue(any("Job finished" in frag for frag in fragments))

    def test_terminal_log_message_handles_failed_jobs(self):
        """Return a failed terminal message when status is failed."""
        message = job_streams._terminal_log_message(Job.Status.FAILED)
        self.assertEqual(message, "Job failed")

    def test_terminal_log_message_defaults_to_finished(self):
        """Fallback to a generic message when status is unknown."""
        message = job_streams._terminal_log_message(None)
        self.assertEqual(message, "Job finished")

    def test_build_initial_log_entries_appends_terminal_marker(self):
        """Append a terminal fragment when finished marker appears for terminal jobs."""
        log_blob = (
            "2025-12-07 02:01:33 Waiting for runner to pick up job...\n"
            "---JOB-FINISHED---\n"
        )
        entries = job_streams.build_initial_log_entries(
            log_blob,
            job_status=Job.Status.CANCELED,
        )
        terminal_messages = [entry["message"] for entry in entries]
        self.assertIn("Job canceled", terminal_messages)

    def test_build_initial_log_entries_stop_processing_for_non_terminal(self):
        """Stop parsing once the finished marker is hit for non-terminal jobs."""
        log_blob = "line1\n---JOB-FINISHED---\nignored"
        entries = job_streams.build_initial_log_entries(
            log_blob,
            job_status=Job.Status.RUNNING,
        )
        messages = [entry["message"] for entry in entries]
        self.assertEqual(messages[-1], "line1")
        self.assertNotIn("Job finished", messages)

    def test_stream_job_log_generator_emits_terminal_fragment_on_finished_marker(self):
        """Emit a terminal fragment when the finished marker is reached in streaming."""

        class FakeLog:
            def __init__(self):
                self.lines = [
                    "2025-12-07 02:01:33 Waiting for runner to pick up job...\n",
                    "---JOB-FINISHED---\n",
                ]
                self.index = 0

            def seek(self, *_args, **_kwargs):
                self.index = 0

            def readline(self):
                if self.index < len(self.lines):
                    line = self.lines[self.index]
                    self.index += 1
                    return line
                return ""

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                autospec=True,
                side_effect=lambda self: str(self).endswith("job.log"),
            ),
            mock.patch(
                "pathlib.Path.open",
                return_value=FakeLog(),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                side_effect=[Job.Status.RUNNING, Job.Status.CANCELED],
            ),
            mock.patch(
                "simplectl_server.services.job_streams.render_log_line_fragment",
            ) as mock_render,
        ):
            generator = job_streams.stream_job_log_generator("job-id")
            fragments = list(generator)

        self.assertGreaterEqual(len(fragments), 2)
        terminal_calls = [
            call_args.args[0]
            for call_args in mock_render.call_args_list
            if call_args.args
        ]
        self.assertIn("Job canceled", terminal_calls)

    def test_stream_job_log_generator_yields_terminal_event(self):
        """Yield a terminal SSE event when finished marker appears for terminal status."""

        class FakeLog:
            def __init__(self):
                self.lines = [
                    "first line\n",
                    "---JOB-FINISHED---\n",
                ]
                self.index = 0

            def seek(self, *_args, **_kwargs):
                self.index = 0

            def readline(self):
                if self.index < len(self.lines):
                    line = self.lines[self.index]
                    self.index += 1
                    return line
                return ""

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch(
                "simplectl_server.services.job_streams.get_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log"),
            ),
            mock.patch(
                "simplectl_server.services.job_streams.get_compressed_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                autospec=True,
                side_effect=lambda self: str(self).endswith("job.log"),
            ),
            mock.patch(
                "pathlib.Path.open",
                return_value=FakeLog(),
            ),
            mock.patch(
                "simplectl_server.services.job_streams._fetch_job_status",
                side_effect=[Job.Status.RUNNING, Job.Status.COMPLETED],
            ),
        ):
            generator = job_streams.stream_job_log_generator("job-id")
            events = list(generator)

        self.assertTrue(events)
        self.assertTrue(any("Job finished" in event for event in events))
