# Path: simplectl/tests_legacy/test_ssherlock_server_views_job_schedules.py
# Description: Verify job schedule creation UI and navbar visibility.
"""Ensure job schedule pages render and create schedules successfully."""

from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from simplectl_server import models
from simplectl_server.services import job_schedule
from tests import factories


class JobScheduleViewTests(TestCase):
    """Validate job schedule creation flows and navigation."""

    def setUp(self):
        """Authenticate a user and seed a job template."""
        self.user = factories.create_user(
            username="scheduler-nav@example.com",
            email="scheduler-nav@example.com",
        )
        self.client.force_login(self.user)
        self.template = factories.create_job_template(user=self.user)

    def test_navbar_shows_job_schedules_link(self):
        """Ensure authenticated navigation exposes the schedules button."""
        response = self.client.get(reverse("job_template_list"))
        self.assertEqual(response.status_code, 200)
        schedules_url = reverse("job_schedule_list")
        self.assertContains(response, schedules_url)
        self.assertContains(response, "Job Schedules")

    def test_empty_schedule_list_shows_call_to_action(self):
        """Render an empty state prompting schedule creation."""
        response = self.client.get(reverse("job_schedule_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Job Schedules")
        self.assertContains(response, "trigger Job Templates")

    def test_schedule_list_handles_schedule_parse_errors(self):
        """Gracefully handle expression parsing and frequency errors."""
        factories.create_job_schedule(user=self.user, template=self.template)
        factories.create_job_schedule(user=self.user, template=self.template)
        with mock.patch(
            "simplectl_server.views.job_schedules.job_schedule.compute_next_runs",
            side_effect=[
                job_schedule.ScheduleExpressionError("bad expr"),
                job_schedule.ScheduleFrequencyError(),
            ],
        ):
            response = self.client.get(reverse("job_schedule_list"))
        self.assertEqual(response.status_code, 200)
        schedule_rows = response.context["schedule_rows"]
        self.assertEqual(len(schedule_rows), 2)
        for _, next_runs in schedule_rows:
            self.assertEqual(next_runs, [])
        self.assertContains(response, "Add Job Schedule")

    def test_create_job_schedule_from_form(self):
        """Create a schedule via the dedicated creation page."""
        response = self.client.get(reverse("job_schedule_create"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Select the Job Template this schedule will trigger."
        )
        self.assertContains(
            response,
            f'action="{reverse("job_schedule_create")}"',
        )
        self.assertContains(response, "Cron (e.g. 0 2 * * *)")
        payload = {
            "template": str(self.template.id),
            "name": "Nightly run",
            "schedule_type": models.JobSchedule.ScheduleType.CRON,
            "expression": "0 2 * * *",
            "timezone": "UTC",
            "enabled": "on",
        }
        response = self.client.post(
            reverse("job_schedule_create"),
            payload,
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        schedule = models.JobSchedule.objects.get(template=self.template)
        self.assertEqual(schedule.name, "Nightly run")
        self.assertIsNotNone(schedule.next_trigger_at)

    def test_job_schedule_create_uses_shared_add_template(self):
        """Render the Job Schedule form via the shared add-object template."""
        response = self.client.get(reverse("job_schedule_create"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "objects/add_object.html")


class JobSchedulePrerequisiteTests(TestCase):
    """Ensure job schedule creation surfaces missing template prerequisites."""

    def setUp(self):
        """Authenticate a user without any job templates."""
        self.user = factories.create_user(
            username="scheduler-missing-template@example.com",
            email="scheduler-missing-template@example.com",
        )
        self.client.force_login(self.user)
        self.template = factories.create_job_template(user=self.user)

    def test_add_job_schedule_requires_job_templates(self):
        """Show a warning when no Job Templates exist for the user."""
        models.JobTemplate.objects.filter(user=self.user).delete()
        response = self.client.get(reverse("job_schedule_create"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "objects/add_object.html")
        self.assertContains(
            response,
            "No Job Templates have been created yet. Please create at least one Job Template before creating a Job Schedule.",
        )

    def test_job_schedule_list_rows_click_to_edit(self):
        """Ensure schedule rows navigate to the edit page."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(reverse("job_schedule_list"))
        edit_url = reverse("job_schedule_edit", args=[schedule.id])
        self.assertContains(response, f"window.location='{edit_url}'")

    def test_job_schedule_list_renders_datatable_markup(self):
        """Render the schedule list table with DataTables assets for sorting."""
        factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(reverse("job_schedule_list"))
        self.assertContains(response, 'id="job_schedule_list_table"')
        self.assertContains(response, "scripts/object_list.js")
        self.assertNotContains(response, "Timezone</th>")
        self.assertContains(response, "Creation")

    def test_job_schedule_list_includes_toggle_button(self):
        """Display a toggle button for enabling or disabling schedules."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(reverse("job_schedule_list"))
        toggle_url = reverse("job_schedule_toggle", args=[schedule.id])
        self.assertContains(response, toggle_url)
        self.assertContains(response, 'data-testid="toggle-job_schedule-')

    def test_job_schedule_list_exposes_history_action(self):
        """Ensure schedule rows provide a history link to template activity."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(reverse("job_schedule_list"))
        history_url = reverse("job_schedule_history", args=[schedule.id])
        self.assertContains(response, history_url)
        self.assertContains(response, f"job-schedule-history-{schedule.id}")

    def test_job_schedule_history_page_shows_logs(self):
        """Render the schedule history view with recent log entries."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        models.JobScheduleLog.objects.create(
            schedule=schedule,
            template=self.template,
            status=models.JobScheduleLog.Status.TRIGGERED,
            triggered_at=timezone.now(),
            reason="Dispatched normally.",
        )
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, schedule.name)
        self.assertContains(response, "Dispatched normally.")

    def test_job_schedule_history_page_renders_when_no_logs(self):
        """Show an empty state when no history exists."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No schedule history recorded yet.")
        self.assertContains(response, schedule.name)

    def test_job_schedule_history_requires_ownership(self):
        """Deny access to another user's schedule history."""
        other_user = factories.create_user(
            username="other@example.com",
            email="other@example.com",
        )
        foreign_template = factories.create_job_template(user=other_user)
        foreign_schedule = factories.create_job_schedule(
            user=other_user,
            template=foreign_template,
        )
        response = self.client.get(
            reverse("job_schedule_history", args=[foreign_schedule.id]),
        )
        self.assertEqual(response.status_code, 404)

    def test_job_schedule_history_shows_skipped_logs(self):
        """Display skipped log entries with reasons."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        models.JobScheduleLog.objects.create(
            schedule=schedule,
            template=self.template,
            status=models.JobScheduleLog.Status.SKIPPED,
            triggered_at=timezone.now(),
            reason="Template has running jobs.",
        )
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Skipped")
        self.assertContains(response, "Template has running jobs.")

    def test_job_schedule_history_limits_to_latest_twenty_logs(self):
        """Show only the most recent twenty schedule logs."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        for index in range(25):
            models.JobScheduleLog.objects.create(
                schedule=schedule,
                template=self.template,
                status=models.JobScheduleLog.Status.TRIGGERED,
                triggered_at=timezone.now() - timedelta(minutes=index),
                reason=f"Log {index}",
            )
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Log 0")
        self.assertContains(response, "Log 19")
        self.assertNotContains(response, "Log 20")
        self.assertNotContains(response, "Log 24")

    def test_job_schedule_history_disabled_schedule_and_no_runs(self):
        """Render disabled badge and empty run message when schedule invalid."""
        schedule = factories.create_job_schedule(
            user=self.user,
            template=self.template,
            enabled=False,
            expression="invalid",
        )
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Disabled")
        self.assertContains(response, "No upcoming runs available")

    def test_job_schedule_history_links_to_job_when_present(self):
        """Show a link to the dispatched job when the log references one."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        job = factories.create_job(user=self.user, job_template=self.template)
        models.JobScheduleLog.objects.create(
            schedule=schedule,
            template=self.template,
            status=models.JobScheduleLog.Status.TRIGGERED,
            triggered_at=timezone.now(),
            reason="Dispatched normally.",
            job=job,
        )
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        view_job_url = reverse("view_job", args=[job.id])
        self.assertContains(response, view_job_url)

    def test_job_schedule_history_requires_authentication(self):
        """Redirect unauthenticated users to login when viewing history."""
        self.client.logout()
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        login_url = f"/accounts/login/?next=/job_schedules/{schedule.id}/history"
        self.assertRedirects(response, login_url)

    def test_job_schedule_history_shows_enabled_badge(self):
        """Display enabled status on the history page."""
        schedule = factories.create_job_schedule(
            user=self.user,
            template=self.template,
            enabled=True,
        )
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enabled")

    def test_job_schedule_history_orders_logs_newest_first(self):
        """Render logs in reverse chronological order."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        models.JobScheduleLog.objects.create(
            schedule=schedule,
            template=self.template,
            status=models.JobScheduleLog.Status.TRIGGERED,
            triggered_at=timezone.now() - timedelta(hours=1),
            reason="Older entry",
        )
        models.JobScheduleLog.objects.create(
            schedule=schedule,
            template=self.template,
            status=models.JobScheduleLog.Status.TRIGGERED,
            triggered_at=timezone.now(),
            reason="Newer entry",
        )
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        content = response.content.decode()
        self.assertLess(content.index("Newer entry"), content.index("Older entry"))

    def test_job_schedule_history_link_stops_row_navigation(self):
        """History link should include stopPropagation to avoid row clicks."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(reverse("job_schedule_list"))
        self.assertContains(
            response,
            f'data-testid="job-schedule-history-{schedule.id}"',
        )
        self.assertIn(
            'onclick="event.stopPropagation();"',
            response.content.decode(),
        )

    def test_job_schedule_toggle_flips_enabled_state(self):
        """POSTing to the toggle endpoint switches enabled status."""
        schedule = factories.create_job_schedule(
            user=self.user,
            template=self.template,
            enabled=True,
        )
        toggle_url = reverse("job_schedule_toggle", args=[schedule.id])
        response = self.client.post(toggle_url, follow=True)
        self.assertEqual(response.status_code, 200)
        schedule.refresh_from_db()
        self.assertFalse(schedule.enabled)

    def test_job_schedule_edit_updates_schedule(self):
        """Edit a schedule and persist changes."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        edit_url = reverse("job_schedule_edit", args=[schedule.id])
        response = self.client.post(
            edit_url,
            {
                "template": str(self.template.id),
                "name": "Updated name",
                "schedule_type": models.JobSchedule.ScheduleType.CRON,
                "expression": "0 2 * * *",
                "timezone": "UTC",
                "enabled": "on",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        schedule.refresh_from_db()
        self.assertEqual(schedule.name, "Updated name")

    def test_job_schedule_edit_submit_label(self):
        """Ensure editing a schedule shows a Save Changes button."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(reverse("job_schedule_edit", args=[schedule.id]))
        self.assertContains(
            response,
            '<button type="submit"\n                  class="inline-flex items-center rounded-lg border border-white/10 bg-green-600/20 px-4 py-2 text-sm font-semibold text-green-200 transition hover:bg-green-600/30 focus:outline-none focus-visible:ring-2 focus-visible:ring-green-500/60"\n                  data-testid="job_schedule-add-submit">\n            \n              Save Changes\n            \n          </button>',
            html=True,
        )

    def test_job_schedule_list_shows_delete_action(self):
        """Ensure schedules have a delete action in the list table."""
        schedule = factories.create_job_schedule(user=self.user, template=self.template)
        response = self.client.get(reverse("job_schedule_list"))
        delete_url = reverse("delete_object", args=["job_schedule", schedule.id])
        self.assertContains(response, delete_url)
        self.assertContains(response, "Delete")
