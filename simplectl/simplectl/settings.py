# Path: simplectl/simplectl/settings.py
# Description: Configure Django settings for the Simplectl server application.
"""Django settings for the Simplectl project."""

from __future__ import annotations

import os
from pathlib import Path

from simplectl.settings_env import (
    allow_user_signup,
    build_content_security_policy,
    build_database_config,
    build_email_settings,
    build_sqlite_pragma_settings,
    get_allowed_hosts,
    get_csrf_trusted_origins,
    get_debug_flag,
    get_log_level,
    get_secret_key,
)

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = get_secret_key()
DEBUG = get_debug_flag()
ALLOWED_HOSTS = get_allowed_hosts(
    base_hosts=["host.docker.internal", "127.0.0.1", "localhost"],
)

SECURE_COOKIES = os.getenv("SIMPLECTL_SECURE_COOKIES", "1") == "1"
SESSION_COOKIE_SECURE = SECURE_COOKIES
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SECURE = SECURE_COOKIES
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"
CSRF_TRUSTED_ORIGINS = get_csrf_trusted_origins()
FORCE_HTTPS = os.getenv("SIMPLECTL_FORCE_HTTPS", "0") == "1"
SECURE_SSL_REDIRECT = FORCE_HTTPS
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31_536_000 if FORCE_HTTPS else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = FORCE_HTTPS
SECURE_HSTS_PRELOAD = FORCE_HTTPS
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"
CONTENT_SECURITY_POLICY = build_content_security_policy()
ALLOW_USER_SIGNUP = allow_user_signup()
SHOW_DASHBOARD = True
LOG_LEVEL = get_log_level()


INSTALLED_APPS = [
    "simplectl_server.apps.SimplectlServerConfig",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "simplectl_server.middleware.content_security_policy.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "simplectl.urls"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "simplectl_server.context_processors.feature_flags",
            ],
        },
    },
]

WSGI_APPLICATION = "simplectl.wsgi.application"

DATABASES = {"default": build_database_config(BASE_DIR)}
SQLITE_PRAGMAS = build_sqlite_pragma_settings()

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {
            "min_length": 12,
        },
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "America/New_York"
DATETIME_FORMAT = "Y-m-d H:i:s"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
LOGIN_REDIRECT_URL = "/home" if SHOW_DASHBOARD else "/"

EMAIL_SETTINGS = build_email_settings()
EMAIL_BACKEND = EMAIL_SETTINGS["BACKEND"]
EMAIL_HOST = EMAIL_SETTINGS["HOST"]
EMAIL_PORT = EMAIL_SETTINGS["PORT"]
EMAIL_HOST_USER = EMAIL_SETTINGS["USER"]
EMAIL_HOST_PASSWORD = EMAIL_SETTINGS["PASSWORD"]
EMAIL_USE_TLS = EMAIL_SETTINGS["USE_TLS"]
EMAIL_USE_SSL = EMAIL_SETTINGS["USE_SSL"]
EMAIL_TIMEOUT = EMAIL_SETTINGS["TIMEOUT"]
DEFAULT_FROM_EMAIL = EMAIL_SETTINGS["DEFAULT_FROM_EMAIL"]
SERVER_EMAIL = DEFAULT_FROM_EMAIL

SITE_ID = 1

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

if os.getenv("SIMPLECTL_DISABLE_MIGRATIONS") == "1":
    MIGRATION_MODULES = {"simplectl_server": None}
