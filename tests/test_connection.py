from tests.test_base import BaseTestCase

from database.connection import get_connection


class TestDatabase(BaseTestCase):

    def test_connection(self):
        connection = get_connection()

        try:
            self.assertIsNotNone(connection)

            result = connection.execute(
                "SELECT 1"
            ).fetchone()[0]

            self.assertEqual(result, 1)

        finally:
            connection.close()

    def test_tables_exist(self):
        connection = get_connection()

        try:
            tables = connection.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """).fetchall()

            table_names = [table["name"] for table in tables]

            self.assertIn("users", table_names)
            self.assertIn("categories", table_names)
            self.assertIn("products", table_names)

        finally:
            connection.close()


if __name__ == "__main__":
    import unittest
    unittest.main()