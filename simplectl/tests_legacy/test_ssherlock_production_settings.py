# Path: simplectl/tests_legacy/test_ssherlock_production_settings.py
# Description: Validate hardened production Django settings and middleware.
"""Verify the production-focused Django settings behave as expected."""

from __future__ import annotations

import importlib
from types import ModuleType
from unittest import mock

import simplectl.settings as base_settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.test import SimpleTestCase, override_settings
from simplectl_server.middleware.content_security_policy import (
    ContentSecurityPolicyMiddleware,
)


def _reload_settings(env_overrides: dict[str, str]) -> ModuleType:
    """Reload the settings module with patched environment variables."""
    with mock.patch.dict("os.environ", env_overrides, clear=False):
        return importlib.reload(base_settings)


class ProductionSettingsTests(SimpleTestCase):
    """Validate security-sensitive values in the Django settings module."""

    def tearDown(self) -> None:
        """Reload settings to restore baseline after each test."""
        importlib.reload(base_settings)

    def test_secure_cookie_defaults_enabled(self) -> None:
        """Expect secure and HTTP-only cookie flags to default to hardened values."""
        self.assertTrue(base_settings.SESSION_COOKIE_SECURE)
        self.assertTrue(base_settings.CSRF_COOKIE_SECURE)
        self.assertTrue(base_settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(base_settings.CSRF_COOKIE_HTTPONLY)
        self.assertEqual(base_settings.SESSION_COOKIE_SAMESITE, "Strict")
        self.assertEqual(base_settings.CSRF_COOKIE_SAMESITE, "Strict")

    def test_force_https_flag_enables_hsts(self) -> None:
        """Ensure HSTS and SSL redirect activate once SIMPLECTL_FORCE_HTTPS is set."""
        self.assertFalse(base_settings.SECURE_SSL_REDIRECT)
        self.assertEqual(base_settings.SECURE_HSTS_SECONDS, 0)
        reloaded = _reload_settings({"SIMPLECTL_FORCE_HTTPS": "true"})
        self.assertTrue(reloaded.SECURE_SSL_REDIRECT)
        self.assertGreater(reloaded.SECURE_HSTS_SECONDS, 0)

    def test_secure_cookie_flag_can_be_disabled(self) -> None:
        """Ensure secure cookie enforcement can be turned off for local usage."""
        reloaded = _reload_settings({"SIMPLECTL_SECURE_COOKIES": "false"})
        self.assertFalse(reloaded.SESSION_COOKIE_SECURE)
        self.assertFalse(reloaded.CSRF_COOKIE_SECURE)

    def test_content_security_policy_middleware_registered(self) -> None:
        """Ensure the CSP middleware sits alongside SecurityMiddleware."""
        self.assertIn(
            "simplectl_server.middleware.content_security_policy.ContentSecurityPolicyMiddleware",
            base_settings.MIDDLEWARE,
        )
        self.assertIn("default-src", base_settings.CONTENT_SECURITY_POLICY)

    def test_content_security_policy_header_is_added(self) -> None:
        """Verify the middleware attaches the configured CSP header."""
        policy = "default-src 'self'; img-src 'self' data:"
        reloaded = _reload_settings({"SIMPLECTL_CSP_DEFAULT": policy})
        request = HttpRequest()
        response = HttpResponse("ok")
        with override_settings(CONTENT_SECURITY_POLICY=policy):
            middleware = ContentSecurityPolicyMiddleware(lambda _req: response)
            final_response = middleware(request)
            self.assertEqual(final_response["Content-Security-Policy"], policy)
        self.assertEqual(
            reloaded.CONTENT_SECURITY_POLICY,
            policy,
        )

    def test_default_csp_allows_third_party_assets(self) -> None:
        """Ensure the default CSP includes all required CDN origins."""
        policy = base_settings.CONTENT_SECURITY_POLICY
        self.assertIn("https://ajax.googleapis.com", policy)
        self.assertIn("https://cdn.datatables.net", policy)
        self.assertIn("https://cdn.jsdelivr.net", policy)

    def test_email_backend_defaults_to_console(self) -> None:
        """Ensure console backend remains the default for unconfigured environments."""
        self.assertEqual(
            base_settings.EMAIL_BACKEND,
            "django.core.mail.backends.console.EmailBackend",
        )
        self.assertEqual(
            base_settings.DEFAULT_FROM_EMAIL,
            "Simplectl <noreply@simplectl.local>",
        )

    def test_email_backend_env_configuration(self) -> None:
        """Ensure SMTP env vars override the default email backend."""
        reloaded = _reload_settings(
            {
                "SIMPLECTL_EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
                "SIMPLECTL_EMAIL_HOST": "smtp.example.com",
                "SIMPLECTL_EMAIL_PORT": "587",
                "SIMPLECTL_EMAIL_HOST_USER": "mailer",
                "SIMPLECTL_EMAIL_HOST_PASSWORD": "secret",
                "SIMPLECTL_EMAIL_USE_TLS": "true",
                "SIMPLECTL_DEFAULT_FROM_EMAIL": "alerts@example.com",
            },
        )
        self.assertEqual(
            reloaded.EMAIL_BACKEND,
            "django.core.mail.backends.smtp.EmailBackend",
        )
        self.assertEqual(reloaded.EMAIL_HOST, "smtp.example.com")
        self.assertEqual(reloaded.EMAIL_PORT, 587)
        self.assertEqual(reloaded.EMAIL_HOST_USER, "mailer")
        self.assertEqual(reloaded.EMAIL_HOST_PASSWORD, "secret")
        self.assertTrue(reloaded.EMAIL_USE_TLS)
        self.assertEqual(reloaded.DEFAULT_FROM_EMAIL, "alerts@example.com")

    def test_logging_configuration_uses_env_level(self) -> None:
        """Validate LOGGING picks up the SIMPLECTL_LOG_LEVEL override."""
        reloaded = _reload_settings({"SIMPLECTL_LOG_LEVEL": "debug"})
        self.assertEqual(reloaded.LOGGING["root"]["level"], "DEBUG")
        self.assertEqual(
            reloaded.LOGGING["loggers"]["simplectl_server"]["level"],
            "DEBUG",
        )

    def test_health_check_settings_surface_thresholds(self) -> None:
        """Ensure health-check related settings default and honor overrides."""
        self.assertEqual(base_settings.RUNNER_HEALTH_CHECK_MAX_STALE_SECONDS, 300)
        self.assertEqual(base_settings.WORKER_HEARTBEAT_TIMEOUT_SECONDS, 120)
        reloaded = _reload_settings(
            {
                "SIMPLECTL_RUNNER_MAX_STALE_SECONDS": "90",
                "SIMPLECTL_WORKER_HEARTBEAT_TIMEOUT_SECONDS": "45",
                "SIMPLECTL_HEALTH_CHECK_TOKEN": "token123",
            },
        )
        self.assertEqual(reloaded.RUNNER_HEALTH_CHECK_MAX_STALE_SECONDS, 90)
        self.assertEqual(reloaded.WORKER_HEARTBEAT_TIMEOUT_SECONDS, 45)
        self.assertEqual(reloaded.HEALTH_CHECK_SHARED_TOKEN, "token123")

    def test_disabling_user_defined_llm_requires_global_config(self) -> None:
        """Ensure the server refuses to start when feature flag is off without global config."""
        with self.assertRaises(ImproperlyConfigured):
            _reload_settings(
                {
                    "SIMPLECTL_ALLOW_USER_DEFINED_LLM_API": "false",
                    "SIMPLECTL_GLOBAL_LLM_API_CONFIG": "",
                },
            )
