# Path: simplectl/simplectl_server/services/audit_log.py
# Description: Record audit events for Simplectl actions.
"""Audit logging helpers for Simplectl."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import User

from simplectl_server.models import AuditLogEntry


def _resolve_target(target: Any) -> tuple[str, str]:
    """Resolve target type and identifier for audit log entries."""
    if target is None:
        return "unknown", "unknown"
    target_type = target.__class__.__name__
    target_identifier = str(getattr(target, "pk", getattr(target, "id", "unknown")))
    return target_type, target_identifier


def log_event(
    *,
    user: User | None,
    action: str,
    target: Any,
    metadata: dict[str, Any] | None = None,
) -> AuditLogEntry:
    """Create an audit log entry for the given action.

    Args:
        user (User | None): Actor performing the action.
        action (str): Description of the action.
        target (Any): Domain object affected.
        metadata (dict[str, Any] | None): Optional metadata for the entry.

    Returns:
        AuditLogEntry: The created audit log entry.

    """
    target_type, target_identifier = _resolve_target(target)
    return AuditLogEntry.objects.create(
        user=user,
        action=action,
        target_type=target_type,
        target_identifier=target_identifier,
        metadata=metadata or {},
    )
