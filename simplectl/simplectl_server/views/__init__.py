# Path: simplectl/simplectl_server/views/__init__.py
# Description: Expose Simplectl view handlers.
"""Aggregate view exports for Simplectl."""

from simplectl_server.views.account import (
    account,
    delete_account,
    rotate_enrollment_token,
    signup,
    update_email,
    update_password,
)
from simplectl_server.views.agent_api import (
    ack_job,
    append_job_log,
    complete_job,
    heartbeat,
    ingest_metrics,
    poll_job,
    register_agent,
)
from simplectl_server.views.dashboard import home, landing
from simplectl_server.views.hosts import (
    run_host_command,
    update_host_packages,
    view_host,
)
from simplectl_server.views.jobs import view_job
from simplectl_server.views.object_crud import (
    ObjectCreateView,
    ObjectDeleteView,
    ObjectListView,
    ObjectUpdateView,
)

__all__ = [
    "ObjectCreateView",
    "ObjectDeleteView",
    "ObjectListView",
    "ObjectUpdateView",
    "account",
    "ack_job",
    "append_job_log",
    "complete_job",
    "delete_account",
    "heartbeat",
    "home",
    "ingest_metrics",
    "landing",
    "poll_job",
    "register_agent",
    "rotate_enrollment_token",
    "run_host_command",
    "signup",
    "update_email",
    "update_host_packages",
    "update_password",
    "view_host",
    "view_job",
]
