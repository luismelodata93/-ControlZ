from database.connection import get_connection


def create_employee(
    person_id,
    hire_date,
    position=None,
    base_salary=0,
    contract_type=None,
):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO employees (
                person_id,
                hire_date,
                position,
                base_salary,
                contract_type
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                person_id,
                hire_date,
                position,
                base_salary,
                contract_type,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def get_all_employees(include_inactive=False):
    connection = get_connection()

    try:
        query = """
            SELECT
                e.id,
                e.person_id,
                e.position,
                e.hire_date,
                e.base_salary,
                e.contract_type,
                e.is_active,
                p.document_type,
                p.document_number,
                p.first_name,
                p.last_name,
                p.business_name,
                p.phone,
                p.email
            FROM employees e
            INNER JOIN persons p ON e.person_id = p.id
        """

        if not include_inactive:
            query += " WHERE e.is_active = 1 AND p.is_active = 1"

        query += " ORDER BY p.first_name, p.last_name"

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_employee_by_id(employee_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                e.*,
                p.document_type,
                p.document_number,
                p.person_type,
                p.first_name,
                p.last_name,
                p.business_name,
                p.phone,
                p.email,
                p.is_active AS person_is_active
            FROM employees e
            INNER JOIN persons p ON e.person_id = p.id
            WHERE e.id = ?
            """,
            (employee_id,),
        ).fetchone()

    finally:
        connection.close()


def update_employee(
    employee_id,
    position,
    hire_date,
    base_salary,
    contract_type,
):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE employees
            SET
                position = ?,
                hire_date = ?,
                base_salary = ?,
                contract_type = ?
            WHERE id = ?
            """,
            (
                position,
                hire_date,
                base_salary,
                contract_type,
                employee_id,
            ),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def deactivate_employee(employee_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE employees
            SET is_active = 0
            WHERE id = ?
            """,
            (employee_id,),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()