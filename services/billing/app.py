"""Billing Service (port 5003)."""

from decimal import Decimal, ROUND_HALF_UP

import requests
from flask import Flask, jsonify, request

import config
from db import get_connection, query_one
from errors import error_response, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)


class BillingError(Exception):
    def __init__(self, status, code,message):
        self.status = status
        self.code = code
        self.message = message


@app.errorhandler(BillingError)
def handle_billing_error(e):
    return error_response(e.status, e.code, e.message)


def money(x):
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fetch(url, what):
    """GET another service. Down -> 503, not found -> 404."""
    try:
        resp = requests.get(url, timeout=config.REQUEST_TIMEOUT)
    except requests.RequestException:
        raise BillingError(503, "SERVICE_UNAVAILABLE", "A service is temporarily unavailable")
    if resp.status_code == 404:
        raise BillingError(404, "NOT_FOUND", f"{what} not found")
    if resp.status_code != 200:
        raise BillingError(503, "SERVICE_UNAVAILABLE", "A service is temporarily unavailable")
    return resp.json()


def calculate(patient_id, doctor_id):
    patient = fetch(f"{config.PATIENT_URL}/api/patients/{patient_id}", "Patient")
    doctor = fetch(f"{config.DOCTOR_URL}/api/doctors/{doctor_id}", "Doctor")

    # 1. fee
    fee = money(doctor["consultation_fee"])

    # 2. loyalty discount
    discount = money(0)
    if patient["completed_visits"] >= config.LOYALTY_THRESHOLD:
        discount = money(fee * config.LOYALTY_DISCOUNT_PERCENT / 100)

    # 3. after discount
    after_discount = fee - discount

    # 4. insurance
    covered = money(0)
    plan_code = patient["insurance_plan_code"]
    if plan_code:
        plan = query_one(
            "SELECT coverage_percent, max_coverage FROM insurance_plans WHERE plan_code = %s",
            (plan_code,),
        )
        if plan:
            covered = money(after_discount * Decimal(str(plan["coverage_percent"])) / 100)
            covered = min(covered, money(plan["max_coverage"]))

    # 5 + 6. booking fee and total
    booking_fee = money(config.BOOKING_FEE)
    total = after_discount - covered + booking_fee

    return {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "consultation_fee": float(fee),
        "loyalty_discount": float(discount),
        "insurance_plan": plan_code,
        "insurance_covered": float(covered),
        "booking_fee": float(booking_fee),
        "total": float(total),
    }


@app.get("/health")
def health():
    return jsonify({"service": config.SERVICE_NAME, "status": "UP"})


@app.get("/api/billing/plans/<plan_code>")
def get_plan(plan_code):
    plan = query_one(
        "SELECT plan_code, plan_name, coverage_percent, max_coverage "
        "FROM insurance_plans WHERE plan_code = %s",
        (plan_code,),
    )
    if plan is None:
        return error_response(404, "NOT_FOUND", f"Plan {plan_code} not found")
    return jsonify({
        "plan_code": plan["plan_code"],
        "plan_name": plan["plan_name"],
        "coverage_percent": round(float(plan["coverage_percent"]),2),
        "max_coverage": round(float(plan["max_coverage"]),2),
    })


@app.post("/api/billing/quote")
def quote():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    patient_id = body.get("patient_id")
    doctor_id = body.get("doctor_id")
    if (not isinstance(patient_id, int) or not isinstance(doctor_id, int)
            or patient_id <= 0 or doctor_id <= 0):
        return error_response(400, "VALIDATION_ERROR",
                              "patient_id and doctor_id must be positive integers")
    return jsonify(calculate(patient_id, doctor_id))


@app.post("/api/billing/invoices")
def create_invoice():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    appointment_id = body.get("appointment_id")
    patient_id = body.get("patient_id")
    doctor_id = body.get("doctor_id")
    if not all(isinstance(i, int) and i > 0 for i in (appointment_id, patient_id, doctor_id)):
        return error_response(400, "VALIDATION_ERROR",
                              "appointment_id, patient_id and doctor_id must be positive integers")

    # one invoice per appointment
    if query_one("SELECT invoice_id FROM invoices WHERE appointment_id = %s", (appointment_id,)):
        return error_response(409, "INVOICE_EXISTS",
                              f"Appointment {appointment_id} already has an invoice")

    result = calculate(patient_id, doctor_id)

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO invoices (appointment_id, patient_id, consultation_fee, "
            "loyalty_discount, insurance_covered, booking_fee, total) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (appointment_id, patient_id, result["consultation_fee"],
             result["loyalty_discount"], result["insurance_covered"],
             result["booking_fee"], result["total"]),
        )
        conn.commit()
        invoice_id = cursor.lastrowid
    finally:
        conn.close()

    result["invoice_id"] = invoice_id
    result["appointment_id"] = appointment_id
    result["status"] = "ISSUED"
    return jsonify(result), 201


@app.get("/api/billing/invoices/<int:appointment_id>")
def get_invoice(appointment_id):
    row = query_one("SELECT * FROM invoices WHERE appointment_id = %s", (appointment_id,))
    if row is None:
        return error_response(404, "NOT_FOUND",
                              f"Invoice for appointment {appointment_id} not found")
    return jsonify({
        "invoice_id": row["invoice_id"],
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "consultation_fee": float(row["consultation_fee"]),
        "loyalty_discount": float(row["loyalty_discount"]),
        "insurance_covered": float(row["insurance_covered"]),
        "booking_fee": float(row["booking_fee"]),
        "total": float(row["total"]),
        "status": row["status"],
    })


@app.put("/api/billing/invoices/<int:appointment_id>/cancel")
def cancel_invoice(appointment_id):
    """ISSUED -> CANCELLED in one atomic UPDATE. Called when an appointment is cancelled."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE invoices SET status = 'CANCELLED' "
            "WHERE appointment_id = %s AND status = 'ISSUED'",
            (appointment_id,),
        )
        changed = cursor.rowcount
        conn.commit()
    finally:
        conn.close()

    if changed == 0:
        if query_one("SELECT invoice_id FROM invoices WHERE appointment_id = %s",
                     (appointment_id,)) is None:
            return error_response(404, "NOT_FOUND",
                                  f"Invoice for appointment {appointment_id} not found")
        return error_response(409, "INVALID_STATUS",
                              f"Invoice for appointment {appointment_id} is already cancelled")

    return get_invoice(appointment_id)


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)