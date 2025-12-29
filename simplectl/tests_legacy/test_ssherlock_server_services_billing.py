# Path: simplectl/tests_legacy/test_ssherlock_server_services_billing.py
# Description: Exercise billing service helpers for pack lookups and metadata.
"""Tests for billing helpers powering the credit purchase UI."""

from django.test import TestCase
from simplectl_server.services import billing


class BillingServicesTests(TestCase):
    """Ensure billing helpers surface readable pack info."""

    def test_get_credit_pack_unknown_id_raises(self) -> None:
        """Ensure invalid pack identifiers raise descriptive errors."""
        with self.assertRaisesRegex(ValueError, "Unknown credit pack id"):
            billing.get_credit_pack("does-not-exist")

    def test_credit_pack_price_display_formats_usd(self) -> None:
        """Ensure the USD formatter includes cents and commas."""
        pack = billing.CreditPack(
            id="ops",
            name="Operations",
            description="Scaled operations",
            credits=500,
            price_cents=123456,
        )

        self.assertEqual(pack.price_display, "$1,234.56")
