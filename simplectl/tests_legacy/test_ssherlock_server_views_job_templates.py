# Path: simplectl/tests_legacy/test_ssherlock_server_views_job_templates.py
# Description: Cover job template CRUD flows and template-driven job launches.
"""Ensure job template views and actions behave correctly."""

from unittest import mock

from django.apps import apps
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse
from simplectl_server.models import Job
from simplectl_server.services import credit_ledger, job_template_runs
from tests import factories


class JobTemplateViewTests(TestCase):
    """Validate job template creation and run flows."""

    def setUp(self):
        """Provision a baseline authenticated user and dependencies."""
        self.user = factories.create_user(
            email="templates@example.com",
            username="templates@example.com",
        )
        self.client.force_login(self.user)
        self.llm_api = factories.create_llm_api(user=self.user)
        self.credential = factories.create_credential(user=self.user)
        self.bastion_host = factories.create_bastion_host(user=self.user)
        self.target_one = factories.create_target_host(user=self.user)
        self.target_two = factories.create_target_host(user=self.user)
        self.target_group = factories.create_target_host_group(
            user=self.user,
            target_hosts=[self.target_one, self.target_two],
        )
        credit_ledger.credit_wallet(
            user=self.user,
            amount=20,
            reason="Job template tests",
        )

    def test_add_job_template_persists_configuration(self):
        """Ensure the add-object flow saves template configuration."""
        payload = {
            "name": "Deploy patch",
            "description": "Run patch install across hosts.",
            "llm_api": str(self.llm_api.id),
            "credentials_for_target_host": str(self.credential.id),
            "target_host": [
                str(self.target_one.id),
                str(self.target_two.id),
            ],
            "instructions": "Install hotfix package.",
            "max_steps": "15",
            "include_bastion_host": "on",
            "bastion_host": str(self.bastion_host.id),
            "credentials_for_bastion_host": str(self.credential.id),
        }
        response = self.client.post(
            reverse("add_object", args=["job_template"]),
            payload,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/job_template_list")
        job_template_model = apps.get_model("simplectl_server", "JobTemplate")
        template = job_template_model.objects.get()
        self.assertEqual(template.name, "Deploy patch")
        self.assertEqual(template.target_host.count(), 2)
        self.assertEqual(template.max_steps, 15)
        self.assertTrue(template.include_bastion_host)

    def test_job_template_add_form_marks_htmx_scope(self):
        """Ensure the job template form exposes the HTMX scope attribute."""
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-object-form="true"')

    def test_job_template_form_caps_target_host_height(self):
        """Ensure the target host selector is capped to avoid overflow."""
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "max-h-64")
        self.assertContains(response, "overflow-y-auto")

    def test_job_template_form_shows_group_and_host_sections(self):
        """Ensure the template form separates groups from individual hosts."""
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Target Host Groups")
        self.assertContains(response, "Target Hosts")

    def test_job_template_run_button_stops_row_navigation(self):
        """Ensure the Run action prevents row-level navigation from swallowing clicks."""
        template = factories.create_job_template(user=self.user)
        response = self.client.get(reverse("job_template_list"))
        self.assertContains(
            response,
            f'data-testid="job-template-run-{template.id}"',
            html=False,
        )
        self.assertContains(response, 'onsubmit="event.stopPropagation();"')
        self.assertContains(response, 'onclick="event.stopPropagation();"')

    def test_job_template_run_button_posts_to_run_endpoint(self):
        """Ensure the Run button form posts to the run endpoint with CSRF token."""
        template = factories.create_job_template(user=self.user)
        response = self.client.get(reverse("job_template_list"))
        action = reverse("run_job_template", args=[template.id])
        self.assertContains(response, f'action="{action}"')
        self.assertContains(response, 'method="post"', html=False)
        self.assertContains(response, 'type="submit"', html=False)
        self.assertContains(response, "csrfmiddlewaretoken", html=False)

    @mock.patch(
        "simplectl_server.views.job_templates.job_template_runs.launch_template_jobs"
    )
    def test_run_job_template_handles_no_targets(self, mock_launch):
        """Redirect with an error when a template has no targets."""
        template = factories.create_job_template(user=self.user, target_hosts=[])
        mock_launch.return_value = job_template_runs.TemplateRunResult(
            status=job_template_runs.TemplateRunStatus.NO_TARGETS,
            jobs=[],
            reason="No Target Hosts are configured for this template.",
        )
        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertRedirects(response, "/job_template_list")
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(any("No Target Hosts" in str(msg) for msg in messages))

    @mock.patch(
        "simplectl_server.views.job_templates.job_template_runs.launch_template_jobs"
    )
    def test_run_job_template_handles_running_exists(self, mock_launch):
        """Surface an error when jobs are already running for the template."""
        template = factories.create_job_template(user=self.user)
        mock_launch.return_value = job_template_runs.TemplateRunResult(
            status=job_template_runs.TemplateRunStatus.RUNNING_EXISTS,
            jobs=[],
            reason="Template has running jobs.",
        )
        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertRedirects(response, "/job_template_list")
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(any("running jobs" in str(msg).lower() for msg in messages))

    @mock.patch(
        "simplectl_server.views.job_templates.job_template_runs.launch_template_jobs"
    )
    def test_run_job_template_handles_insufficient_credits(self, mock_launch):
        """Show credit errors from the launch service."""
        template = factories.create_job_template(user=self.user)
        mock_launch.return_value = job_template_runs.TemplateRunResult(
            status=job_template_runs.TemplateRunStatus.INSUFFICIENT_CREDITS,
            jobs=[],
            reason="Insufficient credits.",
        )
        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertRedirects(response, "/job_template_list")
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(any("credits" in str(msg).lower() for msg in messages))

    @mock.patch(
        "simplectl_server.views.job_templates.job_template_runs.launch_template_jobs"
    )
    def test_run_job_template_throttle_message_on_frequent_trigger(self, mock_launch):
        """Inform the user when template triggers exceed the throttle."""
        template = factories.create_job_template(user=self.user)
        mock_launch.return_value = job_template_runs.TemplateRunResult(
            status=job_template_runs.TemplateRunStatus.TOO_FREQUENT,
            jobs=[],
            reason="Triggered too frequently.",
        )
        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertRedirects(response, "/job_template_list")
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(
            any("once per hour" in str(message).lower() for message in messages),
        )

    @mock.patch(
        "simplectl_server.views.job_templates.job_template_runs.launch_template_jobs"
    )
    def test_run_job_template_handles_log_initialization_failure(self, mock_launch):
        """Warn when jobs launch but log initialization fails."""
        template = factories.create_job_template(user=self.user)
        mock_launch.return_value = job_template_runs.TemplateRunResult(
            status=job_template_runs.TemplateRunStatus.LOG_INITIALIZATION_FAILED,
            jobs=[mock.Mock()],
            reason="Failed to initialize job logs.",
        )
        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertRedirects(response, "/job_list")
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(
            any("log initialization failed" in str(msg).lower() for msg in messages),
        )

    @mock.patch(
        "simplectl_server.views.job_templates.job_template_runs.launch_template_jobs"
    )
    def test_job_template_run_button_submits_repeatedly(self, mock_launch):
        """Ensure consecutive Run clicks still submit the form and trigger launches."""
        template = factories.create_job_template(user=self.user)
        mock_launch.return_value = job_template_runs.TemplateRunResult(
            status=job_template_runs.TemplateRunStatus.LAUNCHED,
            jobs=[],
        )
        response_first = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertEqual(response_first.status_code, 200)
        response_second = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertEqual(response_second.status_code, 200)
        self.assertEqual(mock_launch.call_count, 2)

    def test_job_template_run_twice_succeeds_without_throttle(self):
        """Ensure manual template runs are not throttled across consecutive clicks."""
        template = factories.create_job_template(
            user=self.user,
            target_hosts=[self.target_one],
        )
        first_response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(Job.objects.filter(job_template=template).count(), 1)

        second_response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(Job.objects.filter(job_template=template).count(), 2)

    def test_add_job_template_supports_group_only_selection(self):
        """Ensure selecting a group populates target hosts for the template."""
        payload = {
            "name": "Group template",
            "description": "Use existing group.",
            "llm_api": str(self.llm_api.id),
            "credentials_for_target_host": str(self.credential.id),
            "target_host_group": [str(self.target_group.id)],
            "instructions": "Group-driven template.",
        }
        response = self.client.post(
            reverse("add_object", args=["job_template"]),
            payload,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/job_template_list")
        job_template_model = apps.get_model("simplectl_server", "JobTemplate")
        template = job_template_model.objects.get(name="Group template")
        self.assertEqual(template.target_host.count(), 2)

    @mock.patch("simplectl_server.services.job_log_service.initialize_job_log")
    def test_run_job_template_creates_jobs_per_target(self, mock_initialize):
        """Ensure running a template creates a job for each stored host."""
        template = factories.create_job_template(
            user=self.user,
            llm_api=self.llm_api,
            credentials_for_target_host=self.credential,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            target_hosts=[self.target_one, self.target_two],
            include_bastion_host=True,
            instructions="Template instructions.",
            max_steps=25,
        )

        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertRedirects(response, "/job_list")
        jobs = Job.objects.filter(user=self.user).order_by("created_at")
        self.assertEqual(jobs.count(), 2)
        for job in jobs:
            self.assertEqual(job.llm_api, template.llm_api)
            self.assertEqual(job.instructions, "Template instructions.")
            self.assertEqual(job.max_steps, 25)
            self.assertEqual(job.credentials_for_target_host, self.credential)
        mock_initialize.assert_called()

    @mock.patch("simplectl_server.services.job_log_service.initialize_job_log")
    def test_run_job_template_keeps_sudo_password(self, mock_initialize):
        """Ensure sudo passwords on credentials flow through to jobs."""
        sudo_credential = factories.create_credential(
            user=self.user,
            sudo_password="sudo-secret",
        )
        template = factories.create_job_template(
            user=self.user,
            llm_api=self.llm_api,
            credentials_for_target_host=sudo_credential,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=sudo_credential,
            target_hosts=[self.target_one],
            include_bastion_host=True,
            instructions="Template with sudo.",
            max_steps=10,
        )

        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )

        self.assertRedirects(response, "/job_list")
        jobs = Job.objects.filter(user=self.user)
        self.assertEqual(jobs.count(), 1)
        job = jobs.first()
        self.assertEqual(job.credentials_for_target_host, sudo_credential)
        self.assertEqual(job.credentials_for_target_host.sudo_password, "sudo-secret")
        mock_initialize.assert_called()

    @mock.patch(
        "simplectl_server.services.job_creation.create_jobs_with_credits",
        side_effect=credit_ledger.InsufficientCreditsError(required=5, available=1),
    )
    def test_run_job_template_surfaces_insufficient_credits(self, mock_creator):
        """Ensure insufficient credits surface an actionable message."""
        template = factories.create_job_template(user=self.user)
        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Job.objects.filter(user=self.user).count(), 0)
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(
            any("Insufficient credits" in str(message) for message in messages),
        )
        mock_creator.assert_called_once()

    def test_run_job_template_blocks_non_owner(self):
        """Ensure templates cannot be run by non-owners."""
        template = factories.create_job_template(user=self.user)
        stranger = factories.create_user(
            email="stranger@example.com",
            username="stranger@example.com",
        )
        self.client.force_login(stranger)
        response = self.client.post(reverse("run_job_template", args=[template.id]))
        self.assertEqual(response.status_code, 404)

    def test_run_job_template_requires_target_hosts(self):
        """Ensure templates without target hosts surface an actionable error."""
        template = factories.create_job_template(user=self.user, target_hosts=[])

        response = self.client.post(
            reverse("run_job_template", args=[template.id]),
            follow=True,
        )

        self.assertRedirects(response, "/job_template_list")
        messages = list(get_messages(response.wsgi_request))
        self.assertTrue(
            any(
                "No Target Hosts are configured for this template" in str(message)
                for message in messages
            ),
        )
