# Path: simplectl/simplectl_server/services/metrics_ingest.py
# Description: Persist agent metrics and update host status.
"""Metrics ingestion helpers for Simplectl agents."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from django.utils import timezone

from simplectl_server.models import Host, Metric
from simplectl_server.services import audit_log


def _parse_timestamp(raw_value: str | None) -> datetime | None:
    """Parse ISO timestamps into timezone-aware datetimes."""
    if not raw_value:
        return None
    try:
        parsed = datetime.fromisoformat(raw_value)
    except ValueError:
        return None
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def record_metrics(host: Host, payload: dict[str, Any]) -> Metric:
    """Store a metrics snapshot and update host health metadata.

    Args:
        host (Host): Host sending metrics.
        payload (dict[str, Any]): Metrics payload from the agent.

    Returns:
        Metric: The stored metric record.

    """
    metric = Metric.objects.create(
        host=host,
        cpu_percent=payload.get("cpu_percent"),
        memory_percent=payload.get("memory_percent"),
        disk_percent=payload.get("disk_percent"),
        load_1=payload.get("load_1"),
        process_health=payload.get("process_health") or {},
        service_status=payload.get("service_status") or {},
        agent_version=payload.get("agent_version") or "",
        last_update_at=_parse_timestamp(payload.get("last_update_at")),
        packages_pending_updates=payload.get("packages_pending_updates"),
        os_version=payload.get("os_version") or "",
        cpu_cores=payload.get("cpu_cores"),
        total_memory_bytes=payload.get("total_memory_bytes"),
        disk_total_bytes=payload.get("disk_total_bytes"),
        disk_used_bytes=payload.get("disk_used_bytes"),
        disk_read_bytes=payload.get("disk_read_bytes"),
        disk_write_bytes=payload.get("disk_write_bytes"),
        package_versions=payload.get("package_versions") or {},
    )
    host.status = Host.Status.ONLINE
    host.last_seen = timezone.now()
    update_fields = ["status", "last_seen"]
    if metric.agent_version:
        host.agent_version = metric.agent_version
        update_fields.append("agent_version")
    if metric.last_update_at:
        host.last_update_at = metric.last_update_at
        update_fields.append("last_update_at")
    if metric.cpu_percent is not None:
        host.last_cpu_percent = metric.cpu_percent
        update_fields.append("last_cpu_percent")
    if metric.memory_percent is not None:
        host.last_memory_percent = metric.memory_percent
        update_fields.append("last_memory_percent")
    if metric.disk_percent is not None:
        host.last_disk_percent = metric.disk_percent
        update_fields.append("last_disk_percent")
    if metric.packages_pending_updates is not None:
        host.packages_pending_updates = metric.packages_pending_updates
        update_fields.append("packages_pending_updates")
    if metric.os_version:
        host.os_version = metric.os_version
        update_fields.append("os_version")
    if metric.cpu_cores is not None:
        host.cpu_cores = metric.cpu_cores
        update_fields.append("cpu_cores")
    if metric.total_memory_bytes is not None:
        host.total_memory_bytes = metric.total_memory_bytes
        update_fields.append("total_memory_bytes")
    if metric.disk_total_bytes is not None:
        host.disk_total_bytes = metric.disk_total_bytes
        update_fields.append("disk_total_bytes")
    if metric.disk_used_bytes is not None:
        host.disk_used_bytes = metric.disk_used_bytes
        update_fields.append("disk_used_bytes")
    if metric.disk_read_bytes is not None:
        host.disk_read_bytes = metric.disk_read_bytes
        update_fields.append("disk_read_bytes")
    if metric.disk_write_bytes is not None:
        host.disk_write_bytes = metric.disk_write_bytes
        update_fields.append("disk_write_bytes")
    if "package_versions" in payload:
        host.package_versions = metric.package_versions
        update_fields.append("package_versions")
    host.save(update_fields=update_fields)
    audit_log.log_event(
        user=host.user,
        action="metrics_ingested",
        target=host,
        metadata={"metric_id": str(metric.id)},
    )
    return metric
