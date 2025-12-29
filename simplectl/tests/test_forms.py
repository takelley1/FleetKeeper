# Path: simplectl/tests/test_forms.py
# Description: Validate Simplectl form behaviors.
"""Tests for Simplectl form validation."""

from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from simplectl_server import forms
from simplectl_server.models import Host, HostGroup


class FormTests(TestCase):
    """Exercise form validation and scoping."""

    def setUp(self) -> None:
        """Create a user and host fixture."""
        self.user = get_user_model().objects.create_user(
            username="form-admin",
            email="form@example.com",
            password="strong-password-123",
        )
        self.host = Host.objects.create(
            user=self.user,
            hostname="form-host.local",
        )
        self.group = HostGroup.objects.create(
            user=self.user,
            name="Form Group",
            description="",
        )

    def test_custom_user_creation_form_password_mismatch(self) -> None:
        """Reject mismatched passwords."""
        form = forms.CustomUserCreationForm(
            data={
                "username": "tester",
                "email": "tester@example.com",
                "password1": "password-123",
                "password2": "password-456",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_custom_user_creation_form_password_length(self) -> None:
        """Reject overly long passwords."""
        long_password = "x" * 257
        form = forms.CustomUserCreationForm(
            data={
                "username": "tester",
                "email": "tester@example.com",
                "password1": long_password,
                "password2": long_password,
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_custom_user_creation_form_requires_password_confirmation(self) -> None:
        """Require a password confirmation entry."""
        form = forms.CustomUserCreationForm(
            data={
                "username": "tester",
                "email": "tester@example.com",
                "password1": "strong-password-123",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_custom_user_creation_form_clean_allows_empty_password2(self) -> None:
        """Return empty password2 values without validation."""
        form = forms.CustomUserCreationForm()
        form.cleaned_data = {"password1": "example", "password2": ""}

        self.assertEqual(form.clean_password2(), "")

    def test_custom_user_creation_form_valid(self) -> None:
        """Accept valid signup data."""
        form = forms.CustomUserCreationForm(
            data={
                "username": "tester",
                "email": "tester@example.com",
                "password1": "strong-password-123",
                "password2": "strong-password-123",
            },
        )

        self.assertTrue(form.is_valid())

    def test_custom_user_creation_form_weak_password(self) -> None:
        """Reject weak passwords flagged by validators."""
        form = forms.CustomUserCreationForm(
            data={
                "username": "tester",
                "email": "tester@example.com",
                "password1": "password",
                "password2": "password",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    @mock.patch("simplectl_server.forms.password_validation.validate_password")
    def test_custom_user_creation_form_uses_validator_errors(
        self,
        validate_password_mock: mock.Mock,
    ) -> None:
        """Surface password validator errors in the form."""
        validate_password_mock.side_effect = ValidationError(["Too weak."])
        form = forms.CustomUserCreationForm(
            data={
                "username": "tester",
                "email": "tester@example.com",
                "password1": "strong-password-123",
                "password2": "strong-password-123",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("Too weak.", form.errors.get("password2", []))

    def test_host_group_form_scopes_hosts(self) -> None:
        """Restrict host selection to the current user."""
        form = forms.HostGroupForm(user=self.user)

        self.assertIn(self.host, form.fields["hosts"].queryset)
        form_without_user = forms.HostGroupForm()
        self.assertNotIn(self.host, form_without_user.fields["hosts"].queryset)

    def test_host_form_applies_default_classes(self) -> None:
        """Apply baseline styling to host form fields."""
        form = forms.HostForm()

        for field in form.fields.values():
            self.assertIn(
                "bg-gray-900/60",
                field.widget.attrs.get("class", ""),
            )

    def test_host_command_form_requires_command(self) -> None:
        """Require a command for host actions."""
        form = forms.HostCommandForm(data={"command": ""})

        self.assertFalse(form.is_valid())
        self.assertIn("command", form.errors)

    def test_host_command_form_accepts_command(self) -> None:
        """Accept valid commands for host actions."""
        form = forms.HostCommandForm(data={"command": "uptime"})

        self.assertTrue(form.is_valid())

    def test_account_email_form_accepts_valid_email(self) -> None:
        """Accept a valid email update submission."""
        form = forms.AccountEmailForm(data={"new_email": "new@example.com"})

        self.assertTrue(form.is_valid())

    def test_account_email_form_uses_full_width_input(self) -> None:
        """Use full-width input styling for the account email form."""
        form = forms.AccountEmailForm()

        classes = form.fields["new_email"].widget.attrs.get("class", "")
        self.assertIn("w-full", classes)
        self.assertNotIn("w-1/2", classes)

    def test_account_password_form_rejects_bad_current_password(self) -> None:
        """Reject password updates with a bad current password."""
        form = forms.AccountPasswordForm(
            user=self.user,
            data={
                "current_password": "wrong-password",
                "new_password1": "new-strong-password-123",
                "new_password2": "new-strong-password-123",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("current_password", form.errors)

    def test_account_password_form_uses_full_width_inputs(self) -> None:
        """Use full-width inputs for the account password form."""
        form = forms.AccountPasswordForm(user=self.user)

        for field_name in ("current_password", "new_password1", "new_password2"):
            classes = form.fields[field_name].widget.attrs.get("class", "")
            self.assertIn("w-full", classes)
            self.assertNotIn("w-1/2", classes)

    def test_account_password_form_rejects_mismatch(self) -> None:
        """Reject password updates when new passwords differ."""
        form = forms.AccountPasswordForm(
            user=self.user,
            data={
                "current_password": "strong-password-123",
                "new_password1": "new-strong-password-123",
                "new_password2": "other-password-123",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("new_password2", form.errors)

    def test_account_password_form_rejects_long_password(self) -> None:
        """Reject new passwords exceeding the length limit."""
        long_password = "x" * 257
        form = forms.AccountPasswordForm(
            user=self.user,
            data={
                "current_password": "strong-password-123",
                "new_password1": long_password,
                "new_password2": long_password,
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("new_password2", form.errors)

    def test_account_password_form_accepts_valid_submission(self) -> None:
        """Accept valid password updates."""
        form = forms.AccountPasswordForm(
            user=self.user,
            data={
                "current_password": "strong-password-123",
                "new_password1": "new-strong-password-123",
                "new_password2": "new-strong-password-123",
            },
        )

        self.assertTrue(form.is_valid())

    def test_account_password_form_clean_allows_empty_confirmation(self) -> None:
        """Return empty values without password validation."""
        form = forms.AccountPasswordForm(user=self.user)
        form.cleaned_data = {"new_password1": "example", "new_password2": ""}

        self.assertEqual(form.clean_new_password2(), "")

    @mock.patch("simplectl_server.forms.password_validation.validate_password")
    def test_account_password_form_uses_validator_errors(
        self,
        validate_password_mock: mock.Mock,
    ) -> None:
        """Surface password validator errors in account forms."""
        validate_password_mock.side_effect = ValidationError(["Too weak."])
        form = forms.AccountPasswordForm(
            user=self.user,
            data={
                "current_password": "strong-password-123",
                "new_password1": "new-strong-password-123",
                "new_password2": "new-strong-password-123",
            },
        )

        self.assertFalse(form.is_valid())
        self.assertIn("Too weak.", form.errors.get("new_password2", []))

    def test_pretty_json_textarea_formats_values(self) -> None:
        """Format JSON values for display."""
        widget = forms.PrettyJSONTextarea()

        self.assertEqual(widget.format_value(None), "")
        self.assertEqual(widget.format_value("{invalid"), "{invalid")
        self.assertIn("\n", widget.format_value('{"ok": true}'))
        self.assertIn("\n", widget.format_value({"ok": True}))

    def test_pretty_json_textarea_handles_unserializable_values(self) -> None:
        """Fall back to the base formatter for unsupported types."""

        class NonSerializable:
            """Provide a deterministic string for non-serializable values."""

            def __str__(self) -> str:
                """Return a fixed string value."""
                return "not-json"

        widget = forms.PrettyJSONTextarea()

        self.assertEqual(widget.format_value(NonSerializable()), "not-json")
