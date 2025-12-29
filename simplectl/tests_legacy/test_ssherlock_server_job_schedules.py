# Path: simplectl/tests_legacy/test_ssherlock_server_job_schedules.py
# Description: Validate job template scheduling, dispatch rules, and schedule visibility.
"""Ensure job template schedules trigger correctly and surface history."""

from datetime import timedelta
from datetime import timezone as dt_timezone

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from simplectl_server import models
from simplectl_server.models import Job
from simplectl_server.services import credit_ledger, job_schedule
from tests import factories


class JobScheduleServiceTests(TestCase):
    """Validate schedule dispatch behavior and guardrails."""

    def setUp(self):
        """Create shared user, template, and wallet credit."""
        self.user = factories.create_user(
            username="scheduler@example.com",
            email="scheduler@example.com",
        )
        self.target_host = factories.create_target_host(user=self.user)
        self.template = factories.create_job_template(
            user=self.user,
            target_hosts=[self.target_host],
            instructions="Schedule test instructions.",
        )
        credit_ledger.credit_wallet(
            user=self.user,
            amount=10,
            reason="Schedule tests",
        )

    def test_due_schedule_triggers_template_and_logs_history(self):
        """Run due schedules and log the dispatch metadata."""
        schedule = models.JobSchedule.objects.create(
            user=self.user,
            template=self.template,
            name="Hourly run",
            schedule_type=models.JobSchedule.ScheduleType.CRON,
            expression="0 * * * *",
            timezone="UTC",
            next_trigger_at=timezone.now() - timedelta(minutes=1),
            enabled=True,
        )

        call_command("run_job_schedules")

        jobs = Job.objects.filter(user=self.user, job_template=self.template)
        self.assertEqual(jobs.count(), 1)
        schedule.refresh_from_db()
        log_entry = models.JobScheduleLog.objects.get(schedule=schedule)
        self.assertEqual(log_entry.status, models.JobScheduleLog.Status.TRIGGERED)
        self.assertIsNotNone(log_entry.job)
        self.assertGreater(schedule.next_trigger_at, timezone.now())

    def test_schedule_skips_when_template_job_running(self):
        """Skip dispatching when any job from the template is still running."""
        running_job = factories.create_job(
            user=self.user,
            status=Job.Status.RUNNING,
            target_hosts=[self.target_host],
            job_template=self.template,
        )
        schedule = models.JobSchedule.objects.create(
            user=self.user,
            template=self.template,
            name="Hourly run",
            schedule_type=models.JobSchedule.ScheduleType.CRON,
            expression="0 * * * *",
            timezone="UTC",
            next_trigger_at=timezone.now() - timedelta(minutes=1),
            enabled=True,
        )

        call_command("run_job_schedules")

        jobs = Job.objects.filter(user=self.user, job_template=self.template).exclude(
            pk=running_job.pk,
        )
        self.assertEqual(jobs.count(), 0)
        log_entry = models.JobScheduleLog.objects.get(schedule=schedule)
        self.assertEqual(log_entry.status, models.JobScheduleLog.Status.SKIPPED)
        self.assertIn("running", log_entry.reason.lower())

    def test_schedule_respects_one_hour_run_window(self):
        """Prevent dispatches when the template ran less than an hour ago."""
        recent_job = factories.create_job(
            user=self.user,
            status=Job.Status.COMPLETED,
            target_hosts=[self.target_host],
            job_template=self.template,
        )
        recent_job.created_at = timezone.now() - timedelta(minutes=30)
        recent_job.save(update_fields=["created_at"])
        schedule = models.JobSchedule.objects.create(
            user=self.user,
            template=self.template,
            name="Frequent run",
            schedule_type=models.JobSchedule.ScheduleType.CRON,
            expression="0 */2 * * *",
            timezone="UTC",
            next_trigger_at=timezone.now() - timedelta(minutes=1),
            enabled=True,
        )

        call_command("run_job_schedules")

        jobs = Job.objects.filter(user=self.user, job_template=self.template).exclude(
            pk=recent_job.pk,
        )
        self.assertEqual(jobs.count(), 0)
        log_entry = models.JobScheduleLog.objects.get(schedule=schedule)
        self.assertEqual(log_entry.status, models.JobScheduleLog.Status.SKIPPED)
        self.assertIn("hour", log_entry.reason.lower())

    def test_schedule_history_surfaces_trigger_log_after_dispatch(self):
        """Show the trigger log on the schedule history page after dispatch."""
        schedule = models.JobSchedule.objects.create(
            user=self.user,
            template=self.template,
            name="Hourly run",
            schedule_type=models.JobSchedule.ScheduleType.CRON,
            expression="0 * * * *",
            timezone="UTC",
            next_trigger_at=timezone.now() - timedelta(minutes=1),
            enabled=True,
        )

        call_command("run_job_schedules")

        self.client.force_login(self.user)
        response = self.client.get(
            reverse("job_schedule_history", args=[schedule.id]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Triggered")
        self.assertContains(response, "Triggered by schedule.")
        self.assertContains(response, schedule.name)


class JobScheduleTemplateViewTests(TestCase):
    """Ensure job template detail surfaces schedule previews and logs."""

    def setUp(self):
        """Create user, template, schedule, and logs for rendering."""
        self.user = factories.create_user(
            username="viewer@example.com",
            email="viewer@example.com",
        )
        self.client.force_login(self.user)
        self.template = factories.create_job_template(
            user=self.user,
            instructions="View schedule instructions.",
        )
        self.schedule = models.JobSchedule.objects.create(
            user=self.user,
            template=self.template,
            name="Morning run",
            schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
            expression="Mon..Fri 07:30",
            timezone="UTC",
            next_trigger_at=timezone.now(),
            enabled=True,
        )
        models.JobScheduleLog.objects.create(
            schedule=self.schedule,
            template=self.template,
            status=models.JobScheduleLog.Status.TRIGGERED,
            triggered_at=timezone.now() - timedelta(days=1),
            reason="Dispatched normally.",
        )
        models.JobScheduleLog.objects.create(
            schedule=self.schedule,
            template=self.template,
            status=models.JobScheduleLog.Status.SKIPPED,
            triggered_at=timezone.now() - timedelta(hours=2),
            reason="Template has running jobs.",
        )

    def test_template_view_shows_history_and_next_triggers(self):
        """Render schedule history and upcoming triggers for the template."""
        response = self.client.get(
            reverse("view_job_template", args=[self.template.id]),
        )
        self.assertEqual(response.status_code, 200)
        schedule_views = response.context["schedule_views"]
        self.assertEqual(len(schedule_views), 1)
        self.assertEqual(schedule_views[0].schedule, self.schedule)
        self.assertGreaterEqual(len(schedule_views[0].next_runs), 3)
        self.assertContains(response, "Morning run")
        self.assertContains(response, "running jobs")

    def test_template_view_excludes_header_actions(self):
        """Ensure the template detail omits the header CTA bar."""
        response = self.client.get(
            reverse("view_job_template", args=[self.template.id]),
        )
        self.assertNotContains(response, 'data-testid="run-template-button"')
        self.assertNotContains(response, "Add Job Schedule")
        self.assertNotContains(response, "Back to Templates")


class JobScheduleParsingTests(TestCase):
    """Validate cron and systemd schedule parsing and validation."""

    def test_cron_parsing_returns_next_runs(self):
        """Compute upcoming runs for a valid cron expression."""
        base_time = timezone.datetime(2025, 1, 1, 1, 15, tzinfo=dt_timezone.utc)
        runs = job_schedule.compute_next_runs_from_values(
            schedule_type=models.JobSchedule.ScheduleType.CRON,
            expression="0 2 * * *",
            timezone_name="UTC",
            now=base_time,
            count=3,
        )
        expected = [
            timezone.datetime(2025, 1, 1, 2, 0, tzinfo=dt_timezone.utc),
            timezone.datetime(2025, 1, 2, 2, 0, tzinfo=dt_timezone.utc),
            timezone.datetime(2025, 1, 3, 2, 0, tzinfo=dt_timezone.utc),
        ]
        self.assertEqual(runs, expected)

    def test_systemd_parsing_returns_weekday_runs(self):
        """Compute upcoming runs for a systemd-style expression."""
        base_time = timezone.datetime(
            2025, 1, 6, 6, 0, tzinfo=dt_timezone.utc
        )  # Monday
        runs = job_schedule.compute_next_runs_from_values(
            schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
            expression="Mon..Fri 07:30",
            timezone_name="UTC",
            now=base_time,
            count=3,
        )
        expected = [
            timezone.datetime(2025, 1, 6, 7, 30, tzinfo=dt_timezone.utc),
            timezone.datetime(2025, 1, 7, 7, 30, tzinfo=dt_timezone.utc),
            timezone.datetime(2025, 1, 8, 7, 30, tzinfo=dt_timezone.utc),
        ]
        self.assertEqual(runs, expected)

    def test_cron_parsing_rejects_invalid_expression(self):
        """Raise an error when the cron expression is malformed."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.CRON,
                expression="0 0 0",
                timezone_name="UTC",
            )

    def test_frequency_validation_blocks_sub_hour_schedules(self):
        """Enforce the minimum one-hour spacing between triggers."""
        with self.assertRaises(job_schedule.ScheduleFrequencyError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.CRON,
                expression="*/30 * * * *",
                timezone_name="UTC",
            )

    def test_systemd_translation_rejects_invalid_day(self):
        """Raise when a systemd expression includes an invalid day token."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
                expression="Funday 10:00",
                timezone_name="UTC",
            )

    def test_systemd_translation_requires_time_segment(self):
        """Raise when a systemd expression omits the time segment."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
                expression="Mon..Fri",
                timezone_name="UTC",
            )
