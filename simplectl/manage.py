#!/usr/bin/env python
# Path: simplectl/manage.py
# Description: Provide the Django CLI entry point for Simplectl administrative tasks.
"""Django's command-line utility for administrative tasks."""

import os
import sys


class DjangoImportError(ImportError):
    """Raised when Django cannot be imported for management commands."""

    def __init__(self) -> None:
        """Initialize the exception with the standard Django import guidance."""
        super().__init__(
            (
                "Couldn't import Django. Are you sure it's installed and available on"
                " your PYTHONPATH environment variable? Did you forget to activate a"
                " virtual environment?"
            ),
        )


def main():
    """Run administrative tasks."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "simplectl.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise DjangoImportError from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
