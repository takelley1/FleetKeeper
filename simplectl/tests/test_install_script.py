# Path: simplectl/tests/test_install_script.py
# Description: Validate install.sh systemd unit hardening directives.
"""Tests for install script hardening behavior."""

from pathlib import Path

from django.test import SimpleTestCase


class InstallScriptTests(SimpleTestCase):
    """Validate install.sh content for the agent systemd unit."""

    def test_systemd_unit_hardening_directives_present(self) -> None:
        """Ensure the agent service unit includes hardening directives."""
        repo_root = Path(__file__).resolve().parents[2]
        script_contents = (repo_root / "install.sh").read_text(encoding="utf-8")
        expected_directives = [
            "NoNewPrivileges=true",
            "PrivateTmp=true",
            "ProtectKernelTunables=true",
            "ProtectKernelModules=true",
            "ProtectControlGroups=true",
            "RestrictSUIDSGID=true",
            "LockPersonality=true",
            "RestrictRealtime=true",
            "SystemCallArchitectures=native",
            "UMask=0077",
        ]

        for directive in expected_directives:
            with self.subTest(directive=directive):
                self.assertIn(directive, script_contents)
