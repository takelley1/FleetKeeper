# Path: simplectl/tests_legacy/test_test_ssherlock_script_backup.py
# Description: Validate test_simplectl.sh preserves runner job logs during test runs.
"""Ensure the Django test script backs up and restores runner job logs."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.test import TestCase


class TestServerTestScriptBackup(TestCase):
    """Ensure the test runner script restores runner logs when present."""

    def setUp(self):
        """Prepare the runner log directory and back up any existing content."""
        self.repo_root = Path(__file__).resolve().parents[2]
        self.log_dir = self.repo_root / "simplectl_runner_job_logs"
        self.original_content = "original content"
        self._log_dir_existed = self.log_dir.exists()
        self._original_backup_dir = None
        if self._log_dir_existed:
            self._original_backup_dir = Path(
                tempfile.mkdtemp(prefix="runner-logs-orig-"),
            )
            shutil.copytree(
                self.log_dir,
                self._original_backup_dir / "logs",
                dirs_exist_ok=True,
            )
        else:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        self.original_file = self.log_dir / "keep.log"
        self.original_file.write_text(self.original_content, encoding="utf-8")
        self.addCleanup(self._restore_log_dir)

    def _restore_log_dir(self):
        """Restore the runner log directory to its original state."""
        if self._log_dir_existed and self._original_backup_dir:
            shutil.rmtree(self.log_dir, ignore_errors=True)
            shutil.copytree(
                self._original_backup_dir / "logs",
                self.log_dir,
                dirs_exist_ok=True,
            )
            shutil.rmtree(self._original_backup_dir, ignore_errors=True)
        else:
            shutil.rmtree(self.log_dir, ignore_errors=True)

    def test_script_restores_runner_logs_after_clobber(self):
        """Ensure the script backs up and restores runner logs around test execution."""
        destructive_command = (
            f'rm -rf "{self.log_dir}" && mkdir -p "{self.log_dir}" '
            f'&& echo "new content" > "{self.log_dir}/new.log"'
        )
        env = os.environ.copy()
        env["SIMPLECTL_SECRET_KEY"] = env.get("SIMPLECTL_SECRET_KEY", "test-secret-key")
        env["SIMPLECTL_TEST_COMMAND_OVERRIDE"] = destructive_command
        script_path = self.repo_root / "scripts" / "test_simplectl.sh"
        subprocess.run(
            [str(script_path)],
            cwd=self.repo_root,
            env=env,
            check=True,
        )

        self.assertTrue(self.original_file.exists())
        self.assertEqual(
            self.original_file.read_text(encoding="utf-8"),
            self.original_content,
        )
        self.assertFalse((self.log_dir / "new.log").exists())
