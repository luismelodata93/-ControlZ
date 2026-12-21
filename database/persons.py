from database.connection import get_connection


def create_person(
    document_type,
    document_number,
    person_type,
    first_name=None,
    last_name=None,
    business_name=None,
    phone=None,
    email=None,
    address=None,
    city=None,
):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO persons (
                document_type,
                document_number,
                person_type,
                first_name,
                last_name,
                business_name,
                phone,
                email,
                address,
                city
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_type,
                document_number,
                person_type,
                first_name,
                last_name,
                business_name,
                phone,
                email,
                address,
                city,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def get_all_persons(include_inactive=False):
    connection = get_connection()

    try:
        query = """
            SELECT *
            FROM persons
        """

        if not include_inactive:
            query += " WHERE is_active = 1"

        query += " ORDER BY first_name, business_name"

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_person_by_id(person_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT *
            FROM persons
            WHERE id = ?
            """,
            (person_id,),
        ).fetchone()

    finally:
        connection.close()


def update_person(
    person_id,
    document_type,
    document_number,
    person_type,
    first_name=None,
    last_name=None,
    business_name=None,
    phone=None,
    email=None,
    address=None,
    city=None,
):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE persons
            SET
                document_type = ?,
                document_number = ?,
                person_type = ?,
                first_name = ?,
                last_name = ?,
                business_name = ?,
                phone = ?,
                email = ?,
                address = ?,
                city = ?
            WHERE id = ?
            """,
            (
                document_type,
                document_number,
                person_type,
                first_name,
                last_name,
                business_name,
                phone,
                email,
                address,
                city,
                person_id,
            ),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def deactivate_person(person_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE persons
            SET is_active = 0
            WHERE id = ?
            """,
            (person_id,),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()