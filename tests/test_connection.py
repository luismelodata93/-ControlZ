import unittest

from database.connection import get_connection, initialize_database


class TestDatabase(unittest.TestCase):

    def setUp(self):
        initialize_database()

    def test_connection(self):
        connection = get_connection()
        self.assertIsNotNone(connection)
        connection.close()

    def test_tables_exist(self):
        connection = get_connection()

        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        table_names = [table["name"] for table in tables]

        self.assertIn("users", table_names)
        self.assertIn("categories", table_names)
        self.assertIn("products", table_names)

        connection.close()


if __name__ == "__main__":
    unittest.main()