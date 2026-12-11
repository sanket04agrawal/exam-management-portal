"""Examination slots: examiners create/update/remove/complete their own slots,
the admin views all slots and handles exceptional changes."""
from datetime import date, datetime

from app.extensions import db
from app.models import Examination, Slot, User
from app.services import cache_service, notification_service
from app.services.booking_service import log_booking
from app.utils.errors import ApiError, conflict, not_found
from app.utils.pagination import apply_sort, paginate

SORTS = {'date': (Slot.date, Slot.start_time), 'created_at': Slot.created_at}


def get_slot(slot_id):
    slot = db.session.get(Slot, slot_id)
    if slot is None:
        raise not_found('Slot')
    return slot


# ---------- ownership checks: an examiner works only with their own data ----------

def examiner_exam(examiner, exam_id):
    exam = db.session.get(Examination, exam_id)
    if exam is None:
        raise not_found('Examination')
    if examiner not in exam.examiners:
        raise ApiError('You are not assigned to this examination.', 403)
    return exam


def examiner_slot(examiner, slot_id):
    slot = get_slot(slot_id)
    if slot.examiner_id != examiner.id:
        raise ApiError('This slot belongs to another examiner.', 403)
    return slot


def _minutes(fields):
    start = datetime.combine(fields['date'], fields['start_time'])
    end = datetime.combine(fields['date'], fields['end_time'])
    return int((end - start).total_seconds() // 60)


def _check_slot_rules(exam, fields, examiner_id, exclude_id=None, owner_label='You'):
    if fields['date'] < date.today():
        raise ApiError('The slot date cannot be in the past.')
    if _minutes(fields) < exam.duration_minutes:
        raise ApiError(f'A slot must be at least {exam.duration_minutes} minutes long '
                       f'(the examination duration).')
    if Slot.find_clash(examiner_id, fields['date'], fields['start_time'], fields['end_time'],
                       exclude_id=exclude_id):
        raise conflict(f'{owner_label} already have another slot that overlaps this time.'
                       if owner_label == 'You' else
                       f'{owner_label} already has another slot at that time.')


# --------------------------------------------------------------------------- examiner

def _apply_examiner_slot(slot, exam, examiner, fields):
    if fields['date'] < exam.booking_start:
        raise ApiError(f'Slots must be on or after the booking start date '
                       f'({exam.booking_start:%d %b %Y}).')
    _check_slot_rules(exam, fields, examiner.id, exclude_id=slot.id)
    for key in ('date', 'start_time', 'end_time', 'venue', 'meeting_link', 'capacity'):
        setattr(slot, key, fields[key])
    slot.available_seats = fields['capacity']  # nobody has booked yet (checked by the callers)
    slot.status = 'Available'


def create_slot(examiner, exam_id, fields):
    exam = examiner_exam(examiner, exam_id)
    if not exam.slot_creation_is_open():
        raise ApiError(f'Slot creation is not open for this examination '
                       f'(window: {exam.slot_creation_start:%d %b} - '
                       f'{exam.slot_creation_end:%d %b %Y}, status: {exam.status}).', 409)
    slot = Slot()
    _apply_examiner_slot(slot, exam, examiner, fields)  # validate first, then attach and save
    slot.exam, slot.examiner = exam, examiner
    db.session.add(slot)
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)
    return slot


def update_slot(examiner, slot_id, fields):
    slot = examiner_slot(examiner, slot_id)
    if not slot.can_be_modified():
        raise ApiError('Slots can only be changed during slot creation, before anyone books.',
                       409)
    _apply_examiner_slot(slot, slot.exam, examiner, fields)
    db.session.commit()
    cache_service.clear_exam_cache(slot.exam_id)
    return slot


def delete_slot(examiner, slot_id):
    slot = examiner_slot(examiner, slot_id)
    if not slot.can_be_modified():
        raise ApiError('Slots can only be removed during slot creation, before anyone books.',
                       409)
    exam_id = slot.exam_id
    db.session.delete(slot)
    db.session.commit()
    cache_service.clear_exam_cache(exam_id)


def complete_slot(examiner, slot_id):
    """Mark the examination in this slot as completed once every student is done."""
    slot = examiner_slot(examiner, slot_id)
    if slot.status in ('Cancelled', 'Completed'):
        raise ApiError(f'This slot is already {slot.status.lower()}.', 409)
    if slot.date > date.today():
        raise ApiError('A slot can be completed only on or after its date.')
    waiting = [b for b in slot.active_bookings if b.status == 'Booked']
    if waiting:
        raise ApiError(f'{len(waiting)} student(s) still need to be evaluated or marked absent.',
                       409)
    slot.status = 'Completed'
    db.session.commit()
    cache_service.clear_exam_cache(slot.exam_id)
    return slot


def examiner_exam_slots(examiner, exam):
    rows = []
    for slot in exam.slots:
        if slot.examiner_id != examiner.id:
            continue
        row = slot.to_dict()
        row['bookings'] = [b.to_dict() for b in slot.active_bookings]
        rows.append(row)
    return rows


# --------------------------------------------------------------------------- admin

def list_slots(exam_id=None, examiner_id=None, status='', on_date=None):
    query = Slot.query.options(*Slot.eager())
    if exam_id:
        query = query.filter(Slot.exam_id == exam_id)
    if examiner_id:
        query = query.filter(Slot.examiner_id == examiner_id)
    if status:
        query = query.filter(Slot.status == status)
    if on_date:
        query = query.filter(Slot.date == on_date)
    slots, pagination = paginate(apply_sort(query, SORTS, '-date'))
    return [s.to_dict() for s in slots], pagination


def _log_for_booked_students(slot, admin, action, details):
    """Log the change on every active booking of the slot; returns those bookings."""
    affected = [b for b in slot.bookings if b.status == 'Booked']
    for booking in affected:
        log_booking(booking, admin, action, details)
    return affected


def reschedule_slot(admin, slot_id, fields):
    """Exceptional situations: move a whole slot to a new date/time."""
    slot = get_slot(slot_id)
    if slot.status in ('Cancelled', 'Completed'):
        raise ApiError(f'A {slot.status.lower()} slot cannot be rescheduled.', 409)
    _check_slot_rules(slot.exam, fields, slot.examiner_id, exclude_id=slot.id,
                      owner_label=slot.examiner.name)

    old_label = slot.label
    for key in ('date', 'start_time', 'end_time', 'venue', 'meeting_link'):
        setattr(slot, key, fields[key])
    affected = _log_for_booked_students(slot, admin, 'Rescheduled',
                                        f'{old_label} -> {slot.label} (admin)')
    db.session.commit()
    cache_service.clear_exam_cache(slot.exam_id)
    for booking in affected:
        notification_service.booking_changed(booking.id, 'rescheduled')
    return slot, len(affected)


def change_slot_examiner(admin, slot_id, examiner_id):
    """Exceptional situations: hand a slot (and its students) to another examiner."""
    slot = get_slot(slot_id)
    if slot.status in ('Cancelled', 'Completed'):
        raise ApiError(f'The examiner of a {slot.status.lower()} slot cannot be changed.', 409)
    examiner = db.session.get(User, examiner_id)
    if examiner is None or examiner.role != 'examiner':
        raise not_found('Examiner')
    if not examiner.is_active:
        raise ApiError('Please choose an active examiner.')
    if examiner.id == slot.examiner_id:
        raise ApiError('This examiner is already assigned to the slot.', 409)
    if examiner not in slot.exam.examiners:
        raise ApiError(f'{examiner.name} is not assigned to this examination. '
                       f'Assign them to the examination first.')
    if Slot.find_clash(examiner.id, slot.date, slot.start_time, slot.end_time):
        raise conflict(f'{examiner.name} already has a slot at that time.')

    old_name = slot.examiner.name
    slot.examiner = examiner
    affected = _log_for_booked_students(slot, admin, 'Examiner changed',
                                        f'{old_name} -> {examiner.name}')
    db.session.commit()
    cache_service.clear_exam_cache(slot.exam_id)
    for booking in affected:
        notification_service.booking_changed(booking.id, 'rescheduled')
    return slot


def cancel_slot(slot_id):
    slot = get_slot(slot_id)
    if slot.status in ('Cancelled', 'Completed'):
        raise ApiError(f'This slot is already {slot.status.lower()}.', 409)
    if slot.active_bookings:
        raise ApiError('Students are booked in this slot. Reschedule their bookings first.', 409)
    slot.status = 'Cancelled'
    db.session.commit()
    cache_service.clear_exam_cache(slot.exam_id)
    return slot
