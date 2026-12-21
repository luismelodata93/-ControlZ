from database.connection import get_connection

VALID_SHIFT_TYPES = ("morning", "afternoon")
VALID_SHIFT_STATUSES = ("open", "closed")


def open_shift(shift_date, shift_type, opening_cash, opened_by=None, notes=None):
    """Abre un turno de caja."""
    if shift_type not in VALID_SHIFT_TYPES:
        raise ValueError("El turno debe ser morning o afternoon.")
    if not isinstance(opening_cash, int) or isinstance(opening_cash, bool) or opening_cash < 0:
        raise ValueError("El efectivo inicial debe ser un entero mayor o igual a cero.")
    if not shift_date:
        raise ValueError("La fecha del turno es obligatoria.")

    connection = get_connection()
    try:
        with connection:
            existing = connection.execute(
                "SELECT id FROM cash_shifts WHERE shift_date = ? AND shift_type = ?",
                (shift_date, shift_type),
            ).fetchone()
            if existing:
                raise ValueError("Ya existe un turno de este tipo para la fecha indicada.")

            cursor = connection.execute(
                """
                INSERT INTO cash_shifts (
                    shift_date, shift_type, opening_cash, opened_by, notes
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (shift_date, shift_type, opening_cash, opened_by, notes),
            )
            shift_id = cursor.lastrowid
        return get_shift_by_id(shift_id)
    finally:
        connection.close()


def get_shift_by_id(shift_id):
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT * FROM cash_shifts WHERE id = ?", (shift_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def get_open_shift(shift_date=None, shift_type=None):
    query = "SELECT * FROM cash_shifts WHERE status = 'open'"
    parameters = []
    if shift_date:
        query += " AND shift_date = ?"
        parameters.append(shift_date)
    if shift_type:
        if shift_type not in VALID_SHIFT_TYPES:
            raise ValueError("Tipo de turno no válido.")
        query += " AND shift_type = ?"
        parameters.append(shift_type)
    query += " ORDER BY shift_date DESC, opened_at DESC"

    connection = get_connection()
    try:
        rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_all_shifts(shift_date=None, status=None):
    query = "SELECT * FROM cash_shifts WHERE 1 = 1"
    parameters = []
    if shift_date:
        query += " AND shift_date = ?"
        parameters.append(shift_date)
    if status:
        if status not in VALID_SHIFT_STATUSES:
            raise ValueError("Estado de turno no válido.")
        query += " AND status = ?"
        parameters.append(status)
    query += " ORDER BY shift_date DESC, id DESC"

    connection = get_connection()
    try:
        rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def _get_shift_summary(connection, shift_id):
    shift = connection.execute(
        """
        SELECT id, shift_date, shift_type, status, opening_cash
        FROM cash_shifts
        WHERE id = ?
        """,
        (shift_id,),
    ).fetchone()
    if shift is None:
        raise ValueError("El turno no existe.")

    payment_rows = connection.execute(
        """
        SELECT p.payment_method, COALESCE(SUM(p.amount), 0) AS total
        FROM payments p
        INNER JOIN sales s ON s.id = p.sale_id
        WHERE p.shift_id = ? AND s.status != 'cancelled'
        GROUP BY p.payment_method
        """,
        (shift_id,),
    ).fetchall()

    payments_by_method = {"cash": 0, "transfer": 0, "card": 0, "other": 0}
    for row in payment_rows:
        payments_by_method[row["payment_method"]] = row["total"]

    cash_income = connection.execute(
        """
        SELECT COALESCE(SUM(p.amount), 0) AS total
        FROM payments p
        INNER JOIN sales s ON s.id = p.sale_id
        INNER JOIN financial_accounts fa ON fa.id = p.account_id
        WHERE p.shift_id = ?
          AND p.payment_method = 'cash'
          AND fa.account_type = 'cash'
          AND s.status != 'cancelled'
        """,
        (shift_id,),
    ).fetchone()["total"]

    cash_expenses = connection.execute(
        """
        SELECT COALESCE(SUM(e.amount), 0) AS total
        FROM expenses e
        INNER JOIN financial_accounts fa ON fa.id = e.account_id
        WHERE e.shift_id = ?
          AND e.status = 'paid'
          AND fa.account_type = 'cash'
        """,
        (shift_id,),
    ).fetchone()["total"]

    expense_total = connection.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE shift_id = ? AND status = 'paid'
        """,
        (shift_id,),
    ).fetchone()["total"]

    return {
        "shift_id": shift_id,
        "shift_date": shift["shift_date"],
        "shift_type": shift["shift_type"],
        "status": shift["status"],
        "opening_cash": shift["opening_cash"],
        "sales_by_payment_method": payments_by_method,
        "sales_total_paid": sum(payments_by_method.values()),
        "cash_income": cash_income,
        "cash_expenses": cash_expenses,
        "expenses_total": expense_total,
        "expected_cash": shift["opening_cash"] + cash_income - cash_expenses,
    }


def get_shift_summary(shift_id):
    """Devuelve ventas por medio de pago, gastos y efectivo esperado."""
    connection = get_connection()
    try:
        return _get_shift_summary(connection, shift_id)
    finally:
        connection.close()


def close_shift(shift_id, closing_cash, expected_cash=None, closed_by=None, notes=None):
    """
    Cierra un turno. Si expected_cash se omite, se calcula automáticamente.
    expected_cash se conserva temporalmente por compatibilidad con llamadas antiguas.
    """
    if not isinstance(closing_cash, int) or isinstance(closing_cash, bool) or closing_cash < 0:
        raise ValueError("El efectivo contado debe ser mayor o igual a cero.")
    if expected_cash is not None and (
        not isinstance(expected_cash, int)
        or isinstance(expected_cash, bool)
        or expected_cash < 0
    ):
        raise ValueError("El efectivo esperado debe ser un entero mayor o igual a cero.")

    connection = get_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        shift = connection.execute(
            "SELECT status FROM cash_shifts WHERE id = ?", (shift_id,)
        ).fetchone()
        if shift is None:
            raise ValueError("El turno no existe.")
        if shift["status"] == "closed":
            raise ValueError("Este turno ya está cerrado.")

        summary = _get_shift_summary(connection, shift_id)
        final_expected_cash = (
            summary["expected_cash"] if expected_cash is None else expected_cash
        )
        difference = closing_cash - final_expected_cash

        connection.execute(
            """
            UPDATE cash_shifts
            SET status = 'closed',
                closing_cash = ?,
                expected_cash = ?,
                cash_difference = ?,
                closed_at = CURRENT_TIMESTAMP,
                closed_by = ?,
                notes = CASE
                    WHEN ? IS NOT NULL AND ? != ''
                    THEN COALESCE(notes || char(10), '') || ?
                    ELSE notes
                END
            WHERE id = ?
            """,
            (
                closing_cash, final_expected_cash, difference, closed_by,
                notes, notes, notes, shift_id,
            ),
        )
        connection.commit()
        return get_shift_by_id(shift_id)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def get_daily_summary(shift_date):
    """Consolida los turnos de mañana y tarde de una fecha."""

    shifts = get_all_shifts(shift_date=shift_date)

    daily_summary = {
        "date": shift_date,
        "shifts": [],
        "sales_by_payment_method": {
            "cash": 0,
            "transfer": 0,
            "card": 0,
            "other": 0,
        },
        "sales_total_paid": 0,
        "cash_income": 0,
        "cash_expenses": 0,
        "expenses_total": 0,
        "opening_cash": 0,
        "closing_cash": 0,
        "expected_cash": 0,
        "cash_difference": 0,
    }

    for shift in shifts:
        summary = get_shift_summary(shift["id"])

        daily_summary["shifts"].append(summary)
        daily_summary["opening_cash"] += summary["opening_cash"]
        daily_summary["sales_total_paid"] += summary["sales_total_paid"]
        daily_summary["cash_income"] += summary["cash_income"]
        daily_summary["cash_expenses"] += summary["cash_expenses"]
        daily_summary["expenses_total"] += summary["expenses_total"]
        daily_summary["expected_cash"] += summary["expected_cash"]

        for method, amount in summary["sales_by_payment_method"].items():
            daily_summary["sales_by_payment_method"][method] += amount

        if shift["status"] == "closed":
            daily_summary["closing_cash"] += shift["closing_cash"] or 0
            daily_summary["cash_difference"] += shift["cash_difference"] or 0

    return daily_summary