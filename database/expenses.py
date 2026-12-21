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

    next_number = (last_expense["last_number"] or 0) + 1
    return f"EG{next_number:05d}"


def create_expense(
    account_id,
    category,
    description,
    amount,
    expense_date=None,
    reference=None,
    notes=None,
    shift_id=None,
):
    """
    Registra un gasto y descuenta el dinero de la cuenta.

    shift_id es opcional para permitir gastos administrativos que
    no pertenecen a un turno. Si se proporciona, el turno debe estar abierto.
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
            """
            SELECT id
            FROM financial_accounts
            WHERE id = ? AND is_active = 1
            """,
            (account_id,),
        ).fetchone()

        if account is None:
            raise ValueError("La cuenta no existe o está inactiva.")

        if shift_id is not None:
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

        expense_number = _generate_expense_number(connection)

        cursor = connection.execute(
            """
            INSERT INTO expenses (
                expense_number,
                account_id,
                shift_id,
                category,
                description,
                amount,
                expense_date,
                reference,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP), ?, ?)
            """,
            (
                expense_number,
                account_id,
                shift_id,
                category.strip(),
                description.strip(),
                amount,
                expense_date,
                reference,
                notes,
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
    """Consulta los gastos registrados, con filtro opcional por turno."""

    connection = get_connection()

    try:
        query = """
            SELECT
                e.id,
                e.expense_number,
                e.account_id,
                e.shift_id,
                fa.account_name,
                e.category,
                e.description,
                e.amount,
                e.expense_date,
                e.reference,
                e.notes,
                e.status,
                e.created_at
            FROM expenses e
            INNER JOIN financial_accounts fa
                ON fa.id = e.account_id
            WHERE 1 = 1
        """

        parameters = []

        if not include_cancelled:
            query += " AND e.status != 'cancelled'"

        if shift_id is not None:
            query += " AND e.shift_id = ?"
            parameters.append(shift_id)

        query += " ORDER BY e.id DESC"

        return connection.execute(query, parameters).fetchall()

    finally:
        connection.close()


def get_expense_by_id(expense_id):
    """Consulta un gasto por su identificador."""

    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                e.id,
                e.expense_number,
                e.account_id,
                e.shift_id,
                fa.account_name,
                e.category,
                e.description,
                e.amount,
                e.expense_date,
                e.reference,
                e.notes,
                e.status,
                e.created_at
            FROM expenses e
            INNER JOIN financial_accounts fa
                ON fa.id = e.account_id
            WHERE e.id = ?
            """,
            (expense_id,),
        ).fetchone()

    finally:
        connection.close()


def cancel_expense(expense_id):
    """Anula un gasto y devuelve el dinero a la cuenta."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        expense = connection.execute(
            """
            SELECT id, account_id, amount, description, expense_number
            FROM expenses
            WHERE id = ? AND status = 'paid'
            """,
            (expense_id,),
        ).fetchone()

        if expense is None:
            connection.rollback()
            return False

        _register_financial_movement(
            connection=connection,
            account_id=expense["account_id"],
            movement_type="income",
            amount=expense["amount"],
            reference_type="expense_cancellation",
            reference_id=expense_id,
            notes=(
                f"Anulación de {expense['expense_number']}: "
                f"{expense['description']}"
            ),
        )

        connection.execute(
            """
            UPDATE expenses
            SET status = 'cancelled'
            WHERE id = ?
            """,
            (expense_id,),
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()