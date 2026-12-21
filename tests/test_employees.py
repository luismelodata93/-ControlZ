import sqlite3

from tests.test_base import BaseTestCase
from database.connection import get_connection


class TestEmployees(BaseTestCase):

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
        """, ("CC", document_number, "natural", "Carlos", "Empleado"))

        connection.commit()
        person_id = cursor.lastrowid
        connection.close()

        return person_id

    def test_create_employee(self):
        person_id = self.create_person("200001")

        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO employees (
                    person_id,
                    position,
                    hire_date,
                    base_salary,
                    contract_type
                )
                VALUES (?, ?, ?, ?, ?)
            """, (person_id, "Administrador", "2026-01-15", 2000000, "Indefinido"))

            connection.commit()

            employee = connection.execute("""
                SELECT * FROM employees
                WHERE person_id = ?
            """, (person_id,)).fetchone()

            self.assertIsNotNone(employee)
            self.assertEqual(employee["position"], "Administrador")
            self.assertEqual(employee["base_salary"], 2000000)

        finally:
            connection.close()

    def test_employee_requires_hire_date(self):
        person_id = self.create_person("200002")

        connection = get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("""
                    INSERT INTO employees (
                        person_id,
                        position,
                        base_salary
                    )
                    VALUES (?, ?, ?)
                """, (person_id, "Auxiliar", 1500000))

        finally:
            connection.close()

    def test_employee_salary_cannot_be_negative(self):
        person_id = self.create_person("200003")

        connection = get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("""
                    INSERT INTO employees (
                        person_id,
                        position,
                        hire_date,
                        base_salary
                    )
                    VALUES (?, ?, ?, ?)
                """, (person_id, "Auxiliar", "2026-02-01", -500000))

        finally:
            connection.close()

    def test_person_cannot_be_registered_twice_as_employee(self):
        person_id = self.create_person("200004")

        connection = get_connection()

        try:
            connection.execute("""
                INSERT INTO employees (
                    person_id,
                    position,
                    hire_date,
                    base_salary
                )
                VALUES (?, ?, ?, ?)
            """, (person_id, "Técnico", "2026-02-01", 1800000))

            connection.commit()

            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("""
                    INSERT INTO employees (
                        person_id,
                        position,
                        hire_date,
                        base_salary
                    )
                    VALUES (?, ?, ?, ?)
                """, (person_id, "Administrador", "2026-03-01", 2500000))

        finally:
            connection.close()


if __name__ == "__main__":
    import unittest
    unittest.main()