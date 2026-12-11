"""Dashboard data for each role."""
from datetime import date, timedelta

from sqlalchemy import func

from app.extensions import db
from app.models import EXAM_STATUSES, Booking, Course, Evaluation, Examination, Slot, User
from app.services import booking_service, cache_service, evaluation_service
from app.services.catalog_service import with_my_booking
from app.services.report_service import examiner_workload


def admin_dashboard():
    today = date.today()
    counts = {
        'courses': Course.query.count(),
        'exams': Examination.query.count(),
        'students': User.query.filter_by(role='student').count(),
        'examiners': User.query.filter_by(role='examiner').count(),
        'slots': Slot.query.filter(Slot.status != 'Cancelled').count(),
        'bookings': Booking.query.filter(Booking.status != 'Cancelled').count(),
        'pending_evaluations': (Booking.query.join(Slot)
                                .filter(Booking.status == 'Booked', Slot.date <= today).count()),
        'published_results': Evaluation.query.filter_by(status='Published').count(),
    }

    status_counts = dict(db.session.query(Examination.status, func.count(Examination.id))
                         .group_by(Examination.status).all())

    popular = (db.session.query(Examination.name, func.count(Booking.id))
               .join(Booking, Booking.exam_id == Examination.id)
               .filter(Booking.status != 'Cancelled')
               .group_by(Examination.id).order_by(func.count(Booking.id).desc())
               .limit(6).all())

    # Bookings made on each of the last 14 days (0 for days without bookings)
    first_day = today - timedelta(days=13)
    per_day = dict(db.session.query(func.date(Booking.booked_at), func.count(Booking.id))
                   .filter(func.date(Booking.booked_at) >= first_day.isoformat())
                   .group_by(func.date(Booking.booked_at)).all())
    days = [first_day + timedelta(days=i) for i in range(14)]

    recent = (Booking.query.options(*Booking.eager())
              .order_by(Booking.booked_at.desc(), Booking.id.desc()).limit(6).all())

    return {
        'counts': counts,
        'exam_status': {status: status_counts.get(status, 0) for status in EXAM_STATUSES},
        'popular_exams': {'labels': [name for name, _ in popular],
                          'values': [count for _, count in popular]},
        'booking_trend': {'labels': [d.strftime('%d %b') for d in days],
                          'values': [per_day.get(d.isoformat(), 0) for d in days]},
        'examiner_workload': examiner_workload(),
        'recent_bookings': [b.to_dict() for b in recent],
    }


def exam_summary(exam, examiner):
    """The exam plus this examiner's own numbers for it."""
    data = exam.to_dict()
    my_slots = [s for s in exam.slots if s.examiner_id == examiner.id and s.status != 'Cancelled']
    bookings = [b for s in my_slots for b in s.active_bookings]
    data['my_slots'] = len(my_slots)
    data['my_booked'] = len(bookings)
    data['my_pending'] = len([b for b in bookings
                              if b.status == 'Booked' and b.slot.date <= date.today()])
    return data


def examiner_dashboard(examiner):
    today = date.today()
    exams = [exam_summary(e, examiner) for e in examiner.assigned_exams if e.status != 'Draft']
    slots = (Slot.query.options(*Slot.eager())
             .filter(Slot.examiner_id == examiner.id, Slot.status != 'Cancelled').all())
    booked = booking_service.examiner_bookings_query(examiner).options(*Booking.eager()).all()
    pending = [b for b in booked if b.status == 'Booked' and b.slot.date <= today]
    upcoming = sorted([s for s in slots if s.date >= today and s.status != 'Completed'],
                      key=lambda s: (s.date, s.start_time))[:6]
    return {
        'counts': {'assigned_exams': len(exams), 'slots': len(slots),
                   'booked_students': len(booked), 'pending_evaluations': len(pending)},
        'exams': exams,
        'upcoming_slots': [s.to_dict() for s in upcoming],
        'pending': [b.to_dict() for b in sorted(pending, key=lambda b: b.slot.date)[:10]],
    }


def student_dashboard(student):
    today = date.today()
    mine = booking_service.active_bookings_by_exam(student)
    exams = cache_service.visible_exams()  # cached in Redis
    open_exams = [with_my_booking(e, mine) for e in exams if e['booking_open']]

    available_slots = []
    for exam in open_exams:
        if exam['my_booking']:
            continue
        for slot in cache_service.exam_schedule(exam['id']):  # cached in Redis
            if slot['status'] == 'Available' and slot['date'] >= today.isoformat():
                available_slots.append(slot)

    upcoming = sorted([b for b in mine.values() if b.status == 'Booked' and b.slot.date >= today],
                      key=lambda b: (b.slot.date, b.slot.start_time))
    results = evaluation_service.published_results(student)
    not_booked = [e for e in open_exams if not e['my_booking']]
    return {
        'counts': {'open_exams': len(not_booked), 'upcoming': len(upcoming),
                   'bookings': len(mine), 'results': len(results)},
        'available_exams': not_booked,
        'available_slots': sorted(available_slots,
                                  key=lambda s: (s['date'], s['start_time']))[:8],
        'upcoming': [b.to_dict() for b in upcoming],
        'results': [evaluation_service.result_row(e) for e in results[:5]],
    }
