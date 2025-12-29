# Path: simplectl/tests_legacy/test_ssherlock_server_views_shared.py
# Description: Expose shared constants for server view tests.
"""Shared constants for Simplectl server view tests."""

import os

SIMPLECTL_SERVER_DOMAIN = "localhost:8000"
SIMPLECTL_SERVER_PROTOCOL = "http"
SIMPLECTL_SERVER_RUNNER_TOKEN = "runner-test-token"

os.environ.setdefault("SIMPLECTL_SERVER_RUNNER_TOKEN", SIMPLECTL_SERVER_RUNNER_TOKEN)
