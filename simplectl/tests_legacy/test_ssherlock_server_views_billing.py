# Path: simplectl/tests_legacy/test_ssherlock_server_views_billing.py
# Description: Validate billing checkout view renders packs and processes purchases.
"""Test the billing checkout UI and purchase flows."""

from unittest import mock

from django.test import TestCase
from django.urls import reverse
from simplectl_server.services import billing, credit_ledger
from tests import factories


class TestBillingCheckoutView(TestCase):
    """Ensure the billing checkout endpoint supports purchasing credit packs."""

    def setUp(self):
        """Create a user and store canonical endpoints for convenience."""
        self.user = factories.create_user(email="checkout@example.com")
        self.url = reverse("billing_checkout")
        self.wallet = credit_ledger.get_or_create_wallet(self.user)

    def test_checkout_requires_authentication(self):
        """Verify anonymous visitors are redirected to login with a next param."""
        response = self.client.get(self.url)
        login_url = reverse("login")
        self.assertRedirects(
            response,
            f"{login_url}?next={self.url}",
            fetch_redirect_response=False,
        )

    def test_checkout_renders_available_credit_packs(self):
        """Ensure the checkout page shows all configured packs and wallet summary."""
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "billing_checkout.html")
        packs = billing.list_credit_packs()
        self.assertGreaterEqual(len(packs), 1)
        context_packs = response.context["credit_packs"]
        self.assertEqual(
            [pack.id for pack in context_packs],
            [pack.id for pack in packs],
        )
        wallet_summary = response.context["wallet_summary"]
        self.wallet.refresh_from_db()
        self.assertEqual(wallet_summary.balance, self.wallet.balance)
        content = response.content.decode("utf-8")
        self.assertIn(packs[0].name, content)
        self.assertIn(str(packs[0].credits), content)

    def test_checkout_successfully_purchases_a_pack(self):
        """Ensure posting the form credits the wallet and displays confirmation."""
        self.wallet.balance = 0
        self.wallet.save(update_fields=["balance"])
        pack = billing.list_credit_packs()[0]
        self.client.force_login(self.user)
        post_data = {
            "pack_id": pack.id,
            "payment_reference": "CHARGE-12345",
            "terms_agreed": "on",
        }
        response = self.client.post(self.url, data=post_data)
        self.assertRedirects(response, self.url, fetch_redirect_response=False)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, pack.credits)
        transaction = self.wallet.transactions.first()
        self.assertIsNotNone(transaction)
        self.assertIn(pack.name, transaction.description)
        self.assertEqual(transaction.amount, pack.credits)
        follow_response = self.client.get(self.url)
        self.assertIn("Added", follow_response.content.decode("utf-8"))

    def test_checkout_rejects_invalid_pack_identifier(self):
        """Ensure unknown pack identifiers fail validation."""
        self.client.force_login(self.user)
        post_data = {
            "pack_id": "unknown-pack",
            "payment_reference": "ORDER-1",
            "terms_agreed": "on",
        }
        response = self.client.post(self.url, data=post_data)
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("Selected credit pack is unavailable.", form.errors["pack_id"])

    def test_checkout_requires_accepting_terms(self):
        """Ensure buyers must acknowledge the billing terms."""
        pack = billing.list_credit_packs()[0]
        self.client.force_login(self.user)
        response = self.client.post(
            self.url,
            data={
                "pack_id": pack.id,
                "payment_reference": "ORDER-2",
            },
        )
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn(
            "Confirm the billing terms before purchasing credits.",
            form.errors["terms_agreed"],
        )

    def test_checkout_success_message_only_surfaces_once(self):
        """Ensure the success toast disappears after the first page view."""
        pack = billing.list_credit_packs()[0]
        self.client.force_login(self.user)
        response = self.client.post(
            self.url,
            data={
                "pack_id": pack.id,
                "payment_reference": "ORDER-3",
                "terms_agreed": "on",
            },
            follow=True,
        )

        message_text = (
            f"Added {pack.credits} credits to your wallet via the {pack.name} pack."
        )
        content = response.content.decode("utf-8")
        self.assertIn(message_text, content)

        repeat_response = self.client.get(self.url)
        self.assertNotIn(message_text, repeat_response.content.decode("utf-8"))

    def test_checkout_handles_unknown_pack_from_service(self):
        """Surface an error when the billing service cannot resolve the pack."""
        pack = billing.list_credit_packs()[0]
        self.client.force_login(self.user)
        with mock.patch(
            "simplectl_server.views.billing.billing.get_credit_pack",
            side_effect=billing.UnknownCreditPackError(pack.id),
        ):
            response = self.client.post(
                self.url,
                data={
                    "pack_id": pack.id,
                    "payment_reference": "ORDER-unknown",
                    "terms_agreed": "on",
                },
            )
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("Selected credit pack is unavailable.", form.errors["pack_id"])
