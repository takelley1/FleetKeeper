# Path: simplectl/tests_legacy/test_ssherlock_server_encryption.py
# Description: Validate encryption helper behaviors for edge-case inputs.
"""Exercise encryption helpers for empty, invalid, and round-trip values."""

from unittest import mock

from django.test import SimpleTestCase, override_settings
from simplectl_server import encryption


class EncryptionHelperTests(SimpleTestCase):
    """Cover encrypt/decrypt edge cases."""

    def test_encrypt_secret_returns_empty_for_blank_values(self):
        """Return an empty string when no content is provided."""
        self.assertEqual(encryption.encrypt_secret(None), "")
        self.assertEqual(encryption.encrypt_secret(""), "")

    @override_settings(SECRET_KEY="test-secret-key")
    def test_decrypt_secret_returns_plaintext_on_invalid_token(self):
        """Return the original value when ciphertext cannot be decrypted."""
        self.assertEqual(encryption.decrypt_secret("not-encrypted"), "not-encrypted")

    @override_settings(SECRET_KEY="another-secret")
    def test_decrypt_secret_returns_empty_for_blank_values(self):
        """Return an empty string when decrypting blank inputs."""
        self.assertEqual(encryption.decrypt_secret(None), "")
        self.assertEqual(encryption.decrypt_secret(""), "")

    def test_encrypt_and_decrypt_skip_cipher_on_blank_values(self):
        """Ensure blank values short-circuit without invoking the cipher."""
        with mock.patch("simplectl_server.encryption._get_cipher") as mock_cipher:
            self.assertEqual(encryption.encrypt_secret(None), "")
            self.assertEqual(encryption.decrypt_secret(""), "")
        mock_cipher.assert_not_called()
