# Path: simplectl/tests_legacy/test_ssherlock_server_views_jobs_creation.py
# Description: Validate Simplectl server job creation flows and integrations.
"""Tests for Simplectl server job creation views."""
# These tests share scaffolding with other job view suites, so disable duplicate code warnings.

from pathlib import Path
from unittest import mock

from django.contrib.messages import get_messages
from django.test import TestCase, override_settings
from django.urls import reverse
from simplectl_server import constants
from simplectl_server.models import CreditTransaction, Job
from simplectl_server.services import credit_ledger, job_log_service
from simplectl_server.utils import get_job_log_path
from simplectl_server.views import jobs as jobs_views
from tests import factories


class TestCreateJobView(TestCase):
    """Tests for the create_job view."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        cls.llm_api = factories.create_llm_api(
            base_url="https://api.example.com",
            api_key="dummy_key",
            user=cls.user,
        )
        cls.credential = factories.create_credential(
            credential_name="my-credential",
            username="user",
            password="pass",
            user=cls.user,
        )
        cls.bastion_host = factories.create_bastion_host(
            hostname="bastion-host1.example.com",
            port=22,
            user=cls.user,
        )
        cls.target_host1 = factories.create_target_host(
            hostname="target-host1.example.com",
            port=22,
            user=cls.user,
        )
        cls.target_host2 = factories.create_target_host(
            hostname="target-host2.example.com",
            port=22,
            user=cls.user,
        )
        cls.target_host_group = factories.create_target_host_group(
            user=cls.user,
            name="Primary Servers",
            target_hosts=[cls.target_host1, cls.target_host2],
        )
        cls.security_profile = factories.create_security_profile(
            user=cls.user,
            name="Production Safeguards",
            rules="Disallow destructive commands.",
        )
        credit_ledger.credit_wallet(
            user=cls.user,
            amount=10,
            reason="Create job view funding",
        )

    def test_create_single_job_authenticated(self):
        """Test creating a single job with one target host while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host": [self.target_host1.id],
            "user": self.user.id,
            "instructions": "Test instructions",
        }
        response = self.client.post(reverse("create_job"), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/job_list")

        job = Job.objects.get()
        self.assertEqual(job.status, "Pending")
        self.assertEqual(job.llm_api, self.llm_api)
        self.assertIn(self.target_host1, job.target_host.all())  # codespell:ignore
        self.assertIsNone(job.security_profile)

        job_id = str(job.id)
        log_dir, log_file_path = get_job_log_path(job_id)
        self.assertTrue(Path(log_dir).is_dir())
        self.assertTrue(Path(log_file_path).is_file())

    @mock.patch(
        "simplectl_server.views.jobs.job_log_service.initialize_job_log",
        side_effect=job_log_service.JobLogInitializationError("disk full"),
    )
    def test_create_job_handles_log_directory_errors(self, _mock_initialize):
        """Test create_job proceeds when job log initialization fails."""
        self.client.login(username="testuser", password="password")
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host": [self.target_host1.id],
            "user": self.user.id,
            "instructions": "Test instructions",
        }
        response = self.client.post(reverse("create_job"), data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Job.objects.count(), 1)

    def test_create_job_form_displays_llm_api_when_flag_enabled(self):
        """Ensure the job creation form surfaces the LLM selector by default."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("create_job"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="llm_api"')

    def test_create_job_form_marks_htmx_scope(self):
        """Ensure the job form exposes a scope attribute for HTMX includes."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("create_job"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-object-form="true"')

    def test_create_job_form_caps_target_host_height(self):
        """Ensure the target host list is capped to prevent overflow."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("create_job"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "max-h-64")
        self.assertContains(response, "overflow-y-auto")

    @mock.patch(
        "simplectl_server.views.jobs._create_jobs_with_credits",
        side_effect=credit_ledger.InsufficientCreditsError(required=5, available=1),
    )
    def test_create_job_surfaces_insufficient_credit_error(self, _mock_creator):
        """Ensure insufficient credit errors are attached to the form."""
        self.client.login(username="testuser", password="password")
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host": [self.target_host1.id],
            "user": self.user.id,
            "instructions": "Test instructions",
        }
        response = self.client.post(reverse("create_job"), data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Insufficient credits")

    def test_create_job_with_security_profile_assigns_relationship(self):
        """Ensure selecting a security profile associates it to each created job."""
        self.client.login(username="testuser", password="password")
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host": [self.target_host1.id, self.target_host2.id],
            "security_profile": self.security_profile.id,
            "instructions": "Apply updates",
        }
        response = self.client.post(reverse("create_job"), data)
        self.assertEqual(response.status_code, 302)
        jobs = Job.objects.order_by("created_at")
        self.assertEqual(jobs.count(), 2)
        for job in jobs:
            self.assertEqual(job.security_profile, self.security_profile)

    def test_create_single_job_not_authenticated(self):
        """Redirect unauthenticated users attempting to create jobs."""
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_hosts": [self.target_host1.id],
            "user": self.user.id,
            "instructions": "Test instructions",
        }
        response = self.client.post(reverse("create_job"), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/add/job")

    @override_settings(
        ALLOW_USER_DEFINED_LLM_API=False,
        GLOBAL_LLM_API_CONFIG={
            "provider": "openai",
            "base_url": "https://admin.example.com",
            "api_key": "admin-token",
        },
    )
    def test_create_job_uses_global_llm_api_when_disabled(self):
        """Ensure job creation succeeds without selecting an LLM API."""
        self.client.login(username="testuser", password="password")
        data = {
            "credentials_for_target_host": self.credential.id,
            "target_host": [self.target_host1.id],
            "user": self.user.id,
            "instructions": "Admin-managed llm",
        }

        response = self.client.post(reverse("create_job"), data)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/job_list")
        job = Job.objects.get()
        self.assertIsNone(job.llm_api)
        self.assertEqual(job.instructions, "Admin-managed llm")

    @override_settings(ALLOW_USER_DEFINED_LLM_API=False, GLOBAL_LLM_API_CONFIG={})
    def test_create_job_surfaces_error_when_global_llm_missing(self):
        """Ensure the UI surfaces a helpful error when admin config is absent."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("create_job"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "GLOBAL_LLM_API_CONFIG must be set before submitting jobs.",
        )

    @override_settings(
        ALLOW_USER_DEFINED_LLM_API=False,
        GLOBAL_LLM_API_CONFIG={
            "provider": "openai",
            "base_url": "https://global-llm.example.com",
            "api_key": "global-token",
        },
    )
    def test_create_job_form_hides_llm_api_when_flag_disabled(self):
        """Ensure end-users cannot select an LLM when the administrator manages it."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("create_job"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="llm_api"')

    def test_create_job_allows_group_only_selection(self):
        """Ensure selecting a target host group schedules jobs for its members."""
        self.client.login(username="testuser", password="password")
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host_group": [self.target_host_group.id],
            "instructions": "Deploy release",
        }

        response = self.client.post(reverse("create_job"), data)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/job_list")
        jobs = Job.objects.order_by("created_at")
        self.assertEqual(jobs.count(), 2)
        job_hosts = set()
        for job in jobs:
            job_hosts.update(job.target_host.all())
        self.assertIn(self.target_host1, job_hosts)
        self.assertIn(self.target_host2, job_hosts)

    def test_create_job_respects_manual_host_override_with_group_selected(self):
        """Ensure users can deselect group members and choose their own hosts."""
        self.client.login(username="testuser", password="password")
        data = {
            "llm_api": self.llm_api.id,
            "credentials_for_target_host": self.credential.id,
            "target_host_group": [self.target_host_group.id],
            "target_host": [self.target_host1.id],
            "instructions": "Deploy partial",
        }

        response = self.client.post(reverse("create_job"), data)

        self.assertEqual(response.status_code, 302)
        jobs = Job.objects.all()
        self.assertEqual(jobs.count(), 1)
        self.assertIn(self.target_host1, jobs[0].target_host.all())
        self.assertNotIn(self.target_host2, jobs[0].target_host.all())

    def test_create_job_form_shows_group_and_host_sections(self):
        """Ensure the job form differentiates between groups and individual hosts."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("create_job"))

        self.assertContains(response, "Target Host Groups")
        self.assertContains(response, "Target Hosts")


class JobViewLogIntegrationTests(TestCase):
    """Ensure job views delegate job log management to the service layer."""

    def setUp(self):
        """Prepare authenticated user and related dependencies."""
        self.user = factories.create_user(
            email="author@example.com",
            username="author@example.com",
        )
        self.client.force_login(self.user)
        self.llm_api = factories.create_llm_api(user=self.user)
        self.credential = factories.create_credential(user=self.user)
        self.target_hosts = [
            factories.create_target_host(user=self.user),
            factories.create_target_host(user=self.user),
        ]
        credit_ledger.credit_wallet(
            user=self.user,
            amount=10,
            reason="Job view funding",
        )

    def _build_payload(self) -> dict:
        """Construct a valid POST payload for job creation."""
        return factories.build_job_form_payload(
            llm_api_id=self.llm_api.id,
            target_host_ids=[host.id for host in self.target_hosts],
            target_credential_id=self.credential.id,
            instructions="Run diagnostics",
        )

    def test_create_job_initializes_logs_for_each_job(self):
        """Ensure log initialization occurs once per job created."""
        url = reverse("create_job")
        payload = self._build_payload()
        with mock.patch(
            "simplectl_server.views.jobs.job_log_service.initialize_job_log",
        ) as mock_initialize:
            response = self.client.post(url, data=payload)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(mock_initialize.call_count, len(self.target_hosts))

    def test_create_job_surfaces_initialization_errors(self):
        """Ensure initialization failures surface user-facing messages."""
        url = reverse("create_job")
        payload = self._build_payload()
        with mock.patch(
            "simplectl_server.views.jobs.job_log_service.initialize_job_log",
            side_effect=job_log_service.JobLogInitializationError("boom"),
        ):
            response = self.client.post(url, data=payload, follow=True)

        self.assertEqual(response.status_code, 200)
        messages = [message.message for message in get_messages(response.wsgi_request)]
        self.assertTrue(
            any("Failed to initialize job log" in message for message in messages),
        )


class CreateJobPrerequisiteTests(TestCase):
    """Ensure the create job view surfaces helpful guidance for missing records."""

    def setUp(self):
        """Prepare a user and authenticate the client."""
        self.user = factories.create_user(
            email="prereq@example.com",
            username="prereq@example.com",
        )
        self.client.force_login(self.user)

    def test_get_prompts_when_target_hosts_missing(self):
        """Ensure a descriptive message appears when no hosts exist."""
        response = self.client.get(reverse("create_job"))
        self.assertContains(response, "No Target Hosts have been created yet.")

    def test_get_prompts_when_credentials_missing(self):
        """Ensure the credential message appears when only hosts exist."""
        factories.create_target_host(user=self.user)
        response = self.client.get(reverse("create_job"))
        self.assertContains(response, "No Credentials have been created yet.")

    def test_get_prompts_when_llm_apis_missing(self):
        """Ensure the LLM API message surfaces when other objects are present."""
        factories.create_target_host(user=self.user)
        factories.create_credential(user=self.user)
        response = self.client.get(reverse("create_job"))
        self.assertContains(response, "No LLM APIs have been created yet.")

    def test_get_without_errors_when_all_dependencies_exist(self):
        """Ensure the GET view renders without prerequisite warnings."""
        factories.create_target_host(user=self.user)
        factories.create_credential(user=self.user)
        factories.create_llm_api(user=self.user)
        response = self.client.get(reverse("create_job"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "No Target Hosts")
        self.assertNotContains(response, "No Credentials")
        self.assertNotContains(response, "No LLM APIs")

    def test_create_job_form_copy_is_consistent(self):
        """Ensure the job form surfaces the expected copy and placeholder text."""
        factories.create_target_host(user=self.user)
        factories.create_credential(user=self.user)
        factories.create_llm_api(user=self.user)
        response = self.client.get(reverse("create_job"))
        self.assertContains(response, "LLM API")
        self.assertContains(response, "Target Hosts")
        self.assertContains(
            response,
            ('placeholder="Install Nginx and configure self-signed TLS certs."'),
        )

    def test_select_all_button_uses_button_styling(self):
        """Ensure the select-all control renders with button styling."""
        factories.create_target_host(user=self.user)
        factories.create_credential(user=self.user)
        factories.create_llm_api(user=self.user)
        response = self.client.get(reverse("create_job"))
        content = response.content.decode("utf-8")
        button_markup = self._extract_markup(
            content,
            'data-testid="select-all-target-hosts"',
            "</button>",
        )
        self.assertIn("inline-flex", button_markup)
        self.assertIn("rounded-lg", button_markup)
        self.assertIn("bg-gray-700/30", button_markup)

    def _extract_markup(
        self,
        html_content: str,
        anchor: str,
        closing_tag: str,
    ) -> str:
        """Return markup for the element containing the anchor up to the closing tag."""
        self.assertIn(anchor, html_content)
        anchor_index = html_content.index(anchor)
        element_start = html_content.rfind("<button", 0, anchor_index)
        self.assertNotEqual(
            element_start,
            -1,
            "Expected to find <button before the anchor.",
        )
        end_index = html_content.index(closing_tag, anchor_index) + len(closing_tag)
        return html_content[element_start:end_index]


class CreateJobsWithCreditsUnitTests(TestCase):
    """Unit tests for helper functions underpinning job creation."""

    def test_returns_empty_list_when_no_target_hosts(self):
        """Ensure helper exits early without mutating the database."""
        user = factories.create_user(
            email="helper@example.com",
            username="helper@example.com",
        )

        created_jobs = jobs_views._create_jobs_with_credits(
            user=user,
            job_payload={"instructions": "noop"},
            target_hosts=[],
        )

        self.assertEqual(created_jobs, [])


class JobCreditEnforcementTests(TestCase):
    """Ensure job creation enforces wallet balance requirements."""

    def setUp(self):
        """Prepare fixtures shared across credit enforcement tests."""
        self.user = factories.create_user(
            email="credits@example.com",
            username="credits@example.com",
        )
        self.client.force_login(self.user)
        self.llm_api = factories.create_llm_api(user=self.user)
        self.credential = factories.create_credential(user=self.user)
        self.target_hosts = [
            factories.create_target_host(user=self.user),
            factories.create_target_host(user=self.user),
        ]

    def _build_payload(self) -> dict:
        """Construct a valid POST payload for job creation."""
        return factories.build_job_form_payload(
            llm_api_id=self.llm_api.id,
            target_host_ids=[host.id for host in self.target_hosts],
            target_credential_id=self.credential.id,
            instructions="Chargeable job",
        )

    def test_create_job_allows_zero_balance(self):
        """Ensure jobs can be created even when the wallet is empty."""
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = 0
        wallet.save(update_fields=["balance"])

        url = reverse("create_job")
        response = self.client.post(url, data=self._build_payload())

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Job.objects.count(), len(self.target_hosts))

    def test_create_job_requires_balance_but_defers_debit(self):
        """Ensure wallet retains funds so commands can be billed later."""
        url = reverse("create_job")
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = 0
        wallet.save(update_fields=["balance"])
        initial_balance = len(self.target_hosts) * constants.MIN_JOB_START_CREDITS + 1
        credit_ledger.credit_wallet(
            user=self.user,
            amount=initial_balance,
            reason="Prefund for testing",
        )

        response = self.client.post(url, data=self._build_payload())

        self.assertEqual(response.status_code, 302)
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, initial_balance)
        # Pylint does not detect Django manager attributes on dynamically generated
        # models when running under the test app.

        debit_transactions = CreditTransaction.objects.filter(
            transaction_type=CreditTransaction.TransactionType.COMMAND_DEBIT,
        )
        self.assertEqual(debit_transactions.count(), 0)
