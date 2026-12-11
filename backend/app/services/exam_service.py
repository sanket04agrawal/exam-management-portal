"""Examinations: create/update/delete, timeline status, examiners, rubrics, results."""
from datetime import date, datetime

from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import (EXAM_ACTIONS, Booking, Course, Evaluation, Examination, Rubric, Slot,
                        User)
from app.services import cache_service, notification_service
from app.utils.errors import ApiError, not_found
from app.utils.pagination import apply_sort, paginate
from app.utils.validators import like

SORTS = {'id': Examination.id, 'name': Examination.name,
         'booking_start': Examination.booking_start, 'status': Examination.status}


def get_exam(exam_id):
    exam = db.session.get(Examination, exam_id)
    if exam is None:
        raise not_found('Examination')
    return exam


def has_evaluations(exam):
    return Evaluation.query.join(Booking).filter(Booking.exam_id == exam.id).first() is not None


# --------------------------------------------------------------------------- listing

def list_exams(q='', status='', exam_type='', course_id=None):
    query = (Examination.query.join(Course)
             .options(joinedload(Examination.course), selectinload(Examination.examiners),
                      selectinload(Examination.rubrics)))
    if q:
        query = query.filter(or_(Examination.name.ilike(like(q), escape='\\'),
                                 Course.code.ilike(like(q), escape='\\'),
                                 Course.name.ilike(like(q), escape='\\')))
    if status:
        query = query.filter(Examination.status == status)
    if exam_type:
        query = query.filter(Examination.exam_type == exam_type)
    if course_id:
        query = query.filter(Examination.course_id == course_id)
    exams, pagination = paginate(apply_sort(query, SORTS, '-id'))

    # Count slots and bookings for these exams in two grouped queries (not one per exam)
    ids = [e.id for e in exams]
    slot_counts = dict(db.session.query(Slot.exam_id, func.count(Slot.id))
                       .filter(Slot.exam_id.in_(ids), Slot.status != 'Cancelled')
                       .group_by(Slot.exam_id).all())
    booking_counts = dict(db.session.query(Booking.exam_id, func.count(Booking.id))
                          .filter(Booking.exam_id.in_(ids), Booking.status != 'Cancelled')
                          .group_by(Booking.exam_id).all())
    rows = []
    for exam in exams:
        data = exam.to_dict()
        data['slot_count'] = slot_counts.get(exam.id, 0)
        data['booking_count'] = booking_counts.get(exam.id, 0)
        rows.append(data)
    return rows, pagination


def exam_detail(exam_id):
    """Everything the admin's examination page needs."""
    exam = get_exam(exam_id)
    bookings = (Booking.query.filter_by(exam_id=exam.id).options(*Booking.eager())
                .order_by(Booking.booked_at.desc(), Booking.id.desc()).all())
    booking_rows = []
    for b in bookings:
        row = b.to_dict()
        row['evaluation'] = b.evaluation.to_dict() if b.evaluation else None
        booking_rows.append(row)

    examiners = (User.query.filter_by(role='examiner', is_active=True)
                 .options(joinedload(User.examiner_profile)).order_by(User.name).all())
    return {
        'exam': exam.to_dict(),
        'rubrics': [r.to_dict() for r in exam.rubrics],
        'rubrics_locked': has_evaluations(exam),
        'slots': [s.to_dict() for s in exam.slots],
        'bookings': booking_rows,
        'all_examiners': [{'id': e.id, 'name': e.name,
                           'department': e.examiner_profile.department} for e in examiners],
        'allowed_actions': [action for action, (allowed, _) in EXAM_ACTIONS.items()
                            if exam.status in allowed],
        'unpublished': (Evaluation.query.join(Booking)
                        .filter(Booking.exam_id == exam.id, Evaluation.status == 'Submitted')
                        .count()),
    }


# --------------------------------------------------------------------------- create / update

def _apply(exam, fields):
    course = db.session.get(Course, fields['course_id'])
    if course is None:
        raise not_found('Course')
    if exam.id and fields['max_marks'] != exam.max_marks and has_evaluations(exam):
        raise ApiError('Maximum marks cannot change after students have been evaluated.', 409)
    exam.course = course
    for key, value in fields.items():
        if key != 'course_id':
            setattr(exam, key, value)


def create_exam(fields):
    exam = Examination(status='Draft')
    _apply(exam, fields)
    db.session.add(exam)
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)
    return exam


def update_exam(exam_id, fields):
    exam = get_exam(exam_id)
    if exam.status == 'Completed':
        raise ApiError('A completed examination cannot be edited.', 409)
    _apply(exam, fields)
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)
    return exam


def delete_exam(exam_id):
    exam = get_exam(exam_id)
    if Booking.query.filter_by(exam_id=exam.id).first():
        raise ApiError('Students have booked this examination, so it cannot be deleted.', 409)
    db.session.delete(exam)  # rubrics and slots are deleted with it (cascade)
    db.session.commit()
    cache_service.clear_exam_cache(exam_id)


# --------------------------------------------------------------------------- status (timeline)

def change_status(exam_id, action):
    """Open/close slot creation, open/close booking, mark completed.
    Returns (exam, warning-or-None)."""
    exam = get_exam(exam_id)
    if action not in EXAM_ACTIONS:
        raise ApiError(f'Unknown action. Use one of: {", ".join(EXAM_ACTIONS)}.')
    allowed_from, new_status = EXAM_ACTIONS[action]
    if exam.status not in allowed_from:
        raise ApiError(f'This is not possible while the examination is "{exam.status}".', 409)

    if action == 'open_slot_creation':
        if not exam.examiners:
            raise ApiError('Assign at least one examiner first.')
        if not exam.rubrics:
            raise ApiError('Add the evaluation rubric first.')
        if abs(exam.total_weightage - 100) > 0.01:
            raise ApiError(f'Rubric weightages must add up to 100% '
                           f'(currently {exam.total_weightage:g}%).')
    if action == 'open_booking' and not any(s.status != 'Cancelled' for s in exam.slots):
        raise ApiError('Examiners have not created any slots yet.')
    if action == 'complete':
        pending = Booking.query.filter_by(exam_id=exam.id, status='Booked').count()
        if pending:
            raise ApiError(f'{pending} booking(s) still need evaluation (or marking absent).',
                           409)
        for slot in exam.slots:
            if slot.status != 'Cancelled':
                slot.status = 'Completed'

    exam.status = new_status
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)

    # Warn when the dates do not cover today (the window is checked together with the status)
    today = date.today()
    warning = None
    if new_status == 'Slot Creation' and not (exam.slot_creation_start <= today
                                              <= exam.slot_creation_end):
        warning = ('Today is outside the slot creation dates, so examiners cannot create '
                   'slots until the dates are updated.')
    if new_status == 'Booking Open' and not exam.booking_start <= today <= exam.booking_end:
        warning = ('Today is outside the booking dates, so students cannot book until '
                   'the dates are updated.')
    return exam, warning


# --------------------------------------------------------------------------- examiners

def assign_examiners(exam_id, ids):
    exam = get_exam(exam_id)
    examiners = User.query.filter(User.id.in_(ids), User.role == 'examiner').all() if ids else []
    if len(examiners) != len(ids):
        raise ApiError('One or more examiners were not found.', 404)

    current = {e.id for e in exam.examiners}
    for examiner in examiners:
        if examiner.id not in current and not examiner.is_active:
            raise ApiError(f'{examiner.name} is inactive and cannot be assigned.')

    for examiner in exam.examiners:
        if examiner.id not in ids and Slot.query.filter(
                Slot.exam_id == exam.id, Slot.examiner_id == examiner.id,
                Slot.status != 'Cancelled').first():
            raise ApiError(f'{examiner.name} already has slots for this examination. '
                           f'Change the examiner of those slots first.', 409)

    exam.examiners = examiners
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)
    return exam


# --------------------------------------------------------------------------- results

def publish_results(exam_id):
    exam = get_exam(exam_id)
    evaluations = (Evaluation.query.join(Booking)
                   .filter(Booking.exam_id == exam.id, Evaluation.status == 'Submitted').all())
    if not evaluations:
        raise ApiError('There are no new evaluations to publish.', 409)

    for evaluation in evaluations:
        evaluation.status = 'Published'
    exam.results_published = True
    exam.results_published_at = datetime.now()
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)

    notification_service.results_published([e.id for e in evaluations])  # email each student
    pending = Booking.query.filter_by(exam_id=exam.id, status='Booked').count()
    message = f'Published {len(evaluations)} result(s).'
    if pending:
        message += f' {pending} student(s) are still waiting to be evaluated.'
    return message, len(evaluations)


# --------------------------------------------------------------------------- rubrics

def _check_rubrics_editable(exam):
    if has_evaluations(exam):
        raise ApiError('Rubrics are locked because students have already been evaluated.', 409)


def _apply_rubric(rubric, exam, fields):
    others = sum(r.weightage for r in exam.rubrics if r.id != rubric.id)
    if others + fields['weightage'] > 100.001:
        raise ApiError(f'Total weightage cannot exceed 100% '
                       f'(other criteria already use {others:g}%).')
    for key, value in fields.items():
        setattr(rubric, key, value)


def get_rubric(rubric_id):
    rubric = db.session.get(Rubric, rubric_id)
    if rubric is None:
        raise not_found('Criterion')
    return rubric


def create_rubric(exam_id, fields):
    exam = get_exam(exam_id)
    _check_rubrics_editable(exam)
    rubric = Rubric()
    _apply_rubric(rubric, exam, fields)
    exam.rubrics.append(rubric)
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)
    return rubric


def update_rubric(rubric_id, fields):
    rubric = get_rubric(rubric_id)
    _check_rubrics_editable(rubric.exam)
    _apply_rubric(rubric, rubric.exam, fields)
    db.session.commit()
    cache_service.clear_exam_cache(rubric.exam_id)
    return rubric


def delete_rubric(rubric_id):
    rubric = get_rubric(rubric_id)
    exam_id = rubric.exam_id
    _check_rubrics_editable(rubric.exam)
    db.session.delete(rubric)
    db.session.commit()
    cache_service.clear_exam_cache(exam_id)

