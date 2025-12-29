# Path: simplectl/tests_legacy/test_ssherlock_factories_core.py
# Description: Validate reusable test data factories for Django models.
"""Tests for shared factory helpers used across Django test modules."""

from django.test import TestCase
from tests import factories


class FactoryGenerationTests(TestCase):
    """Ensure factory helpers return model instances with expected defaults."""

    def test_create_user_sets_default_email_and_username(self) -> None:
        """Ensure create_user applies sane defaults and persists users."""
        user = factories.create_user()
        self.assertTrue(user.email.endswith("@example.com"))
        self.assertTrue(user.username.startswith("user"))

    def test_create_bastion_host_links_user(self) -> None:
        """Ensure create_bastion_host attaches to the provided user."""
        user = factories.create_user()
        bastion = factories.create_bastion_host(user=user)
        self.assertEqual(bastion.user, user)
        self.assertIn("bastion", bastion.hostname)

    def test_create_credential_defaults_to_password_type(self) -> None:
        """Ensure create_credential yields password-based credentials by default."""
        user = factories.create_user()
        credential = factories.create_credential(user=user)
        self.assertEqual(credential.user, user)
        self.assertEqual(
            credential.credential_type,
            credential.CREDENTIAL_TYPE_PASSWORD,
        )

    def test_create_target_host_uses_unique_hostname(self) -> None:
        """Ensure target host factory produces unique hostnames."""
        user = factories.create_user()
        first_host = factories.create_target_host(user=user)
        second_host = factories.create_target_host(user=user)
        self.assertNotEqual(first_host.hostname, second_host.hostname)

    def test_create_job_populates_relationships(self) -> None:
        """Ensure job factory attaches related objects and default status."""
        user = factories.create_user()
        job = factories.create_job(user=user)
        self.assertEqual(job.user, user)
        self.assertGreater(job.target_host.count(), 0)
        self.assertEqual(job.status, "Pending")
