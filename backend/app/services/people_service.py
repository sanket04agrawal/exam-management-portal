"""Examiners (added by the admin) and students (self-registered)."""
from datetime import date

from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import Booking, ExaminerProfile, Slot, StudentProfile, User
from app.services import cache_service
from app.services.auth_service import email_taken
from app.services.report_service import examiner_workload
from app.utils.errors import conflict, not_found
from app.utils.pagination import apply_sort, paginate
from app.utils.validators import like

STUDENT_SORTS = {'name': User.name, 'created_at': User.created_at,
                 'roll_number': StudentProfile.roll_number}


def get_user(user_id, role, label):
    user = db.session.get(User, user_id)
    if user is None or user.role != role:
        raise not_found(label)
    return user


# --------------------------------------------------------------------------- examiners

def list_examiners(q=''):
    query = (User.query.filter(User.role == 'examiner').join(ExaminerProfile)
             .options(joinedload(User.examiner_profile), selectinload(User.assigned_exams)))
    if q:
        query = query.filter(or_(User.name.ilike(like(q), escape='\\'),
                                 User.email.ilike(like(q), escape='\\'),
                                 ExaminerProfile.department.ilike(like(q), escape='\\')))
    users, pagination = paginate(query.order_by(User.name))
    workload = {row['id']: row for row in examiner_workload([u.id for u in users])}
    rows = []
    for user in users:
        data = user.to_dict()
        data['assigned_exams'] = [{'id': e.id, 'name': e.name} for e in user.assigned_exams]
        data.update({k: workload[user.id][k] for k in ('slots', 'booked', 'evaluated')})
        rows.append(data)
    return rows, pagination


def _apply_examiner(user, fields):
    if email_taken(fields['email'], exclude_id=user.id):
        raise conflict('Another account already uses this email.')
    user.name = fields['name']
    user.email = fields['email']
    user.phone = fields['phone']
    if fields['password']:
        user.set_password(fields['password'])
    if fields['is_active'] is not None:
        user.is_active = fields['is_active']
    profile = user.examiner_profile or ExaminerProfile()
    profile.department = fields['department']
    profile.designation = fields['designation']
    user.examiner_profile = profile


def create_examiner(fields):
    user = User(role='examiner')
    _apply_examiner(user, fields)
    db.session.add(user)
    db.session.commit()
    return user


def update_examiner(user_id, fields):
    """Returns (examiner, warning-or-None)."""
    user = get_user(user_id, 'examiner', 'Examiner')
    _apply_examiner(user, fields)
    db.session.commit()
    cache_service.clear_all_exam_cache()  # the examiner's name appears in cached schedules
    warning = None
    if not user.is_active:
        upcoming = (Booking.query.join(Slot)
                    .filter(Slot.examiner_id == user.id, Booking.status == 'Booked',
                            Slot.date >= date.today()).count())
        if upcoming:
            warning = (f'This examiner still has {upcoming} upcoming booking(s). '
                       f'Change the examiner of their slots.')
    return user, warning


# --------------------------------------------------------------------------- students

def list_students(q='', status=''):
    query = (User.query.filter(User.role == 'student').join(StudentProfile)
             .options(joinedload(User.student_profile)))
    if q:
        query = query.filter(or_(User.name.ilike(like(q), escape='\\'),
                                 User.email.ilike(like(q), escape='\\'),
                                 StudentProfile.roll_number.ilike(like(q), escape='\\'),
                                 StudentProfile.program.ilike(like(q), escape='\\')))
    if status in ('Active', 'Inactive'):
        query = query.filter(User.is_active == (status == 'Active'))
    users, pagination = paginate(apply_sort(query, STUDENT_SORTS, 'name'))
    booking_counts = dict(db.session.query(Booking.student_id, func.count(Booking.id))
                          .filter(Booking.student_id.in_([u.id for u in users]),
                                  Booking.status != 'Cancelled')
                          .group_by(Booking.student_id).all())
    rows = []
    for user in users:
        data = user.to_dict()
        data['booking_count'] = booking_counts.get(user.id, 0)
        rows.append(data)
    return rows, pagination


def student_detail(user_id):
    user = get_user(user_id, 'student', 'Student')
    bookings = (Booking.query.filter_by(student_id=user.id).options(*Booking.eager())
                .order_by(Booking.booked_at.desc(), Booking.id.desc()).all())
    rows = []
    for b in bookings:
        row = b.to_dict()
        row['evaluation'] = b.evaluation.to_dict() if b.evaluation else None
        rows.append(row)
    return user, rows


def set_student_status(user_id, is_active):
    user = get_user(user_id, 'student', 'Student')
    user.is_active = is_active
    db.session.commit()
    return user
