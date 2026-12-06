"""Appointment Service (port 5001)."""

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