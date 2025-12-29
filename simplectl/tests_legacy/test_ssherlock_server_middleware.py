# Path: simplectl/tests_legacy/test_ssherlock_server_middleware.py
# Description: Validate middleware behaviors such as CSP and metrics instrumentation.
"""Tests for Django middleware implementations shipping with Simplectl."""

from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory, TestCase, override_settings
from simplectl_server.middleware.content_security_policy import (
    ContentSecurityPolicyMiddleware,
)
from simplectl_server.middleware.metrics import MetricsMiddleware


class ContentSecurityPolicyMiddlewareTests(TestCase):
    """Ensure the CSP middleware stamps responses appropriately."""

    def setUp(self) -> None:
        """Create a request factory and baseline response callable."""
        self.factory = RequestFactory()
        self.get_response = lambda _request: HttpResponse("ok")

    @override_settings(CONTENT_SECURITY_POLICY="default-src 'self'")
    def test_adds_policy_header_when_configured(self) -> None:
        """Ensure configured policies are added to responses."""
        middleware = ContentSecurityPolicyMiddleware(self.get_response)
        response = middleware(self.factory.get("/"))

        self.assertEqual(response["Content-Security-Policy"], "default-src 'self'")

    @override_settings(CONTENT_SECURITY_POLICY="")
    def test_skips_policy_header_when_empty(self) -> None:
        """Ensure blank policies do not introduce empty headers."""
        middleware = ContentSecurityPolicyMiddleware(self.get_response)
        response = middleware(self.factory.get("/"))

        self.assertNotIn("Content-Security-Policy", response)


class MetricsMiddlewareTests(TestCase):
    """Ensure helper methods handle resolver metadata correctly."""

    def test_resolve_view_name_falls_back_to_path(self) -> None:
        """Ensure the middleware leverages the request path when view names missing."""
        request = RequestFactory().get("/status/")
        request.resolver_match = None

        self.assertEqual(MetricsMiddleware.resolve_view_name(request), "/status/")

    def test_resolve_view_name_defaults_to_unknown(self) -> None:
        """Ensure empty requests are labeled unknown."""
        request = HttpRequest()
        request.method = "GET"
        request.path = ""
        request.resolver_match = None

        self.assertEqual(MetricsMiddleware.resolve_view_name(request), "unknown")
