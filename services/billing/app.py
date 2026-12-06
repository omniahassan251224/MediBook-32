"""Billing Service (port 5003)."""

from flask import Flask, jsonify

import config
from db import query_one
from errors import error_response, register_error_handlers

app = Flask(__name__)
register_error_handlers(app)


def plan_json(row):
    return {
        "plan_code": row["plan_code"],
        "plan_name": row["plan_name"],
        "coverage_percent": round(float(row["coverage_percent"]), 2),
        "max_coverage": round(float(row["max_coverage"]), 2),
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
    return jsonify(plan_json(plan))


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)