
"""Patient Service settings."""

# Team number T = 32
TEAM_NUMBER = 32

CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"

SERVICE_NAME = "patient"
PORT = 5004

# MySQL database settings
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "Clinic@2026",
    "database": "clinic_system",
}

# Other services URLs
BILLING_SERVICE_URL = "http://127.0.0.1:5003"
APPOINTMENT_SERVICE_URL = "http://127.0.0.1:5001"

# Request timeout in seconds
REQUEST_TIMEOUT = 3
