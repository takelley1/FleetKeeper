# Path: simplectl/simplectl_server/models.py
# Description: Define Simplectl server data models for host management.
"""Django models for the Simplectl server management domain."""

from __future__ import annotations

import uuid
from typing import ClassVar

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Host(models.Model):
    """Represent a managed host enrolled with Simplectl."""

    class Status(models.TextChoices):
        """Enumerate host health statuses for hosts."""

        ONLINE = "online", "Online"
        OFFLINE = "offline", "Offline"
        DEGRADED = "degraded", "Degraded"
        UNKNOWN = "unknown", "Unknown"

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, editable=False)
    hostname = models.CharField(max_length=253, primary_key=True)
    environment = models.CharField(max_length=64, blank=True, default="")
    tags = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.UNKNOWN,
    )
    last_seen = models.DateTimeField(blank=True, null=True)
    agent_version = models.CharField(max_length=64, blank=True, default="")
    last_update_at = models.DateTimeField(blank=True, null=True)
    last_cpu_percent = models.FloatField(blank=True, null=True)
    last_memory_percent = models.FloatField(blank=True, null=True)
    last_disk_percent = models.FloatField(blank=True, null=True)
    packages_pending_updates = models.PositiveIntegerField(blank=True, null=True)
    os_version = models.CharField(max_length=255, blank=True, default="")
    cpu_cores = models.PositiveIntegerField(blank=True, null=True)
    total_memory_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_total_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_used_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_read_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_write_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    package_versions = models.JSONField(default=dict, blank=True)

    objects: models.Manager[Host] = models.Manager()

    class Meta:
        """Define default ordering for hosts."""

        ordering: ClassVar[list[str]] = ["-updated_at"]

    def __str__(self) -> str:
        """Return the preferred display name for the host."""
        return self.hostname

    @staticmethod
    def _format_percent(value: float | None) -> str:
        """Format percentage values for display."""
        if value is None:
            return "-"
        return f"{value:.1f}"

    @staticmethod
    def _format_optional_int(value: int | None) -> str:
        """Format optional integers for display."""
        if value is None:
            return "-"
        return str(value)

    @staticmethod
    def _format_bytes(value: int | None) -> str:
        """Format byte counts using binary units."""
        if value is None:
            return "-"
        size = float(value)
        units = ["B", "KiB", "MiB", "GiB", "TiB"]
        unit_index = 0
        while size >= 1024 and unit_index < len(units) - 1:
            size /= 1024
            unit_index += 1
        if unit_index == 0:
            return f"{int(size)} {units[unit_index]}"
        return f"{size:.1f} {units[unit_index]}"

    @property
    def cpu_percent_label(self) -> str:
        """Return the last CPU percent formatted for tables."""
        return self._format_percent(self.last_cpu_percent)

    @property
    def memory_percent_label(self) -> str:
        """Return the last memory percent formatted for tables."""
        return self._format_percent(self.last_memory_percent)

    @property
    def disk_percent_label(self) -> str:
        """Return the last disk usage percent formatted for tables."""
        return self._format_percent(self.last_disk_percent)

    @property
    def packages_pending_updates_label(self) -> str:
        """Return the pending update count formatted for tables."""
        return self._format_optional_int(self.packages_pending_updates)

    @property
    def os_version_label(self) -> str:
        """Return the operating system version for display."""
        return self.os_version or "-"

    @property
    def cpu_cores_label(self) -> str:
        """Return the CPU core count for display."""
        return self._format_optional_int(self.cpu_cores)

    @property
    def total_memory_label(self) -> str:
        """Return the total memory formatted for display."""
        if self.total_memory_bytes is None:
            return "-"
        return self._format_bytes(self.total_memory_bytes)

    @property
    def disk_usage_label(self) -> str:
        """Return the disk usage formatted as used and total."""
        if self.disk_used_bytes is None or self.disk_total_bytes is None:
            return "-"
        used_label = self._format_bytes(self.disk_used_bytes)
        total_label = self._format_bytes(self.disk_total_bytes)
        return f"{used_label} / {total_label}"

    @property
    def disk_read_bytes_label(self) -> str:
        """Return formatted disk read bytes."""
        return self._format_bytes(self.disk_read_bytes)

    @property
    def disk_write_bytes_label(self) -> str:
        """Return formatted disk write bytes."""
        return self._format_bytes(self.disk_write_bytes)


class HostGroup(models.Model):
    """Group hosts for organized management."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    hosts = models.ManyToManyField(Host, blank=True)

    objects: models.Manager[HostGroup] = models.Manager()

    class Meta:
        """Define default ordering for host groups."""

        ordering: ClassVar[list[str]] = ["name"]
        unique_together: ClassVar[list[list[str]]] = [["user", "name"]]

    def __str__(self) -> str:
        """Return the host group name for display."""
        return self.name

    @property
    def host_count(self) -> int:
        """Return the number of hosts in the group."""
        return self.hosts.count()


class EnrollmentToken(models.Model):
    """Store user enrollment tokens for host registration."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="enrollment_token",
    )
    created_at = models.DateTimeField(auto_now_add=True, editable=False)
    last_used_at = models.DateTimeField(blank=True, null=True)
    token_value = models.CharField(max_length=128, editable=False)
    token_hash = models.CharField(max_length=64)
    token_prefix = models.CharField(max_length=12)

    objects: models.Manager[EnrollmentToken] = models.Manager()

    class Meta:
        """Define default ordering for enrollment tokens."""

        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        """Return a readable identifier for the token."""
        return f"{self.user.username} token {self.token_prefix}"

    def mark_used(self) -> None:
        """Record that the token was used by an agent."""
        self.last_used_at = timezone.now()
        self.save(update_fields=["last_used_at"])


class Job(models.Model):
    """Represent a unit of work assigned to a host."""

    class Status(models.TextChoices):
        """Enumerate job states."""

        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELED = "canceled", "Canceled"

    class JobType(models.TextChoices):
        """Enumerate supported job types."""

        INSTALL_PACKAGE = "install_package", "Install Package"
        UPDATE_PACKAGES = "update_packages", "Update Packages"
        RUN_COMMAND = "run_command", "Run Command"
        RESTART_SERVICE = "restart_service", "Restart Service"
        FETCH_CONFIG = "fetch_config", "Fetch Config"
        ROTATE_SECRETS = "rotate_secrets", "Rotate Secrets"
        REBOOT = "reboot", "Reboot"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    host = models.ForeignKey(Host, on_delete=models.CASCADE, related_name="jobs")
    job_type = models.CharField(max_length=32, choices=JobType.choices)
    spec = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, editable=False)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    error_message = models.TextField(blank=True, default="")

    objects: models.Manager[Job] = models.Manager()

    class Meta:
        """Define default ordering for jobs."""

        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        """Return a readable job label."""
        return f"{self.job_type} on {self.host}"


class JobExecution(models.Model):
    """Capture execution details and logs for a job."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="executions")
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(blank=True, null=True)
    exit_code = models.IntegerField(blank=True, null=True)
    logs = models.TextField(blank=True, default="")
    evidence = models.JSONField(default=dict, blank=True)

    objects: models.Manager[JobExecution] = models.Manager()

    class Meta:
        """Define default ordering for job executions."""

        ordering: ClassVar[list[str]] = ["-started_at"]

    def __str__(self) -> str:
        """Return a readable label for the execution."""
        return f"Execution for {self.job_id}"


class Metric(models.Model):
    """Store time-series metrics reported by an agent."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(Host, on_delete=models.CASCADE, related_name="metrics")
    collected_at = models.DateTimeField(default=timezone.now)
    cpu_percent = models.FloatField(blank=True, null=True)
    memory_percent = models.FloatField(blank=True, null=True)
    disk_percent = models.FloatField(blank=True, null=True)
    load_1 = models.FloatField(blank=True, null=True)
    process_health = models.JSONField(default=dict, blank=True)
    service_status = models.JSONField(default=dict, blank=True)
    agent_version = models.CharField(max_length=64, blank=True, default="")
    last_update_at = models.DateTimeField(blank=True, null=True)
    packages_pending_updates = models.PositiveIntegerField(blank=True, null=True)
    os_version = models.CharField(max_length=255, blank=True, default="")
    cpu_cores = models.PositiveIntegerField(blank=True, null=True)
    total_memory_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_total_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_used_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_read_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    disk_write_bytes = models.PositiveBigIntegerField(blank=True, null=True)
    package_versions = models.JSONField(default=dict, blank=True)

    objects: models.Manager[Metric] = models.Manager()

    class Meta:
        """Define default ordering for metrics."""

        ordering: ClassVar[list[str]] = ["-collected_at"]

    def __str__(self) -> str:
        """Return a readable label for the metric sample."""
        return f"Metrics for {self.host}"


class AuditLogEntry(models.Model):
    """Capture audit events for the control plane."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, blank=True, null=True)
    action = models.CharField(max_length=128)
    target_type = models.CharField(max_length=128)
    target_identifier = models.CharField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, editable=False)

    objects: models.Manager[AuditLogEntry] = models.Manager()

    class Meta:
        """Define default ordering for audit entries."""

        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        """Return a readable audit log label."""
        return f"{self.action} for {self.target_identifier}"
