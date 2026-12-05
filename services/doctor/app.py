"""Doctor & Schedule Service (port 5002).

Owns the tables doctors and slots, and calls no other service.

GET  /health
GET  /api/doctors?specialty=ENT
GET  /api/doctors/<doctor_id>
GET  /api/doctors/<doctor_id>/slots?date=2026-12-27
GET  /api/slots/<slot_id>
PUT  /api/slots/<slot_id>/reserve
PUT  /api/slots/<slot_id>/release
"""

from datetime import datetime

from flask import Flask, jsonify, request

import config
from db import get_connection, query_all, query_one
from errors import error_response, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)

# ------------------------------------------------------------------
# Row -> JSON
# mysql-connector returns DECIMAL as Decimal, DATE as date and TIME as
# timedelta; jsonify cannot convert them, so we convert them here.
# ------------------------------------------------------------------

def doctor_json(row):
    return {
        "doctor_id": row["doctor_id"],
        "name": row["name"],
        "specialty": row["specialty"],
        "consultation_fee": round(float(row["consultation_fee"]), 2),
        "room": row["room"],
    }


def slot_json(row):
    return {
        "slot_id": row["slot_id"],
        "doctor_id": row["doctor_id"],
        "slot_date": row["slot_date"].isoformat(),                           # YYYY-MM-DD
        "start_time": (datetime.min + row["start_time"]).strftime("%H:%M"),  # HH:MM
        "status": row["status"],
    }


def find_doctor(doctor_id):
    return query_one(
        "SELECT doctor_id, name, specialty, consultation_fee, room "
        "FROM doctors WHERE doctor_id = %s",
        (doctor_id,),
    )


def find_slot(slot_id):
    return query_one(
        "SELECT slot_id, doctor_id, slot_date, start_time, status "
        "FROM slots WHERE slot_id = %s",
        (slot_id,),
    )


# ------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------

@app.get("/health")
def health():
    return jsonify({"service": config.SERVICE_NAME, "status": "UP"})


@app.get("/api/doctors")
def list_doctors():
    specialty = request.args.get("specialty", "").strip()
    if specialty:
        rows = query_all(
            "SELECT doctor_id, name, specialty, consultation_fee, room "
            "FROM doctors WHERE specialty = %s ORDER BY doctor_id",
            (specialty,),
        )
    else:
        rows = query_all(
            "SELECT doctor_id, name, specialty, consultation_fee, room "
            "FROM doctors ORDER BY doctor_id"
        )
    return jsonify([doctor_json(r) for r in rows])


@app.get("/api/doctors/<int:doctor_id>")
def get_doctor(doctor_id):
    doctor = find_doctor(doctor_id)
    if doctor is None:
        return error_response(404, "NOT_FOUND", f"Doctor {doctor_id} not found")
    return jsonify(doctor_json(doctor))


@app.get("/api/doctors/<int:doctor_id>/slots")
def doctor_slots(doctor_id):
    """AVAILABLE slots only, sorted by date then time. ?date= is optional."""
    slot_date = request.args.get("date", "").strip()
    if slot_date:
        try:
            datetime.strptime(slot_date, "%Y-%m-%d")
        except ValueError:
            return error_response(400, "VALIDATION_ERROR", "date must be in the format YYYY-MM-DD")

    if find_doctor(doctor_id) is None:
        return error_response(404, "NOT_FOUND", f"Doctor {doctor_id} not found")

    if slot_date:
        rows = query_all(
            "SELECT slot_id, doctor_id, slot_date, start_time, status FROM slots "
            "WHERE doctor_id = %s AND status = 'AVAILABLE' AND slot_date = %s "
            "ORDER BY slot_date, start_time",
            (doctor_id, slot_date),
        )
    else:
        rows = query_all(
            "SELECT slot_id, doctor_id, slot_date, start_time, status FROM slots "
            "WHERE doctor_id = %s AND status = 'AVAILABLE' "
            "ORDER BY slot_date, start_time",
            (doctor_id,),
        )
    return jsonify([slot_json(r) for r in rows])


@app.get("/api/slots/<int:slot_id>")
def get_slot(slot_id):
    slot = find_slot(slot_id)
    if slot is None:
        return error_response(404, "NOT_FOUND", f"Slot {slot_id} not found")
    return jsonify(slot_json(slot))


@app.put("/api/slots/<int:slot_id>/reserve")
def reserve_slot(slot_id):
    """AVAILABLE -> BOOKED in ONE atomic UPDATE.

    We never read the status first and update it afterwards: two patients
    clicking "Book" at the same moment could both read AVAILABLE. The WHERE
    clause lets MySQL decide, so only one UPDATE changes the row.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE slots SET status = 'BOOKED' WHERE slot_id = %s AND status = 'AVAILABLE'",
            (slot_id,),
        )
        changed = cursor.rowcount
        conn.commit()
    finally:
        conn.close()

    if changed == 0:
        # Nothing changed: either the slot does not exist, or it is already BOOKED.
        if find_slot(slot_id) is None:
            return error_response(404, "NOT_FOUND", f"Slot {slot_id} not found")
        return error_response(409, "SLOT_NOT_AVAILABLE", f"Slot {slot_id} is already booked")

    return jsonify(slot_json(find_slot(slot_id)))


@app.put("/api/slots/<int:slot_id>/release")
def release_slot(slot_id):
    """BOOKED -> AVAILABLE, also in one atomic UPDATE."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE slots SET status = 'AVAILABLE' WHERE slot_id = %s AND status = 'BOOKED'",
            (slot_id,),
        )
        changed = cursor.rowcount
        conn.commit()
    finally:
        conn.close()

    if changed == 0:
        if find_slot(slot_id) is None:
            return error_response(404, "NOT_FOUND", f"Slot {slot_id} not found")
        return error_response(409, "INVALID_STATUS", f"Slot {slot_id} is not booked")

    return jsonify(slot_json(find_slot(slot_id)))


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)
