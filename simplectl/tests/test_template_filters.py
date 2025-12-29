# Path: simplectl/tests/test_template_filters.py
# Description: Validate Simplectl template filters.
"""Tests for Simplectl template filters."""

import datetime

from django.test import SimpleTestCase
from simplectl_server.templatetags import custom_filters


class TemplateFilterTests(SimpleTestCase):
    """Exercise custom template filters."""

    def test_get_attr(self) -> None:
        """Return attributes by name."""

        class Stub:
            """Simple stub object for attribute access."""

            value = "ok"

        self.assertEqual(custom_filters.get_attr(Stub(), "value"), "ok")
        self.assertIsNone(custom_filters.get_attr(Stub(), "missing"))

    def test_format_duration(self) -> None:
        """Format durations into human-readable strings."""
        duration = datetime.timedelta(hours=1, minutes=2, seconds=3)
        formatted = custom_filters.format_duration(duration)

        self.assertIn("hour", formatted)
        self.assertIn("minute", formatted)
        self.assertIn("second", formatted)
        self.assertEqual(custom_filters.format_duration(None), "")
        self.assertEqual(custom_filters.format_duration("invalid"), "Invalid Duration")

    def test_format_duration_numeric_values(self) -> None:
        """Format integer and float duration values."""
        self.assertEqual(custom_filters.format_duration(0), "0 seconds")
        self.assertEqual(custom_filters.format_duration(60), "1 minute")
        self.assertIn("second", custom_filters.format_duration(45.0))

    def test_startswith(self) -> None:
        """Return True when strings share prefixes."""
        self.assertTrue(custom_filters.startswith("simplectl", "simple"))
        self.assertFalse(custom_filters.startswith("simplectl", "other"))
        self.assertFalse(custom_filters.startswith(None, "simple"))
        self.assertFalse(custom_filters.startswith("simplectl", None))
