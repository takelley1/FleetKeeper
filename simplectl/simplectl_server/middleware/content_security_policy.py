# Path: simplectl/simplectl_server/middleware/content_security_policy.py
# Description: Attach Content Security Policy headers to every Django response.
"""Provide middleware that stamps Content Security Policy headers onto responses."""

from __future__ import annotations

from collections.abc import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse


class ContentSecurityPolicyMiddleware:
    """Apply the configured CSP header to each outgoing response."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        """Initialize middleware with Django's response callable.

        Args:
            get_response (Callable[[HttpRequest], HttpResponse]): Django's view pipeline.

        """
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        """Add the Content Security Policy header when configured.

        Args:
            request (HttpRequest): Incoming HTTP request.

        Returns:
            HttpResponse: Response potentially updated with the CSP header.

        """
        response = self.get_response(request)
        policy = getattr(settings, "CONTENT_SECURITY_POLICY", "")
        if policy:
            response["Content-Security-Policy"] = policy
        return response
