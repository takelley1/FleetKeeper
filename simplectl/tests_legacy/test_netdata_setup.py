# Path: simplectl/tests_legacy/test_netdata_setup.py
# Description: Validate Netdata docker-compose service wiring and persistence volumes.
"""Verify Netdata monitoring is configured in docker-compose."""

from __future__ import annotations

from pathlib import Path

from django.test import SimpleTestCase

ROOT_DIR = Path(__file__).resolve().parents[2]

NETDATA_SERVICE_REQUIREMENTS = [
    "netdata:",
    "image: netdata/netdata",
    "container_name: simplectl_netdata",
    "pid: host",
    "network_mode: host",
    "restart: unless-stopped",
    "- SYS_PTRACE",
    "- SYS_ADMIN",
    "- apparmor:unconfined",
    "- netdataconfig:/etc/netdata",
    "- netdatalib:/var/lib/netdata",
    "- netdatacache:/var/cache/netdata",
    "- /:/host/root:ro,rslave",
    "- /etc/passwd:/host/etc/passwd:ro",
    "- /etc/group:/host/etc/group:ro",
    "- /etc/localtime:/etc/localtime:ro",
    "- /proc:/host/proc:ro",
    "- /sys:/host/sys:ro",
    "- /etc/os-release:/host/etc/os-release:ro",
    "- /var/log:/host/var/log:ro",
    "- /var/run/docker.sock:/var/run/docker.sock:ro",
    "- /run/dbus:/run/dbus:ro",
]

NETDATA_VOLUME_DEFINITIONS = ["netdataconfig:", "netdatalib:", "netdatacache:"]


class NetdataSetupTests(SimpleTestCase):
    """Validate Netdata agent container configuration."""

    def test_docker_compose_defines_netdata_service(self) -> None:
        """Require Netdata service with correct privileges and mounts."""
        docker_compose_path = ROOT_DIR / "docker-compose.yml"
        self.assertTrue(docker_compose_path.exists(), "docker-compose.yml must exist.")
        compose_text = docker_compose_path.read_text(encoding="utf-8")
        for expected in NETDATA_SERVICE_REQUIREMENTS:
            with self.subTest(expected=expected):
                self.assertIn(
                    expected,
                    compose_text,
                    f"Netdata service missing configuration: {expected}",
                )

    def test_docker_compose_defines_netdata_volumes(self) -> None:
        """Ensure persistent Netdata volumes exist."""
        docker_compose_path = ROOT_DIR / "docker-compose.yml"
        compose_text = docker_compose_path.read_text(encoding="utf-8")
        for volume in NETDATA_VOLUME_DEFINITIONS:
            with self.subTest(volume=volume):
                self.assertIn(
                    volume,
                    compose_text,
                    f"Volume definition missing for Netdata: {volume}",
                )
