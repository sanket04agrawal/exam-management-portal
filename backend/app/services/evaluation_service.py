"""Evaluation with rubrics (examiners) and published results (students)."""
from datetime import date, datetime

from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Booking, Evaluation, Examination, RubricScore
from app.services import cache_service
from app.services.booking_service import examiner_booking, log_booking, student_booking
from app.utils.errors import ApiError
from app.utils.pagination import paginate
from app.utils.validators import float_field, text_field


# --------------------------------------------------------------------------- examiner

def evaluation_page(examiner, booking_id):
    booking = examiner_booking(examiner, booking_id)
    evaluation = booking.evaluation
    can_evaluate = (booking.status in ('Booked', 'Completed')
                    and booking.slot.date <= date.today()
                    and not (evaluation and evaluation.status == 'Published'))
    return {'booking': booking.to_dict(with_logs=True),
            'rubrics': [r.to_dict() for r in booking.exam.rubrics],
            'evaluation': evaluation.to_dict() if evaluation else None,
            'can_evaluate': can_evaluate}


def evaluate(examiner, booking_id, data):
    """Submit (or correct, until published) marks for each rubric criterion and remarks.
    data = {"scores": {"<rubric_id>": marks, ...}, "remarks": "..."}"""
    booking = examiner_booking(examiner, booking_id)
    exam = booking.exam
    if booking.status not in ('Booked', 'Completed'):
        raise ApiError(f'A {booking.status.lower()} booking cannot be evaluated.', 409)
    if booking.slot.date > date.today():
        raise ApiError('You can evaluate only on or after the examination date.')
    if booking.evaluation and booking.evaluation.status == 'Published':
        raise ApiError('The result is already published and cannot be changed.', 409)
    if not exam.rubrics:
        raise ApiError('This examination has no rubric yet.', 409)

    scores = data.get('scores') if isinstance(data.get('scores'), dict) else {}
    marks = {rubric.id: float_field(scores, str(rubric.id), rubric.criterion, 0, rubric.max_marks)
             for rubric in exam.rubrics}
    remarks = text_field(data, 'remarks', 'Remarks', max_len=1000)

    updating = booking.evaluation is not None
    evaluation = booking.evaluation or Evaluation(booking=booking, student_id=booking.student_id)
    evaluation.examiner_id = examiner.id
    evaluation.scores = [RubricScore(rubric_id=rid, marks=m) for rid, m in marks.items()]
    evaluation.total_marks = exam.calculate_total(marks)
    evaluation.remarks = remarks
    evaluation.evaluated_at = datetime.now()
    evaluation.status = 'Submitted'
    db.session.add(evaluation)

    booking.status = 'Completed'
    log_booking(booking, examiner, 'Evaluation updated' if updating else 'Evaluated',
                f'Total {evaluation.total_marks:g} / {exam.max_marks}')
    db.session.commit()
    cache_service.clear_exam_cache(exam.id)
    return evaluation


def mark_absent(examiner, booking_id):
    booking = examiner_booking(examiner, booking_id)
    if booking.status != 'Booked':
        raise ApiError(f'Only booked students can be marked absent (this one is '
                       f'{booking.status}).', 409)
    if booking.slot.date > date.today():
        raise ApiError('A student can be marked absent only on or after the examination date.')
    booking.status = 'Absent'
    log_booking(booking, examiner, 'Marked absent', booking.slot.label)
    db.session.commit()
    cache_service.clear_exam_cache(booking.exam_id)
    return booking


def examiner_evaluations(examiner):
    query = (Evaluation.query.filter_by(examiner_id=examiner.id)
             .options(joinedload(Evaluation.student),
                      joinedload(Evaluation.booking).joinedload(Booking.exam)
                      .joinedload(Examination.course))
             .order_by(Evaluation.evaluated_at.desc()))
    evaluations, pagination = paginate(query)
    rows = []
    for e in evaluations:
        row = e.to_dict()
        row['student_name'] = e.student.name
        row['exam_name'] = e.booking.exam.name
        row['course_code'] = e.booking.exam.course.code
        rows.append(row)
    return rows, pagination


# --------------------------------------------------------------------------- student

def published_results(student):
    return (Evaluation.query.join(Booking)
            .options(joinedload(Evaluation.booking).joinedload(Booking.exam)
                     .joinedload(Examination.course))
            .filter(Evaluation.student_id == student.id, Evaluation.status == 'Published')
            .order_by(Evaluation.evaluated_at.desc()).all())


def result_row(evaluation):
    booking = evaluation.booking
    row = evaluation.to_dict()
    row.update({'exam_name': booking.exam.name, 'exam_type': booking.exam.exam_type,
                'course_code': booking.exam.course.code,
                'course_name': booking.exam.course.name, 'slot_label': booking.slot.label,
                'percentage': round(evaluation.total_marks / booking.exam.max_marks * 100, 1)})
    return row


def scorecard(student, booking_id):
    booking = student_booking(student, booking_id)
    if not booking.result_is_published():
        raise ApiError('The result for this examination is not published yet.', 404)
    return {'result': result_row(booking.evaluation), 'student': student.to_dict(),
            'booking': booking.to_dict()}
