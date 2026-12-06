"""The one error format shared by all 5 services (ground rule 3).

Every error is returned as:
    {"error": {"code": "NOT_FOUND", "message": "Appointment 15 not found"}}

Copy this file unchanged into every service folder so the format is identical.
"""

from flask import jsonify
from werkzeug.exceptions import HTTPException

# Default code for each HTTP status, used when Flask itself raises the error
# (unknown URL, wrong method, bad JSON ...).
STATUS_CODES = {
    400: "VALIDATION_ERROR",
    401: "INVALID_CREDENTIALS",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    415: "VALIDATION_ERROR",   # body is not JSON (wrong Content-Type)
    500: "INTERNAL_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


def error_response(status, code, message):
    """Build the standard error body. Use it in every endpoint:

        return error_response(404, "NOT_FOUND", f"Slot {slot_id} not found")
    """
    return jsonify({"error": {"code": code, "message": message}}), status


def register_error_handlers(app):
    """Make Flask answer its own errors in JSON instead of an HTML page."""

    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        code = STATUS_CODES.get(e.code, "ERROR")
        return error_response(e.code, code, e.description)

    @app.errorhandler(Exception)
    def handle_unexpected_error(e):
        # Never crash and never show a stack trace to the caller.
        app.logger.exception(e)
        return error_response(500, "INTERNAL_ERROR", "Unexpected server error")
