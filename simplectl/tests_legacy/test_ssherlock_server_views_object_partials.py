# Path: simplectl/tests_legacy/test_ssherlock_server_views_object_partials.py
# Description: Validate HTMX fragment views for object forms.
"""Tests for object partial views powering HTMX-enhanced flows."""

from types import SimpleNamespace
from unittest import mock

from django.test import Client, TestCase
from django.urls import reverse
from simplectl_server.models import LlmApi
from tests import factories


class ObjectPartialViewTests(TestCase):
    """Ensure partial rendering logic exposes expected context."""

    def setUp(self):
        """Authenticate a reusable test client."""
        self.client = Client()
        self.user = factories.create_user(
            username="partial-user",
            email="partial@example.com",
            password="password123",
        )
        self.client.login(username="partial-user", password="password123")

    def test_llm_api_fragment_marks_secret_fields_as_renderable(self):
        """Ensure secret widgets opt into rendering existing values."""
        response = self.client.post(
            reverse("llm_api_form_fields_fragment"),
            data={
                "provider": LlmApi.PROVIDER_BEDROCK,
                "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
            },
        )

        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertTrue(form.fields["api_key"].widget.render_value)
        self.assertTrue(form.fields["aws_secret_access_key"].widget.render_value)
        self.assertEqual(response.context["provider_value"], LlmApi.PROVIDER_BEDROCK)
        self.assertEqual(response.context["auth_value"], LlmApi.AWS_AUTH_ASSUME_ROLE)

    @mock.patch("simplectl_server.views.object_partials.LlmApiForm")
    def test_llm_api_fragment_handles_missing_secret_fields(self, mock_form_class):
        """Ensure the fragment tolerates forms missing optional secret fields."""
        widget = SimpleNamespace(render_value=False)
        form_instance = mock_form_class.return_value
        form_instance.fields = {"api_key": SimpleNamespace(widget=widget)}
        response = self.client.post(
            reverse("llm_api_form_fields_fragment"),
            data={
                "provider": LlmApi.PROVIDER_OPENAI,
                "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(form_instance.fields["api_key"].widget.render_value)

    def test_job_form_fragment_clears_errors_for_htmx_requests(self):
        """Ensure HTMX refreshes do not surface validation errors."""
        response = self.client.post(
            reverse("job_form_fields_fragment"),
            data={},
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].errors)

    @mock.patch("simplectl_server.views.object_partials.JobForm")
    def test_job_form_fragment_preserves_errors_without_htmx(self, mock_job_form):
        """Ensure non-HTMX requests retain any existing form errors."""
        form_instance = mock_job_form.return_value
        form_instance.errors = {"field": ["required"]}
        form_instance._errors = form_instance.errors

        response = self.client.post(
            reverse("job_form_fields_fragment"),
            data={},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"], form_instance)
        self.assertEqual(response.context["form"].errors, {"field": ["required"]})

    @mock.patch("simplectl_server.services.llm_api_config.user_llm_selection_enabled")
    def test_llm_api_fragment_returns_not_found_when_disabled(self, mock_feature_flag):
        """Ensure the fragment is inaccessible when user LLM selection is disabled."""
        mock_feature_flag.return_value = False

        response = self.client.post(reverse("llm_api_form_fields_fragment"), data={})

        self.assertEqual(response.status_code, 404)
