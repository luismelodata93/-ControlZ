from database.connection import get_connection


def create_third_party(person_id, is_customer=False, is_supplier=False):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO third_parties (
                person_id,
                is_customer,
                is_supplier
            )
            VALUES (?, ?, ?)
            """,
            (person_id, int(is_customer), int(is_supplier)),
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def get_all_third_parties(include_inactive=False):
    connection = get_connection()

    try:
        query = """
            SELECT
                tp.id,
                tp.person_id,
                p.document_type,
                p.document_number,
                p.person_type,
                p.first_name,
                p.last_name,
                p.business_name,
                p.phone,
                p.email,
                p.address,
                p.city,
                tp.is_customer,
                tp.is_supplier,
                p.is_active,
                tp.is_active AS third_party_is_active
            FROM third_parties tp
            INNER JOIN persons p ON tp.person_id = p.id
        """

        if not include_inactive:
            query += """
                WHERE p.is_active = 1
                AND tp.is_active = 1
            """

        query += " ORDER BY p.first_name, p.business_name"

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_third_party_by_id(third_party_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                tp.*,
                p.document_type,
                p.document_number,
                p.person_type,
                p.first_name,
                p.last_name,
                p.business_name,
                p.phone,
                p.email,
                p.address,
                p.city,
                p.is_active AS person_is_active,
                tp.is_active AS third_party_is_active
            FROM third_parties tp
            INNER JOIN persons p ON tp.person_id = p.id
            WHERE tp.id = ?
            """,
            (third_party_id,),
        ).fetchone()

    finally:
        connection.close()


def update_third_party(third_party_id, is_customer, is_supplier):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE third_parties
            SET
                is_customer = ?,
                is_supplier = ?
            WHERE id = ?
            """,
            (int(is_customer), int(is_supplier), third_party_id),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def deactivate_third_party(third_party_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE third_parties
            SET is_active = 0
            WHERE id = ?
            """,
            (third_party_id,),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()
