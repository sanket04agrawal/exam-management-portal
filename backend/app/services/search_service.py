"""Admin global search across students, examiners, examinations and bookings."""
from sqlalchemy import or_

from app.models import Booking, Course, ExaminerProfile, Examination, StudentProfile, User
from app.utils.errors import ApiError
from app.utils.validators import like

LIMIT = 20


def search(q):
    q = (q or '').strip()
    if len(q) < 2:
        raise ApiError('Type at least 2 characters to search.')
    pattern = like(q)

    def match(*columns):
        return or_(*[column.ilike(pattern, escape='\\') for column in columns])

    students = (User.query.filter(User.role == 'student').join(StudentProfile)
                .filter(match(User.name, User.email, StudentProfile.roll_number))
                .order_by(User.name).limit(LIMIT).all())
    examiners = (User.query.filter(User.role == 'examiner').join(ExaminerProfile)
                 .filter(match(User.name, User.email, ExaminerProfile.department))
                 .order_by(User.name).limit(LIMIT).all())
    exams = (Examination.query.join(Course)
             .filter(match(Examination.name, Course.code, Course.name, Examination.exam_type))
             .order_by(Examination.id.desc()).limit(LIMIT).all())
    bookings = (Booking.query.join(User, Booking.student_id == User.id).join(StudentProfile)
                .join(Examination, Booking.exam_id == Examination.id)
                .options(*Booking.eager())
                .filter(match(User.name, StudentProfile.roll_number, Examination.name))
                .order_by(Booking.booked_at.desc(), Booking.id.desc()).limit(LIMIT).all())
    return {'students': [s.to_dict() for s in students],
            'examiners': [e.to_dict() for e in examiners],
            'exams': [e.to_dict() for e in exams],
            'bookings': [b.to_dict() for b in bookings]}
