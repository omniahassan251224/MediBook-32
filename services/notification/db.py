"""Database connection for the Notification Service.

This service may run SQL ONLY on its own table: notification_log.
"""

import mysql.connector

from config import DB_CONFIG


def get_connection():
    """Open a new MySQL connection. Close it when you are done:

        conn = get_connection()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT ... WHERE patient_id = %s", (patient_id,))
            ...
            conn.commit()   # after every INSERT / UPDATE
        finally:
            conn.close()
    """
    return mysql.connector.connect(**DB_CONFIG)
