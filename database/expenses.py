from database.connection import get_connection
from database.financial_accounts import _register_financial_movement


def _generate_expense_number(connection):
    last_expense = connection.execute(
        """
        SELECT MAX(CAST(SUBSTR(expense_number, 3) AS INTEGER)) AS last_number
        FROM expenses
        WHERE expense_number LIKE 'EG%'
        """
    ).fetchone()
    return f"EG{(last_expense['last_number'] or 0) + 1:05d}"


def get_expense_classes(active_only=True):
    connection = get_connection()
    try:
        query = "SELECT * FROM expense_classes"
        if active_only:
            query += " WHERE is_active = 1"
        return connection.execute(query + " ORDER BY name").fetchall()
    finally:
        connection.close()


def create_expense_class(name, description=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("El nombre de la clase es obligatorio.")
    connection = get_connection()
    try:
        cursor = connection.execute(
            "INSERT INTO expense_classes (name, description) VALUES (?, ?)",
            (name, description),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def set_expense_class_active(class_id, is_active):
    connection = get_connection()
    try:
        cursor = connection.execute(
            "UPDATE expense_classes SET is_active = ? WHERE id = ?",
            (1 if is_active else 0, class_id),
        )
        if not cursor.rowcount:
            raise ValueError("La clase de gasto no existe.")
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_expense_types(class_id=None, active_only=True):
    connection = get_connection()
    try:
        query = """
            SELECT et.*, ec.name AS class_name
            FROM expense_types et
            JOIN expense_classes ec ON ec.id = et.class_id
            WHERE 1 = 1
        """
        params = []
        if class_id is not None:
            query += " AND et.class_id = ?"
            params.append(class_id)
        if active_only:
            query += " AND et.is_active = 1 AND ec.is_active = 1"
        return connection.execute(query + " ORDER BY ec.name, et.name", params).fetchall()
    finally:
        connection.close()


def create_expense_type(class_id, name, description=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("El nombre del tipo de gasto es obligatorio.")
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT id FROM expense_classes WHERE id = ? AND is_active = 1",
            (class_id,),
        ).fetchone()
        if row is None:
            raise ValueError("La clase de gasto no existe o está inactiva.")
        cursor = connection.execute(
            """
            INSERT INTO expense_types (class_id, name, description)
            VALUES (?, ?, ?)
            """,
            (class_id, name, description),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def set_expense_type_active(type_id, is_active):
    connection = get_connection()
    try:
        cursor = connection.execute(
            "UPDATE expense_types SET is_active = ? WHERE id = ?",
            (1 if is_active else 0, type_id),
        )
        if not cursor.rowcount:
            raise ValueError("El tipo de gasto no existe.")
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_expense(
    account_id, category, description, amount, expense_date=None,
    reference=None, notes=None, shift_id=None, class_id=None,
    type_id=None, user_id=None,
):
    """
    Registra un gasto. Los gastos nuevos de clase Local requieren turno.
    Se admite asociar gastos a turnos abiertos o cerrados.
    """
    if not category or not category.strip():
        raise ValueError("La categoría es obligatoria.")
    if not description or not description.strip():
        raise ValueError("La descripción es obligatoria.")
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        raise ValueError("El importe debe ser un entero mayor que cero.")

    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        account = connection.execute(
            "SELECT id FROM financial_accounts WHERE id = ? AND is_active = 1",
            (account_id,),
        ).fetchone()
        if account is None:
            raise ValueError("La cuenta no existe o está inactiva.")

        expense_class = None
        if class_id is not None:
            expense_class = connection.execute(
                """
                SELECT id, name FROM expense_classes
                WHERE id = ? AND is_active = 1
                """,
                (class_id,),
            ).fetchone()
            if expense_class is None:
                raise ValueError("La clase de gasto no existe o está inactiva.")
            if expense_class["name"].strip().casefold() == "local" and shift_id is None:
                raise ValueError("Los gastos de local deben asociarse a un turno.")

        if type_id is not None:
            expense_type = connection.execute(
                """
                SELECT id, class_id FROM expense_types
                WHERE id = ? AND is_active = 1
                """,
                (type_id,),
            ).fetchone()
            if expense_type is None:
                raise ValueError("El tipo de gasto no existe o está inactivo.")
            if class_id is None or expense_type["class_id"] != class_id:
                raise ValueError("El tipo de gasto no corresponde a la clase seleccionada.")
        elif class_id is not None:
            raise ValueError("Debe seleccionar un tipo de gasto.")

        if shift_id is not None:
            shift = connection.execute(
                "SELECT id FROM cash_shifts WHERE id = ?", (shift_id,)
            ).fetchone()
            if shift is None:
                raise ValueError("El turno seleccionado no existe.")

        if user_id is not None:
            user = connection.execute(
                "SELECT id FROM users WHERE id = ? AND is_active = 1",
                (user_id,),
            ).fetchone()
            if user is None:
                raise ValueError("El usuario no existe o está inactivo.")

        expense_number = _generate_expense_number(connection)
        cursor = connection.execute(
            """
            INSERT INTO expenses (
                expense_number, account_id, shift_id, category, description,
                amount, expense_date, reference, notes, class_id, type_id, created_by
            )
            VALUES (?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP), ?, ?, ?, ?, ?)
            """,
            (
                expense_number, account_id, shift_id, category.strip(),
                description.strip(), amount, expense_date, reference, notes,
                class_id, type_id, user_id,
            ),
        )
        expense_id = cursor.lastrowid
        _register_financial_movement(
            connection=connection,
            account_id=account_id,
            movement_type="expense",
            amount=amount,
            reference_type="expense",
            reference_id=expense_id,
            notes=f"{expense_number}: {description.strip()}",
        )
        connection.commit()
        return expense_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_all_expenses(include_cancelled=False, shift_id=None):
    connection = get_connection()
    try:
        query = """
            SELECT e.*, fa.account_name,
                   ec.name AS class_name, et.name AS type_name,
                   u.username AS created_by_username
            FROM expenses e
            JOIN financial_accounts fa ON fa.id = e.account_id
            LEFT JOIN expense_classes ec ON ec.id = e.class_id
            LEFT JOIN expense_types et ON et.id = e.type_id
            LEFT JOIN users u ON u.id = e.created_by
            WHERE 1 = 1
        """
        params = []
        if not include_cancelled:
            query += " AND e.status != 'cancelled'"
        if shift_id is not None:
            query += " AND e.shift_id = ?"
            params.append(shift_id)
        return connection.execute(query + " ORDER BY e.id DESC", params).fetchall()
    finally:
        connection.close()


def get_expense_by_id(expense_id):
    connection = get_connection()
    try:
        return connection.execute(
            """
            SELECT e.*, fa.account_name,
                   ec.name AS class_name, et.name AS type_name,
                   u.username AS created_by_username
            FROM expenses e
            JOIN financial_accounts fa ON fa.id = e.account_id
            LEFT JOIN expense_classes ec ON ec.id = e.class_id
            LEFT JOIN expense_types et ON et.id = e.type_id
            LEFT JOIN users u ON u.id = e.created_by
            WHERE e.id = ?
            """,
            (expense_id,),
        ).fetchone()
    finally:
        connection.close()


def _validate_audit_user(connection, user_id):
    """Valida que el responsable exista y esté activo."""
    if user_id is None:
        raise ValueError("No se pudo identificar al usuario responsable de la operación.")

    user = connection.execute(
        "SELECT id FROM users WHERE id = ? AND is_active = 1",
        (user_id,),
    ).fetchone()

    if user is None:
        raise ValueError("El usuario responsable no existe o está inactivo.")


def _write_expense_audit(
    connection,
    user_id,
    expense_id,
    action,
    reason,
    previous_values,
    new_values,
):
    """Escribe la auditoría dentro de la misma transacción del gasto."""
    import json

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("Debes indicar el motivo de la operación.")

    connection.execute(
        """
        INSERT INTO audit_log (
            user_id,
            entity_type,
            entity_id,
            action,
            reason,
            previous_values,
            new_values
        )
        VALUES (?, 'expense', ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            expense_id,
            action,
            clean_reason,
            json.dumps(previous_values, ensure_ascii=False, default=str),
            json.dumps(new_values, ensure_ascii=False, default=str),
        ),
    )


def cancel_expense(expense_id, user_id=None, reason=None):
    """
    Anula un gasto, reintegra el dinero a la cuenta y registra auditoría.

    user_id y reason son obligatorios para impedir anulaciones sin trazabilidad.
    El reintegro, cambio de estado y auditoría se confirman en una sola
    transacción: si una operación falla, ninguna queda aplicada.
    """
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        _validate_audit_user(connection, user_id)

        clean_reason = (reason or "").strip()
        if not clean_reason:
            raise ValueError("Debes indicar el motivo de la anulación.")

        expense = connection.execute(
            """
            SELECT
                id,
                expense_number,
                account_id,
                shift_id,
                category,
                description,
                amount,
                expense_date,
                reference,
                notes,
                class_id,
                type_id,
                status,
                created_by
            FROM expenses
            WHERE id = ?
            """,
            (expense_id,),
        ).fetchone()

        if expense is None:
            raise ValueError("El gasto que intentas anular no existe.")

        if expense["status"] != "paid":
            connection.rollback()
            return False

        previous_values = {
            "expense_number": expense["expense_number"],
            "account_id": expense["account_id"],
            "shift_id": expense["shift_id"],
            "category": expense["category"],
            "description": expense["description"],
            "amount": expense["amount"],
            "expense_date": expense["expense_date"],
            "reference": expense["reference"],
            "notes": expense["notes"],
            "class_id": expense["class_id"],
            "type_id": expense["type_id"],
            "status": expense["status"],
            "created_by": expense["created_by"],
        }
        new_values = dict(previous_values)
        new_values["status"] = "cancelled"

        _register_financial_movement(
            connection=connection,
            account_id=expense["account_id"],
            movement_type="income",
            amount=expense["amount"],
            reference_type="expense_cancellation",
            reference_id=expense_id,
            notes=(
                f"Anulación de {expense['expense_number']}: "
                f"{expense['description']}. Motivo: {clean_reason}"
            ),
        )

        connection.execute(
            """
            UPDATE expenses
            SET status = 'cancelled'
            WHERE id = ? AND status = 'paid'
            """,
            (expense_id,),
        )

        _write_expense_audit(
            connection=connection,
            user_id=user_id,
            expense_id=expense_id,
            action="delete",
            reason=clean_reason,
            previous_values=previous_values,
            new_values=new_values,
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_expense_audit(expense_id):
    """Devuelve la trazabilidad de modificaciones y anulaciones de un gasto."""
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                al.id,
                al.user_id,
                u.username,
                al.entity_type,
                al.entity_id,
                al.action,
                al.reason,
                al.previous_values,
                al.new_values,
                al.created_at
            FROM audit_log al
            JOIN users u ON u.id = al.user_id
            WHERE al.entity_type = 'expense'
              AND al.entity_id = ?
            ORDER BY al.id DESC
            """,
            (expense_id,),
        ).fetchall()

    finally:
        connection.close()
