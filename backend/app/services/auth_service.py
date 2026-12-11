"""Login, student registration, profile updates and the programmatic admin."""
import logging

from flask import current_app
from flask_jwt_extended import create_access_token

from app.extensions import cache, db
from app.models import StudentProfile, User
from app.utils.errors import ApiError, conflict

log = logging.getLogger(__name__)


# ---------- login throttling (stored in the Redis cache) ----------

def _attempts_key(email):
    return f'login_failures:{email}'


def _failed_attempts(email):
    try:
        return cache.get(_attempts_key(email)) or 0
    except Exception:  # cache down: do not block logins
        return 0


def _record_failure(email):
    try:
        cache.set(_attempts_key(email), _failed_attempts(email) + 1,
                  timeout=current_app.config['LOGIN_LOCK_SECONDS'])
    except Exception as exc:
        log.warning('Could not record failed login: %s', exc)


def _reset_failures(email):
    try:
        cache.delete(_attempts_key(email))
    except Exception:
        pass


# ---------- public functions ----------

def authenticate(email, password):
    email = (email or '').strip().lower()
    if not email or not password:
        raise ApiError('Email and password are required.')
    if _failed_attempts(email) >= current_app.config['LOGIN_MAX_ATTEMPTS']:
        minutes = current_app.config['LOGIN_LOCK_SECONDS'] // 60
        raise ApiError(f'Too many failed attempts. Please try again in {minutes} minutes.', 429)

    user = User.query.filter_by(email=email).first()
    if user is None or not user.check_password(password):
        _record_failure(email)
        raise ApiError('Invalid email or password.', 401)
    if not user.is_active:
        raise ApiError('Your account has been deactivated. Please contact the admin.', 403)
    _reset_failures(email)
    return user


def issue_token(user):
    # The token stores the user id; the role is also added so the frontend can read it.
    return create_access_token(identity=str(user.id), additional_claims={'role': user.role})


def email_taken(email, exclude_id=None):
    query = User.query.filter(User.email == email)
    if exclude_id:
        query = query.filter(User.id != exclude_id)
    return query.first() is not None


def register_student(fields):
    """Only students can register. Examiners are added by the admin."""
    if email_taken(fields['email']):
        raise conflict('An account with this email already exists.')
    if StudentProfile.query.filter_by(roll_number=fields['roll_number']).first():
        raise conflict('This roll number is already registered.')

    user = User(name=fields['name'], email=fields['email'], role='student', phone=fields['phone'])
    user.set_password(fields['password'])
    user.student_profile = StudentProfile(roll_number=fields['roll_number'],
                                          program=fields['program'])
    db.session.add(user)
    db.session.commit()
    return user


def update_profile(user, fields):
    user.name = fields['name']
    user.phone = fields['phone']
    if user.student_profile:
        user.student_profile.program = fields['program']
    if user.examiner_profile:
        user.examiner_profile.designation = fields['designation']

    if fields['new_password']:
        if not user.check_password(fields['current_password']):
            raise ApiError('Current password is incorrect.')
        user.set_password(fields['new_password'])

    db.session.commit()
    return user


def create_admin_if_missing(app):
    """The single admin is created programmatically - there is no admin registration."""
    if User.query.filter_by(role='admin').first() is None:
        admin = User(name=app.config['ADMIN_NAME'], email=app.config['ADMIN_EMAIL'].lower(),
                     role='admin')
        admin.set_password(app.config['ADMIN_PASSWORD'])
        db.session.add(admin)
        db.session.commit()
        app.logger.info('Admin created: %s', admin.email)
