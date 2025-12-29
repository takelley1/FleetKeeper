# Path: simplectl/simplectl/settings_env.py
# Description: Provide helpers for deriving Django settings from environment variables.
"""Provide helpers for deriving Django settings from environment variables."""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping, MutableMapping
from pathlib import Path
from typing import Any

from django.core.exceptions import ImproperlyConfigured

EnvMapping = Mapping[str, str] | MutableMapping[str, str] | None
DEFAULT_SECRET_PLACEHOLDER = "django-insecure-placeholder"


class SecretKeyMissingError(ImproperlyConfigured):
    """Raised when the Django secret key is missing or using a placeholder."""

    def __init__(self) -> None:
        """Initialize the exception with guidance on setting the secret key."""
        super().__init__(
            "SIMPLECTL_SECRET_KEY must be set and cannot use the placeholder."
        )


def _get_env(env: EnvMapping, key: str, default: str | None = None) -> str | None:
    """Return the environment value from the supplied mapping or os.environ."""
    source = env if env is not None else os.environ
    return source.get(key, default)


def _split_csv(value: str) -> list[str]:
    """Split a comma-separated string into trimmed tokens, removing empties."""
    return [token.strip() for token in value.split(",") if token.strip()]


def _to_bool(value: str | None, default: bool = False) -> bool:
    """Convert the provided environment string to a boolean flag."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _to_int(value: str | None, default: int) -> int:
    """Convert the provided environment string to an integer value."""
    if value is None or value.strip() == "":
        return default
    return int(value)


def get_secret_key(env: EnvMapping = None) -> str:
    """Return the validated Django secret key from the environment."""
    secret_key = _get_env(env, "SIMPLECTL_SECRET_KEY")
    return validate_secret_key(secret_key)


def validate_secret_key(secret_key: str | None) -> str:
    """Ensure the Django secret key is provided and not using the placeholder."""
    if not secret_key or secret_key == DEFAULT_SECRET_PLACEHOLDER:
        raise SecretKeyMissingError
    return secret_key


def get_allowed_hosts(
    base_hosts: Iterable[str] | None = None,
    env: EnvMapping = None,
) -> list[str]:
    """Return allowed hosts, merging defaults with comma-separated overrides."""
    hosts = list(base_hosts or [])
    raw_value = _get_env(env, "SIMPLECTL_ALLOWED_HOSTS")
    if raw_value:
        hosts.extend(_split_csv(raw_value))
    return hosts


def get_debug_flag(env: EnvMapping = None) -> bool:
    """Return True when the environment contains a truthy SIMPLECTL_DEBUG value."""
    raw_value = _get_env(env, "SIMPLECTL_DEBUG", "")
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


def build_database_config(base_dir: Path, env: EnvMapping = None) -> dict[str, Any]:
    """Return Django DATABASES entry derived from environment variables."""
    engine = _get_env(env, "SIMPLECTL_DB_ENGINE")
    if not engine:
        database_name = base_dir / "db.sqlite3"
        test_name = _get_env(env, "SIMPLECTL_DB_TEST_NAME")
        test_database_name = (
            Path(test_name) if test_name else base_dir / "test_db.sqlite3"
        )
        return {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": database_name,
            "TEST": {"NAME": test_database_name},
        }
    config: dict[str, object] = {
        "ENGINE": engine,
        "NAME": _get_env(env, "SIMPLECTL_DB_NAME", ""),
        "USER": _get_env(env, "SIMPLECTL_DB_USER", ""),
        "PASSWORD": _get_env(env, "SIMPLECTL_DB_PASSWORD", ""),
        "HOST": _get_env(env, "SIMPLECTL_DB_HOST", ""),
    }
    port_value = _get_env(env, "SIMPLECTL_DB_PORT")
    if port_value:
        config["PORT"] = int(port_value)
    return config


def get_bool(env: EnvMapping, key: str, default: bool = False) -> bool:
    """Return a boolean flag loaded from an environment variable."""
    raw_value = _get_env(env, key)
    return _to_bool(raw_value, default)


def get_int(env: EnvMapping, key: str, default: int) -> int:
    """Return an integer derived from an environment variable."""
    raw_value = _get_env(env, key)
    return _to_int(raw_value, default)


def get_csrf_trusted_origins(env: EnvMapping = None) -> list[str]:
    """Return CSRF trusted origins as a list derived from CSV env values."""
    raw_value = _get_env(env, "SIMPLECTL_CSRF_TRUSTED_ORIGINS", "")
    return _split_csv(raw_value)


def build_email_settings(env: EnvMapping = None) -> dict[str, object]:
    """Return email configuration derived from environment variables."""
    backend = _get_env(
        env,
        "SIMPLECTL_EMAIL_BACKEND",
        "django.core.mail.backends.console.EmailBackend",
    )
    host = _get_env(env, "SIMPLECTL_EMAIL_HOST", "")
    host_user = _get_env(env, "SIMPLECTL_EMAIL_HOST_USER", "")
    host_password = _get_env(env, "SIMPLECTL_EMAIL_HOST_PASSWORD", "")
    use_tls = get_bool(env, "SIMPLECTL_EMAIL_USE_TLS", False)
    use_ssl = get_bool(env, "SIMPLECTL_EMAIL_USE_SSL", False)
    timeout = get_int(env, "SIMPLECTL_EMAIL_TIMEOUT", 30)
    port = get_int(env, "SIMPLECTL_EMAIL_PORT", 25)
    default_from = _get_env(
        env,
        "SIMPLECTL_DEFAULT_FROM_EMAIL",
        "Simplectl <noreply@simplectl.local>",
    )
    return {
        "BACKEND": backend,
        "HOST": host,
        "PORT": port,
        "USER": host_user,
        "PASSWORD": host_password,
        "USE_TLS": use_tls,
        "USE_SSL": use_ssl,
        "TIMEOUT": timeout,
        "DEFAULT_FROM_EMAIL": default_from,
    }


def get_log_level(env: EnvMapping = None) -> str:
    """Return the configured log level."""
    return _get_env(env, "SIMPLECTL_LOG_LEVEL", "INFO")


def allow_user_signup(env: EnvMapping = None) -> bool:
    """Return True when user signup should be enabled."""
    return get_bool(env, "SIMPLECTL_ALLOW_USER_SIGNUP", True)


def build_sqlite_pragma_settings(env: EnvMapping = None) -> dict[str, object]:
    """Return SQLite pragma settings derived from the environment."""
    return {
        "journal_mode": _get_env(env, "SIMPLECTL_SQLITE_JOURNAL_MODE", "wal"),
        "synchronous": get_int(env, "SIMPLECTL_SQLITE_SYNCHRONOUS", 1),
        "busy_timeout_ms": get_int(env, "SIMPLECTL_SQLITE_BUSY_TIMEOUT_MS", 5000),
    }


def build_content_security_policy(env: EnvMapping = None) -> str:
    """Return the Content Security Policy string."""
    raw = _get_env(env, "SIMPLECTL_CONTENT_SECURITY_POLICY")
    if raw:
        return raw
    directives = {
        "default-src": ["'self'"],
        "style-src": [
            "'self'",
            "'unsafe-inline'",
            "https://cdn.tailwindcss.com",
            "https://cdn.datatables.net",
        ],
        "script-src": [
            "'self'",
            "'unsafe-inline'",
            "https://cdn.tailwindcss.com",
            "https://ajax.googleapis.com",
            "https://cdn.datatables.net",
            "https://cdn.jsdelivr.net",
        ],
        "img-src": ["'self'", "data:"],
        "connect-src": ["'self'"],
    }
    return "; ".join(
        f"{directive} {' '.join(values)}" for directive, values in directives.items()
    )
