# Path: simplectl/tests/test_views.py
# Description: Validate Simplectl view responses and flows.
"""Tests for Simplectl view handlers."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from simplectl_server.models import EnrollmentToken, Host, HostGroup, Job, Metric
from simplectl_server.services import enrollment_tokens


class ViewTests(TestCase):
    """Exercise core view behaviors for the control plane."""

    def setUp(self) -> None:
        """Create a user and log in for authenticated tests."""
        self.user = get_user_model().objects.create_user(
            username="view-admin",
            email="view@example.com",
            password="strong-password-123",
        )
        self.client.login(username="view-admin", password="strong-password-123")

    def test_landing_redirects_for_authenticated_users(self) -> None:
        """Redirect authenticated users from the landing page."""
        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/home", response.url)

    def test_landing_renders_for_guests(self) -> None:
        """Render the landing page for unauthenticated users."""
        self.client.logout()
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

    def test_home_renders_dashboard(self) -> None:
        """Render the dashboard for logged-in users."""
        response = self.client.get("/home")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Uber-simple server management")

    def test_account_renders(self) -> None:
        """Render the account profile view."""
        response = self.client.get("/account/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Account")
        self.assertContains(response, "Enrollment token")

    def test_account_renders_existing_token(self) -> None:
        """Render the account view when a token already exists."""
        _plaintext, token_record = enrollment_tokens.create_enrollment_token(
            user=self.user
        )

        response = self.client.get("/account/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, token_record.token_prefix)

    def test_rotate_enrollment_token_updates_token(self) -> None:
        """Rotate the enrollment token from the account view."""
        _plaintext, token_record = enrollment_tokens.create_enrollment_token(
            user=self.user
        )
        old_hash = token_record.token_hash

        response = self.client.post("/account/rotate-token")

        self.assertEqual(response.status_code, 302)
        token_record.refresh_from_db()
        self.assertNotEqual(token_record.token_hash, old_hash)

    def test_signup_creates_user(self) -> None:
        """Allow a new user to sign up."""
        self.client.logout()
        response = self.client.post(
            "/signup/",
            data={
                "username": "newuser",
                "email": "new@example.com",
                "password1": "strong-password-123",
                "password2": "strong-password-123",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(get_user_model().objects.filter(username="newuser").exists())
        self.assertTrue(
            EnrollmentToken.objects.filter(user__username="newuser").exists()
        )

    def test_signup_rejects_invalid_submission(self) -> None:
        """Return errors for invalid signup submissions."""
        self.client.logout()
        response = self.client.post(
            "/signup/",
            data={
                "username": "newuser",
                "email": "new@example.com",
                "password1": "strong-password-123",
                "password2": "mismatch",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The two password fields")

    def test_signup_get_renders_form(self) -> None:
        """Render the signup form for GET requests."""
        self.client.logout()
        response = self.client.get("/signup/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create your account")

    def test_object_crud_flow(self) -> None:
        """Create, edit, and delete a host group via CRUD views."""
        host = Host.objects.create(
            user=self.user,
            hostname="app-1.local",
            status=Host.Status.UNKNOWN,
        )
        create_response = self.client.post(
            "/add/host_group",
            data={
                "name": "App Group",
                "description": "Primary app servers",
                "hosts": [host.hostname],
            },
        )
        self.assertEqual(create_response.status_code, 302)
        group = HostGroup.objects.get(name="App Group")
        self.assertEqual(group.user, self.user)

        edit_response = self.client.post(
            f"/edit/host_group/{group.id}",
            data={
                "name": "App Group",
                "description": "Primary app servers",
                "hosts": [host.hostname],
            },
        )
        self.assertEqual(edit_response.status_code, 302)
        group.refresh_from_db()
        self.assertEqual(group.description, "Primary app servers")

        delete_response = self.client.post(f"/delete/host_group/{group.id}")
        self.assertEqual(delete_response.status_code, 302)
        self.assertFalse(HostGroup.objects.filter(id=group.id).exists())

    def test_object_create_invalid_shows_errors(self) -> None:
        """Return validation errors for invalid object submissions."""
        response = self.client.post("/add/host_group", data={})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required")

    def test_object_list_and_invalid_model(self) -> None:
        """Render lists and return 404 for invalid model types."""
        response = self.client.get("/hosts")
        self.assertEqual(response.status_code, 200)

        response = self.client.get("/add/invalid-model")
        self.assertEqual(response.status_code, 404)

    def test_add_host_returns_not_found(self) -> None:
        """Reject manual host creation via CRUD views."""
        response = self.client.get("/add/host")

        self.assertEqual(response.status_code, 404)

    def test_host_and_job_views(self) -> None:
        """Render host and action detail pages."""
        host = Host.objects.create(
            user=self.user,
            hostname="web-1.local",
        )
        job = Job.objects.create(
            user=self.user,
            host=host,
            job_type=Job.JobType.RUN_COMMAND,
        )
        response = self.client.get(f"/hosts/{host.hostname}")
        self.assertEqual(response.status_code, 200)

        response = self.client.get(f"/jobs/{job.id}")
        self.assertEqual(response.status_code, 200)

    def test_host_list_shows_metrics_summary(self) -> None:
        """Render host list with CPU, memory, and package update values."""
        Host.objects.create(
            user=self.user,
            hostname="api-02.local",
            last_cpu_percent=12.5,
            last_memory_percent=44.2,
            last_disk_percent=55.5,
            packages_pending_updates=9,
            os_version="Ubuntu 24.04",
            cpu_cores=4,
            total_memory_bytes=17179869184,
        )

        response = self.client.get("/hosts")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CPU %")
        self.assertContains(response, "Memory %")
        self.assertContains(response, "Disk %")
        self.assertContains(response, "Updates")
        self.assertContains(response, "OS")
        self.assertContains(response, "Cores")
        self.assertContains(response, "RAM")
        self.assertContains(response, "12.5")
        self.assertContains(response, "44.2")
        self.assertContains(response, "55.5")
        self.assertContains(response, "9")
        self.assertContains(response, "Ubuntu 24.04")
        self.assertContains(response, "4")
        self.assertContains(response, "16.0 GiB")

    def test_host_detail_shows_package_updates(self) -> None:
        """Render package updates in the recent metrics table."""
        host = Host.objects.create(
            user=self.user,
            hostname="db-02.local",
        )
        Metric.objects.create(
            host=host,
            cpu_percent=1.0,
            memory_percent=2.0,
            disk_percent=3.0,
            load_1=0.4,
            packages_pending_updates=4,
        )

        response = self.client.get(f"/hosts/{host.hostname}")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Updates")
        self.assertContains(response, "4")

    def test_host_detail_shows_system_info(self) -> None:
        """Render system information and package versions on host detail."""
        host = Host.objects.create(
            user=self.user,
            hostname="db-03.local",
            os_version="Ubuntu 24.04",
            cpu_cores=8,
            total_memory_bytes=34359738368,
            disk_total_bytes=107374182400,
            disk_used_bytes=53687091200,
            disk_read_bytes=4096,
            disk_write_bytes=8192,
            package_versions={"openssl": "3.0.2"},
        )
        Metric.objects.create(
            host=host,
            cpu_percent=1.0,
            memory_percent=2.0,
            disk_percent=3.0,
            load_1=0.4,
            packages_pending_updates=4,
        )

        response = self.client.get(f"/hosts/{host.hostname}")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "System snapshot")
        self.assertContains(response, "Ubuntu 24.04")
        self.assertContains(response, "8")
        self.assertContains(response, "32.0 GiB")
        self.assertContains(response, "50.0 GiB / 100.0 GiB")
        self.assertContains(response, "4.0 KiB")
        self.assertContains(response, "8.0 KiB")
        self.assertContains(response, "openssl")
        self.assertContains(response, "3.0.2")

    def test_host_actions_queue_jobs(self) -> None:
        """Queue command and package update actions from the host view."""
        host = Host.objects.create(
            user=self.user,
            hostname="ops-1.local",
        )

        command_response = self.client.post(
            f"/hosts/{host.hostname}/command",
            data={"command": "uname -a"},
        )
        self.assertEqual(command_response.status_code, 302)
        self.assertTrue(
            Job.objects.filter(host=host, job_type=Job.JobType.RUN_COMMAND).exists()
        )

        update_response = self.client.post(f"/hosts/{host.hostname}/packages")
        self.assertEqual(update_response.status_code, 302)
        security_response = self.client.post(
            f"/hosts/{host.hostname}/packages",
            data={"security_only": "1"},
        )
        self.assertEqual(security_response.status_code, 302)
        self.assertTrue(
            Job.objects.filter(host=host, job_type=Job.JobType.UPDATE_PACKAGES).exists()
        )

    def test_host_command_rejects_empty_command(self) -> None:
        """Reject empty commands on the host actions view."""
        host = Host.objects.create(
            user=self.user,
            hostname="ops-2.local",
        )

        response = self.client.post(
            f"/hosts/{host.hostname}/command",
            data={"command": ""},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            Job.objects.filter(host=host, job_type=Job.JobType.RUN_COMMAND).exists()
        )
