"""What students can browse: examinations (from the Redis cache) with their own booking."""
from datetime import date

from app.services import booking_service, cache_service
from app.utils.errors import not_found


def with_my_booking(exam, mine):
    exam = dict(exam)  # copy, because the cached dict is shared by every student
    booking = mine.get(exam['id'])
    exam['my_booking'] = ({'id': booking.id, 'status': booking.status,
                           'slot_label': booking.slot.label} if booking else None)
    return exam


def search_exams(student, q='', exam_type='', status='', course_id=None):
    """Search and filter examinations (the list itself comes from the Redis cache)."""
    q = (q or '').strip().lower()
    mine = booking_service.active_bookings_by_exam(student)
    results = []
    for exam in cache_service.visible_exams():
        text = f"{exam['name']} {exam['course_code']} {exam['course_name']}".lower()
        if q and q not in text:
            continue
        if exam_type and exam['exam_type'] != exam_type:
            continue
        if status and exam['status'] != status:
            continue
        if course_id and exam['course_id'] != course_id:
            continue
        results.append(with_my_booking(exam, mine))
    return results


def exam_for_student(student, exam_id):
    exam = cache_service.exam_details(exam_id)  # cached
    if exam is None or exam['status'] == 'Draft' or exam.get('course_status') != 'Active':
        raise not_found('Examination')
    mine = booking_service.active_bookings_by_exam(student)
    return {'exam': with_my_booking(exam, mine),
            'rubrics': cache_service.exam_rubrics(exam_id),     # cached
            'slots': cache_service.exam_schedule(exam_id),      # cached
            'today': date.today().isoformat()}
