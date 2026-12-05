"""Database connection for the Doctor & Schedule Service.

This service may run SQL ONLY on its own tables: doctors and slots.
"""

from importlib import import_module

from config import DB_CONFIG


def get_connection():
    """Open a new MySQL connection. The caller closes it when done."""
    connector = import_module("mysql.connector")
    return connector.connect(**DB_CONFIG)


def query_all(sql, params=()):
    """Run a SELECT and return every row as a dict."""
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        conn.close()


def query_one(sql, params=()):
    """Run a SELECT and return the first row as a dict, or None."""
    rows = query_all(sql, params)
    return rows[0] if rows else None
