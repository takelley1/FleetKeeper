# Path: simplectl/tests/test_middleware.py
# Description: Validate Simplectl middleware behaviors.
"""Tests for Simplectl middleware."""

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings
from simplectl_server.middleware.content_security_policy import (
    ContentSecurityPolicyMiddleware,
)


class MiddlewareTests(SimpleTestCase):
    """Exercise middleware behaviors."""

    def setUp(self) -> None:
        """Initialize request factory for tests."""
        self.factory = RequestFactory()

    @override_settings(CONTENT_SECURITY_POLICY="default-src 'self'")
    def test_content_security_policy_set(self) -> None:
        """Add CSP headers when configured."""
        middleware = ContentSecurityPolicyMiddleware(lambda _request: HttpResponse())
        response = middleware(self.factory.get("/"))

        self.assertEqual(response["Content-Security-Policy"], "default-src 'self'")

    @override_settings(CONTENT_SECURITY_POLICY="")
    def test_content_security_policy_skipped(self) -> None:
        """Skip CSP header when not configured."""
        middleware = ContentSecurityPolicyMiddleware(lambda _request: HttpResponse())
        response = middleware(self.factory.get("/"))

        self.assertNotIn("Content-Security-Policy", response)
