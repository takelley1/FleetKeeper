# Path: simplectl/simplectl_server/admin.py
# Description: Register Simplectl models with the Django admin site.
"""Django admin registrations for Simplectl."""

from django.contrib import admin

from simplectl_server import models


@admin.register(models.Host)
class HostAdmin(admin.ModelAdmin):
    """Expose host metadata for administrators."""

    list_display = (
        "hostname",
        "status",
        "last_seen",
        "last_cpu_percent",
        "last_memory_percent",
        "packages_pending_updates",
    )
    search_fields = ("hostname", "user__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(models.HostGroup)
class HostGroupAdmin(admin.ModelAdmin):
    """Display host group membership counts."""

    list_display = ("name", "host_count", "created_at")
    search_fields = ("name", "user__username")
    readonly_fields = ("created_at",)


@admin.register(models.EnrollmentToken)
class EnrollmentTokenAdmin(admin.ModelAdmin):
    """Expose enrollment token metadata for auditing."""

    list_display = ("user", "token_prefix", "last_used_at")
    search_fields = ("user__username", "token_prefix")
    readonly_fields = ("created_at", "last_used_at", "token_hash")


@admin.register(models.Job)
class JobAdmin(admin.ModelAdmin):
    """Present job metadata and status for debugging."""

    list_display = ("host", "job_type", "status", "created_at")
    search_fields = ("host__hostname", "job_type")
    readonly_fields = ("created_at", "updated_at", "started_at", "completed_at")


@admin.register(models.JobExecution)
class JobExecutionAdmin(admin.ModelAdmin):
    """Expose execution results and evidence in admin."""

    list_display = ("job", "started_at", "finished_at", "exit_code")
    search_fields = ("job__id",)
    readonly_fields = ("started_at", "finished_at", "exit_code", "logs")


@admin.register(models.Metric)
class MetricAdmin(admin.ModelAdmin):
    """Expose recent metric samples in admin."""

    list_display = (
        "host",
        "collected_at",
        "cpu_percent",
        "memory_percent",
        "packages_pending_updates",
    )
    search_fields = ("host__hostname",)
    readonly_fields = ("collected_at",)


@admin.register(models.AuditLogEntry)
class AuditLogEntryAdmin(admin.ModelAdmin):
    """Provide read-only audit log visibility."""

    list_display = ("action", "target_type", "target_identifier", "created_at")
    search_fields = ("action", "target_identifier")
    readonly_fields = ("created_at",)
