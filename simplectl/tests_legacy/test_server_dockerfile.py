# Path: simplectl/tests_legacy/test_server_dockerfile.py
# Description: Verify the server Dockerfile enforces minimum hardening requirements.
"""Ensure the Django server Dockerfile includes hardening directives."""

from __future__ import annotations

from pathlib import Path

from django.test import SimpleTestCase

DOCKERFILE_PATH = Path(__file__).resolve().parents[2] / "Dockerfile"


def _read_dockerfile_text() -> str:
    """Return the Dockerfile contents as text."""
    return DOCKERFILE_PATH.read_text(encoding="utf-8")


class ServerDockerfileTests(SimpleTestCase):
    """Validate hardened expectations for the Django server Dockerfile."""

    def test_server_dockerfile_is_multi_stage(self) -> None:
        """Require at least two FROM statements to guarantee a multi-stage build."""
        dockerfile_text = _read_dockerfile_text()
        self.assertGreaterEqual(
            dockerfile_text.count("FROM "),
            2,
            "Server Dockerfile must define a multi-stage build.",
        )

    def test_server_dockerfile_sets_non_root_user(self) -> None:
        """Ensure the Dockerfile switches to the non-root simplectl user."""
        dockerfile_text = _read_dockerfile_text()
        self.assertIn(
            "USER simplectl",
            dockerfile_text,
            "Server Dockerfile must drop privileges to the simplectl user.",
        )

    def test_server_dockerfile_defines_healthcheck(self) -> None:
        """Ensure the Dockerfile exposes a healthcheck command."""
        dockerfile_text = _read_dockerfile_text()
        self.assertIn(
            "HEALTHCHECK",
            dockerfile_text,
            "Server Dockerfile must define a container healthcheck.",
        )
