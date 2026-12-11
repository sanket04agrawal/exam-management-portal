"""HTTP layer for /api/admin: read the request, call a service, return JSON.
Every route here is protected by require_role('admin') (see app/routes/admin_routes.py)."""
from datetime import date

from flask import request

from app.middleware.auth import current_user
from app.schemas import (course_input, exam_input, examiner_input, reschedule_input,
                         rubric_input)
from app.services import (booking_service, course_service, dashboard_service, exam_service,
                          job_service, people_service, report_service, search_service,
                          slot_service)
from app.utils.errors import ApiError
from app.utils.responses import accepted, created, listing, ok
from app.utils.validators import bool_field, date_field, id_list_field, int_field, json_body


def arg(name):
    return request.args.get(name, '').strip()


def arg_int(name):
    return request.args.get(name, type=int)


# --------------------------------------------------------------------------- dashboard

def dashboard():
    return ok(**dashboard_service.admin_dashboard())


# --------------------------------------------------------------------------- courses

def list_courses():
    rows, pagination = course_service.list_courses(arg('q'), arg('status'))
    return listing('courses', [c.to_dict() for c in rows], pagination)


def create_course():
    course = course_service.create_course(course_input(json_body()))
    return created(message='Course created.', course=course.to_dict())


def update_course(course_id):
    course = course_service.update_course(course_id, course_input(json_body()))
    return ok(message='Course updated.', course=course.to_dict())


def delete_course(course_id):
    course_service.delete_course(course_id)
    return ok(message='Course deleted.')


# --------------------------------------------------------------------------- examinations

def list_exams():
    rows, pagination = exam_service.list_exams(arg('q'), arg('status'), arg('exam_type'),
                                               arg_int('course_id'))
    return listing('exams', rows, pagination)


def create_exam():
    exam = exam_service.create_exam(exam_input(json_body()))
    return created(message='Examination created as Draft. Add rubrics and examiners next.',
                   exam=exam.to_dict())


def exam_detail(exam_id):
    return ok(**exam_service.exam_detail(exam_id))


def update_exam(exam_id):
    exam = exam_service.update_exam(exam_id, exam_input(json_body()))
    return ok(message='Examination updated.', exam=exam.to_dict())


def delete_exam(exam_id):
    exam_service.delete_exam(exam_id)
    return ok(message='Examination deleted.')


def change_exam_status(exam_id):
    exam, warning = exam_service.change_status(exam_id, json_body().get('action'))
    return ok(message=f'Examination is now "{exam.status}".', warning=warning,
              exam=exam.to_dict())


def assign_examiners(exam_id):
    ids = id_list_field(json_body(), 'examiner_ids', 'examiner_ids')
    exam = exam_service.assign_examiners(exam_id, ids)
    return ok(message='Examiners updated.', exam=exam.to_dict())


def publish_results(exam_id):
    message, count = exam_service.publish_results(exam_id)
    return ok(message=message, published=count)


# --------------------------------------------------------------------------- rubrics

def create_rubric(exam_id):
    rubric = exam_service.create_rubric(exam_id, rubric_input(json_body()))
    return created(message='Criterion added.', rubric=rubric.to_dict())


def update_rubric(rubric_id):
    rubric = exam_service.update_rubric(rubric_id, rubric_input(json_body()))
    return ok(message='Criterion updated.', rubric=rubric.to_dict())


def delete_rubric(rubric_id):
    exam_service.delete_rubric(rubric_id)
    return ok(message='Criterion removed.')


# --------------------------------------------------------------------------- examiners

def list_examiners():
    rows, pagination = people_service.list_examiners(arg('q'))
    return listing('examiners', rows, pagination)


def create_examiner():
    user = people_service.create_examiner(examiner_input(json_body(), creating=True))
    return created(message=f'Examiner {user.name} added. They can now log in.',
                   examiner=user.to_dict())


def update_examiner(user_id):
    user, warning = people_service.update_examiner(user_id,
                                                   examiner_input(json_body(), creating=False))
    return ok(message='Examiner updated.', warning=warning, examiner=user.to_dict())


# --------------------------------------------------------------------------- students

def list_students():
    rows, pagination = people_service.list_students(arg('q'), arg('status'))
    return listing('students', rows, pagination)


def student_detail(user_id):
    user, bookings = people_service.student_detail(user_id)
    return ok(student=user.to_dict(), bookings=bookings)


def set_student_status(user_id):
    is_active = bool_field(json_body(), 'is_active', 'is_active')
    user = people_service.set_student_status(user_id, is_active)
    state = 'activated' if user.is_active else 'deactivated'
    return ok(message=f'{user.name} {state}.', student=user.to_dict())


# --------------------------------------------------------------------------- slots

def list_slots():
    on_date = date_field(request.args, 'date', 'Date') if arg('date') else None
    rows, pagination = slot_service.list_slots(arg_int('exam_id'), arg_int('examiner_id'),
                                               arg('status'), on_date)
    return listing('slots', rows, pagination)


def reschedule_slot(slot_id):
    slot, notified = slot_service.reschedule_slot(current_user(), slot_id,
                                                  reschedule_input(json_body()))
    return ok(message=f'Slot rescheduled. {notified} student(s) notified.', slot=slot.to_dict())


def change_slot_examiner(slot_id):
    examiner_id = int_field(json_body(), 'examiner_id', 'Examiner', 1)
    slot = slot_service.change_slot_examiner(current_user(), slot_id, examiner_id)
    return ok(message=f'Slot reassigned to {slot.examiner.name}.', slot=slot.to_dict())


def cancel_slot(slot_id):
    slot = slot_service.cancel_slot(slot_id)
    return ok(message='Slot cancelled.', slot=slot.to_dict())


# --------------------------------------------------------------------------- bookings

def list_bookings():
    rows, pagination = booking_service.admin_bookings(arg('q'), arg_int('exam_id'),
                                                      arg_int('examiner_id'), arg('status'))
    return listing('bookings', rows, pagination)


def booking_detail(booking_id):
    return ok(booking=booking_service.admin_booking_detail(booking_id))


def reschedule_booking(booking_id):
    slot_id = int_field(json_body(), 'slot_id', 'Slot', 1)
    booking = booking_service.reschedule_booking(current_user(), booking_id, slot_id)
    return ok(message='Booking rescheduled.', booking=booking.to_dict())


# --------------------------------------------------------------------------- search, reports, jobs

def search():
    return ok(**search_service.search(arg('q')))


def reports():
    today = date.today()
    year = request.args.get('year', today.year, type=int)
    month = request.args.get('month', today.month, type=int)
    if not 1 <= month <= 12:
        raise ApiError('Month must be between 1 and 12.')
    if not 2000 <= year <= 2100:
        raise ApiError('Year must be between 2000 and 2100.')
    return ok(exams=report_service.exam_statistics(),
              examiners=report_service.examiner_workload(),
              monthly=report_service.monthly_stats(year, month))


def run_job(name):
    task_id = job_service.start_job(name)
    return accepted(message='Job started.', task_id=task_id)


def job_status(task_id):
    return ok(**job_service.job_status(task_id))
