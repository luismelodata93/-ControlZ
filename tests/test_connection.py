import unittest

from database.connection import get_connection


class TestDatabaseConnection(unittest.TestCase):

    def test_connection(self):
        connection = get_connection()

        self.assertIsNotNone(connection)

        connection.close()


if __name__ == "__main__":
    unittest.main()