# Path: simplectl/tests_legacy/test_ssherlock_server_views_legal.py
# Description: Validate legal disclosure pages and shared footer links.
"""Test coverage for privacy and terms pages."""

import datetime
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse


class LegalPagesTests(TestCase):
    """Validate rendering of the legal disclosure views."""

    def test_privacy_policy_view_renders_expected_content(self):
        """Ensure the privacy policy view returns the expected template and copy."""
        response = self.client.get(reverse("privacy_policy"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "legal/privacy.html")
        content = response.content.decode("utf-8")
        self.assertIn("Privacy Policy", content)
        self.assertIn('data-testid="privacy-contact-email"', content)

    def test_terms_of_service_view_renders_expected_content(self):
        """Ensure the terms of service view returns the expected template and copy."""
        response = self.client.get(reverse("terms_of_service"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "legal/terms.html")
        content = response.content.decode("utf-8")
        self.assertIn("Terms of Service", content)
        self.assertIn('data-testid="terms-governing-law"', content)

    def test_public_landing_page_links_to_legal_pages(self):
        """Ensure the landing page footer links to privacy and terms pages."""
        response = self.client.get(reverse("landing"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn('data-testid="footer-privacy-link"', content)
        self.assertIn('data-testid="footer-terms-link"', content)

    @override_settings(
        LEGAL_CONTACT_EMAIL="legal@example.com",
        LEGAL_POLICY_LAST_UPDATED=datetime.date(2024, 1, 1),
    )
    def test_privacy_policy_reflects_overridden_settings(self):
        """Ensure the privacy page mirrors override values."""
        response = self.client.get(reverse("privacy_policy"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("legal@example.com", content)
        self.assertIn("January 1, 2024", content)

    @override_settings(
        LEGAL_CONTACT_EMAIL="terms@example.com",
        LEGAL_TERMS_LAST_UPDATED=datetime.date(2023, 5, 3),
        TERMS_GOVERNING_LAW="State of Example",
    )
    def test_terms_of_service_reflects_overridden_settings(self):
        """Ensure the terms page mirrors override values."""
        response = self.client.get(reverse("terms_of_service"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn("terms@example.com", content)
        self.assertIn("May 3, 2023", content)
        self.assertIn("State of Example", content)

    @override_settings(
        LEGAL_TERMS_LAST_UPDATED=datetime.date(2024, 6, 15),
    )
    def test_safe_date_uses_date_instances_directly(self):
        """Ensure date objects pass through unchanged."""
        response = self.client.get(reverse("terms_of_service"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("June 15, 2024", response.content.decode("utf-8"))

    @override_settings(LEGAL_POLICY_LAST_UPDATED=None)
    def test_safe_date_falls_back_for_missing_value(self):
        """Ensure missing policy dates fall back to today's date in the view."""
        with mock.patch("simplectl_server.views.legal.timezone") as mock_timezone:
            mock_timezone.now.return_value = datetime.datetime(
                2024,
                7,
                4,
                tzinfo=datetime.timezone.utc,
            )
            response = self.client.get(reverse("privacy_policy"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("July 4, 2024", response.content.decode("utf-8"))

    @override_settings(LEGAL_POLICY_LAST_UPDATED="2024-02-10")
    def test_safe_date_parses_string_setting(self):
        """Ensure string settings are parsed into date objects."""
        response = self.client.get(reverse("privacy_policy"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("February 10, 2024", response.content.decode("utf-8"))

    @override_settings(LEGAL_POLICY_LAST_UPDATED="not-a-date")
    def test_safe_date_falls_back_to_today_on_invalid_string(self):
        """Ensure invalid date strings fall back to today's date."""
        with mock.patch("simplectl_server.views.legal.timezone") as mock_timezone:
            mock_timezone.now.return_value = datetime.datetime(
                2024,
                5,
                1,
                tzinfo=datetime.timezone.utc,
            )
            response = self.client.get(reverse("privacy_policy"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("May 1, 2024", response.content.decode("utf-8"))
