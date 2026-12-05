"""Notification Service (port 5005).

Phase 1: /health and the shared error format.
Phase 2: POST /api/notifications/send and GET /api/notifications?patient_id=
"""

from flask import Flask, jsonify

import config
from errors import register_error_handlers

app = Flask(__name__)
register_error_handlers(app)


@app.get("/health")
def health():
    return jsonify({"service": config.SERVICE_NAME, "status": "UP"})


if __name__ == "__main__":
    app.run(port=config.PORT, debug=True)
