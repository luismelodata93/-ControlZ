from database.connection import get_connection


def create_category(name, description=None):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO categories (name, description)
            VALUES (?, ?)
            """,
            (name.strip(), description),
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def get_all_categories(include_inactive=False):
    connection = get_connection()

    try:
        query = """
            SELECT id, name, description, is_active, created_at
            FROM categories
        """

        if not include_inactive:
            query += " WHERE is_active = 1"

        query += " ORDER BY name"

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_category_by_id(category_id):
    connection = get_connection()

    try:
        return connection.execute(
            "SELECT * FROM categories WHERE id = ?",
            (category_id,),
        ).fetchone()

    finally:
        connection.close()


def update_category(category_id, name, description=None):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE categories
            SET name = ?, description = ?
            WHERE id = ?
            """,
            (name.strip(), description, category_id),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def deactivate_category(category_id):
    connection = get_connection()

    try:
        category = connection.execute(
            """
            SELECT id
            FROM categories
            WHERE id = ? AND is_active = 1
            """,
            (category_id,),
        ).fetchone()

        if category is None:
            return False

        product_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM products
            WHERE category_id = ? AND is_active = 1
            """,
            (category_id,),
        ).fetchone()[0]

        if product_count > 0:
            raise ValueError(
                "No se puede desactivar una categoría con productos activos."
            )

        connection.execute(
            """
            UPDATE categories
            SET is_active = 0
            WHERE id = ?
            """,
            (category_id,),
        )

        connection.commit()
        return True

    finally:
        connection.close()