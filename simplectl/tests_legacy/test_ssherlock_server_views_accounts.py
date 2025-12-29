# Path: simplectl/tests_legacy/test_ssherlock_server_views_accounts.py
# Description: Validate Simplectl account, auth, and onboarding views.
"""Test Simplectl server account management and authentication flows."""
# Django model managers are dynamic, so pylint requires disabling no-member.

import datetime
import importlib
import shutil
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from simplectl_server import constants
from simplectl_server import models as server_models
from simplectl_server import utils as server_utils
from simplectl_server.models import UserOnboardingProfile
from simplectl_server.services import credit_ledger
from simplectl_server.views.account import (
    EMAIL_VERIFICATION_COOLDOWN_MESSAGE,
    EMAIL_VERIFICATION_REQUIRED_MESSAGE,
    EMAIL_VERIFICATION_RESEND_MESSAGE,
    EMAIL_VERIFIED_MESSAGE,
    MFA_PENDING_BACKEND_SESSION_KEY,
    MFA_PENDING_USER_SESSION_KEY,
    SIGNUP_VERIFICATION_BYPASSED_MESSAGE,
    _send_verification_email_if_allowed,
    _verify_mfa_code,
)
from tests import factories


class TestSignupView(TestCase):
    """Tests for the signup view."""

    def setUp(self):
        """Set up the test case."""
        self.client = Client()

    def test_signup_page_renders_correctly(self):
        """Test that the signup page renders correctly."""
        response = self.client.get(reverse("signup"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "signup.html")

    @override_settings(ALLOW_USER_SIGNUP=False)
    def test_signup_page_disabled_returns_forbidden(self):
        """Ensure signup page rejects requests when disabled."""
        response = self.client.get(reverse("signup"))
        self.assertEqual(response.status_code, 403)
        self.assertIn("Signups are disabled", response.content.decode())

    def test_signup_successful(self):
        """Test that a user can sign up successfully."""
        response = self.client.post(
            reverse("signup"),
            data={
                "username": "newuser",
                "email": "newuser@example.com",
                "password1": "complexpassword123",
                "password2": "complexpassword123",
            },
        )
        self.assertEqual(response.status_code, 302)
        pending_url = reverse("email_verification_pending")
        self.assertTrue(
            response.url.startswith(pending_url),
            msg=f"Expected redirect to {pending_url}, got {response.url}",
        )
        self.assertIn("success=", response.url)
        self.assertIn("email=newuser%40example.com", response.url)
        self.assertTrue(User.objects.filter(username="newuser").exists())

    def test_signup_password_mismatch(self):
        """Test that signup fails if passwords do not match."""
        response = self.client.post(
            reverse("signup"),
            data={
                "username": "newuser",
                "email": "newuser@example.com",
                "password1": "complexpassword123",
                "password2": "differentpassword123",
            },
        )
        self.assertEqual(response.status_code, 200)
        form = response.context.get("form")
        self.assertIsNotNone(form)
        self.assertTrue(form.errors)
        self.assertIn("password2", form.errors)
        self.assertEqual(
            form.errors["password2"],
            ["The two password fields didn't match."],
        )
        self.assertFalse(User.objects.filter(username="newuser").exists())

    def test_signup_existing_username(self):
        """Test that signup fails if the username already exists."""
        factories.create_user(
            username="existinguser",
            email="existinguser@example.com",
            password="password",
        )
        response = self.client.post(
            reverse("signup"),
            data={
                "username": "existinguser",
                "email": "newuser@example.com",
                "password1": "complexpassword123",
                "password2": "complexpassword123",
            },
        )
        self.assertEqual(response.status_code, 200)
        form = response.context.get("form")
        self.assertIsNotNone(form)
        self.assertTrue(form.errors)
        self.assertIn("username", form.errors)
        self.assertEqual(
            form.errors["username"],
            ["A user with that username already exists."],
        )

    def test_signup_password_too_long(self):
        """Test that signup fails if password is longer than 256 characters."""
        long_password = "a" * 257
        response = self.client.post(
            reverse("signup"),
            data={
                "username": "longpwuser",
                "email": "longpw@example.com",
                "password1": long_password,
                "password2": long_password,
            },
        )
        # Form should be invalid and return the signup page with errors
        self.assertEqual(response.status_code, 200)
        form = response.context.get("form")
        self.assertIsNotNone(form)
        self.assertTrue(form.errors)
        # Validation attaches the error to password2 in our CustomUserCreationForm.clean_password2
        self.assertIn("password2", form.errors)
        self.assertEqual(
            form.errors["password2"],
            ["Password cannot be longer than 256 characters."],
        )

    @patch("simplectl_server.views.account.CustomUserCreationForm")
    def test_signup_handles_validation_error_from_save(self, mock_form_class):
        """Test that signup displays validation errors raised during save."""
        form_instance = mock_form_class.return_value
        form_instance.is_valid.return_value = True
        form_instance.save.side_effect = ValidationError(["Save failed"])

        response = self.client.post(
            reverse("signup"),
            data={
                "username": "newuser",
                "email": "newuser@example.com",
                "password1": "complexpassword123",
                "password2": "complexpassword123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Save failed")
        self.assertFalse(User.objects.filter(username="longpwuser").exists())


class AccountHelperTests(TestCase):
    """Tests for helper functions used across account views."""

    def setUp(self):
        """Create a reusable user and request instance."""
        self.user = factories.create_user(
            username="helper-user",
            email="helper@example.com",
            password="password123",
        )
        self.factory = RequestFactory()

    def test_verify_mfa_code_returns_false_when_mfa_disabled(self):
        """Ensure MFA checks short-circuit when the profile is disabled."""
        profile = factories.create_mfa_profile(
            user=self.user,
            secret="JBSWY3DPEHPK3PXP",
            is_enabled=False,
        )
        self.assertFalse(_verify_mfa_code(profile, "123456"))

    @patch("simplectl_server.views.account.onboarding.send_verification_email")
    def test_send_verification_email_skips_verified_profiles(self, mock_sender):
        """Ensure verified users do not trigger additional verification emails."""
        profile = factories.create_onboarding_profile(
            user=self.user,
            email_verified_at=timezone.now(),
        )
        did_send = _send_verification_email_if_allowed(
            self.factory.get("/"),
            self.user,
            profile,
        )

        self.assertFalse(did_send)
        mock_sender.assert_not_called()

    @override_settings(REQUIRE_EMAIL_VERIFICATION=False)
    @patch("simplectl_server.views.account.onboarding.send_verification_email")
    def test_send_verification_email_skips_when_verification_disabled(
        self,
        mock_sender,
    ):
        """Ensure verification email is not sent when feature is disabled."""
        profile = factories.create_onboarding_profile(
            user=self.user,
            email_verified_at=None,
        )

        did_send = _send_verification_email_if_allowed(
            self.factory.get("/"),
            self.user,
            profile,
        )

        self.assertFalse(did_send)
        mock_sender.assert_not_called()


class TestUpdateEmail(TestCase):
    """Tests for the update_email view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        self.client = Client()

    def test_update_email_success(self):
        """Test updating email successfully."""
        self.client.login(username="testuser", password="password")
        response = self.client.post(
            reverse("update_email"),
            {"new_email": "newemail@example.com"},
        )
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "newemail@example.com")

    def test_update_email_empty(self):
        """Test updating email with an empty value."""
        self.client.login(username="testuser", password="password")
        response = self.client.post(reverse("update_email"), {"new_email": ""})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Email cannot be empty.")
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "testuser@example.com")

    def test_update_email_exception(self):
        """Test handling exception during email update."""
        self.client.login(username="testuser", password="password")
        with (
            patch.object(User, "save", side_effect=DatabaseError("Test exception")),
            patch("simplectl_server.views.account.logger") as mock_logger,
        ):
            response = self.client.post(
                reverse("update_email"),
                {"new_email": "newemail@example.com"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Test exception")
            mock_logger.exception.assert_called()
            self.assertEqual(response.context["user"].email, "testuser@example.com")
            self.user.refresh_from_db()
            self.assertEqual(self.user.email, "testuser@example.com")

    def test_update_email_validation_error(self):
        """Test handling validation errors during email update."""
        self.client.login(username="testuser", password="password")
        with patch.object(User, "save", side_effect=ValidationError("Invalid email")):
            response = self.client.post(
                reverse("update_email"),
                {"new_email": "newemail@example.com"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Invalid email")
            self.assertEqual(response.context["user"].email, "testuser@example.com")
            self.user.refresh_from_db()
            self.assertEqual(self.user.email, "testuser@example.com")

    def test_update_email_get_renders_page(self):
        """Ensure GET requests render the account page without errors."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("update_email"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "account.html")


class TestAccountView(TestCase):
    """Tests for the account view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        self.client = Client()

    def test_account_view_authenticated(self):
        """Test account view while authenticated returns 200."""
        credit_ledger.credit_wallet(
            user=self.user,
            amount=7,
            reason="Account view balance",
        )
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("account"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "account.html")
        self.assertContains(response, self.user.username)
        self.assertContains(response, self.user.email)
        wallet_summary = response.context["wallet_summary"]
        expected_balance = constants.STARTER_WALLET_CREDITS + 7
        self.assertEqual(wallet_summary.balance, expected_balance)
        self.assertContains(response, "Each command Simplectl runs costs 1 credit.")

    def test_account_view_not_authenticated(self):
        """Test account view while not authenticated redirects to login page."""
        response = self.client.get(reverse("account"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/account/")

    def test_delete_account_authenticated(self):
        """Test deleting an account while authenticated."""
        self.client.login(username="testuser", password="password")
        response = self.client.post(reverse("delete_account"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("landing"))
        self.assertFalse(User.objects.filter(username="testuser").exists())

    def test_delete_account_not_authenticated(self):
        """Test deleting an account while not authenticated redirects to login page."""
        response = self.client.post(reverse("delete_account"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/delete_account/")

    def test_delete_account_removes_all_user_resources(self):
        """Ensure deleting an account removes user-owned data and job logs."""
        job = factories.create_job(user=self.user)
        template = factories.create_job_template(user=self.user)
        factories.create_bastion_host(user=self.user)
        factories.create_credential(user=self.user)
        factories.create_target_host(user=self.user)

        log_dir, log_file = server_utils.get_job_log_path(str(job.id))
        log_dir_path = Path(log_dir)
        log_dir_path.mkdir(parents=True, exist_ok=True)
        log_file_path = Path(log_file)
        with log_file_path.open("w", encoding="utf-8") as file_handle:
            file_handle.write("seed log entry")
        log_root = server_utils.get_job_log_root()
        self.addCleanup(lambda: shutil.rmtree(log_root, ignore_errors=True))
        self.assertTrue(log_file_path.exists())

        self.client.login(username="testuser", password="password")
        response = self.client.post(reverse("delete_account"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("landing"))

        self.assertFalse(User.objects.filter(username="testuser").exists())
        self.assertFalse(server_models.Job.objects.filter(pk=job.pk).exists())
        self.assertFalse(
            server_models.JobTemplate.objects.filter(pk=template.pk).exists(),
        )
        self.assertFalse(
            server_models.BastionHost.objects.filter(user=self.user).exists(),
        )
        self.assertFalse(
            server_models.Credential.objects.filter(user=self.user).exists(),
        )
        self.assertFalse(
            server_models.TargetHost.objects.filter(user=self.user).exists(),
        )
        self.assertFalse(log_file_path.exists())

    def test_delete_account_get_redirects_to_account(self):
        """Test GET requests to delete_account redirect back to account page."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("delete_account"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("account"))


class TestCustomLoginView(TestCase):
    """Tests for the custom_login view."""

    def setUp(self):
        """Set up the test case."""
        self.client = Client()
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )

    def test_login_page_renders_correctly(self):
        """Test that the login page renders correctly."""
        response = self.client.get(reverse("custom_login"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "login.html")

    @override_settings(
        SOCIAL_LOGIN_PROVIDERS=[
            {
                "id": "google",
                "label": "Google",
                "icon": "google",
                "button_classes": "bg-white text-gray-900 hover:bg-gray-100",
            },
        ],
    )
    def test_login_page_surfaces_social_login_providers(self):
        """Ensure login view surfaces enabled third-party providers."""
        response = self.client.get(reverse("custom_login"))

        self.assertEqual(response.status_code, 200)
        providers = response.context["social_login_providers"]
        self.assertEqual(len(providers), 1)
        provider = providers[0]
        self.assertEqual(provider["id"], "google")
        self.assertEqual(provider["label"], "Google")
        self.assertEqual(provider["login_url"], "/accounts/google/login/")
        self.assertContains(response, 'data-testid="social-login-button-google"')

    def test_login_successful(self):
        """Test that a user can log in successfully."""
        response = self.client.post(
            reverse("custom_login"),
            data={"username": "testuser", "password": "password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("home"))

    @override_settings(SHOW_DASHBOARD=False)
    def test_login_redirects_to_landing_when_dashboard_disabled(self):
        """Ensure the login flow routes to the jobs list when the dashboard is hidden."""
        response = self.client.post(
            reverse("custom_login"),
            data={"username": "testuser", "password": "password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("job_list"))

    def test_login_invalid_credentials(self):
        """Test that login fails with invalid credentials."""
        response = self.client.post(
            reverse("custom_login"),
            data={"username": "testuser", "password": "wrongpassword"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "login.html")
        self.assertContains(response, "Invalid username or password.")

    @patch("simplectl_server.views.account.authenticate", return_value=None)
    @patch("simplectl_server.views.account.AuthenticationForm")
    def test_login_sets_error_when_authentication_fails_after_validation(
        self,
        mock_form_class,
        _mock_authenticate,
    ):
        """Test that an authentication failure after validation surfaces an error."""
        form_instance = mock_form_class.return_value
        form_instance.is_valid.return_value = True
        form_instance.cleaned_data = {
            "username": "testuser",
            "password": "password",
        }
        form_instance.errors = {}
        response = self.client.post(
            reverse("custom_login"),
            data={"username": "testuser", "password": "password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid username or password.")

    def test_login_redirects_to_mfa_challenge_when_enabled(self):
        """Ensure MFA-enabled users must complete the second factor."""
        factories.create_mfa_profile(
            user=self.user,
            secret="JBSWY3DPEHPK3PXP",
            is_enabled=True,
        )
        response = self.client.post(
            reverse("custom_login"),
            data={"username": "testuser", "password": "password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("mfa_challenge"))
        session = self.client.session
        self.assertEqual(session["pending_mfa_user_id"], self.user.id)
        self.assertIn("pending_mfa_backend", session)

    @patch("simplectl_server.views.account.onboarding.send_verification_email")
    @patch(
        "simplectl_server.views.account.onboarding.can_resend_email",
        return_value=False,
    )
    def test_login_reports_cooldown_when_email_throttled(
        self,
        mock_can_resend_email,
        mock_send_verification_email,
    ):
        """Ensure the correct error is shown when resend throttling is active."""
        factories.create_onboarding_profile(
            user=self.user,
            email_verification_sent_at=timezone.now(),
            email_verified_at=None,
        )
        response = self.client.post(
            reverse("custom_login"),
            data={"username": "testuser", "password": "password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "You are requesting verification links too quickly. Please try again later.",
        )
        mock_can_resend_email.assert_called_once()
        mock_send_verification_email.assert_not_called()

    @patch("simplectl_server.views.account.onboarding.send_verification_email")
    @patch(
        "simplectl_server.views.account.onboarding.can_resend_email",
        return_value=True,
    )
    def test_login_prompts_verification_when_resend_allowed(
        self,
        mock_can_resend_email,
        mock_send_verification_email,
    ):
        """Ensure unverified users receive the verification required message."""
        factories.create_onboarding_profile(
            user=self.user,
            email_verified_at=None,
        )
        response = self.client.post(
            reverse("custom_login"),
            data={"username": "testuser", "password": "password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, EMAIL_VERIFICATION_REQUIRED_MESSAGE)
        mock_can_resend_email.assert_called_once()
        mock_send_verification_email.assert_called_once()


class TestEmailVerificationFlow(TestCase):
    """Tests for email verification and resend flows."""

    def setUp(self):
        """Set up the test case."""
        self.client = Client()
        self.signup_payload = {
            "username": "secure-user",
            "email": "secure@example.com",
            "password1": "SupersafePassword1!",
            "password2": "SupersafePassword1!",
        }

    def test_signup_sends_verification_email_and_blocks_login(self):
        """Ensure signup triggers a verification email and blocks login."""
        response = self.client.post(reverse("signup"), self.signup_payload)
        pending_url = reverse("email_verification_pending")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(pending_url))
        user = User.objects.get(username="secure-user")
        profile = UserOnboardingProfile.objects.get(user=user)
        self.assertIsNone(profile.email_verified_at)
        self.assertTrue(profile.email_verification_token)
        self.assertEqual(len(mail.outbox), 1)

        login_response = self.client.post(
            reverse("custom_login"),
            {"username": "secure-user", "password": "SupersafePassword1!"},
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertContains(login_response, "Verify your email")

    @override_settings(REQUIRE_EMAIL_VERIFICATION=False)
    def test_signup_skips_verification_when_disabled(self):
        """Ensure signups bypass verification when the flag is disabled."""
        response = self.client.post(reverse("signup"), self.signup_payload)

        login_url = reverse("custom_login")
        expected_success = quote(SIGNUP_VERIFICATION_BYPASSED_MESSAGE)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.url.startswith(f"{login_url}?success={expected_success}")
        )

        user = User.objects.get(username="secure-user")
        profile = UserOnboardingProfile.objects.get(user=user)
        self.assertIsNotNone(profile.email_verified_at)
        self.assertEqual(profile.email_verification_token, "")
        self.assertEqual(len(mail.outbox), 0)

        login_response = self.client.post(
            reverse("custom_login"),
            {"username": "secure-user", "password": "SupersafePassword1!"},
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertRedirects(login_response, reverse("home"))

    def test_verify_email_with_valid_token_allows_login(self):
        """Ensure verifying a token marks the user verified and enables login."""
        user = factories.create_user(
            username="pending-user",
            email="pending@example.com",
            password="Password123!",
        )
        profile = UserOnboardingProfile.objects.get(user=user)
        profile.email_verified_at = None
        profile.email_verification_token = "verify-token"
        profile.email_verification_sent_at = timezone.now()
        profile.save()

        response = self.client.get(reverse("verify_email", args=["verify-token"]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("custom_login")))
        profile.refresh_from_db()
        self.assertIsNotNone(profile.email_verified_at)
        self.assertEqual(profile.email_verification_token, "")

        login_response = self.client.post(
            reverse("custom_login"),
            {"username": "pending-user", "password": "Password123!"},
        )
        self.assertEqual(login_response.status_code, 302)
        self.assertRedirects(login_response, reverse("home"))

    def test_email_verification_pending_surfaces_query_parameters(self):
        """Ensure the pending view echoes query string arguments."""
        response = self.client.get(
            reverse("email_verification_pending"),
            {"success": "ok", "error": "fail", "email": "user@example.com"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["success"], "ok")
        self.assertEqual(response.context["error"], "fail")
        self.assertEqual(response.context["email"], "user@example.com")

    def test_resend_verification_email_generates_new_token(self):
        """Ensure resending emails issues a new token and email."""
        user = factories.create_user(
            username="resend-user",
            email="resend@example.com",
            password="Password123!",
        )
        profile = UserOnboardingProfile.objects.get(user=user)
        profile.email_verified_at = None
        profile.email_verification_token = "old-token"
        profile.email_verification_sent_at = timezone.now() - datetime.timedelta(
            hours=1,
        )
        profile.save()

        response = self.client.post(
            reverse("resend_verification_email"),
            {"email": "resend@example.com"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("email_verification_pending")))
        profile.refresh_from_db()
        self.assertNotEqual(profile.email_verification_token, "old-token")
        self.assertEqual(len(mail.outbox), 1)

    def test_resend_verification_email_requires_post(self):
        """Ensure GET requests redirect to the pending page."""
        response = self.client.get(reverse("resend_verification_email"))
        self.assertRedirects(response, reverse("email_verification_pending"))

    def test_resend_verification_email_requires_address(self):
        """Ensure submitting without an address returns an error."""
        response = self.client.post(
            reverse("resend_verification_email"),
            {"email": ""},
        )
        self.assertIn(
            "error=Enter%20your%20email%20address%20to%20resend",
            response.url,
        )

    def test_resend_verification_email_handles_unknown_user(self):
        """Ensure unknown addresses still receive the generic success message."""
        response = self.client.post(
            reverse("resend_verification_email"),
            {"email": "missing@example.com"},
        )
        self.assertIn(
            f"success={quote(EMAIL_VERIFICATION_RESEND_MESSAGE)}",
            response.url,
        )
        self.assertIn("email=missing%40example.com", response.url)

    def test_resend_verification_email_reports_verified_users(self):
        """Ensure already verified accounts receive the verified message."""
        user = factories.create_user(
            username="verified-user",
            email="verified@example.com",
            password="Password123!",
        )
        factories.create_onboarding_profile(
            user=user,
            email_verified_at=timezone.now(),
        )
        response = self.client.post(
            reverse("resend_verification_email"),
            {"email": "verified@example.com"},
        )
        self.assertIn(
            f"success={quote(EMAIL_VERIFIED_MESSAGE)}",
            response.url,
        )

    @patch(
        "simplectl_server.views.account._send_verification_email_if_allowed",
        return_value=False,
    )
    def test_resend_verification_email_reports_throttling(self, mock_sender):
        """Ensure throttled requests surface the cooldown message."""
        user = factories.create_user(
            username="throttle-user",
            email="throttle@example.com",
            password="Password123!",
        )
        factories.create_onboarding_profile(
            user=user,
            email_verified_at=None,
            email_verification_sent_at=timezone.now(),
        )
        response = self.client.post(
            reverse("resend_verification_email"),
            {"email": "throttle@example.com"},
        )
        self.assertIn(
            f"error={quote(EMAIL_VERIFICATION_COOLDOWN_MESSAGE)}",
            response.url,
        )
        self.assertIn("email=throttle%40example.com", response.url)
        mock_sender.assert_called_once()

    @override_settings(REQUIRE_EMAIL_VERIFICATION=False)
    def test_resend_verification_email_redirects_when_verification_disabled(self):
        """Ensure resend requests bypass verification when disabled."""
        response = self.client.post(
            reverse("resend_verification_email"),
            {"email": "skip@example.com"},
        )

        login_url = reverse("custom_login")
        expected_success = quote(SIGNUP_VERIFICATION_BYPASSED_MESSAGE)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, f"{login_url}?success={expected_success}")
        self.assertEqual(len(mail.outbox), 0)

    def test_resend_verification_email_skips_query_params_when_empty(self):
        """Redirect without query parameters when nothing is appended."""

        class FlakyEmail:
            def __init__(self):
                self.calls = 0

            def strip(self):
                return self

            def __bool__(self):
                self.calls += 1
                return self.calls <= 2

            def __str__(self):
                return "flaky@example.com"

        request = RequestFactory().post(reverse("resend_verification_email"))
        request.POST = {"email": FlakyEmail()}
        account_module = importlib.import_module("simplectl_server.views.account")
        with patch(
            "simplectl_server.views.account.EMAIL_VERIFICATION_RESEND_MESSAGE",
            "",
        ):
            response = account_module.resend_verification_email(request)

        self.assertEqual(response.url, reverse("email_verification_pending"))

    def test_verify_email_invalid_token_redirects_with_error(self):
        """Ensure invalid verification tokens redirect back to the pending view."""
        response = self.client.get(reverse("verify_email", args=["missing-token"]))
        expected_url = (
            f"{reverse('email_verification_pending')}"
            "?error=The%20verification%20link%20is%20invalid%20or%20expired."
        )
        self.assertRedirects(
            response,
            expected_url,
        )


class TestMfaChallengeView(TestCase):
    """Tests for the MFA challenge view."""

    def setUp(self):
        """Set up the test case."""
        self.client = Client()
        self.user = factories.create_user(
            username="mfa-user",
            email="mfa@example.com",
            password="password123",
        )
        self.secret = "JBSWY3DPEHPK3PXP"
        self.profile = factories.create_mfa_profile(
            user=self.user,
            secret=self.secret,
            is_enabled=True,
        )
        self.backend = settings.AUTHENTICATION_BACKENDS[0]

    def _seed_pending_session(self):
        """Populate the session with pending MFA state."""
        session = self.client.session
        session["pending_mfa_user_id"] = self.user.id
        session["pending_mfa_backend"] = self.backend
        session.save()

    def test_redirects_to_login_without_pending_session(self):
        """Ensure the challenge view redirects if no MFA login is pending."""
        response = self.client.get(reverse("mfa_challenge"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("custom_login"))

    def test_renders_form_when_pending_session_exists(self):
        """Ensure the challenge form renders normally when pending state exists."""
        self._seed_pending_session()
        response = self.client.get(reverse("mfa_challenge"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "mfa_challenge.html")

    def test_accepts_valid_totp_code(self):
        """Ensure a valid TOTP code logs the user in."""
        self._seed_pending_session()
        timestamp = 123456
        otp = server_utils.generate_totp_token(self.secret, timestamp=timestamp)
        with patch("simplectl_server.utils.time.time", return_value=timestamp):
            response = self.client.post(reverse("mfa_challenge"), {"otp": otp})
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("home"))
        self.assertEqual(self.client.session.get("_auth_user_id"), str(self.user.id))
        self.assertNotIn("pending_mfa_user_id", self.client.session)

    def test_invalid_totp_code_returns_error(self):
        """Ensure an invalid code returns an error on the challenge page."""
        self._seed_pending_session()
        timestamp = 123456
        with patch("simplectl_server.utils.time.time", return_value=timestamp):
            response = self.client.post(reverse("mfa_challenge"), {"otp": "000000"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid authentication code.")
        self.assertIsNone(self.client.session.get("_auth_user_id"))

    def test_backup_code_consumes_entry(self):
        """Ensure backup codes can satisfy the challenge exactly once."""
        self.profile.backup_codes = [server_utils.hash_backup_code("ALPHA-BETA-GAMMA")]
        self.profile.save()
        self._seed_pending_session()
        response = self.client.post(
            reverse("mfa_challenge"),
            {"otp": "ALPHA-BETA-GAMMA"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("home"))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.backup_codes, [])

    def test_redirects_when_pending_user_missing(self):
        """Ensure stale pending sessions redirect back to login."""
        session = self.client.session
        session[MFA_PENDING_USER_SESSION_KEY] = 999999
        session[MFA_PENDING_BACKEND_SESSION_KEY] = self.backend
        session.save()

        response = self.client.get(reverse("mfa_challenge"))

        self.assertRedirects(response, reverse("custom_login"))
        self.assertNotIn(MFA_PENDING_USER_SESSION_KEY, self.client.session)

    def test_skips_challenge_when_mfa_not_required(self):
        """Ensure users without MFA skip directly to the home view."""
        self.profile.is_enabled = False
        self.profile.secret = ""
        self.profile.save()
        session = self.client.session
        session[MFA_PENDING_USER_SESSION_KEY] = self.user.id
        session[MFA_PENDING_BACKEND_SESSION_KEY] = self.backend
        session.save()

        response = self.client.get(reverse("mfa_challenge"))

        self.assertRedirects(response, reverse("home"))
        self.assertNotIn(MFA_PENDING_USER_SESSION_KEY, self.client.session)


class TestMfaSetupView(TestCase):
    """Tests for the MFA enrollment views."""

    def setUp(self):
        """Set up the test case."""
        self.client = Client()
        self.user = factories.create_user(
            username="setup-user",
            email="setup@example.com",
            password="password123",
        )
        self.client.login(username="setup-user", password="password123")

    def test_get_initializes_mfa_secret(self):
        """Ensure the setup page assigns a pending secret."""
        response = self.client.get(reverse("mfa_setup"))
        self.assertEqual(response.status_code, 200)
        session_secret = self.client.session.get("pending_mfa_secret")
        self.assertIsNotNone(session_secret)
        self.assertEqual(response.context["mfa_secret"], session_secret)
        self.assertTrue(
            response.context["otpauth_url"].startswith("otpauth://totp/"),
        )
        self.assertContains(response, 'data-testid="mfa-setup-qr"')
        self.assertContains(response, "data:image/png;base64")

    def test_post_valid_code_enables_mfa_and_creates_backup_codes(self):
        """Ensure a valid confirmation code enables MFA and stores backup codes."""
        response = self.client.get(reverse("mfa_setup"))
        pending_secret = self.client.session.get("pending_mfa_secret")
        self.assertIsNotNone(pending_secret)
        timestamp = 654321
        otp = server_utils.generate_totp_token(pending_secret, timestamp=timestamp)
        with patch("simplectl_server.utils.time.time", return_value=timestamp):
            response = self.client.post(reverse("mfa_setup"), {"otp": otp}, follow=True)
        self.assertEqual(response.status_code, 200)
        encoded_success = quote("Multi-factor authentication enabled.")
        expected_url = f"{reverse('account')}?success={encoded_success}"
        self.assertIn((expected_url, 302), response.redirect_chain)
        profile = server_models.UserMfaProfile.objects.get(user=self.user)
        self.assertTrue(profile.is_enabled)
        self.assertEqual(profile.secret, pending_secret)
        self.assertGreater(len(profile.backup_codes), 0)
        self.assertGreater(len(response.context["mfa_backup_codes"]), 0)
        self.assertContains(response, "New backup codes")

    def test_post_invalid_code_surfaces_error(self):
        """Ensure invalid confirmation codes keep the user on the setup page."""
        self.client.get(reverse("mfa_setup"))
        response = self.client.post(reverse("mfa_setup"), {"otp": "999999"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid authentication code.")

    def test_disable_mfa_turns_off_profile(self):
        """Ensure disabling MFA clears the profile secrets."""
        factories.create_mfa_profile(
            user=self.user,
            secret="JBSWY3DPEHPK3PXP",
            is_enabled=True,
        )
        response = self.client.post(reverse("mfa_disable"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            f"{reverse('account')}?success=Multi-factor authentication disabled.",
        )
        profile = server_models.UserMfaProfile.objects.get(user=self.user)
        self.assertFalse(profile.is_enabled)
        self.assertEqual(profile.secret, "")
        self.assertEqual(profile.backup_codes, [])


class TestResetPassword(TestCase):
    """Tests for the reset_password view."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            username="testuser",
            email="testuser@example.com",
            password="password",
        )
        self.client = Client()

    def test_reset_password_success(self):
        """Test successful password reset."""
        self.client.login(username="testuser", password="password")
        response = self.client.post(
            reverse("reset_password"),
            {"new_password": "newpassword123", "confirm_password": "newpassword123"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Password successfully changed.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("newpassword123"))

    def test_reset_password_not_authenticated(self):
        """Test password reset while not authenticated redirects to login page."""
        response = self.client.post(
            reverse("reset_password"),
            {"new_password": "newpassword123", "confirm_password": "newpassword123"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, "/accounts/login/?next=/reset_password/")

    def test_reset_password_mismatch(self):
        """Test password reset with mismatched passwords."""
        self.client.login(username="testuser", password="password")
        response = self.client.post(
            reverse("reset_password"),
            {"new_password": "newpassword123", "confirm_password": "differentpassword"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Passwords do not match.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("password"))

    def test_reset_password_complexity_failure(self):
        """Test password reset with a password that does not meet complexity requirements."""
        self.client.login(username="testuser", password="password")
        response = self.client.post(
            reverse("reset_password"),
            {"new_password": "simple", "confirm_password": "simple"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "This password is too short. It must contain at least 12 characters.",
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("password"))

    def test_reset_password_empty_fields(self):
        """Test password reset with empty fields."""
        self.client.login(username="testuser", password="password")
        response = self.client.post(
            reverse("reset_password"),
            {"new_password": "", "confirm_password": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unknown error.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("password"))

    def test_reset_password_with_validation_error(self):
        """Test password reset with a validation error."""
        self.client.login(username="testuser", password="password")
        with patch(
            "django.contrib.auth.password_validation.validate_password",
            side_effect=ValidationError("Test validation error"),
        ):
            response = self.client.post(
                reverse("reset_password"),
                {
                    "new_password": "newpassword123",
                    "confirm_password": "newpassword123",
                },
            )
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Test validation error")
            self.user.refresh_from_db()
            self.assertTrue(self.user.check_password("password"))

    def test_reset_password_get_renders_page(self):
        """Ensure GET requests return the account template."""
        self.client.login(username="testuser", password="password")
        response = self.client.get(reverse("reset_password"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "account.html")
