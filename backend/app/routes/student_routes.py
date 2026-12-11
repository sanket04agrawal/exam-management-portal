"""/api/student - only students may call these (require_role guard)."""
from app.controllers import student_controller as c
from app.middleware.auth import require_role
from app.routes import make_blueprint, route

ROUTES = [
    route('GET', '/dashboard', c.dashboard,
          'Available exams and slots, upcoming exams, published results'),
    route('GET', '/courses', c.list_courses, 'Active courses (for the filter)'),
    route('GET', '/exams', c.list_exams, 'Search and filter examinations (Redis cached)',
          query=['q', 'exam_type', 'status', 'course_id']),
    route('GET', '/exams/<int:exam_id>', c.exam_detail,
          'Examination details with schedule and rubric (Redis cached)'),
    route('POST', '/bookings', c.book_slot, 'Book a slot', body='SlotChoice'),
    route('GET', '/bookings', c.list_bookings, 'My complete booking history',
          query=['status', 'page', 'per_page']),
    route('POST', '/bookings/<int:booking_id>/cancel', c.cancel_booking,
          'Cancel a booking (before the booking deadline)'),
    route('GET', '/results', c.results, 'My published results'),
    route('GET', '/results/<int:booking_id>', c.scorecard, 'Scorecard of one published result'),
    route('POST', '/exports', c.start_export, 'Start the CSV export of my history (Celery job)'),
    route('GET', '/exports/<task_id>', c.export_status, 'Status of my CSV export'),
    route('GET', '/exports/<task_id>/download', c.download_export, 'Download my CSV export'),
]

student_bp = make_blueprint('student', '/api/student', ROUTES, guard=require_role('student'),
                            tag='Student')
