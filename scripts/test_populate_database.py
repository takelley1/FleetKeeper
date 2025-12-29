# Path: scripts/test_populate_database.py
# Description: Populate the development database with sample Simplectl objects for testing.
"""Populate the current working database with sample Simplectl objects."""

from __future__ import annotations

import os
import random as rand
import sys

import django
from django.contrib.auth import get_user_model
from django.utils import timezone

sys.path.insert(1, "./simplectl")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "simplectl.settings")
django.setup()

from simplectl_server.models import AuditLogEntry, Host, HostGroup, Job, JobExecution
from simplectl_server.services import enrollment_tokens, metrics_ingest


def create_hosts(user, count: int) -> list[Host]:
    """Create a set of sample hosts.

    Args:
        user: The owning user.
        count (int): Number of hosts to create.

    Returns:
        list[Host]: The created hosts.

    """
    hosts = []
    for index in range(1, count + 1):
        host = Host.objects.create(
            user=user,
            hostname=f"web-{index}.example.com",
            environment="staging",
            status=Host.Status.ONLINE,
            last_seen=timezone.now(),
            agent_version="0.1.0",
        )
        hosts.append(host)
    return hosts


def create_enrollment_token(user) -> None:
    """Create an enrollment token for the user.

    Args:
        user: The owning user.

    """
    plaintext, token_record = enrollment_tokens.create_enrollment_token(user=user)
    print(
        f"Created enrollment token for user {user.username} "
        f"({token_record.token_prefix}...) -> {plaintext}"
    )


def create_jobs(user, host: Host) -> None:
    """Create a sample job and execution record.

    Args:
        user: The owning user.
        host (Host): Host to attach the job to.

    """
    job = Job.objects.create(
        user=user,
        host=host,
        job_type=Job.JobType.RUN_COMMAND,
        spec={"command": "uname -a"},
        status=Job.Status.COMPLETED,
        started_at=timezone.now(),
        completed_at=timezone.now(),
    )
    JobExecution.objects.create(
        job=job,
        exit_code=0,
        logs="Executed uname -a successfully.",
        evidence={"stdout": "Linux example"},
    )


def create_metrics(host: Host) -> None:
    """Create a sample metrics snapshot.

    Args:
        host (Host): Host to attach metrics to.

    """
    metrics_ingest.record_metrics(
        host,
        {
            "cpu_percent": rand.uniform(5.0, 35.0),
            "memory_percent": rand.uniform(20.0, 80.0),
            "disk_percent": rand.uniform(10.0, 60.0),
            "load_1": rand.uniform(0.1, 1.5),
            "process_health": {"nginx": True},
            "service_status": {"sshd": True},
            "agent_version": host.agent_version,
            "last_update_at": timezone.now().isoformat(),
            "packages_pending_updates": rand.randint(0, 12),
            "os_version": "Ubuntu 24.04",
            "cpu_cores": 4,
            "total_memory_bytes": 17179869184,
            "disk_total_bytes": 107374182400,
            "disk_used_bytes": 53687091200,
            "disk_read_bytes": 4096,
            "disk_write_bytes": 8192,
            "package_versions": {"curl": "7.88.1", "openssl": "3.0.2"},
        },
    )


def populate_database() -> None:
    """Create sample users, hosts, metrics, and jobs for manual testing."""
    user = get_user_model().objects.create_user(
        username="demo",
        email="demo@example.com",
        password="password",
    )
    print("Created demo user")

    hosts = create_hosts(user, 3)
    create_enrollment_token(user)

    group = HostGroup.objects.create(
        user=user,
        name="Web tier",
        description="Sample web servers",
    )
    group.hosts.set(hosts)

    create_jobs(user, hosts[0])
    for host in hosts:
        create_metrics(host)

    AuditLogEntry.objects.create(
        user=user,
        action="seeded_data",
        target_type="system",
        target_identifier="bootstrap",
        metadata={"hosts": len(hosts)},
    )

    print("Database population complete")


if __name__ == "__main__":
    populate_database()
