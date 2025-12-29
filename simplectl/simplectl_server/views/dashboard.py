# Path: simplectl/simplectl_server/views/dashboard.py
# Description: Render Simplectl landing and dashboard views.
"""Views for Simplectl landing and dashboard pages."""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from simplectl_server.models import Host


def landing(request):
    """Render the marketing landing page or redirect to the dashboard."""
    if request.user.is_authenticated:
        return redirect("home")
    return render(request, "landing.html")


@login_required
def home(request):
    """Render the host dashboard."""
    user = request.user
    hosts = Host.objects.filter(user=user)
    context = {
        "host_count": hosts.count(),
        "offline_count": hosts.filter(status=Host.Status.OFFLINE).count(),
        "hosts_needing_updates": hosts.filter(packages_pending_updates__gt=0).count(),
        "recent_hosts": hosts.order_by("-updated_at")[:5],
    }
    return render(request, "home.html", context)
