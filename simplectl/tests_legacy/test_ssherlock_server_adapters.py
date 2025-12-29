# Path: simplectl/tests_legacy/test_ssherlock_server_adapters.py
# Description: Validate social account adapter behavior for onboarding and linking.
"""Cover social login adapter flows for linking and verification."""

from unittest import mock

from django.test import TestCase
from simplectl_server.adapters import SocialAccountAdapter
from simplectl_server.services import onboarding
from tests import factories


class SocialAccountAdapterTests(TestCase):
    """Exercise adapter hooks for social login and onboarding metadata."""

    def setUp(self):
        """Create shared adapter instance."""
        self.adapter = SocialAccountAdapter()

    def test_pre_social_login_ignores_existing_social_account(self):
        """Do not attempt to connect users when the login is already linked."""
        user = factories.create_user(email="linked@example.com")
        sociallogin = mock.Mock()
        sociallogin.is_existing = True
        sociallogin.user = user

        self.adapter.pre_social_login(request=None, sociallogin=sociallogin)

        sociallogin.connect.assert_not_called()

    def test_pre_social_login_noops_without_email(self):
        """Return early when the provider does not supply an email address."""
        sociallogin = mock.Mock()
        sociallogin.is_existing = False
        sociallogin.user = mock.Mock(email="")

        self.adapter.pre_social_login(request=None, sociallogin=sociallogin)

        sociallogin.connect.assert_not_called()

    def test_pre_social_login_connects_matching_user(self):
        """Connect social login to an existing user with a matching email."""
        existing_user = factories.create_user(email="match@example.com")
        sociallogin = mock.Mock()
        sociallogin.is_existing = False
        sociallogin.user = mock.Mock(email="match@example.com")

        self.adapter.pre_social_login(request="fake-request", sociallogin=sociallogin)

        sociallogin.connect.assert_called_once_with("fake-request", existing_user)

    def test_pre_social_login_ignores_whitespace_email(self):
        """Ignore connection attempts when the provider email is only whitespace."""
        sociallogin = mock.Mock()
        sociallogin.is_existing = False
        sociallogin.user = mock.Mock(email="   ")

        self.adapter.pre_social_login(request=None, sociallogin=sociallogin)

        sociallogin.connect.assert_not_called()

    def test_mark_email_verified_updates_profile_once(self):
        """Mark onboarding profile as verified when provider asserts verification."""
        profile = mock.Mock(is_email_verified=False)
        extra_data = {"email_verified": True}
        with (
            mock.patch.object(
                onboarding,
                "ensure_onboarding_profile",
                return_value=profile,
            ) as mock_ensure,
            mock.patch.object(onboarding, "mark_email_verified") as mock_mark,
        ):
            self.adapter._mark_email_verified(user=mock.Mock(), extra_data=extra_data)

        mock_ensure.assert_called_once()
        mock_mark.assert_called_once_with(profile)

    def test_mark_email_verified_skips_when_already_verified(self):
        """Avoid double-verifying onboarding profiles."""
        profile = mock.Mock(is_email_verified=True)
        with (
            mock.patch.object(
                onboarding,
                "ensure_onboarding_profile",
                return_value=profile,
            ),
            mock.patch.object(onboarding, "mark_email_verified") as mock_mark,
        ):
            self.adapter._mark_email_verified(user=mock.Mock(), extra_data={})

        mock_mark.assert_not_called()

    def test_mark_email_verified_ignores_unverified_provider_response(self):
        """Avoid marking verification when the provider does not confirm it."""
        profile = mock.Mock(is_email_verified=False)
        with (
            mock.patch.object(
                onboarding,
                "ensure_onboarding_profile",
                return_value=profile,
            ),
            mock.patch.object(onboarding, "mark_email_verified") as mock_mark,
        ):
            self.adapter._mark_email_verified(
                user=mock.Mock(),
                extra_data={"email_verified": False, "verified_email": False},
            )

        mock_mark.assert_not_called()
