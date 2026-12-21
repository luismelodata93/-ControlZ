from tests.test_base import BaseTestCase

from database.financial_accounts import (
    create_financial_account,
    get_all_financial_accounts,
    get_financial_account_by_id,
    deactivate_financial_account,
    register_financial_movement,
    get_financial_movements,
)


class TestFinancialAccounts(BaseTestCase):

    def test_create_financial_account(self):
        account_id = create_financial_account(
            "Caja principal",
            "cash",
            500000,
        )

        account = get_financial_account_by_id(account_id)

        self.assertEqual(account["account_name"], "Caja principal")
        self.assertEqual(account["opening_balance"], 500000)
        self.assertEqual(account["current_balance"], 500000)

    def test_get_all_financial_accounts(self):
        create_financial_account(
            "Bancolombia",
            "bank",
            1000000,
        )

        accounts = get_all_financial_accounts()

        self.assertEqual(len(accounts), 1)

    def test_register_income(self):
        account_id = create_financial_account(
            "Caja principal",
            "cash",
            500000,
        )

        new_balance = register_financial_movement(
            account_id,
            "income",
            200000,
        )

        self.assertEqual(new_balance, 700000)

    def test_register_expense(self):
        account_id = create_financial_account(
            "Caja principal",
            "cash",
            500000,
        )

        new_balance = register_financial_movement(
            account_id,
            "expense",
            150000,
        )

        self.assertEqual(new_balance, 350000)

    def test_reject_expense_without_balance(self):
        account_id = create_financial_account(
            "Caja principal",
            "cash",
            100000,
        )

        with self.assertRaises(ValueError):
            register_financial_movement(
                account_id,
                "expense",
                200000,
            )

    def test_get_financial_movements(self):
        account_id = create_financial_account(
            "Caja principal",
            "cash",
            500000,
        )

        register_financial_movement(
            account_id,
            "income",
            100000,
        )

        movements = get_financial_movements(
            account_id=account_id,
        )

        self.assertEqual(len(movements), 1)
        self.assertEqual(movements[0]["movement_type"], "income")

    def test_deactivate_financial_account(self):
        account_id = create_financial_account(
            "Caja principal",
            "cash",
            500000,
        )

        result = deactivate_financial_account(account_id)

        self.assertTrue(result)

        account = get_financial_account_by_id(account_id)

        self.assertEqual(account["is_active"], 0)


if __name__ == "__main__":
    import unittest
    unittest.main()