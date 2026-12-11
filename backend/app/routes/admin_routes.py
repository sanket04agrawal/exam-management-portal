"""/api/admin - only the admin may call these (require_role guard)."""
from app.controllers import admin_controller as c
from app.middleware.auth import require_role
from app.routes import make_blueprint, route

PAGED = ['page', 'per_page']

ROUTES = [
    route('GET', '/dashboard', c.dashboard, 'Counts and chart data for the admin dashboard'),

    route('GET', '/courses', c.list_courses, 'List / search courses',
          query=['q', 'status', 'sort (code|name|created_at)'] + PAGED),
    route('POST', '/courses', c.create_course, 'Create a course', body='CourseInput'),
    route('PUT', '/courses/<int:course_id>', c.update_course, 'Update a course',
          body='CourseInput'),
    route('DELETE', '/courses/<int:course_id>', c.delete_course,
          'Delete a course without examinations'),

    route('GET', '/exams', c.list_exams, 'List / search / filter examinations',
          query=['q', 'status', 'exam_type', 'course_id',
                 'sort (id|name|booking_start|status)'] + PAGED),
    route('POST', '/exams', c.create_exam, 'Create an examination (starts as Draft)',
          body='ExamInput'),
    route('GET', '/exams/<int:exam_id>', c.exam_detail,
          'Examination with rubric, slots, bookings and allowed status actions'),
    route('PUT', '/exams/<int:exam_id>', c.update_exam, 'Update an examination and its timeline',
          body='ExamInput'),
    route('DELETE', '/exams/<int:exam_id>', c.delete_exam, 'Delete an examination without bookings'),
    route('POST', '/exams/<int:exam_id>/status', c.change_exam_status,
          'Open/close slot creation, open/close booking, mark completed', body='StatusAction'),
    route('PUT', '/exams/<int:exam_id>/examiners', c.assign_examiners,
          'Replace the examiners assigned to an examination', body='ExaminerIds'),
    route('POST', '/exams/<int:exam_id>/publish', c.publish_results,
          'Publish submitted evaluations (students are emailed)'),
    route('POST', '/exams/<int:exam_id>/rubrics', c.create_rubric, 'Add a rubric criterion',
          body='RubricInput'),
    route('PUT', '/rubrics/<int:rubric_id>', c.update_rubric, 'Update a rubric criterion',
          body='RubricInput'),
    route('DELETE', '/rubrics/<int:rubric_id>', c.delete_rubric, 'Remove a rubric criterion'),

    route('GET', '/examiners', c.list_examiners, 'List / search examiners with workload',
          query=['q'] + PAGED),
    route('POST', '/examiners', c.create_examiner, 'Add an examiner (they can then log in)',
          body='ExaminerInput'),
    route('PUT', '/examiners/<int:user_id>', c.update_examiner,
          'Edit, activate or deactivate an examiner', body='ExaminerInput'),

    route('GET', '/students', c.list_students, 'List / search students',
          query=['q', 'status (Active|Inactive)', 'sort (name|created_at|roll_number)'] + PAGED),
    route('GET', '/students/<int:user_id>', c.student_detail,
          'A student with complete examination history'),
    route('PUT', '/students/<int:user_id>/status', c.set_student_status,
          'Activate / deactivate a student', body='ActiveFlag'),

    route('GET', '/slots', c.list_slots, 'All examiner slots',
          query=['exam_id', 'examiner_id', 'status', 'date', 'sort (date|created_at)'] + PAGED),
    route('PUT', '/slots/<int:slot_id>/reschedule', c.reschedule_slot,
          'Move a slot to a new date/time (booked students are emailed)',
          body='RescheduleSlotInput'),
    route('PUT', '/slots/<int:slot_id>/examiner', c.change_slot_examiner,
          "Change a slot's examiner", body='ExaminerChange'),
    route('POST', '/slots/<int:slot_id>/cancel', c.cancel_slot, 'Cancel a slot without bookings'),

    route('GET', '/bookings', c.list_bookings, 'All bookings (search / filter / sort)',
          query=['q', 'exam_id', 'examiner_id', 'status',
                 'sort (booked_at|slot_date|student)'] + PAGED),
    route('GET', '/bookings/<int:booking_id>', c.booking_detail,
          'One booking with history, evaluation and slots it can move to'),
    route('PUT', '/bookings/<int:booking_id>/reschedule', c.reschedule_booking,
          'Move a booking to another slot (also reassigns the examiner)', body='SlotChoice'),

    route('GET', '/search', c.search, 'Search students, examiners, examinations and bookings',
          query=['q']),
    route('GET', '/reports', c.reports, 'Examination statistics, examiner workload, monthly summary',
          query=['year', 'month']),
    route('POST', '/jobs/<name>', c.run_job,
          'Run a scheduled job now: "reminders" or "monthly-report"'),
    route('GET', '/jobs/status/<task_id>', c.job_status, 'Status of a background job'),
]

admin_bp = make_blueprint('admin', '/api/admin', ROUTES, guard=require_role('admin'),
                          tag='Admin')
