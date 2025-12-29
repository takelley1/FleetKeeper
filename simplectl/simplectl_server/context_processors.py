# Path: simplectl/simplectl_server/context_processors.py
# Description: Inject shared feature flags into templates.
"""Provide template-level context processors for Simplectl."""

from django.conf import settings


def feature_flags(_request):
    """Return feature flags and configuration hints for templates."""
    return {
        "show_dashboard": getattr(settings, "SHOW_DASHBOARD", True),
        "allow_user_signup": getattr(settings, "ALLOW_USER_SIGNUP", True),
    }
