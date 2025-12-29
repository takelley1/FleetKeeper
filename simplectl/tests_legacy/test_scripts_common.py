# Path: simplectl/tests_legacy/test_scripts_common.py
# Description: Validate script helpers activate the repository virtual environment.
"""Test coverage for script helper environment setup."""

import os
import subprocess
from pathlib import Path

from django.test import SimpleTestCase


class ScriptHelperTests(SimpleTestCase):
    """Ensure helper scripts prepare the execution environment."""

    def test_setup_environment_activates_repo_virtualenv(self) -> None:
        """Ensure setup_environment activates the repository virtual environment."""
        repo_root = Path(__file__).resolve().parent.parent.parent
        command = (
            "set -euo pipefail\n"
            "source scripts/common.sh\n"
            "simplectl::setup_environment\n"
            'printf "VIRTUAL_ENV=%s\\n" "${VIRTUAL_ENV:-}"\n'
            "command -v python\n"
        )
        env = os.environ.copy()
        env.pop("VIRTUAL_ENV", None)
        env.pop("PYTHONHOME", None)
        result = subprocess.run(
            ["bash", "-c", command],
            cwd=repo_root,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        stdout = result.stdout
        expected_virtual_env = str(repo_root / "venv")
        expected_python_path = expected_virtual_env + "/bin/python"

        self.assertEqual(
            result.returncode,
            0,
            msg=f"Script failed: stdout={stdout!r} stderr={result.stderr!r}",
        )
        self.assertIn(
            f"VIRTUAL_ENV={expected_virtual_env}",
            stdout,
            msg="common.sh should export the repo venv path.",
        )
        self.assertIn(
            expected_python_path,
            stdout,
            msg="common.sh should place the repo venv's python on PATH.",
        )

    def test_django_test_script_defaults_log_level_to_critical(self) -> None:
        """Expect the Django test script to suppress logs by default."""
        repo_root = Path(__file__).resolve().parent.parent.parent
        env = os.environ.copy()
        env.pop("SIMPLECTL_LOG_LEVEL", None)
        env["SIMPLECTL_TEST_COMMAND_OVERRIDE"] = (
            "python -c 'import os; "
            'print("EFFECTIVE_LOG_LEVEL=" + os.environ.get("SIMPLECTL_LOG_LEVEL", ""))'
            "'"
        )
        result = subprocess.run(
            ["bash", "scripts/test_simplectl.sh"],
            cwd=repo_root,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(
            result.returncode,
            0,
            msg=f"Script failed: stdout={result.stdout!r} stderr={result.stderr!r}",
        )
        self.assertIn("EFFECTIVE_LOG_LEVEL=CRITICAL", result.stdout)

    def test_django_test_script_does_not_override_log_level(self) -> None:
        """Expect the Django test script to respect an explicit log level."""
        repo_root = Path(__file__).resolve().parent.parent.parent
        env = os.environ.copy()
        env["SIMPLECTL_LOG_LEVEL"] = "ERROR"
        env["SIMPLECTL_TEST_COMMAND_OVERRIDE"] = (
            "python -c 'import os; "
            'print("EFFECTIVE_LOG_LEVEL=" + os.environ.get("SIMPLECTL_LOG_LEVEL", ""))'
            "'"
        )
        result = subprocess.run(
            ["bash", "scripts/test_simplectl.sh"],
            cwd=repo_root,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )

        self.assertEqual(
            result.returncode,
            0,
            msg=f"Script failed: stdout={result.stdout!r} stderr={result.stderr!r}",
        )
        self.assertIn("EFFECTIVE_LOG_LEVEL=ERROR", result.stdout)
