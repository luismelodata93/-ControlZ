from tests.test_base import BaseTestCase

from database.financial_accounts import (
    create_financial_account,
    get_financial_account_by_id,
)
from database.shifts import open_shift, close_shift
from database.connection import get_connection
from database.expenses import (
    create_expense,
    get_all_expenses,
    get_expense_by_id,
    cancel_expense,
)


class TestExpenses(BaseTestCase):

    def setUp(self):
        super().setUp()

        # Usuario de prueba requerido por la auditoría de operaciones.
        # El context manager de sqlite3 confirma/revierte transacciones, pero
        # no cierra la conexión; por eso se cierra explícitamente.
        connection = get_connection()
        try:
            cursor = connection.execute(
                """
                INSERT INTO users (username, password_hash, role, is_active)
                VALUES (?, ?, ?, 1)
                """,
                ("auxiliar_test", "test_hash", "admin"),
            )
            connection.commit()
            self.user_id = cursor.lastrowid
        finally:
            connection.close()

        self.account_id = create_financial_account(
            "Caja principal",
            "cash",
            1000000,
        )

        self.shift = open_shift(
            shift_date="2026-12-21",
            shift_type="morning",
            opening_cash=50000,
        )
        self.shift_id = self.shift["id"]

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
        self.assertIsNone(expense["shift_id"])
        self.assertEqual(account["current_balance"], 850000)

    def test_create_expense_associated_with_open_shift(self):
        expense_id = create_expense(
            account_id=self.account_id,
            category="Transporte",
            description="Mensajería del turno",
            amount=25000,
            shift_id=self.shift_id,
        )

        expense = get_expense_by_id(expense_id)

        self.assertEqual(expense["shift_id"], self.shift_id)

    def test_create_expense_for_closed_shift(self):
        close_shift(
            shift_id=self.shift_id,
            closing_cash=50000,
            expected_cash=50000,
        )

        expense_id = create_expense(
            account_id=self.account_id,
            category="Transporte",
            description="Gasto registrado después del cierre",
            amount=25000,
            shift_id=self.shift_id,
        )

        expense = get_expense_by_id(expense_id)
        account = get_financial_account_by_id(self.account_id)

        self.assertIsNotNone(expense)
        self.assertEqual(expense["shift_id"], self.shift_id)
        self.assertEqual(expense["amount"], 25000)
        self.assertEqual(expense["status"], "paid")
        self.assertEqual(len(get_all_expenses()), 1)
        self.assertEqual(account["current_balance"], 975000)

    def test_get_all_expenses(self):
        create_expense(
            self.account_id,
            "Arriendo",
            "Pago mensual",
            300000,
        )

        expenses = get_all_expenses()

        self.assertEqual(len(expenses), 1)

    def test_get_expenses_by_shift(self):
        create_expense(
            account_id=self.account_id,
            category="Transporte",
            description="Gasto del turno",
            amount=20000,
            shift_id=self.shift_id,
        )

        create_expense(
            account_id=self.account_id,
            category="Administración",
            description="Gasto general",
            amount=30000,
        )

        expenses = get_all_expenses(shift_id=self.shift_id)

        self.assertEqual(len(expenses), 1)
        self.assertEqual(expenses[0]["shift_id"], self.shift_id)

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

        result = cancel_expense(expense_id, self.user_id, "Registro de gasto de prueba incorrecto")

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

        cancel_expense(
            expense_id,
            self.user_id,
            "Anulación inicial para validar doble anulación",
        )
        second_result = cancel_expense(
            expense_id,
            self.user_id,
            "Intento de segunda anulación",
        )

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
