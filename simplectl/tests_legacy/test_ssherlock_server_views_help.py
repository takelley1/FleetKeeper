# Path: simplectl/tests_legacy/test_ssherlock_server_views_help.py
# Description: Validate the help page rendering and navigation entry points.
"""Test coverage for the Simplectl help and user guide page."""

from django.test import TestCase
from django.urls import reverse
from tests import factories


class HelpPageTests(TestCase):
    """Validate the help/user guide page and its links."""

    def test_public_pages_link_to_help(self):
        """Ensure public navigation and footer expose the help link."""
        response = self.client.get(reverse("landing"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn('data-testid="nav-help-link"', content)
        self.assertIn('data-testid="footer-help-link"', content)

    def test_authenticated_nav_includes_help_link(self):
        """Ensure authenticated navigation surfaces the help page link."""
        user = factories.create_user()
        self.client.force_login(user)
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn('data-testid="nav-help-link"', content)

    def test_help_page_renders_full_authenticated_nav(self):
        """Ensure the help page displays the full authenticated navbar when signed in."""
        user = factories.create_user()
        self.client.force_login(user)
        response = self.client.get(reverse("help"))
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertIn('data-testid="nav-inventory-button"', content)
        self.assertIn('data-testid="nav-account-button"', content)
        self.assertIn('data-testid="nav-logout-button"', content)
