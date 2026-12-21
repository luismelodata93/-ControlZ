from database.connection import get_connection


def create_financial_account(
    account_name,
    account_type,
    opening_balance=0,
):
    """
    Registra una cuenta financiera.
    """

    if not account_name or not account_name.strip():
        raise ValueError("El nombre de la cuenta es obligatorio.")

    if account_type not in (
        "cash",
        "bank",
        "digital_wallet",
        "other",
    ):
        raise ValueError("Tipo de cuenta no válido.")

    if opening_balance < 0:
        raise ValueError("El saldo inicial no puede ser negativo.")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO financial_accounts (
                account_name,
                account_type,
                opening_balance,
                current_balance
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                account_name.strip(),
                account_type,
                opening_balance,
                opening_balance,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_financial_accounts(include_inactive=False):
    """
    Consulta todas las cuentas financieras.
    """

    connection = get_connection()

    try:
        query = """
            SELECT
                id,
                account_name,
                account_type,
                opening_balance,
                current_balance,
                is_active,
                created_at,
                updated_at
            FROM financial_accounts
        """

        if not include_inactive:
            query += " WHERE is_active = 1"

        query += " ORDER BY account_name"

        return connection.execute(query).fetchall()

    finally:
        connection.close()


def get_financial_account_by_id(account_id):
    """
    Consulta una cuenta financiera por su identificador.
    """

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                id,
                account_name,
                account_type,
                opening_balance,
                current_balance,
                is_active,
                created_at,
                updated_at
            FROM financial_accounts
            WHERE id = ?
            """,
            (account_id,),
        ).fetchone()

    finally:
        connection.close()


def deactivate_financial_account(account_id):
    """
    Desactiva una cuenta sin eliminar su historial.
    """

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE financial_accounts
            SET is_active = 0,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
              AND is_active = 1
            """,
            (account_id,),
        )

        connection.commit()
        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def _register_financial_movement(
    connection,
    account_id,
    movement_type,
    amount,
    reference_type=None,
    reference_id=None,
    notes=None,
):
    """
    Registra un movimiento financiero utilizando
    una conexión y transacción existentes.
    """

    if movement_type not in ("income", "expense"):
        raise ValueError("Tipo de movimiento no válido.")

    if amount <= 0:
        raise ValueError("El valor debe ser mayor que cero.")

    account = connection.execute(
        """
        SELECT id, current_balance
        FROM financial_accounts
        WHERE id = ?
          AND is_active = 1
        """,
        (account_id,),
    ).fetchone()

    if account is None:
        raise ValueError("La cuenta no existe o está inactiva.")

    current_balance = account["current_balance"]

    if movement_type == "income":
        new_balance = current_balance + amount

    else:
        new_balance = current_balance - amount

        if new_balance < 0:
            raise ValueError(
                "Saldo insuficiente para realizar el egreso."
            )

    connection.execute(
        """
        INSERT INTO financial_movements (
            account_id,
            movement_type,
            amount,
            reference_type,
            reference_id,
            notes
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            account_id,
            movement_type,
            amount,
            reference_type,
            reference_id,
            notes,
        ),
    )

    connection.execute(
        """
        UPDATE financial_accounts
        SET current_balance = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (new_balance, account_id),
    )

    return new_balance


def register_financial_movement(
    account_id,
    movement_type,
    amount,
    reference_type=None,
    reference_id=None,
    notes=None,
):
    """
    Registra un ingreso o egreso y actualiza el saldo.
    """

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        new_balance = _register_financial_movement(
            connection=connection,
            account_id=account_id,
            movement_type=movement_type,
            amount=amount,
            reference_type=reference_type,
            reference_id=reference_id,
            notes=notes,
        )

        connection.commit()

        return new_balance

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_financial_movements(
    account_id=None,
    movement_type=None,
    limit=100,
):
    """
    Consulta el historial de movimientos financieros.
    Permite filtrar por cuenta y tipo de movimiento.
    """

    if movement_type not in (None, "income", "expense"):
        raise ValueError("Tipo de movimiento no válido.")

    if limit <= 0:
        raise ValueError("El límite debe ser mayor que cero.")

    connection = get_connection()

    try:
        query = """
            SELECT
                fm.id,
                fm.account_id,
                fa.account_name,
                fm.movement_type,
                fm.amount,
                fm.reference_type,
                fm.reference_id,
                fm.notes,
                fm.created_at
            FROM financial_movements fm
            INNER JOIN financial_accounts fa
                ON fa.id = fm.account_id
            WHERE 1 = 1
        """

        parameters = []

        if account_id is not None:
            query += " AND fm.account_id = ?"
            parameters.append(account_id)

        if movement_type is not None:
            query += " AND fm.movement_type = ?"
            parameters.append(movement_type)

        query += " ORDER BY fm.id DESC LIMIT ?"
        parameters.append(limit)

        return connection.execute(
            query,
            parameters,
        ).fetchall()

    finally:
        connection.close()
        

