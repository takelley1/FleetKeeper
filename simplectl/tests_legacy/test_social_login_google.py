# Path: simplectl/tests_legacy/test_social_login_google.py
# Description: Validate Google social login start and callback flows via allauth.
"""Test Google OAuth login entrypoints and callback handling."""

from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from simplectl_server.models import UserOnboardingProfile

GOOGLE_PROVIDER_SETTINGS = {
    "google": {
        "SCOPE": ["profile", "email"],
        "APP": {"client_id": "client-id", "secret": "client-secret"},
    },
}

GOOGLE_SOCIAL_LOGIN_PROVIDERS = [
    {
        "id": "google",
        "label": "Google",
        "icon": "google",
        "button_classes": "bg-white text-gray-900 hover:bg-gray-100",
    },
]


@override_settings(
    SOCIALACCOUNT_PROVIDERS=GOOGLE_PROVIDER_SETTINGS,
    SOCIAL_LOGIN_PROVIDERS=GOOGLE_SOCIAL_LOGIN_PROVIDERS,
)
class TestGoogleSocialLoginFlow(TestCase):
    """Exercise Google OAuth login start and callback flows."""

    def setUp(self):
        """Initialize the test client."""
        self.client = Client()

    def _start_google_login(self) -> str:
        """Kick off the login flow and return the generated state token."""
        response = self.client.get(reverse("google_login"))
        redirect_url = response["Location"]
        params = parse_qs(urlparse(redirect_url).query)
        return params["state"][0]

    def test_login_start_redirects_to_google_authorize(self):
        """Ensure login endpoint redirects to Google's authorize URL with state."""
        response = self.client.get(reverse("google_login"))

        self.assertEqual(response.status_code, 302)
        redirect_url = response["Location"]
        parsed = urlparse(redirect_url)
        self.assertIn("accounts.google.com", parsed.netloc)
        params = parse_qs(parsed.query)
        self.assertIn("state", params)
        self.assertEqual(params.get("response_type"), ["code"])

    @patch(
        "allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter._decode_id_token",
    )
    @patch(
        "allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter.get_access_token_data",
    )
    def test_callback_exchanges_code_and_logs_user_in(
        self,
        mock_token_fetch,
        mock_decode_token,
    ):
        """Ensure callback flow creates the user and logs them in when successful."""
        state = self._start_google_login()

        mock_token_fetch.return_value = {"access_token": "token", "id_token": "idtok"}
        mock_decode_token.return_value = {
            "sub": "google-123",
            "email": "social@example.com",
            "email_verified": True,
            "given_name": "Social",
            "family_name": "User",
        }

        callback_url = reverse("google_callback")
        response = self.client.get(callback_url, {"state": state, "code": "auth-code"})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.url.endswith("/home"),
            msg=f"Expected redirect to /home, got {response.url}",
        )
        self.assertTrue(User.objects.filter(email="social@example.com").exists())
        self.assertIn("_auth_user_id", self.client.session)
        profile = UserOnboardingProfile.objects.get(user__email="social@example.com")
        self.assertTrue(profile.is_email_verified)

    @patch(
        "allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter._decode_id_token",
    )
    @patch(
        "allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter.get_access_token_data",
    )
    def test_callback_links_to_existing_user_by_email(
        self,
        mock_token_fetch,
        mock_decode_token,
    ):
        """Ensure social login attaches to an existing account sharing the email."""
        existing = User.objects.create_user(
            username="existing-user",
            email="social@example.com",
            password="irrelevant",
        )
        state = self._start_google_login()
        mock_token_fetch.return_value = {"access_token": "token", "id_token": "idtok"}
        mock_decode_token.return_value = {
            "sub": "google-123",
            "email": "social@example.com",
            "email_verified": True,
            "given_name": "Social",
            "family_name": "User",
        }

        callback_url = reverse("google_callback")
        response = self.client.get(callback_url, {"state": state, "code": "auth-code"})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(User.objects.filter(email="social@example.com").count(), 1)
        self.assertEqual(int(self.client.session["_auth_user_id"]), existing.id)
        profile = UserOnboardingProfile.objects.get(user=existing)
        self.assertTrue(profile.is_email_verified)

    def test_callback_with_missing_state_renders_error(self):
        """Ensure callbacks missing state surface an authentication error."""
        callback_url = reverse("google_callback")

        response = self.client.get(callback_url, {"code": "auth-code"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "_redir")
