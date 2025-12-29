# Path: simplectl/tests/test_app_config.py
# Description: Validate Simplectl app configuration and admin registrations.
"""Tests for app configuration and module imports."""

from importlib import import_module

from django.test import SimpleTestCase
from simplectl_server.apps import SimplectlServerConfig


class AppConfigTests(SimpleTestCase):
    """Exercise app config hooks and admin imports."""

    def test_ready_registers_pragmas(self) -> None:
        """Invoke the ready hook without errors."""
        config = SimplectlServerConfig(
            "simplectl_server", import_module("simplectl_server")
        )
        config.ready()

    def test_admin_import(self) -> None:
        """Import admin module to register models."""
        import_module("simplectl_server.admin")

    def test_management_imports(self) -> None:
        """Import management packages for coverage."""
        import_module("simplectl_server.management")
        import_module("simplectl_server.management.commands")
