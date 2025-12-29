# Path: simplectl/tests_legacy/test_litestream_setup.py
# Description: Validate Litestream configuration for replicating SQLite to Google Cloud Storage.
"""Ensure Litestream replication to Google Cloud Storage is configured."""

from __future__ import annotations

from pathlib import Path

from django.test import SimpleTestCase

ROOT_DIR = Path(__file__).resolve().parents[2]


class LitestreamSetupTests(SimpleTestCase):
    """Validate Litestream configuration artefacts."""

    def test_docker_compose_defines_litestream_service(self) -> None:
        """Require a Litestream sidecar wired into docker-compose."""
        docker_compose_path = ROOT_DIR / "docker-compose.yml"
        self.assertTrue(docker_compose_path.exists(), "docker-compose.yml must exist.")
        compose_text = docker_compose_path.read_text(encoding="utf-8")
        self.assertIn(
            "litestream:",
            compose_text,
            "Docker Compose must define a litestream service.",
        )
        self.assertIn(
            "litestream/litestream",
            compose_text,
            "Litestream image should be configured.",
        )
        self.assertIn(
            "LITESTREAM_GCS_BUCKET",
            compose_text,
            "GCS bucket environment variable should be defined.",
        )
        self.assertIn(
            "/data/db.sqlite3",
            compose_text,
            "Litestream must mirror the SQLite data volume.",
        )
        self.assertIn(
            "litestream_entrypoint.sh",
            compose_text,
            "Litestream entrypoint script should be mounted.",
        )

    def test_litestream_configuration_targets_gcs_replica(self) -> None:
        """Ensure the Litestream YAML points to a GCS replica."""
        config_path = ROOT_DIR / "deploy" / "litestream" / "litestream.yml"
        self.assertTrue(config_path.exists(), "Litestream config file must exist.")
        config_text = config_path.read_text(encoding="utf-8")
        self.assertIn(
            "storage.googleapis.com",
            config_text,
            "GCS endpoint must be configured for Litestream.",
        )
        self.assertIn(
            "s3://${LITESTREAM_GCS_BUCKET}",
            config_text,
            "Replica must point to the configured GCS bucket.",
        )
        self.assertIn(
            "force-path-style: true",
            config_text,
            "Path-style access should be enforced for GCS.",
        )
        self.assertIn(
            "SQLITE_DB_PATH",
            config_text,
            "Configuration should pull the SQLite path from the environment.",
        )

    def test_litestream_entrypoint_restores_from_replica(self) -> None:
        """Ensure the entrypoint restores and starts replication."""
        entrypoint_path = ROOT_DIR / "deploy" / "litestream" / "entrypoint.sh"
        self.assertTrue(entrypoint_path.exists(), "Litestream entrypoint must exist.")
        entrypoint_text = entrypoint_path.read_text(encoding="utf-8")
        self.assertIn(
            "litestream restore",
            entrypoint_text,
            "Entrypoint should restore the database when missing.",
        )
        self.assertIn(
            "litestream replicate",
            entrypoint_text,
            "Entrypoint must start the continuous replication loop.",
        )
        self.assertIn(
            "SQLITE_DB_PATH",
            entrypoint_text,
            "Entrypoint should use the configurable SQLite path variable.",
        )
