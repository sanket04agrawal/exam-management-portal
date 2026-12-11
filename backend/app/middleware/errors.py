"""Centralized error handling: every error leaves the API as the same JSON shape
    {"message": "...", "error": "<code>", "status": <http status>}
so the frontend can always show `message` to the user."""
from flask import jsonify
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from app.extensions import db, jwt
from app.utils.errors import ApiError

HTTP_MESSAGES = {
    400: 'The request could not be understood.',
    404: 'Not found.',
    405: 'Method not allowed.',
    413: 'The request is too large.',
    415: 'Please send JSON (Content-Type: application/json).',
}


def error_response(message, status, details=None):
    return jsonify(ApiError(message, status, details).to_dict()), status


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        db.session.rollback()  # never keep half-done changes after an error
        return jsonify(error.to_dict()), error.status

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        status = error.code or 500
        return error_response(HTTP_MESSAGES.get(status, error.description), status)

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(error):
        # A database rule (unique / foreign key) stopped the change
        db.session.rollback()
        app.logger.warning('Integrity error: %s', error.orig)
        return error_response('This change conflicts with existing data.', 409)

    @app.errorhandler(Exception)
    def handle_unexpected(error):
        db.session.rollback()
        app.logger.exception('Unhandled error')
        return error_response('Something went wrong on the server.', 500)

    # ---- JSON messages for token problems (instead of the default {"msg": ...}) ----
    @jwt.unauthorized_loader
    def missing_token(reason):
        return error_response('Please log in to continue.', 401)

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return error_response('Invalid session. Please log in again.', 401)

    @jwt.expired_token_loader
    def expired_token(header, payload):
        return error_response('Your session has expired. Please log in again.', 401)
