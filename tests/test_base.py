import tempfile
import unittest
from pathlib import Path

import database.connection as db_connection

from database.connection import initialize_database, get_connection
from database.seed import seed_categories, seed_products


class BaseTestCase(unittest.TestCase):

    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()

        self.original_database_path = db_connection.DATABASE_PATH

        db_connection.DATABASE_PATH = (
            Path(self.temp_directory.name) / "test_controlz.db"
        )

        try:
            initialize_database()

            connection = get_connection()

            try:
                with connection:
                    seed_categories(connection)
                    seed_products(connection)
            finally:
                connection.close()

        except Exception:
            db_connection.DATABASE_PATH = self.original_database_path
            self.temp_directory.cleanup()
            raise

    def tearDown(self):
        db_connection.DATABASE_PATH = self.original_database_path
        self.temp_directory.cleanup()