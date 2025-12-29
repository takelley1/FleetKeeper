# Path: simplectl/tests_legacy/test_ssherlock_server_forms_accounts.py
# Description: Exercise account-focused Simplectl forms.
"""Account form tests for Simplectl."""

from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from simplectl_server.forms import CustomUserCreationForm, MfaChallengeForm


class TestCustomUserCreationForm(TestCase):
    """Test suite for the `CustomUserCreationForm`."""

    def test_valid_user_creation_form(self):
        """Ensure a valid form passes validation."""
        form_data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password1": "complexpassword123",
            "password2": "complexpassword123",
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_invalid_user_creation_form_mismatched_passwords(self):
        """Ensure a form with mismatched passwords fails validation."""
        form_data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password1": "complexpassword123",
            "password2": "differentpassword123",
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_user_creation_form_blank_email(self):
        """Ensure a form with a blank email fails validation."""
        form_data = {
            "username": "newuser",
            "email": "",
            "password1": "complexpassword123",
            "password2": "complexpassword123",
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_user_creation_form_rejects_overlength_password(self):
        """Ensure a form with a password exceeding the maximum length fails validation."""
        long_password = "a" * 257
        form_data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password1": long_password,
            "password2": long_password,
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Password cannot be longer than 256 characters.",
            form.errors["password2"],
        )

    @patch("simplectl_server.forms.password_validation.validate_password")
    def test_user_creation_form_reports_validator_errors(self, mock_validate_password):
        """Ensure the form reports errors from the password validator."""
        mock_validate_password.side_effect = ValidationError(["Too simple"])
        form_data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password1": "complexpassword123",
            "password2": "complexpassword123",
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn("Too simple", form.errors["password2"])

    def test_user_creation_form_save_sets_email(self):
        """Ensure the user's email is correctly saved."""
        form_data = {
            "username": "saveme",
            "email": "saveme@example.com",
            "password1": "complexpassword123",
            "password2": "complexpassword123",
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertTrue(form.is_valid())
        user = form.save()
        self.assertEqual(user.email, "saveme@example.com")

    @patch("simplectl_server.forms.password_validation.validate_password")
    def test_clean_password2_raises_validator_errors(self, mock_validate_password):
        """Ensure clean_password2 surfaces validator errors."""
        mock_validate_password.side_effect = ValidationError(["Too simple"])
        form = CustomUserCreationForm()
        form.cleaned_data = {
            "password1": "complexpassword123",
            "password2": "complexpassword123",
        }
        with self.assertRaises(ValidationError):
            form.clean_password2()
        mock_validate_password.assert_called_once_with(
            "complexpassword123",
            form.instance,
        )

    @patch("simplectl_server.forms.password_validation.validate_password")
    def test_clean_password2_skips_validation_when_blank(self, mock_validate_password):
        """Ensure blank confirmation bypasses password validators."""
        form = CustomUserCreationForm()
        form.cleaned_data = {
            "password1": "complexpassword123",
            "password2": "",
        }
        result = form.clean_password2()
        self.assertEqual(result, "")
        mock_validate_password.assert_not_called()

    @patch("django.contrib.auth.models.User.save")
    def test_save_skips_persist_when_commit_false(self, mock_user_save):
        """Ensure save(commit=False) does not persist the user."""
        form_data = {
            "username": "nocommit",
            "email": "nocommit@example.com",
            "password1": "complexpassword123",
            "password2": "complexpassword123",
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertTrue(form.is_valid())
        user = form.save(commit=False)
        self.assertEqual(user.email, "nocommit@example.com")
        mock_user_save.assert_not_called()


class MfaCodeFormTests(TestCase):
    """Validate MFA code normalization and validation helpers."""

    def _build_form(self, otp_value: str) -> MfaChallengeForm:
        """Return an MFA form populated with the provided OTP."""
        return MfaChallengeForm(data={"otp": otp_value})

    def test_clean_otp_rejects_blank_value(self):
        """Ensure empty submissions raise a validation error."""
        form = self._build_form(" - ")
        self.assertFalse(form.is_valid())
        self.assertIn("Enter the authentication code.", form.errors["otp"])

    def test_clean_otp_enforces_length_bounds(self):
        """Ensure OTPs shorter than six characters fail validation."""
        form = self._build_form("12345")
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Authentication codes must be between 6 and 32 characters.",
            form.errors["otp"],
        )

    def test_clean_otp_rejects_non_alphanumeric_values(self):
        """Ensure OTPs containing punctuation are rejected."""
        form = self._build_form("12-34!!")
        self.assertFalse(form.is_valid())
        self.assertIn(
            "Authentication codes must be alphanumeric.",
            form.errors["otp"],
        )

    def test_clean_otp_normalizes_spacing_and_casing(self):
        """Ensure OTPs are normalized by removing spacing and dashes."""
        form = self._build_form(" ab-c123 ")
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["otp"], "ABC123")
