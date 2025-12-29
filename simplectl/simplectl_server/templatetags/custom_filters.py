# Path: simplectl/simplectl_server/templatetags/custom_filters.py
# Description: Provide custom Django template filters used across Simplectl views.
"""Defines custom filters for templates."""

import datetime

from django import template

register = template.Library()


@register.filter
def get_attr(obj, attr_name):
    """Retrieve an attribute from an object by name."""
    return getattr(obj, attr_name, None)


def _parse_total_seconds(duration_obj):
    """Convert a duration value into whole seconds or return None when invalid."""
    if isinstance(duration_obj, datetime.timedelta):
        return int(duration_obj.total_seconds())
    if isinstance(duration_obj, (int, float)):
        return int(duration_obj)
    try:
        return int(str(duration_obj))
    except (ValueError, TypeError):
        return None


def _render_duration_unit(value: int, unit: str) -> str:
    """Render a duration component with proper pluralization."""
    suffix = "" if value == 1 else "s"
    return f"{value} {unit}{suffix}"


def _split_duration_parts(total_seconds: int) -> list[str]:
    """Break a total second count into human-readable segments."""
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts = []
    if hours:
        parts.append(_render_duration_unit(hours, "hour"))
    if minutes:
        parts.append(_render_duration_unit(minutes, "minute"))
    if seconds or not parts:
        parts.append(_render_duration_unit(seconds, "second"))
    return parts


@register.filter
def format_duration(duration_obj):
    """Format a duration object into a human-readable string.

    Args:
        duration_obj (datetime.timedelta or int or float or str): The duration to format.
            Can be a timedelta object, an integer/float representing seconds,
            or a string that can be converted to an integer.

    Returns:
        str: A human-readable string representation of the duration
             (e.g., "1 hour 30 minutes 15 seconds"). Returns an empty string if duration_obj is
             None, or "Invalid Duration" if it cannot be parsed.

    """
    if duration_obj is None:
        return ""

    total_seconds = _parse_total_seconds(duration_obj)
    if total_seconds is None:
        return "Invalid Duration"

    parts = _split_duration_parts(total_seconds)
    return " ".join(parts)


@register.filter
def startswith(value, prefix):
    """Return True when the given string starts with the provided prefix."""
    if value is None or prefix is None:
        return False
    return str(value).startswith(str(prefix))
