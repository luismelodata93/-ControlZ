import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "database"
DATABASE_DIR.mkdir(exist_ok=True)

DATABASE_PATH = DATABASE_DIR / "controlz.db"
SCHEMA_PATH = DATABASE_DIR / "schema.sql"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def _add_column_if_missing(connection, table, column, definition):
    columns = connection.execute(
        f"PRAGMA table_info({table})"
    ).fetchall()

    existing_columns = {row["name"] for row in columns}

    if column not in existing_columns:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def _run_migrations(connection):
    # Migración incremental: conserva los datos existentes.

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id INTEGER NOT NULL,
            action TEXT NOT NULL
                CHECK (action IN (
                    'create',
                    'update',
                    'delete',
                    'settlement_adjustment'
                )),
            reason TEXT NOT NULL CHECK (length(trim(reason)) > 0),
            previous_values TEXT,
            new_values TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_audit_log_entity
        ON audit_log (entity_type, entity_id, created_at)
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_audit_log_user
        ON audit_log (user_id, created_at)
        """
    )

    # Clases de gastos.
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS expense_classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT,
            is_active INTEGER NOT NULL DEFAULT 1
                CHECK (is_active IN (0, 1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    # Tipos de gastos configurables por clase.
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS expense_types (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            is_active INTEGER NOT NULL DEFAULT 1
                CHECK (is_active IN (0, 1)),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (class_id)
                REFERENCES expense_classes(id),

            UNIQUE (class_id, name)
        )
        """
    )

    # Clases iniciales para este cliente.
    connection.execute(
        """
        INSERT OR IGNORE INTO expense_classes (name, description)
        VALUES
            ('Local', 'Gastos menores asociados a los turnos del local'),
            ('Administrativo', 'Gastos generales administrativos del negocio')
        """
    )

    # Tipo inicial solicitado para los gastos menores del local.
    local_class = connection.execute(
        """
        SELECT id FROM expense_classes
        WHERE name = 'Local'
        """
    ).fetchone()

    if local_class:
        connection.execute(
            """
            INSERT OR IGNORE INTO expense_types
                (class_id, name, description)
            VALUES (?, ?, ?)
            """,
            (
                local_class["id"],
                "Gastos menores de local",
                "Gastos cotidianos del funcionamiento del establecimiento"
            )
        )

    # Ampliación compatible de la tabla expenses.
    _add_column_if_missing(
        connection,
        "expenses",
        "class_id",
        "INTEGER REFERENCES expense_classes(id)"
    )

    _add_column_if_missing(
        connection,
        "expenses",
        "type_id",
        "INTEGER REFERENCES expense_types(id)"
    )

    _add_column_if_missing(
        connection,
        "expenses",
        "created_by",
        "INTEGER REFERENCES users(id)"
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_expenses_class
        ON expenses(class_id)
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_expenses_type
        ON expenses(type_id)
        """
    )

    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_expenses_created_by
        ON expenses(created_by)
        """
    )


def initialize_database():
    connection = get_connection()

    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as file:
            schema = file.read()

        connection.executescript(schema)

        # Migraciones incrementales posteriores al esquema base.
        _run_migrations(connection)

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()