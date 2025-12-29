# Path: simplectl/simplectl_server/database.py
# Description: Configure database connection pragmas for the Simplectl server.
"""Configure database connection pragmas for the Simplectl server."""

from __future__ import annotations

from django.conf import settings
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.backends.signals import connection_created

_ALLOWED_JOURNAL_MODES = {"wal", "delete", "truncate", "persist", "memory", "off"}
_ALLOWED_SYNCHRONOUS_VALUES = {0, 1, 2, 3}


def _sanitize_journal_mode(raw_mode: str) -> str:
    """Return a safe journal_mode pragma value with a WAL default."""
    mode = (raw_mode or "").strip().lower()
    return mode if mode in _ALLOWED_JOURNAL_MODES else "wal"


def _sanitize_synchronous(raw_value: int) -> int:
    """Clamp synchronous to the supported SQLite pragma range."""
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return 1
    return value if value in _ALLOWED_SYNCHRONOUS_VALUES else 1


def _sanitize_busy_timeout(raw_value: int) -> int:
    """Ensure busy_timeout is a non-negative integer millisecond value."""
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return 5000
    return max(value, 0)


def apply_sqlite_pragmas(
    sender: BaseDatabaseWrapper,
    connection: BaseDatabaseWrapper,
    **kwargs,
) -> None:
    """Apply production SQLite pragmas to newly created connections."""
    _ = sender
    _ = kwargs
    if connection.vendor != "sqlite":
        return
    pragmas = getattr(settings, "SQLITE_PRAGMAS", {})
    journal_mode = _sanitize_journal_mode(pragmas.get("journal_mode", "wal"))
    synchronous = _sanitize_synchronous(pragmas.get("synchronous", 1))
    busy_timeout_ms = _sanitize_busy_timeout(pragmas.get("busy_timeout_ms", 5000))
    cursor = connection.cursor()
    cursor.execute(f"PRAGMA journal_mode={journal_mode};")
    cursor.execute(f"PRAGMA synchronous={synchronous};")
    cursor.execute(f"PRAGMA busy_timeout={busy_timeout_ms};")


def register_sqlite_pragmas() -> None:
    """Register the SQLite pragma connection hook if an app uses SQLite."""
    connection_created.connect(
        apply_sqlite_pragmas,
        dispatch_uid="simplectl_sqlite_pragmas",
    )
