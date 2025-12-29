# Path: simplectl/tests/test_object_crud.py
# Description: Cover edge cases for generic CRUD view helpers.
"""Tests for CRUD helper behaviors in the Simplectl UI."""

from django.contrib.auth import get_user_model
from django.http import Http404
from django.test import RequestFactory, TestCase
from simplectl_server.models import Host, Metric
from simplectl_server.utils import OBJECT_TABLE_CONFIG
from simplectl_server.views.object_crud import (
    ObjectCreateView,
    ObjectListView,
    ObjectViewMixin,
)


class ObjectCrudTests(TestCase):
    """Exercise CRUD mixin edge cases."""

    def setUp(self) -> None:
        """Create a user for requests."""
        self.user = get_user_model().objects.create_user(
            username="crud-user",
            email="crud@example.com",
            password="strong-password-123",
        )
        self.factory = RequestFactory()

    def test_get_queryset_returns_all_for_unscoped_model(self) -> None:
        """Return all rows when the model is not user-scoped."""
        host = Host.objects.create(
            user=self.user,
            hostname="metric-host.local",
        )
        metric = Metric.objects.create(
            host=host,
            cpu_percent=12.5,
        )
        request = self.factory.get("/metrics")
        request.user = self.user

        class MetricView(ObjectViewMixin):
            """Override get_model to use Metric for testing."""

            def get_model(self):  # type: ignore[override]
                """Return the Metric model for testing."""
                return Metric

        view = MetricView()
        view.request = request
        queryset = view.get_queryset()

        self.assertEqual(list(queryset), [metric])

    def test_object_list_view_uses_template_override(self) -> None:
        """Use the configured template when specified in the table config."""
        original_template = OBJECT_TABLE_CONFIG["host"].get("template_name")
        OBJECT_TABLE_CONFIG["host"]["template_name"] = "objects/override.html"
        try:
            view = ObjectListView()
            view.kwargs = {"model_type": "host"}
            view.request = self.factory.get("/host_list")

            self.assertEqual(view.get_template_names(), ["objects/override.html"])
        finally:
            if original_template is None:
                OBJECT_TABLE_CONFIG["host"].pop("template_name", None)
            else:
                OBJECT_TABLE_CONFIG["host"]["template_name"] = original_template

    def test_get_model_type_requires_value(self) -> None:
        """Raise when model type is missing."""
        view = ObjectListView()
        view.kwargs = {}

        with self.assertRaises(Http404):
            view.get_model_type()

    def test_form_kwargs_include_user_for_host_group(self) -> None:
        """Inject the user for host group form construction."""
        request = self.factory.get("/add/host_group")
        request.user = self.user

        view = ObjectCreateView()
        view.request = request
        view.kwargs = {"model_type": "host_group"}

        kwargs = view.get_form_kwargs()

        self.assertEqual(kwargs["user"], self.user)

    def test_form_kwargs_exclude_user_for_host(self) -> None:
        """Avoid injecting the user for unscoped forms."""
        request = self.factory.get("/add/host")
        request.user = self.user

        view = ObjectCreateView()
        view.request = request
        view.kwargs = {"model_type": "host"}

        kwargs = view.get_form_kwargs()

        self.assertNotIn("user", kwargs)
