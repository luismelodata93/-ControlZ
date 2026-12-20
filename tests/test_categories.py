from tests.test_base import BaseTestCase

from database.connection import get_connection
from database.categories import (
    create_category,
    get_all_categories,
    get_category_by_id,
    update_category,
    deactivate_category,
)


class TestCategories(BaseTestCase):

    def setUp(self):
        super().setUp()

        self.category_id = create_category(
            "TEST_CATEGORY",
            "Categoría de prueba",
        )

    def test_create_category(self):
        category = get_category_by_id(self.category_id)

        self.assertEqual(category["name"], "TEST_CATEGORY")
        self.assertEqual(
            category["description"],
            "Categoría de prueba",
        )

    def test_get_all_categories(self):
        categories = get_all_categories()

        self.assertEqual(len(categories), 6)

    def test_update_category(self):
        result = update_category(
            self.category_id,
            "TEST_CATEGORY_UPDATED",
            "Descripción actualizada",
        )

        category = get_category_by_id(self.category_id)

        self.assertTrue(result)
        self.assertEqual(category["name"], "TEST_CATEGORY_UPDATED")
        self.assertEqual(
            category["description"],
            "Descripción actualizada",
        )

    def test_deactivate_category(self):
        result = deactivate_category(self.category_id)

        category = get_category_by_id(self.category_id)
        active_categories = get_all_categories()
        all_categories = get_all_categories(include_inactive=True)

        active_ids = [c["id"] for c in active_categories]
        all_ids = [c["id"] for c in all_categories]

        self.assertTrue(result)
        self.assertEqual(category["is_active"], 0)
        self.assertNotIn(self.category_id, active_ids)
        self.assertIn(self.category_id, all_ids)

    def test_cannot_deactivate_category_with_active_products(self):
        connection = get_connection()

        try:
            with connection:
                connection.execute(
                    """
                    INSERT INTO products (
                        code,
                        name,
                        category_id,
                        product_type,
                        sale_price
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        "TESTCAT001",
                        "Producto de prueba",
                        self.category_id,
                        "product",
                        5000,
                    ),
                )
        finally:
            connection.close()

        with self.assertRaises(ValueError):
            deactivate_category(self.category_id)

        category = get_category_by_id(self.category_id)

        self.assertEqual(category["is_active"], 1)


if __name__ == "__main__":
    import unittest
    unittest.main()