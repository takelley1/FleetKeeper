# Path: simplectl/tests_legacy/test_ssherlock_server_services_llm_api_config.py
# Description: Validate LLM API configuration helpers and runner payload assembly.
"""Tests for llm_api_config service helpers."""

from django.test import TestCase, override_settings
from simplectl_server.models import LlmApi
from simplectl_server.services import llm_api_config
from tests import factories


class LlmApiConfigTests(TestCase):
    """Ensure LLM configuration helpers expose expected data."""

    def setUp(self):
        """Create a reusable user for LLM API objects."""
        self.user = factories.create_user(
            username="llm@example.com",
            email="llm@example.com",
        )

    @override_settings(
        GLOBAL_LLM_API_CONFIG={
            "provider": "openai",
            "base_url": "https://global.example.com",
            "api_key": "token",
        },
    )
    def test_get_global_llm_api_config_returns_copy(self):
        """Ensure global LLM config is defensive-copied."""
        config = llm_api_config.get_global_llm_api_config()
        config["api_key"] = "mutated"

        refreshed = llm_api_config.get_global_llm_api_config()

        self.assertEqual(refreshed["api_key"], "token")

    @override_settings(GLOBAL_LLM_API_CONFIG=None)
    def test_describe_llm_defaults_to_dash_when_unconfigured(self):
        """Ensure describe_llm returns a placeholder when no config exists."""
        self.assertEqual(llm_api_config.describe_llm(None), "-")

    @override_settings(GLOBAL_LLM_API_CONFIG={"base_url": "https://admin.example.com"})
    def test_describe_llm_prefers_base_url_then_provider(self):
        """Ensure describe_llm follows base_url then provider precedence."""
        self.assertEqual(llm_api_config.describe_llm(None), "https://admin.example.com")

        with override_settings(
            GLOBAL_LLM_API_CONFIG={"provider": "anthropic", "api_key": "secret"},
        ):
            self.assertEqual(llm_api_config.describe_llm(None), "anthropic")

    @override_settings(GLOBAL_LLM_API_CONFIG={"api_key": "admin"})
    def test_describe_llm_handles_admin_managed_placeholder(self):
        """Ensure describe_llm returns a generic label when config is opaque."""
        self.assertEqual(llm_api_config.describe_llm(None), "Administrator managed")

    def test_build_runner_payload_includes_bedrock_attributes(self):
        """Ensure bedrock LLMs surface all required payload fields."""
        llm_api = LlmApi.objects.create(
            user=self.user,
            provider=LlmApi.PROVIDER_BEDROCK,
            aws_region="us-east-1",
            bedrock_model_id="anthropic.claude-v2",
            aws_endpoint_url="https://bedrock.us-east-1.amazonaws.com",
            aws_auth_method=LlmApi.AWS_AUTH_ASSUME_ROLE,
            aws_role_arn="arn:aws:iam::123456789012:role/bedrock",
            aws_role_session_name="session",
            aws_external_id="ext",
            default_generation_config={"temperature": 0.2},
        )

        payload = llm_api_config.build_runner_payload(llm_api)

        self.assertEqual(payload["llm_api_provider"], LlmApi.PROVIDER_BEDROCK)
        self.assertEqual(payload["bedrock_model_id"], "anthropic.claude-v2")
        self.assertEqual(payload["aws_region"], "us-east-1")
        self.assertEqual(
            payload["aws_endpoint_url"],
            "https://bedrock.us-east-1.amazonaws.com",
        )
        self.assertEqual(payload["aws_auth_method"], LlmApi.AWS_AUTH_ASSUME_ROLE)
        self.assertEqual(
            payload["aws_role_arn"],
            "arn:aws:iam::123456789012:role/bedrock",
        )
        self.assertEqual(payload["aws_role_session_name"], "session")
        self.assertEqual(payload["aws_external_id"], "ext")
        self.assertEqual(payload["default_generation_config"], {"temperature": 0.2})
