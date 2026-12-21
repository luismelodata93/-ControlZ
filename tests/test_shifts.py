
import sqlite3
from pathlib import Path

import pytest

import database.shifts as shifts


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """Crea una base de datos temporal usando el esquema oficial."""

    database_path = tmp_path / "test_shifts.db"

    def get_test_connection():
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    monkeypatch.setattr(shifts, "get_connection", get_test_connection)

    schema_path = (
        Path(__file__).resolve().parent.parent
        / "database"
        / "schema.sql"
    )

    connection = get_test_connection()

    try:
        schema = schema_path.read_text(encoding="utf-8")
        connection.executescript(schema)
        connection.commit()
    finally:
        connection.close()

    yield


def test_open_shift_successfully(test_database):
    shift = shifts.open_shift(
        shift_date="2026-12-21",
        shift_type="morning",
        opening_cash=50000
    )

    assert shift["shift_type"] == "morning"
    assert shift["opening_cash"] == 50000
    assert shift["status"] == "open"


def test_open_shift_rejects_invalid_type(test_database):
    with pytest.raises(ValueError):
        shifts.open_shift("2026-12-21", "night", 50000)


def test_open_shift_rejects_negative_cash(test_database):
    with pytest.raises(ValueError):
        shifts.open_shift("2026-12-21", "morning", -1000)


def test_open_shift_rejects_duplicate_shift(test_database):
    shifts.open_shift("2026-12-21", "morning", 50000)

    with pytest.raises(ValueError):
        shifts.open_shift("2026-12-21", "morning", 60000)


def test_get_shift_by_id(test_database):
    created = shifts.open_shift(
        "2026-12-21", "afternoon", 30000
    )

    result = shifts.get_shift_by_id(created["id"])

    assert result is not None
    assert result["id"] == created["id"]


def test_get_open_shift(test_database):
    shifts.open_shift("2026-12-21", "morning", 50000)

    result = shifts.get_open_shift(
        shift_date="2026-12-21",
        shift_type="morning"
    )

    assert len(result) == 1
    assert result[0]["status"] == "open"


def test_get_all_shifts(test_database):
    shifts.open_shift("2026-12-21", "morning", 50000)
    shifts.open_shift("2026-12-21", "afternoon", 30000)

    result = shifts.get_all_shifts(shift_date="2026-12-21")

    assert len(result) == 2


def test_close_shift_successfully(test_database):
    created = shifts.open_shift(
        "2026-12-21", "morning", 50000
    )

    result = shifts.close_shift(
        shift_id=created["id"],
        closing_cash=150000,
        expected_cash=140000
    )

    assert result["status"] == "closed"
    assert result["closing_cash"] == 150000
    assert result["expected_cash"] == 140000
    assert result["cash_difference"] == 10000


def test_close_shift_rejects_already_closed_shift(test_database):
    created = shifts.open_shift(
        "2026-12-21", "morning", 50000
    )

    shifts.close_shift(
        created["id"],
        closing_cash=50000,
        expected_cash=50000
    )

    with pytest.raises(ValueError):
        shifts.close_shift(
            created["id"],
            closing_cash=50000,
            expected_cash=50000
        )


def test_close_shift_rejects_invalid_cash(test_database):
    created = shifts.open_shift(
        "2026-12-21", "morning", 50000
    )

    with pytest.raises(ValueError):
        shifts.close_shift(
            created["id"],
            closing_cash=-1000,
            expected_cash=50000
        )


def test_get_nonexistent_shift_returns_none(test_database):
    result = shifts.get_shift_by_id(999)

    assert result is None


def test_close_shift_calculates_expected_cash_automatically(test_database):
    created = shifts.open_shift(
        "2026-12-21", "morning", 50000
    )

    result = shifts.close_shift(
        shift_id=created["id"],
        closing_cash=50000
    )

    assert result["status"] == "closed"
    assert result["expected_cash"] == 50000
    assert result["cash_difference"] == 0


def test_get_shift_summary_without_movements(test_database):
    created = shifts.open_shift(
        "2026-12-21", "morning", 50000
    )

    summary = shifts.get_shift_summary(created["id"])

    assert summary["opening_cash"] == 50000
    assert summary["cash_income"] == 0
    assert summary["cash_expenses"] == 0
    assert summary["expenses_total"] == 0
    assert summary["expected_cash"] == 50000

def test_daily_summary_with_morning_and_afternoon_shifts(test_database):
    shifts.open_shift("2026-12-21", "morning", 50000)
    shifts.open_shift("2026-12-21", "afternoon", 30000)

    result = shifts.get_daily_summary("2026-12-21")

    assert result["date"] == "2026-12-21"
    assert len(result["shifts"]) == 2
    assert result["opening_cash"] == 80000
    assert result["sales_total_paid"] == 0
    assert result["expenses_total"] == 0