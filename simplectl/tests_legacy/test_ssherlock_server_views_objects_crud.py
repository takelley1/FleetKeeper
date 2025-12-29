# Path: simplectl/tests_legacy/test_ssherlock_server_views_objects_crud.py
# Description: Validate CRUD flows for server object management views.
"""Test CRUD behaviours for Simplectl server object views."""

from types import SimpleNamespace
from unittest.mock import patch

from django.http import Http404
from django.test import RequestFactory, TestCase
from django.urls import reverse
from simplectl_server.forms import LlmApiForm
from simplectl_server.models import Credential, LlmApi, TargetHost
from simplectl_server.views import object_crud
from tests import factories

from .test_simplectl_server_views_objects_shared import ObjectViewTestCase


class ObjectCrudHelperTests(TestCase):
    """Unit tests for helper utilities backing the CRUD views."""

    def setUp(self):
        """Prepare a request factory and user."""
        self.factory = RequestFactory()
        self.user = factories.create_user(
            username="crud-user",
            email="crud@example.com",
            password="password",
        )

    def test_resolve_llm_form_state_prefers_form_data(self):
        """Ensure form data overrides existing instance defaults."""
        instance = SimpleNamespace(
            provider=LlmApi.PROVIDER_OPENAI,
            aws_auth_method=LlmApi.AWS_AUTH_DEFAULT_CHAIN,
        )
        provider, auth = object_crud._resolve_llm_form_state(
            {
                "provider": LlmApi.PROVIDER_BEDROCK,
                "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
            },
            instance,
        )
        self.assertEqual(provider, LlmApi.PROVIDER_BEDROCK)
        self.assertEqual(auth, LlmApi.AWS_AUTH_ASSUME_ROLE)

    def test_get_model_type_raises_when_missing(self):
        """Ensure model type resolution enforces presence."""

        class DummyView(object_crud.ObjectViewMixin):
            """Test stub without a model type."""

            def __init__(self):
                self.kwargs = {}

        view = DummyView()
        with self.assertRaises(Http404):
            view.get_model_type()

    def test_get_model_type_raises_for_unknown_model(self):
        """Ensure bad model types raise a 404."""

        class DummyView(object_crud.ObjectViewMixin):
            """Test stub pointing at an unknown model type."""

            def __init__(self):
                self.kwargs = {"model_type": "unknown"}

        view = DummyView()
        with (
            patch(
                "simplectl_server.views.object_crud.get_model_form_config",
                side_effect=KeyError("unknown"),
            ),
            self.assertRaises(Http404),
        ):
            view.get_model_type()

    def test_get_model_form_config_handles_missing_mapping(self):
        """Ensure generic lookup raises a 404 when config is missing."""

        class DummyView(object_crud.ObjectViewMixin):
            """Test stub for object form config resolution."""

            def __init__(self):
                self.kwargs = {"model_type": "llm_api"}

            def get_model_type(self):
                """Return the preset model type without validation."""
                return "llm_api"

        view = DummyView()
        with (
            patch(
                "simplectl_server.views.object_crud.get_model_form_config",
                side_effect=KeyError("llm_api"),
            ),
            self.assertRaises(Http404),
        ):
            view.get_model_form_config()

    def test_object_form_mixin_uses_bound_form_data(self):
        """Ensure bound forms leverage submitted provider/auth selections."""
        view = object_crud.ObjectCreateView()
        view.request = self.factory.get("/")
        view.request.user = self.user
        view.kwargs = {"model_type": "llm_api"}
        view.object = factories.create_llm_api(user=self.user)
        form = LlmApiForm(
            data={
                "provider": LlmApi.PROVIDER_BEDROCK,
                "aws_auth_method": LlmApi.AWS_AUTH_ACCESS_KEYS,
            },
        )

        context = view.get_context_data(form=form)

        self.assertEqual(context["provider_value"], LlmApi.PROVIDER_BEDROCK)
        self.assertEqual(context["auth_value"], LlmApi.AWS_AUTH_ACCESS_KEYS)

    def test_object_list_view_raises_when_table_config_missing(self):
        """Ensure list views surface a 404 when config lookups fail."""
        view = object_crud.ObjectListView()
        view.request = self.factory.get("/")
        view.request.user = self.user
        view.kwargs = {"model_type": "credential"}
        with (
            patch(
                "simplectl_server.views.object_crud.get_object_table_config",
                side_effect=KeyError("credential"),
            ),
            self.assertRaises(Http404),
        ):
            view.get_table_config()


class AddObjectHeaderTests(ObjectViewTestCase):
    """Ensure add-object headers use non-interactive styling."""

    def setUp(self):
        """Authenticate user to load add-object forms."""
        self.client.force_login(self.user)

    def test_new_entry_header_renders_without_button_styling(self):
        """Ensure the header omits the unused 'New entry' label."""
        response = self.client.get(reverse("add_object", args=["target_host"]))
        self.assertNotContains(response, "New entry")

    def test_bastion_host_hostname_help_text_explains_usage(self):
        """Ensure the bastion host hostname field includes reachability guidance."""
        response = self.client.get(reverse("add_object", args=["bastion_host"]))
        self.assertContains(
            response,
            (
                "This is the FQDN or IP of the Bastion Simplectl will use to reach "
                "the Target Hosts."
            ),
        )


class ObjectFieldHelpTextTests(ObjectViewTestCase):
    """Ensure object forms surface descriptive help text for each field."""

    def setUp(self):
        """Authenticate user to load add-object forms."""
        self.client.force_login(self.user)

    def test_credential_form_help_texts_render(self):
        """Ensure credential fields surface guidance for each input."""
        response = self.client.get(reverse("add_object", args=["credential"]))
        for text in [
            "Name to recognize this credential inside Simplectl.",
            "Optional notes about how or where this credential is used.",
            "Choose password or SSH key authentication for this credential.",
            "SSH username used with the selected credential type.",
            "SSH password sent when using password authentication.",
            "The private SSH key Simplectl will use to authenticate.",
            "Password used when a job needs sudo privilege escalation.",
        ]:
            with self.subTest(text=text):
                self.assertContains(response, text)

    def test_bastion_host_form_help_texts_render(self):
        """Ensure bastion host fields include descriptive guidance."""
        response = self.client.get(reverse("add_object", args=["bastion_host"]))
        for text in [
            (
                "This is the FQDN or IP of the Bastion Simplectl will use to reach "
                "the Target Hosts."
            ),
            "Optional notes about this Bastion Host and when to use it.",
            "SSH port on the Bastion Host.",
        ]:
            with self.subTest(text=text):
                self.assertContains(response, text)

    def test_target_host_form_help_texts_render(self):
        """Ensure target host fields include descriptive guidance."""
        response = self.client.get(reverse("add_object", args=["target_host"]))
        for text in [
            "FQDN or IP of the Target Host Simplectl will run commands against.",
            "Optional notes about this Target Host.",
            "SSH port on the Target Host.",
        ]:
            with self.subTest(text=text):
                self.assertContains(response, text)

    def test_target_host_group_form_help_texts_render(self):
        """Ensure target host group fields include descriptive guidance."""
        response = self.client.get(reverse("add_object", args=["target_host_group"]))
        for text in [
            "Name for this group of Target Hosts.",
            "Optional notes about when to use this Target Host Group.",
            (
                "Select the hosts to include; selecting this group auto-selects "
                "its members."
            ),
        ]:
            with self.subTest(text=text):
                self.assertContains(response, text)

    def test_security_profile_form_help_texts_render(self):
        """Ensure security profile fields include descriptive guidance."""
        response = self.client.get(reverse("add_object", args=["security_profile"]))
        for text in [
            "Name for this set of Security Rules.",
            "Optional notes about when to apply this Security Profile.",
            "Describe disallowed commands or paths in natural language.",
        ]:
            with self.subTest(text=text):
                self.assertContains(response, text)


class TargetHostGroupPrerequisiteTests(TestCase):
    """Ensure target host group creation surfaces missing-host prerequisites."""

    def setUp(self):
        """Authenticate a user without any Target Hosts."""
        self.client = self.client_class()
        self.user = factories.create_user(
            username="no-hosts",
            email="no-hosts@example.com",
            password="password",
        )
        self.client.force_login(self.user)

    def test_add_target_host_group_requires_target_hosts(self):
        """Show a warning when no Target Hosts exist for the user."""
        self.assertFalse(TargetHost.objects.filter(user=self.user).exists())

        response = self.client.get(reverse("add_object", args=["target_host_group"]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "No Target Hosts have been created yet. Please create at least one Target Host before creating a Target Host Group.",
        )


class BastionHostObjectTests(ObjectViewTestCase):
    """Ensure bastion host CRUD behavior works as expected."""

    def test_bastion_host_add_authenticated(self):
        """Test adding a new bastion host while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "hostname": "new-bastion_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        self._get_add_object("bastion_host")
        self._post_add_object(
            "bastion_host",
            data["hostname"],
            data=data,
            expected_url="/bastion_host_list",
        )

    @patch("simplectl_server.views.object_crud.logger")
    def test_add_object_logs_invalid_submission(self, mock_logger):
        """Test invalid submissions log warnings."""
        self.client.login(username="testuser", password="password")
        data = {
            "hostname": "",
            "port": 22,
            "user": self.user.id,
        }
        response = self.client.post(reverse("add_object", args=["bastion_host"]), data)
        self.assertEqual(response.status_code, 200)
        mock_logger.warning.assert_called()

    def test_bastion_host_add_not_authenticated(self):
        """Test adding a new bastion host while not authenticated redirects to login page."""
        data = {
            "hostname": "new-bastion_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        response = self.client.post(reverse("add_object", args=["bastion_host"]), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/add/bastion_host")

    def test_bastion_host_edit_authenticated(self):
        """Test editing an existing bastion host while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "hostname": "edited-bastion_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        self._get_edit_object("bastion_host", self.bastion_host.id)
        self._post_edit_object(
            "bastion_host",
            self.bastion_host.id,
            data["hostname"],
            data=data,
            expected_url="/bastion_host_list",
        )

    def test_bastion_host_edit_not_authenticated(self):
        """Test editing an existing bastion host while not authenticated redirects to login page."""
        data = {
            "hostname": "edited-bastion_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        response = self.client.post(
            reverse("edit_object", args=["bastion_host", str(self.bastion_host.id)]),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/edit/bastion_host/{self.bastion_host.id}",
        )


class TargetHostObjectTests(ObjectViewTestCase):
    """Ensure target host CRUD behavior works as expected."""

    def test_target_host_add_authenticated(self):
        """Test adding a new target host while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "hostname": "new-target_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        self._get_add_object("target_host")
        self._post_add_object(
            "target_host",
            data["hostname"],
            data=data,
            expected_url="/target_host_list",
        )

    def test_target_host_add_not_authenticated(self):
        """Redirect unauthenticated target host creation attempts."""
        data = {
            "hostname": "new-target_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        response = self.client.post(reverse("add_object", args=["target_host"]), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/add/target_host")

    def test_target_host_edit_authenticated(self):
        """Allow editing target hosts when authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "hostname": "edited-target_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        self._get_edit_object("target_host", self.target_host.id)
        self._post_edit_object(
            "target_host",
            self.target_host.id,
            data["hostname"],
            data=data,
            expected_url="/target_host_list",
        )

    def test_target_host_edit_not_authenticated(self):
        """Redirect unauthenticated target host edits."""
        data = {
            "hostname": "edited-target_host.example.com",
            "port": 22,
            "user": self.user.id,
        }
        response = self.client.post(
            reverse("edit_object", args=["target_host", str(self.target_host.id)]),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/edit/target_host/{self.target_host.id}",
        )


class TargetHostGroupObjectTests(ObjectViewTestCase):
    """Ensure target host group CRUD behavior works as expected."""

    @classmethod
    def setUpTestData(cls):
        """Prepare shared hosts for grouping tests."""
        super().setUpTestData()
        cls.extra_host = factories.create_target_host(
            hostname="extra-host.example.com",
            port=2222,
            user=cls.user,
        )

    def test_target_host_group_add_authenticated(self):
        """Allow creating target host groups when authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "name": "Backend Group",
            "description": "All backend hosts.",
            "target_hosts": [self.target_host.id, self.extra_host.id],
            "user": self.user.id,
        }
        self._get_add_object("target_host_group")
        self._post_add_object(
            "target_host_group",
            data["name"],
            data=data,
            expected_url="/target_host_group_list",
        )

    def test_target_host_group_add_not_authenticated(self):
        """Redirect unauthenticated target host group creation attempts."""
        data = {
            "name": "Unauth group",
            "target_hosts": [self.target_host.id],
        }
        response = self.client.post(
            reverse("add_object", args=["target_host_group"]),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/add/target_host_group")

    def test_target_host_group_edit_authenticated(self):
        """Allow editing target host groups when authenticated."""
        self.client.login(username="testuser", password="password")
        group = factories.create_target_host_group(
            user=self.user,
            name="Edit Me",
            target_hosts=[self.target_host],
        )
        data = {
            "name": "Edited Group",
            "description": "Revised description.",
            "target_hosts": [self.extra_host.id],
            "user": self.user.id,
        }
        self._get_edit_object("target_host_group", group.id)
        self._post_edit_object(
            "target_host_group",
            group.id,
            data["name"],
            data=data,
            expected_url="/target_host_group_list",
        )

    def test_target_host_group_edit_not_authenticated(self):
        """Redirect unauthenticated target host group edits."""
        group = factories.create_target_host_group(
            user=self.user,
            name="No Auth",
            target_hosts=[self.target_host],
        )
        data = {
            "name": "Unauth Edit",
            "target_hosts": [self.target_host.id],
        }
        response = self.client.post(
            reverse("edit_object", args=["target_host_group", str(group.id)]),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/edit/target_host_group/{group.id}",
        )


class CredentialObjectTests(ObjectViewTestCase):
    """Ensure credential CRUD views handle both password and key types."""

    def test_password_credential_add_authenticated(self):
        """Test adding a new credential while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "credential_name": "new-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "username": "new-credential-username",
            "password": "new-credential-password",
            "user": self.user.id,
        }
        self._get_add_object("credential")
        self._post_add_object(
            "credential",
            data["credential_name"],
            data=data,
            expected_url="/credential_list",
        )

    def test_password_credential_add_not_authenticated(self):
        """Redirect unauthenticated password credential creation."""
        data = {
            "credential_name": "new-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "username": "new-credential-username",
            "password": "new-credential-password",
            "user": self.user.id,
        }
        response = self.client.post(reverse("add_object", args=["credential"]), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/add/credential")

    def test_password_credential_edit_authenticated(self):
        """Allow editing password credentials when authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "credential_name": "edited-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "username": "edited-credential-username",
            "password": "edited-credential-password",
            "user": self.user.id,
        }
        self._get_edit_object("credential", self.credential.id)
        self._post_edit_object(
            "credential",
            self.credential.id,
            data["credential_name"],
            data=data,
            expected_url="/credential_list",
        )

    def test_password_credential_edit_not_authenticated(self):
        """Redirect unauthenticated password credential edits."""
        data = {
            "credential_name": "edited-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "username": "edited-credential-username",
            "password": "edited-credential-password",
            "user": self.user.id,
        }
        response = self.client.post(
            reverse("edit_object", args=["credential", str(self.credential.id)]),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/edit/credential/{self.credential.id}",
        )

    def test_key_credential_add_authenticated(self):
        """Test adding a key credential while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "credential_name": "new-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_KEY,
            "username": "new-credential-username",
            "private_key": "new-credential-key",
            "user": self.user.id,
        }
        self._get_add_object("credential")
        self._post_add_object(
            "credential",
            data["credential_name"],
            data=data,
            expected_url="/credential_list",
        )

    def test_key_credential_add_not_authenticated(self):
        """Redirect unauthenticated key credential creation."""
        data = {
            "credential_name": "new-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_KEY,
            "username": "new-credential-username",
            "private_key": "new-credential-key",
            "user": self.user.id,
        }
        response = self.client.post(reverse("add_object", args=["credential"]), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/add/credential")

    def test_key_credential_edit_authenticated(self):
        """Allow editing key credentials when authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "credential_name": "edited-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_KEY,
            "username": "edited-credential-username",
            "private_key": "edited-credential-key",
            "user": self.user.id,
        }
        self._get_edit_object("credential", self.credential.id)
        self._post_edit_object(
            "credential",
            self.credential.id,
            data["credential_name"],
            data=data,
            expected_url="/credential_list",
        )

    def test_key_credential_edit_not_authenticated(self):
        """Redirect unauthenticated key credential edits."""
        data = {
            "credential_name": "edited-credential-name",
            "credential_type": Credential.CREDENTIAL_TYPE_KEY,
            "username": "edited-credential-username",
            "private_key": "edited-credential-key",
            "user": self.user.id,
        }
        response = self.client.post(
            reverse("edit_object", args=["credential", str(self.credential.id)]),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/edit/credential/{self.credential.id}",
        )


class LlmApiObjectTests(ObjectViewTestCase):
    """Ensure LLM API CRUD views and fragments behave correctly."""

    def test_llm_api_add_authenticated(self):
        """Test adding a new LLM API while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "provider": LlmApi.PROVIDER_OPENAI,
            "base_url": "new-llmapi.example.com",
            "api_key": "mykey",
            "user": self.user.id,
        }
        self._get_add_object("llm_api")
        self._post_add_object(
            "llm_api",
            data["base_url"],
            data=data,
            expected_url="/llm_api_list",
        )

    def test_llm_api_add_form_uses_htmx(self):
        """Ensure the LLM API add form wires provider and auth radios with HTMX."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("add_object", args=["llm_api"]))
        self.assertEqual(response.status_code, 200)
        fragment_url = reverse("llm_api_form_fields_fragment")
        self.assertContains(response, f'hx-post="{fragment_url}"')
        self.assertContains(
            response,
            "hx-trigger=\"change from:input[name='provider']\"",
        )
        self.assertNotContains(response, "hx-vals=")
        self.assertNotContains(response, "llm_api_form.js")

    def test_llm_api_edit_authenticated(self):
        """Test editing an existing LLM API while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "provider": LlmApi.PROVIDER_OPENAI,
            "base_url": "edited-llmapi.example.com",
            "api_key": "mykey",
            "user": self.user.id,
        }
        self._get_edit_object("llm_api", self.llm_api.id)
        self._post_edit_object(
            "llm_api",
            self.llm_api.id,
            data["base_url"],
            data=data,
            expected_url="/llm_api_list",
        )


class SecurityProfileObjectTests(ObjectViewTestCase):
    """Ensure security profile CRUD views behave correctly."""

    def test_security_profile_add_authenticated(self):
        """Test adding a new security profile while authenticated."""
        self.client.login(username="testuser", password="password")
        data = {
            "name": "Lockdown",
            "description": "Restrict to diagnostic commands.",
            "rules": "Disallow writes, allow read-only command execution.",
            "user": self.user.id,
        }
        self._get_add_object("security_profile")
        self._post_add_object(
            "security_profile",
            data["name"],
            data=data,
            expected_url="/security_profile_list",
        )


class ObjectListCopyTests(ObjectViewTestCase):
    """Ensure object listings surface contextual descriptions."""

    def test_credentials_list_uses_descriptive_copy(self):
        """Validate the credentials list describes SSH usage."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("credential_list"))
        self.assertContains(
            response,
            (
                "Credentials are used to authenticate to Bastion Hosts and Target Hosts over "
                "SSH. Supports private keys or passwords."
            ),
        )

    def test_bastion_host_list_uses_descriptive_copy(self):
        """Validate the bastion host list explains jump-box usage."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("bastion_host_list"))
        self.assertContains(
            response,
            (
                "Bastion Hosts act as jump boxes for private networks. Provide the hostname "
                "and port the runner should use to reach your targets."
            ),
        )

    def test_target_host_list_uses_descriptive_copy(self):
        """Validate the target host list explains automation targets."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("target_host_list"))
        self.assertContains(
            response,
            (
                "Target Hosts are the servers the LLM runs commands on to fulfill your "
                "instructions."
            ),
        )

    def test_security_profile_list_uses_descriptive_copy(self):
        """Validate the security profile list explains guardrails."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("security_profile_list"))
        self.assertContains(
            response,
            (
                "Security Profiles are sets of rules that restrict what commands the LLM can "
                "run on the Target Host."
            ),
        )

    def test_job_template_list_uses_descriptive_copy(self):
        """Validate the job template list explains reuse intent."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("job_template_list"))
        self.assertContains(
            response,
            (
                "Job Templates save Job configurations so users can rerun predefined Jobs "
                "quickly."
            ),
        )

    def test_job_template_row_links_to_edit(self):
        """Ensure clicking a job template row navigates to the edit page."""
        self.client.force_login(self.user)
        job_template = factories.create_job_template(user=self.user)
        response = self.client.get(reverse("job_template_list"))
        edit_url = reverse("edit_object", args=["job_template", job_template.id])
        self.assertContains(response, f"window.location='{edit_url}'")

    def test_job_list_uses_descriptive_copy(self):
        """Validate the job list explains execution context."""
        self.client.force_login(self.user)
        response = self.client.get(reverse("job_list"))
        self.assertContains(
            response,
            ("Jobs execute your instructions against one or more Target Hosts."),
        )


class CredentialIsolationTests(TestCase):
    """Ensure forms only expose credentials owned by the current user."""

    def setUp(self):
        """Create two users and scoped assets for filtering."""
        self.user = factories.create_user(
            username="isolated",
            email="isolated@example.com",
            password="password",
        )
        self.other_user = factories.create_user(
            username="someoneelse",
            email="other@example.com",
            password="password",
        )
        self.own_credential = factories.create_credential(
            credential_name="own-credential",
            user=self.user,
        )
        self.other_credential = factories.create_credential(
            credential_name="other-credential",
            user=self.other_user,
        )
        self.target_host = factories.create_target_host(user=self.user)
        self.llm_api = factories.create_llm_api(user=self.user)
        self.client.force_login(self.user)

    def test_job_template_form_filters_credentials_to_user(self):
        """Ensure job template creation shows only the current user's credentials."""
        response = self.client.get(reverse("add_object", args=["job_template"]))

        self.assertContains(response, self.own_credential.credential_name)
        self.assertNotContains(response, self.other_credential.credential_name)

    def test_job_form_filters_credentials_to_user(self):
        """Ensure job creation shows only the current user's credentials."""
        response = self.client.get(reverse("create_job"))

        self.assertContains(response, self.own_credential.credential_name)
        self.assertNotContains(response, self.other_credential.credential_name)

    def test_target_host_group_form_filters_hosts_to_user(self):
        """Ensure target host group creation lists only the user's target hosts."""
        other_host = factories.create_target_host(
            hostname="other-host.example.com",
            user=self.other_user,
        )

        response = self.client.get(reverse("add_object", args=["target_host_group"]))

        self.assertContains(response, self.target_host.hostname)
        self.assertNotContains(response, other_host.hostname)
