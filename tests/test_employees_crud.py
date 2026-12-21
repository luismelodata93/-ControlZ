from tests.test_base import BaseTestCase

from database.persons import create_person
from database.employees import (
    create_employee,
    get_all_employees,
    get_employee_by_id,
    update_employee,
    deactivate_employee,
)


class TestEmployeesCRUD(BaseTestCase):

    def create_test_employee(self):
        person_id = create_person(
            document_type="CC",
            document_number="456789123",
            person_type="natural",
            first_name="Andres",
            last_name="Empleado",
            phone="3001234567",
        )

        employee_id = create_employee(
            person_id=person_id,
            hire_date="2026-01-15",
            position="Administrador",
            base_salary=2000000,
            contract_type="Indefinido",
        )

        return employee_id

    def test_create_employee(self):
        employee_id = self.create_test_employee()

        employee = get_employee_by_id(employee_id)

        self.assertIsNotNone(employee)
        self.assertEqual(employee["position"], "Administrador")
        self.assertEqual(employee["base_salary"], 2000000)
        self.assertEqual(employee["is_active"], 1)

    def test_get_all_employees(self):
        self.create_test_employee()

        employees = get_all_employees()

        self.assertEqual(len(employees), 1)

    def test_get_employee_by_id(self):
        employee_id = self.create_test_employee()

        employee = get_employee_by_id(employee_id)

        self.assertEqual(employee["first_name"], "Andres")
        self.assertEqual(employee["last_name"], "Empleado")

    def test_update_employee(self):
        employee_id = self.create_test_employee()

        result = update_employee(
            employee_id=employee_id,
            position="Gerente",
            hire_date="2026-02-01",
            base_salary=2500000,
            contract_type="Indefinido",
        )

        employee = get_employee_by_id(employee_id)

        self.assertTrue(result)
        self.assertEqual(employee["position"], "Gerente")
        self.assertEqual(employee["base_salary"], 2500000)

    def test_deactivate_employee(self):
        employee_id = self.create_test_employee()

        result = deactivate_employee(employee_id)

        employee = get_employee_by_id(employee_id)

        self.assertTrue(result)
        self.assertEqual(employee["is_active"], 0)

        self.assertEqual(len(get_all_employees()), 0)
        self.assertEqual(len(get_all_employees(include_inactive=True)), 1)


if __name__ == "__main__":
    import unittest
    unittest.main()