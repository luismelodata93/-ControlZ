import unittest

from tests.test_base import BaseTestCase
from database.connection import get_connection


class TestPersons(BaseTestCase):

    def test_create_natural_person(self):
        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO persons (
                    document_type,
                    document_number,
                    person_type,
                    first_name,
                    last_name
                )
                VALUES (?, ?, ?, ?, ?)
            """, ("CC", "1087654321", "natural", "Miguel", "Lopez"))

            connection.commit()

            person = connection.execute("""
                SELECT * FROM persons
                WHERE document_number = ?
            """, ("1087654321",)).fetchone()

            self.assertIsNotNone(person)
            self.assertEqual(person["first_name"], "Miguel")
            self.assertEqual(person["person_type"], "natural")

        finally:
            connection.close()

    def test_create_legal_person(self):
        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO persons (
                    document_type,
                    document_number,
                    person_type,
                    business_name
                )
                VALUES (?, ?, ?, ?)
            """, ("NIT", "900123456", "legal", "Empresa de Prueba SAS"))

            connection.commit()

            person = connection.execute("""
                SELECT * FROM persons
                WHERE document_number = ?
            """, ("900123456",)).fetchone()

            self.assertIsNotNone(person)
            self.assertEqual(person["business_name"], "Empresa de Prueba SAS")
            self.assertEqual(person["person_type"], "legal")

        finally:
            connection.close()

    def test_document_must_be_unique(self):
        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO persons (
                    document_type,
                    document_number,
                    person_type,
                    first_name
                )
                VALUES (?, ?, ?, ?)
            """, ("CC", "123456789", "natural", "Carlos"))

            connection.commit()

            with self.assertRaises(Exception):
                connection.execute("""
                    INSERT INTO persons (
                        document_type,
                        document_number,
                        person_type,
                        first_name
                    )
                    VALUES (?, ?, ?, ?)
                """, ("CC", "123456789", "natural", "Andrés"))

        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()