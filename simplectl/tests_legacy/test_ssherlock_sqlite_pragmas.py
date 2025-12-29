# Path: simplectl/tests_legacy/test_ssherlock_sqlite_pragmas.py
# Description: Validate SQLite connection pragmas for production readiness.
"""Ensure SQLite connections apply hardened production pragmas."""

from typing import ClassVar
from unittest import mock

from django.db import connections
from django.test import TransactionTestCase, override_settings
from simplectl_server import database


class SQLitePragmaTests(TransactionTestCase):
    """Validate that SQLite connections are configured with production defaults."""

    databases: ClassVar[set[str]] = {"default"}

    def tearDown(self) -> None:
        """Close the SQLite connection after each test."""
        connections["default"].close()
        return super().tearDown()

    def _connect_with_fresh_pragmas(self):
        """Reconnect to trigger connection-created hooks and return a cursor."""
        connection = connections["default"]
        connection.close()
        connection.connect()
        return connection.cursor()

    def test_default_pragmas_enable_wal_and_normal_sync(self):
        """Expect WAL, synchronous=1, and busy_timeout=5000 on every SQLite connection."""
        cursor = self._connect_with_fresh_pragmas()
        cursor.execute("PRAGMA journal_mode;")
        self.assertEqual(cursor.fetchone()[0].lower(), "wal")
        cursor.execute("PRAGMA synchronous;")
        self.assertEqual(cursor.fetchone()[0], 1)
        cursor.execute("PRAGMA busy_timeout;")
        self.assertEqual(cursor.fetchone()[0], 5000)

    @override_settings(
        SQLITE_PRAGMAS={
            "journal_mode": "delete",
            "synchronous": 2,
            "busy_timeout_ms": 1200,
        },
    )
    def test_pragmas_follow_settings_overrides(self):
        """Ensure pragma tuning respects the configured override values."""
        cursor = self._connect_with_fresh_pragmas()
        cursor.execute("PRAGMA journal_mode;")
        self.assertEqual(cursor.fetchone()[0].lower(), "delete")
        cursor.execute("PRAGMA synchronous;")
        self.assertEqual(cursor.fetchone()[0], 2)
        cursor.execute("PRAGMA busy_timeout;")
        self.assertEqual(cursor.fetchone()[0], 1200)

    @override_settings(
        SQLITE_PRAGMAS={
            "journal_mode": "off",
            "synchronous": "invalid",
            "busy_timeout_ms": 2500,
        },
    )
    def test_pragmas_sanitize_invalid_synchronous(self):
        """Ensure invalid synchronous values fall back to safe defaults."""
        cursor = self._connect_with_fresh_pragmas()
        cursor.execute("PRAGMA journal_mode;")
        self.assertEqual(cursor.fetchone()[0].lower(), "off")
        cursor.execute("PRAGMA synchronous;")
        self.assertEqual(cursor.fetchone()[0], 1)

    @override_settings(
        SQLITE_PRAGMAS={
            "journal_mode": "wal",
            "synchronous": 1,
            "busy_timeout_ms": "invalid",
        },
    )
    def test_pragmas_default_busy_timeout_on_invalid_value(self):
        """Ensure busy_timeout uses a safe default when invalid."""
        cursor = self._connect_with_fresh_pragmas()
        cursor.execute("PRAGMA busy_timeout;")
        self.assertEqual(cursor.fetchone()[0], 5000)

    def test_apply_sqlite_pragmas_ignores_non_sqlite_connections(self):
        """Ensure pragma hook no-ops for non-SQLite vendors."""
        mock_connection = mock.Mock(vendor="postgresql")
        mock_connection.cursor.side_effect = AssertionError("Should not be called")
        database.apply_sqlite_pragmas(sender=None, connection=mock_connection)
        mock_connection.cursor.assert_not_called()
