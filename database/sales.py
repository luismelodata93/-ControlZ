from database.connection import get_connection
from database.financial_accounts import _register_financial_movement


DEFAULT_CUSTOMER_DOCUMENT = "222222222"


def _get_default_customer(connection):
    customer = connection.execute(
        """
        SELECT tp.id
        FROM third_parties tp
        INNER JOIN persons p ON p.id = tp.person_id
        WHERE p.document_number = ?
          AND tp.is_customer = 1
          AND tp.is_active = 1
          AND p.is_active = 1
        """,
        (DEFAULT_CUSTOMER_DOCUMENT,),
    ).fetchone()

    if customer is None:
        raise ValueError("No existe un cliente predeterminado activo.")

    return customer["id"]


def _generate_sale_number(connection):
    last_sale = connection.execute(
        """
        SELECT MAX(CAST(SUBSTR(sale_number, 3) AS INTEGER)) AS last_number
        FROM sales
        WHERE sale_number LIKE 'DR%'
        """
    ).fetchone()

    next_number = (last_sale["last_number"] or 0) + 1
    return f"DR{next_number:05d}"


def create_sale(items, shift_id, payments=None, third_party_id=None, discount=0):
    if not items:
        raise ValueError("La venta debe contener al menos un producto.")

    if discount < 0:
        raise ValueError("El descuento no puede ser negativo.")

    if payments is None:
        payments = []

    if not isinstance(payments, list):
        raise ValueError("Los pagos deben proporcionarse como una lista.")

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        # Verificar que el turno exista y permanezca abierto.
        shift = connection.execute(
            """
            SELECT id
            FROM cash_shifts
            WHERE id = ?
              AND status = 'open'
            """,
            (shift_id,),
        ).fetchone()

        if shift is None:
            raise ValueError("El turno no existe o ya está cerrado.")

        if third_party_id is None:
            third_party_id = _get_default_customer(connection)

        customer = connection.execute(
            """
            SELECT id
            FROM third_parties
            WHERE id = ?
              AND is_customer = 1
              AND is_active = 1
            """,
            (third_party_id,),
        ).fetchone()

        if customer is None:
            raise ValueError("El cliente no existe o está inactivo.")

        subtotal = 0
        sale_details = []

        for item in items:
            product = connection.execute(
                """
                SELECT id, name, sale_price, product_type
                FROM products
                WHERE id = ?
                  AND is_active = 1
                """,
                (item["product_id"],),
            ).fetchone()

            if product is None:
                raise ValueError(
                    f"Producto no disponible: {item['product_id']}"
                )

            quantity = item["quantity"]
            item_discount = item.get("discount", 0)

            if quantity <= 0:
                raise ValueError("La cantidad debe ser mayor que cero.")

            if item_discount < 0:
                raise ValueError("El descuento del producto no puede ser negativo.")

            unit_price = product["sale_price"]
            line_subtotal = round(quantity * unit_price) - item_discount

            if line_subtotal < 0:
                raise ValueError("El descuento supera el valor del producto.")

            subtotal += line_subtotal

            sale_details.append(
                {
                    "product_id": product["id"],
                    "product_name": product["name"],
                    "product_type": product["product_type"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "discount": item_discount,
                    "subtotal": line_subtotal,
                }
            )

        total = subtotal - discount

        if total < 0:
            raise ValueError("El descuento supera el subtotal de la venta.")

        total_paid = 0

        for payment in payments:
            if not isinstance(payment, dict):
                raise ValueError("Cada pago debe ser un diccionario.")

            account_id = payment.get("account_id")
            amount = payment.get("amount")
            payment_method = payment.get("payment_method")

            if (
                not isinstance(account_id, int)
                or isinstance(account_id, bool)
                or account_id <= 0
            ):
                raise ValueError("La cuenta financiera no es válida.")

            if (
                not isinstance(amount, int)
                or isinstance(amount, bool)
                or amount <= 0
            ):
                raise ValueError("El valor de cada pago debe ser un entero mayor que cero.")

            if payment_method not in ("cash", "transfer", "card", "other"):
                raise ValueError("Método de pago no válido.")

            total_paid += amount

        if total_paid > total:
            raise ValueError("Los pagos superan el total de la venta.")

        if total_paid == total:
            status = "paid"
        elif total_paid > 0:
            status = "partial"
        else:
            status = "pending"

        sale_number = _generate_sale_number(connection)

        cursor = connection.execute(
            """
            INSERT INTO sales (
                sale_number,
                third_party_id,
                shift_id,
                subtotal,
                discount,
                total,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sale_number,
                third_party_id,
                shift_id,
                subtotal,
                discount,
                total,
                status,
            ),
        )

        sale_id = cursor.lastrowid

        for detail in sale_details:
            connection.execute(
                """
                INSERT INTO sale_details (
                    sale_id,
                    product_id,
                    product_name,
                    quantity,
                    unit_price,
                    discount,
                    subtotal
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sale_id,
                    detail["product_id"],
                    detail["product_name"],
                    detail["quantity"],
                    detail["unit_price"],
                    detail["discount"],
                    detail["subtotal"],
                ),
            )

            # Los servicios no modifican el inventario.
            if detail["product_type"] == "product":
                inventory = connection.execute(
                    """
                    SELECT stock_quantity
                    FROM inventory
                    WHERE product_id = ?
                    """,
                    (detail["product_id"],),
                ).fetchone()

                if inventory is None:
                    raise ValueError(
                        f"El producto {detail['product_id']} "
                        "no tiene registro de inventario."
                    )

                previous_stock = inventory["stock_quantity"]
                new_stock = previous_stock - detail["quantity"]

                if new_stock < 0:
                    raise ValueError(
                        f"Existencias insuficientes para "
                        f"{detail['product_name']}."
                    )

                connection.execute(
                    """
                    UPDATE inventory
                    SET stock_quantity = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE product_id = ?
                    """,
                    (new_stock, detail["product_id"]),
                )

                connection.execute(
                    """
                    INSERT INTO inventory_movements (
                        product_id,
                        movement_type,
                        quantity,
                        previous_stock,
                        new_stock,
                        reference,
                        notes
                    )
                    VALUES (?, 'sale', ?, ?, ?, ?, ?)
                    """,
                    (
                        detail["product_id"],
                        detail["quantity"],
                        previous_stock,
                        new_stock,
                        sale_number,
                        f"Salida por venta {sale_number}",
                    ),
                )

        # Registrar ingresos y pagos.
        for payment in payments:
            _register_financial_movement(
                connection=connection,
                account_id=payment["account_id"],
                movement_type="income",
                amount=payment["amount"],
                reference_type="sale",
                reference_id=sale_id,
                notes=f"Ingreso por venta {sale_number}",
            )

            connection.execute(
                """
                INSERT INTO payments (
                    sale_id,
                    account_id,
                    shift_id,
                    payment_method,
                    amount,
                    reference
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    sale_id,
                    payment["account_id"],
                    shift_id,
                    payment["payment_method"],
                    payment["amount"],
                    payment.get("reference"),
                ),
            )

        connection.commit()
        return sale_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_sales(include_cancelled=False):
    connection = get_connection()

    try:
        query = """
            SELECT
                s.id,
                s.sale_number,
                s.third_party_id,
                s.sale_date,
                s.subtotal,
                s.discount,
                s.total,
                s.status,
                COALESCE(SUM(
                    CASE
                        WHEN s.status != 'cancelled'
                        THEN p.amount
                        ELSE 0
                    END
                ), 0) AS total_paid
            FROM sales s
            LEFT JOIN payments p ON p.sale_id = s.id
        """

        if not include_cancelled:
            query += " WHERE s.status != 'cancelled'"

        query += """
            GROUP BY s.id
            ORDER BY s.id DESC
        """

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_sale_by_id(sale_id):
    connection = get_connection()

    try:
        sale = connection.execute(
            """
            SELECT *
            FROM sales
            WHERE id = ?
            """,
            (sale_id,),
        ).fetchone()

        if sale is None:
            return None

        details = connection.execute(
            """
            SELECT *
            FROM sale_details
            WHERE sale_id = ?
            ORDER BY id
            """,
            (sale_id,),
        ).fetchall()

        payments = connection.execute(
            """
            SELECT *
            FROM payments
            WHERE sale_id = ?
            ORDER BY payment_date, id
            """,
            (sale_id,),
        ).fetchall()

        return {
            "sale": sale,
            "details": details,
            "payments": payments,
        }

    finally:
        connection.close()


def cancel_sale(sale_id):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        sale = connection.execute(
            """
            SELECT *
            FROM sales
            WHERE id = ?
            """,
            (sale_id,),
        ).fetchone()

        if sale is None:
            raise ValueError("La venta no existe.")

        if sale["status"] == "cancelled":
            raise ValueError("La venta ya está anulada.")

        details = connection.execute(
            """
            SELECT
                sd.product_id,
                sd.product_name,
                sd.quantity,
                p.product_type
            FROM sale_details sd
            INNER JOIN products p ON p.id = sd.product_id
            WHERE sd.sale_id = ?
            """,
            (sale_id,),
        ).fetchall()

        # Devolver al inventario los productos físicos.
        for detail in details:
            if detail["product_type"] != "product":
                continue

            inventory = connection.execute(
                """
                SELECT stock_quantity
                FROM inventory
                WHERE product_id = ?
                """,
                (detail["product_id"],),
            ).fetchone()

            if inventory is None:
                raise ValueError(
                    f"El producto {detail['product_id']} "
                    "no tiene registro de inventario."
                )

            previous_stock = inventory["stock_quantity"]
            new_stock = previous_stock + detail["quantity"]

            connection.execute(
                """
                UPDATE inventory
                SET stock_quantity = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = ?
                """,
                (new_stock, detail["product_id"]),
            )

            connection.execute(
                """
                INSERT INTO inventory_movements (
                    product_id,
                    movement_type,
                    quantity,
                    previous_stock,
                    new_stock,
                    reference,
                    notes
                )
                VALUES (?, 'sale_return', ?, ?, ?, ?, ?)
                """,
                (
                    detail["product_id"],
                    detail["quantity"],
                    previous_stock,
                    new_stock,
                    sale["sale_number"],
                    f"Devolución por anulación de venta {sale['sale_number']}",
                ),
            )

        # Revertir los ingresos recibidos.
        payments = connection.execute(
            """
            SELECT account_id, amount
            FROM payments
            WHERE sale_id = ?
            """,
            (sale_id,),
        ).fetchall()

        for payment in payments:
            if payment["account_id"] is None:
                raise ValueError(
                    "No se puede anular automáticamente una venta "
                    "con pagos históricos sin cuenta financiera."
                )

            _register_financial_movement(
                connection=connection,
                account_id=payment["account_id"],
                movement_type="expense",
                amount=payment["amount"],
                reference_type="sale_cancellation",
                reference_id=sale_id,
                notes=f"Reversión de venta {sale['sale_number']}",
            )

        connection.execute(
            """
            UPDATE sales
            SET status = 'cancelled'
            WHERE id = ?
            """,
            (sale_id,),
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()