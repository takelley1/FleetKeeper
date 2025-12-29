# Path: simplectl/tests_legacy/factories.py
# Description: Provide reusable factory helpers for constructing Django test data.
"""Factory helpers to centralize creation of common Django model instances in tests."""

from __future__ import annotations

import itertools
import random
from collections.abc import Iterable

from django.contrib.auth import get_user_model
from django.utils import timezone
from simplectl_server import models
from simplectl_server import utils as server_utils

_COUNTER = itertools.count(start=1)


def _next_suffix() -> str:
    """Return the next unique suffix for generated names."""
    return str(next(_COUNTER))


def create_user(
    *,
    username: str | None = None,
    email: str | None = None,
    password: str = "password123",
    is_staff: bool = False,
    is_superuser: bool = False,
):
    """Create and return a Django user for tests."""
    suffix = _next_suffix()
    resolved_username = username or f"user{suffix}"
    resolved_email = email or f"{resolved_username}@example.com"
    user_model = get_user_model()
    user = user_model.objects.create_user(
        username=resolved_username,
        email=resolved_email,
        password=password,
        is_staff=is_staff,
        is_superuser=is_superuser,
    )
    create_onboarding_profile(user=user, email_verified_at=timezone.now())
    return user


def create_bastion_host(
    *,
    user=None,
    hostname: str | None = None,
    port: int | None = None,
    description: str | None = None,
):
    """Create and return a bastion host instance."""
    resolved_user = user or create_user()
    suffix = _next_suffix()
    resolved_hostname = hostname or f"bastion{suffix}.example.com"
    resolved_port = port or random.randint(1025, 65535)
    return models.BastionHost.objects.create(
        user=resolved_user,
        hostname=resolved_hostname,
        port=resolved_port,
        description=description or "Auto-generated bastion host.",
    )


def create_credential(
    *,
    user=None,
    credential_name: str | None = None,
    credential_type: str | None = None,
    username: str | None = None,
    password: str = "supersecret",
    sudo_password: str | None = None,
    private_key: str | None = None,
    description: str | None = None,
):
    """Create and return a credential instance."""
    resolved_user = user or create_user()
    suffix = _next_suffix()
    resolved_credential_name = credential_name or f"credential{suffix}"
    resolved_username = username or resolved_credential_name
    resolved_type = credential_type or models.Credential.CREDENTIAL_TYPE_PASSWORD
    return models.Credential.objects.create(
        user=resolved_user,
        credential_name=resolved_credential_name,
        credential_type=resolved_type,
        username=resolved_username,
        password=(
            password
            if resolved_type == models.Credential.CREDENTIAL_TYPE_PASSWORD
            else ""
        ),
        sudo_password=sudo_password or "",
        private_key=(
            private_key
            if resolved_type == models.Credential.CREDENTIAL_TYPE_KEY
            else ""
        ),
        description=description or "Auto-generated credential.",
    )


def create_llm_api(
    *,
    user=None,
    base_url: str | None = None,
    api_key: str | None = None,
    provider: str | None = None,
    **extra_fields,
):
    """Create and return an LLM API configuration."""
    resolved_user = user or create_user()
    suffix = _next_suffix()
    resolved_base_url = base_url or f"https://llm{suffix}.example.com"
    resolved_api_key = api_key or f"api-key-{suffix}"
    return models.LlmApi.objects.create(
        user=resolved_user,
        base_url=resolved_base_url,
        api_key=resolved_api_key,
        provider=provider or "openai",
        description=extra_fields.pop("description", "Auto-generated LLM API."),
        **extra_fields,
    )


def create_target_host(
    *,
    user=None,
    hostname: str | None = None,
    port: int | None = None,
    description: str | None = None,
):
    """Create and return a target host instance."""
    resolved_user = user or create_user()
    suffix = _next_suffix()
    resolved_hostname = hostname or f"target{suffix}.example.com"
    resolved_port = port or random.randint(1025, 65535)
    return models.TargetHost.objects.create(
        user=resolved_user,
        hostname=resolved_hostname,
        port=resolved_port,
        description=description or "Auto-generated target host.",
    )


def create_target_host_group(
    *,
    user=None,
    name: str | None = None,
    description: str | None = None,
    target_hosts: Iterable | None = None,
):
    """Create and return a target host group instance."""
    resolved_user = user or create_user()
    suffix = _next_suffix()
    resolved_name = name or f"Group {suffix}"
    group = models.TargetHostGroup.objects.create(
        user=resolved_user,
        name=resolved_name,
        description=description or "Auto-generated target host group.",
    )
    members = (
        list(target_hosts)
        if target_hosts is not None
        else [create_target_host(user=resolved_user)]
    )
    group.target_hosts.add(*members)
    return group


def create_security_profile(
    *,
    user=None,
    name: str | None = None,
    rules: str | None = None,
    description: str | None = None,
):
    """Create and return a security profile instance."""
    resolved_user = user or create_user()
    suffix = _next_suffix()
    resolved_name = name or f"Profile {suffix}"
    return models.SecurityProfile.objects.create(
        user=resolved_user,
        name=resolved_name,
        rules=rules or "Allow safe commands only.",
        description=description or "Auto-generated profile for testing.",
    )


def create_job_schedule(
    *,
    user=None,
    template=None,
    name: str | None = None,
    expression: str = "0 * * * *",
    schedule_type: str | None = None,
    timezone_name: str = "UTC",
    enabled: bool = True,
):
    """Create and return a job schedule instance."""
    resolved_user = user or create_user()
    resolved_template = template or create_job_template(user=resolved_user)
    suffix = _next_suffix()
    schedule_name = name or f"Schedule {suffix}"
    return models.JobSchedule.objects.create(
        user=resolved_user,
        template=resolved_template,
        name=schedule_name,
        schedule_type=schedule_type or models.JobSchedule.ScheduleType.CRON,
        expression=expression,
        timezone=timezone_name,
        enabled=enabled,
        next_trigger_at=timezone.now(),
    )


def create_job(
    *,
    user=None,
    llm_api=None,
    bastion_host=None,
    credentials_for_bastion_host=None,
    credentials_for_target_host=None,
    target_hosts: Iterable | None = None,
    instructions: str | None = None,
    status: str = "Pending",
    security_profile=None,
    job_template=None,
    **extra_fields,
):
    """Create and return a job with related objects."""
    resolved_user = user or create_user()
    resolved_llm_api = llm_api or create_llm_api(user=resolved_user)
    resolved_bastion = bastion_host or create_bastion_host(user=resolved_user)
    resolved_credential = credentials_for_bastion_host or create_credential(
        user=resolved_user,
    )
    resolved_target_credential = credentials_for_target_host or resolved_credential
    job = models.Job.objects.create(
        user=resolved_user,
        llm_api=resolved_llm_api,
        bastion_host=resolved_bastion,
        credentials_for_bastion_host=resolved_credential,
        credentials_for_target_host=resolved_target_credential,
        instructions=instructions or "Execute diagnostics on target host.",
        status=status,
        security_profile=security_profile,
        job_template=job_template,
        **extra_fields,
    )
    hosts = (
        list(target_hosts)
        if target_hosts is not None
        else [create_target_host(user=resolved_user)]
    )
    job.target_host.add(*hosts)
    return job


def create_job_template(
    *,
    user=None,
    name: str | None = None,
    description: str | None = None,
    llm_api=None,
    bastion_host=None,
    credentials_for_bastion_host=None,
    credentials_for_target_host=None,
    target_hosts: Iterable | None = None,
    instructions: str | None = None,
    include_bastion_host: bool = False,
    max_steps: int | None = None,
    security_profile=None,
):
    """Create and return a job template instance."""
    resolved_user = user or create_user()
    suffix = _next_suffix()
    resolved_name = name or f"Template {suffix}"
    resolved_llm_api = llm_api or create_llm_api(user=resolved_user)
    resolved_target_credential = credentials_for_target_host or create_credential(
        user=resolved_user,
    )
    template = models.JobTemplate.objects.create(
        user=resolved_user,
        name=resolved_name,
        description=description or "Auto-generated job template.",
        llm_api=resolved_llm_api,
        bastion_host=bastion_host,
        credentials_for_bastion_host=credentials_for_bastion_host,
        credentials_for_target_host=resolved_target_credential,
        instructions=instructions or "Execute templated diagnostics.",
        include_bastion_host=include_bastion_host,
        max_steps=max_steps or models.Job.DEFAULT_MAX_STEPS,
        security_profile=security_profile,
    )
    hosts = (
        list(target_hosts)
        if target_hosts is not None
        else [create_target_host(user=resolved_user)]
    )
    template.target_host.add(*hosts)
    return template


def create_onboarding_profile(
    *,
    user=None,
    email_verified_at=None,
    email_verification_token: str = "",
    email_verification_sent_at=None,
):
    """Create or update the onboarding profile for a user."""
    resolved_user = user or create_user()
    profile, _ = models.UserOnboardingProfile.objects.get_or_create(user=resolved_user)
    profile.email_verified_at = email_verified_at
    profile.email_verification_token = email_verification_token
    profile.email_verification_sent_at = email_verification_sent_at
    profile.save()
    return profile


def create_mfa_profile(
    *,
    user=None,
    secret: str | None = None,
    is_enabled: bool = True,
    backup_codes: list[str] | None = None,
):
    """Create and return an MFA profile for a user."""
    resolved_user = user or create_user()
    resolved_secret = secret or server_utils.generate_mfa_secret()
    profile, _ = models.UserMfaProfile.objects.get_or_create(user=resolved_user)
    profile.secret = resolved_secret
    profile.is_enabled = is_enabled
    profile.backup_codes = backup_codes or []
    profile.save()
    return profile


def build_job_form_payload(
    *,
    llm_api_id,
    target_host_ids,
    target_credential_id,
    instructions: str,
    bastion_host_id: str | None = None,
    bastion_credential_id: str | None = None,
    include_bastion_host: bool = False,
    max_steps: int | None = None,
) -> dict:
    """Construct POST data for job creation form submissions."""
    payload = {
        "llm_api": llm_api_id,
        "bastion_host": bastion_host_id or "",
        "credentials_for_bastion_host": bastion_credential_id or "",
        "target_host": list(target_host_ids),
        "credentials_for_target_host": target_credential_id,
        "instructions": instructions,
    }
    if include_bastion_host:
        payload["include_bastion_host"] = "on"
    if max_steps is not None:
        payload["max_steps"] = max_steps
    return payload
