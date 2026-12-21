from tests.test_base import BaseTestCase

from database.financial_accounts import (
    create_financial_account,
    get_financial_account_by_id,
)
from database.expenses import (
    create_expense,
    get_all_expenses,
    get_expense_by_id,
    cancel_expense,
)


class TestExpenses(BaseTestCase):

    def setUp(self):
        super().setUp()

        self.account_id = create_financial_account(
            "Caja principal",
            "cash",
            1000000,
        )

    def test_create_expense(self):
        expense_id = create_expense(
            account_id=self.account_id,
            category="Servicios públicos",
            description="Pago de energía",
            amount=150000,
        )

        expense = get_expense_by_id(expense_id)
        account = get_financial_account_by_id(self.account_id)

        self.assertIsNotNone(expense)
        self.assertEqual(expense["expense_number"], "EG00001")
        self.assertEqual(expense["amount"], 150000)
        self.assertEqual(expense["status"], "paid")
        self.assertEqual(account["current_balance"], 850000)

    def test_get_all_expenses(self):
        create_expense(
            self.account_id,
            "Arriendo",
            "Pago mensual",
            300000,
        )

        expenses = get_all_expenses()

        self.assertEqual(len(expenses), 1)

    def test_reject_expense_without_sufficient_balance(self):
        with self.assertRaises(ValueError):
            create_expense(
                self.account_id,
                "Compras",
                "Compra de materiales",
                1500000,
            )

        self.assertEqual(len(get_all_expenses()), 0)

        account = get_financial_account_by_id(self.account_id)
        self.assertEqual(account["current_balance"], 1000000)

    def test_cancel_expense(self):
        expense_id = create_expense(
            self.account_id,
            "Transporte",
            "Combustible",
            100000,
        )

        result = cancel_expense(expense_id)

        expense = get_expense_by_id(expense_id)
        account = get_financial_account_by_id(self.account_id)

        self.assertTrue(result)
        self.assertEqual(expense["status"], "cancelled")
        self.assertEqual(account["current_balance"], 1000000)

    def test_prevent_double_cancellation(self):
        expense_id = create_expense(
            self.account_id,
            "Alimentación",
            "Compra de alimentos",
            50000,
        )

        cancel_expense(expense_id)
        second_result = cancel_expense(expense_id)

        account = get_financial_account_by_id(self.account_id)

        self.assertFalse(second_result)
        self.assertEqual(account["current_balance"], 1000000)

    def test_expense_number_generation(self):
        first_id = create_expense(
            self.account_id,
            "Servicios",
            "Primer gasto",
            10000,
        )

        second_id = create_expense(
            self.account_id,
            "Servicios",
            "Segundo gasto",
            20000,
        )

        first = get_expense_by_id(first_id)
        second = get_expense_by_id(second_id)

        self.assertEqual(first["expense_number"], "EG00001")
        self.assertEqual(second["expense_number"], "EG00002")


if __name__ == "__main__":
    import unittest
    unittest.main()