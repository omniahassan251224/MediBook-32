
"""Database connection for the Patient Service.

This service may run SQL ONLY on its own table: patients.
"""

import mysql.connector  # pyright: ignore[reportMissingImports]

from config import DB_CONFIG


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def query_all(sql, params=()):
    """Run a SELECT query and return all rows as dictionaries."""
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        conn.close()


def query_one(sql, params=()):
    """Run a SELECT query and return the first row, or None."""
    rows = query_all(sql, params)
    return rows[0] if rows else None
