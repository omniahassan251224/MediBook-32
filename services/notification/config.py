"""Notification Service settings: the ONLY place for URLs, DB settings and team values."""

# Team number T = 32 (from the team list).
# Clinic name: MediBook-32, booking fee: 20 + T = 52.00 EGP, loyalty threshold: 3 + (T mod 3) = 5 visits.
# Every team value below is calculated from it, so this is the only line to change.
TEAM_NUMBER = 32

CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"

SERVICE_NAME = "notification"
PORT = 5005

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "Clinic@2026",
    "database": "clinic_system",
}

# Other services this one calls (Phase 2)
APPOINTMENT_URL = "http://localhost:5001"
DOCTOR_URL = "http://localhost:5002"
BILLING_URL = "http://localhost:5003"
PATIENT_URL = "http://localhost:5004"

# Ground rule 5: every call to another service uses this timeout (seconds)
REQUEST_TIMEOUT = 3
