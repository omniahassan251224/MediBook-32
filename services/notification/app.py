"""Notification Service (port 5005).

Owns the table notification_log. Simulates EMAIL and SMS by printing to the
console, and logs every message.

GET  /health
POST /api/notifications/send            body: appointment_id, type
GET  /api/notifications?patient_id=3
"""

import mysql.connector
import requests
from flask import Flask, jsonify, request

import config
from db import get_connection
from errors import error_response, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)

# F2 (reschedule) is optional, but the type is accepted so it works if built.
NOTIFICATION_TYPES = ("CONFIRMED", "CANCELLED", "COMPLETED", "RESCHEDULED")


class NotificationError(Exception):
    """Raised anywhere in the send flow; turned into the standard error body."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@app.errorhandler(NotificationError)
def handle_notification_error(e):
    return error_response(e.status, e.code, e.message)


@app.errorhandler(mysql.connector.Error)
def handle_db_error(e):
    app.logger.exception(e)
    return error_response(503, "SERVICE_UNAVAILABLE", "Database is temporarily unavailable")


# ------------------------------------------------------------------
# Calls to other services (ground rule 5: timeout=3, down -> 503)
# ------------------------------------------------------------------

def fetch(url, what):
    """GET another service and return its JSON. Missing -> 404, down -> 503."""
    try:
        resp = requests.get(url, timeout=config.REQUEST_TIMEOUT)
    except requests.RequestException:
        raise NotificationError(503, "SERVICE_UNAVAILABLE",
                                f"{what} service is temporarily unavailable")
    if resp.status_code == 404:
        raise NotificationError(404, "NOT_FOUND", f"{what} not found")
    if resp.status_code != 200:
        raise NotificationError(503, "SERVICE_UNAVAILABLE",
                                f"{what} service is temporarily unavailable")
    try:
        return resp.json()
    except ValueError:
        raise NotificationError(503, "SERVICE_UNAVAILABLE",
                                f"{what} service returned an invalid reply")


# ------------------------------------------------------------------
# Message building
# ------------------------------------------------------------------

def money(value):
    return f"{float(value):.2f}"


def build_messages(ntype, appt_id, patient, doctor, slot, total):
    """Return (email_to, subject, email_body, phone, sms_text)."""
    clinic = config.CLINIC_NAME
    first_name = patient["name"].split()[0] if patient["name"].strip() else patient["name"]
    when = f"{slot['slot_date']} at {slot['start_time']}"
    with_doc = f"with {doctor['name']}"

    if ntype == "CONFIRMED":
        label = "confirmed"
        body = (f"Dear {first_name}, your appointment {with_doc} is on {when}, "
                f"room {doctor['room']}. Amount due: {money(total)} EGP.")
        sms = (f"{clinic}: Appt #{appt_id} confirmed {slot['slot_date']} "
               f"{slot['start_time']}. Pay {money(total)} EGP.")
    elif ntype == "CANCELLED":
        label = "cancelled"
        body = (f"Dear {first_name}, your appointment {with_doc} on {when} "
                f"has been cancelled. The time slot is free again.")
        sms = (f"{clinic}: Appt #{appt_id} cancelled "
               f"({slot['slot_date']} {slot['start_time']}).")
    elif ntype == "COMPLETED":
        label = "completed"
        body = (f"Dear {first_name}, your visit {with_doc} on {when} is complete. "
                f"Thank you for choosing {clinic}.")
        sms = f"{clinic}: Appt #{appt_id} completed. Thank you!"
    else:  # RESCHEDULED
        label = "rescheduled"
        body = (f"Dear {first_name}, your appointment {with_doc} has been moved to {when}, "
                f"room {doctor['room']}.")
        sms = (f"{clinic}: Appt #{appt_id} rescheduled to {slot['slot_date']} "
               f"{slot['start_time']}.")

    subject = f"[{clinic}] Appointment #{appt_id} {label}"
    return patient["email"], subject, body, patient["phone"], sms


# ------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------

@app.get("/health")
def health():
    return jsonify({"service": config.SERVICE_NAME, "status": "UP"})


@app.post("/api/notifications/send")
def send_notification():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(400, "VALIDATION_ERROR", "Request body must be valid JSON")

    appointment_id = data.get("appointment_id")
    ntype = data.get("type")

    # bool is a subclass of int in Python, so reject it explicitly.
    if (not isinstance(appointment_id, int) or isinstance(appointment_id, bool)
            or appointment_id <= 0):
        return error_response(400, "VALIDATION_ERROR",
                              "appointment_id must be a positive integer")
    if ntype not in NOTIFICATION_TYPES:
        return error_response(400, "VALIDATION_ERROR",
                              "type must be one of: " + ", ".join(NOTIFICATION_TYPES))

    # 1. Appointment -> patient_id, doctor_id, slot_id
    appt = fetch(f"{config.APPOINTMENT_URL}/api/appointments/{appointment_id}", "Appointment")
    # 2. Patient -> name, email, phone
    patient = fetch(f"{config.PATIENT_URL}/api/patients/{appt['patient_id']}", "Patient")
    # 3. Doctor & Schedule, twice: doctor (name, room) and slot (date, time)
    doctor = fetch(f"{config.DOCTOR_URL}/api/doctors/{appt['doctor_id']}", "Doctor")
    slot = fetch(f"{config.DOCTOR_URL}/api/slots/{appt['slot_id']}", "Slot")
    # 4. CONFIRMED only: Billing -> invoice total
    total = None
    if ntype == "CONFIRMED":
        invoice = fetch(f"{config.BILLING_URL}/api/billing/invoices/{appointment_id}", "Invoice")
        total = invoice["total"]

    email_to, subject, email_body, phone, sms_text = build_messages(
        ntype, appointment_id, patient, doctor, slot, total)

    # 5. Print EMAIL + SMS, insert 2 rows (one transaction: both or none)
    email_message = f"Subject: {subject}\nBody: {email_body}"
    conn = get_connection()
    try:
        cursor = conn.cursor()
        sql = ("INSERT INTO notification_log (appointment_id, patient_id, channel, type, message) "
               "VALUES (%s, %s, %s, %s, %s)")
        cursor.execute(sql, (appointment_id, patient["patient_id"], "EMAIL", ntype, email_message))
        cursor.execute(sql, (appointment_id, patient["patient_id"], "SMS", ntype, sms_text))
        conn.commit()
    finally:
        conn.close()

    print(f"EMAIL TO: {email_to}\nSubject: {subject}\nBody: {email_body}\n", flush=True)
    print(f"SMS TO: {phone} | {sms_text}\n", flush=True)

    return jsonify({"logged": 2}), 201


@app.get("/api/notifications")
def list_notifications():
    raw = request.args.get("patient_id")
    if raw is None or not raw.isdigit() or int(raw) <= 0:
        return error_response(400, "VALIDATION_ERROR",
                              "patient_id is required and must be a positive integer")
    patient_id = int(raw)

    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT notification_id, appointment_id, patient_id, channel, type, message, sent_at "
            "FROM notification_log WHERE patient_id = %s "
            "ORDER BY sent_at DESC, notification_id DESC",
            (patient_id,),
        )
        rows = cursor.fetchall()
    finally:
        conn.close()

    return jsonify([
        {
            "notification_id": r["notification_id"],
            "appointment_id": r["appointment_id"],
            "patient_id": r["patient_id"],
            "channel": r["channel"],
            "type": r["type"],
            "message": r["message"],
            "sent_at": r["sent_at"].strftime("%Y-%m-%d %H:%M:%S"),
        }
        for r in rows
    ])


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)
