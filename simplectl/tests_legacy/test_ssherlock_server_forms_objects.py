# Path: simplectl/tests_legacy/test_ssherlock_server_forms_objects.py
# Description: Validate Simplectl object CRUD forms.
"""Object form tests for Simplectl server."""

from types import SimpleNamespace

from django import forms as django_forms
from django.test import TestCase
from simplectl_server.forms import (
    BastionHostForm,
    CredentialForm,
    LlmApiForm,
    SecurityProfileForm,
    TargetHostForm,
    TargetHostGroupForm,
)
from simplectl_server.models import (
    BastionHost,
    Credential,
    LlmApi,
    TargetHost,
)
from tests import factories


class TestCredentialForm(TestCase):
    """Test suite for the `CredentialForm`."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            email="testuser@example.com",
            username="testuser@example.com",
        )

    def test_valid_password_credential_form(self):
        """Ensure a valid password credential form passes validation."""
        form_data = {
            "credential_name": "Admin",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "user": self.user.id,
            "username": "admin",
            "password": "supersecurepassword",
            "description": "Primary admin credential for prod.",
        }
        form = CredentialForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["description"],
            "Primary admin credential for prod.",
        )

    def test_credential_form_accepts_sudo_password_for_password_type(self):
        """Ensure sudo passwords are captured for password credentials."""
        form_data = {
            "credential_name": "Admin",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "user": self.user.id,
            "username": "admin",
            "password": "supersecurepassword",
            "sudo_password": "sudo-secret",
        }
        form = CredentialForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["sudo_password"], "sudo-secret")

    def test_valid_key_credential_form(self):
        """Ensure a valid key credential form passes validation."""
        form_data = {
            "credential_name": "Admin",
            "credential_type": Credential.CREDENTIAL_TYPE_KEY,
            "user": self.user.id,
            "username": "admin",
            "private_key": "supersecureprivatekey",
            "description": "SSH key for emergency access.",
        }
        form = CredentialForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["description"],
            "SSH key for emergency access.",
        )

    def test_credential_form_retains_sudo_password_for_key_type(self):
        """Ensure sudo passwords are kept when using SSH keys."""
        form_data = {
            "credential_name": "Admin",
            "credential_type": Credential.CREDENTIAL_TYPE_KEY,
            "user": self.user.id,
            "username": "admin",
            "private_key": "supersecureprivatekey",
            "sudo_password": "sudo-secret",
        }
        form = CredentialForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["sudo_password"], "sudo-secret")

    def test_invalid_key_credential_form_selected_but_password_given(self):
        """Ensure a key credential form with a password fails validation."""
        form_data = {
            "credential_name": "Admin",
            "credential_type": Credential.CREDENTIAL_TYPE_KEY,
            "user": self.user.id,
            "username": "admin",
            "password": "supersecureprivatepassword",
        }
        form = CredentialForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_credential_form_blank_credential_name(self):
        """Ensure a form with a blank credential name fails validation."""
        form_data = {
            "credential_name": "",
            "user": self.user.id,
            "username": "admin",
            "password": "supersecurepassword",
        }
        form = CredentialForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_credential_form_blank_username(self):
        """Ensure a form with a blank username fails validation."""
        form_data = {
            "credential_name": "Admin",
            "user": self.user.id,
            "username": "",
            "password": "supersecurepassword",
        }
        form = CredentialForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_credential_form_blank_password(self):
        """Ensure a form with a blank password fails validation."""
        form_data = {
            "credential_name": "Admin",
            "user": self.user.id,
            "username": "admin",
            "password": "",
        }
        form = CredentialForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_credential_form_name_too_long(self):
        """Ensure a form with a credential name exceeding the maximum length fails validation."""
        field = "a" * 256
        form_data = {
            "credential_name": field,
            "user": self.user.id,
            "username": "admin",
            "password": "password",
        }
        form = CredentialForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_credential_form_username_too_long(self):
        """Ensure a form with a username exceeding the maximum length fails validation."""
        field = "a" * 256
        form_data = {
            "credential_name": "Admin",
            "user": self.user.id,
            "username": field,
            "password": "password",
        }
        form = CredentialForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_credential_form_password_too_long(self):
        """Ensure a form with a password exceeding the maximum length fails validation."""
        field = "a" * 256
        form_data = {
            "credential_name": "Admin",
            "user": self.user.id,
            "username": "username",
            "password": field,
        }
        form = CredentialForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_create_password_credential_model(self):
        """Create and persist a password credential via the model."""
        cred = Credential.objects.create(
            credential_name="pwcred",
            user=self.user,
            username="admin",
            password="supersecurepassword",
            credential_type=Credential.CREDENTIAL_TYPE_PASSWORD,
            description="Password credential with rotation policy.",
        )
        self.assertEqual(cred.credential_type, Credential.CREDENTIAL_TYPE_PASSWORD)
        self.assertTrue(cred.password)
        # private_key should be empty or None for password credentials
        self.assertFalse(cred.private_key)
        self.assertEqual(cred.description, "Password credential with rotation policy.")

    def test_create_key_credential_model(self):
        """Create and persist an SSH key credential via the model."""
        key_data = "-----BEGIN OPENSSH PRIVATE KEY-----\n..."
        cred = Credential.objects.create(
            credential_name="keycred",
            user=self.user,
            username="adminkey",
            password="",
            private_key=key_data,
            credential_type=Credential.CREDENTIAL_TYPE_KEY,
            description="Read-only SSH key.",
        )
        self.assertEqual(cred.credential_type, Credential.CREDENTIAL_TYPE_KEY)
        self.assertEqual(cred.private_key, key_data)
        # password should be empty or None for key credentials
        self.assertFalse(cred.password)
        self.assertEqual(cred.description, "Read-only SSH key.")

    def test_credential_form_clears_private_key_initial_on_edit(self):
        """Ensure the private key is cleared on edit."""
        credential = Credential.objects.create(
            credential_name="KeyCred",
            user=self.user,
            username="admin",
            private_key="PRIVATE",
            credential_type=Credential.CREDENTIAL_TYPE_KEY,
        )
        form = CredentialForm(instance=credential)
        self.assertEqual(form.fields["private_key"].initial, "")
        self.assertEqual(
            form.fields["credential_type"].initial,
            Credential.CREDENTIAL_TYPE_KEY,
        )

    def test_credential_form_requires_password_for_password_type(self):
        """Ensure a password is required for a password credential."""
        form_data = {
            "credential_name": "Admin",
            "credential_type": Credential.CREDENTIAL_TYPE_PASSWORD,
            "user": self.user.id,
            "username": "admin",
            "password": "",
        }
        form = CredentialForm(data=form_data)
        form.fields["password"].required = False
        self.assertFalse(form.is_valid())
        self.assertIn("Password is required.", form.errors["password"])

    def test_credential_form_rejects_invalid_type(self):
        """Ensure the form rejects an invalid credential type."""
        form_data = {
            "credential_name": "Admin",
            "credential_type": "invalid",
            "user": self.user.id,
            "username": "admin",
            "password": "password",
        }
        form = CredentialForm(data=form_data)
        form.fields["credential_type"].choices = [
            *form.fields["credential_type"].choices,
            ("invalid", "Invalid"),
        ]
        self.assertFalse(form.is_valid())
        self.assertIn("Invalid credential type selected.", form.non_field_errors())

    def test_description_widget_is_single_line_input(self):
        """Ensure the credential description renders as a single-line input."""
        form = CredentialForm()
        self.assertIsInstance(form.fields["description"].widget, django_forms.TextInput)


class TestBastionHostForm(TestCase):
    """Test suite for the `BastionHostForm`."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            email="testuser@example.com",
            username="testuser@example.com",
        )

    def test_valid_bastion_host_form(self):
        """Ensure a valid bastion host form passes validation."""
        form_data = {
            "hostname": "bastion.example.com",
            "user": self.user.id,
            "port": 22,
            "description": "Main bastion for corp network.",
        }
        form = BastionHostForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["description"],
            "Main bastion for corp network.",
        )

    def test_invalid_bastion_host_form_blank_hostname(self):
        """Ensure a form with a blank hostname fails validation."""
        form_data = {
            "hostname": "",
            "user": self.user.id,
            "port": 22,
        }
        form = BastionHostForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_bastion_host_form_blank_port(self):
        """Ensure a form with a blank port fails validation."""
        form_data = {
            "hostname": "bastion.example.com",
            "user": self.user.id,
            "port": "",
        }
        form = BastionHostForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_bastion_host_form_hostname_too_long(self):
        """Ensure a form with a hostname exceeding the maximum length fails validation."""
        field = "a" * 256
        form_data = {
            "hostname": field,
            "user": self.user.id,
            "port": 22,
        }
        form = BastionHostForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_bastion_host_model_accepts_description(self):
        """Ensure the bastion host model persists description text."""
        host = BastionHost.objects.create(
            hostname="bastion.example.com",
            user=self.user,
            port=22,
            description="Fallback bastion in us-east-1.",
        )
        self.assertEqual(host.description, "Fallback bastion in us-east-1.")

    def test_description_widget_is_single_line_input(self):
        """Ensure the bastion description renders as a single-line input."""
        form = BastionHostForm()
        self.assertIsInstance(form.fields["description"].widget, django_forms.TextInput)


class TestTargetHostForm(TestCase):
    """Test suite for the `TargetHostForm`."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            email="testuser@example.com",
            username="testuser@example.com",
        )

    def test_valid_target_host_form(self):
        """Ensure a valid target host form passes validation."""
        form_data = {
            "hostname": "target.example.com",
            "user": self.user.id,
            "port": 22,
            "description": "Primary workload host.",
        }
        form = TargetHostForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["description"], "Primary workload host.")

    def test_invalid_target_host_form_blank_hostname(self):
        """Ensure a form with a blank hostname fails validation."""
        form_data = {
            "hostname": "",
            "user": self.user.id,
            "port": 22,
        }
        form = TargetHostForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_target_host_form_blank_port(self):
        """Ensure a form with a blank port fails validation."""
        form_data = {
            "hostname": "target.example.com",
            "user": self.user.id,
            "port": "",
        }
        form = TargetHostForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_invalid_target_host_form_hostname_too_long(self):
        """Ensure a form with a hostname exceeding the maximum length fails validation."""
        field = "a" * 256
        form_data = {
            "hostname": field,
            "user": self.user.id,
            "port": 22,
        }
        form = TargetHostForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_target_host_model_accepts_description(self):
        """Ensure the target host model persists description text."""
        host = TargetHost.objects.create(
            hostname="target.example.com",
            user=self.user,
            port=22,
            description="Analytics node in staging.",
        )
        self.assertEqual(host.description, "Analytics node in staging.")

    def test_description_widget_is_single_line_input(self):
        """Ensure the target host description renders as a single-line input."""
        form = TargetHostForm()
        self.assertIsInstance(form.fields["description"].widget, django_forms.TextInput)


class TestTargetHostGroupForm(TestCase):
    """Test suite for the `TargetHostGroupForm`."""

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            email="groupforms@example.com",
            username="groupforms@example.com",
        )
        self.hosts = [
            factories.create_target_host(user=self.user),
            factories.create_target_host(user=self.user),
        ]

    def test_valid_target_host_group_form(self):
        """Ensure a valid target host group form passes validation."""
        form_data = {
            "name": "Frontend cluster",
            "description": "Public entry points.",
            "target_hosts": [host.id for host in self.hosts],
        }
        form = TargetHostGroupForm(data=form_data)

        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["name"], "Frontend cluster")

    def test_blank_name_fails_validation(self):
        """Ensure the form enforces a name."""
        form = TargetHostGroupForm(data={"name": "", "target_hosts": []})
        self.assertFalse(form.is_valid())

    def test_target_hosts_field_uses_checkbox_widget(self):
        """Ensure the form renders host selection as checkboxes."""
        form = TargetHostGroupForm()
        self.assertIsInstance(
            form.fields["target_hosts"].widget,
            django_forms.CheckboxSelectMultiple,
        )

    def test_description_widget_is_single_line_input(self):
        """Ensure the group description renders as a single-line input."""
        form = TargetHostGroupForm()
        self.assertIsInstance(form.fields["description"].widget, django_forms.TextInput)


class CredentialFormFieldTests(TestCase):
    """Validate credential form field rendering and attributes."""

    def test_private_key_placeholder_present(self):
        """Ensure the private key field renders a helpful placeholder."""
        form = CredentialForm()
        placeholder = form.fields["private_key"].widget.attrs.get("placeholder")
        self.assertEqual(
            placeholder,
            (
                "-----BEGIN OPENSSH PRIVATE KEY-----\n"
                "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtz\n"
                "c2gtZWQyNTUxOaAAACB2hZ2p3t5p9P3qVt0uXoS9cbY0W2pVJx6cWrgFxZ0bxgAA\n"
                "...\n"
                "W2pVJx6cWrgFxZ0bxgAAAEBX8H2HkT0DfJX6mGsbqfVbYyFPrwja4n2lXrmqTYqP\n"
                "-----END OPENSSH PRIVATE KEY-----"
            ),
        )

    def test_description_fields_use_half_width(self):
        """Ensure credential description input uses half-width styling."""
        form = CredentialForm()
        classes = form.fields["description"].widget.attrs.get("class", "")
        self.assertIn("w-1/2", classes)


class TestLlmApiForm(TestCase):
    """Test suite for the `LlmApiForm`."""

    # These tests hit protected helpers and remain verbose to cover many branches.

    def setUp(self):
        """Set up the test case."""
        self.user = factories.create_user(
            email="testuser@example.com",
            username="testuser@example.com",
        )
        self.openai_data = {
            "provider": LlmApi.PROVIDER_OPENAI,
            "base_url": "https://api.example.com/v1",
            "api_key": "supersecretapikey",
            "description": "LLM provider for regression tests.",
        }

    def test_openai_form_requires_base_url(self):
        """Ensure the OpenAI form requires a base URL."""
        form = LlmApiForm(data={**self.openai_data, "base_url": ""})
        self.assertFalse(form.is_valid())

    def test_openai_form_requires_api_key(self):
        """Ensure the OpenAI form requires an API key."""
        form = LlmApiForm(data={**self.openai_data, "api_key": ""})
        self.assertFalse(form.is_valid())

    def test_openai_form_valid(self):
        """Ensure a valid OpenAI form passes validation."""
        form = LlmApiForm(data=self.openai_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["description"],
            "LLM provider for regression tests.",
        )

    def test_llm_api_model_accepts_description(self):
        """Ensure the LlmApi model persists description text."""
        llm = LlmApi.objects.create(
            user=self.user,
            base_url="https://api.example.com/v1",
            api_key="supersecretapikey",
            provider=LlmApi.PROVIDER_OPENAI,
            description="Default OpenAI-compatible endpoint.",
        )
        self.assertEqual(llm.description, "Default OpenAI-compatible endpoint.")

    def test_bedrock_default_chain_requires_region_and_model(self):
        """Ensure the Bedrock default chain requires a region and model."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
        }
        form = LlmApiForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_bedrock_default_chain_rejects_access_keys(self):
        """Ensure the Bedrock default chain rejects access keys."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
            "aws_access_key_id": "AKIA123",
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_bedrock_access_keys_require_secret(self):
        """Ensure Bedrock access keys require a secret."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-west-2",
            "bedrock_model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ACCESS_KEYS,
            "aws_access_key_id": "AKIA123",
            "aws_secret_access_key": "",
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_bedrock_access_keys_valid(self):
        """Ensure a valid Bedrock access key form passes validation."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-west-2",
            "bedrock_model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ACCESS_KEYS,
            "aws_access_key_id": "AKIA123",
            "aws_secret_access_key": "secret",
        }
        form = LlmApiForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_bedrock_assume_role_requires_role(self):
        """Ensure Bedrock assume role requires a role."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-west-2",
            "bedrock_model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
            "aws_role_arn": "",
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_bedrock_assume_role_forbids_access_keys(self):
        """Ensure Bedrock assume role forbids access keys."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-west-2",
            "bedrock_model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
            "aws_role_arn": "arn:aws:iam::123456789012:role/Test",
            "aws_access_key_id": "AKIA123",
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_bedrock_assume_role_populates_session_name(self):
        """Ensure missing session names default to the Simplectl identifier."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-west-2",
            "bedrock_model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
            "aws_role_arn": "arn:aws:iam::123456789012:role/BedrockRole",
            "aws_role_session_name": "",
        }
        form = LlmApiForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["aws_role_session_name"],
            "simplectl-session",
        )

    def test_bedrock_assume_role_respects_custom_session_name(self):
        """Ensure explicit session names are preserved."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-west-2",
            "bedrock_model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
            "aws_role_arn": "arn:aws:iam::123456789012:role/BedrockRole",
            "aws_role_session_name": "custom-session",
        }
        form = LlmApiForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["aws_role_session_name"], "custom-session")

    def test_default_generation_config_must_be_object(self):
        """Ensure the default generation config is an object."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
            "default_generation_config": "[]",
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())

    def test_default_generation_config_parses_json(self):
        """Ensure the default generation config is parsed from JSON."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "base_url": "",
            "api_key": "",
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
            "default_generation_config": '{"max_tokens": 1024}',
        }
        form = LlmApiForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["default_generation_config"],
            {"max_tokens": 1024},
        )

    def test_default_generation_config_rejects_invalid_json(self):
        """Ensure invalid JSON inputs bubble an error."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
            "default_generation_config": '{"max_tokens": 1024',
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn("valid JSON", form.errors["default_generation_config"][0])

    def test_normalize_generation_config_records_error_on_invalid_json(self):
        """Ensure invalid JSON strings are rejected by the helper."""
        form = LlmApiForm()
        form.cleaned_data = {}
        result = form._normalize_generation_config('{"max_tokens": 1024')
        self.assertIsNone(result)
        self.assertIn("default_generation_config", form._errors)

    def test_normalize_generation_config_requires_mapping(self):
        """Ensure lists are rejected in favour of JSON objects."""
        form = LlmApiForm()
        form.cleaned_data = {}
        result = form._normalize_generation_config(["invalid"])
        self.assertIsNone(result)
        self.assertIn("default_generation_config", form._errors)

    def test_normalize_generation_config_handles_blank_string(self):
        """Ensure blank strings normalise to None."""
        form = LlmApiForm()
        result = form._normalize_generation_config("   ")
        self.assertIsNone(result)

    def test_normalize_generation_config_rejects_json_array_string(self):
        """Ensure JSON arrays are rejected in favour of objects."""
        form = LlmApiForm()
        form.cleaned_data = {}
        result = form._normalize_generation_config("[1, 2]")
        self.assertIsNone(result)
        self.assertIn("default_generation_config", form._errors)

    def test_normalize_generation_config_returns_dict_when_valid(self):
        """Ensure valid JSON objects are returned unchanged."""
        form = LlmApiForm()
        result = form._normalize_generation_config('{"max_tokens": 256}')
        self.assertEqual(result, {"max_tokens": 256})

    def test_save_preserves_api_key_on_edit(self):
        """Ensure the API key is preserved on edit."""
        instance = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_OPENAI,
            base_url="https://api.example.com/v1",
            api_key="original",
        )
        form = LlmApiForm(
            data={
                "provider": LlmApi.PROVIDER_OPENAI,
                "base_url": "https://api.example.com/v1",
                "api_key": "",
            },
            instance=instance,
        )
        self.assertTrue(form.is_valid())
        saved = form.save()
        self.assertEqual(saved.api_key, "original")

    def test_save_preserves_secret_access_key_on_edit(self):
        """Ensure the secret access key is preserved on edit."""
        instance = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_BEDROCK,
            base_url="",
            api_key="",
            aws_region="us-east-1",
            bedrock_model_id="anthropic.claude-3-haiku-20240307-v1:0",
            aws_auth_method=LlmApi.AWS_AUTH_ACCESS_KEYS,
            aws_access_key_id="AKIA123",
            aws_secret_access_key="secret",
        )
        form = LlmApiForm(
            data={
                "provider": LlmApi.PROVIDER_BEDROCK,
                "aws_region": "us-east-1",
                "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
                "aws_auth_method": LlmApi.AWS_AUTH_ACCESS_KEYS,
                "aws_access_key_id": "AKIA123",
                "aws_secret_access_key": "",
            },
            instance=instance,
        )
        self.assertTrue(form.is_valid())
        saved = form.save()
        self.assertEqual(saved.aws_secret_access_key, "secret")

    def test_edit_form_initializes_stored_generation_config(self):
        """Ensure the generation config is initialized on edit."""
        instance = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_OPENAI,
            base_url="https://api.example.com/v1",
            api_key="key",
            default_generation_config={"temperature": 0.1},
        )
        form = LlmApiForm(instance=instance)
        self.assertEqual(
            form.initial["default_generation_config"],
            {"temperature": 0.1},
        )

    def test_save_updates_secrets_when_provided(self):
        """Ensure entering new secrets overwrites stored values."""
        instance = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_OPENAI,
            base_url="https://api.example.com/v1",
            api_key="old",
        )
        form = LlmApiForm(
            data={
                "provider": LlmApi.PROVIDER_OPENAI,
                "base_url": "https://api.other.com/v1",
                "api_key": "updated",
            },
            instance=instance,
        )
        self.assertTrue(form.is_valid())
        saved = form.save()
        self.assertEqual(saved.api_key, "updated")

    def test_save_updates_bedrock_secret_when_provided(self):
        """Ensure new Bedrock secrets replace stored values."""
        instance = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_BEDROCK,
            aws_region="us-east-1",
            bedrock_model_id="anthropic.claude-3-haiku-20240307-v1:0",
            aws_auth_method=LlmApi.AWS_AUTH_ACCESS_KEYS,
            aws_access_key_id="AKIA123",
            aws_secret_access_key="original",
        )
        form = LlmApiForm(
            data={
                "provider": LlmApi.PROVIDER_BEDROCK,
                "aws_region": "us-east-1",
                "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
                "aws_auth_method": LlmApi.AWS_AUTH_ACCESS_KEYS,
                "aws_access_key_id": "AKIA123",
                "aws_secret_access_key": "updated",
            },
            instance=instance,
        )
        self.assertTrue(form.is_valid())
        saved = form.save()
        self.assertEqual(saved.aws_secret_access_key, "updated")

    def test_save_creates_new_llm_api_instance(self):
        """Ensure saving a new form persists the object."""
        form = LlmApiForm(data=self.openai_data)
        self.assertTrue(form.is_valid())
        form.instance.user = self.user
        form.instance.pk = None
        saved = form.save()
        self.assertIsNotNone(saved.pk)
        self.assertEqual(saved.api_key, "supersecretapikey")

    def test_save_commit_false_skips_secret_preservation(self):
        """Ensure commit=False returns an unsaved object without touching secrets."""
        form = LlmApiForm(data=self.openai_data)
        self.assertTrue(form.is_valid())
        form.instance.user = self.user
        obj = form.save(commit=False)
        self.assertTrue(obj._state.adding)
        self.assertEqual(obj.api_key, "supersecretapikey")

    def test_invalid_provider_adds_error(self):
        """Ensure an invalid provider adds an error."""
        form = LlmApiForm(
            data={
                "provider": "unknown",
                "base_url": "https://api.example.com",
                "api_key": "key",
            },
        )
        form.fields["provider"].choices = [
            *form.fields["provider"].choices,
            ("unknown", "Unknown"),
        ]
        self.assertFalse(form.is_valid())
        self.assertIn("Invalid provider.", form.errors["provider"])

    def test_is_creation_property_handles_unsaved_and_saved_instances(self):
        """Ensure the is_creation property reflects instance state."""
        form = LlmApiForm(data=self.openai_data)
        self.assertTrue(form.is_creation)
        unsaved_instance = LlmApi(user=self.user, provider=LlmApi.PROVIDER_OPENAI)
        form_with_unsaved = LlmApiForm(instance=unsaved_instance)
        self.assertTrue(form_with_unsaved.is_creation)
        saved_instance = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_OPENAI,
            base_url="https://api.example.com/v1",
        )
        form_with_saved = LlmApiForm(instance=saved_instance)
        self.assertFalse(form_with_saved.is_creation)

    def test_is_creation_handles_missing_instance_and_state(self):
        """Ensure the helper copes with missing instance metadata."""
        form = LlmApiForm()
        form.instance = None
        self.assertTrue(form._is_creation())
        self.assertTrue(form.is_creation)

        form = LlmApiForm()
        delattr(form, "instance")
        self.assertTrue(form._is_creation())

        form = LlmApiForm()
        form.instance = SimpleNamespace(pk=None)
        self.assertTrue(form._is_creation())
        self.assertTrue(form.is_creation)
        form.instance = SimpleNamespace(pk="fake")
        self.assertFalse(form._is_creation())
        self.assertFalse(form.is_creation)

    def test_bedrock_missing_region_and_model_raise_errors(self):
        """Ensure missing region and model for Bedrock raise errors."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn("AWS Region is required for Bedrock.", form.errors["aws_region"])
        self.assertIn(
            "Bedrock model ID is required for Bedrock.",
            form.errors["bedrock_model_id"],
        )

    def test_bedrock_model_id_format_validation(self):
        """Ensure the Bedrock model ID format is validated."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_region": "us-east-1",
            "bedrock_model_id": "invalid",
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn("Model ID looks invalid", form.errors["bedrock_model_id"][0])

    def test_invalid_bedrock_auth_method_sets_error(self):
        """Ensure an invalid Bedrock auth method sets an error."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": "unsupported",
        }
        form = LlmApiForm(data=form_data)
        form.fields["aws_auth_method"].choices = [
            *form.fields["aws_auth_method"].choices,
            ("unsupported", "Unsupported"),
        ]
        self.assertFalse(form.is_valid())
        self.assertIn("Invalid AWS auth method.", form.errors["aws_auth_method"])

    def test_access_keys_missing_fields_and_forbidden_values(self):
        """Ensure access keys have the required fields and no forbidden values."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ACCESS_KEYS,
            "aws_profile_name": "profile",
            "aws_role_arn": "arn:aws:iam::123:role/test",
            "aws_external_id": "external",
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn(
            "AWS Access Key ID is required for Access keys auth method.",
            form.errors["aws_access_key_id"],
        )
        self.assertIn(
            "AWS Secret Access Key is required for Access keys auth method.",
            form.errors["aws_secret_access_key"],
        )
        for field_name in ["aws_profile_name", "aws_role_arn", "aws_external_id"]:
            self.assertIn(
                "Do not supply this field when using Access keys auth method.",
                form.errors[field_name],
            )

    def test_assume_role_sets_default_session_name(self):
        """Ensure assume role sets a default session name."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_region": "us-east-1",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
        }
        form = LlmApiForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.cleaned_data["aws_role_session_name"],
            "simplectl-session",
        )
        self.assertIn(
            "AWS Role ARN is required for Assume role auth method.",
            form.errors["aws_role_arn"],
        )

    def test_assume_role_defaults_session_name_on_valid_submission(self):
        """Ensure valid assume-role submissions auto-populate the session name."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_region": "us-west-2",
            "bedrock_model_id": "anthropic.claude-3-haiku-20240307-v1:0",
            "aws_auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
            "aws_role_arn": "arn:aws:iam::123456789012:role/BedrockRole",
            "aws_role_session_name": "",
        }
        form = LlmApiForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["aws_role_session_name"],
            "simplectl-session",
        )

    def test_string_fields_are_trimmed_and_lowercased(self):
        """Ensure string fields are trimmed and lowercased."""
        form_data = {
            "provider": LlmApi.PROVIDER_BEDROCK,
            "aws_region": "  US-EAST-1  ",
            "bedrock_model_id": " anthropic.claude-3-haiku-20240307-v1:0 ",
            "aws_auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
        }
        form = LlmApiForm(data=form_data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["aws_region"], "us-east-1")
        self.assertEqual(
            form.cleaned_data["bedrock_model_id"],
            "anthropic.claude-3-haiku-20240307-v1:0",
        )

    def test_string_normalization_ignores_non_string_values(self):
        """Ensure non-string entries are left untouched during normalization."""
        form = LlmApiForm()
        cleaned = {
            "description": 123,
            "aws_region": None,
            "aws_access_key_id": None,
        }

        form._normalize_string_fields(cleaned)

        self.assertEqual(cleaned["description"], 123)
        self.assertIsNone(cleaned["aws_region"])
        self.assertIsNone(cleaned["aws_access_key_id"])

    def test_is_creation_behavior(self):
        """Ensure the form exposes creation state via the public attribute."""
        creation_form = LlmApiForm()
        self.assertTrue(creation_form.is_creation)

        editing_instance = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_OPENAI,
            base_url="https://api.example.com/v1",
            api_key="key",
        )
        editing_form = LlmApiForm(instance=editing_instance)
        self.assertFalse(editing_form.is_creation)

    def test_description_widget_is_single_line_input(self):
        """Ensure the LLM API description renders as a single-line input."""
        form = LlmApiForm()
        self.assertIsInstance(form.fields["description"].widget, django_forms.TextInput)


class DescriptionWidthTests(TestCase):
    """Ensure description fields across object forms use half-width styling."""

    def test_description_widgets_include_half_width_class(self):
        """Verify description widgets use w-1/2 across object forms."""
        forms_and_fields = [
            (CredentialForm(), "description"),
            (BastionHostForm(), "description"),
            (TargetHostForm(), "description"),
            (TargetHostGroupForm(), "description"),
            (SecurityProfileForm(), "description"),
            (LlmApiForm(), "description"),
        ]
        for form, field_name in forms_and_fields:
            with self.subTest(form=form.__class__.__name__):
                classes = form.fields[field_name].widget.attrs.get("class", "")
                self.assertIn("w-1/2", classes)
