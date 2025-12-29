# Path: simplectl/simplectl_server/urls.py
# Description: Map Simplectl server routes to Django view handlers.
"""All Django URLs for the Simplectl server application."""

from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from simplectl_server import views
from simplectl_server.views.object_crud import (
    ObjectCreateView,
    ObjectDeleteView,
    ObjectListView,
    ObjectUpdateView,
)

urlpatterns = [
    path("", views.landing, name="landing"),
    path("home", views.home, name="home"),
    path("account/", views.account, name="account"),
    path("account/update-email", views.update_email, name="update_email"),
    path("account/update-password", views.update_password, name="update_password"),
    path("account/delete", views.delete_account, name="delete_account"),
    path(
        "account/rotate-token",
        views.rotate_enrollment_token,
        name="rotate_enrollment_token",
    ),
    path("signup/", views.signup, name="signup"),
    path(
        "accounts/login/",
        LoginView.as_view(template_name="login.html"),
        name="login",
    ),
    path("accounts/logout/", LogoutView.as_view(next_page="/"), name="logout"),
    path("add/<str:model_type>", ObjectCreateView.as_view(), name="add_object"),
    path(
        "edit/<str:model_type>/<str:uuid>",
        ObjectUpdateView.as_view(),
        name="edit_object",
    ),
    path(
        "delete/<str:model_type>/<str:uuid>",
        ObjectDeleteView.as_view(),
        name="delete_object",
    ),
    path(
        "hosts",
        ObjectListView.as_view(model_type="host"),
        name="host_list",
    ),
    path(
        "host_group_list",
        ObjectListView.as_view(model_type="host_group"),
        name="host_group_list",
    ),
    path("hosts/<str:hostname>", views.view_host, name="view_host"),
    path(
        "hosts/<str:hostname>/command",
        views.run_host_command,
        name="run_host_command",
    ),
    path(
        "hosts/<str:hostname>/packages",
        views.update_host_packages,
        name="update_host_packages",
    ),
    path("jobs/<uuid:job_id>", views.view_job, name="view_job"),
    path("api/agents/register", views.register_agent, name="register_agent"),
    path("api/agents/heartbeat", views.heartbeat, name="agent_heartbeat"),
    path("api/agents/metrics", views.ingest_metrics, name="agent_metrics"),
    path("api/agents/jobs/poll", views.poll_job, name="agent_poll_job"),
    path("api/agents/jobs/<uuid:job_id>/ack", views.ack_job, name="agent_ack_job"),
    path(
        "api/agents/jobs/<uuid:job_id>/logs",
        views.append_job_log,
        name="agent_job_logs",
    ),
    path(
        "api/agents/jobs/<uuid:job_id>/complete",
        views.complete_job,
        name="agent_complete_job",
    ),
]
