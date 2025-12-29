# Path: deploy/gunicorn/gunicorn.conf.py
# Description: Mirror the legacy systemd gunicorn settings for container launches.
# ruff: noqa: N999
"""Gunicorn configuration for the Simplectl server containers."""


# Gunicorn reads canonical lowercase module-level settings.

from __future__ import annotations

import multiprocessing
import os
from pathlib import Path

BASE_RUN_DIR = Path("/run/gunicorn")
BASE_RUN_DIR.mkdir(parents=True, exist_ok=True)

bind = "unix:/run/gunicorn/gunicorn.sock"
workers = int(
    os.getenv("SIMPLECTL_GUNICORN_WORKERS", multiprocessing.cpu_count() // 2 or 1),
)
worker_class = "sync"
worker_tmp_dir = "/dev/shm"
accesslog = "-"
errorlog = "-"
graceful_timeout = 30
timeout = 120
max_requests = 1000
max_requests_jitter = 50

# Align with the original systemd unit intent.
raw_env = [
    "PYTHONUNBUFFERED=1",
]
