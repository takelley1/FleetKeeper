# Path: simplectl/tests/test_utils.py
# Description: Validate Simplectl utility helpers.
"""Tests for Simplectl utility helpers."""

from django.test import SimpleTestCase
from simplectl_server import utils


class UtilityTests(SimpleTestCase):
    """Exercise utility helper functions."""

    def test_hash_and_verify_token(self) -> None:
        """Hash tokens deterministically and verify them."""
        token_hash = utils.hash_token("token-value")
        self.assertTrue(utils.verify_token("token-value", token_hash))
        self.assertFalse(utils.verify_token("wrong", token_hash))

    def test_generate_enrollment_token(self) -> None:
        """Return a plaintext token and its derived metadata."""
        plaintext, token_hash, prefix = utils.generate_enrollment_token()

        self.assertTrue(plaintext)
        self.assertTrue(token_hash)
        self.assertEqual(prefix, plaintext[: len(prefix)])

    def test_job_signature_round_trip(self) -> None:
        """Sign payloads and verify signatures."""
        payload = {"id": "job-1", "type": "run_command"}
        secret = utils.hash_token("token-value")
        signature = utils.sign_job_spec(payload, secret)

        self.assertTrue(utils.verify_job_signature(payload, signature, secret))
        self.assertFalse(utils.verify_job_signature(payload, "bad", secret))

    def test_object_helpers(self) -> None:
        """Expose the configured model/form mapping and table configs."""
        model_class, form_class = utils.get_model_form_config("host")
        table_config = utils.get_object_table_config("host")

        self.assertIn("Host", utils.get_object_pretty_name("host"))
        self.assertIsNotNone(model_class)
        self.assertIsNotNone(form_class)
        self.assertIn("column_headers", table_config)

    def test_invalid_job_signature_error(self) -> None:
        """Instantiate the invalid signature error."""
        error = utils.InvalidJobSignatureError()
        self.assertIn("Invalid job signature", str(error))
