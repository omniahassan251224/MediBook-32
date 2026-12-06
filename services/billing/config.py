TEAM_NUMBER = 32

CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"
BOOKING_FEE = 20 + TEAM_NUMBER
LOYALTY_THRESHOLD = 3 + (TEAM_NUMBER % 3)
LOYALTY_DISCOUNT_PERCENT = 10

SERVICE_NAME = "billing"
PORT = 5003

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "Clinic@2026",
    "database": "clinic_system",
}

DOCTOR_URL = "http://localhost:5002"
PATIENT_URL = "http://localhost:5004"

REQUEST_TIMEOUT = 3