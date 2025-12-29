# Path: simplectl/tests_legacy/test_ssherlock_server_views_objects_admin.py
# Description: Test routing, ownership, and list views for server objects.
"""Validate admin-focused Simplectl server object views."""
# Django model managers are dynamic and shared test scaffolding repeats setup,
# so pylint requires disabling the related warnings.

import re
import uuid

from django.apps import apps
from django.test import TestCase, override_settings
from django.urls import resolve, reverse
from simplectl_server import views as server_views
from simplectl_server.models import (
    BastionHost,
    Credential,
    Job,
    LlmApi,
    SecurityProfile,
    TargetHost,
)
from tests import factories

from .test_simplectl_server_views_objects_shared import ObjectViewTestCase


class ObjectViewRoutingTests(TestCase):
    """Ensure CRUD endpoints route through generic view classes."""

    def test_add_object_routes_to_generic_create_view(self):
        """Ensure the add-object endpoint relies on the generic create view."""
        expected_class = getattr(server_views, "ObjectCreateView", None)
        self.assertIsNotNone(expected_class)
        resolver_match = resolve(reverse("add_object", args=["bastion_host"]))
        resolved_class = getattr(resolver_match.func, "view_class", None)
        self.assertEqual(resolved_class, expected_class)

    def test_edit_object_routes_to_generic_update_view(self):
        """Ensure the edit-object endpoint relies on the generic update view."""
        expected_class = getattr(server_views, "ObjectUpdateView", None)
        self.assertIsNotNone(expected_class)
        resolver_match = resolve(
            reverse("edit_object", args=["credential", uuid.uuid4()]),
        )
        resolved_class = getattr(resolver_match.func, "view_class", None)
        self.assertEqual(resolved_class, expected_class)

    def test_delete_object_routes_to_generic_delete_view(self):
        """Ensure the delete endpoint relies on the generic delete view."""
        expected_class = getattr(server_views, "ObjectDeleteView", None)
        self.assertIsNotNone(expected_class)
        resolver_match = resolve(
            reverse("delete_object", args=["llm_api", uuid.uuid4()]),
        )
        resolved_class = getattr(resolver_match.func, "view_class", None)
        self.assertEqual(resolved_class, expected_class)

    def test_object_lists_route_to_generic_list_view(self):
        """Ensure every object list view uses the shared generic list view."""
        expected_class = getattr(server_views, "ObjectListView", None)
        self.assertIsNotNone(expected_class)
        list_view_names = [
            "bastion_host_list",
            "credential_list",
            "llm_api_list",
            "security_profile_list",
            "target_host_list",
            "job_list",
            "job_template_list",
        ]
        for view_name in list_view_names:
            with self.subTest(view_name=view_name):
                resolver_match = resolve(reverse(view_name))
                resolved_class = getattr(resolver_match.func, "view_class", None)
                self.assertEqual(resolved_class, expected_class)


class ObjectDescriptionRenderingTests(ObjectViewTestCase):
    """Ensure description fields use full-width styling in list views."""

    def setUp(self):
        """Authenticate the shared user to load list views."""
        self.client.force_login(self.user)

    def test_description_cell_avoids_truncation_classes(self):
        """Render a list view and confirm description text is unconstrained."""
        response = self.client.get(reverse("security_profile_list"))
        self.assertContains(response, self.security_profile.description)
        html = response.content.decode("utf-8")
        match = re.search(
            rf'<span class="([^"]+)">{re.escape(self.security_profile.description)}</span>',
            html,
        )
        self.assertIsNotNone(match)
        classes = match.group(1)
        self.assertIn("whitespace-pre-wrap", classes)
        self.assertIn("w-full", classes)
        self.assertNotIn("truncate", classes)
        self.assertNotIn("max-w-[", classes)


class InvalidObjectRoutingTests(ObjectViewTestCase):
    """Ensure invalid model identifiers return 404 responses."""

    def test_get_add_invalid_object(self):
        """Verify GET request returns 404 to add invalid objects."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("add_object", args=["invalid_object"]))
        self.assertEqual(response.status_code, 404)

    def test_get_edit_invalid_object(self):
        """Verify GET request returns 404 to edit invalid objects."""
        self.client.login(username="testuser", password="password")
        iid = uuid.uuid4()
        response = self.client.get(
            reverse("edit_object", args=["invalid_object", str(iid)]),
        )
        self.assertEqual(response.status_code, 404)

    def test_post_add_invalid_object(self):
        """Verify POST request returns 404 to add invalid objects."""
        self.client.login(username="testuser", password="password")
        data = {"object_name": "invalid_object"}
        response = self.client.post(
            reverse("add_object", args=["invalid_object"]),
            data,
        )
        self.assertEqual(response.status_code, 404)

    def test_post_edit_invalid_object(self):
        """Verify POST request returns 404 to edit invalid objects."""
        self.client.login(username="testuser", password="password")
        data = {"object_name": "edited-invalid_object"}
        iid = uuid.uuid4()
        response = self.client.post(
            reverse("edit_object", args=["invalid_object", str(iid)]),
            data,
        )
        self.assertEqual(response.status_code, 404)


class ObjectOwnershipTests(TestCase):
    """Enforce ownership checks for object edit and delete views."""

    def setUp(self):
        """Create an owner, non-owner, and a shared bastion host."""
        self.owner = factories.create_user(
            username="object-owner",
            email="object.owner@example.com",
            password="password123",
        )
        self.other_user = factories.create_user(
            username="object-viewer",
            email="object.viewer@example.com",
            password="password123",
        )
        self.bastion_host = factories.create_bastion_host(
            user=self.owner,
            hostname="owner-bastion.example.com",
            port=2222,
        )

    def test_edit_object_returns_404_for_non_owner(self):
        """Return 404 when a non-owner requests the edit view."""
        self.client.login(username="object-viewer", password="password123")
        response = self.client.get(
            reverse("edit_object", args=["bastion_host", str(self.bastion_host.id)]),
        )
        self.assertEqual(response.status_code, 404)

    def test_delete_object_returns_404_for_non_owner(self):
        """Return 404 when a non-owner attempts to delete an object."""
        self.client.login(username="object-viewer", password="password123")
        response = self.client.get(
            reverse("delete_object", args=["bastion_host", str(self.bastion_host.id)]),
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            BastionHost.objects.filter(pk=self.bastion_host.id).exists(),
        )


class JobAddErrorMessageTests(TestCase):
    """Ensure the add job view returns string error messages for prerequisites."""

    @classmethod
    def setUpTestData(cls):
        """Create a reusable authenticated user."""
        cls.user = factories.create_user(
            username="job-prereq-tester",
            email="job.prereq@example.com",
            password="password",
        )

    def _login(self) -> None:
        """Authenticate the shared test client."""
        self.client.login(username="job-prereq-tester", password="password")

    def test_missing_target_hosts_error_is_string(self):
        """Verify missing target hosts yields a single string error message."""
        self._login()
        response = self.client.get(reverse("add_object", args=["job"]))
        self.assertEqual(response.status_code, 200)
        message = response.context["error_message"]
        self.assertIsInstance(message, str)
        self.assertEqual(
            message,
            (
                "No Target Hosts have been created yet. "
                "Please create at least one Target Host before creating a Job."
            ),
        )

    def test_missing_credentials_error_is_string(self):
        """Verify missing credentials yields a single string error message."""
        self._login()
        factories.create_target_host(
            hostname="job-target.example.com",
            port=22,
            user=self.user,
        )
        response = self.client.get(reverse("add_object", args=["job"]))
        self.assertEqual(response.status_code, 200)
        message = response.context["error_message"]
        self.assertIsInstance(message, str)
        self.assertEqual(
            message,
            (
                "No Credentials have been created yet. "
                "Please create at least one Credential before creating a Job."
            ),
        )

    def test_missing_llm_api_error_is_string(self):
        """Verify missing LLM APIs yields a single string error message."""
        self._login()
        factories.create_target_host(
            hostname="job-target.example.com",
            port=22,
            user=self.user,
        )
        factories.create_credential(
            credential_name="job-credential",
            username="job-user",
            password="job-pass",
            user=self.user,
        )
        response = self.client.get(reverse("add_object", args=["job"]))
        self.assertEqual(response.status_code, 200)
        message = response.context["error_message"]
        self.assertIsInstance(message, str)
        self.assertEqual(
            message,
            (
                "No LLM APIs have been created yet. "
                "Please create at least one LLM API before creating a Job."
            ),
        )


class JobTemplateAddErrorMessageTests(TestCase):
    """Ensure the add job template view returns string error messages for prerequisites."""

    @classmethod
    def setUpTestData(cls):
        """Create a reusable authenticated user."""
        cls.user = factories.create_user(
            username="job-template-prereq-tester",
            email="job.template.prereq@example.com",
            password="password",
        )

    def _login(self) -> None:
        """Authenticate the shared test client."""
        self.client.login(username="job-template-prereq-tester", password="password")

    def test_missing_target_hosts_error_is_string(self):
        """Verify missing target hosts yields a single string error message."""
        self._login()
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        message = response.context["error_message"]
        self.assertIsInstance(message, str)
        self.assertEqual(
            message,
            (
                "No Target Hosts have been created yet. "
                "Please create at least one Target Host before creating a Job Template."
            ),
        )

    def test_missing_credentials_error_is_string(self):
        """Verify missing credentials yields a single string error message."""
        self._login()
        factories.create_target_host(
            hostname="job-template-target.example.com",
            port=22,
            user=self.user,
        )
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        message = response.context["error_message"]
        self.assertIsInstance(message, str)
        self.assertEqual(
            message,
            (
                "No Credentials have been created yet. "
                "Please create at least one Credential before creating a Job Template."
            ),
        )

    def test_missing_llm_api_error_is_string(self):
        """Verify missing LLM APIs yields a single string error message."""
        self._login()
        factories.create_target_host(
            hostname="job-template-target.example.com",
            port=22,
            user=self.user,
        )
        factories.create_credential(
            credential_name="job-template-credential",
            username="job-template-user",
            password="job-template-pass",
            user=self.user,
        )
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        message = response.context["error_message"]
        self.assertIsInstance(message, str)
        self.assertEqual(
            message,
            (
                "No LLM APIs have been created yet. "
                "Please create at least one LLM API before creating a Job Template."
            ),
        )


class JobTemplateFormVisibilityTests(ObjectViewTestCase):
    """Ensure job template creation hides disabled controls."""

    def _login(self) -> None:
        """Authenticate with the base user."""
        self.client.login(username="testuser", password="password")

    def test_job_template_form_shows_llm_api_when_flag_enabled(self):
        """Ensure the LLM API selector renders when user-defined APIs are enabled."""
        self._login()
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="llm_api"')

    @override_settings(
        ALLOW_USER_DEFINED_LLM_API=False,
        GLOBAL_LLM_API_CONFIG={
            "provider": "openai",
            "base_url": "https://admin.example.com",
            "api_key": "admin-token",
        },
    )
    def test_job_template_form_hides_llm_api_when_flag_disabled(self):
        """Ensure the LLM API selector is absent when admins manage the config."""
        self._login()
        response = self.client.get(reverse("add_object", args=["job_template"]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="llm_api"')


class TestDeleteObject(TestCase):
    """Tests for the delete_object view."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        cls.bastion_host = factories.create_bastion_host(
            hostname="bastion-host.example.com",
            port=22,
            user=cls.user,
        )
        cls.target_host = factories.create_target_host(
            hostname="target-host.example.com",
            port=22,
            user=cls.user,
        )
        cls.credential = factories.create_credential(
            credential_name="my-credential",
            username="user",
            password="pass",
            user=cls.user,
        )
        cls.llm_api = factories.create_llm_api(
            base_url="https://api.example.com",
            api_key="dummy_key",
            user=cls.user,
        )
        cls.job_template = factories.create_job_template(user=cls.user)

    def _test_delete_object(self, model_name, model_instance, expected_url):
        """Test delete object functionality."""
        response = self.client.post(
            reverse("delete_object", args=[model_name, str(model_instance.id)]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, expected_url)

        with self.assertRaises(model_instance.__class__.DoesNotExist):
            model_instance.__class__.objects.get(id=model_instance.id)

    def test_delete_bastion_host_authenticated(self):
        """Test deleting a bastion host while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_delete_object(
            "bastion_host",
            self.bastion_host,
            "/bastion_host_list",
        )

    def test_delete_bastion_host_not_authenticated(self):
        """Test deleting a bastion host while not authenticated redirects to login page."""
        response = self.client.post(
            reverse("delete_object", args=["bastion_host", str(self.bastion_host.id)]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"/accounts/login/?next=/delete/bastion_host/{self.bastion_host.id}",
        )

    def test_delete_object_redirects_to_referer(self):
        """Test delete_object uses HTTP_REFERER when present."""
        self.client.login(username="testuser", password="password")
        bastion = BastionHost.objects.create(
            hostname="temp.example.com",
            port=22,
            user=self.user,
        )
        referer = "/custom/page/"
        response = self.client.post(
            reverse("delete_object", args=["bastion_host", str(bastion.id)]),
            HTTP_REFERER=referer,
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], referer)

    def test_delete_target_host_authenticated(self):
        """Test deleting a target host while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_delete_object("target_host", self.target_host, "/target_host_list")

    def test_delete_credential_authenticated(self):
        """Test deleting a credential while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_delete_object("credential", self.credential, "/credential_list")

    def test_delete_llm_api_authenticated(self):
        """Test deleting an LLM API while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_delete_object("llm_api", self.llm_api, "/llm_api_list")

    def test_delete_job_template_authenticated(self):
        """Test deleting a job template while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_delete_object(
            "job_template",
            self.job_template,
            "/job_template_list",
        )


class TestListViews(TestCase):
    """Tests for list views."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        cls.bastion_host = factories.create_bastion_host(
            hostname="bastion-host.example.com",
            port=22,
            user=cls.user,
        )
        cls.credential = factories.create_credential(
            credential_name="my-credential",
            username="user",
            password="pass",
            user=cls.user,
        )
        cls.llm_api = factories.create_llm_api(
            base_url="https://api.example.com",
            api_key="dummy_key",
            user=cls.user,
        )
        cls.security_profile = factories.create_security_profile(
            user=cls.user,
            name="Production",
            rules="Allow safe commands only.",
            description="Production profile.",
        )
        cls.target_host = factories.create_target_host(
            hostname="target-host.example.com",
            port=22,
            user=cls.user,
        )
        cls.job = factories.create_job(user=cls.user, llm_api=cls.llm_api)
        cls.job_template = factories.create_job_template(
            user=cls.user,
            target_hosts=[cls.target_host],
        )

    def _test_list_view(self, view_name, expected_objects):
        """Test list views."""
        response = self.client.get(reverse(view_name))
        self.assertEqual(response.status_code, 200)
        for obj in expected_objects:
            self.assertContains(response, str(obj))

    def test_bastion_host_list_authenticated(self):
        """Test listing bastion hosts while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_list_view("bastion_host_list", [self.bastion_host])

    def test_bastion_host_list_not_authenticated(self):
        """Test listing bastion hosts while not authenticated redirects to login page."""
        response = self.client.get(reverse("bastion_host_list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/bastion_host_list")

    def test_credential_list_authenticated(self):
        """Test listing credentials while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_list_view("credential_list", [self.credential])

    def test_credential_list_not_authenticated(self):
        """Test listing credentials while not authenticated redirects to login page."""
        response = self.client.get(reverse("credential_list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/credential_list")

    def test_llm_api_list_authenticated(self):
        """Test listing LLM APIs while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_list_view("llm_api_list", [self.llm_api])

    def test_llm_api_list_not_authenticated(self):
        """Test listing LLM APIs while not authenticated redirects to login page."""
        response = self.client.get(reverse("llm_api_list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/llm_api_list")

    @override_settings(
        ALLOW_USER_DEFINED_LLM_API=False,
        GLOBAL_LLM_API_CONFIG={
            "provider": "openai",
            "base_url": "https://admin-llm",
            "api_key": "admin-token",
        },
    )
    def test_llm_api_list_returns_404_when_feature_disabled(self):
        """Ensure LLM API pages are unavailable when the admin manages the config."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("llm_api_list"))
        self.assertEqual(response.status_code, 404)

    def test_security_profile_list_authenticated(self):
        """Test listing security profiles while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_list_view("security_profile_list", [self.security_profile])

    def test_security_profile_list_not_authenticated(self):
        """Test listing security profiles while not authenticated redirects to login page."""
        response = self.client.get(reverse("security_profile_list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/security_profile_list")

    def test_target_host_list_authenticated(self):
        """Test listing target hosts while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_list_view("target_host_list", [self.target_host])

    def test_target_host_list_not_authenticated(self):
        """Test listing target hosts while not authenticated redirects to login page."""
        response = self.client.get(reverse("target_host_list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/target_host_list")

    def test_job_list_authenticated(self):
        """Test listing jobs while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_list_view("job_list", [self.job])

    def test_job_list_not_authenticated(self):
        """Test listing jobs while not authenticated redirects to login page."""
        response = self.client.get(reverse("job_list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/job_list")

    def test_job_template_list_authenticated(self):
        """Test listing job templates while authenticated."""
        self.client.login(username="testuser", password="password")
        self._test_list_view("job_template_list", [self.job_template])

    def test_job_template_list_not_authenticated(self):
        """Test listing templates while not authenticated redirects to login."""
        response = self.client.get(reverse("job_template_list"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/job_template_list")

    def test_empty_bastion_host_list(self):
        """Test listing bastion hosts when none exist."""
        self.client.login(username="testuser", password="password")
        BastionHost.objects.all().delete()
        self._test_list_view("bastion_host_list", [])

    def test_empty_credential_list(self):
        """Test listing credentials when none exist."""
        self.client.login(username="testuser", password="password")
        Credential.objects.all().delete()
        self._test_list_view("credential_list", [])

    def test_empty_llm_api_list(self):
        """Test listing LLM APIs when none exist."""
        self.client.login(username="testuser", password="password")
        LlmApi.objects.all().delete()
        self._test_list_view("llm_api_list", [])

    def test_empty_security_profile_list(self):
        """Test listing security profiles when none exist."""
        self.client.login(username="testuser", password="password")
        SecurityProfile.objects.all().delete()
        self._test_list_view("security_profile_list", [])

    def test_empty_target_host_list(self):
        """Test listing target hosts when none exist."""
        self.client.login(username="testuser", password="password")
        TargetHost.objects.all().delete()
        self._test_list_view("target_host_list", [])

    def test_empty_job_list(self):
        """Test listing jobs when none exist."""
        self.client.login(username="testuser", password="password")
        Job.objects.all().delete()
        self._test_list_view("job_list", [])

    def test_empty_job_template_list(self):
        """Test listing job templates when none exist."""
        self.client.login(username="testuser", password="password")
        job_template_model = apps.get_model("simplectl_server", "JobTemplate")
        job_template_model.objects.all().delete()
        self._test_list_view("job_template_list", [])
