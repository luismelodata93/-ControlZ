import unittest

from database.connection import get_connection, initialize_database
from database.seed import seed_categories, seed_products


class TestCatalog(unittest.TestCase):

    def setUp(self):
        initialize_database()
        self.connection = get_connection()

        with self.connection:
            seed_categories(self.connection)
            seed_products(self.connection)

    def tearDown(self):
        self.connection.close()

    def test_categories_count(self):
        result = self.connection.execute(
            "SELECT COUNT(*) FROM categories"
        ).fetchone()[0]

        self.assertEqual(result, 5)

    def test_products_count(self):
        result = self.connection.execute(
            "SELECT COUNT(*) FROM products"
        ).fetchone()[0]

        self.assertEqual(result, 8)

    def test_products_have_categories(self):
        result = self.connection.execute("""
            SELECT COUNT(*)
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.id
            WHERE c.id IS NULL
        """).fetchone()[0]

        self.assertEqual(result, 0)

    def test_product_codes_are_unique(self):
        result = self.connection.execute("""
            SELECT COUNT(DISTINCT code)
            FROM products
        """).fetchone()[0]

        self.assertEqual(result, 8)


if __name__ == "__main__":
    unittest.main()