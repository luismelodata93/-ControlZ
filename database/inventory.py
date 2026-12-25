
from database.connection import get_connection


def initialize_inventory():
    """
    Inicializa el inventario general y las ubicaciones Bodega y Local.
    Las existencias actuales se asignan a Bodega una sola vez.
    """

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        connection.execute(
            """
            INSERT OR IGNORE INTO inventory (product_id)
            SELECT id
            FROM products
            WHERE product_type = 'product'
            """
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO inventory_locations (
                product_id,
                location,
                stock_quantity
            )
            SELECT
                product_id,
                'warehouse',
                stock_quantity
            FROM inventory
            """
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO inventory_locations (
                product_id,
                location,
                stock_quantity
            )
            SELECT
                product_id,
                'store',
                0
            FROM inventory
            """
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_inventory():
    """Consulta existencias generales y por ubicación."""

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
                COALESCE(w.stock_quantity, 0) AS warehouse_stock,
                COALESCE(s.stock_quantity, 0) AS store_stock,
                i.updated_at
            FROM inventory i
            INNER JOIN products p ON p.id = i.product_id
            LEFT JOIN inventory_locations w
                ON w.product_id = p.id
                AND w.location = 'warehouse'
            LEFT JOIN inventory_locations s
                ON s.product_id = p.id
                AND s.location = 'store'
            WHERE p.product_type = 'product'
              AND p.is_active = 1
            ORDER BY p.name
            """
        ).fetchall()

    finally:
        connection.close()


def get_inventory_by_product(product_id):
    """Consulta el inventario general y por ubicación de un producto."""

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
                COALESCE(w.stock_quantity, 0) AS warehouse_stock,
                COALESCE(s.stock_quantity, 0) AS store_stock,
                i.updated_at
            FROM inventory i
            INNER JOIN products p ON p.id = i.product_id
            LEFT JOIN inventory_locations w
                ON w.product_id = p.id
                AND w.location = 'warehouse'
            LEFT JOIN inventory_locations s
                ON s.product_id = p.id
                AND s.location = 'store'
            WHERE i.product_id = ?
              AND p.product_type = 'product'
            """,
            (product_id,),
        ).fetchone()

    finally:
        connection.close()


def get_low_stock_products():
    """Consulta productos con existencias generales bajas."""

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
            INNER JOIN products p ON p.id = i.product_id
            WHERE p.product_type = 'product'
              AND p.is_active = 1
              AND i.stock_quantity <= i.minimum_stock
            ORDER BY i.stock_quantity ASC
            """
        ).fetchall()

    finally:
        connection.close()

def set_location_stock(product_id, location, new_quantity, notes=None):
    """
    Establece la existencia física de un producto en Bodega o Local.
    Registra el ajuste y sincroniza el inventario general.
    """
    if location not in ("warehouse", "store"):
        raise ValueError("La ubicación debe ser Bodega o Local.")

    try:
        new_quantity = float(new_quantity)
    except (TypeError, ValueError):
        raise ValueError("La existencia debe ser un número válido.")

    if new_quantity < 0:
        raise ValueError("La existencia no puede ser negativa.")

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        product = connection.execute(
            """
            SELECT id, name
            FROM products
            WHERE id = ? AND product_type = 'product' AND is_active = 1
            """,
            (product_id,),
        ).fetchone()

        if product is None:
            raise ValueError("El producto no existe o está inactivo.")

        current = connection.execute(
            """
            SELECT stock_quantity
            FROM inventory_locations
            WHERE product_id = ? AND location = ?
            """,
            (product_id, location),
        ).fetchone()

        if current is None:
            connection.execute(
                """
                INSERT INTO inventory_locations (product_id, location, stock_quantity)
                VALUES (?, ?, 0)
                """,
                (product_id, location),
            )
            previous_quantity = 0.0
        else:
            previous_quantity = float(current["stock_quantity"] or 0)

        difference = new_quantity - previous_quantity

        connection.execute(
            """
            UPDATE inventory_locations
            SET stock_quantity = ?, updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ? AND location = ?
            """,
            (new_quantity, product_id, location),
        )

        if difference != 0:
            source_location = location if difference < 0 else None
            destination_location = location if difference > 0 else None
            connection.execute(
                """
                INSERT INTO inventory_location_movements (
                    product_id,
                    movement_type,
                    source_location,
                    destination_location,
                    quantity,
                    reference,
                    notes
                )
                VALUES (?, 'adjustment', ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    source_location,
                    destination_location,
                    abs(difference),
                    "Ajuste de inventario",
                    notes or "Actualización de existencia física",
                ),
            )

        totals = connection.execute(
            """
            SELECT COALESCE(SUM(stock_quantity), 0) AS total
            FROM inventory_locations
            WHERE product_id = ?
            """,
            (product_id,),
        ).fetchone()

        connection.execute(
            """
            INSERT INTO inventory (product_id, stock_quantity, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(product_id) DO UPDATE SET
                stock_quantity = excluded.stock_quantity,
                updated_at = CURRENT_TIMESTAMP
            """,
            (product_id, float(totals["total"] or 0)),
        )

        connection.commit()
        return {
            "previous_quantity": previous_quantity,
            "new_quantity": new_quantity,
            "difference": difference,
            "total_quantity": float(totals["total"] or 0),
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
