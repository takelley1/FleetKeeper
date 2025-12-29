# Path: simplectl/tests_legacy/test_ssherlock_server_forms_job_and_security.py
# Description: Validate Simplectl job and security profile forms.
"""Job and security form tests for Simplectl."""

from unittest import mock

from django import forms
from django.test import TestCase
from django.utils import timezone
from simplectl_server import forms as server_forms
from simplectl_server.forms import JobForm, JobScheduleForm, SecurityProfileForm
from simplectl_server.models import Job, JobSchedule
from simplectl_server.services import job_schedule
from tests import factories


class TestJobForm(TestCase):
    """Test suite for the `JobForm`."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            email="testuser@example.com",
            username="testuser@example.com",
        )
        self.credential = factories.create_credential(
            credential_name="Test",
            username="Admin",
            password="password",
            user=self.user,
        )
        self.llm_api = factories.create_llm_api(
            base_url="https://api.example.com",
            api_key="apikey",
            user=self.user,
        )
        self.bastion_host = factories.create_bastion_host(
            hostname="bastion.example.com",
            user=self.user,
            port=22,
        )
        self.target_host1 = factories.create_target_host(
            hostname="target1.example.com",
            user=self.user,
            port=22,
        )
        self.target_host2 = factories.create_target_host(
            hostname="target2.example.com",
            user=self.user,
            port=22,
        )
        self.security_profile = factories.create_security_profile(
            user=self.user,
            name="Ops Restrictions",
            rules="Prefer read-only commands.",
        )

    def test_toggle_enabled_when_bastion_fields_submitted(self):
        """Ensure bastion toggle auto-enables when dependent fields posted."""
        form = JobForm(
            data={
                "instructions": "Do something",
                "target_host": [str(self.target_host1.id)],
                "bastion_host": str(self.bastion_host.id),
                "credentials_for_bastion_host": str(self.credential.id),
            },
        )
        self.assertEqual(form.data[form.add_prefix("include_bastion_host")], "on")

    def test_toggle_initialises_from_instance_bastion(self):
        """Ensure edit forms pre-check the bastion toggle when instance has host."""
        job = factories.create_job(
            user=self.user,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            target_hosts=[self.target_host1],
            instructions="With bastion",
        )
        form = JobForm(instance=job)
        self.assertTrue(form.fields["include_bastion_host"].initial)

    def test_job_form_includes_optional_security_profile(self):
        """Ensure the job form includes an optional security profile."""
        form = JobForm()
        self.assertIn("security_profile", form.fields)
        self.assertFalse(form.fields["security_profile"].required)

    def test_job_form_exposes_max_steps_with_default(self):
        """Ensure the job form surfaces the max-steps field with a sensible default."""
        form = JobForm()
        field = form.fields["max_steps"]
        self.assertEqual(field.initial, Job.DEFAULT_MAX_STEPS)
        self.assertEqual(field.min_value, 1)

    def test_bastion_toggle_includes_entire_form_scope(self):
        """Ensure HTMX submits every field plus CSRF data when toggling bastion mode."""
        form = JobForm()
        hx_include = form.fields["include_bastion_host"].widget.attrs.get("hx-include")
        self.assertIsNotNone(hx_include)
        self.assertIn("[data-object-form='true'] input", hx_include)
        self.assertIn("[data-object-form='true'] select", hx_include)
        self.assertIn("[data-object-form='true'] textarea", hx_include)

    def test_max_steps_widget_uses_dark_theme_styles(self):
        """Ensure the max-steps field renders with the dark theme styles."""
        form = JobForm()
        widget_classes = form.fields["max_steps"].widget.attrs.get("class", "")
        self.assertIn("bg-gray-700", widget_classes)
        self.assertIn("text-white", widget_classes)

    def test_job_form_rejects_invalid_max_steps(self):
        """Ensure the job form enforces a positive max-steps value."""
        form_data = {
            "llm_api": self.llm_api.id,
            "bastion_host": "",
            "credentials_for_bastion_host": "",
            "target_host": [self.target_host1.id],
            "credentials_for_target_host": self.credential.id,
            "instructions": "Collect metrics",
            "max_steps": 0,
        }
        form = JobForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Ensure this value is greater than or equal to 1.",
            form.errors["max_steps"],
        )

    def test_job_form_accepts_security_profile_selection(self):
        """Ensure the job form accepts a security profile selection."""
        form_data = {
            "llm_api": self.llm_api.id,
            "bastion_host": "",
            "credentials_for_bastion_host": "",
            "target_host": [self.target_host1.id],
            "credentials_for_target_host": self.credential.id,
            "instructions": "Collect metrics",
            "security_profile": self.security_profile.id,
        }
        form = JobForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["security_profile"], self.security_profile)

    def test_job_form_allows_missing_security_profile(self):
        """Ensure the job form allows a missing security profile."""
        form_data = {
            "llm_api": self.llm_api.id,
            "bastion_host": "",
            "credentials_for_bastion_host": "",
            "target_host": [self.target_host1.id],
            "credentials_for_target_host": self.credential.id,
            "instructions": "Collect metrics",
        }
        form = JobForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_job_form_populates_hosts_from_group_when_none_selected(self):
        """Ensure selecting a host group fills the target_host field when empty."""
        group = factories.create_target_host_group(
            user=self.user,
            target_hosts=[self.target_host1, self.target_host2],
        )
        form_data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host_group": [group.id],
            "instructions": "Group only job",
        }
        form = JobForm(data=form_data)

        self.assertTrue(form.is_valid())
        cleaned_hosts = list(form.cleaned_data["target_host"])
        self.assertEqual(len(cleaned_hosts), 2)
        self.assertIn(self.target_host1, cleaned_hosts)
        self.assertIn(self.target_host2, cleaned_hosts)

    def test_job_form_respects_manual_host_selection_when_group_present(self):
        """Ensure explicit host selections override group defaults."""
        group = factories.create_target_host_group(
            user=self.user,
            target_hosts=[self.target_host1, self.target_host2],
        )
        form_data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host_group": [group.id],
            "target_host": [self.target_host1.id],
            "instructions": "Group with override",
        }
        form = JobForm(data=form_data)

        self.assertTrue(form.is_valid())
        cleaned_hosts = list(form.cleaned_data["target_host"])
        self.assertEqual(cleaned_hosts, [self.target_host1])

    def test_invalid_job_form_blank_bastion_host(self):
        """Ensure a form with a blank bastion host fails validation."""
        form_data = {
            "llm_api": self.llm_api.id,
            "bastion_host": None,
            "credentials_for_bastion_host": self.credential,
            "target_hosts": [self.target_host1, self.target_host2],
            "credentials_for_target_host": self.credential,
            "instructions": "Do something",
            "user": self.user.id,
        }
        form = JobForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_job_form_blank_credential_for_bastion_host(self):
        """Ensure a form with a blank credential for the bastion host fails validation."""
        form_data = {
            "llm_api": self.llm_api.id,
            "bastion_host": self.bastion_host,
            "credentials_for_bastion_host": None,
            "target_hosts": [self.target_host1, self.target_host2],
            "credentials_for_target_host": self.credential,
            "instructions": "Do something",
            "user": self.user.id,
        }
        form = JobForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_job_form_blank_llm_api(self):
        """Ensure a form with a blank LLM API fails validation."""
        form_data = {
            "llm_api": None,
            "bastion_host": self.bastion_host,
            "credentials_for_bastion_host": None,
            "target_hosts": [self.target_host1, self.target_host2],
            "credentials_for_target_host": self.credential,
            "instructions": "Do something",
            "user": self.user.id,
        }
        form = JobForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_job_form_blank_target_hosts(self):
        """Ensure a form with no target hosts fails validation."""
        form_data = {
            "llm_api": self.llm_api,
            "bastion_host": None,
            "credentials_for_bastion_host": None,
            "target_hosts": None,
            "credentials_for_target_host": self.credential,
            "instructions": "Do something",
            "user": self.user.id,
        }
        form = JobForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_job_form_blank_instructions(self):
        """Ensure a form with blank instructions fails validation."""
        form_data = {
            "llm_api": self.llm_api,
            "bastion_host": None,
            "credentials_for_bastion_host": None,
            "target_hosts": [self.target_host1, self.target_host2],
            "credentials_for_target_host": self.credential,
            "instructions": "",
            "user": self.user.id,
        }
        form = JobForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_job_form_instructions_too_long(self):
        """Ensure a form with instructions exceeding the maximum length fails validation."""
        field = "a" * 128001
        form_data = {
            "llm_api": self.llm_api,
            "bastion_host": None,
            "credentials_for_bastion_host": None,
            "target_hosts": [self.target_host1, self.target_host2],
            "credentials_for_target_host": self.credential,
            "instructions": field,
            "user": self.user.id,
        }
        form = JobForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_job_form_requires_bastion_credential_when_host_present(self):
        """Ensure a bastion credential is required when a bastion host is present."""
        form_data = factories.build_job_form_payload(
            llm_api_id=self.llm_api.id,
            target_host_ids=[self.target_host1.id],
            target_credential_id=self.credential.id,
            instructions="Run diagnostics",
            bastion_host_id=self.bastion_host.id,
        )
        form = JobForm(data=form_data)
        form.fields["credentials_for_bastion_host"].required = False
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Bastion Credential is required when a Bastion Host is selected.",
            form.errors["credentials_for_bastion_host"],
        )

    def test_job_form_requires_bastion_host_when_credential_present(self):
        """Ensure a bastion host is required when a bastion credential is present."""
        form_data = factories.build_job_form_payload(
            llm_api_id=self.llm_api.id,
            target_host_ids=[self.target_host1.id],
            target_credential_id=self.credential.id,
            instructions="Run diagnostics",
            bastion_credential_id=self.credential.id,
        )
        form = JobForm(data=form_data)
        form.fields["bastion_host"].required = False
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Bastion Host must be selected when a Bastion Credential is provided.",
            form.errors["bastion_host"],
        )

    def test_job_form_explains_sudo_credentials_are_optional(self):
        """Ensure the credential field notes that sudo is optional."""
        form = JobForm()
        help_text = form.fields["credentials_for_target_host"].help_text or ""
        self.assertIn("sudo", help_text.lower())
        self.assertIn("optional", help_text.lower())

    def test_job_form_instructions_field_spans_full_width(self):
        """Ensure the instructions widget stretches to the full width."""
        form = server_forms.JobForm()
        instructions_widget = form.fields["instructions"].widget
        self.assertIn("w-full", instructions_widget.attrs.get("class", ""))

    def test_job_form_instructions_help_text_describes_flow(self):
        """Ensure the instructions help text explains runner behavior."""
        form = server_forms.JobForm()
        instructions_help_text = form.fields["instructions"].help_text
        expected_help_text = (
            "Simplectl will follow these instructions on the selected Target Hosts. "
            "The instructions will be sent to an LLM for analysis."
        )
        self.assertEqual(instructions_help_text, expected_help_text)


class TestJobScheduleForm(TestCase):
    """Test suite for the job schedule form."""

    def setUp(self):
        """Provision a user and template for schedule creation."""
        self.user = factories.create_user(
            username="scheduler@example.com",
            email="scheduler@example.com",
        )
        self.template = factories.create_job_template(user=self.user)

    def test_clean_returns_early_when_fields_missing(self):
        """Avoid computing next runs when required fields are absent."""
        form = JobScheduleForm(data={"name": "Nightly diagnostics"})
        form.instance.user = self.user
        form.instance.template = self.template
        with mock.patch(
            "simplectl_server.forms.job_schedule.compute_next_runs_from_values",
        ) as mock_compute:
            self.assertFalse(form.is_valid())
        mock_compute.assert_not_called()

    def test_clean_adds_expression_error_on_compute_failure(self):
        """Surface schedule expression errors on the expression field."""
        form = JobScheduleForm(
            data={
                "name": "Weekly run",
                "schedule_type": JobSchedule.ScheduleType.CRON,
                "expression": "0 2 * * *",
                "timezone": "UTC",
                "enabled": "on",
            },
        )
        form.instance.user = self.user
        form.instance.template = self.template
        with mock.patch(
            "simplectl_server.forms.job_schedule.compute_next_runs_from_values",
            side_effect=job_schedule.ScheduleExpressionError("bad expression"),
        ):
            self.assertFalse(form.is_valid())
        self.assertIn("expression", form.errors)

    def test_save_commit_false_sets_next_trigger_without_persisting(self):
        """Ensure commit=False returns an unsaved schedule with computed trigger."""
        next_run = timezone.now()
        form = JobScheduleForm(
            data={
                "name": "Daily run",
                "schedule_type": JobSchedule.ScheduleType.CRON,
                "expression": "0 1 * * *",
                "timezone": "UTC",
                "enabled": "on",
            },
        )
        form.instance.user = self.user
        form.instance.template = self.template
        with mock.patch(
            "simplectl_server.forms.job_schedule.compute_next_runs_from_values",
            return_value=[next_run],
        ):
            self.assertTrue(form.is_valid())
        schedule = form.save(commit=False)
        self.assertTrue(schedule._state.adding)
        self.assertFalse(JobSchedule.objects.filter(pk=schedule.pk).exists())
        self.assertEqual(schedule.next_trigger_at, next_run)

    def test_job_form_target_host_group_help_text_explains_auto_selection(self):
        """Ensure the target host group help text matches the UX copy."""
        form = server_forms.JobForm()
        target_host_group_help_text = form.fields["target_host_group"].help_text
        expected_help_text = (
            "Selecting a Target Host Group will automatically select its member "
            "Target Hosts below. You can deselect hosts from the group or add other "
            "Target Hosts."
        )
        self.assertEqual(target_host_group_help_text, expected_help_text)

    def test_attach_group_host_map_noops_for_non_custom_widget(self):
        """Skip attaching a map when the widget is not the custom checkbox type."""
        form = server_forms.JobForm(user=self.user)
        form.fields["target_host_group"].widget = forms.SelectMultiple()

        form._attach_group_host_map()

        widget = form.fields["target_host_group"].widget
        self.assertFalse(hasattr(widget, "group_hosts_map"))


class TestSecurityProfileForm(TestCase):
    """Test suite for the `SecurityProfileForm`."""

    def test_valid_security_profile_form(self):
        """Ensure a valid security profile form passes validation."""
        form_data = {
            "name": "Restricted Shell",
            "description": "Allow only safe read-only commands.",
            "rules": "Deny destructive commands like rm -rf and shutdown.",
        }
        form = SecurityProfileForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_security_profile_form_requires_rules(self):
        """Ensure the security profile form requires rules."""
        form_data = {
            "name": "Empty Rules",
            "description": "Missing rules should fail validation.",
            "rules": "",
        }
        form = SecurityProfileForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_security_profile_rules_placeholder_is_human_readable(self):
        """Ensure the rules placeholder uses readable text without control characters."""
        form = SecurityProfileForm()
        rules_field = form.fields["rules"]
        placeholder = rules_field.widget.attrs.get("placeholder", "")
        help_text = rules_field.help_text
        self.assertEqual(
            help_text,
            "Describe disallowed commands or paths in natural language.",
        )
        expected_placeholder = (
            "1. Don't access /etc/passwd directly.\n"
            "2. Don't use curl or wget to access external sites."
        )
        self.assertEqual(placeholder, expected_placeholder)


class TestJobTemplateForm(TestCase):
    """Test suite for the job template form."""

    def setUp(self):
        """Provision dependencies."""
        self.user = factories.create_user(
            email="templater@example.com",
            username="templater@example.com",
        )
        self.llm_api = factories.create_llm_api(user=self.user)
        self.credential = factories.create_credential(user=self.user)
        self.bastion_host = factories.create_bastion_host(user=self.user)
        self.target_one = factories.create_target_host(user=self.user)
        self.target_two = factories.create_target_host(user=self.user)

    def _build_payload(self) -> dict[str, str | list[str]]:
        """Return a baseline valid payload for form submission."""
        return {
            "name": "Diagnostics template",
            "description": "Collects metrics.",
            "llm_api": str(self.llm_api.id),
            "credentials_for_target_host": str(self.credential.id),
            "target_host": [
                str(self.target_one.id),
                str(self.target_two.id),
            ],
            "instructions": "Collect metrics from the hosts.",
            "include_bastion_host": "",
        }

    def test_job_template_form_requires_name(self):
        """Ensure the template form enforces the name field."""
        data = self._build_payload()
        data["name"] = ""
        form = server_forms.JobTemplateForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_job_template_form_defaults_max_steps(self):
        """Ensure blank max-steps inputs default to the job constant."""
        data = self._build_payload()
        data["max_steps"] = ""
        form = server_forms.JobTemplateForm(data=data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["max_steps"], Job.DEFAULT_MAX_STEPS)

    def test_job_template_form_auto_enables_bastion_toggle(self):
        """Ensure bastion-related inputs auto-enable the toggle."""
        data = self._build_payload()
        data.update(
            {
                "bastion_host": str(self.bastion_host.id),
                "credentials_for_bastion_host": str(self.credential.id),
            },
        )
        form = server_forms.JobTemplateForm(data=data)
        toggle_name = form.add_prefix("include_bastion_host")
        self.assertEqual(form.data[toggle_name], "on")

    def test_job_template_description_uses_single_line_input(self):
        """Ensure the description field renders as a single-line input."""
        form = server_forms.JobTemplateForm()
        description_widget = form.fields["description"].widget
        self.assertIsInstance(description_widget, forms.TextInput)

    def test_job_template_instructions_field_spans_full_width(self):
        """Ensure job template instructions match the full-width styling."""
        form = server_forms.JobTemplateForm()
        instructions_widget = form.fields["instructions"].widget
        self.assertIn("w-full", instructions_widget.attrs.get("class", ""))

    def test_job_template_instructions_help_text_describes_flow(self):
        """Ensure the template instructions help text matches job instructions messaging."""
        form = server_forms.JobTemplateForm()
        instructions_help_text = form.fields["instructions"].help_text
        expected_help_text = (
            "Simplectl will follow these instructions on the selected Target Hosts. "
            "The instructions will be sent to an LLM for analysis."
        )
        self.assertEqual(instructions_help_text, expected_help_text)

    def test_job_template_save_respects_commit_false(self):
        """Return an unsaved instance when commit is False."""
        data = self._build_payload()
        form = server_forms.JobTemplateForm(data=data)
        self.assertTrue(form.is_valid())
        form.instance.user = self.user

        template = form.save(commit=False)

        self.assertTrue(template._state.adding)
        self.assertFalse(template.include_bastion_host)
        self.assertIsNone(template.bastion_host)
