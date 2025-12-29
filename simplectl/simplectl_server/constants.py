# Path: simplectl/simplectl_server/constants.py
# Description: Provide shared constant definitions for the Simplectl server app.
"""Shared constants consumed across Simplectl server modules."""

ENROLLMENT_TOKEN_PREFIX_LENGTH: int = 6
"""Number of characters displayed from an enrollment token."""

ENROLLMENT_TOKEN_BYTES: int = 32
"""Number of random bytes used when generating enrollment tokens."""

JOB_LOG_MAX_BYTES: int = 32_768
"""Maximum number of bytes retained per job execution log."""
