# Path: simplectl/simplectl_server/services/enrollment_tokens.py
# Description: Handle enrollment token issuance and verification.
"""Token issuance and validation helpers for Simplectl enrollment."""

from __future__ import annotations

from django.contrib.auth.models import User
from django.db import transaction

from simplectl_server import constants
from simplectl_server.models import EnrollmentToken
from simplectl_server.services import audit_log
from simplectl_server.utils import generate_enrollment_token, verify_token


def create_enrollment_token(*, user: User) -> tuple[str, EnrollmentToken]:
    """Create or rotate an enrollment token for the provided user.

    Args:
        user (User): User that will use the token.

    Returns:
        tuple[str, EnrollmentToken]: Plaintext token and saved token record.

    """
    plaintext, token_hash, prefix = generate_enrollment_token()
    token, _ = EnrollmentToken.objects.update_or_create(
        user=user,
        defaults={
            "token_value": plaintext,
            "token_hash": token_hash,
            "token_prefix": prefix,
            "last_used_at": None,
        },
    )
    audit_log.log_event(
        user=user,
        action="enrollment_token_created",
        target=token,
        metadata={"user": user.username},
    )
    return plaintext, token


def get_or_create_enrollment_token(*, user: User) -> EnrollmentToken:
    """Return a token record for the user, creating one when needed.

    Args:
        user (User): User that will use the token.

    Returns:
        EnrollmentToken: The existing or newly created token record.

    """
    token = EnrollmentToken.objects.filter(user=user).first()
    if token is None or not token.token_value:
        _plaintext, token = create_enrollment_token(user=user)
    return token


def authenticate_enrollment_token(token: str) -> EnrollmentToken | None:
    """Return the matching enrollment token record for a plaintext token.

    Args:
        token (str): Plaintext token provided by the agent.

    Returns:
        EnrollmentToken | None: Matching token record, if any.

    """
    prefix = token[: constants.ENROLLMENT_TOKEN_PREFIX_LENGTH]
    candidates = EnrollmentToken.objects.filter(
        token_prefix=prefix,
    )
    for candidate in candidates:
        if verify_token(token, candidate.token_hash):
            with transaction.atomic():
                candidate.mark_used()
            return candidate
    return None
