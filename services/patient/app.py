"""Patient Service API."""

import re

import mysql.connector
import requests

from flask import Flask, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash

import config
from db import get_connection, query_one
from errors import error_response, register_error_handlers


app = Flask(__name__)
register_error_handlers(app)


# --------------------------------------------------
# Helper Functions
# --------------------------------------------------

def get_request_data():
    """Read JSON request body safely."""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    return data


def validate_registration(data):
    """Validate patient registration data."""

    name = data.get("name")
    email = data.get("email")
    phone = data.get("phone")
    password = data.get("password")
    insurance_plan_code = data.get("insurance_plan_code")

    if not all([name, email, phone, password]):
        return "Name, email, phone, and password are required."

    if not isinstance(name, str) or not name.strip():
        return "Name must not be empty."

    if not isinstance(email, str) or "@" not in email:
        return "Invalid email address."

    if not isinstance(phone, str) or not re.fullmatch(r"01\d{9}", phone):
        return "Phone must be 11 digits and start with 01."

    if not isinstance(password, str) or len(password) < 6:
        return "Password must be at least 6 characters."

    if insurance_plan_code is not None and not isinstance(insurance_plan_code, str):
        return "Insurance plan code must be a string."

    return None


def check_insurance_plan(plan_code):
    """Check whether an insurance plan exists in Billing Service."""

    try:
        response = requests.get(
            f"{config.BILLING_SERVICE_URL}/api/billing/plans/{plan_code}",
            timeout=config.REQUEST_TIMEOUT
        )

        if response.status_code == 404:
            return False, None

        if response.status_code != 200:
            return None, "Billing Service is unavailable."

        return True, None

    except requests.exceptions.RequestException:
        return None, "Billing Service is unavailable."


# --------------------------------------------------
# Health Check
# --------------------------------------------------

@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP"
    }), 200


# --------------------------------------------------
# Register Patient
# --------------------------------------------------

@app.route("/api/patients/register", methods=["POST"])
def register_patient():

    data = get_request_data()

    if data is None:
        return error_response(
            400,
            "VALIDATION_ERROR",
            "Request body must be valid JSON."
        )

    validation_error = validate_registration(data)

    if validation_error:
        return error_response(400, "VALIDATION_ERROR", validation_error)

    name = data["name"].strip()
    email = data["email"].strip()
    phone = data["phone"].strip()
    password = data["password"]

    insurance_plan_code = data.get("insurance_plan_code")

    if isinstance(insurance_plan_code, str):
        insurance_plan_code = insurance_plan_code.strip() or None

    # Check insurance plan through Billing Service.
    if insurance_plan_code:
        plan_exists, service_error = check_insurance_plan(insurance_plan_code)

        if service_error:
            return error_response(503, "SERVICE_UNAVAILABLE", service_error)

        if not plan_exists:
            return error_response(
                400,
                "VALIDATION_ERROR",
                "Insurance plan does not exist."
            )

    # Check whether email already exists.
    existing_patient = query_one(
        "SELECT patient_id FROM patients WHERE email = %s",
        (email,)
    )

    if existing_patient:
        return error_response(
            409,
            "EMAIL_EXISTS",
            "A patient with this email already exists."
        )

    # Hash the password before storing it.
    password_hash = generate_password_hash(password)

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO patients
            (name, email, phone, password_hash, insurance_plan_code)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (name, email, phone, password_hash, insurance_plan_code)
        )

        patient_id = cursor.lastrowid

        conn.commit()

    except mysql.connector.IntegrityError:
        conn.rollback()

        return error_response(
            409,
            "EMAIL_EXISTS",
            "A patient with this email already exists."
        )

    finally:
        conn.close()

    return jsonify({
        "message": "Patient registered successfully.",
        "patient_id": patient_id,
        "name": name,
        "email": email
    }), 201


# --------------------------------------------------
# Login Patient
# --------------------------------------------------

@app.route("/api/patients/login", methods=["POST"])
def login_patient():

    data = get_request_data()

    if data is None:
        return error_response(
            400,
            "VALIDATION_ERROR",
            "Request body must be valid JSON."
        )

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not email.strip():
        return error_response(400, "VALIDATION_ERROR", "Email is required.")

    if not isinstance(password, str) or not password:
        return error_response(400, "VALIDATION_ERROR", "Password is required.")

    patient = query_one(
        """
        SELECT patient_id, name, password_hash
        FROM patients
        WHERE email = %s
        """,
        (email.strip(),)
    )

    if not patient or not check_password_hash(patient["password_hash"], password):
        return error_response(
            401,
            "INVALID_CREDENTIALS",
            "Invalid email or password."
        )

    return jsonify({
        "patient_id": patient["patient_id"],
        "name": patient["name"]
    }), 200


# --------------------------------------------------
# Get Patient Profile
# --------------------------------------------------

@app.route("/api/patients/<int:patient_id>", methods=["GET"])
def get_patient(patient_id):

    patient = query_one(
        """
        SELECT
            patient_id,
            name,
            email,
            phone,
            insurance_plan_code,
            completed_visits
        FROM patients
        WHERE patient_id = %s
        """,
        (patient_id,)
    )

    if not patient:
        return error_response(
            404,
            "NOT_FOUND",
            f"Patient {patient_id} not found."
        )

    return jsonify(patient), 200


# --------------------------------------------------
# Increment Completed Visits
# --------------------------------------------------

@app.route("/api/patients/<int:patient_id>/visits", methods=["PUT"])
def increment_visits(patient_id):

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE patients
            SET completed_visits = completed_visits + 1
            WHERE patient_id = %s
            """,
            (patient_id,)
        )

        if cursor.rowcount == 0:
            conn.rollback()

            return error_response(
                404,
                "NOT_FOUND",
                f"Patient {patient_id} not found."
            )

        conn.commit()

    finally:
        conn.close()

    patient = query_one(
        """
        SELECT patient_id, completed_visits
        FROM patients
        WHERE patient_id = %s
        """,
        (patient_id,)
    )

    return jsonify({
        "message": "Completed visits updated successfully.",
        "patient_id": patient["patient_id"],
        "completed_visits": patient["completed_visits"]
    }), 200


# --------------------------------------------------
# Get Patient Appointments
# --------------------------------------------------

@app.route("/api/patients/<int:patient_id>/appointments", methods=["GET"])
def get_patient_appointments(patient_id):

    patient = query_one(
        """
        SELECT
            patient_id,
            name,
            email,
            phone,
            insurance_plan_code,
            completed_visits
        FROM patients
        WHERE patient_id = %s
        """,
        (patient_id,)
    )

    if not patient:
        return error_response(
            404, "NOT_FOUND", f"Patient {patient_id} not found."
        )

    try:
        response = requests.get(
            f"{config.APPOINTMENT_SERVICE_URL}/api/appointments",
            params={"patient_id": patient_id},
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.exceptions.RequestException:
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Appointment Service is unavailable."
        )

    if response.status_code != 200:
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Could not retrieve patient appointments."
        )

    try:
        appointments = response.json()
        if not isinstance(appointments, list):
            raise ValueError("Expected an appointment list")
    except (ValueError, TypeError):
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Appointment Service returned an invalid response."
        )

    return jsonify({
        "patient": patient,
        "appointments": appointments
    }), 200


# --------------------------------------------------
# Run Service
# --------------------------------------------------

if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)
