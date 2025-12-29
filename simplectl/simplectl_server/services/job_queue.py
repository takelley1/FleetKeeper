# Path: simplectl/simplectl_server/services/job_queue.py
# Description: Manage job dispatch and execution lifecycle transitions.
"""Job queue and execution lifecycle helpers for Simplectl."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from simplectl_server import constants
from simplectl_server.models import Host, Job, JobExecution
from simplectl_server.services import audit_log


def claim_next_job(host: Host) -> tuple[Job, JobExecution] | None:
    """Claim the next pending job for a host.

    Args:
        host (Host): Host requesting work.

    Returns:
        tuple[Job, JobExecution] | None: Claimed job and execution, if any.

    """
    with transaction.atomic():
        job = (
            Job.objects.select_for_update()
            .filter(host=host, status=Job.Status.PENDING)
            .order_by("created_at")
            .first()
        )
        if job is None:
            return None
        job.status = Job.Status.RUNNING
        job.started_at = timezone.now()
        job.save(update_fields=["status", "started_at", "updated_at"])
        execution = JobExecution.objects.create(job=job)
    audit_log.log_event(
        user=host.user,
        action="job_claimed",
        target=job,
        metadata={"host": str(host)},
    )
    return job, execution


def append_job_log(execution: JobExecution, log_line: str) -> None:
    """Append a log line to the execution log.

    Args:
        execution (JobExecution): Execution to update.
        log_line (str): Log entry to append.

    """
    if not log_line:
        return
    combined = f"{execution.logs}{log_line}\n" if execution.logs else f"{log_line}\n"
    if len(combined.encode("utf-8")) > constants.JOB_LOG_MAX_BYTES:
        encoded = combined.encode("utf-8")
        combined = encoded[-constants.JOB_LOG_MAX_BYTES :].decode("utf-8", "ignore")
    execution.logs = combined
    execution.save(update_fields=["logs"])


def complete_job(
    *,
    job: Job,
    execution: JobExecution,
    status: str,
    exit_code: int | None,
    evidence: dict | None,
    error_message: str = "",
) -> None:
    """Finalize a job and its latest execution.

    Args:
        job (Job): Job being updated.
        execution (JobExecution): Related execution record.
        status (str): Final status for the job.
        exit_code (int | None): Exit code from the agent.
        evidence (dict | None): Evidence payload.
        error_message (str): Optional error message.

    """
    job.status = status
    job.completed_at = timezone.now()
    job.error_message = error_message
    job.save(update_fields=["status", "completed_at", "error_message", "updated_at"])
    execution.finished_at = job.completed_at
    execution.exit_code = exit_code
    execution.evidence = evidence or {}
    execution.save(update_fields=["finished_at", "exit_code", "evidence"])
    audit_log.log_event(
        user=job.user,
        action="job_completed",
        target=job,
        metadata={"status": status},
    )
