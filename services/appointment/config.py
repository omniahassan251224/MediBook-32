TEAM_NUMBER = 32

CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"

SERVICE_NAME = "appointment"
PORT = 5001

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "Clinic@2026",
    "database": "clinic_system",
}

DOCTOR_URL = "http://localhost:5002"
BILLING_URL = "http://localhost:5003"
PATIENT_URL = "http://localhost:5004"
NOTIFICATION_URL = "http://localhost:5005"

REQUEST_TIMEOUT = 3