from database.connection import get_connection


def create_product(code, name, category_id, product_type, sale_price):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO products (
                code, name, category_id, product_type, sale_price
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (code, name, category_id, product_type, sale_price),
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def get_all_products(include_inactive=False):
    connection = get_connection()

    try:
        query = """
            SELECT
                p.id,
                p.code,
                p.name,
                c.name AS category,
                p.product_type,
                p.sale_price,
                p.is_active
            FROM products p
            INNER JOIN categories c ON p.category_id = c.id
        """

        if not include_inactive:
            query += " WHERE p.is_active = 1"

        query += " ORDER BY p.name"

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_product_by_id(product_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT *
            FROM products
            WHERE id = ?
            """,
            (product_id,),
        ).fetchone()

    finally:
        connection.close()


def update_product(product_id, code, name, category_id, product_type, sale_price):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE products
            SET
                code = ?,
                name = ?,
                category_id = ?,
                product_type = ?,
                sale_price = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (code, name, category_id, product_type, sale_price, product_id),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def deactivate_product(product_id):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE products
            SET is_active = 0,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (product_id,),
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()