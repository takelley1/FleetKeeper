# Path: simplectl/tests/test_context_processors.py
# Description: Validate Simplectl context processor output.
"""Tests for template context processors."""

from django.test import SimpleTestCase, override_settings
from simplectl_server import context_processors


class ContextProcessorTests(SimpleTestCase):
    """Exercise context processor helpers."""

    @override_settings(SHOW_DASHBOARD=False, ALLOW_USER_SIGNUP=False)
    def test_feature_flags(self) -> None:
        """Return the configured feature flag values."""
        flags = context_processors.feature_flags(None)

        self.assertFalse(flags["show_dashboard"])
        self.assertFalse(flags["allow_user_signup"])
