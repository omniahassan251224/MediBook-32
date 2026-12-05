"""Doctor & Schedule Service settings: the ONLY place for the port and DB settings."""

# Team number T = 32 (from the team list).
# Clinic name: MediBook-32, booking fee: 20 + T = 52.00 EGP, loyalty threshold: 3 + (T mod 3) = 5 visits.
# Every team value below is calculated from it, so this is the only line to change.
TEAM_NUMBER = 32

CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"

SERVICE_NAME = "doctor"
PORT = 5002

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "Clinic@2026",
    "database": "clinic_system",
}

# This service calls no other service, so it needs no service URLs.
