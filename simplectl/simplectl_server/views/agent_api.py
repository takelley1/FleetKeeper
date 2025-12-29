# Path: simplectl/simplectl_server/views/agent_api.py
# Description: Provide REST-style API endpoints for Simplectl agents.
"""Agent-facing APIs for enrollment, metrics, and job execution."""

from __future__ import annotations

import json
from typing import Any

from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from simplectl_server.models import EnrollmentToken, Host, Job
from simplectl_server.services import enrollment_tokens, job_queue, metrics_ingest
from simplectl_server.utils import sign_job_spec


class InvalidPayloadError(ValueError):
    """Raised when incoming payloads are invalid."""

    def __init__(self) -> None:
        """Initialize the exception with a default message."""
        super().__init__("Invalid JSON payload.")


def _parse_json(request: HttpRequest) -> dict[str, Any]:
    """Parse JSON payloads from incoming requests.

    Raises:
        InvalidPayloadError: When the JSON payload is missing or invalid.

    """
    raw_body = request.body or b"{}"
    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise InvalidPayloadError from exc
    if not isinstance(payload, dict):
        raise InvalidPayloadError
    return payload


def _extract_token(request: HttpRequest, payload: dict[str, Any] | None) -> str | None:
    """Extract the identity token from headers or payloads."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1].strip()
    if payload:
        return payload.get("token")
    return None


def _authenticate_agent(
    request: HttpRequest, payload: dict[str, Any] | None
) -> EnrollmentToken | None:
    """Authenticate the agent and return its enrollment token."""
    token = _extract_token(request, payload)
    if not token:
        return None
    return enrollment_tokens.authenticate_enrollment_token(token)


def _extract_hostname(
    request: HttpRequest, payload: dict[str, Any] | None
) -> str | None:
    """Extract the hostname from payloads or query parameters."""
    if payload:
        hostname = payload.get("hostname")
        if isinstance(hostname, str) and hostname.strip():
            return hostname.strip()
    hostname = request.GET.get("hostname", "")
    if hostname.strip():
        return hostname.strip()
    return None


def _resolve_host(
    request: HttpRequest, payload: dict[str, Any] | None
) -> tuple[Host | None, EnrollmentToken | None, JsonResponse | None]:
    """Resolve the host and enrollment token or return an error response."""
    token_record = _authenticate_agent(request, payload)
    if token_record is None:
        return None, None, _unauthorized_response()
    hostname = _extract_hostname(request, payload)
    if hostname is None:
        return (
            None,
            token_record,
            JsonResponse({"message": "Hostname is required."}, status=400),
        )
    host = Host.objects.filter(hostname=hostname).first()
    if host is None or host.user_id != token_record.user_id:
        return (
            None,
            token_record,
            JsonResponse({"message": "Host not found."}, status=404),
        )
    return host, token_record, None


def _unauthorized_response() -> JsonResponse:
    """Return a consistent unauthorized response."""
    return JsonResponse({"message": "Unauthorized."}, status=401)


@require_http_methods(["POST"])
@csrf_exempt
def register_agent(request: HttpRequest) -> JsonResponse:
    """Register an agent and update host metadata."""
    try:
        payload = _parse_json(request)
    except InvalidPayloadError:
        return JsonResponse({"message": "Invalid JSON payload."}, status=400)
    token_record = _authenticate_agent(request, payload)
    if token_record is None:
        return _unauthorized_response()
    hostname = payload.get("hostname")
    if not isinstance(hostname, str) or not hostname.strip():
        return JsonResponse({"message": "Hostname is required."}, status=400)
    hostname = hostname.strip()
    host, created = Host.objects.get_or_create(
        hostname=hostname,
        defaults={"user": token_record.user},
    )
    if not created and host.user_id != token_record.user_id:
        return JsonResponse({"message": "Hostname already enrolled."}, status=409)
    host.environment = payload.get("environment", host.environment)
    host.agent_version = payload.get("agent_version", host.agent_version)
    host.last_seen = timezone.now()
    host.status = Host.Status.ONLINE
    host.save(
        update_fields=[
            "environment",
            "agent_version",
            "last_seen",
            "status",
            "updated_at",
        ],
    )
    return JsonResponse({"host_id": host.hostname}, status=200)


@require_http_methods(["POST"])
@csrf_exempt
def heartbeat(request: HttpRequest) -> JsonResponse:
    """Record a heartbeat from an agent."""
    try:
        payload = _parse_json(request)
    except InvalidPayloadError:
        payload = {}
    host, _token_record, error_response = _resolve_host(request, payload)
    if error_response is not None:
        return error_response
    status_value = payload.get("status")
    if status_value in Host.Status.values:
        host.status = status_value
    host.last_seen = timezone.now()
    host.save(update_fields=["status", "last_seen", "updated_at"])
    return JsonResponse({"message": "Heartbeat recorded."}, status=200)


@require_http_methods(["POST"])
@csrf_exempt
def ingest_metrics(request: HttpRequest) -> JsonResponse:
    """Persist metrics and update host health."""
    try:
        payload = _parse_json(request)
    except InvalidPayloadError:
        return JsonResponse({"message": "Invalid JSON payload."}, status=400)
    host, _token_record, error_response = _resolve_host(request, payload)
    if error_response is not None:
        return error_response
    metric = metrics_ingest.record_metrics(host, payload)
    return JsonResponse({"metric_id": str(metric.id)}, status=200)


@require_http_methods(["GET"])
@csrf_exempt
def poll_job(request: HttpRequest) -> JsonResponse:
    """Provide the next job for the authenticated host."""
    host, token_record, error_response = _resolve_host(request, None)
    if error_response is not None:
        return error_response
    claimed = job_queue.claim_next_job(host)
    if claimed is None:
        return JsonResponse({"message": "No pending jobs."}, status=200)
    job, execution = claimed
    payload = {
        "id": str(job.id),
        "type": job.job_type,
        "spec": job.spec,
        "execution_id": str(execution.id),
    }
    payload["signature"] = sign_job_spec(payload, token_record.token_hash)
    return JsonResponse(payload, status=200)


@require_http_methods(["POST"])
@csrf_exempt
def ack_job(request: HttpRequest, job_id: str) -> JsonResponse:
    """Acknowledge receipt of a job."""
    try:
        payload = _parse_json(request)
    except InvalidPayloadError:
        payload = {}
    host, _token_record, error_response = _resolve_host(request, payload)
    if error_response is not None:
        return error_response
    Job.objects.filter(id=job_id, host=host).update(status=Job.Status.RUNNING)
    return JsonResponse({"message": "Acknowledged."}, status=200)


@require_http_methods(["POST"])
@csrf_exempt
def append_job_log(request: HttpRequest, job_id: str) -> JsonResponse:
    """Append log output for a job execution."""
    try:
        payload = _parse_json(request)
    except InvalidPayloadError:
        return JsonResponse({"message": "Invalid JSON payload."}, status=400)
    host, _token_record, error_response = _resolve_host(request, payload)
    if error_response is not None:
        return error_response
    log_line = payload.get("log", "")
    job = Job.objects.filter(id=job_id, host=host).first()
    if job is None:
        return JsonResponse({"message": "Execution not found."}, status=404)
    job_execution = job.executions.order_by("-started_at").first()
    if job_execution is None:
        return JsonResponse({"message": "Execution not found."}, status=404)
    job_queue.append_job_log(job_execution, log_line)
    return JsonResponse({"message": "Log recorded."}, status=200)


@require_http_methods(["POST"])
@csrf_exempt
def complete_job(request: HttpRequest, job_id: str) -> JsonResponse:
    """Mark a job as completed with status and evidence."""
    try:
        payload = _parse_json(request)
    except InvalidPayloadError:
        return JsonResponse({"message": "Invalid JSON payload."}, status=400)
    host, _token_record, error_response = _resolve_host(request, payload)
    if error_response is not None:
        return error_response
    job = Job.objects.filter(id=job_id, host=host).first()
    if job is None:
        return JsonResponse({"message": "Job not found."}, status=404)
    execution = job.executions.order_by("-started_at").first()
    if execution is None:
        return JsonResponse({"message": "Execution not found."}, status=404)
    job_queue.complete_job(
        job=job,
        execution=execution,
        status=payload.get("status", Job.Status.COMPLETED),
        exit_code=payload.get("exit_code"),
        evidence=payload.get("evidence"),
        error_message=payload.get("error_message", ""),
    )
    return JsonResponse({"message": "Job completed."}, status=200)
