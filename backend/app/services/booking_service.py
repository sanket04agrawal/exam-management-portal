"""Bookings: students book/cancel, the admin views and reschedules.

Rules enforced here:
- book only while the examination's booking period is open
- one active booking per student per examination (also a unique index in SQLite)
- no overbooking: seats are taken with one atomic UPDATE (take_seat)
- a slot becomes Full automatically and Available again after a cancellation
"""
from datetime import date, datetime

from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Booking, BookingLog, Examination, Slot, StudentProfile, User
from app.services import cache_service, notification_service
from app.utils.errors import ApiError, conflict, not_found
from app.utils.pagination import apply_sort, paginate
from app.utils.validators import like

ADMIN_SORTS = {'booked_at': (Booking.booked_at, Booking.id), 'slot_date': (Slot.date, Slot.start_time),
               'student': User.name}


def get_booking(booking_id):
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        raise not_found('Booking')
    return booking


def log_booking(booking, actor, action, details=''):
    """Record what happened to a booking and who did it (keeps complete history)."""
    db.session.add(BookingLog(booking=booking, actor_id=actor.id, action=action,
                              details=(details or '')[:300]))


def take_seat(slot):
    """Reserve one seat in a slot.
    The UPDATE only succeeds while a seat is still free, so two students booking
    the last seat at the same moment can never both get it (no overbooking)."""
    result = db.session.execute(
        update(Slot)
        .where(Slot.id == slot.id, Slot.status == 'Available', Slot.available_seats > 0)
        .values(available_seats=Slot.available_seats - 1)
        .execution_options(synchronize_session=False))
    if result.rowcount == 0:
        raise conflict('Sorry, this slot is already full or no longer available.')
    db.session.refresh(slot)
    slot.refresh_status()  # becomes 'Full' when the last seat is taken


def free_seat(slot):
    slot.available_seats = min(slot.available_seats + 1, slot.capacity)
    slot.refresh_status()  # a Full slot becomes 'Available' again


# --------------------------------------------------------------------------- student

def student_booking(student, booking_id):
    booking = get_booking(booking_id)
    if booking.student_id != student.id:
        raise not_found('Booking')  # do not reveal other students' bookings
    return booking


def active_bookings_by_exam(student):
    """{exam_id: booking} for the student's non-cancelled bookings."""
    bookings = (Booking.query.options(*Booking.eager())
                .filter(Booking.student_id == student.id, Booking.status != 'Cancelled').all())
    return {b.exam_id: b for b in bookings}


def book_slot(student, slot_id):
    slot = db.session.get(Slot, slot_id)
    if slot is None:
        raise not_found('Slot')
    exam = slot.exam
    if exam.status == 'Draft' or exam.course.status != 'Active':
        raise not_found('Slot')
    if not exam.booking_is_open():
        raise ApiError(f'Booking is not open for this examination (booking period: '
                       f'{exam.booking_start:%d %b} - {exam.booking_end:%d %b %Y}).', 409)
    if slot.date < date.today():
        raise ApiError('This slot is in the past.')
    if Booking.active_for(student.id, exam.id):
        raise conflict('You have already booked a slot for this examination.')
    clash = Booking.student_clash(student.id, slot)
    if clash:
        raise conflict(f'You already have {clash.exam.name} booked at an overlapping time '
                       f'({clash.slot.label}).')

    take_seat(slot)  # raises an error if the slot is full (prevents overbooking)
    booking = Booking(student=student, slot=slot, exam_id=exam.id)
    db.session.add(booking)
    log_booking(booking, student, 'Booked', slot.label)
    try:
        db.session.commit()
    except IntegrityError:  # the unique index caught a double booking (e.g. a double click)
        db.session.rollback()
        raise conflict('You have already booked a slot for this examination.')

    cache_service.clear_exam_cache(exam.id)
    notification_service.booking_changed(booking.id, 'booked')
    return booking


def cancel_booking(student, booking_id):
    booking = student_booking(student, booking_id)
    if not booking.can_cancel():
        raise ApiError('This booking can no longer be cancelled '
                       '(only active bookings, before the booking deadline).', 409)
    booking.status = 'Cancelled'
    booking.cancelled_at = datetime.now()
    free_seat(booking.slot)
    log_booking(booking, student, 'Cancelled', 'Cancelled by student')
    db.session.commit()
    cache_service.clear_exam_cache(booking.exam_id)
    notification_service.booking_changed(booking.id, 'cancelled')
    return booking


def student_history(student, status=''):
    """Complete booking history, including cancelled bookings."""
    query = (Booking.query.join(Slot, Booking.slot_id == Slot.id).options(*Booking.eager())
             .filter(Booking.student_id == student.id))
    if status:
        query = query.filter(Booking.status == status)
    bookings, pagination = paginate(query.order_by(Slot.date.desc(), Slot.start_time.desc()))
    return [b.to_dict(with_logs=True) for b in bookings], pagination


# --------------------------------------------------------------------------- examiner

def examiner_booking(examiner, booking_id):
    booking = get_booking(booking_id)
    if booking.slot.examiner_id != examiner.id:
        raise ApiError('You can only see students booked into your own slots.', 403)
    return booking


def examiner_bookings_query(examiner):
    return (Booking.query.join(Slot, Booking.slot_id == Slot.id)
            .filter(Slot.examiner_id == examiner.id, Booking.status != 'Cancelled'))


def examiner_bookings(examiner, q='', exam_id=None, status=''):
    query = (examiner_bookings_query(examiner).join(User, Booking.student_id == User.id)
             .join(StudentProfile).options(*Booking.eager()))
    if q:
        query = query.filter(or_(User.name.ilike(like(q), escape='\\'),
                                 StudentProfile.roll_number.ilike(like(q), escape='\\')))
    if exam_id:
        query = query.filter(Booking.exam_id == exam_id)
    if status:
        query = query.filter(Booking.status == status)
    bookings, pagination = paginate(query.order_by(Slot.date.desc(), Slot.start_time))
    rows = []
    for b in bookings:
        row = b.to_dict()
        row['total_marks'] = b.evaluation.total_marks if b.evaluation else None
        row['evaluation_status'] = b.evaluation.status if b.evaluation else None
        rows.append(row)
    return rows, pagination


# --------------------------------------------------------------------------- admin

def admin_bookings(q='', exam_id=None, examiner_id=None, status=''):
    query = (Booking.query.join(Slot, Booking.slot_id == Slot.id)
             .join(User, Booking.student_id == User.id).join(StudentProfile)
             .join(Examination, Booking.exam_id == Examination.id)
             .options(*Booking.eager()))
    if q:
        query = query.filter(or_(User.name.ilike(like(q), escape='\\'),
                                 User.email.ilike(like(q), escape='\\'),
                                 StudentProfile.roll_number.ilike(like(q), escape='\\'),
                                 Examination.name.ilike(like(q), escape='\\')))
    if exam_id:
        query = query.filter(Booking.exam_id == exam_id)
    if examiner_id:
        query = query.filter(Slot.examiner_id == examiner_id)
    if status:
        query = query.filter(Booking.status == status)
    bookings, pagination = paginate(apply_sort(query, ADMIN_SORTS, '-booked_at'))
    return [b.to_dict() for b in bookings], pagination


def admin_booking_detail(booking_id):
    booking = get_booking(booking_id)
    data = booking.to_dict(with_logs=True)
    data['evaluation'] = booking.evaluation.to_dict() if booking.evaluation else None
    # Slots this booking could be moved to (same exam, free seat, not in the past)
    options = (Slot.query.options(*Slot.eager())
               .filter(Slot.exam_id == booking.exam_id, Slot.id != booking.slot_id,
                       Slot.status == 'Available', Slot.available_seats > 0,
                       Slot.date >= date.today())
               .order_by(Slot.date, Slot.start_time).all())
    data['slot_options'] = [s.to_dict() for s in options]
    return data


def reschedule_booking(admin, booking_id, slot_id):
    """Move a student to another slot of the same examination. Choosing a slot of
    another examiner is how the admin reassigns the student to a different examiner."""
    booking = get_booking(booking_id)
    if booking.status != 'Booked':
        raise ApiError(f'Only active bookings can be rescheduled (this one is '
                       f'{booking.status}).', 409)
    new_slot = db.session.get(Slot, slot_id)
    if new_slot is None:
        raise not_found('Slot')
    if new_slot.exam_id != booking.exam_id:
        raise ApiError('The new slot must belong to the same examination.')
    if new_slot.id == booking.slot_id:
        raise ApiError('The student is already in this slot.', 409)
    if new_slot.date < date.today():
        raise ApiError('The new slot is in the past.')
    clash = Booking.student_clash(booking.student_id, new_slot, exclude_id=booking.id)
    if clash:
        raise conflict(f'{booking.student.name} has {clash.exam.name} at an overlapping time.')

    old_slot = booking.slot
    take_seat(new_slot)
    free_seat(old_slot)
    booking.slot = new_slot
    details = (f'{old_slot.label} ({old_slot.examiner.name}) -> '
               f'{new_slot.label} ({new_slot.examiner.name})')
    log_booking(booking, admin, 'Rescheduled', details)
    db.session.commit()
    cache_service.clear_exam_cache(booking.exam_id)
    notification_service.booking_changed(booking.id, 'rescheduled')
    return booking
