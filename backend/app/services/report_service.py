"""Statistics used by the monthly report job, the admin dashboard and the Reports page.
Counts are computed with grouped SQL queries (one query per figure, not one per row)."""
from collections import defaultdict
from datetime import date

from sqlalchemy import func

from app.extensions import db
from app.models import Booking, Course, Evaluation, Examination, Slot, User


def month_range(year, month):
    """First day of the month and first day of the next month."""
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def previous_month(today=None):
    today = today or date.today()
    return (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)


def _between(column, start, end):
    return (func.date(column) >= start.isoformat(), func.date(column) < end.isoformat())


def monthly_stats(year, month):
    start, end = month_range(year, month)
    today = date.today()
    in_month = (Slot.date >= start, Slot.date < end)

    # Examinations conducted = examinations that had at least one (non-cancelled) slot this month
    exams = (Examination.query.join(Slot).join(Course)
             .filter(*in_month, Slot.status != 'Cancelled').distinct().all())

    marks_by_exam = defaultdict(list)
    bookings_by_exam = defaultdict(int)
    rows = (db.session.query(Booking.exam_id, Evaluation.total_marks)
            .join(Slot, Booking.slot_id == Slot.id)
            .outerjoin(Evaluation, Evaluation.booking_id == Booking.id)
            .filter(*in_month, Booking.status != 'Cancelled').all())
    for exam_id, total in rows:
        bookings_by_exam[exam_id] += 1
        if total is not None:
            marks_by_exam[exam_id].append(total)

    exam_rows = []
    for exam in exams:
        marks = marks_by_exam[exam.id]
        exam_rows.append({
            'name': exam.name, 'course': exam.course.code, 'type': exam.exam_type,
            'bookings': bookings_by_exam[exam.id], 'evaluated': len(marks),
            'average': round(sum(marks) / len(marks), 2) if marks else None,
            'max_marks': exam.max_marks,
        })

    students_evaluated = (db.session.query(func.count(func.distinct(Evaluation.student_id)))
                          .filter(*_between(Evaluation.evaluated_at, start, end)).scalar())
    completed_bookings = (Booking.query.join(Slot)
                          .filter(*in_month, Booking.status == 'Completed').count())
    pending_evaluations = (Booking.query.join(Slot)
                           .filter(*in_month, Slot.date <= today, Booking.status == 'Booked')
                           .count())
    new_bookings = Booking.query.filter(*_between(Booking.booked_at, start, end)).count()
    cancellations = Booking.query.filter(*_between(Booking.cancelled_at, start, end)).count()

    # Most active examiners = most evaluations submitted this month
    examiner_rows = (db.session.query(User.name, func.count(Evaluation.id))
                     .join(Evaluation, Evaluation.examiner_id == User.id)
                     .filter(*_between(Evaluation.evaluated_at, start, end))
                     .group_by(User.id).order_by(func.count(Evaluation.id).desc())
                     .limit(5).all())

    return {
        'month_label': start.strftime('%B %Y'),
        'exams_conducted': len(exams),
        'students_evaluated': students_evaluated or 0,
        'completed_bookings': completed_bookings,
        'pending_evaluations': pending_evaluations,
        'new_bookings': new_bookings,
        'cancellations': cancellations,
        'exam_rows': exam_rows,
        'active_examiners': [{'name': name, 'evaluations': count}
                             for name, count in examiner_rows],
        'generated_on': today.strftime('%d %b %Y'),
    }


def exam_statistics():
    """One row per examination for the admin Reports page."""
    status_counts = defaultdict(lambda: defaultdict(int))
    for exam_id, status, count in (db.session.query(Booking.exam_id, Booking.status,
                                                    func.count(Booking.id))
                                   .group_by(Booking.exam_id, Booking.status).all()):
        status_counts[exam_id][status] = count

    marks = {exam_id: (count, avg, high, low) for exam_id, count, avg, high, low in (
        db.session.query(Booking.exam_id, func.count(Evaluation.id),
                         func.avg(Evaluation.total_marks), func.max(Evaluation.total_marks),
                         func.min(Evaluation.total_marks))
        .join(Evaluation, Evaluation.booking_id == Booking.id)
        .filter(Booking.status != 'Cancelled').group_by(Booking.exam_id).all())}

    slot_counts = dict(db.session.query(Slot.exam_id, func.count(Slot.id))
                       .filter(Slot.status != 'Cancelled').group_by(Slot.exam_id).all())

    rows = []
    for exam in Examination.query.join(Course).order_by(Examination.id.desc()).all():
        counts = status_counts[exam.id]
        evaluated, average, highest, lowest = marks.get(exam.id, (0, None, None, None))
        rows.append({
            'id': exam.id, 'name': exam.name, 'course_code': exam.course.code,
            'exam_type': exam.exam_type, 'status': exam.status,
            'results_published': exam.results_published, 'max_marks': exam.max_marks,
            'slots': slot_counts.get(exam.id, 0),
            'bookings': sum(n for s, n in counts.items() if s != 'Cancelled'),
            'cancelled': counts['Cancelled'],
            'evaluated': evaluated,
            'absent': counts['Absent'],
            'pending': counts['Booked'],
            'average': round(average, 2) if average is not None else None,
            'highest': highest,
            'lowest': lowest,
        })
    return rows


def examiner_workload(examiner_ids=None):
    """Slots, booked students, evaluations and pending evaluations for each examiner."""
    today = date.today()
    live_slot = Slot.status != 'Cancelled'

    slots = dict(db.session.query(Slot.examiner_id, func.count(Slot.id))
                 .filter(live_slot).group_by(Slot.examiner_id).all())
    booked = dict(db.session.query(Slot.examiner_id, func.count(Booking.id))
                  .join(Booking, Booking.slot_id == Slot.id)
                  .filter(live_slot, Booking.status != 'Cancelled')
                  .group_by(Slot.examiner_id).all())
    pending = dict(db.session.query(Slot.examiner_id, func.count(Booking.id))
                   .join(Booking, Booking.slot_id == Slot.id)
                   .filter(live_slot, Booking.status == 'Booked', Slot.date <= today)
                   .group_by(Slot.examiner_id).all())
    evaluated = dict(db.session.query(Evaluation.examiner_id, func.count(Evaluation.id))
                     .group_by(Evaluation.examiner_id).all())

    query = User.query.filter_by(role='examiner')
    if examiner_ids is not None:
        query = query.filter(User.id.in_(examiner_ids))
    return [{'id': u.id, 'name': u.name, 'slots': slots.get(u.id, 0),
             'booked': booked.get(u.id, 0), 'evaluated': evaluated.get(u.id, 0),
             'pending': pending.get(u.id, 0)}
            for u in query.order_by(User.name).all()]
