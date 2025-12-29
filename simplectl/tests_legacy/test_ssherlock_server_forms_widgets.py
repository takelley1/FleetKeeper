# Path: simplectl/tests_legacy/test_ssherlock_server_forms_widgets.py
# Description: Validate Simplectl form widgets for usability and rendering.
"""Widget form tests for Simplectl."""

from django.test import TestCase
from simplectl_server.forms import PrettyJSONTextarea


class PrettyJSONTextareaTests(TestCase):
    """Validate JSON pretty-printing widget behaviour."""

    def test_format_value_returns_original_on_json_error(self):
        """Ensure invalid JSON strings are returned unchanged."""
        widget = PrettyJSONTextarea()
        malformed = "{not-json"
        self.assertEqual(widget.format_value(malformed), malformed)

    def test_format_value_falls_back_on_type_error(self):
        """Ensure non-serialisable values delegate to the parent."""
        widget = PrettyJSONTextarea()
        non_serialisable = {1, 2}
        formatted = widget.format_value(non_serialisable)
        self.assertIsInstance(formatted, str)
        self.assertNotEqual(formatted, "")
        self.assertIn("1", formatted)
        self.assertIn("2", formatted)


class TestPrettyJSONTextarea(TestCase):
    """Test suite for the `PrettyJSONTextarea` widget."""

    def test_pretty_json_textarea_ignores_none(self):
        """Ensure the widget handles `None` input gracefully."""
        widget = PrettyJSONTextarea()
        self.assertEqual(widget.format_value(None), "")

    def test_pretty_json_textarea_returns_invalid_json_string(self):
        """Ensure the widget returns the original string for invalid JSON."""
        widget = PrettyJSONTextarea()
        raw_value = "{invalid json"
        self.assertEqual(widget.format_value(raw_value), raw_value)

    def test_pretty_json_textarea_formats_mapping(self):
        """Ensure the widget correctly formats a JSON object."""
        widget = PrettyJSONTextarea()
        pretty = widget.format_value({"key": "value"})
        self.assertEqual(pretty, '{\n  "key": "value"\n}')
