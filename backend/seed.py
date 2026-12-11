"""Reset the database and fill it with demo data.

Run with (inside backend/):  python seed.py
WARNING: this deletes everything currently in the database.
All dates are relative to today, so the demo works on any day.
The automated tests call seed_demo_data() to get the same data.
"""
from datetime import date, datetime, time, timedelta

from app.extensions import db
from app.models import (Booking, BookingLog, Course, Evaluation, Examination, ExaminerProfile,
                        Rubric, RubricScore, Slot, StudentProfile, User)
from app.services.auth_service import create_admin_if_missing
from app.services.cache_service import clear_everything


def day(offset):
    return date.today() + timedelta(days=offset)


def at(offset, hour=11):
    return datetime.combine(day(offset), time(hour, 0))


def make_examiner(name, email, department, designation, active=True):
    user = User(name=name, email=email, role='examiner', phone='9800000000', is_active=active)
    user.set_password('examiner123')
    user.examiner_profile = ExaminerProfile(department=department, designation=designation)
    db.session.add(user)
    return user


def make_student(name, email, roll_number, program='BS Data Science'):
    user = User(name=name, email=email, role='student', phone='9900000000')
    user.set_password('student123')
    user.student_profile = StudentProfile(roll_number=roll_number, program=program)
    db.session.add(user)
    return user


def make_exam(course, name, exam_type, duration, max_marks, windows, status, rubrics,
              examiners=(), published=False, description='', instructions=''):
    sc_start, sc_end, b_start, b_end = windows
    exam = Examination(course=course, name=name, exam_type=exam_type, description=description,
                       instructions=instructions, duration_minutes=duration, max_marks=max_marks,
                       slot_creation_start=day(sc_start), slot_creation_end=day(sc_end),
                       booking_start=day(b_start), booking_end=day(b_end), status=status,
                       results_published=published,
                       results_published_at=at(-1) if published else None)
    for criterion, marks, weightage, desc in rubrics:
        exam.rubrics.append(Rubric(criterion=criterion, max_marks=marks, weightage=weightage,
                                   description=desc))
    exam.examiners.extend(examiners)
    db.session.add(exam)
    db.session.flush()  # give rubrics their ids (needed to calculate totals)
    return exam


def make_slot(exam, examiner, offset, start_hour, end_hour, capacity, venue=None, link=None):
    slot = Slot(exam=exam, examiner=examiner, date=day(offset), start_time=time(start_hour, 0),
                end_time=time(end_hour, 0), capacity=capacity, available_seats=capacity,
                venue=venue, meeting_link=link, created_at=at(offset - 10))
    db.session.add(slot)
    return slot


def book(student, slot, booked_offset):
    booking = Booking(student=student, slot=slot, exam_id=slot.exam.id, booked_at=at(booked_offset))
    slot.available_seats -= 1
    slot.refresh_status()
    db.session.add(booking)
    db.session.add(BookingLog(booking=booking, actor=student, action='Booked',
                              details=slot.label, created_at=booking.booked_at))
    return booking


def cancel(booking, offset):
    booking.status = 'Cancelled'
    booking.cancelled_at = at(offset, 15)
    booking.slot.available_seats += 1
    booking.slot.refresh_status()
    db.session.add(BookingLog(booking=booking, actor=booking.student, action='Cancelled',
                              details='Cancelled by student', created_at=booking.cancelled_at))


def evaluate(booking, marks_list, remarks, published=False):
    slot = booking.slot
    exam = slot.exam
    marks = {rubric.id: m for rubric, m in zip(exam.rubrics, marks_list)}
    evaluation = Evaluation(booking=booking, student_id=booking.student.id,
                            examiner_id=slot.examiner.id, remarks=remarks,
                            total_marks=exam.calculate_total(marks),
                            evaluated_at=datetime.combine(slot.date, time(18, 0)),
                            status='Published' if published else 'Submitted')
    for rubric, m in zip(exam.rubrics, marks_list):
        evaluation.scores.append(RubricScore(rubric=rubric, marks=m))
    db.session.add(evaluation)
    booking.status = 'Completed'
    db.session.add(BookingLog(booking=booking, actor=slot.examiner, action='Evaluated',
                              details=f'Total {evaluation.total_marks:g} / {exam.max_marks}',
                              created_at=evaluation.evaluated_at))


VIVA_RUBRIC = [
    ('Concept clarity', 10, 40, 'Understanding of the concepts behind the project'),
    ('Implementation', 10, 40, 'Working features, code structure and database design'),
    ('Communication', 5, 20, 'Explains decisions clearly and answers questions'),
]
PRACTICAL_RUBRIC = [
    ('Correctness', 20, 60, 'Queries and programs produce the right output'),
    ('Code quality', 10, 25, 'Readable, well-structured solutions'),
    ('Viva questions', 5, 15, 'Short questions on the solution'),
]
ASSESSMENT_RUBRIC = [
    ('Problem solving', 10, 70, 'Correct method and final answers'),
    ('Presentation', 5, 30, 'Clear, well-organised working'),
]


def seed_demo_data(app):
    """Drop every table, recreate them and add the demo data (call inside an app context)."""
    db.drop_all()
    db.create_all()
    create_admin_if_missing(app)

    # Courses
    mad2 = Course(code='CS2006', name='Modern Application Development II', credits=4,
                  description='Web apps with Flask APIs, VueJS, Redis and Celery.')
    dbms = Course(code='CS2001', name='Database Management Systems', credits=4,
                  description='Relational model, SQL, normalisation and transactions.')
    maths = Course(code='MA1001', name='Mathematics for Data Science', credits=4,
                   description='Sets, functions, graphs and basic calculus.')
    english = Course(code='HS1002', name='English II', credits=2, status='Inactive',
                     description='Spoken and written English.')
    db.session.add_all([mad2, dbms, maths, english])

    # Examiners (Arjun is deactivated, so he cannot log in)
    ananya = make_examiner('Dr. Ananya Rao', 'ananya@emp.com', 'Computer Science',
                           'Associate Professor')
    rahul = make_examiner('Prof. Rahul Mehta', 'rahul@emp.com', 'Computer Science', 'Professor')
    kavita = make_examiner('Dr. Kavita Iyer', 'kavita@emp.com', 'Mathematics',
                           'Assistant Professor')
    make_examiner('Arjun Nair', 'arjun@emp.com', 'Computer Science', 'Teaching Fellow',
                  active=False)

    # Students
    priya = make_student('Priya Sharma', 'priya@student.com', '21F1000001')
    aman = make_student('Aman Verma', 'aman@student.com', '21F1000002')
    neha = make_student('Neha Gupta', 'neha@student.com', '21F1000003')
    rohan = make_student('Rohan Das', 'rohan@student.com', '21F1000004')
    sara = make_student('Sara Khan', 'sara@student.com', '21F1000005')
    make_student('Vikram Singh', 'vikram@student.com', '21F1000006', 'BS Electronic Systems')

    # 1. An older completed assessment (gives the monthly report some history)
    quiz1 = make_exam(maths, 'Quiz 1 Assessment', 'Assessment', 30, 40, (-50, -46, -45, -40),
                      'Completed', ASSESSMENT_RUBRIC, [kavita], published=True,
                      instructions='Bring a calculator. No phones allowed.')
    hall = make_slot(quiz1, kavita, -38, 10, 11, 10, 'Exam Hall A')
    for student, marks, note in [(priya, [9, 4], 'Accurate and neat.'),
                                 (aman, [6, 3], 'Revise limits and continuity.'),
                                 (sara, [8, 5], 'Very well presented.')]:
        evaluate(book(student, hall, -43), marks, note, published=True)
    hall.status = 'Completed'

    # 2. Completed viva with published results
    milestone = make_exam(mad2, 'Milestone Viva', 'Viva', 20, 100, (-30, -25, -24, -18),
                          'Completed', VIVA_RUBRIC, [ananya], published=True,
                          description='Demonstrate your first milestone and answer questions.',
                          instructions='Keep the project running locally before you join.')
    slot = make_slot(milestone, ananya, -15, 10, 12, 4, link='https://meet.google.com/abc-defg-hij')
    bookings = [book(priya, slot, -22), book(aman, slot, -21), book(neha, slot, -20)]
    evaluate(bookings[0], [9, 8, 4], 'Clear understanding of the API design. Good work.', True)
    evaluate(bookings[1], [7, 8, 3], 'Working app, but revise how Celery tasks are queued.', True)
    evaluate(bookings[2], [8, 9, 5], 'Excellent explanation of the caching strategy.', True)
    slot.status = 'Completed'

    # 3. Booking closed, evaluation in progress, results not yet published
    final = make_exam(mad2, 'Final Project Viva', 'Viva', 20, 100, (-14, -9, -8, -2), 'Closed',
                      VIVA_RUBRIC, [ananya, rahul],
                      description='Final demonstration of the complete project.',
                      instructions='Bring your laptop with the project, Redis and Celery running.')
    slot_a = make_slot(final, ananya, -1, 10, 12, 3, 'Room 204')
    slot_b = make_slot(final, rahul, 0, 14, 16, 3, link='https://meet.google.com/xyz-abcd-efg')
    priya_final = book(priya, slot_a, -7)
    book(aman, slot_a, -6)               # waiting for Dr. Ananya's evaluation
    book(rohan, slot_b, -5)              # exam is today with Prof. Rahul
    cancel(book(sara, slot_a, -6), -4)   # cancelled booking stays in the history
    evaluate(priya_final, [8, 9, 4], 'Well-structured code and a clean UI.')

    # 4. Booking open right now
    practical = make_exam(dbms, 'SQL Lab Practical', 'Practical', 60, 50, (-7, -2, -1, 5),
                          'Booking Open', PRACTICAL_RUBRIC, [rahul, ananya],
                          description='Write SQL queries on a provided schema in the lab.',
                          instructions='Report 15 minutes early with your ID card.')
    lab_1 = make_slot(practical, rahul, 1, 9, 11, 5, 'Computer Lab 1')
    lab_2 = make_slot(practical, ananya, 4, 14, 15, 1, 'Computer Lab 2')
    make_slot(practical, rahul, 6, 10, 12, 4, 'Computer Lab 1')
    book(priya, lab_1, -1)   # tomorrow -> appears in the daily reminder
    book(neha, lab_2, -1)    # fills the only seat, so this slot becomes Full

    # 5. Slot creation open right now
    quiz2 = make_exam(maths, 'Quiz 2 Assessment', 'Assessment', 30, 40, (-1, 3, 3, 8),
                      'Slot Creation', ASSESSMENT_RUBRIC, [kavita],
                      instructions='Bring a calculator. No phones allowed.')
    make_slot(quiz2, kavita, 6, 10, 11, 10, 'Exam Hall A')

    # 6. Still being prepared by the admin
    make_exam(dbms, 'Normalisation Viva', 'Viva', 15, 20, (5, 10, 11, 15), 'Draft', [])

    db.session.commit()
    clear_everything()  # old cached data would not match the new database


if __name__ == '__main__':
    from app import create_app

    flask_app = create_app()
    with flask_app.app_context():
        seed_demo_data(flask_app)
    print('Demo data created.')
    print(f"  Admin:     {flask_app.config['ADMIN_EMAIL']} / {flask_app.config['ADMIN_PASSWORD']}")
    print('  Examiners: ananya@emp.com, rahul@emp.com, kavita@emp.com / examiner123 '
          '(arjun@emp.com is deactivated)')
    print('  Students:  priya@student.com, aman@student.com, ... / student123')
