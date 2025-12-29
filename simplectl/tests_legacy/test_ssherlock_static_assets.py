# Path: simplectl/tests_legacy/test_ssherlock_static_assets.py
# Description: Ensure critical static assets are included with the Simplectl build.
"""Validate static asset availability for the Simplectl UI."""

from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class ManifestAvailabilityTests(TestCase):
    """Assert that the PWA manifest is discoverable and referenced."""

    def test_homepage_links_manifest_via_static_url(self) -> None:
        """Ensure the homepage HTML references the static manifest path."""
        response = self.client.get(reverse("landing"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            'href="/static/site.webmanifest"',
            response.content.decode("utf-8"),
        )

    def test_manifest_file_registered_with_staticfiles(self) -> None:
        """Ensure Django's staticfiles finders can resolve the manifest."""
        manifest_path = finders.find("site.webmanifest")
        self.assertIsNotNone(manifest_path)


class TargetHostScriptTests(TestCase):
    """Validate the select-all helper script remains syntactically valid."""

    def test_select_all_script_uses_javascript_comments(self) -> None:
        """Ensure the script header uses `//` comments so browsers parse it."""
        script_path = finders.find("scripts/select_all_target_hosts.js")
        self.assertIsNotNone(script_path)
        with Path(script_path).open(encoding="utf-8") as handle:
            first_line = handle.readline().strip()
        self.assertTrue(
            first_line.startswith("// Path:"),
            "select_all_target_hosts.js must start with a JavaScript comment",
        )


class DataTablesThemeTests(TestCase):
    """Validate the shared DataTables theme defaults."""

    def test_theme_sets_left_alignment_and_page_length(self) -> None:
        """Ensure DataTables defaults left-align columns and show 50 rows."""
        script_path = finders.find("scripts/data_tables_theme.js")
        self.assertIsNotNone(script_path)
        with Path(script_path).open(encoding="utf-8") as handle:
            contents = handle.read()
        self.assertIn("pageLength: 50", contents)
        self.assertIn('className: "text-left"', contents)
