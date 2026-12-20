from tests.test_base import BaseTestCase

from database.connection import get_connection


class TestCatalog(BaseTestCase):

    def test_categories_count(self):
        connection = get_connection()

        try:
            result = connection.execute(
                "SELECT COUNT(*) FROM categories"
            ).fetchone()[0]

            self.assertEqual(result, 5)

        finally:
            connection.close()

    def test_products_count(self):
        connection = get_connection()

        try:
            result = connection.execute(
                "SELECT COUNT(*) FROM products"
            ).fetchone()[0]

            self.assertEqual(result, 8)

        finally:
            connection.close()

    def test_products_have_categories(self):
        connection = get_connection()

        try:
            result = connection.execute("""
                SELECT COUNT(*)
                FROM products p
                LEFT JOIN categories c ON p.category_id = c.id
                WHERE c.id IS NULL
            """).fetchone()[0]

            self.assertEqual(result, 0)

        finally:
            connection.close()

    def test_product_codes_are_unique(self):
        connection = get_connection()

        try:
            result = connection.execute("""
                SELECT COUNT(DISTINCT code)
                FROM products
            """).fetchone()[0]

            self.assertEqual(result, 8)

        finally:
            connection.close()


if __name__ == "__main__":
    import unittest
    unittest.main()