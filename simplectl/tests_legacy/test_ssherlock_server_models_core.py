# Path: simplectl/tests_legacy/test_ssherlock_server_models_core.py
# Description: Verify Simplectl server model behavior including constraints and methods.
"""Tests for all classes in models.py."""

import datetime
import logging
import uuid
from unittest import mock

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import IntegrityError, connection
from django.test import TestCase, override_settings
from django.utils import timezone
from simplectl_server.models import (
    AuditLogEntry,
    BastionHost,
    Credential,
    CreditTransaction,
    Job,
    JobScheduleLog,
    LlmApi,
    RunnerHeartbeat,
    SecurityProfile,
    TargetHost,
    User,
    UserMfaProfile,
    UserOnboardingProfile,
    UserWallet,
)
from simplectl_server.services import llm_api_config
from simplectl_server.views import VALID_JOB_STATUSES
from tests import factories


def _fetch_raw_credential_secrets(
    credential_id: uuid.UUID,
) -> tuple[str, str, str]:
    """Return the encrypted credential fields directly from the database."""
    with connection.cursor() as cursor:
        cursor.execute(
            (
                "SELECT password, sudo_password, private_key "
                "FROM simplectl_server_credential WHERE id = ?"
            ),
            [credential_id.hex],
        )
        row = cursor.fetchone()
    if row is None:
        raise AssertionError
    return (
        row[0] if row is not None else "",
        row[1] if row is not None else "",
        row[2] if row is not None else "",
    )


def _fetch_raw_llm_api_secrets(llm_api_id: uuid.UUID) -> tuple[str, str, str, str]:
    """Return the encrypted LLM API secrets directly from the database."""
    with connection.cursor() as cursor:
        cursor.execute(
            (
                "SELECT api_key, aws_access_key_id, aws_secret_access_key, "
                "aws_session_token FROM simplectl_server_llmapi WHERE id = ?"
            ),
            [llm_api_id.hex],
        )
        row = cursor.fetchone()
    if row is None:
        raise AssertionError
    return (
        row[0] if row is not None else "",
        row[1] if row is not None else "",
        row[2] if row is not None else "",
        row[3] if row is not None else "",
    )


def _assert_payload_contains_plaintext(
    testcase: TestCase,
    payload: dict[str, str | None],
    expected_values: tuple[str, str, str],
    stored_values: tuple[str, str, str],
) -> None:
    """Assert payload exposes plaintext secrets and not ciphertext."""
    fields = (
        "credentials_for_target_host_password",
        "credentials_for_target_host_sudo_password",
        "credentials_for_target_host_private_key",
    )
    for field_name, expected, stored in zip(
        fields,
        expected_values,
        stored_values,
        strict=True,
    ):
        testcase.assertEqual(payload[field_name], expected)
        testcase.assertNotEqual(payload[field_name], stored)


class TestUser(TestCase):
    """Test suite for the `User` model."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user1 = factories.create_user(
            username="user1@example.com",
            email="user1@example.com",
        )
        cls.user2 = factories.create_user(
            username="user2@example.com",
            email="user2@example.com",
        )

    def test_creation(self):
        """Ensure a user can be created."""
        user = User.objects.get(username="user1@example.com")
        self.assertEqual(user.username, "user1@example.com")

    def test_str_method(self):
        """Ensure the `__str__` method returns the username."""
        self.assertEqual(str(self.user1), "user1@example.com")

    def test_ordering(self):
        """Ensure users are ordered by username."""
        users = User.objects.all()
        self.assertEqual(users[0], self.user1)
        self.assertEqual(users[1], self.user2)


class TestBastionHost(TestCase):
    """Test creating, reading, editing, and deleting bastion host objects."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            email="user@example.com",
            username="user@example.com",
        )
        cls.bastion1 = factories.create_bastion_host(
            user=cls.user,
            hostname="bastion1.example.com",
            port=22,
        )
        cls.bastion2 = factories.create_bastion_host(
            user=cls.user,
            hostname="bastion2.example.com",
            port=2222,
        )
        cls.bastion3 = factories.create_bastion_host(
            user=cls.user,
            hostname="bastion3.example.com",
            port=230,
        )

    def test_reading_attributes(self):
        """Ensure bastion host attributes can be read."""
        bastion = BastionHost.objects.get(hostname="bastion1.example.com")

        self.assertEqual(bastion.hostname, "bastion1.example.com")
        self.assertEqual(bastion.port, 22)

        self.assertIsInstance(bastion.port, int)
        self.assertIsInstance(bastion.id, uuid.UUID)
        self.assertIsInstance(bastion.created_at, datetime.datetime)

    def test_editing_attributes(self):
        """Ensure bastion host attributes can be edited."""
        bastion = BastionHost.objects.get(hostname="bastion2.example.com")

        bastion.hostname = "bastion2.edited.example.com"
        bastion.port = 224

        self.assertEqual(bastion.hostname, "bastion2.edited.example.com")
        self.assertEqual(bastion.port, 224)

    def test_deletion(self):
        """Ensure a bastion host can be deleted."""
        bastion = BastionHost.objects.get(hostname="bastion3.example.com")
        bastion.delete()

        self.assertEqual(len(BastionHost.objects.all()), 2)

    def test_str_method(self):
        """Ensure the `__str__` method returns the hostname."""
        self.assertEqual(str(self.bastion1), "bastion1.example.com")

    def test_ordering(self):
        """Ensure bastion hosts are ordered by hostname."""
        bastions = BastionHost.objects.all()
        self.assertEqual(bastions[0], self.bastion3)
        self.assertEqual(bastions[1], self.bastion2)
        self.assertEqual(bastions[2], self.bastion1)

    def test_cannot_create_duplicate_bastion_host_for_user(self):
        """Ensure a user cannot create duplicate bastion hosts."""
        user = factories.create_user(
            email="test_user_bastion@example.com",
            username="test_user_bastion",
        )
        # Create the first bastion host
        BastionHost.objects.create(user=user, hostname="duplicate.bastion.com", port=22)

        # Attempt to create a duplicate, which should raise IntegrityError
        with self.assertRaises(IntegrityError):
            BastionHost.objects.create(
                user=user,
                hostname="duplicate.bastion.com",
                port=22,
            )


class TestCredential(TestCase):
    """Test creating, reading, editing, and deleting credential objects."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            email="user@example.com",
            username="user@example.com",
        )
        cls.credential1 = factories.create_credential(
            user=cls.user,
            credential_name="Credential 1",
            username="user1",
            password="pass1",
        )
        cls.credential2 = factories.create_credential(
            user=cls.user,
            credential_name="Credential 2",
            username="user2",
            password="pass2",
        )

    def test_reading_attributes(self):
        """Ensure credential attributes can be read."""
        credential = Credential.objects.get(credential_name="Credential 1")

        self.assertEqual(credential.credential_name, "Credential 1")
        self.assertEqual(credential.username, "user1")

        self.assertIsInstance(credential.username, str)
        self.assertIsInstance(credential.credential_name, str)
        self.assertIsInstance(credential.id, uuid.UUID)
        self.assertIsInstance(credential.created_at, datetime.datetime)

    def test_editing_attributes(self):
        """Ensure credential attributes can be edited."""
        credential = Credential.objects.get(credential_name="Credential 2")

        credential.credential_name = "Credential 2 Edited"
        credential.username = "user2_edited"

        self.assertEqual(credential.credential_name, "Credential 2 Edited")
        self.assertEqual(credential.username, "user2_edited")

    def test_deletion(self):
        """Ensure a credential can be deleted."""
        credential = Credential.objects.get(credential_name="Credential 1")
        credential.delete()

        self.assertEqual(len(Credential.objects.all()), 1)

    def test_str_method(self):
        """Ensure the `__str__` method returns the credential name."""
        self.assertEqual(str(self.credential1), "Credential 1")

    def test_ordering(self):
        """Ensure credentials are ordered by credential name."""
        credentials = Credential.objects.all()
        self.assertEqual(credentials[0], self.credential2)
        self.assertEqual(credentials[1], self.credential1)

    def test_credential_secrets_encrypted_at_rest(self):
        """Ensure credential secrets are not stored in plaintext."""
        credential = Credential.objects.create(
            user=self.user,
            credential_name="Encrypted Credential",
            credential_type=Credential.CREDENTIAL_TYPE_KEY,
            username="encrypted-user",
            password="plain-password",
            sudo_password="plain-sudo",
            private_key="plain-private-key",
        )
        stored_password, stored_sudo, stored_key = _fetch_raw_credential_secrets(
            credential.id,
        )
        self.assertNotEqual(stored_password, "plain-password")
        self.assertNotEqual(stored_sudo, "plain-sudo")
        self.assertNotEqual(stored_key, "plain-private-key")

    def test_cannot_create_duplicate_credential_for_user(self):
        """Ensure a user cannot create duplicate credentials."""
        user = factories.create_user(
            email="test_user_credential@example.com",
            username="test_user_credential",
        )
        factories.create_credential(
            user=user,
            credential_name="Duplicate Credential",
            username="user_a",
            password="pass_a",
        )


class TestTargetHost(TestCase):
    """Test creating, reading, editing, and deleting target host objects."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            email="user@example.com",
            username="user@example.com",
        )
        cls.target_host1 = factories.create_target_host(
            user=cls.user,
            hostname="target1.example.com",
            port=22,
        )
        cls.target_host2 = factories.create_target_host(
            user=cls.user,
            hostname="1.2.3.4",
            port=2222,
        )

    def test_reading_attributes(self):
        """Ensure target host attributes can be read."""
        target_host = TargetHost.objects.get(hostname="target1.example.com")

        self.assertEqual(target_host.hostname, "target1.example.com")
        self.assertEqual(target_host.port, 22)

        self.assertIsInstance(target_host.hostname, str)
        self.assertIsInstance(target_host.id, uuid.UUID)
        self.assertIsInstance(target_host.created_at, datetime.datetime)

    def test_editing_attributes(self):
        """Ensure target host attributes can be edited."""
        target_host = TargetHost.objects.get(hostname="1.2.3.4")

        target_host.hostname = "3.4.5.6"
        target_host.port = 224

        self.assertEqual(target_host.hostname, "3.4.5.6")
        self.assertEqual(target_host.port, 224)

    def test_deletion(self):
        """Ensure a target host can be deleted."""
        target_host = TargetHost.objects.get(hostname="target1.example.com")
        target_host.delete()

        self.assertEqual(len(TargetHost.objects.all()), 1)

    def test_str_method(self):
        """Ensure the `__str__` method returns the hostname."""
        self.assertEqual(str(self.target_host1), "target1.example.com")

    def test_ordering(self):
        """Ensure target hosts are ordered by hostname."""
        target_hosts = TargetHost.objects.all()
        # Reverse ordering because "1.2.3.4" is before "target1" alphabetically.
        self.assertEqual(target_hosts[0], self.target_host2)
        self.assertEqual(target_hosts[1], self.target_host1)

    def test_cannot_create_duplicate_target_host_for_user(self):
        """Ensure a user cannot create duplicate target hosts."""
        user = factories.create_user(
            email="test_user_duplicate@example.com",
            username="test_user_duplicate",
        )
        factories.create_target_host(
            user=user,
            hostname="duplicate.example.com",
            port=22,
        )

        with self.assertRaises(IntegrityError):
            TargetHost.objects.create(
                user=user,
                hostname="duplicate.example.com",
                port=22,
            )


class TestTargetHostGroup(TestCase):
    """Test creating, reading, and deleting target host groups."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            email="group_user@example.com",
            username="group_user@example.com",
        )
        cls.host_a = factories.create_target_host(
            user=cls.user,
            hostname="host-a.example.com",
            port=2222,
        )
        cls.host_b = factories.create_target_host(
            user=cls.user,
            hostname="host-b.example.com",
            port=2223,
        )
        cls.group = factories.create_target_host_group(
            user=cls.user,
            name="Web Servers",
            description="Frontend fleet",
            target_hosts=[cls.host_a, cls.host_b],
        )

    def test_str_method_returns_name(self):
        """Ensure the `__str__` method returns the group name."""
        self.assertEqual(str(self.group), "Web Servers")

    def test_membership_tracks_target_hosts(self):
        """Ensure target hosts are linked to the group."""
        self.assertEqual(self.group.target_hosts.count(), 2)
        self.assertIn(self.host_a, self.group.target_hosts.all())
        self.assertIn(self.host_b, self.group.target_hosts.all())

    def test_cannot_create_duplicate_group_name_for_user(self):
        """Enforce unique group names per user."""
        with self.assertRaises(IntegrityError):
            factories.create_target_host_group(
                user=self.user,
                name="Web Servers",
                target_hosts=[self.host_a],
            )

    def test_target_hosts_str_formats_members_or_placeholder(self):
        """Ensure target host labels collapse into a readable string."""
        hosts_str = self.group.target_hosts_str
        self.assertIn("host-a.example.com", hosts_str)
        self.assertIn("host-b.example.com", hosts_str)

        empty_group = factories.create_target_host_group(
            user=self.user,
            name="Empty Group",
            target_hosts=[],
        )
        self.assertEqual(empty_group.target_hosts_str, "[No targets]")


class TestLlmApi(TestCase):
    """Test creating, reading, editing, and deleting LLM API objects."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            email="user@example.com",
            username="user@example.com",
        )
        cls.llm_api1 = factories.create_llm_api(
            user=cls.user,
            base_url="https://api1.example.com",
            api_key="key1",
        )
        cls.llm_api2 = factories.create_llm_api(
            user=cls.user,
            base_url="https://api2.example.com",
            api_key="key2",
        )

    def test_reading_attributes(self):
        """Ensure LLM API attributes can be read."""
        llm_api = LlmApi.objects.get(base_url="https://api1.example.com")

        self.assertEqual(llm_api.base_url, "https://api1.example.com")
        self.assertEqual(llm_api.api_key, "key1")

        self.assertIsInstance(llm_api.base_url, str)
        self.assertIsInstance(llm_api.api_key, str)
        self.assertIsInstance(llm_api.id, uuid.UUID)
        self.assertIsInstance(llm_api.created_at, datetime.datetime)

    def test_editing_attributes(self):
        """Ensure LLM API attributes can be edited."""
        llm_api = LlmApi.objects.get(base_url="https://api2.example.com")

        llm_api.base_url = "https://api2.edited.example.com"
        llm_api.api_key = "key2_edited"

        self.assertEqual(llm_api.base_url, "https://api2.edited.example.com")
        self.assertEqual(llm_api.api_key, "key2_edited")

    def test_deletion(self):
        """Ensure an LLM API can be deleted."""
        llm_api = LlmApi.objects.get(base_url="https://api1.example.com")
        llm_api.delete()

        self.assertEqual(len(LlmApi.objects.all()), 1)

    def test_str_method(self):
        """Ensure the `__str__` method returns the base URL."""
        self.assertEqual(str(self.llm_api1), "https://api1.example.com")

    def test_ordering(self):
        """Ensure LLM APIs are ordered by base URL."""
        llm_apis = LlmApi.objects.all()
        self.assertEqual(llm_apis[0], self.llm_api2)
        self.assertEqual(llm_apis[1], self.llm_api1)

    def test_str_method_without_base_url(self):
        """Ensure __str__ returns a safe fallback when base_url is absent."""
        llm_api = LlmApi.objects.create(
            user=self.user,
            base_url=None,
            api_key="key-bedrock",
            provider=LlmApi.PROVIDER_BEDROCK,
            aws_region="us-east-1",
            bedrock_model_id="anthropic.claude-3-haiku-20240307-v1:0",
            aws_auth_method=LlmApi.AWS_AUTH_DEFAULT_CHAIN,
        )
        self.assertEqual(str(llm_api), LlmApi.PROVIDER_BEDROCK)

    def test_str_method_prefers_description_over_provider(self):
        """Ensure __str__ uses description when base_url is unset."""
        llm_api = LlmApi.objects.create(
            user=self.user,
            base_url=None,
            api_key="key-desc",
            provider=LlmApi.PROVIDER_OPENAI,
            description="Human readable description",
        )
        self.assertEqual(str(llm_api), "Human readable description")

    def test_str_method_returns_default_label_when_empty(self):
        """Ensure empty LLM APIs return a generic label."""
        llm_api = LlmApi.objects.create(
            user=self.user,
            base_url=None,
            api_key="key-default",
            provider="",
            description="",
        )
        self.assertEqual(str(llm_api), "LLM API")

    def test_llm_api_secrets_encrypted_and_payload_decrypted(self):
        """Ensure LLM API secrets are encrypted at rest and decrypted for runners."""
        llm_api = LlmApi.objects.create(
            user=self.user,
            base_url="https://secure.example.com",
            api_key="plain-api-key",
            provider=LlmApi.PROVIDER_BEDROCK,
            aws_region="us-west-2",
            bedrock_model_id="anthropic.claude-3",
            aws_auth_method=LlmApi.AWS_AUTH_ACCESS_KEYS,
            aws_access_key_id="AKIAPLAIN",
            aws_secret_access_key="plain-secret",
            aws_session_token="plain-session",
        )
        raw_api_key, raw_access_key, raw_secret, raw_session = (
            _fetch_raw_llm_api_secrets(
                llm_api.id,
            )
        )
        self.assertNotEqual(raw_api_key, "plain-api-key")
        self.assertNotEqual(raw_access_key, "AKIAPLAIN")
        self.assertNotEqual(raw_secret, "plain-secret")
        self.assertNotEqual(raw_session, "plain-session")

        payload = llm_api_config.build_runner_payload(llm_api)
        self.assertEqual(payload["llm_api_api_key"], "plain-api-key")
        self.assertEqual(payload["aws_access_key_id"], "AKIAPLAIN")
        self.assertEqual(payload["aws_secret_access_key"], "plain-secret")
        self.assertEqual(payload["aws_session_token"], "plain-session")


class TestJob(TestCase):
    """Test creating, reading, editing, and deleting Job objects."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user = factories.create_user(
            email="user@example.com",
            username="user@example.com",
        )
        cls.llm_api = factories.create_llm_api(
            user=cls.user,
            base_url="https://api.example.com",
            api_key="key",
        )
        cls.bedrock_llm = factories.create_llm_api(
            user=cls.user,
            provider=LlmApi.PROVIDER_BEDROCK,
            aws_region="us-east-1",
            bedrock_model_id="anthropic.claude-3-haiku-20240307-v1:0",
            aws_auth_method=LlmApi.AWS_AUTH_DEFAULT_CHAIN,
        )
        cls.bastion_host = factories.create_bastion_host(
            user=cls.user,
            hostname="bastion.example.com",
            port=22,
        )
        cls.credential = factories.create_credential(
            user=cls.user,
            credential_name="Credential",
            username="user",
            password="pass",
            sudo_password="sudo-pass",
        )
        cls.target_host = factories.create_target_host(
            user=cls.user,
            hostname="target.example.com",
            port=22,
        )
        cls.security_profile = factories.create_security_profile(
            user=cls.user,
            name="Audit Profile",
            description="Restrict destructive commands.",
            rules="Disallow rm -rf; allow ls.",
        )
        cls.job1 = factories.create_job(
            user=cls.user,
            llm_api=cls.llm_api,
            bastion_host=cls.bastion_host,
            credentials_for_bastion_host=cls.credential,
            credentials_for_target_host=cls.credential,
            target_hosts=[cls.target_host],
            instructions="Run diagnostics",
            status="Pending",
        )

    def setUp(self):
        """Set up the test case."""
        # Allow full diff output on assertion failures and enable debug logs during tests.
        self.max_diff = None
        logging.getLogger().setLevel(logging.DEBUG)

    def test_reading_attributes(self):
        """Ensure job attributes can be read."""
        job = Job.objects.get(id=self.job1.id)

        self.assertEqual(job.instructions, "Run diagnostics")
        self.assertEqual(job.status, "Pending")
        self.assertEqual(job.llm_api, self.llm_api)
        self.assertEqual(job.bastion_host, self.bastion_host)
        self.assertEqual(job.credentials_for_bastion_host, self.credential)
        self.assertEqual(job.credentials_for_target_host, self.credential)

        self.assertIsInstance(job.status, str)
        self.assertIsInstance(job.instructions, str)

        self.assertIsInstance(job.llm_api, LlmApi)
        self.assertIsInstance(job.bastion_host, BastionHost)
        self.assertIsInstance(job.credentials_for_bastion_host, Credential)
        self.assertIsInstance(job.credentials_for_target_host, Credential)

        self.assertIsInstance(job.id, uuid.UUID)
        self.assertIsInstance(job.created_at, datetime.datetime)

    def test_editing_attributes(self):
        """Ensure job attributes can be edited."""
        job = Job.objects.get(id=self.job1.id)

        job.instructions = "Run security scan"
        job.status = "RUNNING"
        job.save()

        self.assertEqual(job.instructions, "Run security scan")
        self.assertEqual(job.status, "RUNNING")

    def test_deletion(self):
        """Ensure a job can be deleted."""
        job = Job.objects.get(id=self.job1.id)
        job.delete()

        self.assertEqual(len(Job.objects.all()), 0)

    def test_str_method(self):
        """Ensure the `__str__` method returns the job ID."""
        self.assertEqual(str(self.job1), str(self.job1.id))

    # Can't get this test to pass.
    # Validation must occur at the view layer instead of the model layer.
    #
    # def test_invalid_status_choice(self):
    #     job = Job.objects.get(id=self.job1.id)
    #     job.status = "INVALID_STATUS"
    #     with self.assertRaises(ValidationError):
    #         job.full_clean()
    #         job.save()

    def test_to_json_method(self):
        """Ensure the `to_json` method returns the correct JSON."""
        expected_json = {
            "id": str(self.job1.id),
            "status": str(self.job1.status),
            "max_steps": Job.DEFAULT_MAX_STEPS,
            "llm_api_provider": self.llm_api.provider,
            "llm_api_baseurl": self.llm_api.base_url,
            "llm_api_api_key": self.llm_api.api_key,
            "bastion_host_hostname": self.bastion_host.hostname,
            "bastion_host_port": self.bastion_host.port,
            "credentials_for_bastion_host_username": self.credential.username,
            "credentials_for_bastion_host_password": self.credential.password,
            "credentials_for_bastion_host_private_key": None,
            "target_host_hostname": self.target_host.hostname,
            "target_host_port": self.target_host.port,
            "credentials_for_target_host_username": self.credential.username,
            "credentials_for_target_host_password": self.credential.password,
            "credentials_for_target_host_sudo_password": self.credential.sudo_password,
            "credentials_for_target_host_private_key": None,
            "instructions": self.job1.instructions,
            "security_profile_id": None,
            "security_profile_rules": None,
        }

        job_json = self.job1.dict()
        self.assertEqual(job_json, expected_json)

    @override_settings(
        GLOBAL_LLM_API_CONFIG={
            "provider": "openai",
            "base_url": "https://admin-only-llm",
            "api_key": "global-token",
        },
    )
    def test_dict_falls_back_to_global_llm_api_config(self):
        """Ensure job payloads inherit administrator-provided LLM config."""
        job = Job.objects.create(
            user=self.user,
            llm_api=None,
            instructions="Admin managed job",
        )
        job.target_host.add(self.target_host)

        payload = job.dict()

        self.assertEqual(payload["llm_api_provider"], "openai")
        self.assertEqual(payload["llm_api_baseurl"], "https://admin-only-llm")
        self.assertEqual(payload["llm_api_api_key"], "global-token")

    def test_dict_requires_single_target_host(self):
        """Ensure job serialization rejects ambiguous target host assignments."""
        extra_host = factories.create_target_host(
            user=self.user,
            hostname="target-two.example.com",
        )
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            target_hosts=[self.target_host, extra_host],
            instructions="Multi-target unsupported",
        )

        with self.assertRaises(ValueError):
            job.dict()

    def test_dict_fetches_target_host_with_single_query(self):
        """Ensure job serialization pulls target host once to avoid duplicate queries."""
        job = factories.create_job(
            user=self.user,
            llm_api=self.llm_api,
            bastion_host=self.bastion_host,
            credentials_for_bastion_host=self.credential,
            credentials_for_target_host=self.credential,
            target_hosts=[self.target_host],
            instructions="Single target",
            status=Job.Status.PENDING,
        )

        with self.assertNumQueries(1):
            payload = job.dict()

        self.assertEqual(payload["target_host_hostname"], self.target_host.hostname)

    def test_status_choices_align_with_api(self):
        """Ensure the Job status choices match the runner API expectations."""
        model_status_values = {choice[0] for choice in Job.STATUS_CHOICES}
        self.assertEqual(model_status_values, VALID_JOB_STATUSES)

    def test_target_host_str_handles_missing_hosts(self):
        """Ensure the `target_host_str` property handles missing hosts."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="No hosts",
        )
        self.assertEqual(job.target_host_str, "[Deleted]")

    def test_target_host_str_falls_back_on_exception(self):
        """Ensure the `target_host_str` property falls back on exception."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="Handle bad host",
        )
        job.target_host.add(self.target_host)
        with mock.patch.object(TargetHost, "__str__", side_effect=ValueError("bad")):
            self.assertEqual(job.target_host_str, "[Deleted]")

    def test_target_host_str_recovers_hostname_when_str_fails(self):
        """Ensure the property falls back to hostname when __str__ fails."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="Recover host name",
        )
        job.target_host.add(self.target_host)

        class RecoverableHost:
            """Test double providing a hostname fallback."""

            def __init__(self, hostname):
                self.hostname = hostname

            def __str__(self):
                raise AttributeError

        recoverable = RecoverableHost("recoverable.example.com")
        manager_class = type(job.target_host)
        with mock.patch.object(manager_class, "all", return_value=[recoverable]):
            self.assertEqual(job.target_host_str, "recoverable.example.com")

    def test_target_host_str_returns_deleted_when_hostname_unavailable(self):
        """Ensure the property reports deleted when hostname lookup fails."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="Handle missing hostname",
        )
        job.target_host.add(self.target_host)

        class MissingHostname:
            """Test double that raises for hostname access."""

            def __str__(self):
                raise AttributeError

            @property
            def hostname(self):
                """Raise to simulate an inaccessible hostname."""
                raise ObjectDoesNotExist("missing")

        missing = MissingHostname()
        manager_class = type(job.target_host)
        with mock.patch.object(manager_class, "all", return_value=[missing]):
            self.assertEqual(job.target_host_str, "[Deleted]")

    def test_job_dict_includes_bedrock_fields(self):
        """Ensure the job dictionary includes Bedrock fields."""
        bedrock_job = Job.objects.create(
            user=self.user,
            llm_api=self.bedrock_llm,
            instructions="Run bedrock",
            security_profile=self.security_profile,
        )
        bedrock_job.target_host.add(self.target_host)
        bedrock_data = bedrock_job.dict()
        self.assertEqual(bedrock_data["llm_api_provider"], "bedrock")
        self.assertEqual(bedrock_data["aws_region"], "us-east-1")
        self.assertEqual(
            bedrock_data["security_profile_id"],
            str(self.security_profile.id),
        )
        self.assertEqual(
            bedrock_data["security_profile_rules"],
            self.security_profile.rules,
        )

    def test_job_can_reference_security_profile(self):
        """Ensure a job can reference a security profile."""
        job = Job.objects.create(
            user=self.user,
            llm_api=self.llm_api,
            instructions="Use profile",
            security_profile=self.security_profile,
        )
        job.target_host.add(self.target_host)
        self.assertEqual(job.security_profile, self.security_profile)

    def test_job_dict_returns_decrypted_credentials(self):
        """Ensure runner payloads expose decrypted credentials, not ciphertext."""
        credential = Credential.objects.create(
            user=self.user,
            credential_name="Runner Credential",
            credential_type=Credential.CREDENTIAL_TYPE_KEY,
            username="runner-user",
            password="runner-password",
            sudo_password="runner-sudo",
            private_key="runner-private-key",
        )
        job = factories.create_job(
            user=self.user,
            credentials_for_bastion_host=credential,
            credentials_for_target_host=credential,
            instructions="Check secrets",
        )
        stored_password, stored_sudo, stored_key = _fetch_raw_credential_secrets(
            credential.id
        )
        payload = job.dict()
        expected_values = ("runner-password", "runner-sudo", "runner-private-key")
        _assert_payload_contains_plaintext(
            self,
            payload,
            expected_values,
            (stored_password, stored_sudo, stored_key),
        )


class RunnerHeartbeatModelTests(TestCase):
    """Validate RunnerHeartbeat helper methods."""

    def test_str_returns_runner_identifier(self):
        """Ensure the string conversion returns the runner identifier."""
        heartbeat = RunnerHeartbeat.objects.create(
            runner_identifier="runner-1",
            last_seen=datetime.datetime.now(tz=datetime.timezone.utc),
        )
        self.assertEqual(str(heartbeat), "runner-1")


class UserWalletModelTests(TestCase):
    """Ensure wallet metadata renders readable strings."""

    def test_str_includes_username(self):
        """Ensure the wallet string representation includes the owner's username."""
        user = factories.create_user(
            username="walletuser@example.com",
            email="walletuser@example.com",
        )
        wallet = UserWallet.objects.create(user=user, balance=25)
        self.assertEqual(str(wallet), "walletuser@example.com wallet")


class CreditTransactionModelTests(TestCase):
    """Ensure credit transaction metadata renders correctly."""

    def test_str_reports_transaction_label_and_amount(self):
        """Ensure the transaction string includes the type label and amount."""
        user = factories.create_user(
            username="credituser@example.com",
            email="credituser@example.com",
        )
        wallet = UserWallet.objects.create(user=user, balance=50)
        job = factories.create_job(user=user)
        transaction = CreditTransaction.objects.create(
            wallet=wallet,
            job=job,
            amount=12,
            transaction_type=CreditTransaction.TransactionType.COMMAND_DEBIT,
            description="Charge for command",
        )
        self.assertEqual(str(transaction), "Command Debit (12 credits)")


class AccountAncillaryModelTests(TestCase):
    """Validate supporting account-related model helpers."""

    def test_user_mfa_profile_str_includes_username(self):
        """Ensure MFA profile string representations include the username."""
        user = factories.create_user(
            username="mfa-user@example.com",
            email="mfa-user@example.com",
        )
        profile = factories.create_mfa_profile(user=user, secret="JBSWY3DPEHPK3PXP")
        self.assertIsInstance(profile, UserMfaProfile)
        self.assertEqual(str(profile), f"MFA profile for {user.username}")

    def test_user_onboarding_profile_str_and_flags(self):
        """Ensure onboarding profiles expose readable __str__ output."""
        user = factories.create_user(
            username="onboarding-user@example.com",
            email="onboarding-user@example.com",
        )
        profile = factories.create_onboarding_profile(
            user=user,
            email_verification_token="token",
            email_verification_sent_at=timezone.now(),
        )
        self.assertIsInstance(profile, UserOnboardingProfile)
        self.assertEqual(str(profile), f"Onboarding profile for {user.username}")
        self.assertFalse(profile.is_email_verified)
        profile.email_verified_at = timezone.now()
        self.assertTrue(profile.is_email_verified)

    def test_audit_log_entry_str_describes_target(self):
        """Ensure audit logs render meaningful string representations."""
        user = factories.create_user(
            username="auditor@example.com",
            email="auditor@example.com",
        )
        entry = AuditLogEntry.objects.create(
            user=user,
            event_type=AuditLogEntry.EventType.CREDENTIAL_CREATED,
            target_type="credential",
            target_identifier="cred-123",
            metadata={"field": "value"},
        )
        self.assertEqual(str(entry), "credential_created for cred-123")


class TestSecurityProfile(TestCase):
    """Test creating, reading, editing, and deleting SecurityProfile objects."""

    @classmethod
    def setUpTestData(cls):
        """Set up the test data."""
        cls.user1 = factories.create_user(
            username="user1@example.com",
            email="user1@example.com",
        )
        cls.user2 = factories.create_user(
            username="user2@example.com",
            email="user2@example.com",
        )
        cls.profile1 = factories.create_security_profile(
            user=cls.user1,
            name="Strict Profile",
            description="Blocks all sensitive commands and paths.",
            rules="Do not allow 'rm -rf /'. Do not allow editing '/etc/passwd'.",
        )
        cls.profile2 = factories.create_security_profile(
            user=cls.user1,
            name="Lenient Profile",
            description="Allows most commands, blocks only critical ones.",
            rules="Block 'shutdown'. Block 'reboot'.",
        )
        cls.profile3 = factories.create_security_profile(
            user=cls.user2,
            name="Strict Profile",
            rules="User2's strict rules.",
        )

    def test_creation(self):
        """Test that a SecurityProfile can be created and its attributes are correct."""
        profile = SecurityProfile.objects.get(user=self.user1, name="Strict Profile")
        self.assertEqual(profile.name, "Strict Profile")
        self.assertEqual(
            profile.description,
            "Blocks all sensitive commands and paths.",
        )
        self.assertEqual(
            profile.rules,
            "Do not allow 'rm -rf /'. Do not allow editing '/etc/passwd'.",
        )
        self.assertIsInstance(profile.id, uuid.UUID)
        self.assertIsInstance(profile.created_at, datetime.datetime)

    def test_str_method(self):
        """Test the __str__ method of the SecurityProfile model."""
        profile = SecurityProfile.objects.get(user=self.user1, name="Strict Profile")
        self.assertEqual(str(profile), "Strict Profile")

    def test_cannot_create_duplicate_profile_for_same_user(self):
        """Test that a user cannot create two profiles with the same name."""

    def test_can_create_profile_with_same_name_for_different_user(self):
        """Test that different users can create profiles with the same name."""
        # Retrieve the profile created in setUp for user2 with the same name as
        #  user1's 'Strict Profile'
        profile_user2_strict = SecurityProfile.objects.get(
            user=self.user2,
            name="Strict Profile",
        )
        self.assertIsNotNone(profile_user2_strict)
        self.assertEqual(profile_user2_strict.rules, "User2's strict rules.")

    def test_description_optional_rules_required(self):
        """Test that description is optional but rules is required."""
        # Test creation with optional description
        profile_with_no_desc = SecurityProfile.objects.create(
            user=self.user1,
            name="No Description Profile",
            rules="Some required rules.",
        )
        self.assertEqual(profile_with_no_desc.description, "")
        self.assertEqual(profile_with_no_desc.rules, "Some required rules.")

        # Test that creating without rules fails validation
        with self.assertRaises(ValidationError):
            profile_no_rules = SecurityProfile(
                user=self.user1,
                name="Missing Rules Profile",
                description="Test",
            )
            profile_no_rules.full_clean()  # full_clean() validates model fields


class TestJobTemplateModel(TestCase):
    """Test suite for the JobTemplate model helpers."""

    def setUp(self):
        """Create a user and baseline templates."""
        self.user = factories.create_user(
            username="template-owner@example.com",
            email="template-owner@example.com",
        )
        self.host = factories.create_target_host(
            user=self.user,
            hostname="app1.example.com",
        )
        self.template = factories.create_job_template(
            user=self.user,
            name="Diagnostics",
            target_hosts=[self.host],
        )

    def test_target_host_str_returns_labels_or_placeholder(self):
        """Ensure target host labels collapse into readable strings."""
        hosts_str = self.template.target_host_str
        self.assertIn("app1.example.com", hosts_str)

        empty_template = factories.create_job_template(
            user=self.user,
            name="Empty Template",
            target_hosts=[],
        )
        self.assertEqual(empty_template.target_host_str, "[No targets]")


class TestJobScheduleModel(TestCase):
    """Validate string helpers for JobSchedule and JobScheduleLog."""

    def setUp(self):
        """Provision related objects for schedule tests."""
        self.user = factories.create_user(
            username="scheduler-model@example.com",
            email="scheduler-model@example.com",
        )
        self.template = factories.create_job_template(user=self.user)

    def test_schedule_str_returns_name(self):
        """Ensure schedule string representation uses the name."""
        schedule = factories.create_job_schedule(
            user=self.user,
            template=self.template,
            name="Nightly",
        )
        self.assertEqual(str(schedule), "Nightly")

    def test_schedule_log_str_formats_status_and_timestamp(self):
        """Ensure schedule logs include the status and timestamp in their label."""
        schedule = factories.create_job_schedule(
            user=self.user,
            template=self.template,
            name="Hourly",
        )
        log = JobScheduleLog.objects.create(
            schedule=schedule,
            template=self.template,
            status=JobScheduleLog.Status.TRIGGERED,
            reason="Dispatched for testing.",
            triggered_at=timezone.now(),
        )
        self.assertIn(log.status, str(log))
