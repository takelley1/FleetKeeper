# Path: simplectl/simplectl_server/views/hosts.py
# Description: Render host detail views and actions for Simplectl hosts.
"""Views for host inventory detail pages and actions."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from simplectl_server.forms import HostCommandForm
from simplectl_server.models import Host, Job


@login_required
def view_host(request, hostname: str):
    """Render the host detail page."""
    host = get_object_or_404(Host, hostname=hostname, user=request.user)
    recent_metrics = host.metrics.order_by("-collected_at")[:5]
    recent_jobs = host.jobs.order_by("-created_at")[:5]
    command_form = HostCommandForm()
    context = {
        "host": host,
        "recent_metrics": recent_metrics,
        "recent_jobs": recent_jobs,
        "command_form": command_form,
    }
    return render(request, "objects/view_host.html", context)


@login_required
@require_POST
def run_host_command(request, hostname: str):
    """Queue a one-off command for the selected host."""
    host = get_object_or_404(Host, hostname=hostname, user=request.user)
    form = HostCommandForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Enter a command before running it.")
        return redirect("view_host", hostname=host.hostname)
    Job.objects.create(
        user=request.user,
        host=host,
        job_type=Job.JobType.RUN_COMMAND,
        spec={"command": form.cleaned_data["command"]},
    )
    messages.success(request, "Command queued.")
    return redirect("view_host", hostname=host.hostname)


@login_required
@require_POST
def update_host_packages(request, hostname: str):
    """Queue a package update job for the selected host."""
    host = get_object_or_404(Host, hostname=hostname, user=request.user)
    security_only = request.POST.get("security_only") == "1"
    Job.objects.create(
        user=request.user,
        host=host,
        job_type=Job.JobType.UPDATE_PACKAGES,
        spec={"security_only": security_only},
    )
    if security_only:
        messages.success(request, "Security updates queued.")
    else:
        messages.success(request, "Package updates queued.")
    return redirect("view_host", hostname=host.hostname)
