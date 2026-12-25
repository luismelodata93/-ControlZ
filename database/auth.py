"""Autenticación local de ControlZ."""

import hashlib
import hmac
import secrets

from database.connection import get_connection


_ITERATIONS = 600_000
_SALT_BYTES = 16
_KEY_BYTES = 32


def _hash_password(password, salt=None):
    if not isinstance(password, str) or len(password) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres.")

    salt = salt or secrets.token_bytes(_SALT_BYTES)
    key = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"),
        salt, _ITERATIONS, dklen=_KEY_BYTES
    )
    return f"pbkdf2_sha256${_ITERATIONS}${salt.hex()}${key.hex()}"


def _verify_password(password, stored_hash):
    try:
        algorithm, iterations, salt_hex, expected_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False

        expected = bytes.fromhex(expected_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"),
            bytes.fromhex(salt_hex), int(iterations),
            dklen=len(expected)
        )
        return hmac.compare_digest(actual, expected)
    except (AttributeError, TypeError, ValueError):
        return False


def create_user(username, password, role="user"):
    username = (username or "").strip()

    if not username:
        raise ValueError("El usuario es obligatorio.")
    if role not in ("admin", "user"):
        raise ValueError("Rol no válido.")

    connection = get_connection()
    try:
        cursor = connection.execute(
            """INSERT INTO users
            (username, password_hash, role, is_active)
            VALUES (?, ?, ?, 1)""",
            (username, _hash_password(password), role)
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def authenticate_user(username, password):
    connection = get_connection()
    try:
        row = connection.execute(
            """SELECT id, username, password_hash, role, is_active
            FROM users WHERE username = ?""",
            ((username or "").strip(),)
        ).fetchone()

        if not row or not row["is_active"]:
            return None

        if not _verify_password(password, row["password_hash"]):
            return None

        return {
            "id": row["id"],
            "username": row["username"],
            "role": row["role"]
        }
    finally:
        connection.close()


def list_active_users():
    connection = get_connection()
    try:
        rows = connection.execute(
            """SELECT id, username, role, created_at
            FROM users WHERE is_active = 1
            ORDER BY username"""
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def set_user_active(user_id, is_active):
    connection = get_connection()
    try:
        cursor = connection.execute(
            "UPDATE users SET is_active = ? WHERE id = ?",
            (1 if is_active else 0, user_id)
        )
        if cursor.rowcount == 0:
            raise ValueError("El usuario no existe.")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()