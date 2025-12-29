# Path: simplectl/tests_legacy/test_ssherlock_server_services_onboarding.py
# Description: Cover onboarding service helpers including email throttling logic.
"""Tests for onboarding service helpers."""

import datetime

from django.test import TestCase
from django.utils import timezone
from simplectl_server.services import onboarding
from tests import factories


class OnboardingServiceTests(TestCase):
    """Ensure onboarding helpers enforce throttling and status rules."""

    def setUp(self):
        """Create a reusable user for onboarding tests."""
        self.user = factories.create_user(
            username="onboardee@example.com",
            email="onboardee@example.com",
        )

    def test_can_resend_email_returns_false_when_verified(self):
        """Ensure verified users cannot request additional emails."""
        profile = factories.create_onboarding_profile(
            user=self.user,
            email_verified_at=timezone.now(),
            email_verification_sent_at=timezone.now(),
        )
        self.assertFalse(onboarding.can_resend_email(profile))

    def test_can_resend_email_enforces_cooldown(self):
        """Ensure cooldown prevents spamming verification emails."""
        profile = factories.create_onboarding_profile(
            user=self.user,
            email_verified_at=None,
            email_verification_sent_at=timezone.now(),
        )
        self.assertFalse(onboarding.can_resend_email(profile))

    def test_can_resend_email_allows_after_cooldown(self):
        """Ensure cooldown expiry allows another email to be sent."""
        profile = factories.create_onboarding_profile(
            user=self.user,
            email_verified_at=None,
            email_verification_sent_at=timezone.now()
            - datetime.timedelta(seconds=onboarding.RESEND_COOLDOWN_SECONDS + 5),
        )
        self.assertTrue(onboarding.can_resend_email(profile))
