# Path: simplectl/tests_legacy/test_ssherlock_server_forms_billing.py
# Description: Validate billing-related form behaviours and input requirements.
"""Tests for billing forms that collect credit purchase details."""

from django.test import TestCase
from simplectl_server.forms import PurchaseCreditsForm
from simplectl_server.services.billing import CreditPack


class PurchaseCreditsFormTests(TestCase):
    """Ensure PurchaseCreditsForm enforces constructor contracts and choices."""

    def test_requires_credit_pack_catalog(self):
        """Ensure credit pack metadata must be supplied."""
        with self.assertRaisesRegex(ValueError, "credit_packs must be provided"):
            PurchaseCreditsForm()

    def test_populates_pack_choices_from_catalog(self):
        """Ensure pack choices surface the name and credit count."""
        packs = [
            CreditPack(
                id="starter",
                name="Starter Pack",
                description="Entry credits.",
                credits=25,
                price_cents=1900,
            ),
            CreditPack(
                id="scale",
                name="Scale Pack",
                description="Scale credits.",
                credits=100,
                price_cents=5900,
            ),
        ]
        form = PurchaseCreditsForm(credit_packs=packs)

        self.assertEqual(
            form.fields["pack_id"].choices,
            [
                ("starter", "Starter Pack (25 credits)"),
                ("scale", "Scale Pack (100 credits)"),
            ],
        )
