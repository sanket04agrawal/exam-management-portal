"""/api/examiner - only examiners may call these (require_role guard)."""
from app.controllers import examiner_controller as c
from app.middleware.auth import require_role
from app.routes import make_blueprint, route

ROUTES = [
    route('GET', '/dashboard', c.dashboard,
          'Assigned exams, slots, booked students and pending evaluations'),
    route('GET', '/exams', c.list_exams, 'Examinations assigned to me'),
    route('GET', '/exams/<int:exam_id>', c.exam_detail, 'One assigned examination with my slots'),
    route('POST', '/exams/<int:exam_id>/slots', c.create_slot,
          'Create a slot (only during slot creation)', body='SlotInput'),
    route('PUT', '/slots/<int:slot_id>', c.update_slot, 'Update my slot (before anyone books)',
          body='SlotInput'),
    route('DELETE', '/slots/<int:slot_id>', c.delete_slot, 'Remove my slot (before anyone books)'),
    route('POST', '/slots/<int:slot_id>/complete', c.complete_slot,
          "Mark a slot's examination as completed"),
    route('GET', '/bookings', c.list_bookings, 'Students booked into my slots',
          query=['q', 'exam_id', 'status', 'page', 'per_page']),
    route('GET', '/bookings/<int:booking_id>', c.booking_detail,
          'One booked student with the rubric and evaluation'),
    route('POST', '/bookings/<int:booking_id>/evaluation', c.evaluate,
          'Submit or correct marks and remarks', body='EvaluationInput'),
    route('POST', '/bookings/<int:booking_id>/absent', c.mark_absent, 'Mark a student absent'),
    route('GET', '/evaluations', c.list_evaluations, 'Evaluations I have submitted',
          query=['page', 'per_page']),
]

examiner_bp = make_blueprint('examiner', '/api/examiner', ROUTES,
                             guard=require_role('examiner'), tag='Examiner')
