# Path: simplectl/tests/test_database.py
# Description: Validate Simplectl database helpers.
"""Tests for Simplectl database configuration helpers."""

from django.test import SimpleTestCase, override_settings
from simplectl_server import database


class _Cursor:
    """Record executed SQL statements for tests."""

    def __init__(self) -> None:
        """Initialize cursor history."""
        self.statements: list[str] = []

    def execute(self, statement: str) -> None:
        """Capture executed statements."""
        self.statements.append(statement)


class _Connection:
    """Stub database connection for pragma testing."""

    def __init__(self, vendor: str) -> None:
        """Initialize the connection stub."""
        self.vendor = vendor
        self.cursor_instance = _Cursor()

    def cursor(self) -> _Cursor:
        """Return the stub cursor."""
        return self.cursor_instance


class DatabaseHelperTests(SimpleTestCase):
    """Exercise sqlite pragma helper logic."""

    def test_sanitize_helpers(self) -> None:
        """Normalize pragma values to safe defaults."""
        self.assertEqual(database._sanitize_journal_mode("wal"), "wal")
        self.assertEqual(database._sanitize_journal_mode("invalid"), "wal")
        self.assertEqual(database._sanitize_synchronous("2"), 2)
        self.assertEqual(database._sanitize_synchronous("bad"), 1)
        self.assertEqual(database._sanitize_busy_timeout("1000"), 1000)
        self.assertEqual(database._sanitize_busy_timeout("bad"), 5000)
        self.assertEqual(database._sanitize_busy_timeout(-5), 0)

    @override_settings(SQLITE_PRAGMAS={"journal_mode": "wal", "synchronous": 1})
    def test_apply_sqlite_pragmas(self) -> None:
        """Apply pragmas for sqlite connections."""
        connection = _Connection("sqlite")
        database.apply_sqlite_pragmas(connection, connection)

        self.assertTrue(connection.cursor_instance.statements)

    def test_apply_sqlite_pragmas_skips_other_vendors(self) -> None:
        """Skip pragma updates for non-sqlite connections."""
        connection = _Connection("postgresql")
        database.apply_sqlite_pragmas(connection, connection)

        self.assertEqual(connection.cursor_instance.statements, [])

    def test_register_sqlite_pragmas(self) -> None:
        """Register sqlite pragma hooks without errors."""
        database.register_sqlite_pragmas()
