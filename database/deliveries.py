
from database.connection import get_connection


DEFAULT_DELIVERY_QUANTITIES = {
    "morning": {
        "MON001": 20,
        "MON002": 30,
        "MON003": 10,
        "MON004": 80,
        "MON005": 250,
        "MON006": None,
        "MON007": 50,
        "MON008": None,
    },
    "afternoon": {
        "MON001": 20,
        "MON002": 30,
        "MON003": 20,
        "MON004": 100,
        "MON005": 250,
        "MON006": None,
        "MON007": 50,
        "MON008": None,
    },
}


def get_delivery_suggestions(shift_type):
    if shift_type not in DEFAULT_DELIVERY_QUANTITIES:
        raise ValueError("Tipo de turno no válido.")

    connection = get_connection()

    try:
        products = connection.execute(
            """
            SELECT
                p.id,
                p.code,
                p.name,
                p.sale_price,
                COALESCE(w.stock_quantity, 0) AS warehouse_stock
            FROM products p
            LEFT JOIN inventory_locations w
                ON w.product_id = p.id
                AND w.location = 'warehouse'
            WHERE p.product_type = 'product'
              AND p.is_active = 1
            ORDER BY p.code
            """
        ).fetchall()

        suggestions = []

        for product in products:
            suggestions.append({
                "product_id": product["id"],
                "code": product["code"],
                "name": product["name"],
                "unit_price": product["sale_price"],
                "warehouse_stock": product["warehouse_stock"],
                "suggested_quantity": DEFAULT_DELIVERY_QUANTITIES[
                    shift_type
                ].get(product["code"]),
            })

        return suggestions

    finally:
        connection.close()


def create_delivery(
    shift_id,
    items,
    main_employee_id=None,
    employee_ids=None,
    notes=None,
):
    """
    Registra una entrega por turno y traslada las cantidades
    de Bodega a Local.
    """

    if not items:
        raise ValueError("La entrega debe contener productos.")

    employee_ids = employee_ids or []

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        shift = connection.execute(
            """
            SELECT id, status, shift_type
            FROM cash_shifts
            WHERE id = ?
            """,
            (shift_id,),
        ).fetchone()

        if shift is None:
            raise ValueError("El turno no existe.")

        if shift["status"] != "open":
            raise ValueError("El turno debe estar abierto.")

        existing = connection.execute(
            """
            SELECT id
            FROM product_deliveries
            WHERE shift_id = ?
            """,
            (shift_id,),
        ).fetchone()

        if existing:
            raise ValueError("Este turno ya tiene una entrega registrada.")

        cursor = connection.execute(
            """
            INSERT INTO product_deliveries (
                shift_id,
                main_employee_id,
                status,
                notes
            )
            VALUES (?, ?, 'open', ?)
            """,
            (shift_id, main_employee_id, notes),
        )

        delivery_id = cursor.lastrowid

        participants = set(employee_ids)

        if main_employee_id is not None:
            participants.add(main_employee_id)

        for employee_id in participants:
            connection.execute(
                """
                INSERT INTO delivery_employees (
                    delivery_id,
                    employee_id
                )
                VALUES (?, ?)
                """,
                (delivery_id, employee_id),
            )

        for item in items:
            product_id = item["product_id"]
            quantity = item["quantity"]

            if quantity <= 0:
                raise ValueError("Las cantidades deben ser mayores que cero.")

            product = connection.execute(
                """
                SELECT id, name, sale_price
                FROM products
                WHERE id = ?
                  AND product_type = 'product'
                  AND is_active = 1
                """,
                (product_id,),
            ).fetchone()

            if product is None:
                raise ValueError(f"Producto no válido: {product_id}")

            warehouse = connection.execute(
                """
                SELECT stock_quantity
                FROM inventory_locations
                WHERE product_id = ?
                  AND location = 'warehouse'
                """,
                (product_id,),
            ).fetchone()

            if warehouse is None or warehouse["stock_quantity"] < quantity:
                raise ValueError(
                    f"Existencias insuficientes en Bodega: {product['name']}."
                )

            store = connection.execute(
                """
                SELECT stock_quantity
                FROM inventory_locations
                WHERE product_id = ?
                  AND location = 'store'
                """,
                (product_id,),
            ).fetchone()

            if store is None:
                raise ValueError(
                    f"No existe inventario de Local para {product['name']}."
                )

            warehouse_before = warehouse["stock_quantity"]
            store_before = store["stock_quantity"]

            connection.execute(
                """
                UPDATE inventory_locations
                SET stock_quantity = stock_quantity - ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = ?
                  AND location = 'warehouse'
                """,
                (quantity, product_id),
            )

            connection.execute(
                """
                UPDATE inventory_locations
                SET stock_quantity = stock_quantity + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = ?
                  AND location = 'store'
                """,
                (quantity, product_id),
            )

            connection.execute(
                """
                INSERT INTO delivery_details (
                    delivery_id,
                    product_id,
                    delivered_quantity,
                    returned_quantity,
                    damaged_quantity,
                    sold_quantity,
                    unit_price
                )
                VALUES (?, ?, ?, 0, 0, 0, ?)
                """,
                (
                    delivery_id,
                    product_id,
                    quantity,
                    product["sale_price"],
                ),
            )

            connection.execute(
                """
                INSERT INTO inventory_location_movements (
                    product_id,
                    movement_type,
                    source_location,
                    destination_location,
                    quantity,
                    reference,
                    shift_id,
                    notes
                )
                VALUES (?, 'transfer_out', 'warehouse', 'store',
                        ?, ?, ?, ?)
                """,
                (
                    product_id,
                    quantity,
                    f"Entrega #{delivery_id}",
                    shift_id,
                    "Traslado de Bodega a Local",
                ),
            )

        connection.commit()
        return delivery_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def settle_delivery(delivery_id, items, notes=None):
    """
    Liquida la entrega:
    vendidos y dañados salen del inventario.
    Los sobrantes vuelven automáticamente a Bodega.
    """

    if not items:
        raise ValueError("La liquidación debe contener productos.")

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        delivery = connection.execute(
            """
            SELECT d.*, cs.status AS shift_status
            FROM product_deliveries d
            INNER JOIN cash_shifts cs ON cs.id = d.shift_id
            WHERE d.id = ?
            """,
            (delivery_id,),
        ).fetchone()

        if delivery is None:
            raise ValueError("La entrega no existe.")

        if delivery["status"] != "open":
            raise ValueError("La entrega ya fue liquidada.")

        if delivery["shift_status"] != "open":
            raise ValueError("El turno debe permanecer abierto.")

        details = connection.execute(
            """
            SELECT *
            FROM delivery_details
            WHERE delivery_id = ?
            """,
            (delivery_id,),
        ).fetchall()

        item_map = {
            item["product_id"]: item
            for item in items
        }

        if set(item_map) != {detail["product_id"] for detail in details}:
            raise ValueError(
                "La liquidación debe incluir todos los productos entregados."
            )

        total_sales = 0
        total_damaged = 0

        for detail in details:
            item = item_map[detail["product_id"]]

            returned = item["returned_quantity"]
            damaged = item["damaged_quantity"]

            delivered = detail["delivered_quantity"]

            if returned < 0 or damaged < 0:
                raise ValueError("Las cantidades no pueden ser negativas.")

            sold = delivered - returned - damaged

            if sold < 0:
                raise ValueError(
                    f"Las cantidades superan lo entregado para "
                    f"{detail['product_id']}."
                )

            store = connection.execute(
                """
                SELECT stock_quantity
                FROM inventory_locations
                WHERE product_id = ?
                  AND location = 'store'
                """,
                (detail["product_id"],),
            ).fetchone()

            if store is None or store["stock_quantity"] < delivered:
                raise ValueError(
                    "El inventario local no coincide con la entrega."
                )

            warehouse = connection.execute(
                """
                SELECT stock_quantity
                FROM inventory_locations
                WHERE product_id = ?
                  AND location = 'warehouse'
                """,
                (detail["product_id"],),
            ).fetchone()

            store_before = store["stock_quantity"]
            warehouse_before = warehouse["stock_quantity"]

            connection.execute(
                """
                UPDATE inventory_locations
                SET stock_quantity = stock_quantity - ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = ?
                  AND location = 'store'
                """,
                (delivered, detail["product_id"]),
            )

            if returned > 0:
                connection.execute(
                    """
                    UPDATE inventory_locations
                    SET stock_quantity = stock_quantity + ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE product_id = ?
                      AND location = 'warehouse'
                    """,
                    (returned, detail["product_id"]),
                )

                connection.execute(
                    """
                    INSERT INTO inventory_location_movements (
                        product_id,
                        movement_type,
                        source_location,
                        destination_location,
                        quantity,
                        reference,
                        shift_id,
                        notes
                    )
                    VALUES (?, 'transfer_in', 'store', 'warehouse',
                            ?, ?, ?, ?)
                    """,
                    (
                        detail["product_id"],
                        returned,
                        f"Liquidación #{delivery_id}",
                        delivery["shift_id"],
                        "Devolución de sobrantes a Bodega",
                    ),
                )

            connection.execute(
                """
                UPDATE delivery_details
                SET returned_quantity = ?,
                    damaged_quantity = ?,
                    sold_quantity = ?
                WHERE id = ?
                """,
                (returned, damaged, sold, detail["id"]),
            )

            total_sales += sold * detail["unit_price"]
            total_damaged += damaged

            connection.execute(
                """
                INSERT INTO inventory_location_movements (
                    product_id,
                    movement_type,
                    source_location,
                    destination_location,
                    quantity,
                    reference,
                    shift_id,
                    notes
                )
                VALUES (?, 'sale', 'store', NULL, ?, ?, ?, ?)
                """,
                (
                    detail["product_id"],
                    sold,
                    f"Liquidación #{delivery_id}",
                    delivery["shift_id"],
                    "Salida por venta resumida",
                ),
            ) if sold > 0 else None

            connection.execute(
                """
                INSERT INTO inventory_location_movements (
                    product_id,
                    movement_type,
                    source_location,
                    destination_location,
                    quantity,
                    reference,
                    shift_id,
                    notes
                )
                VALUES (?, 'damage', 'store', NULL, ?, ?, ?, ?)
                """,
                (
                    detail["product_id"],
                    damaged,
                    f"Liquidación #{delivery_id}",
                    delivery["shift_id"],
                    "Salida por producto dañado",
                ),
            ) if damaged > 0 else None

        connection.execute(
            """
            UPDATE product_deliveries
            SET status = 'settled',
                settled_at = CURRENT_TIMESTAMP,
                total_sales = ?,
                total_damaged = ?,
                notes = COALESCE(?, notes)
            WHERE id = ?
            """,
            (total_sales, total_damaged, notes, delivery_id),
        )

        connection.commit()

        return {
            "delivery_id": delivery_id,
            "total_sales": total_sales,
            "total_damaged": total_damaged,
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_delivery_by_shift(shift_id):
    connection = get_connection()

    try:
        delivery = connection.execute(
            """
            SELECT *
            FROM product_deliveries
            WHERE shift_id = ?
            """,
            (shift_id,),
        ).fetchone()

        if delivery is None:
            return None

        details = connection.execute(
            """
            SELECT
                dd.*,
                p.code,
                p.name
            FROM delivery_details dd
            INNER JOIN products p ON p.id = dd.product_id
            WHERE dd.delivery_id = ?
            ORDER BY p.code
            """,
            (delivery["id"],),
        ).fetchall()

        employees = connection.execute(
            """
            SELECT
                e.id,
                per.first_name,
                per.last_name
            FROM delivery_employees de
            INNER JOIN employees e ON e.id = de.employee_id
            INNER JOIN persons per ON per.id = e.person_id
            WHERE de.delivery_id = ?
            """,
            (delivery["id"],),
        ).fetchall()

        return {
            "delivery": delivery,
            "details": details,
            "employees": employees,
        }

    finally:
        connection.close()