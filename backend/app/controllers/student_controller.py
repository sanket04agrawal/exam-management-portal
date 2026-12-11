"""HTTP layer for /api/student. Every route is protected by require_role('student')."""
from flask import request, send_from_directory

from app.middleware.auth import current_user
from app.services import (booking_service, catalog_service, course_service, dashboard_service,
                          evaluation_service, job_service)
from app.utils.responses import accepted, created, listing, ok
from app.utils.validators import int_field, json_body


def dashboard():
    return ok(**dashboard_service.student_dashboard(current_user()))


def list_courses():
    rows = course_service.active_courses()
    return listing('courses', [{'id': c.id, 'code': c.code, 'name': c.name} for c in rows])


def list_exams():
    exams = catalog_service.search_exams(
        current_user(), request.args.get('q', ''), request.args.get('exam_type', ''),
        request.args.get('status', ''), request.args.get('course_id', type=int))
    return listing('exams', exams)


def exam_detail(exam_id):
    return ok(**catalog_service.exam_for_student(current_user(), exam_id))


def book_slot():
    slot_id = int_field(json_body(), 'slot_id', 'Slot', 1)
    booking = booking_service.book_slot(current_user(), slot_id)
    return created(message=f'Booked {booking.exam.name} on {booking.slot.label}.',
                   booking=booking.to_dict())


def list_bookings():
    rows, pagination = booking_service.student_history(current_user(),
                                                       request.args.get('status', '').strip())
    return listing('bookings', rows, pagination)


def cancel_booking(booking_id):
    booking = booking_service.cancel_booking(current_user(), booking_id)
    return ok(message='Booking cancelled. You can book another slot while booking is open.',
              booking=booking.to_dict())


def results():
    rows = evaluation_service.published_results(current_user())
    return listing('results', [evaluation_service.result_row(e) for e in rows])


def scorecard(booking_id):
    return ok(**evaluation_service.scorecard(current_user(), booking_id))


def start_export():
    task_id = job_service.start_export(current_user())
    return accepted(message='Export started. We will alert you when it is ready.',
                    task_id=task_id)


def export_status(task_id):
    return ok(**job_service.export_status(current_user(), task_id))


def download_export(task_id):
    folder, filename = job_service.export_file(current_user(), task_id)
    return send_from_directory(folder, filename, as_attachment=True, mimetype='text/csv')
