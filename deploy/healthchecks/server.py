# Path: deploy/healthchecks/server.py
# Description: Provide Docker healthcheck logic for the Django server container.
"""Expose a lightweight healthcheck for the Django container."""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

DEFAULT_TIMEOUT_SECONDS = 5


class GunicornSocketMissingError(FileNotFoundError):
    """Raised when the Gunicorn socket path cannot be found."""

    def __init__(self, socket_path: str) -> None:
        """Initialize the exception with the missing socket path."""
        super().__init__(f"Gunicorn socket {socket_path} does not exist.")


def _check_unix_socket(socket_path: str) -> None:
    """Attempt to connect to the provided Unix domain socket path."""
    path = Path(socket_path)
    if not path.exists():
        raise GunicornSocketMissingError(socket_path)
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(DEFAULT_TIMEOUT_SECONDS)
        sock.connect(socket_path)
    finally:
        sock.close()


def _normalize_host(host: str) -> str:
    """Return a loopback-safe host when the bind target is wildcarded."""
    if host in {"", "0.0.0.0", "::"}:
        return "127.0.0.1"
    return host


def _check_tcp_socket(bind_target: str) -> None:
    """Attempt to connect to the provided TCP host:port pair."""
    host, separator, port_value = bind_target.rpartition(":")
    if not separator:
        host = "127.0.0.1"
        port_value = bind_target
    host = _normalize_host(host)
    port = int(port_value)
    with socket.create_connection((host, port), timeout=DEFAULT_TIMEOUT_SECONDS):
        return


def _resolve_bind_target() -> str:
    """Return the Gunicorn bind target, falling back to the HTTP port."""
    bind_target = os.getenv("SIMPLECTL_GUNICORN_BIND")
    if bind_target:
        return bind_target
    port = os.getenv("SIMPLECTL_SERVER_PORT", "8000")
    return f"127.0.0.1:{port}"


def main() -> int:
    """Run the healthcheck."""
    bind_target = _resolve_bind_target()
    try:
        if bind_target.startswith("unix:"):
            _check_unix_socket(bind_target.split(":", 1)[1])
        else:
            _check_tcp_socket(bind_target)
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"Healthcheck failed: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
