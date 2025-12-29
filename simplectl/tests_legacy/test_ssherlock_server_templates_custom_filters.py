# Path: simplectl/tests_legacy/test_ssherlock_server_templates_custom_filters.py
# Description: Exercise template filters declared for Simplectl server templates.
"""Tests for custom template filters."""

import datetime
from types import SimpleNamespace

from django.test import SimpleTestCase
from simplectl_server.templatetags import custom_filters


class GetAttrFilterTests(SimpleTestCase):
    """Validate the get_attr template filter."""

    def test_get_attr_returns_attribute_value(self):
        """Ensure the filter returns existing attributes."""
        obj = SimpleNamespace(name="example")
        self.assertEqual(custom_filters.get_attr(obj, "name"), "example")

    def test_get_attr_returns_none_for_missing_attribute(self):
        """Ensure the filter returns None for missing attributes."""
        obj = SimpleNamespace()
        self.assertIsNone(custom_filters.get_attr(obj, "missing"))


class FormatDurationFilterTests(SimpleTestCase):
    """Validate the format_duration template filter."""

    def test_format_duration_from_timedelta(self):
        """Ensure timedeltas are rendered into human readable strings."""
        duration = datetime.timedelta(hours=1, minutes=30, seconds=15)
        self.assertEqual(
            custom_filters.format_duration(duration),
            "1 hour 30 minutes 15 seconds",
        )

    def test_format_duration_from_seconds(self):
        """Ensure second counts are converted into friendly output."""
        self.assertEqual(
            custom_filters.format_duration(45),
            "45 seconds",
        )

    def test_format_duration_from_string_seconds(self):
        """Ensure numeric strings are parsed and rendered."""
        self.assertEqual(
            custom_filters.format_duration("65"),
            "1 minute 5 seconds",
        )

    def test_format_duration_handles_zero(self):
        """Ensure zero durations still render seconds."""
        self.assertEqual(custom_filters.format_duration(0), "0 seconds")

    def test_format_duration_handles_invalid_input(self):
        """Ensure invalid inputs return the guard value."""
        self.assertEqual(
            custom_filters.format_duration("not-a-number"),
            "Invalid Duration",
        )

    def test_format_duration_returns_empty_string_for_none(self):
        """Ensure None inputs yield an empty string."""
        self.assertEqual(custom_filters.format_duration(None), "")

    def test_format_duration_handles_plural_hours(self):
        """Ensure multi-hour durations render correctly."""
        self.assertEqual(custom_filters.format_duration(7200), "2 hours")

    def test_format_duration_handles_single_second(self):
        """Ensure a single second uses the singular label."""
        self.assertEqual(custom_filters.format_duration(1), "1 second")

    def test_format_duration_strips_trailing_whitespace(self):
        """Ensure composite durations do not introduce trailing whitespace."""
        self.assertEqual(custom_filters.format_duration(3660), "1 hour 1 minute")

    def test_startswith_handles_none_inputs(self):
        """Return False when either operand is None."""
        self.assertFalse(custom_filters.startswith(None, "prefix"))
        self.assertFalse(custom_filters.startswith("value", None))
