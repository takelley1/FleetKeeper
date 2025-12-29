# Path: simplectl/tests_legacy/__init__.py
# Description: Configure shared Simplectl test behaviors and defaults.
"""Test package for the Simplectl Django project."""

import logging
import os

_REQUEST_LOGGER = logging.getLogger("django.request")
_REQUEST_LOGGER.setLevel(logging.ERROR)
_REQUEST_LOGGER.propagate = False

os.environ.setdefault("SIMPLECTL_SERVER_RUNNER_TOKEN", "runner-test-token")
