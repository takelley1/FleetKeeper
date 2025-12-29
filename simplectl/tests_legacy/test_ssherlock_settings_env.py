# Path: simplectl/tests_legacy/test_ssherlock_settings_env.py
# Description: Validate environment-driven helpers that configure Django settings.
"""Test helpers that derive Django settings from environment variables."""

from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured
from simplectl.settings_env import (
    allow_user_defined_llm_api,
    allow_user_signup,
    build_database_config,
    build_metrics_settings,
    build_social_provider_settings,
    get_allowed_hosts,
    get_debug_flag,
    get_global_llm_api_config,
    get_job_dispatch_pause_file,
    get_secret_key,
    require_email_verification,
    validate_secret_key,
)


def test_get_secret_key_prefers_env_value():
    """Ensure the helper favors the provided environment key for secrets."""
    env = {"SIMPLECTL_SECRET_KEY": "override-secret"}

    result = get_secret_key(env)

    assert result == "override-secret"


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"SIMPLECTL_SECRET_KEY": "django-insecure-placeholder"},
    ],
)
def test_get_secret_key_rejects_missing_or_placeholder(env):
    """Ensure secret key helper fails fast for unsafe values."""
    with pytest.raises(ImproperlyConfigured):
        get_secret_key(env=env)


def test_validate_secret_key_rejects_placeholder():
    """Ensure the server refuses to start when the secret key is missing."""
    with pytest.raises(ImproperlyConfigured):
        validate_secret_key("django-insecure-placeholder")


def test_validate_secret_key_rejects_empty_string():
    """Ensure the server refuses empty secret keys."""
    with pytest.raises(ImproperlyConfigured):
        validate_secret_key("")


@pytest.mark.parametrize(
    ("raw_hosts", "expected_suffix"),
    [
        ("example.com", ["example.com"]),
        ("example.com,api.example.com", ["example.com", "api.example.com"]),
        (
            "   api.example.com  ,  worker.internal  ",
            ["api.example.com", "worker.internal"],
        ),
    ],
)
def test_get_allowed_hosts_merges_defaults(raw_hosts, expected_suffix):
    """Ensure allowed hosts include defaults plus sanitized comma-separated items."""
    env = {"SIMPLECTL_ALLOWED_HOSTS": raw_hosts}

    result = get_allowed_hosts(base_hosts=["base.local"], env=env)

    assert result == ["base.local", *expected_suffix]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("true", True),
        ("TRUE", True),
        ("1", True),
        ("yes", True),
        ("false", False),
        ("0", False),
        ("", False),
    ],
)
def test_get_debug_flag_casts_common_truthy_values(value, expected):
    """Ensure debug flag helper converts various representations."""
    env = {"SIMPLECTL_DEBUG": value}

    assert get_debug_flag(env) is expected


def test_build_database_config_prefers_env_fields(tmp_path: Path):
    """Ensure database config uses environment overrides when available."""
    env = {
        "SIMPLECTL_DB_ENGINE": "django.db.backends.postgresql",
        "SIMPLECTL_DB_NAME": "simplectl",
        "SIMPLECTL_DB_USER": "service",
        "SIMPLECTL_DB_PASSWORD": "secret",
        "SIMPLECTL_DB_HOST": "db",
        "SIMPLECTL_DB_PORT": "5432",
    }

    config = build_database_config(base_dir=tmp_path, env=env)

    assert config == {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "simplectl",
        "USER": "service",
        "PASSWORD": "secret",
        "HOST": "db",
        "PORT": 5432,
    }


def test_build_database_config_defaults_to_sqlite(tmp_path: Path):
    """Ensure sqlite configuration is returned when no environment override exists."""
    config = build_database_config(base_dir=tmp_path, env={})

    assert config["ENGINE"] == "django.db.backends.sqlite3"
    assert config["NAME"] == tmp_path / "db.sqlite3"


def test_build_metrics_settings_defaults_to_disabled():
    """Ensure metrics remain disabled without explicit environment overrides."""
    config = build_metrics_settings(env={})

    assert config == {
        "enabled": False,
        "token": "",
        "environment": "local",
    }


def test_build_metrics_settings_parses_environment_vars():
    """Ensure env vars toggle metrics and surface environment labels."""
    env = {
        "SIMPLECTL_METRICS_ENABLED": "true",
        "SIMPLECTL_METRICS_TOKEN": "secret-token",
        "SIMPLECTL_ENVIRONMENT_NAME": "staging",
    }

    config = build_metrics_settings(env=env)

    assert config == {
        "enabled": True,
        "token": "secret-token",
        "environment": "staging",
    }


def test_get_job_dispatch_pause_file_defaults_to_data_directory(tmp_path: Path):
    """Ensure the pause file defaults to the shared data directory."""
    result = get_job_dispatch_pause_file(base_dir=tmp_path, env={})

    assert result == tmp_path.parent / "data" / "job_dispatch_paused"


def test_get_job_dispatch_pause_file_honors_env_override(tmp_path: Path):
    """Ensure the helper respects explicit environment overrides."""
    env = {"SIMPLECTL_JOB_DISPATCH_PAUSE_FILE": "/var/run/drain.lock"}

    result = get_job_dispatch_pause_file(base_dir=tmp_path, env=env)

    assert result == Path("/var/run/drain.lock")


def test_allow_user_defined_llm_api_defaults_true():
    """Ensure the feature flag defaults to True."""
    assert allow_user_defined_llm_api(env={}) is True


def test_allow_user_defined_llm_api_reads_canonical_env():
    """Ensure the canonical env var toggles the feature flag off."""
    env = {"SIMPLECTL_ALLOW_USER_DEFINED_LLM_API": "0"}

    assert allow_user_defined_llm_api(env=env) is False


def test_get_global_llm_api_config_parses_json():
    """Ensure the helper parses JSON dictionaries from the environment."""
    env = {
        "SIMPLECTL_GLOBAL_LLM_API_CONFIG": (
            '{"provider": "openai", "base_url": "https://admin", "api_key": "token"}'
        ),
    }

    config = get_global_llm_api_config(env=env)

    assert config == {
        "provider": "openai",
        "base_url": "https://admin",
        "api_key": "token",
    }


def test_get_global_llm_api_config_rejects_non_json_objects():
    """Ensure invalid JSON raises an informative error."""
    env = {"SIMPLECTL_GLOBAL_LLM_API_CONFIG": "not-json"}

    with pytest.raises(ValueError):
        get_global_llm_api_config(env=env)


def test_build_social_provider_settings_includes_enabled_providers():
    """Ensure enabled providers surface UI metadata and allauth app configs."""
    env = {
        "SIMPLECTL_SOCIAL_GOOGLE_ENABLED": "1",
        "SIMPLECTL_SOCIAL_GOOGLE_CLIENT_ID": "client",
        "SIMPLECTL_SOCIAL_GOOGLE_SECRET": "secret",
    }

    config = build_social_provider_settings(env=env)

    assert config["providers"] == [
        {
            "id": "google",
            "label": "Google",
            "icon": "google",
            "button_classes": "bg-white text-gray-900 hover:bg-gray-100",
        },
    ]
    assert config["allauth"]["google"]["APP"] == {
        "client_id": "client",
        "secret": "secret",
    }


def test_build_social_provider_settings_skips_disabled_entries():
    """Ensure providers lacking env toggles or secrets are excluded."""
    env = {
        "SIMPLECTL_SOCIAL_GOOGLE_ENABLED": "0",
        "SIMPLECTL_SOCIAL_GITHUB_ENABLED": "1",
        "SIMPLECTL_SOCIAL_GITHUB_CLIENT_ID": "",
        "SIMPLECTL_SOCIAL_GITHUB_SECRET": "",
    }

    config = build_social_provider_settings(env=env)

    assert not config["providers"]
    assert not config["allauth"]


def test_build_social_provider_settings_ignores_whitespace_credentials():
    """Ensure providers are omitted when client credentials are blank."""
    env = {
        "SIMPLECTL_SOCIAL_GOOGLE_ENABLED": "1",
        "SIMPLECTL_SOCIAL_GOOGLE_CLIENT_ID": "   ",
        "SIMPLECTL_SOCIAL_GOOGLE_SECRET": "   ",
    }

    config = build_social_provider_settings(env=env)

    assert not config["providers"]
    assert not config["allauth"]


def test_allow_user_signup_defaults_true():
    """Ensure signups remain enabled by default."""
    assert allow_user_signup(env={}) is True


def test_allow_user_signup_reads_env_flag():
    """Ensure the env flag disables signup when set to false."""
    env = {"SIMPLECTL_ALLOW_USER_SIGNUP": "0"}

    assert allow_user_signup(env=env) is False


def test_require_email_verification_defaults_true():
    """Ensure verification enforcement defaults to enabled."""
    assert require_email_verification(env={}) is True


def test_require_email_verification_reads_env_flag():
    """Ensure the env flag disables verification gating."""
    env = {"SIMPLECTL_REQUIRE_EMAIL_VERIFICATION": "0"}

    assert require_email_verification(env=env) is False
