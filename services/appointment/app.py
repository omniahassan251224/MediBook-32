
"""Appointment Service - MediBook Team 32."""

import mysql.connector
import requests
from flask import Flask, jsonify, request

import config
from db import get_connection, query_all, query_one
from errors import register_error_handlers, error_response

app = Flask(__name__)
register_error_handlers(app)


@app.errorhandler(mysql.connector.Error)
def handle_db_error(e):
    """MySQL down or failing: answer 503 JSON (ground rule 5), never a crash."""
    app.logger.exception(e)
    return error_response(
        503, "SERVICE_UNAVAILABLE", "Database is temporarily unavailable"
    )


def appointment_json(row):
    """One appointment row -> the JSON shape returned by the GET endpoints."""
    return {
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "doctor_id": row["doctor_id"],
        "slot_id": row["slot_id"],
        "reason": row["reason"],
        "status": row["status"],
        "created_at": (
            row["created_at"].strftime("%Y-%m-%d %H:%M:%S")
            if row["created_at"] else None
        ),
        "updated_at": (
            row["updated_at"].strftime("%Y-%m-%d %H:%M:%S")
            if row["updated_at"] else None
        ),
    }


def service_json(response):
    try:
        data = response.json()
        if isinstance(data, dict):
            for key in ("patient", "doctor", "slot", "invoice"):
                if isinstance(data.get(key), dict):
                    return data[key]
        return data
    except (ValueError, TypeError):
        return {}


def positive_integer(value):
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value > 0
    )


def release_slot(slot_id):
    """Best-effort compensation: make the reserved slot available again."""
    try:
        response = requests.put(
            f"{config.DOCTOR_URL}/api/slots/{slot_id}/release",
            timeout=config.REQUEST_TIMEOUT
        )
        if response.status_code != 200:
            app.logger.error(
                "Release of slot %s answered %s", slot_id, response.status_code
            )
    except requests.RequestException:
        app.logger.exception("Could not release slot %s", slot_id)


def cancel_invoice(appointment_id):
    """Best-effort compensation: void an invoice Billing may have saved even
    though its reply never reached us (timeout). 404 just means none exists."""
    try:
        requests.put(
            f"{config.BILLING_URL}/api/billing/invoices/"
            f"{appointment_id}/cancel",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        app.logger.exception(
            "Could not cancel invoice of appointment %s", appointment_id
        )


def cancel_appointment(appointment_id):
    """Mark an appointment as cancelled after Billing fails."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE appointments
            SET status = 'CANCELLED'
            WHERE appointment_id = %s
            """,
            (appointment_id,)
        )
        conn.commit()
        cursor.close()
    finally:
        conn.close()


def compensate_booking(appointment_id, slot_id):
    """Undo steps 4-5 of a booking whose invoice could not be created
    (section 6.1, step 6). Each undo is independent: one failing never
    stops the others, so the slot is never left BOOKED with no appointment."""
    release_slot(slot_id)

    if appointment_id is not None:
        cancel_invoice(appointment_id)
        try:
            cancel_appointment(appointment_id)
        except Exception:
            app.logger.exception(
                "Could not cancel appointment %s", appointment_id
            )


@app.get("/health")
def health():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP"
    })


@app.post("/api/appointments/book")
def book_appointment():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response(
            400, "VALIDATION_ERROR", "A JSON request body is required"
        )

    required_fields = ("patient_id", "doctor_id", "slot_id", "reason")

    if any(field not in data for field in required_fields):
        return error_response(
            400, "VALIDATION_ERROR",
            "patient_id, doctor_id, slot_id and reason are required"
        )

    patient_id = data["patient_id"]
    doctor_id = data["doctor_id"]
    slot_id = data["slot_id"]
    reason = data["reason"]

    if not all(positive_integer(value) for value in (
        patient_id, doctor_id, slot_id
    )):
        return error_response(
            400, "VALIDATION_ERROR",
            "patient_id, doctor_id and slot_id must be positive integers"
        )

    if not isinstance(reason, str):
        return error_response(
            400, "VALIDATION_ERROR", "reason must be a string"
        )

    # Step 2: Verify that the patient exists.
    try:
        patient_response = requests.get(
            f"{config.PATIENT_URL}/api/patients/{patient_id}",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Patient Service is unavailable"
        )

    if patient_response.status_code == 404:
        return error_response(404, "NOT_FOUND", "Patient not found")

    if patient_response.status_code != 200:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not verify patient"
        )

    # Step 3: Get the slot and verify that it belongs to this doctor.
    try:
        slot_response = requests.get(
            f"{config.DOCTOR_URL}/api/slots/{slot_id}",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Doctor Service is unavailable"
        )

    if slot_response.status_code == 404:
        return error_response(404, "NOT_FOUND", "Slot not found")

    if slot_response.status_code != 200:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not retrieve slot"
        )

    slot = service_json(slot_response)

    try:
        slot_doctor_id = int(slot.get("doctor_id"))
    except (TypeError, ValueError):
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Invalid slot information"
        )

    if slot_doctor_id != doctor_id:
        return error_response(
            400, "VALIDATION_ERROR",
            "The selected slot does not belong to this doctor"
        )

    # Get doctor details for the booking response.
    try:
        doctor_response = requests.get(
            f"{config.DOCTOR_URL}/api/doctors/{doctor_id}",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Doctor Service is unavailable"
        )

    if doctor_response.status_code == 404:
        return error_response(404, "NOT_FOUND", "Doctor not found")

    if doctor_response.status_code != 200:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not retrieve doctor"
        )

    doctor = service_json(doctor_response)

    if not isinstance(doctor, dict) or "name" not in doctor:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Invalid doctor information"
        )

    # Step 4: Reserve the slot atomically through Doctor Service.
    try:
        reserve_response = requests.put(
            f"{config.DOCTOR_URL}/api/slots/{slot_id}/reserve",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not reserve the slot"
        )

    if reserve_response.status_code == 404:
        return error_response(404, "NOT_FOUND", "Slot not found")

    if reserve_response.status_code == 409:
        return error_response(
            409, "SLOT_NOT_AVAILABLE", "This slot is already booked"
        )

    if reserve_response.status_code not in (200, 204):
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not reserve the slot"
        )

    # From here the slot is BOOKED. Whatever goes wrong before the invoice
    # exists, the slot must be released and the appointment cancelled
    # (compensation), so we never keep a slot with no usable appointment.
    appointment_id = None

    try:
        # Step 5: Insert the appointment in our own database.
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO appointments
                    (patient_id, doctor_id, slot_id, reason, status)
                VALUES (%s, %s, %s, %s, 'CONFIRMED')
                """,
                (patient_id, doctor_id, slot_id, reason)
            )
            appointment_id = cursor.lastrowid
            conn.commit()
            cursor.close()
        finally:
            conn.close()

        # Step 6: Ask Billing Service to create the invoice.
        try:
            billing_response = requests.post(
                f"{config.BILLING_URL}/api/billing/invoices",
                json={
                    "appointment_id": appointment_id,
                    "patient_id": patient_id,
                    "doctor_id": doctor_id
                },
                timeout=config.REQUEST_TIMEOUT
            )
        except requests.RequestException:
            # Billing is down or too slow: undo steps 4 and 5.
            compensate_booking(appointment_id, slot_id)
            return error_response(
                503, "SERVICE_UNAVAILABLE",
                "Billing Service is unavailable; booking was cancelled"
            )

        invoice_data = service_json(billing_response)

        if (billing_response.status_code != 201
                or not isinstance(invoice_data, dict)
                or "total" not in invoice_data):
            compensate_booking(appointment_id, slot_id)
            return error_response(
                503, "SERVICE_UNAVAILABLE",
                "Invoice creation failed; booking was cancelled"
            )

    except Exception:
        # Safety net: the database failed in step 5 (appointment_id is still
        # None) or something unexpected happened in step 6.
        app.logger.exception("Booking failed after the slot was reserved")
        compensate_booking(appointment_id, slot_id)
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Booking could not be completed; the slot was released"
        )

    # Step 7: Notification failure must not cancel a successful booking.
    notification_status = "SENT"

    try:
        notification_response = requests.post(
            f"{config.NOTIFICATION_URL}/api/notifications/send",
            json={
                "appointment_id": appointment_id,
                "type": "CONFIRMED"
            },
            timeout=config.REQUEST_TIMEOUT
        )

        if notification_response.status_code not in (200, 201):
            notification_status = "FAILED"

    except Exception:
        # requests errors and anything unexpected: the booking still stands.
        app.logger.exception("Notification failed for %s", appointment_id)
        notification_status = "FAILED"

    # Step 8: Return the booking confirmation.
    response_data = {
        "appointment_id": appointment_id,
        "status": "CONFIRMED",
        "doctor": {
            "doctor_id": doctor_id,
            "name": doctor.get("name"),
            "room": doctor.get("room")
        },
        "slot": {
            "slot_id": slot_id,
            "slot_date": slot.get("slot_date"),
            "start_time": slot.get("start_time")
        },
        "invoice": {
            "total": invoice_data.get("total"),
            "insurance_covered": invoice_data.get("insurance_covered"),
            "booking_fee": invoice_data.get("booking_fee")
        },
        "notification": notification_status
    }

    return jsonify(response_data), 201


@app.get("/api/appointments/<int:appointment_id>")
def get_appointment(appointment_id):
    """One appointment, by id. Also used by the Notification Service."""
    row = query_one(
        """
        SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status,
               created_at, updated_at
        FROM appointments
        WHERE appointment_id = %s
        """,
        (appointment_id,)
    )

    if row is None:
        return error_response(
            404, "NOT_FOUND", f"Appointment {appointment_id} not found"
        )

    return jsonify(appointment_json(row))


@app.get("/api/appointments")
def list_appointments():
    """That patient's appointments, newest first. ?patient_id= is required."""
    raw_patient_id = request.args.get("patient_id")

    if (raw_patient_id is None or not raw_patient_id.isdigit()
            or int(raw_patient_id) <= 0):
        return error_response(
            400, "VALIDATION_ERROR",
            "patient_id is required and must be a positive integer"
        )

    patient_id = int(raw_patient_id)

    rows = query_all(
        """
        SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status,
               created_at, updated_at
        FROM appointments
        WHERE patient_id = %s
        ORDER BY created_at DESC, appointment_id DESC
        """,
        (patient_id,)
    )

    return jsonify([appointment_json(row) for row in rows])


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)
