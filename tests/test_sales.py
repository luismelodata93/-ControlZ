from tests.test_base import BaseTestCase

from database.connection import get_connection
from database.sales import (
    create_sale,
    get_all_sales,
    get_sale_by_id,
    cancel_sale,
)
from database.shifts import open_shift
from database.financial_accounts import (
    create_financial_account,
    get_financial_account_by_id,
)


class TestSales(BaseTestCase):

    def setUp(self):
        super().setUp()

        self.shift = open_shift(
            shift_date="2026-12-21",
            shift_type="morning",
            opening_cash=50000,
        )
        self.shift_id = self.shift["id"]

        connection = get_connection()

        try:
            product = connection.execute(
                """
                SELECT id, sale_price
                FROM products
                WHERE is_active = 1
                  AND product_type = 'product'
                LIMIT 1
                """
            ).fetchone()

            self.product_id = product["id"]
            self.product_price = product["sale_price"]

            connection.execute(
                """
                INSERT INTO inventory (
                    product_id,
                    stock_quantity,
                    minimum_stock
                )
                VALUES (?, 100, 5)
                """,
                (self.product_id,),
            )

            person_id = connection.execute(
                """
                INSERT INTO persons (
                    document_type,
                    document_number,
                    person_type,
                    first_name,
                    last_name
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                ("CC", "222222222", "natural", "Cliente", "General"),
            ).lastrowid

            self.customer_id = connection.execute(
                """
                INSERT INTO third_parties (
                    person_id,
                    is_customer,
                    is_supplier
                )
                VALUES (?, 1, 0)
                """,
                (person_id,),
            ).lastrowid

            connection.commit()

        finally:
            connection.close()

        self.account_id = create_financial_account(
            "Caja principal",
            "cash",
            0,
        )

    def create_test_sale(self):
        return create_sale(
            items=[
                {
                    "product_id": self.product_id,
                    "quantity": 2,
                }
            ],
            shift_id=self.shift_id,
            payments=[
                {
                    "account_id": self.account_id,
                    "payment_method": "cash",
                    "amount": self.product_price * 2,
                }
            ],
            third_party_id=self.customer_id,
        )

    def get_stock(self):
        connection = get_connection()
        try:
            result = connection.execute(
                """
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = ?
                """,
                (self.product_id,),
            ).fetchone()

            return result["stock_quantity"]
        finally:
            connection.close()

    def test_create_sale(self):
        sale_id = self.create_test_sale()
        result = get_sale_by_id(sale_id)

        self.assertIsNotNone(result)
        self.assertEqual(result["sale"]["status"], "paid")
        self.assertEqual(result["sale"]["shift_id"], self.shift_id)
        self.assertEqual(len(result["details"]), 1)
        self.assertEqual(len(result["payments"]), 1)
        self.assertEqual(result["payments"][0]["account_id"], self.account_id)
        self.assertEqual(result["payments"][0]["shift_id"], self.shift_id)

    def test_sale_number_generation(self):
        first_sale = self.create_test_sale()
        second_sale = self.create_test_sale()

        first = get_sale_by_id(first_sale)
        second = get_sale_by_id(second_sale)

        self.assertEqual(first["sale"]["sale_number"], "DR00001")
        self.assertEqual(second["sale"]["sale_number"], "DR00002")

    def test_sale_calculation(self):
        sale_id = self.create_test_sale()
        result = get_sale_by_id(sale_id)

        expected_total = self.product_price * 2

        self.assertEqual(result["sale"]["subtotal"], expected_total)
        self.assertEqual(result["sale"]["total"], expected_total)

    def test_partial_payment(self):
        sale_id = create_sale(
            items=[
                {
                    "product_id": self.product_id,
                    "quantity": 2,
                }
            ],
            shift_id=self.shift_id,
            payments=[
                {
                    "account_id": self.account_id,
                    "payment_method": "cash",
                    "amount": self.product_price,
                }
            ],
            third_party_id=self.customer_id,
        )

        result = get_sale_by_id(sale_id)
        self.assertEqual(result["sale"]["status"], "partial")

    def test_pending_sale(self):
        sale_id = create_sale(
            items=[
                {
                    "product_id": self.product_id,
                    "quantity": 1,
                }
            ],
            shift_id=self.shift_id,
            payments=[],
            third_party_id=self.customer_id,
        )

        result = get_sale_by_id(sale_id)
        self.assertEqual(result["sale"]["status"], "pending")

    def test_reject_payment_above_total(self):
        with self.assertRaises(ValueError):
            create_sale(
                items=[
                    {
                        "product_id": self.product_id,
                        "quantity": 1,
                    }
                ],
                shift_id=self.shift_id,
                payments=[
                    {
                        "account_id": self.account_id,
                        "payment_method": "cash",
                        "amount": self.product_price + 1000,
                    }
                ],
                third_party_id=self.customer_id,
            )

        self.assertEqual(len(get_all_sales()), 0)

    def test_sale_decreases_inventory(self):
        initial_stock = self.get_stock()
        self.create_test_sale()
        self.assertEqual(self.get_stock(), initial_stock - 2)

    def test_sale_registers_financial_income(self):
        self.create_test_sale()
        account = get_financial_account_by_id(self.account_id)
        self.assertEqual(account["current_balance"], self.product_price * 2)

    def test_reject_sale_without_stock(self):
        with self.assertRaises(ValueError):
            create_sale(
                items=[
                    {
                        "product_id": self.product_id,
                        "quantity": 101,
                    }
                ],
                shift_id=self.shift_id,
                payments=[],
                third_party_id=self.customer_id,
            )

        self.assertEqual(len(get_all_sales()), 0)
        self.assertEqual(self.get_stock(), 100)

    def test_reject_sale_with_closed_shift(self):
        from database.shifts import close_shift

        close_shift(
            shift_id=self.shift_id,
            closing_cash=50000,
            expected_cash=50000,
        )

        with self.assertRaises(ValueError):
            create_sale(
                items=[
                    {
                        "product_id": self.product_id,
                        "quantity": 1,
                    }
                ],
                shift_id=self.shift_id,
                payments=[],
                third_party_id=self.customer_id,
            )

        self.assertEqual(len(get_all_sales()), 0)

    def test_cancel_sale(self):
        sale_id = self.create_test_sale()
        result = cancel_sale(sale_id)

        self.assertTrue(result)
        self.assertEqual(len(get_all_sales()), 0)
        self.assertEqual(len(get_all_sales(include_cancelled=True)), 1)

    def test_cancel_sale_restores_inventory(self):
        initial_stock = self.get_stock()
        sale_id = self.create_test_sale()
        cancel_sale(sale_id)
        self.assertEqual(self.get_stock(), initial_stock)

    def test_cancel_sale_reverses_income(self):
        sale_id = self.create_test_sale()
        cancel_sale(sale_id)
        account = get_financial_account_by_id(self.account_id)
        self.assertEqual(account["current_balance"], 0)

    def test_get_sale_by_id(self):
        sale_id = self.create_test_sale()
        result = get_sale_by_id(sale_id)
        self.assertEqual(result["sale"]["id"], sale_id)

    def test_sale_uses_default_customer(self):
        sale_id = create_sale(
            items=[
                {
                    "product_id": self.product_id,
                    "quantity": 1,
                }
            ],
            shift_id=self.shift_id,
            payments=[
                {
                    "account_id": self.account_id,
                    "payment_method": "cash",
                    "amount": self.product_price,
                }
            ],
        )

        result = get_sale_by_id(sale_id)
        self.assertEqual(result["sale"]["third_party_id"], self.customer_id)


if __name__ == "__main__":
    import unittest
    unittest.main()