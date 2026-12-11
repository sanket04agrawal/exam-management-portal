"""HTTP layer for /api/auth: login, student registration, current user, profile, meta."""
from app.middleware.auth import current_user
from app.models import (BOOKING_STATUSES, COURSE_STATUSES, EVALUATION_STATUSES, EXAM_STATUSES,
                        EXAM_TYPES, SLOT_STATUSES)
from app.schemas import profile_input, registration_input
from app.services import auth_service
from app.utils.responses import created, ok
from app.utils.validators import json_body


def login():
    data = json_body()
    user = auth_service.authenticate(data.get('email'), data.get('password'))
    return ok(token=auth_service.issue_token(user), user=user.to_dict())


def register():
    user = auth_service.register_student(registration_input(json_body()))
    return created(message='Registration successful.', token=auth_service.issue_token(user),
                   user=user.to_dict())


def me():
    return ok(user=current_user().to_dict())


def update_profile():
    user = auth_service.update_profile(current_user(), profile_input(json_body()))
    return ok(message='Profile updated.', user=user.to_dict())


def meta():
    """Dropdown values for the frontend forms (so the UI never hard-codes them)."""
    return ok(exam_types=EXAM_TYPES, exam_statuses=EXAM_STATUSES,
              course_statuses=COURSE_STATUSES, slot_statuses=SLOT_STATUSES,
              booking_statuses=BOOKING_STATUSES, evaluation_statuses=EVALUATION_STATUSES)
