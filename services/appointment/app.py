
"""Appointment Service - MediBook Team 32."""

from datetime import date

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
    """List appointments.

    ?patient_id=3            -> that patient's appointments, newest first.
    ?doctor_id=1&date=...    -> F1: that doctor's appointments on that date
                                (the date comes from Doctor & Schedule).
    """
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

    # Patient-based list endpoint (?patient_id=3).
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
# Shared helpers for Phase 3 actions (cancel, complete, reschedule)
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
    """Step 1 of cancel, complete and reschedule.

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


# ------------------------------------------------------------------
# Phase 3: cancel (section 6.2) and complete (section 6.3)
# ------------------------------------------------------------------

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


# ------------------------------------------------------------------
# F2 (bonus): reschedule (section 5.6)
# ------------------------------------------------------------------

@app.put("/api/appointments/<int:appointment_id>/reschedule")
def reschedule(appointment_id):
    """Move a CONFIRMED appointment to another free slot of the SAME doctor.

    Order (section 5.6): reserve the new slot first, then release the old one,
    then update the appointment's slot_id, then notify with RESCHEDULED.
    The invoice does not change: the doctor and the fee are the same.
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            400, "VALIDATION_ERROR", "A JSON request body is required"
        )

    new_slot_id = data.get("new_slot_id")
    if not positive_integer(new_slot_id):
        return error_response(
            400, "VALIDATION_ERROR", "new_slot_id must be a positive integer"
        )

    # Step 1: the appointment must exist and be CONFIRMED.
    appointment, error = load_confirmed(appointment_id, "rescheduled")
    if error:
        return error
    old_slot_id = appointment["slot_id"]
    doctor_id = appointment["doctor_id"]

    if new_slot_id == old_slot_id:
        return error_response(
            400, "VALIDATION_ERROR",
            "new_slot_id must be different from the appointment's current slot"
        )

    # Step 2: the new slot must exist and belong to the same doctor.
    try:
        slot_response = requests.get(
            f"{config.DOCTOR_URL}/api/slots/{new_slot_id}",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Doctor & Schedule Service is unavailable"
        )

    if slot_response.status_code == 404:
        return error_response(
            404, "NOT_FOUND", f"Slot {new_slot_id} not found"
        )
    if slot_response.status_code != 200:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not retrieve the new slot"
        )

    new_slot = service_json(slot_response)
    try:
        new_slot_doctor_id = int(new_slot.get("doctor_id"))
    except (TypeError, ValueError):
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Invalid slot information"
        )

    if new_slot_doctor_id != doctor_id:
        return error_response(
            400, "VALIDATION_ERROR",
            "The new slot does not belong to the same doctor"
        )

    # Step 3: reserve the new slot first (atomic in Doctor & Schedule).
    try:
        reserve_response = requests.put(
            f"{config.DOCTOR_URL}/api/slots/{new_slot_id}/reserve",
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not reserve the new slot"
        )

    if reserve_response.status_code == 404:
        return error_response(
            404, "NOT_FOUND", f"Slot {new_slot_id} not found"
        )
    if reserve_response.status_code == 409:
        return error_response(
            409, "SLOT_NOT_AVAILABLE", f"Slot {new_slot_id} is already booked"
        )
    if reserve_response.status_code not in (200, 204):
        return error_response(
            503, "SERVICE_UNAVAILABLE", "Could not reserve the new slot"
        )

    # Step 4: release the old slot. If the Doctor Service cannot do it,
    # give the new slot back and leave the appointment untouched.
    release_response = call_put(
        f"{config.DOCTOR_URL}/api/slots/{old_slot_id}/release"
    )
    if release_response is None or release_response.status_code not in (200, 409):
        release_slot(new_slot_id)                                   # undo step 3
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Doctor & Schedule Service is unavailable; the appointment was not rescheduled"
        )

    # Step 5: point the appointment at the new slot, only if it is still
    # CONFIRMED and still on the old slot (one atomic UPDATE).
    try:
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE appointments
                SET slot_id = %s
                WHERE appointment_id = %s AND slot_id = %s AND status = 'CONFIRMED'
                """,
                (new_slot_id, appointment_id, old_slot_id)
            )
            changed = cursor.rowcount
            conn.commit()
            cursor.close()
        finally:
            conn.close()
    except Exception:
        # Database failed: put both slots back the way they were.
        app.logger.exception(
            "Could not update appointment %s during reschedule", appointment_id
        )
        try:
            requests.put(
                f"{config.DOCTOR_URL}/api/slots/{old_slot_id}/reserve",
                timeout=config.REQUEST_TIMEOUT
            )
        except requests.RequestException:
            app.logger.exception("Could not re-reserve old slot %s", old_slot_id)
        release_slot(new_slot_id)
        return error_response(
            503, "SERVICE_UNAVAILABLE",
            "Could not update the appointment; it was not rescheduled"
        )

    if changed != 1:
        # Someone else changed the appointment in the meantime (cancelled,
        # completed or rescheduled). The old slot no longer belongs to it,
        # so only give the new slot back.
        release_slot(new_slot_id)
        return error_response(
            409, "INVALID_STATUS",
            f"Appointment {appointment_id} is no longer CONFIRMED"
        )

    # Step 6: notify with type RESCHEDULED. If this fails, the reschedule
    # still stands. The invoice is untouched (same doctor, same fee).
    notification = notify(appointment_id, "RESCHEDULED")

    # Step 7: 200 with the updated appointment.
    result = appointment_json(find_appointment(appointment_id))
    result["notification"] = notification
    return jsonify(result), 200


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)
