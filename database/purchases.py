from datetime import date, datetime

from database.connection import get_connection
from database.financial_accounts import _register_financial_movement


def create_purchase_draft(
    third_party_id,
    invoice_number,
    items,
    payment_condition,
    discount=0,
    notes=None,
    purchase_date=None,
):
    """
    Crea un borrador de compra sin modificar el inventario.
    """

    if not invoice_number or not invoice_number.strip():
        raise ValueError("El número de factura es obligatorio.")

    if not items:
        raise ValueError("La compra debe contener al menos un producto.")

    if payment_condition not in ("cash", "credit", "partial"):
        raise ValueError("Condición de pago no válida.")

    if discount < 0:
        raise ValueError("El descuento no puede ser negativo.")

    if purchase_date is None:
        purchase_date = date.today().isoformat()
    elif isinstance(purchase_date, date):
        purchase_date = purchase_date.isoformat()
    else:
        try:
            purchase_date = datetime.strptime(str(purchase_date), "%Y-%m-%d").date().isoformat()
        except ValueError as error:
            raise ValueError("La fecha de compra debe tener el formato AAAA-MM-DD.") from error

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        supplier = connection.execute(
            """
            SELECT id
            FROM third_parties
            WHERE id = ?
              AND is_supplier = 1
              AND is_active = 1
            """,
            (third_party_id,),
        ).fetchone()

        if supplier is None:
            raise ValueError("El proveedor no existe o está inactivo.")

        subtotal = 0
        purchase_details = []

        for item in items:
            product = connection.execute(
                """
                SELECT id, name, product_type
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

            if product["product_type"] != "product":
                raise ValueError(
                    "No se pueden registrar servicios en una compra de inventario."
                )

            quantity = item["quantity"]
            unit_cost = item["unit_cost"]
            item_discount = item.get("discount", 0)

            if quantity <= 0:
                raise ValueError("La cantidad debe ser mayor que cero.")

            if unit_cost < 0:
                raise ValueError("El costo unitario no puede ser negativo.")

            if item_discount < 0:
                raise ValueError("El descuento no puede ser negativo.")

            line_subtotal = round(quantity * unit_cost) - item_discount

            if line_subtotal < 0:
                raise ValueError(
                    "El descuento supera el valor del producto."
                )

            subtotal += line_subtotal

            purchase_details.append(
                {
                    "product_id": product["id"],
                    "product_name": product["name"],
                    "quantity": quantity,
                    "unit_cost": unit_cost,
                    "discount": item_discount,
                    "subtotal": line_subtotal,
                }
            )

        total = subtotal - discount

        if total < 0:
            raise ValueError(
                "El descuento general supera el subtotal de la compra."
            )

        last_purchase = connection.execute(
            """
            SELECT MAX(
                CAST(SUBSTR(purchase_number, 3) AS INTEGER)
            ) AS last_number
            FROM purchases
            WHERE purchase_number LIKE 'CP%'
            """
        ).fetchone()

        next_number = (last_purchase["last_number"] or 0) + 1
        purchase_number = f"CP{next_number:05d}"

        cursor = connection.execute(
            """
            INSERT INTO purchases (
                purchase_number,
                third_party_id,
                invoice_number,
                purchase_date,
                payment_condition,
                subtotal,
                discount,
                total,
                status,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?)
            """,
            (
                purchase_number,
                third_party_id,
                invoice_number.strip(),
                purchase_date,
                payment_condition,
                subtotal,
                discount,
                total,
                notes,
            ),
        )

        purchase_id = cursor.lastrowid

        for detail in purchase_details:
            connection.execute(
                """
                INSERT INTO purchase_details (
                    purchase_id,
                    product_id,
                    product_name,
                    quantity,
                    unit_cost,
                    discount,
                    subtotal
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    purchase_id,
                    detail["product_id"],
                    detail["product_name"],
                    detail["quantity"],
                    detail["unit_cost"],
                    detail["discount"],
                    detail["subtotal"],
                ),
            )

        connection.commit()

        return purchase_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_purchases(include_cancelled=False):
    """
    Consulta las compras registradas.
    Por defecto excluye las compras anuladas.
    """

    connection = get_connection()

    try:
        query = """
            SELECT
                p.id,
                p.purchase_number,
                p.third_party_id,
                p.invoice_number,
                p.purchase_date,
                p.payment_condition,
                p.subtotal,
                p.discount,
                p.total,
                p.status,
                COALESCE(SUM(pp.amount), 0) AS total_paid
            FROM purchases p
            LEFT JOIN purchase_payments pp
                ON pp.purchase_id = p.id
        """

        if not include_cancelled:
            query += " WHERE p.status != 'cancelled'"

        query += """
            GROUP BY p.id
            ORDER BY p.id DESC
        """

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_purchase_by_id(purchase_id):
    """
    Consulta una compra con sus detalles y pagos.
    """

    connection = get_connection()

    try:
        purchase = connection.execute(
            """
            SELECT
                p.*,
                per.first_name,
                per.last_name,
                per.business_name,
                per.document_number
            FROM purchases p
            INNER JOIN third_parties tp
                ON tp.id = p.third_party_id
            INNER JOIN persons per
                ON per.id = tp.person_id
            WHERE p.id = ?
            """,
            (purchase_id,),
        ).fetchone()

        if purchase is None:
            return None

        details = connection.execute(
            """
            SELECT *
            FROM purchase_details
            WHERE purchase_id = ?
            ORDER BY id
            """,
            (purchase_id,),
        ).fetchall()

        payments = connection.execute(
            """
            SELECT *
            FROM purchase_payments
            WHERE purchase_id = ?
            ORDER BY payment_date, id
            """,
            (purchase_id,),
        ).fetchall()

        return {
            "purchase": purchase,
            "details": details,
            "payments": payments,
        }

    finally:
        connection.close()


def _validate_purchase_payments(purchase, payments):
    """
    Valida los pagos según la condición de la compra.
    """

    if payments is None:
        payments = []

    if not isinstance(payments, list):
        raise ValueError("Los pagos deben proporcionarse como una lista.")

    payment_condition = purchase["payment_condition"]
    purchase_total = purchase["total"]

    if payment_condition == "credit":
        if payments:
            raise ValueError(
                "Una compra a crédito no admite pagos iniciales."
            )
        return payments

    if payment_condition == "cash" and not payments:
        raise ValueError(
            "Una compra de contado debe pagarse completamente."
        )

    if payment_condition == "partial" and not payments:
        raise ValueError(
            "Una compra parcial debe registrar al menos un abono."
        )

    total_payments = 0

    for payment in payments:
        if not isinstance(payment, dict):
            raise ValueError("Cada pago debe ser un diccionario.")

        account_id = payment.get("account_id")
        payment_method = payment.get("payment_method")
        amount = payment.get("amount")

        if (
            not isinstance(account_id, int)
            or isinstance(account_id, bool)
            or account_id <= 0
        ):
            raise ValueError("La cuenta financiera no es válida.")

        if payment_method not in ("cash", "transfer", "card", "other"):
            raise ValueError("Método de pago no válido.")

        if (
            not isinstance(amount, int)
            or isinstance(amount, bool)
            or amount <= 0
        ):
            raise ValueError(
                "El importe de cada pago debe ser un entero mayor que cero."
            )

        total_payments += amount

    if payment_condition == "cash" and total_payments != purchase_total:
        raise ValueError(
            "Los pagos de contado deben ser iguales al total de la compra."
        )

    if payment_condition == "partial":
        if total_payments >= purchase_total:
            raise ValueError(
                "El abono debe ser mayor que cero e inferior al total."
            )

    return payments


def confirm_purchase(purchase_id, payments=None):
    """
    Confirma una compra y actualiza inventario y finanzas.

    Toda la operación se ejecuta dentro de una única transacción.
    """

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        purchase = connection.execute(
            """
            SELECT *
            FROM purchases
            WHERE id = ?
            """,
            (purchase_id,),
        ).fetchone()

        if purchase is None:
            raise ValueError("La compra no existe.")

        if purchase["status"] != "draft":
            raise ValueError(
                "Solamente se pueden confirmar compras en borrador."
            )

        details = connection.execute(
            """
            SELECT *
            FROM purchase_details
            WHERE purchase_id = ?
            ORDER BY id
            """,
            (purchase_id,),
        ).fetchall()

        if not details:
            raise ValueError("La compra no contiene productos.")

        payments = _validate_purchase_payments(purchase, payments)

        # 1. Actualizar inventario y registrar movimientos.

        for detail in details:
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
                (
                    new_stock,
                    detail["product_id"],
                ),
            )

            # La compra ingresa físicamente a Bodega.
            warehouse = connection.execute(
                """
                SELECT stock_quantity
                FROM inventory_locations
                WHERE product_id = ?
                  AND location = 'warehouse'
                """,
                (detail["product_id"],),
            ).fetchone()

            if warehouse is None:
                raise ValueError(
                    f"El producto {detail['product_id']} "
                    "no tiene ubicación de Bodega inicializada."
                )

            connection.execute(
                """
                UPDATE inventory_locations
                SET stock_quantity = stock_quantity + ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE product_id = ?
                  AND location = 'warehouse'
                """,
                (detail["quantity"], detail["product_id"]),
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
                    purchase_id,
                    notes
                )
                VALUES (?, 'purchase', ?, ?, ?, ?, ?, ?)
                """,
                (
                    detail["product_id"],
                    detail["quantity"],
                    previous_stock,
                    new_stock,
                    purchase["invoice_number"],
                    purchase_id,
                    f"Entrada por compra {purchase['purchase_number']}",
                ),
            )

        # 2. Registrar pagos y egresos financieros.

        for payment in payments:
            account_id = payment["account_id"]
            amount = payment["amount"]
            payment_method = payment["payment_method"]
            reference = payment.get("reference")
            notes = payment.get("notes")

            # Registra el egreso y actualiza el saldo de la cuenta.
            # La función utiliza la misma conexión y transacción.

            _register_financial_movement(
                connection=connection,
                account_id=account_id,
                movement_type="expense",
                amount=amount,
                reference_type="purchase",
                reference_id=purchase_id,
                notes=(
                    f"Pago de compra {purchase['purchase_number']}. "
                    f"{notes or ''}"
                ).strip(),
            )

            # Registrar el pago asociado a la compra.

            connection.execute(
                """
                INSERT INTO purchase_payments (
                    purchase_id,
                    account_id,
                    payment_method,
                    amount,
                    reference,
                    notes
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    purchase_id,
                    account_id,
                    payment_method,
                    amount,
                    reference,
                    notes,
                ),
            )

        # 3. Confirmar la compra.

        connection.execute(
            """
            UPDATE purchases
            SET status = 'confirmed',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (purchase_id,),
        )

        connection.commit()

        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()