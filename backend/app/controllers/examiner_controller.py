"""HTTP layer for /api/examiner. Every route is protected by require_role('examiner')."""
from flask import request

from app.middleware.auth import current_user
from app.schemas import slot_input
from app.services import booking_service, dashboard_service, evaluation_service, slot_service
from app.utils.responses import created, listing, ok
from app.utils.validators import json_body


def dashboard():
    return ok(**dashboard_service.examiner_dashboard(current_user()))


def list_exams():
    examiner = current_user()
    exams = sorted(examiner.assigned_exams, key=lambda e: e.booking_start, reverse=True)
    return listing('exams', [dashboard_service.exam_summary(e, examiner) for e in exams])


def exam_detail(exam_id):
    examiner = current_user()
    exam = slot_service.examiner_exam(examiner, exam_id)
    return ok(exam=dashboard_service.exam_summary(exam, examiner),
              rubrics=[r.to_dict() for r in exam.rubrics],
              slots=slot_service.examiner_exam_slots(examiner, exam),
              can_create_slots=exam.slot_creation_is_open())


def create_slot(exam_id):
    slot = slot_service.create_slot(current_user(), exam_id, slot_input(json_body()))
    return created(message='Slot created.', slot=slot.to_dict())


def update_slot(slot_id):
    slot = slot_service.update_slot(current_user(), slot_id, slot_input(json_body()))
    return ok(message='Slot updated.', slot=slot.to_dict())


def delete_slot(slot_id):
    slot_service.delete_slot(current_user(), slot_id)
    return ok(message='Slot removed.')


def complete_slot(slot_id):
    slot = slot_service.complete_slot(current_user(), slot_id)
    return ok(message='Slot marked as completed.', slot=slot.to_dict())


def list_bookings():
    rows, pagination = booking_service.examiner_bookings(
        current_user(), request.args.get('q', '').strip(),
        request.args.get('exam_id', type=int), request.args.get('status', '').strip())
    return listing('bookings', rows, pagination)


def booking_detail(booking_id):
    return ok(**evaluation_service.evaluation_page(current_user(), booking_id))


def evaluate(booking_id):
    evaluation = evaluation_service.evaluate(current_user(), booking_id, json_body())
    max_marks = evaluation.booking.exam.max_marks
    return ok(message=f'Evaluation saved: {evaluation.total_marks:g} / {max_marks}. '
                      f'Students see it after the admin publishes results.',
              evaluation=evaluation.to_dict())


def mark_absent(booking_id):
    booking = evaluation_service.mark_absent(current_user(), booking_id)
    return ok(message=f'{booking.student.name} marked absent.', booking=booking.to_dict())


def list_evaluations():
    rows, pagination = evaluation_service.examiner_evaluations(current_user())
    return listing('evaluations', rows, pagination)
