
"""Appointment Service - MediBook Team 32."""

import requests
from flask import Flask, jsonify, request

import config
from db import get_connection, query_all, query_one
from errors import register_error_handlers, error_response

app = Flask(__name__)
register_error_handlers(app)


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
        requests.put(
            f"{config.DOCTOR_URL}/api/slots/{slot_id}/release",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        app.logger.exception("Could not release slot %s", slot_id)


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
    """Undo the booking if invoice creation fails."""
    if appointment_id is not None:
        try:
            cancel_appointment(appointment_id)
        except Exception:
            app.logger.exception(
                "Could not cancel appointment %s", appointment_id
            )

    release_slot(slot_id)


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

    # Step 5: Insert the appointment in our own database.
    appointment_id = None

    try:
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
    except Exception:
        app.logger.exception("Could not create appointment")
        release_slot(slot_id)
        return error_response(
            500, "INTERNAL_ERROR", "Could not create appointment"
        )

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
        compensate_booking(appointment_id, slot_id)
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Billing Service is unavailable; booking was cancelled"
        )

    if billing_response.status_code != 201:
        compensate_booking(appointment_id, slot_id)
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Invoice creation failed; booking was cancelled"
        )

    invoice_data = service_json(billing_response)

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

    except requests.RequestException:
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
    raw_doctor_id = request.args.get("doctor_id")
    appointment_date = request.args.get("date")
    raw_patient_id = request.args.get("patient_id")

    # F1: doctor's appointments on a selected date.
    if raw_doctor_id is not None or appointment_date is not None:
        if (raw_doctor_id is None or not raw_doctor_id.isdigit()
                or int(raw_doctor_id) <= 0):
            return error_response(
                400, "VALIDATION_ERROR",
                "doctor_id is required and must be a positive integer"
            )

        if not appointment_date:
            return error_response(
                400, "VALIDATION_ERROR", "date is required (YYYY-MM-DD)"
            )

        from datetime import date
        try:
            date.fromisoformat(appointment_date)
        except (TypeError, ValueError):
            return error_response(
                400, "VALIDATION_ERROR", "date must be in YYYY-MM-DD format"
            )

        doctor_id = int(raw_doctor_id)

        try:
            doctor_response = requests.get(
                f"{config.DOCTOR_URL}/api/doctors/{doctor_id}",
                timeout=config.REQUEST_TIMEOUT
            )
        except requests.RequestException:
            return error_response(
                503, "SERVICE_UNAVAILABLE",
                "Doctor & Schedule Service is unavailable"
            )

        if doctor_response.status_code == 404:
            return error_response(
                404, "NOT_FOUND", f"Doctor {doctor_id} not found"
            )

        if doctor_response.status_code != 200:
            return error_response(
                503, "SERVICE_UNAVAILABLE", "Could not retrieve doctor"
            )

        rows = query_all(
            """
            SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status,
                   created_at, updated_at
            FROM appointments
            WHERE doctor_id = %s
            ORDER BY appointment_id DESC
            """,
            (doctor_id,)
        )

        matching = []

        for row in rows:
            try:
                slot_response = requests.get(
                    f"{config.DOCTOR_URL}/api/slots/{row['slot_id']}",
                    timeout=config.REQUEST_TIMEOUT
                )
            except requests.RequestException:
                return error_response(
                    503, "SERVICE_UNAVAILABLE",
                    "Doctor & Schedule Service is unavailable"
                )

            if slot_response.status_code == 404:
                continue

            if slot_response.status_code != 200:
                return error_response(
                    503, "SERVICE_UNAVAILABLE",
                    "Could not retrieve appointment slot"
                )

            slot = service_json(slot_response)

            if slot.get("slot_date") == appointment_date:
                item = appointment_json(row)
                item["slot_date"] = slot.get("slot_date")
                item["start_time"] = slot.get("start_time")
                matching.append(item)

        return jsonify(matching), 200

    # Existing patient-based list endpoint.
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

    return jsonify([appointment_json(row) for row in rows]), 200


# ------------------------------------------------------------------
# Phase 3: cancel (section 6.2) and complete (section 6.3)
# ------------------------------------------------------------------

def find_appointment(appointment_id):
    return query_one(
        """
        SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status,
               created_at, updated_at
        FROM appointments
        WHERE appointment_id = %s
        """,
        (appointment_id,)
    )


def change_status(appointment_id, old_status, new_status):
    """Change the status in ONE atomic UPDATE, only if it is still old_status.

    Same idea as reserving a slot: if two requests cancel the same
    appointment at the same moment, only one of them changes the row.
    Returns True if the row was changed.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE appointments
            SET status = %s
            WHERE appointment_id = %s AND status = %s
            """,
            (new_status, appointment_id, old_status)
        )
        changed = cursor.rowcount
        conn.commit()
        cursor.close()
    finally:
        conn.close()
    return changed == 1


def call_put(url):
    """PUT another service. Returns the reply, or None if the service is down."""
    try:
        return requests.put(url, timeout=config.REQUEST_TIMEOUT)
    except requests.RequestException:
        return None


def notify(appointment_id, notification_type):
    """Send a notification. A failure never undoes the action: SENT or FAILED."""
    try:
        reply = requests.post(
            f"{config.NOTIFICATION_URL}/api/notifications/send",
            json={"appointment_id": appointment_id, "type": notification_type},
            timeout=config.REQUEST_TIMEOUT
        )
        return "SENT" if reply.status_code in (200, 201) else "FAILED"
    except requests.RequestException:
        return "FAILED"


def load_confirmed(appointment_id, action):
    """Step 1 of cancel and complete.

    Returns (appointment, None) if it exists and is CONFIRMED,
    otherwise (None, error response): 404 NOT_FOUND or 409 INVALID_STATUS.
    """
    appointment = find_appointment(appointment_id)
    if appointment is None:
        return None, error_response(
            404, "NOT_FOUND", f"Appointment {appointment_id} not found"
        )
    if appointment["status"] != "CONFIRMED":
        return None, error_response(
            409, "INVALID_STATUS",
            f"Appointment {appointment_id} is {appointment['status']}; "
            f"only a CONFIRMED appointment can be {action}"
        )
    return appointment, None


@app.put("/api/appointments/<int:appointment_id>/cancel")
def cancel(appointment_id):
    # Step 1: load it. 404 if missing, 409 if it is not CONFIRMED.
    appointment, error = load_confirmed(appointment_id, "cancelled")
    if error:
        return error
    slot_id = appointment["slot_id"]

    # Step 2: CONFIRMED -> CANCELLED (409 if another request changed it first).
    if not change_status(appointment_id, "CONFIRMED", "CANCELLED"):
        return error_response(
            409, "INVALID_STATUS",
            f"Appointment {appointment_id} is no longer CONFIRMED"
        )

    # Step 3: release the slot so someone else can book it.
    # 409 means the slot is already AVAILABLE, so there is nothing to release.
    reply = call_put(f"{config.DOCTOR_URL}/api/slots/{slot_id}/release")
    if reply is None or reply.status_code not in (200, 409):
        change_status(appointment_id, "CANCELLED", "CONFIRMED")     # undo step 2
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Doctor & Schedule Service is unavailable; the appointment was not cancelled"
        )

    # Step 4: cancel the invoice.
    # 404 = no invoice, 409 = already cancelled: nothing left to cancel.
    reply = call_put(f"{config.BILLING_URL}/api/billing/invoices/{appointment_id}/cancel")
    if reply is None or reply.status_code not in (200, 404, 409):
        call_put(f"{config.DOCTOR_URL}/api/slots/{slot_id}/reserve")  # undo step 3
        change_status(appointment_id, "CANCELLED", "CONFIRMED")     # undo step 2
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Billing Service is unavailable; the appointment was not cancelled"
        )

    # Step 5: notify. If this fails, the cancellation still succeeds.
    notification = notify(appointment_id, "CANCELLED")

    # Step 6: 200 with the updated appointment.
    result = appointment_json(find_appointment(appointment_id))
    result["notification"] = notification
    return jsonify(result), 200


@app.put("/api/appointments/<int:appointment_id>/complete")
def complete(appointment_id):
    # Step 1: load it. 404 if missing, 409 if it is not CONFIRMED.
    appointment, error = load_confirmed(appointment_id, "completed")
    if error:
        return error

    # Step 2: CONFIRMED -> COMPLETED (409 if another request changed it first).
    if not change_status(appointment_id, "CONFIRMED", "COMPLETED"):
        return error_response(
            409, "INVALID_STATUS",
            f"Appointment {appointment_id} is no longer CONFIRMED"
        )

    # Step 3: add 1 to the patient's completed visits (this is how a patient
    # reaches the loyalty discount). If it fails, undo step 2, so the visit
    # is never COMPLETED without being counted.
    reply = call_put(
        f"{config.PATIENT_URL}/api/patients/{appointment['patient_id']}/visits"
    )
    if reply is None or reply.status_code != 200:
        change_status(appointment_id, "COMPLETED", "CONFIRMED")     # undo step 2
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Patient Service is unavailable; the visit was not marked completed"
        )

    # Step 4: notify. If this fails, the visit is still completed.
    notification = notify(appointment_id, "COMPLETED")

    # Step 5: 200 with the updated appointment.
    result = appointment_json(find_appointment(appointment_id))
    result["notification"] = notification
    return jsonify(result), 200


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)
