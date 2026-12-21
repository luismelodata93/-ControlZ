from tests.test_base import BaseTestCase

from database.persons import create_person
from database.third_parties import (
    create_third_party,
    get_all_third_parties,
    get_third_party_by_id,
    update_third_party,
    deactivate_third_party,
)


class TestThirdPartiesCRUD(BaseTestCase):

    def create_test_third_party(self):
        person_id = create_person(
            document_type="CC",
            document_number="987654321",
            person_type="natural",
            first_name="Carlos",
            last_name="Proveedor",
            phone="3001234567",
        )

        third_party_id = create_third_party(
            person_id=person_id,
            is_customer=True,
            is_supplier=False,
        )

        return third_party_id

    def test_create_third_party(self):
        third_party_id = self.create_test_third_party()

        third_party = get_third_party_by_id(third_party_id)

        self.assertIsNotNone(third_party)
        self.assertEqual(third_party["is_customer"], 1)
        self.assertEqual(third_party["is_supplier"], 0)
        self.assertEqual(third_party["third_party_is_active"], 1)

    def test_get_all_third_parties(self):
        self.create_test_third_party()

        third_parties = get_all_third_parties()

        self.assertEqual(len(third_parties), 1)

    def test_get_third_party_by_id(self):
        third_party_id = self.create_test_third_party()

        third_party = get_third_party_by_id(third_party_id)

        self.assertEqual(third_party["first_name"], "Carlos")
        self.assertEqual(third_party["last_name"], "Proveedor")

    def test_update_third_party(self):
        third_party_id = self.create_test_third_party()

        result = update_third_party(
            third_party_id,
            is_customer=True,
            is_supplier=True,
        )

        third_party = get_third_party_by_id(third_party_id)

        self.assertTrue(result)
        self.assertEqual(third_party["is_customer"], 1)
        self.assertEqual(third_party["is_supplier"], 1)

    def test_deactivate_third_party(self):
        third_party_id = self.create_test_third_party()

        result = deactivate_third_party(third_party_id)

        third_party = get_third_party_by_id(third_party_id)

        self.assertTrue(result)

        # El registro comercial queda desactivado.
        self.assertEqual(third_party["third_party_is_active"], 0)

        # La persona permanece activa.
        self.assertEqual(third_party["person_is_active"], 1)

        # No aparece en consultas normales.
        self.assertEqual(len(get_all_third_parties()), 0)

        # Sigue disponible al incluir inactivos.
        self.assertEqual(
            len(get_all_third_parties(include_inactive=True)), 1
        )


if __name__ == "__main__":
    import unittest
    unittest.main()