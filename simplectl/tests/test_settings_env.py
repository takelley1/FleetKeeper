# Path: simplectl/tests/test_settings_env.py
# Description: Validate environment-driven settings helpers.
"""Tests for settings environment helpers."""

from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from simplectl import settings_env


class SettingsEnvTests(SimpleTestCase):
    """Exercise settings environment helper functions."""

    def test_secret_key_validation(self) -> None:
        """Reject missing or placeholder secret keys."""
        with self.assertRaises(ImproperlyConfigured):
            settings_env.validate_secret_key(None)

        self.assertEqual(
            settings_env.validate_secret_key("valid"),
            "valid",
        )
        self.assertEqual(
            settings_env.get_secret_key({"SIMPLECTL_SECRET_KEY": "valid"}),
            "valid",
        )

    def test_allowed_hosts_parsing(self) -> None:
        """Merge default hosts with environment overrides."""
        env = {"SIMPLECTL_ALLOWED_HOSTS": "example.com, api.local"}
        hosts = settings_env.get_allowed_hosts(["base.local"], env)

        self.assertIn("base.local", hosts)
        self.assertIn("example.com", hosts)
        self.assertIn("api.local", hosts)

    def test_debug_flag(self) -> None:
        """Parse debug flags from the environment."""
        env = {"SIMPLECTL_DEBUG": "true"}
        self.assertTrue(settings_env.get_debug_flag(env))

    def test_database_config_defaults(self) -> None:
        """Return sqlite config when engine is missing."""
        config = settings_env.build_database_config(Path("/tmp"))

        self.assertEqual(config["ENGINE"], "django.db.backends.sqlite3")

    def test_database_config_custom_engine(self) -> None:
        """Return configured database settings."""
        env = {
            "SIMPLECTL_DB_ENGINE": "django.db.backends.postgresql",
            "SIMPLECTL_DB_NAME": "db",
            "SIMPLECTL_DB_USER": "user",
            "SIMPLECTL_DB_PASSWORD": "pass",
            "SIMPLECTL_DB_HOST": "host",
            "SIMPLECTL_DB_PORT": "5432",
        }
        config = settings_env.build_database_config(Path("/tmp"), env)

        self.assertEqual(config["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(config["PORT"], 5432)

    def test_email_settings(self) -> None:
        """Return email settings with defaults."""
        settings = settings_env.build_email_settings({})

        self.assertIn("BACKEND", settings)
        self.assertEqual(
            settings["DEFAULT_FROM_EMAIL"], "Simplectl <noreply@simplectl.local>"
        )

    def test_log_level(self) -> None:
        """Return the configured log level."""
        env = {"SIMPLECTL_LOG_LEVEL": "DEBUG"}
        self.assertEqual(settings_env.get_log_level(env), "DEBUG")

    def test_allow_user_signup(self) -> None:
        """Parse signup toggle values."""
        env = {"SIMPLECTL_ALLOW_USER_SIGNUP": "0"}
        self.assertFalse(settings_env.allow_user_signup(env))

    def test_sqlite_pragmas(self) -> None:
        """Return sqlite pragma settings with defaults."""
        settings = settings_env.build_sqlite_pragma_settings({})

        self.assertEqual(settings["journal_mode"], "wal")

    def test_content_security_policy(self) -> None:
        """Return default and overridden CSP strings."""
        policy = settings_env.build_content_security_policy({})
        self.assertIn("default-src", policy)

        env = {"SIMPLECTL_CONTENT_SECURITY_POLICY": "default-src 'self'"}
        policy_override = settings_env.build_content_security_policy(env)
        self.assertEqual(policy_override, "default-src 'self'")

    def test_csrf_trusted_origins(self) -> None:
        """Parse CSV origins for CSRF configuration."""
        env = {"SIMPLECTL_CSRF_TRUSTED_ORIGINS": "https://a.com, https://b.com"}
        origins = settings_env.get_csrf_trusted_origins(env)

        self.assertEqual(origins, ["https://a.com", "https://b.com"])
