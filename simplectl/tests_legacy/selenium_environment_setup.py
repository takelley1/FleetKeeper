# Path: simplectl/tests_legacy/selenium_environment_setup.py
# Description: Bootstrap Django settings and sys.path for Selenium-oriented tests.
"""Utility helpers to prepare the Django environment for Selenium tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import django
from django.apps import apps


def configure_selenium_environment() -> None:
    """Ensure Django settings and import paths are ready for Selenium tests."""
    project_root = Path(__file__).resolve().parents[1]
    project_path = str(project_root)
    if project_path not in sys.path:
        sys.path.insert(0, project_path)

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "simplectl.settings")
    if not apps.ready:
        django.setup()


configure_selenium_environment()
