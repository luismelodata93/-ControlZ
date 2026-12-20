from tests.test_base import BaseTestCase

from database.products import (
    create_product,
    get_all_products,
    get_product_by_id,
    update_product,
    deactivate_product,
)


class TestProducts(BaseTestCase):

    def setUp(self):
        super().setUp()

        categories = self.connection_categories()

        self.category_id = categories

        self.product_id = create_product(
            "TEST001",
            "Producto de prueba",
            self.category_id,
            "product",
            5000,
        )

    def connection_categories(self):
        from database.connection import get_connection

        connection = get_connection()

        try:
            category = connection.execute(
                "SELECT id FROM categories WHERE name = 'Costilla'"
            ).fetchone()

            return category["id"]

        finally:
            connection.close()

    def test_create_product(self):
        product = get_product_by_id(self.product_id)

        self.assertEqual(product["name"], "Producto de prueba")

    def test_get_all_products(self):
        products = get_all_products()

        self.assertEqual(len(products), 9)

    def test_update_product(self):
        result = update_product(
            self.product_id,
            "TEST001",
            "Producto actualizado",
            self.category_id,
            "product",
            7000,
        )

        product = get_product_by_id(self.product_id)

        self.assertTrue(result)
        self.assertEqual(product["name"], "Producto actualizado")
        self.assertEqual(product["sale_price"], 7000)

    def test_deactivate_product(self):
        result = deactivate_product(self.product_id)

        product = get_product_by_id(self.product_id)
        active_products = get_all_products()
        all_products = get_all_products(include_inactive=True)

        active_ids = [p["id"] for p in active_products]
        all_ids = [p["id"] for p in all_products]

        self.assertTrue(result)
        self.assertEqual(product["is_active"], 0)
        self.assertNotIn(self.product_id, active_ids)
        self.assertIn(self.product_id, all_ids)


if __name__ == "__main__":
    import unittest
    unittest.main()