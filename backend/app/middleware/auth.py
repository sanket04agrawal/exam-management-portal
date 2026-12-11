"""Authentication and role-based authorization (JWT, Flask-JWT-Extended).

Every protected request must send:   Authorization: Bearer <token>
The token holds the user id; the role is looked up in the database on every
request, so a deactivated user is locked out immediately.
"""
from functools import wraps

from flask import g, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extensions import db
from app.models import User
from app.utils.errors import ApiError


def load_user(roles):
    """Check the token and the role, then store the user in flask.g.user."""
    verify_jwt_in_request()  # 401 if the token is missing, expired or invalid
    try:
        user = db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        raise ApiError('Invalid session. Please log in again.', 401)
    if user is None or not user.is_active:
        raise ApiError('Your account is inactive. Please contact the admin.', 401)
    if user.role not in roles:
        raise ApiError('You are not allowed to access this.', 403)
    g.user = user
    return user


def require_role(*roles):
    """A before_request guard for a whole blueprint (all routes of one role)."""
    def guard():
        if request.method == 'OPTIONS':  # CORS preflight carries no token
            return None
        load_user(roles)
        return None
    return guard


def role_required(*roles):
    """Decorator for a single route."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            load_user(roles)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def current_user():
    return g.user
