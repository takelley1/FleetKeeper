# Path: simplectl/simplectl_server/utils.py
# Description: Provide reusable helpers for Simplectl server operations.
"""Shared helpers for Simplectl request handling and formatting."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from typing import Any

from simplectl_server import constants
from simplectl_server.forms import HostForm, HostGroupForm
from simplectl_server.models import Host, HostGroup


class InvalidJobSignatureError(ValueError):
    """Raised when a job signature cannot be verified."""

    def __init__(self) -> None:
        """Initialize the exception with a default message."""
        super().__init__("Invalid job signature.")


def hash_token(token: str) -> str:
    """Hash the enrollment token for storage and job signing.

    Args:
        token (str): Plaintext enrollment token.

    Returns:
        str: Hex-encoded token hash.

    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_token(token: str, token_hash: str) -> bool:
    """Return True when the provided token matches the stored hash."""
    return hmac.compare_digest(hash_token(token), token_hash)


def generate_enrollment_token() -> tuple[str, str, str]:
    """Generate a new enrollment token and its hashed metadata.

    Returns:
        tuple[str, str, str]: (plaintext token, token hash, token prefix)

    """
    plaintext = secrets.token_urlsafe(constants.ENROLLMENT_TOKEN_BYTES)
    token_hash = hash_token(plaintext)
    prefix = plaintext[: constants.ENROLLMENT_TOKEN_PREFIX_LENGTH]
    return plaintext, token_hash, prefix


def sign_job_spec(payload: dict[str, Any], secret: str) -> str:
    """Sign a job payload using an HMAC signature.

    Args:
        payload (dict[str, Any]): Job specification to sign.
        secret (str): HMAC secret to use.

    Returns:
        str: Hex-encoded signature.

    """
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
        "utf-8",
    )
    return hmac.new(secret.encode("utf-8"), encoded, hashlib.sha256).hexdigest()


def verify_job_signature(payload: dict[str, Any], signature: str, secret: str) -> bool:
    """Return True when a job payload signature matches.

    Args:
        payload (dict[str, Any]): Job specification to verify.
        signature (str): Hex-encoded signature provided by the server.
        secret (str): Expected HMAC secret.

    Returns:
        bool: True when the signature is valid.

    """
    expected = sign_job_spec(payload, secret)
    return hmac.compare_digest(expected, signature)


def get_object_pretty_name(model_type: str) -> str:
    """Convert a model type string to a display name."""
    return model_type.replace("_", " ").title()


MODEL_FORM_CONFIG: dict[str, tuple[type, type]] = {
    "host": (Host, HostForm),
    "host_group": (HostGroup, HostGroupForm),
}

OBJECT_TABLE_CONFIG: dict[str, dict[str, Any]] = {
    "host": {
        "model": Host,
        "object_name": "Host",
        "column_headers": [
            "Updated",
            "Hostname",
            "Status",
            "OS",
            "Cores",
            "RAM",
            "Disk %",
            "CPU %",
            "Memory %",
            "Updates",
        ],
        "object_fields": [
            "updated_at",
            "hostname",
            "status",
            "os_version_label",
            "cpu_cores_label",
            "total_memory_label",
            "disk_percent_label",
            "cpu_percent_label",
            "memory_percent_label",
            "packages_pending_updates_label",
        ],
        "detail_url_name": "view_host",
    },
    "host_group": {
        "model": HostGroup,
        "object_name": "Host Group",
        "column_headers": ["Created", "Name", "Description", "Hosts"],
        "object_fields": ["created_at", "name", "description", "host_count"],
    },
}


def get_model_form_config(model_type: str) -> tuple[type, type]:
    """Return the model and form class mapped to the model type."""
    return MODEL_FORM_CONFIG[model_type]


def get_object_table_config(model_type: str) -> dict[str, Any]:
    """Return the table configuration for the requested model type."""
    return OBJECT_TABLE_CONFIG[model_type]
