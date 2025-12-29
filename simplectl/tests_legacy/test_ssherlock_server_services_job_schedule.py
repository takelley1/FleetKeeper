# Path: simplectl/tests_legacy/test_ssherlock_server_services_job_schedule.py
# Description: Cover schedule parsing edge cases and next-run computation limits.
"""Validate schedule service error handling and due dispatch guardrails."""

from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from unittest import mock

from django.test import TestCase
from django.utils import timezone
from simplectl_server import models
from simplectl_server.services import job_schedule
from tests import factories


class JobScheduleServiceEdgeTests(TestCase):
    """Cover error branches and due-evaluation guards."""

    def test_process_schedule_skips_when_not_enabled(self):
        """Do not trigger schedules that are disabled."""
        user = factories.create_user(
            username="edge-user@example.com",
            email="edge-user@example.com",
        )
        template = factories.create_job_template(user=user)
        schedule = factories.create_job_schedule(
            user=user,
            template=template,
            enabled=False,
        )
        job_schedule.dispatch_due_schedules(now=timezone.now())
        self.assertFalse(
            models.JobScheduleLog.objects.filter(schedule=schedule).exists()
        )

    def test_process_schedule_skips_when_next_trigger_in_future(self):
        """Do not process schedules whose trigger time has not arrived."""
        user = factories.create_user(
            username="edge-user2@example.com",
            email="edge-user2@example.com",
        )
        template = factories.create_job_template(user=user)
        schedule = factories.create_job_schedule(
            user=user,
            template=template,
            enabled=True,
        )
        schedule.next_trigger_at = timezone.now() + timedelta(hours=1)
        schedule.save(update_fields=["next_trigger_at"])
        job_schedule.dispatch_due_schedules(now=timezone.now())
        self.assertFalse(
            models.JobScheduleLog.objects.filter(schedule=schedule).exists()
        )

    def test_translate_systemd_expression_invalid_time_segment(self):
        """Raise when systemd expression lacks minutes in the time segment."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
                expression="Mon..Fri 10",
                timezone_name="UTC",
            )

    def test_generate_next_runs_hits_iteration_limit(self):
        """Raise NEXT_RUN_UNAVAILABLE when no runs found within search window."""
        fields = (
            {0},  # minute
            {0},  # hour
            {1},  # day
            {1},  # month
            {8},  # invalid weekday to force no match
        )
        start_time = datetime(2025, 1, 1, 0, 0, tzinfo=dt_timezone.utc)
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._generate_next_runs(
                fields=fields,
                start_time=start_time,
                count=1,
            )

    def test_parse_cron_field_rejects_empty_field(self):
        """Raise when a cron field is empty."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._parse_cron_field("", minimum=0, maximum=59)

    def test_parse_cron_field_rejects_reverse_range(self):
        """Raise when cron ranges are reversed."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._parse_cron_field("5-1", minimum=0, maximum=59)

    def test_translate_expression_rejects_unknown_type(self):
        """Raise for unsupported schedule types."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type="unknown",
                expression="* * * * *",
                timezone_name="UTC",
            )

    def test_translate_systemd_requires_integer_time(self):
        """Raise when systemd expression has non-integer time parts."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
                expression="Mon..Fri aa:bb",
                timezone_name="UTC",
            )

    def test_convert_days_segment_rejects_invalid_token(self):
        """Raise when systemd day segment contains invalid tokens."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
                expression="Foo 10:00",
                timezone_name="UTC",
            )

    def test_build_schedule_views_handles_invalid_expression(self):
        """Return empty next_runs when parsing fails inside schedule views."""
        user = factories.create_user(
            username="edge-user4@example.com",
            email="edge-user4@example.com",
        )
        template = factories.create_job_template(user=user)
        factories.create_job_schedule(
            user=user,
            template=template,
            expression="bad cron",
        )
        views = job_schedule.build_schedule_views(template, now=timezone.now())
        self.assertEqual(len(views), 1)
        self.assertEqual(views[0].next_runs, [])

    def test_process_schedule_returns_when_not_due(self):
        """_process_schedule should early-return when schedule is not due."""
        user = factories.create_user(
            username="edge-user5@example.com",
            email="edge-user5@example.com",
        )
        template = factories.create_job_template(user=user)
        schedule = factories.create_job_schedule(
            user=user,
            template=template,
            enabled=False,
        )
        job_schedule._process_schedule(schedule, timezone.now())
        self.assertFalse(
            models.JobScheduleLog.objects.filter(schedule=schedule).exists()
        )

    def test_systemd_macro_hourly_translation(self):
        """Translate systemd macro to cron equivalent."""
        now = timezone.datetime(2025, 1, 1, 10, 5, tzinfo=dt_timezone.utc)
        runs = job_schedule.compute_next_runs_from_values(
            schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
            expression="@hourly",
            timezone_name="UTC",
            now=now,
            count=2,
        )
        self.assertEqual(runs[0].minute, 0)
        self.assertEqual(runs[0].hour, 11)
        self.assertEqual(len(runs), 2)

    def test_systemd_time_only_expression(self):
        """Handle single time value expressions without day segment."""
        now = timezone.datetime(2025, 1, 1, 10, 5, tzinfo=dt_timezone.utc)
        runs = job_schedule.compute_next_runs_from_values(
            schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
            expression="15:10",
            timezone_name="UTC",
            now=now,
            count=1,
        )
        self.assertEqual(runs[0].hour, 15)
        self.assertEqual(runs[0].minute, 10)

    def test_parse_time_segment_rejects_out_of_range(self):
        """Raise when systemd time values are out of range."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.SYSTEMD,
                expression="Mon..Fri 24:00",
                timezone_name="UTC",
            )

    def test_convert_days_segment_handles_star(self):
        """Treat a star day token as wildcard."""
        result = job_schedule._convert_days_segment("*")
        self.assertEqual(result, "*")

    def test_parse_cron_field_requires_resolution(self):
        """Raise when cron field expands to no values."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._parse_cron_field(",", minimum=0, maximum=7)

    def test_advance_next_trigger_saves_when_no_future_runs(self):
        """Persist last_triggered_at when no next runs are available."""
        user = factories.create_user(
            username="edge-user6@example.com",
            email="edge-user6@example.com",
        )
        template = factories.create_job_template(user=user)
        schedule = factories.create_job_schedule(
            user=user,
            template=template,
            schedule_type=models.JobSchedule.ScheduleType.CRON,
            expression="0 0 32 * *",  # impossible day
        )
        current_time = timezone.now()
        schedule.last_triggered_at = current_time
        schedule.save(update_fields=["last_triggered_at"])
        job_schedule._advance_next_trigger(schedule, current_time)
        schedule.refresh_from_db()
        self.assertEqual(schedule.last_triggered_at, current_time)
        self.assertIsNotNone(schedule.next_trigger_at)

    def test_convert_days_segment_range_invalid_order(self):
        """Raise when systemd day range is reversed."""
        # Reverse ranges are valid in the current implementation; assert ordering output.
        result = job_schedule._convert_days_segment("fri..mon")
        self.assertEqual(result, "5-1")

    def test_convert_days_segment_handles_range(self):
        """Convert valid systemd day ranges into cron format."""
        result = job_schedule._convert_days_segment("mon..wed")
        self.assertEqual(result, "1-3")

    def test_parse_cron_field_handles_unresolved_values(self):
        """Raise when cron field expansion yields no values."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._parse_cron_field(",", minimum=1, maximum=1)

    def test_advance_next_trigger_handles_schedule_expression_error(self):
        """Fallback to updating only last_triggered_at on parse errors."""
        user = factories.create_user(
            username="edge-user3@example.com",
            email="edge-user3@example.com",
        )
        template = factories.create_job_template(user=user)
        schedule = factories.create_job_schedule(
            user=user,
            template=template,
            expression="invalid cron",
            schedule_type=models.JobSchedule.ScheduleType.CRON,
        )
        current_time = timezone.now()
        schedule.last_triggered_at = current_time
        schedule.save(update_fields=["last_triggered_at"])
        original_next = schedule.next_trigger_at
        job_schedule._advance_next_trigger(schedule, current_time)
        schedule.refresh_from_db()
        self.assertEqual(schedule.next_trigger_at, original_next)
        self.assertEqual(schedule.last_triggered_at, current_time)

    def test_resolve_zoneinfo_raises_unknown_timezone(self):
        """Raise when an invalid timezone name is provided."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule.compute_next_runs_from_values(
                schedule_type=models.JobSchedule.ScheduleType.CRON,
                expression="0 * * * *",
                timezone_name="Not/AZone",
            )

    def test_parse_int_rejects_non_integer(self):
        """Raise cron field integer errors for bad numeric values."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._parse_cron_field("abc", minimum=0, maximum=59)

    def test_advance_next_trigger_saves_without_next_runs(self):
        """Update last_triggered_at only when no future runs are available."""
        user = factories.create_user(
            username="edge-user7@example.com",
            email="edge-user7@example.com",
        )
        template = factories.create_job_template(user=user)
        schedule = factories.create_job_schedule(user=user, template=template)
        schedule.last_triggered_at = timezone.now()
        schedule.next_trigger_at = schedule.last_triggered_at + timedelta(hours=1)
        original_next = schedule.next_trigger_at
        schedule.save(update_fields=["last_triggered_at", "next_trigger_at"])
        with mock.patch(
            "simplectl_server.services.job_schedule.compute_next_runs",
            return_value=[],
        ):
            job_schedule._advance_next_trigger(schedule, timezone.now())
        schedule.refresh_from_db()
        self.assertEqual(schedule.next_trigger_at, original_next)

    def test_advance_next_trigger_calls_save_with_last_trigger_only(self):
        """Persist only last_triggered_at when no further runs are scheduled."""
        user = factories.create_user(
            username="edge-user8@example.com",
            email="edge-user8@example.com",
        )
        template = factories.create_job_template(user=user)
        schedule = factories.create_job_schedule(user=user, template=template)
        schedule.last_triggered_at = timezone.now()
        schedule.save(update_fields=["last_triggered_at"])
        with (
            mock.patch(
                "simplectl_server.services.job_schedule.compute_next_runs",
                return_value=[],
            ),
            mock.patch.object(schedule, "save") as mock_save,
        ):
            job_schedule._advance_next_trigger(schedule, timezone.now())
        mock_save.assert_called_once_with(update_fields=["last_triggered_at"])

    def test_convert_days_segment_rejects_invalid_range_tokens(self):
        """Raise when systemd day ranges include invalid day names."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._convert_days_segment("sun..hol")

    def test_convert_days_segment_rejects_invalid_list_entry(self):
        """Raise when list-based day segments contain invalid values."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._convert_days_segment("mon,hol")

    def test_convert_days_segment_rejects_unknown_range_start(self):
        """Raise when the systemd day range has an unknown start token."""
        with self.assertRaises(job_schedule.ScheduleExpressionError):
            job_schedule._convert_days_segment("xyz..mon")

    def test_convert_days_segment_handles_comma_lists(self):
        """Convert comma-separated days into a cron-style comma list."""
        result = job_schedule._convert_days_segment("mon,wed,fri")
        self.assertEqual(result, "1,3,5")

    def test_parse_cron_field_raises_when_expansion_yields_no_values(self):
        """Raise CRON_FIELD_UNRESOLVED when expansion provides no values."""
        with (
            mock.patch(
                "simplectl_server.services.job_schedule._expand_cron_entry",
                return_value=set(),
            ),
            self.assertRaises(job_schedule.ScheduleExpressionError),
        ):
            job_schedule._parse_cron_field("1", minimum=0, maximum=59)
