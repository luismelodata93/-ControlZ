from database.connection import get_connection
import json


def _require_admin(connection, user_id):
    if user_id is None:
        raise PermissionError("Se requiere un usuario administrador.")
    user = connection.execute(
        "SELECT role, is_active FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if user is None or not user["is_active"] or user["role"] != "admin":
        raise PermissionError("Esta operación está reservada al usuario administrador.")


def create_financial_account(account_name, account_type, opening_balance=0, user_id=None):
    if not account_name or not account_name.strip():
        raise ValueError("El nombre de la cuenta es obligatorio.")
    if account_type not in ("cash", "bank", "digital_wallet", "other"):
        raise ValueError("Tipo de cuenta no válido.")
    if opening_balance < 0:
        raise ValueError("El saldo inicial no puede ser negativo.")
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            """INSERT INTO financial_accounts
               (account_name, account_type, opening_balance, current_balance)
               VALUES (?, ?, ?, ?)""",
            (account_name.strip(), account_type, opening_balance, opening_balance),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def admin_create_financial_account(account_name, account_type, opening_balance, user_id):
    """Crea una cuenta desde la interfaz administrativa autenticada."""
    connection = get_connection()
    try:
        _require_admin(connection, user_id)
    finally:
        connection.close()
    return create_financial_account(account_name, account_type, opening_balance)


def get_all_financial_accounts(include_inactive=False):
    connection = get_connection()
    try:
        query = """SELECT id, account_name, account_type, opening_balance,
                          current_balance, is_active, created_at, updated_at
                   FROM financial_accounts"""
        if not include_inactive:
            query += " WHERE is_active = 1"
        return connection.execute(query + " ORDER BY account_name").fetchall()
    finally:
        connection.close()


def get_financial_account_by_id(account_id):
    connection = get_connection()
    try:
        return connection.execute(
            """SELECT id, account_name, account_type, opening_balance,
                      current_balance, is_active, created_at, updated_at
               FROM financial_accounts WHERE id = ?""", (account_id,)
        ).fetchone()
    finally:
        connection.close()


def update_financial_account(account_id, account_name, account_type, user_id=None, reason=None):
    if not account_name or not account_name.strip():
        raise ValueError("El nombre de la cuenta es obligatorio.")
    if account_type not in ("cash", "bank", "digital_wallet", "other"):
        raise ValueError("Tipo de cuenta no válido.")
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        _require_admin(connection, user_id)
        old = connection.execute("SELECT account_name, account_type FROM financial_accounts WHERE id=?", (account_id,)).fetchone()
        if old is None:
            raise ValueError("La cuenta financiera no existe.")
        connection.execute(
            """UPDATE financial_accounts SET account_name=?, account_type=?,
                      updated_at=CURRENT_TIMESTAMP WHERE id=?""",
            (account_name.strip(), account_type, account_id),
        )
        connection.execute(
            """INSERT INTO audit_log
               (user_id, entity_type, entity_id, action, reason, previous_values, new_values)
               VALUES (?, 'financial_account', ?, 'update', ?, ?, ?)""",
            (user_id, account_id, (reason or "Edición de datos de cuenta").strip(),
             json.dumps(dict(old), ensure_ascii=False),
             json.dumps({"account_name": account_name.strip(), "account_type": account_type}, ensure_ascii=False)),
        )
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def deactivate_financial_account(account_id, user_id=None, reason=None):
    """Desactiva una cuenta.

    La interfaz administrativa siempre debe enviar user_id, que se valida como
    administrador y queda registrado en audit_log. Se conserva la llamada
    histórica sin user_id para compatibilidad con integraciones y pruebas
    existentes; esa ruta no crea un registro de auditoría sin usuario.
    """
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        if user_id is not None:
            _require_admin(connection, user_id)
        old = connection.execute(
            "SELECT is_active FROM financial_accounts WHERE id=?", (account_id,)
        ).fetchone()
        if old is None:
            raise ValueError("La cuenta financiera no existe.")
        connection.execute(
            "UPDATE financial_accounts SET is_active=0, updated_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND is_active=1", (account_id,)
        )
        if user_id is not None:
            connection.execute(
                """INSERT INTO audit_log
                   (user_id, entity_type, entity_id, action, reason, previous_values, new_values)
                   VALUES (?, 'financial_account', ?, 'delete', ?, ?, ?)""",
                (user_id, account_id, (reason or "Desactivación de cuenta").strip(),
                 json.dumps(dict(old)), json.dumps({"is_active": 0})),
            )
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _register_financial_movement(connection, account_id, movement_type, amount,
                                 reference_type=None, reference_id=None, notes=None):
    if movement_type not in ("income", "expense"):
        raise ValueError("Tipo de movimiento no válido.")
    if amount <= 0:
        raise ValueError("El valor debe ser mayor que cero.")
    account = connection.execute(
        "SELECT id, current_balance FROM financial_accounts WHERE id=? AND is_active=1", (account_id,)
    ).fetchone()
    if account is None:
        raise ValueError("La cuenta no existe o está inactiva.")
    new_balance = account["current_balance"] + amount if movement_type == "income" else account["current_balance"] - amount
    if new_balance < 0:
        raise ValueError("Saldo insuficiente para realizar el egreso.")
    connection.execute(
        """INSERT INTO financial_movements
           (account_id, movement_type, amount, reference_type, reference_id, notes)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (account_id, movement_type, amount, reference_type, reference_id, notes),
    )
    connection.execute(
        "UPDATE financial_accounts SET current_balance=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (new_balance, account_id),
    )
    return new_balance


def register_financial_movement(account_id, movement_type, amount,
                                reference_type=None, reference_id=None, notes=None):
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        new_balance = _register_financial_movement(
            connection, account_id, movement_type, amount, reference_type, reference_id, notes
        )
        connection.commit()
        return new_balance
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def admin_register_movement(account_id, movement_type, amount, reason, user_id):
    if not reason or not reason.strip():
        raise ValueError("El motivo es obligatorio.")
    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        _require_admin(connection, user_id)
        account = connection.execute(
            "SELECT current_balance FROM financial_accounts WHERE id=?", (account_id,)
        ).fetchone()
        if account is None:
            raise ValueError("La cuenta financiera no existe.")
        old_balance = account["current_balance"]
        new_balance = _register_financial_movement(
            connection, account_id, movement_type, amount,
            reference_type="admin_adjustment", notes=reason.strip()
        )
        connection.execute(
            """INSERT INTO audit_log
               (user_id, entity_type, entity_id, action, reason, previous_values, new_values)
               VALUES (?, 'financial_account', ?, 'update', ?, ?, ?)""",
            (user_id, account_id, reason.strip(), json.dumps({"current_balance": old_balance}),
             json.dumps({"current_balance": new_balance, "movement_type": movement_type, "amount": amount})),
        )
        connection.commit()
        return new_balance
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_financial_movements(account_id=None, movement_type=None, limit=100):
    if movement_type not in (None, "income", "expense"):
        raise ValueError("Tipo de movimiento no válido.")
    if limit <= 0:
        raise ValueError("El límite debe ser mayor que cero.")
    connection = get_connection()
    try:
        query = """SELECT fm.id, fm.account_id, fa.account_name, fm.movement_type,
                          fm.amount, fm.reference_type, fm.reference_id, fm.notes, fm.created_at
                   FROM financial_movements fm JOIN financial_accounts fa ON fa.id=fm.account_id
                   WHERE 1=1"""
        params = []
        if account_id is not None:
            query += " AND fm.account_id=?"
            params.append(account_id)
        if movement_type is not None:
            query += " AND fm.movement_type=?"
            params.append(movement_type)
        return connection.execute(query + " ORDER BY fm.id DESC LIMIT ?", params + [limit]).fetchall()
    finally:
        connection.close()
