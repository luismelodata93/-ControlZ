from database.connection import get_connection


def initialize_inventory():
    """
    Registra en inventario todos los productos físicos
    que todavía no tengan un registro de existencias.
    """

    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT OR IGNORE INTO inventory (product_id)
            SELECT id
            FROM products
            WHERE product_type = 'product'
            """
        )

        connection.commit()

    finally:
        connection.close()


def get_all_inventory():
    """
    Consulta las existencias de todos los productos físicos.
    """

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                i.id,
                p.id AS product_id,
                p.code,
                p.name,
                i.stock_quantity,
                i.minimum_stock,
                i.updated_at
            FROM inventory i
            INNER JOIN products p
                ON p.id = i.product_id
            WHERE p.product_type = 'product'
              AND p.is_active = 1
            ORDER BY p.name
            """
        ).fetchall()

    finally:
        connection.close()


def get_inventory_by_product(product_id):
    """
    Consulta el inventario de un producto específico.
    """

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                i.id,
                p.id AS product_id,
                p.code,
                p.name,
                i.stock_quantity,
                i.minimum_stock,
                i.updated_at
            FROM inventory i
            INNER JOIN products p
                ON p.id = i.product_id
            WHERE i.product_id = ?
              AND p.product_type = 'product'
            """,
            (product_id,),
        ).fetchone()

    finally:
        connection.close()


def get_low_stock_products():
    """
    Consulta productos cuya existencia sea igual o inferior
    al stock mínimo establecido.
    """

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                p.id AS product_id,
                p.code,
                p.name,
                i.stock_quantity,
                i.minimum_stock
            FROM inventory i
            INNER JOIN products p
                ON p.id = i.product_id
            WHERE p.product_type = 'product'
              AND p.is_active = 1
              AND i.stock_quantity <= i.minimum_stock
            ORDER BY i.stock_quantity ASC
            """
        ).fetchall()

    finally:
        connection.close()