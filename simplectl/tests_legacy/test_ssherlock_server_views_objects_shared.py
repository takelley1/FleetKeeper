# Path: simplectl/tests_legacy/test_ssherlock_server_views_objects_shared.py
# Description: Share base helpers used by object view test modules.
"""Provide shared helpers for Simplectl object view tests."""
# Shared fixtures intentionally match other test modules, so disable duplicate code warnings.

from django.test import TestCase
from django.urls import reverse
from tests import factories


class ObjectViewTestCase(TestCase):
    """Provide shared helpers for object CRUD view tests."""

    @classmethod
    def setUpTestData(cls):
        """Create reusable objects for CRUD operations."""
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
        cls.target_host = factories.create_target_host(
            hostname="target-host.example.com",
            port=22,
            user=cls.user,
        )
        cls.security_profile = factories.create_security_profile(
            user=cls.user,
            name="Existing Profile",
            rules="Allow safe commands only.",
            description="Baseline profile.",
        )

    def _get_add_object(self, model_name: str) -> None:
        """Assert that the add-object form renders correctly."""
        response = self.client.get(reverse("add_object", args=[model_name]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "objects/add_object.html")
        if model_name == "credential":
            self.assertContains(response, 'name="sudo_password"')
            self.assertContains(
                response,
                "Password used when a job needs sudo privilege escalation.",
            )

    def _get_edit_object(self, model_name: str, iid) -> None:
        """Assert that the edit-object form renders correctly."""
        response = self.client.get(reverse("edit_object", args=[model_name, str(iid)]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "objects/edit_object.html")
        if model_name == "credential":
            self.assertContains(response, 'name="sudo_password"')
            self.assertContains(
                response,
                "Password used when a job needs sudo privilege escalation.",
            )

    def _post_add_object(
        self,
        model_name: str,
        new_object_str: str,
        *,
        data: dict,
        expected_url: str,
    ) -> None:
        """Post to the add-object endpoint and confirm the object appears in listings."""
        response_add = self.client.post(reverse("add_object", args=[model_name]), data)
        self.assertEqual(response_add.status_code, 302)
        self.assertRedirects(response_add, expected_url)
        response_list = self.client.get(reverse(f"{model_name}_list"))
        self.assertContains(response_list, new_object_str)

    def _post_edit_object(
        self,
        model_name: str,
        iid,
        edited_object_str: str,
        *,
        data: dict,
        expected_url: str,
    ) -> None:
        """Post to the edit-object endpoint and confirm updates reflect in listings."""
        response = self.client.post(
            reverse("edit_object", args=[model_name, str(iid)]),
            data,
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, expected_url)
        response_list = self.client.get(reverse(f"{model_name}_list"))
        self.assertContains(response_list, edited_object_str)


class CredentialFormRenderingTests(ObjectViewTestCase):
    """Ensure credential add/edit forms surface sudo fields."""

    def setUp(self):
        """Authenticate the shared user for form access."""
        self.client.force_login(self.user)

    def test_add_object_shows_sudo_password(self):
        """Render the credential add form and confirm sudo password field appears."""
        self._get_add_object("credential")

    def test_edit_object_shows_sudo_password(self):
        """Render the credential edit form and confirm sudo password field appears."""
        self._get_edit_object("credential", self.credential.id)
