# Path: simplectl/tests_legacy/test_ssherlock_server_admin.py
# Description: Ensure all Simplectl models are registered within Django admin.
"""Validate Django admin registrations for Simplectl models."""

from django.contrib import admin
from django.test import SimpleTestCase
from simplectl_server import admin as simplectl_admin  # noqa: F401
from simplectl_server import models


class TestAdminRegistrations(SimpleTestCase):
    """Ensure the admin exposes every model."""

    def test_every_model_is_registered(self) -> None:
        """Verify that all models appear in the Django admin site."""
        expected_models = [
            models.BastionHost,
            models.Credential,
            models.LlmApi,
            models.TargetHost,
            models.Job,
            models.UserMfaProfile,
            models.UserOnboardingProfile,
            models.AuditLogEntry,
            models.UserWallet,
            models.CreditTransaction,
            models.RunnerHeartbeat,
            models.SecurityProfile,
        ]
        for model in expected_models:
            with self.subTest(model=model.__name__):
                self.assertTrue(
                    admin.site.is_registered(model),
                    msg=f"{model.__name__} must be registered in Django admin.",
                )

    def test_user_is_visible_in_list_display(self) -> None:
        """Ensure admin list views show which user owns each object."""
        models_with_user = [
            models.BastionHost,
            models.Credential,
            models.LlmApi,
            models.TargetHost,
            models.TargetHostGroup,
            models.Job,
            models.SecurityProfile,
            models.UserWallet,
            models.UserOnboardingProfile,
            models.UserMfaProfile,
            models.AuditLogEntry,
        ]
        for model in models_with_user:
            with self.subTest(model=model.__name__):
                model_admin = admin.site._registry[model]
                self.assertIn(
                    "user",
                    model_admin.list_display,
                    msg=f"{model.__name__} admin must display the user field.",
                )
