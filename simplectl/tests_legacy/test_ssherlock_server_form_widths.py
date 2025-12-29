# Path: simplectl/tests_legacy/test_ssherlock_server_form_widths.py
# Description: Ensure single-line form fields render at half-width across Simplectl.
"""Validate single-line form widths across forms and templates."""

from types import SimpleNamespace

from django.test import TestCase
from django.urls import reverse
from simplectl_server.forms import (
    BastionHostForm,
    CredentialForm,
    CustomUserCreationForm,
    JobForm,
    JobTemplateForm,
    LlmApiForm,
    MfaChallengeForm,
    MfaSetupForm,
    PurchaseCreditsForm,
    SecurityProfileForm,
    TargetHostForm,
    TargetHostGroupForm,
)
from tests import factories


class FormWidgetWidthTests(TestCase):
    """Assert that single-line form widgets use half-width styling."""

    def assert_widget_half_width(self, widget):
        """Ensure widget classes include half-width styling."""
        classes = widget.attrs.get("class", "")
        self.assertIn("w-1/2", classes)

    def test_core_forms_apply_half_width_to_single_line_fields(self):
        """Verify single-line form widgets render with half-width widths."""
        forms_and_fields = [
            (
                CustomUserCreationForm(),
                ["username", "email", "password1", "password2"],
            ),
            (MfaChallengeForm(), ["otp"]),
            (MfaSetupForm(), ["otp"]),
            (
                CredentialForm(),
                [
                    "credential_name",
                    "description",
                    "username",
                    "password",
                    "sudo_password",
                ],
            ),
            (BastionHostForm(), ["hostname", "description", "port"]),
            (TargetHostForm(), ["hostname", "description", "port"]),
            (TargetHostGroupForm(), ["name", "description"]),
            (SecurityProfileForm(), ["name", "description"]),
            (
                LlmApiForm(),
                [
                    "base_url",
                    "description",
                    "api_key",
                    "aws_region",
                    "bedrock_model_id",
                    "aws_endpoint_url",
                    "aws_profile_name",
                    "aws_access_key_id",
                    "aws_secret_access_key",
                    "aws_session_token",
                    "aws_role_arn",
                    "aws_role_session_name",
                    "aws_external_id",
                    "bedrock_anthropic_version",
                ],
            ),
            (
                JobForm(),
                [
                    "llm_api",
                    "bastion_host",
                    "credentials_for_bastion_host",
                    "credentials_for_target_host",
                    "security_profile",
                    "max_steps",
                ],
            ),
            (JobTemplateForm(), ["name", "description"]),
            (
                PurchaseCreditsForm(
                    credit_packs=[SimpleNamespace(id=1, name="Starter", credits=10)],
                ),
                ["payment_reference"],
            ),
        ]
        for form_instance, field_names in forms_and_fields:
            for field_name in field_names:
                with self.subTest(
                    form=form_instance.__class__.__name__, field=field_name
                ):
                    self.assert_widget_half_width(
                        form_instance.fields[field_name].widget
                    )


class FormTemplateWidthTests(TestCase):
    """Assert rendered templates size single-line fields to half-width."""

    def _assert_fields_half_width(self, response_text, field_ids):
        for field_id in field_ids:
            pattern = rf'id="{field_id}"[^>]*w-1/2'
            self.assertRegex(response_text, pattern)

    def test_login_form_inputs_are_half_width(self):
        """Ensure login inputs render at half the container width."""
        response = self.client.get(reverse("custom_login"))
        content = response.content.decode()
        self._assert_fields_half_width(content, ["username", "password"])

    def test_signup_form_inputs_are_half_width(self):
        """Ensure signup inputs render at half the container width."""
        response = self.client.get(reverse("signup"))
        content = response.content.decode()
        self._assert_fields_half_width(
            content,
            ["username", "email", "password1", "password2"],
        )

    def test_account_forms_inputs_are_half_width(self):
        """Ensure account form inputs render at half the container width."""
        user = factories.create_user(password="password123")
        self.client.login(username=user.username, password="password123")
        response = self.client.get(reverse("account"))
        content = response.content.decode()
        self._assert_fields_half_width(
            content,
            ["new_email", "new_password", "confirm_password"],
        )
