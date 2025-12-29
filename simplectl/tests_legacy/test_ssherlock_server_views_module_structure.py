# Path: simplectl/tests_legacy/test_ssherlock_server_views_module_structure.py
# Description: Validate Django view package layout and shared presentation helpers.
"""Ensure the server view layer exposes modular structure and helper utilities."""

from importlib import import_module

from django.test import SimpleTestCase
from simplectl_server import utils
from simplectl_server.forms import CredentialForm
from simplectl_server.models import Credential


class ViewModuleStructureTests(SimpleTestCase):
    """Verify the Django view package is organized into logical modules."""

    def test_dashboard_module_exports_home(self):
        """Ensure the dashboard module exists and exposes the home view."""
        module = import_module("simplectl_server.views.dashboard")
        self.assertTrue(hasattr(module, "home"))

    def test_object_crud_module_exports_generic_views(self):
        """Ensure the object CRUD module exposes generic CRUD views."""
        module = import_module("simplectl_server.views.object_crud")
        for attribute in (
            "ObjectCreateView",
            "ObjectUpdateView",
            "ObjectDeleteView",
            "ObjectListView",
        ):
            self.assertTrue(hasattr(module, attribute), f"Missing {attribute}")

    def test_runner_api_module_exports_request_job(self):
        """Ensure the runner API module exists and exposes request_job."""
        module = import_module("simplectl_server.views.runner_api")
        self.assertTrue(hasattr(module, "request_job"))

    def test_account_module_exports_account_view(self):
        """Ensure the account module exists and exposes account."""
        module = import_module("simplectl_server.views.account")
        self.assertTrue(hasattr(module, "account"))

    def test_jobs_module_exports_management_views(self):
        """Ensure the jobs module exists and exposes management and detail views."""
        module = import_module("simplectl_server.views.jobs")
        for attribute in (
            "create_job",
            "retry_job",
            "cancel_job",
            "view_job",
            "get_full_job_log",
            "stream_job_log",
            "stream_job_status",
        ):
            self.assertTrue(hasattr(module, attribute), f"Missing {attribute}")


class PresentationHelperTests(SimpleTestCase):
    """Verify helper utilities expose canonical presentation metadata."""

    def test_get_model_form_config_returns_expected_mapping(self):
        """Ensure the helper returns the model and form classes for a model type."""
        model_class, form_class = utils.get_model_form_config("credential")
        self.assertIs(model_class, Credential)
        self.assertIs(form_class, CredentialForm)

    def test_get_object_table_config_includes_columns_and_fields(self):
        """Ensure the helper returns table metadata for CRUD listings."""
        config = utils.get_object_table_config("credential")
        self.assertEqual(
            config["column_headers"],
            ["Creation", "Name", "Description", "Username", "Password"],
        )
        self.assertEqual(
            config["object_fields"],
            ["created_at", "credential_name", "description", "username", "password"],
        )
