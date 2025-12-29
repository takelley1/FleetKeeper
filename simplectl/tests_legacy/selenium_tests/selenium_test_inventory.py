# Path: simplectl/tests_legacy/selenium_tests/selenium_test_inventory.py
# Description: Validate Selenium CRUD flows for credentials, LLM APIs, bastion hosts, and targets.
"""Inventory management Selenium tests."""

from __future__ import annotations

import json
import unittest

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions
from simplectl_server.models import (
    BastionHost,
    Credential,
    LlmApi,
    TargetHost,
)
from tests.selenium_tests import locators
from tests.selenium_tests.base import (
    SELENIUM_AVAILABLE,
    BaseSeleniumTestCase,
    _new_unique,
)


@unittest.skipUnless(SELENIUM_AVAILABLE, "Selenium is not available")
class InventoryTests(BaseSeleniumTestCase):
    """Cover CRUD flows for credentials, LLM APIs, bastion hosts, and target hosts."""

    def test_crud_credentials(self) -> None:
        """Test CRUD operations for credentials."""
        self._login_via_ui(self.username, self.password)

        self.go("/add/credential")
        credential_name = _new_unique("test-cred")
        self.type(By.NAME, "credential_name", credential_name)
        self.click_locator(locators.CREDENTIAL_TYPE_PASSWORD_RADIO)
        self.wait.until(
            expected_conditions.visibility_of_element_located((By.ID, "password-block"))
        )
        self.type(By.NAME, "username", "testuser")
        password_value = "10s10sd10ssssssjdh011adksasjdk"
        self.type(By.NAME, "password", password_value)
        self.wait_for_input_value(By.NAME, "password", password_value)
        self.click_locator(locators.add_submit_locator("credential"))
        self.wait.until(expected_conditions.url_contains("/credential_list"))
        self.assert_text_present(credential_name)

        self.click_row_by_text(credential_name)
        updated_name = f"{credential_name}-edited"
        self.type(By.NAME, "credential_name", updated_name)
        self.type(By.NAME, "password", password_value)
        self.wait_for_input_value(By.NAME, "password", password_value)
        self.type(By.NAME, "password", "testpass")
        self.click_locator(locators.edit_submit_locator("credential"))
        self.wait.until(expected_conditions.url_contains("/credential_list"))
        self.assert_text_present(updated_name)

        credential_id = Credential.objects.get(credential_name=updated_name).id
        self.click_locator(locators.delete_button_locator("credential", credential_id))
        self.click_locator(locators.CONFIRMATION_CONFIRM)
        self.wait_for_text_absent(updated_name)

    def test_crud_llm_apis(self) -> None:
        """Test CRUD operations for LLM APIs."""
        self._login_via_ui(self.username, self.password)

        self.go("/add/llm_api")
        base_url = _new_unique("https://api.example.com/v1")
        self.type(By.NAME, "base_url", base_url)
        self.type(By.NAME, "api_key", "testkey")
        self.click_locator(locators.add_submit_locator("llm_api"))
        self.wait.until(expected_conditions.url_contains("/llm_api_list"))
        self.assert_text_present(base_url)

        self.click_row_by_text(base_url)
        updated_base_url = f"{base_url}-edited"
        self.type(By.NAME, "base_url", updated_base_url)
        self.click_locator(locators.edit_submit_locator("llm_api"))
        self.wait.until(expected_conditions.url_contains("/llm_api_list"))
        self.assert_text_present(updated_base_url)

        llm_api_id = LlmApi.objects.get(base_url=updated_base_url).id
        self.click_locator(locators.delete_button_locator("llm_api", llm_api_id))
        self.click_locator(locators.CONFIRMATION_CONFIRM)
        self.wait_for_text_absent(updated_base_url)

    def test_crud_bastion_hosts(self) -> None:
        """Test CRUD operations for bastion hosts."""
        self._login_via_ui(self.username, self.password)

        self.go("/add/bastion_host")
        hostname = _new_unique("bastion.example.com")
        self.type(By.NAME, "hostname", hostname)
        self.type(By.NAME, "port", "22")
        self.click_locator(locators.add_submit_locator("bastion_host"))
        self.wait.until(expected_conditions.url_contains("/bastion_host_list"))
        self.assert_text_present(hostname)

        self.click_row_by_text(hostname)
        updated_hostname = f"{hostname}-edited"
        self.type(By.NAME, "hostname", updated_hostname)
        self.click_locator(locators.edit_submit_locator("bastion_host"))
        self.wait.until(expected_conditions.url_contains("/bastion_host_list"))
        self.assert_text_present(updated_hostname)

        bastion_id = BastionHost.objects.get(hostname=updated_hostname).id
        self.click_locator(locators.delete_button_locator("bastion_host", bastion_id))
        self.click_locator(locators.CONFIRMATION_CONFIRM)
        self.wait_for_text_absent(updated_hostname)

    def test_crud_target_hosts(self) -> None:
        """Test CRUD operations for target hosts."""
        self._login_via_ui(self.username, self.password)

        self.go("/add/target_host")
        hostname = _new_unique("target.example.com")
        self.type(By.NAME, "hostname", hostname)
        self.type(By.NAME, "port", "22")
        self.click_locator(locators.add_submit_locator("target_host"))
        self.wait.until(expected_conditions.url_contains("/target_host_list"))
        self.assert_text_present(hostname)

        self.click_row_by_text(hostname)
        updated_hostname = f"{hostname}-edited"
        self.type(By.NAME, "hostname", updated_hostname)
        self.click_locator(locators.edit_submit_locator("target_host"))
        self.wait.until(expected_conditions.url_contains("/target_host_list"))
        self.assert_text_present(updated_hostname)

        target_id = TargetHost.objects.get(hostname=updated_hostname).id
        self.click_locator(locators.delete_button_locator("target_host", target_id))
        self.click_locator(locators.CONFIRMATION_CONFIRM)
        self.wait_for_text_absent(updated_hostname)

    def test_add_llm_api_bedrock_variants(self) -> None:
        """Create Bedrock LLM APIs for each AWS auth method."""
        self._login_new_user("bedrock-user")
        default_config = {"temperature": 0.2, "max_tokens": 4096}
        profile_name = "default-profile"
        access_config = {"temperature": 0.1, "top_p": 0.9}
        assume_config = {"temperature": 0.3, "max_output_tokens": 1024}

        variants = [
            {
                "base_url": _new_unique("https://bedrock-default.example.com"),
                "region": "us-east-1",
                "model_id": "anthropic.claude-3-haiku-20240307-v1:0",
                "endpoint_url": "https://bedrock.us-east-1.amazonaws.com",
                "version": "bedrock-2023-05-31",
                "generation_config": default_config,
                "auth_method": LlmApi.AWS_AUTH_DEFAULT_CHAIN,
                "extra_inputs": {"aws_profile_name": profile_name},
                "expected_fields": {"aws_profile_name": profile_name},
                "json_fields": {"default_generation_config": default_config},
            },
            {
                "base_url": _new_unique("https://bedrock-keys.example.com"),
                "region": "us-west-2",
                "model_id": "anthropic.claude-3-sonnet-20240229-v1:0",
                "endpoint_url": "https://bedrock.us-west-2.amazonaws.com",
                "version": "bedrock-2023-06-01",
                "generation_config": access_config,
                "auth_method": LlmApi.AWS_AUTH_ACCESS_KEYS,
                "extra_inputs": {
                    "aws_access_key_id": "AKIAIOSFODNN7EXAMPLE",
                    "aws_secret_access_key": "abc123secret",
                    "aws_session_token": "session-token-value",
                },
                "expected_fields": {
                    "aws_access_key_id": "AKIAIOSFODNN7EXAMPLE",
                    "aws_secret_access_key": "",
                    "aws_session_token": "session-token-value",
                    "aws_profile_name": "",
                },
                "json_fields": {"default_generation_config": access_config},
            },
            {
                "base_url": _new_unique("https://bedrock-role.example.com"),
                "region": "us-east-2",
                "model_id": "anthropic.claude-3-opus-20240229-v1:0",
                "endpoint_url": "https://bedrock.us-east-2.amazonaws.com",
                "version": "bedrock-2023-07-15",
                "generation_config": assume_config,
                "auth_method": LlmApi.AWS_AUTH_ASSUME_ROLE,
                "extra_inputs": {
                    "aws_role_arn": "arn:aws:iam::111122223333:role/SherlockRole",
                    "aws_role_session_name": "bedrock-session",
                    "aws_external_id": "external-123",
                },
                "expected_fields": {
                    "aws_role_arn": "arn:aws:iam::111122223333:role/SherlockRole",
                    "aws_role_session_name": "bedrock-session",
                    "aws_external_id": "external-123",
                    "aws_access_key_id": "",
                    "aws_profile_name": "",
                },
                "json_fields": {"default_generation_config": assume_config},
            },
        ]

        for variant in variants:
            self._create_bedrock_variant(**variant)

    def test_credential_form_blank_password_ui(self) -> None:
        """Submitting credential form without password shows the correct error."""
        self._login_via_ui(self.username, self.password)

        self.go("/credential_list")
        self.click_locator(locators.add_link_locator("credential"))
        self.type(By.NAME, "credential_name", "ui-test-no-pw")
        self.type(By.NAME, "username", "ubuntu")
        password_field = self.wait.until(
            expected_conditions.presence_of_element_located((By.NAME, "password")),
        )
        password_field.clear()

        self.click_locator(locators.add_submit_locator("credential"))
        error_element = self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.XPATH, "//*[contains(., 'Password is required')]"),
            ),
        )
        self.assertIn("Password is required", error_element.text)

    def test_credential_form_blank_key_ui(self) -> None:
        """Submitting credential form without private key shows the correct error."""
        self._login_via_ui(self.username, self.password)

        self.go("/credential_list")
        self.click_locator(locators.add_link_locator("credential"))
        self.click_locator(locators.CREDENTIAL_TYPE_KEY_RADIO)
        self.type(By.NAME, "credential_name", "ui-test-no-key")
        self.type(By.NAME, "username", "ubuntu")
        private_key_field = self.wait.until(
            expected_conditions.presence_of_element_located((By.NAME, "private_key")),
        )
        private_key_field.clear()

        self.click_locator(locators.add_submit_locator("credential"))
        error_element = self.wait.until(
            expected_conditions.presence_of_element_located(
                (By.XPATH, "//*[contains(., 'Private key is required')]"),
            ),
        )
        self.assertIn("Private key is required", error_element.text)

    # ----- Bedrock helpers -----

    def _create_bedrock_variant(
        self,
        *,
        base_url: str,
        region: str,
        model_id: str,
        endpoint_url: str,
        version: str,
        generation_config: dict,
        auth_method: str,
        extra_inputs: dict,
        expected_fields: dict,
        json_fields: dict,
    ) -> None:
        self._open_add_llm_api_form()
        self._fill_bedrock_common_fields(
            base_url,
            region,
            model_id,
            endpoint_url=endpoint_url,
            anthropic_version=version,
            generation_config=json.dumps(generation_config),
        )
        self._select_bedrock_auth(auth_method)
        self._wait_for_fragment_idle()

        for field_name, value in extra_inputs.items():
            self.type(By.NAME, field_name, value)

        self._submit_llm_api_form()
        self.wait.until(expected_conditions.url_contains("/llm_api_list"))
        self.assert_text_present(base_url)

        self.click_row_by_text(base_url)
        self.wait.until(expected_conditions.url_contains("/edit/llm_api"))

        for field_name, expected_value in expected_fields.items():
            self._assert_field_value(field_name, expected_value)

        for textarea_name, expected_json in json_fields.items():
            self._assert_textarea_json(textarea_name, expected_json)

        self.click_locator(locators.edit_submit_locator("llm_api"))
        self.wait.until(expected_conditions.url_contains("/llm_api_list"))

    def _open_add_llm_api_form(self) -> None:
        self.go("/llm_api_list")
        self.click_locator(locators.add_link_locator("llm_api"))
        self.wait.until(expected_conditions.url_contains("/add/llm_api"))

    def _fill_bedrock_common_fields(
        self,
        base_url: str,
        region: str,
        model_id: str,
        *,
        endpoint_url: str,
        anthropic_version: str,
        generation_config: str,
    ) -> None:
        self.type(By.NAME, "base_url", base_url)
        self.click(By.CSS_SELECTOR, "input[name='provider'][value='bedrock']")
        self._wait_for_fragment_idle()
        self.type(By.NAME, "aws_region", region)
        self.type(By.NAME, "bedrock_model_id", model_id)
        self.type(By.NAME, "aws_endpoint_url", endpoint_url)
        self.type(By.NAME, "bedrock_anthropic_version", anthropic_version)
        self.type(By.NAME, "default_generation_config", generation_config)

    def _select_bedrock_auth(self, auth_method: str) -> None:
        selector = f"input[name='aws_auth_method'][value='{auth_method}']"
        self.wait.until(
            expected_conditions.element_to_be_clickable((By.CSS_SELECTOR, selector))
        )
        self._wait_for_fragment_idle()
        radio = self.driver.find_element(By.CSS_SELECTOR, selector)
        changed = self.driver.execute_script(
            (
                "const el = arguments[0];"
                "if (!el) { return false; }"
                "if (el.tagName === 'INPUT' && el.type === 'radio') {"
                "  el.checked = true;"
                "  el.dispatchEvent(new Event('change', {bubbles: true}));"
                "  return true;"
                "}"
                "return false;"
            ),
            radio,
        )
        if not changed:
            self.click(By.CSS_SELECTOR, selector)
        self._wait_for_fragment_idle()
        section_selector = (
            f"div[data-auth-section='{auth_method}']"
            if auth_method != LlmApi.AWS_AUTH_DEFAULT_CHAIN
            else "div[data-auth-section='default_chain']"
        )
        self.wait.until(
            expected_conditions.visibility_of_element_located(
                (By.CSS_SELECTOR, section_selector)
            ),
        )

    def _submit_llm_api_form(self) -> None:
        self.click_locator(locators.add_submit_locator("llm_api"))
        self.wait.until(expected_conditions.url_contains("/llm_api_list"))
