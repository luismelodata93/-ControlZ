from tests.test_base import BaseTestCase

from database.persons import create_person
from database.third_parties import create_third_party
from database.financial_accounts import (
    create_financial_account,
    get_financial_account_by_id,
    get_financial_movements,
)
from database.inventory import initialize_inventory, get_inventory_by_product
from database.purchases import (
    create_purchase_draft,
    confirm_purchase,
    get_purchase_by_id,
    get_all_purchases,
)


class TestPurchases(BaseTestCase):

    def setUp(self):
        super().setUp()

        initialize_inventory()

        person_id = create_person(
            document_type="CC",
            document_number="987654321",
            person_type="natural",
            first_name="Carlos",
            last_name="Proveedor",
            phone="3001234567",
        )

        self.supplier_id = create_third_party(
            person_id=person_id,
            is_customer=False,
            is_supplier=True,
        )

        self.account_id = create_financial_account(
            "Caja principal",
            "cash",
            1000000,
        )

        self.product_id = 1

        self.items = [
            {
                "product_id": self.product_id,
                "quantity": 2,
                "unit_cost": 100000,
            }
        ]

    def create_purchase(self, payment_condition):
        return create_purchase_draft(
            third_party_id=self.supplier_id,
            invoice_number="FAC-001",
            items=self.items,
            payment_condition=payment_condition,
        )

    def test_confirm_cash_purchase(self):
        purchase_id = self.create_purchase("cash")

        result = confirm_purchase(
            purchase_id,
            payments=[
                {
                    "account_id": self.account_id,
                    "payment_method": "cash",
                    "amount": 200000,
                }
            ],
        )

        purchase = get_purchase_by_id(purchase_id)
        account = get_financial_account_by_id(self.account_id)
        movements = get_financial_movements(
            account_id=self.account_id,
            movement_type="expense",
        )

        self.assertTrue(result)
        self.assertEqual(purchase["purchase"]["status"], "confirmed")
        self.assertEqual(account["current_balance"], 800000)
        self.assertEqual(len(purchase["payments"]), 1)
        self.assertEqual(len(movements), 1)

    def test_confirm_credit_purchase(self):
        purchase_id = self.create_purchase("credit")

        result = confirm_purchase(purchase_id)

        purchase = get_purchase_by_id(purchase_id)
        account = get_financial_account_by_id(self.account_id)

        self.assertTrue(result)
        self.assertEqual(purchase["purchase"]["status"], "confirmed")
        self.assertEqual(len(purchase["payments"]), 0)
        self.assertEqual(account["current_balance"], 1000000)

    def test_confirm_partial_purchase(self):
        purchase_id = self.create_purchase("partial")

        confirm_purchase(
            purchase_id,
            payments=[
                {
                    "account_id": self.account_id,
                    "payment_method": "cash",
                    "amount": 50000,
                }
            ],
        )

        purchase = get_purchase_by_id(purchase_id)
        account = get_financial_account_by_id(self.account_id)

        self.assertEqual(purchase["purchase"]["status"], "confirmed")
        self.assertEqual(len(purchase["payments"]), 1)
        self.assertEqual(account["current_balance"], 950000)

    def test_reject_cash_purchase_without_payment(self):
        purchase_id = self.create_purchase("cash")

        with self.assertRaises(ValueError):
            confirm_purchase(purchase_id)

        purchase = get_purchase_by_id(purchase_id)
        self.assertEqual(purchase["purchase"]["status"], "draft")

    def test_reject_partial_payment_equal_to_total(self):
        purchase_id = self.create_purchase("partial")

        with self.assertRaises(ValueError):
            confirm_purchase(
                purchase_id,
                payments=[
                    {
                        "account_id": self.account_id,
                        "payment_method": "cash",
                        "amount": 200000,
                    }
                ],
            )

        purchase = get_purchase_by_id(purchase_id)
        self.assertEqual(purchase["purchase"]["status"], "draft")

    def test_reject_expense_without_sufficient_balance(self):
        purchase_id = self.create_purchase("cash")

        with self.assertRaises(ValueError):
            confirm_purchase(
                purchase_id,
                payments=[
                    {
                        "account_id": self.account_id,
                        "payment_method": "cash",
                        "amount": 2000000,
                    }
                ],
            )

        purchase = get_purchase_by_id(purchase_id)
        account = get_financial_account_by_id(self.account_id)

        self.assertEqual(purchase["purchase"]["status"], "draft")
        self.assertEqual(account["current_balance"], 1000000)

        inventory = get_inventory_by_product(self.product_id)
        self.assertEqual(inventory["stock_quantity"], 0)

    def test_confirm_purchase_with_multiple_accounts(self):
        second_account_id = create_financial_account(
            "Bancolombia",
            "bank",
            500000,
        )

        purchase_id = self.create_purchase("cash")

        confirm_purchase(
            purchase_id,
            payments=[
                {
                    "account_id": self.account_id,
                    "payment_method": "cash",
                    "amount": 100000,
                },
                {
                    "account_id": second_account_id,
                    "payment_method": "transfer",
                    "amount": 100000,
                },
            ],
        )

        first_account = get_financial_account_by_id(self.account_id)
        second_account = get_financial_account_by_id(second_account_id)

        purchase = get_purchase_by_id(purchase_id)

        self.assertEqual(first_account["current_balance"], 900000)
        self.assertEqual(second_account["current_balance"], 400000)
        self.assertEqual(len(purchase["payments"]), 2)


if __name__ == "__main__":
    import unittest
    unittest.main()