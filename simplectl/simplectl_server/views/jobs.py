# Path: simplectl/simplectl_server/views/jobs.py
# Description: Render job detail views for Simplectl.
"""Views for inspecting job details and logs."""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from simplectl_server.models import Job


@login_required
def view_job(request, job_id: str):
    """Render the job detail view with recent execution data."""
    job = get_object_or_404(Job, id=job_id, user=request.user)
    execution = job.executions.order_by("-started_at").first()
    context = {
        "job": job,
        "execution": execution,
    }
    return render(request, "objects/view_job.html", context)
