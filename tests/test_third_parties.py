import sqlite3

from tests.test_base import BaseTestCase
from database.connection import get_connection


class TestThirdParties(BaseTestCase):

    def create_person(self, document_number):
        connection = get_connection()

        cursor = connection.execute("""
            INSERT INTO persons (
                document_type,
                document_number,
                person_type,
                first_name,
                last_name
            )
            VALUES (?, ?, ?, ?, ?)
        """, ("CC", document_number, "natural", "Carlos", "Prueba"))

        connection.commit()
        person_id = cursor.lastrowid
        connection.close()

        return person_id

    def test_create_customer(self):
        person_id = self.create_person("100001")

        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO third_parties (
                    person_id,
                    is_customer,
                    is_supplier
                )
                VALUES (?, ?, ?)
            """, (person_id, 1, 0))

            connection.commit()

            third_party = connection.execute("""
                SELECT * FROM third_parties
                WHERE person_id = ?
            """, (person_id,)).fetchone()

            self.assertEqual(third_party["is_customer"], 1)
            self.assertEqual(third_party["is_supplier"], 0)

        finally:
            connection.close()

    def test_create_supplier(self):
        person_id = self.create_person("100002")

        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO third_parties (
                    person_id,
                    is_customer,
                    is_supplier
                )
                VALUES (?, ?, ?)
            """, (person_id, 0, 1))

            connection.commit()

            third_party = connection.execute("""
                SELECT * FROM third_parties
                WHERE person_id = ?
            """, (person_id,)).fetchone()

            self.assertEqual(third_party["is_customer"], 0)
            self.assertEqual(third_party["is_supplier"], 1)

        finally:
            connection.close()

    def test_person_can_be_customer_and_supplier(self):
        person_id = self.create_person("100003")

        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO third_parties (
                    person_id,
                    is_customer,
                    is_supplier
                )
                VALUES (?, ?, ?)
            """, (person_id, 1, 1))

            connection.commit()

            third_party = connection.execute("""
                SELECT * FROM third_parties
                WHERE person_id = ?
            """, (person_id,)).fetchone()

            self.assertEqual(third_party["is_customer"], 1)
            self.assertEqual(third_party["is_supplier"], 1)

        finally:
            connection.close()

    def test_third_party_must_have_at_least_one_role(self):
        person_id = self.create_person("100004")

        connection = get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("""
                    INSERT INTO third_parties (
                        person_id,
                        is_customer,
                        is_supplier
                    )
                    VALUES (?, ?, ?)
                """, (person_id, 0, 0))

        finally:
            connection.close()


if __name__ == "__main__":
    import unittest
    unittest.main()