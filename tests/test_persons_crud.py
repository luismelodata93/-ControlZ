from tests.test_base import BaseTestCase

from database.persons import (
    create_person,
    get_all_persons,
    get_person_by_id,
    update_person,
    deactivate_person,
)


class TestPersonsCRUD(BaseTestCase):

    def create_test_person(self):
        return create_person(
            document_type="CC",
            document_number="123456789",
            person_type="natural",
            first_name="Carlos",
            last_name="Prueba",
            phone="3001234567",
            email="carlos@example.com",
            city="Tuquerres",
        )

    def test_create_person(self):
        person_id = self.create_test_person()

        person = get_person_by_id(person_id)

        self.assertIsNotNone(person)
        self.assertEqual(person["first_name"], "Carlos")
        self.assertEqual(person["document_number"], "123456789")

    def test_get_all_persons(self):
        self.create_test_person()

        persons = get_all_persons()

        self.assertEqual(len(persons), 1)

    def test_update_person(self):
        person_id = self.create_test_person()

        result = update_person(
            person_id=person_id,
            document_type="CC",
            document_number="123456789",
            person_type="natural",
            first_name="Carlos Alberto",
            last_name="Prueba",
            phone="3119876543",
            email="nuevo@example.com",
            city="Pasto",
        )

        person = get_person_by_id(person_id)

        self.assertTrue(result)
        self.assertEqual(person["first_name"], "Carlos Alberto")
        self.assertEqual(person["city"], "Pasto")

    def test_deactivate_person(self):
        person_id = self.create_test_person()

        result = deactivate_person(person_id)

        self.assertTrue(result)
        self.assertIsNone(get_person_by_id(-1))

        active_persons = get_all_persons()
        all_persons = get_all_persons(include_inactive=True)

        self.assertEqual(len(active_persons), 0)
        self.assertEqual(len(all_persons), 1)
        self.assertEqual(all_persons[0]["is_active"], 0)

    def test_get_nonexistent_person(self):
        person = get_person_by_id(99999)

        self.assertIsNone(person)


if __name__ == "__main__":
    import unittest
    unittest.main()