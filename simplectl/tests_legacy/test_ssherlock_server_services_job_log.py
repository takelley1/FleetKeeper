# Path: simplectl/tests_legacy/test_ssherlock_server_services_job_log.py
# Description: Validate job log service behaviours for initialization and appends.
"""Tests for the job log service module."""

import datetime
import tempfile
from pathlib import Path
from unittest import mock

import zstandard
from django.test import SimpleTestCase
from simplectl_server.services import job_log_service


class JobLogServiceTests(SimpleTestCase):
    """Exercise job log initialization and append behaviours."""

    def test_initialize_job_log_creates_log_with_waiting_message(self):
        """Ensure initialization writes a placeholder line and creates directories."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            log_dir = temp_path / "logs"
            log_file_path = log_dir / "job.log"

            with (
                mock.patch(
                    "simplectl_server.services.job_log_service.get_job_log_path",
                    return_value=(str(log_dir), str(log_file_path)),
                ),
                mock.patch(
                    "simplectl_server.services.job_log_service.timezone.now",
                    return_value=datetime.datetime(
                        2024,
                        1,
                        1,
                        12,
                        0,
                        0,
                        tzinfo=datetime.timezone.utc,
                    ),
                ),
            ):
                job_log_service.initialize_job_log("job-identifier")

            self.assertTrue(log_dir.is_dir())
            with log_file_path.open(encoding="utf-8") as log_file:
                contents = log_file.read()
            self.assertIn(
                "2024-01-01 12:00:00 Waiting for runner to pick up job...",
                contents,
            )

    def test_initialize_job_log_raises_when_directory_creation_fails(self):
        """Ensure initialization surfaces filesystem errors."""
        with (
            mock.patch(
                "simplectl_server.services.job_log_service.get_job_log_path",
                return_value=("/root/protected", "/root/protected/job.log"),
            ),
            mock.patch(
                "pathlib.Path.mkdir",
                side_effect=OSError("permission denied"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.logger",
            ) as mock_logger,
            self.assertRaises(job_log_service.JobLogInitializationError),
        ):
            job_log_service.initialize_job_log("failing-job")
        mock_logger.exception.assert_called_once()

    def test_append_job_log_entry_writes_timestamped_line(self):
        """Ensure append writes timestamped log entries."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            log_dir = temp_path / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file_path = log_dir / "job.log"

            with log_file_path.open("w", encoding="utf-8") as log_file:
                log_file.write("existing\n")

            with (
                mock.patch(
                    "simplectl_server.services.job_log_service.get_job_log_path",
                    return_value=(str(log_dir), str(log_file_path)),
                ),
                mock.patch(
                    "simplectl_server.services.job_log_service.timezone.now",
                    return_value=datetime.datetime(
                        2024,
                        1,
                        1,
                        13,
                        30,
                        0,
                        tzinfo=datetime.timezone.utc,
                    ),
                ),
            ):
                job_log_service.append_job_log_entry("job-identifier", "New log line")

            with log_file_path.open(encoding="utf-8") as log_file:
                contents = log_file.read().splitlines()

        self.assertEqual(contents[0], "existing")
        self.assertEqual(contents[1], "2024-01-01 13:30:00 New log line")

    def test_append_job_log_entry_raises_when_write_fails(self):
        """Ensure append surfaces write failures."""
        with (
            mock.patch(
                "simplectl_server.services.job_log_service.get_job_log_path",
                return_value=("/tmp", "/tmp/log.log"),
            ),
            mock.patch(
                "pathlib.Path.open",
                side_effect=OSError("disk full"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.logger",
            ) as mock_logger,
            self.assertRaises(job_log_service.JobLogWriteError),
        ):
            job_log_service.append_job_log_entry("failing-job", "content")
        mock_logger.exception.assert_called_once()

    def test_initialize_job_log_reports_file_write_failure(self):
        """Ensure initialization errors mention the job identifier when writes fail."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch(
                "simplectl_server.services.job_log_service.get_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service._append_line",
                side_effect=OSError("disk full"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.logger",
            ) as mock_logger,
            self.assertRaisesRegex(
                job_log_service.JobLogInitializationError,
                "legacy-job",
            ),
        ):
            job_log_service.initialize_job_log("legacy-job")
        mock_logger.exception.assert_called_once()

    def test_append_job_log_entry_reports_directory_failure(self):
        """Ensure append errors reference the failing job identifier."""
        with (
            mock.patch(
                "simplectl_server.services.job_log_service.get_job_log_path",
                return_value=("/unwritable", "/unwritable/log.log"),
            ),
            mock.patch(
                "pathlib.Path.mkdir",
                side_effect=OSError("permission denied"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.logger",
            ) as mock_logger,
            self.assertRaisesRegex(job_log_service.JobLogWriteError, "stream-job"),
        ):
            job_log_service.append_job_log_entry("stream-job", "content")
        mock_logger.exception.assert_called_once()

    def test_maybe_lock_noops_when_fcntl_unavailable(self):
        """Ensure the lock helper returns quickly when fcntl cannot be imported."""
        fake_handle = mock.Mock()
        with mock.patch.object(job_log_service, "fcntl", None):
            job_log_service._maybe_lock(fake_handle, "job-123")
        fake_handle.fileno.assert_not_called()

    def test_compress_job_log_writes_zstd_and_removes_plaintext(self):
        """Ensure compression replaces plaintext logs with zstd archives."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            log_dir = temp_path / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file_path = log_dir / "job.log"
            with log_file_path.open("w", encoding="utf-8") as log_file:
                log_file.write("line one\nline two\n")

            with (
                mock.patch(
                    "simplectl_server.services.job_log_service.get_job_log_path",
                    return_value=(str(log_dir), str(log_file_path)),
                ),
                mock.patch(
                    "simplectl_server.services.job_log_service.get_compressed_job_log_path",
                    return_value=(str(log_dir), f"{log_file_path}.zst"),
                ),
            ):
                job_log_service.compress_job_log("job-identifier")

            compressed_path = Path(f"{log_file_path}.zst")
            self.assertFalse(log_file_path.exists())
            self.assertTrue(compressed_path.exists())

            decompressor = zstandard.ZstdDecompressor()
            with (
                compressed_path.open("rb") as compressed_file,
                decompressor.stream_reader(compressed_file) as reader,
            ):
                decompressed = reader.read().decode("utf-8")
            self.assertEqual(decompressed, "line one\nline two\n")

    def test_compress_job_log_reports_zstd_error(self):
        """Ensure compression failures raise JobLogCompressionError."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            log_dir = temp_path / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file_path = log_dir / "job.log"
            with log_file_path.open("w", encoding="utf-8") as log_file:
                log_file.write("content\n")

            with (
                mock.patch(
                    "simplectl_server.services.job_log_service.get_job_log_path",
                    return_value=(str(log_dir), str(log_file_path)),
                ),
                mock.patch(
                    "simplectl_server.services.job_log_service.get_compressed_job_log_path",
                    return_value=(str(log_dir), f"{log_file_path}.zst"),
                ),
                mock.patch(
                    "simplectl_server.services.job_log_service.zstandard.ZstdCompressor",
                ) as mock_compressor,
                mock.patch(
                    "simplectl_server.services.job_log_service.logger",
                ) as mock_logger,
            ):
                mock_instance = mock_compressor.return_value
                mock_instance.copy_stream.side_effect = zstandard.ZstdError("fail")
                with self.assertRaises(job_log_service.JobLogCompressionError):
                    job_log_service.compress_job_log("job-identifier")
            mock_logger.exception.assert_called_once()

    def test_compress_job_log_reports_os_error(self):
        """Ensure unexpected OS errors raise JobLogCompressionError."""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            log_dir = temp_path / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            log_file_path = log_dir / "job.log"
            with log_file_path.open("w", encoding="utf-8") as log_file:
                log_file.write("content\n")

            with (
                mock.patch(
                    "simplectl_server.services.job_log_service.get_job_log_path",
                    return_value=(str(log_dir), str(log_file_path)),
                ),
                mock.patch(
                    "simplectl_server.services.job_log_service.get_compressed_job_log_path",
                    return_value=(str(log_dir), f"{log_file_path}.zst"),
                ),
                mock.patch(
                    "pathlib.Path.open",
                    side_effect=[
                        mock.mock_open(read_data="content").return_value,
                        OSError("disk"),
                    ],
                ),
                mock.patch(
                    "simplectl_server.services.job_log_service.logger",
                ) as mock_logger,
                self.assertRaises(job_log_service.JobLogCompressionError),
            ):
                job_log_service.compress_job_log("job-identifier")
            mock_logger.exception.assert_called_once()

    def test_decompress_job_log_handles_zstd_error(self):
        """Surface decompression errors as JobLogCompressionError."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch(
                "simplectl_server.services.job_log_service.get_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.get_compressed_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                side_effect=[False, True],
            ),
            mock.patch(
                "pathlib.Path.open",
                side_effect=zstandard.ZstdError("bad zstd"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.logger",
            ) as mock_logger,
            self.assertRaises(job_log_service.JobLogCompressionError),
        ):
            job_log_service.decompress_job_log("job-err")
        mock_logger.exception.assert_called_once()

    def test_decompress_job_log_handles_os_error(self):
        """Surface filesystem errors during decompression."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch(
                "simplectl_server.services.job_log_service.get_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.get_compressed_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                side_effect=[False, True],
            ),
            mock.patch(
                "pathlib.Path.open",
                side_effect=OSError("io error"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.logger",
            ) as mock_logger,
            self.assertRaises(job_log_service.JobLogCompressionError),
        ):
            job_log_service.decompress_job_log("job-os")
        mock_logger.exception.assert_called_once()

    def test_decompress_job_log_reports_copy_stream_os_error(self):
        """Raise compression error when copying stream fails unexpectedly."""
        with (
            tempfile.TemporaryDirectory() as temp_dir,
            mock.patch(
                "simplectl_server.services.job_log_service.get_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log"),
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.get_compressed_job_log_path",
                return_value=(temp_dir, f"{temp_dir}/job.log.zst"),
            ),
            mock.patch(
                "pathlib.Path.exists",
                side_effect=[False, True],
            ),
            mock.patch(
                "pathlib.Path.open",
                side_effect=[
                    mock.mock_open(read_data=b"content").return_value,
                    mock.mock_open().return_value,
                ],
            ),
            mock.patch(
                "simplectl_server.services.job_log_service.zstandard.ZstdDecompressor",
            ) as mock_decompressor,
            mock.patch(
                "simplectl_server.services.job_log_service.logger",
            ) as mock_logger,
            self.assertRaises(job_log_service.JobLogCompressionError),
        ):
            mock_decompressor.return_value.copy_stream.side_effect = OSError(
                "copy fail"
            )
            job_log_service.decompress_job_log("job-copy-fail")
        mock_logger.exception.assert_called_once()

    def test_prune_destination_directory_swallow_errors(self):
        """Ensure directory pruning tolerates OS errors."""
        with mock.patch(
            "simplectl_server.services.job_log_service.os.removedirs",
            side_effect=OSError("busy"),
        ):
            job_log_service._prune_destination_directory("/tmp/nonexistent")
