# Path: simplectl/tests_legacy/test_ssherlock_server_services_credit_ledger.py
# Description: Validate credit ledger service handles wallet and transaction lifecycles.
"""Tests for the credit ledger service supporting wallet and transaction flows."""

from unittest import mock

from django.test import TestCase
from simplectl_server import constants
from simplectl_server.models import CreditTransaction
from simplectl_server.services import credit_ledger
from tests import factories


class CreditLedgerServiceTests(TestCase):
    """Ensure the credit ledger service keeps wallet balances consistent."""

    def setUp(self):
        """Create a user and baseline job used across tests."""
        self.user = factories.create_user(
            email="ledger@example.com",
            username="ledger@example.com",
        )
        self.job = factories.create_job(user=self.user)

    def test_credit_wallet_creates_transaction_record(self):
        """Ensure manual credits increase balance and log a credit transaction."""
        wallet = credit_ledger.get_or_create_wallet(self.user)
        starting_balance = wallet.balance
        credit_ledger.credit_wallet(
            user=self.user,
            amount=5,
            reason="Manual top-up",
        )

        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, starting_balance + 5)
        transactions = list(wallet.transactions.all())
        self.assertEqual(len(transactions), 1)
        self.assertEqual(
            transactions[0].transaction_type,
            CreditTransaction.TransactionType.CREDIT_ADJUSTMENT,
        )
        self.assertEqual(transactions[0].amount, 5)
        self.assertIsNone(transactions[0].job)

    def test_debit_for_command_requires_sufficient_balance(self):
        """Ensure command debits fail without funds and succeed once credited."""
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = 0
        wallet.save(update_fields=["balance"])
        with self.assertRaises(credit_ledger.InsufficientCreditsError):
            credit_ledger.debit_for_command(self.job, command="ls")

        credit_ledger.credit_wallet(
            user=self.user,
            amount=constants.COMMAND_CREDIT_COST,
            reason="Seed funds",
        )
        transaction = credit_ledger.debit_for_command(self.job, command="ls")

        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, 0)
        self.assertEqual(transaction.job, self.job)
        self.assertEqual(transaction.amount, constants.COMMAND_CREDIT_COST)
        self.assertEqual(
            transaction.transaction_type,
            CreditTransaction.TransactionType.COMMAND_DEBIT,
        )

    def test_debit_for_command_blocks_double_charge(self):
        """Ensure sequential command debits stop at zero balance."""
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = 1
        wallet.save(update_fields=["balance"])

        credit_ledger.debit_for_command(self.job, command="ls")
        with self.assertRaises(credit_ledger.InsufficientCreditsError):
            credit_ledger.debit_for_command(self.job, command="ls")

        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, 0)
        self.assertEqual(
            CreditTransaction.objects.filter(
                transaction_type=CreditTransaction.TransactionType.COMMAND_DEBIT,
            ).count(),
            1,
        )

    def test_debit_for_command_handles_optimistic_concurrency_failure(self):
        """Raise insufficient credits when the atomic debit is lost to a race."""
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = constants.COMMAND_CREDIT_COST
        wallet.save(update_fields=["balance"])

        update_calls = iter([0])

        def fake_update(*_args, **_kwargs):
            return next(update_calls)

        with mock.patch(
            "simplectl_server.services.credit_ledger.UserWallet.objects.filter",
            autospec=True,
        ) as mock_filter:
            mock_filter.return_value.update = fake_update
            with self.assertRaises(credit_ledger.InsufficientCreditsError):
                credit_ledger.debit_for_command(self.job, command="ls")

        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, constants.COMMAND_CREDIT_COST)

    def test_debit_for_command_falls_back_when_row_lock_not_supported(self):
        """Use non-locking wallet access when the backend does not support row locks."""
        wallet = credit_ledger.get_or_create_wallet(self.user)
        wallet.balance = constants.COMMAND_CREDIT_COST
        wallet.save(update_fields=["balance"])

        with (
            mock.patch(
                "simplectl_server.services.credit_ledger.lock_wallet_for_user",
                side_effect=credit_ledger.NotSupportedError(),
            ),
        ):
            transaction = credit_ledger.debit_for_command(self.job, command="ls")

        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, 0)
        self.assertEqual(transaction.job, self.job)

    def test_get_or_create_wallet_seeds_starter_credits(self):
        """Ensure brand-new wallets include the default starter credits."""
        wallet = credit_ledger.get_or_create_wallet(self.user)
        self.assertEqual(wallet.balance, 25)

    def test_calculate_job_batch_cost_scales_linearly(self):
        """Ensure the helper reports aggregate costs for multiple jobs."""
        self.assertEqual(credit_ledger.calculate_job_batch_cost(0), 0)
        self.assertEqual(
            credit_ledger.calculate_job_batch_cost(3),
            3 * constants.MIN_JOB_START_CREDITS,
        )

    def test_calculate_job_batch_cost_rejects_negative_values(self):
        """Ensure negative job counts raise a descriptive error."""
        with self.assertRaisesRegex(ValueError, "Job count must be non-negative"):
            credit_ledger.calculate_job_batch_cost(-5)

    def test_wallet_info_caps_negative_balances(self):
        """Ensure wallet info never reports negative job or command counts."""
        wallet_info = credit_ledger.WalletInfo(
            balance=-10,
            cost_per_job=constants.MIN_JOB_START_CREDITS,
            cost_per_command=constants.COMMAND_CREDIT_COST,
        )
        self.assertEqual(wallet_info.max_jobs, 0)
        self.assertEqual(wallet_info.max_commands, 0)

    def test_wallet_info_reports_positive_job_capacity(self):
        """Ensure wallet summaries expose the number of runnable jobs."""
        wallet_info = credit_ledger.WalletInfo(
            balance=250,
            cost_per_job=25,
            cost_per_command=5,
        )
        self.assertEqual(wallet_info.max_jobs, 10)

    def test_trim_command_sanitizes_multiline_input(self):
        """Ensure command snippets collapse whitespace and truncate long inputs."""
        multi_line_command = " ls -la\nrm -rf /tmp\n" + "a" * 200
        snippet = credit_ledger._trim_command(multi_line_command)
        self.assertNotIn("\\n", snippet)
        self.assertTrue(snippet.startswith("ls -la rm -rf /tmp"))
        self.assertTrue(snippet.endswith("..."))
        self.assertLessEqual(len(snippet), 80)

    def test_wallet_info_zero_costs_produce_zero_capacity(self):
        """Ensure a zero cost per unit always yields zero capacity."""
        wallet_info = credit_ledger.WalletInfo(
            balance=100,
            cost_per_job=0,
            cost_per_command=constants.COMMAND_CREDIT_COST,
        )
        self.assertEqual(wallet_info.max_jobs, 0)
        zero_command_cost_info = credit_ledger.WalletInfo(
            balance=100,
            cost_per_job=constants.MIN_JOB_START_CREDITS,
            cost_per_command=0,
        )
        self.assertEqual(zero_command_cost_info.max_commands, 0)

    def test_validate_positive_amount_rejects_non_positive_values(self):
        """Ensure helper rejects attempts to credit or debit non-positive amounts."""
        with self.assertRaisesRegex(
            ValueError,
            "Credit amounts must be positive integers.",
        ):
            credit_ledger._validate_positive_amount(0)
