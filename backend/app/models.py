"""Database tables (SQLAlchemy models).

The database is created from these classes by db.create_all() in app.py,
so no manual database creation is needed.
Each model has a to_dict() method that turns a row into JSON for the API.
"""
from datetime import date, datetime

from flask import current_app
from sqlalchemy.orm import joinedload, selectinload
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

COURSE_STATUSES = ['Active', 'Inactive']
EXAM_TYPES = ['Viva', 'Practical', 'Project Demo', 'Assessment']
EXAM_STATUSES = ['Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed']
SLOT_STATUSES = ['Available', 'Full', 'Cancelled', 'Completed']
BOOKING_STATUSES = ['Booked', 'Cancelled', 'Completed', 'Absent']
EVALUATION_STATUSES = ['Submitted', 'Published']

# Which status changes the admin is allowed to make, and from which statuses.
# action: (allowed current statuses, new status)
EXAM_ACTIONS = {
    'open_slot_creation': (['Draft', 'Closed'], 'Slot Creation'),
    'close_slot_creation': (['Slot Creation'], 'Closed'),
    'open_booking': (['Slot Creation', 'Closed'], 'Booking Open'),
    'close_booking': (['Booking Open'], 'Closed'),
    'complete': (['Closed'], 'Completed'),
}


def iso(value):
    """date/datetime -> 'YYYY-MM-DD' / 'YYYY-MM-DDTHH:MM:SS' (None stays None)."""
    return value.isoformat() if value else None


def hhmm(value):
    return value.strftime('%H:%M') if value else None


# Many-to-many link: which examiners are assigned to which examination
exam_examiners = db.Table(
    'exam_examiners',
    db.Column('exam_id', db.Integer, db.ForeignKey('examinations.id'), primary_key=True),
    db.Column('examiner_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
)


class User(db.Model):
    """One table for every role. The 'role' column tells admin, examiner and student apart."""
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)  # admin / examiner / student
    phone = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, nullable=False, default=True)  # False = blocked from login
    created_at = db.Column(db.DateTime, default=datetime.now)

    examiner_profile = db.relationship('ExaminerProfile', backref='user', uselist=False,
                                       cascade='all, delete-orphan')
    student_profile = db.relationship('StudentProfile', backref='user', uselist=False,
                                      cascade='all, delete-orphan')

    def set_password(self, password):
        # pbkdf2 works on every Python build (scrypt is missing on some macOS Pythons).
        # The tests use a cheaper setting (PASSWORD_HASH_METHOD) so they run fast.
        method = current_app.config.get('PASSWORD_HASH_METHOD', 'pbkdf2:sha256')
        self.password_hash = generate_password_hash(password, method=method)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        data = {
            'id': self.id, 'name': self.name, 'email': self.email, 'role': self.role,
            'phone': self.phone, 'is_active': self.is_active, 'created_at': iso(self.created_at),
        }
        if self.examiner_profile:
            data['department'] = self.examiner_profile.department
            data['designation'] = self.examiner_profile.designation
            data['status'] = 'Active' if self.is_active else 'Inactive'
        if self.student_profile:
            data['roll_number'] = self.student_profile.roll_number
            data['program'] = self.student_profile.program
        return data


class ExaminerProfile(db.Model):
    __tablename__ = 'examiner_profiles'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    designation = db.Column(db.String(100))


class StudentProfile(db.Model):
    __tablename__ = 'student_profiles'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    roll_number = db.Column(db.String(30), unique=True, nullable=False)
    program = db.Column(db.String(100))


class Course(db.Model):
    __tablename__ = 'courses'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    credits = db.Column(db.Integer)
    status = db.Column(db.String(20), nullable=False, default='Active')
    created_at = db.Column(db.DateTime, default=datetime.now)

    exams = db.relationship('Examination', backref='course', order_by='Examination.id')

    def to_dict(self):
        return {
            'id': self.id, 'code': self.code, 'name': self.name,
            'description': self.description, 'credits': self.credits, 'status': self.status,
            'exam_count': len(self.exams), 'created_at': iso(self.created_at),
        }


class Examination(db.Model):
    __tablename__ = 'examinations'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    exam_type = db.Column(db.String(30), nullable=False)
    description = db.Column(db.Text)
    instructions = db.Column(db.Text)  # sent to students in the daily reminder
    duration_minutes = db.Column(db.Integer, nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    slot_creation_start = db.Column(db.Date, nullable=False)
    slot_creation_end = db.Column(db.Date, nullable=False)
    booking_start = db.Column(db.Date, nullable=False, index=True)
    booking_end = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='Draft', index=True)
    results_published = db.Column(db.Boolean, nullable=False, default=False)
    results_published_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.now)

    examiners = db.relationship('User', secondary=exam_examiners, backref='assigned_exams',
                                order_by='User.name')
    rubrics = db.relationship('Rubric', backref='exam', cascade='all, delete-orphan',
                              order_by='Rubric.id')
    slots = db.relationship('Slot', backref='exam', cascade='all, delete-orphan',
                            order_by='(Slot.date, Slot.start_time)')

    def slot_creation_is_open(self):
        """Examiners may create slots only when the admin has opened slot creation
        AND today falls inside the configured slot creation dates."""
        today = date.today()
        return (self.status == 'Slot Creation'
                and self.slot_creation_start <= today <= self.slot_creation_end)

    def booking_is_open(self):
        """Students may book only when the admin has opened booking
        AND today falls inside the configured booking dates."""
        today = date.today()
        return self.status == 'Booking Open' and self.booking_start <= today <= self.booking_end

    @property
    def total_weightage(self):
        return sum(rubric.weightage for rubric in self.rubrics)

    def calculate_total(self, marks):
        """marks is {rubric_id: marks awarded}. Each criterion contributes
        (marks / criterion max) * weightage, and the result is scaled to the
        examination's maximum marks."""
        if self.total_weightage == 0:
            return 0
        weighted = sum(marks[r.id] / r.max_marks * r.weightage for r in self.rubrics)
        return round(weighted / self.total_weightage * self.max_marks, 2)

    def to_dict(self):
        return {
            'id': self.id, 'course_id': self.course_id,
            'course_code': self.course.code, 'course_name': self.course.name,
            'course_status': self.course.status,
            'name': self.name, 'exam_type': self.exam_type,
            'description': self.description, 'instructions': self.instructions,
            'duration_minutes': self.duration_minutes, 'max_marks': self.max_marks,
            'slot_creation_start': iso(self.slot_creation_start),
            'slot_creation_end': iso(self.slot_creation_end),
            'booking_start': iso(self.booking_start), 'booking_end': iso(self.booking_end),
            'status': self.status,
            'results_published': self.results_published,
            'results_published_at': iso(self.results_published_at),
            'examiners': [{'id': e.id, 'name': e.name} for e in self.examiners],
            'rubric_count': len(self.rubrics), 'total_weightage': self.total_weightage,
            'slot_creation_open': self.slot_creation_is_open(),
            'booking_open': self.booking_is_open(),
        }


class Rubric(db.Model):
    __tablename__ = 'rubrics'
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('examinations.id'), nullable=False, index=True)
    criterion = db.Column(db.String(100), nullable=False)
    max_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float, nullable=False)  # percentage share of the final score
    description = db.Column(db.Text)

    def to_dict(self):
        return {'id': self.id, 'exam_id': self.exam_id, 'criterion': self.criterion,
                'max_marks': self.max_marks, 'weightage': self.weightage,
                'description': self.description}


class Slot(db.Model):
    __tablename__ = 'slots'
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('examinations.id'), nullable=False, index=True)
    examiner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    venue = db.Column(db.String(200))
    meeting_link = db.Column(db.String(300))
    status = db.Column(db.String(20), nullable=False, default='Available')
    created_at = db.Column(db.DateTime, default=datetime.now)

    # Speeds up the overlap check and the "slots of an examiner on a day" queries
    __table_args__ = (db.Index('ix_slots_examiner_date', 'examiner_id', 'date'),)

    examiner = db.relationship('User', backref='slots')
    bookings = db.relationship('Booking', backref='slot', order_by='Booking.booked_at')

    @property
    def label(self):
        return f'{self.date:%d %b %Y}, {self.start_time:%H:%M}-{self.end_time:%H:%M}'

    @property
    def active_bookings(self):
        return [b for b in self.bookings if b.status != 'Cancelled']

    def is_bookable(self):
        return (self.status == 'Available' and self.available_seats > 0
                and self.date >= date.today())

    def can_be_modified(self):
        """Examiners may edit or remove a slot only before booking starts,
        i.e. while slot creation is running and nobody has booked it."""
        return self.exam.status == 'Slot Creation' and not self.bookings

    def can_be_completed(self):
        """An examiner can close a slot on or after its date (if it is still open)."""
        return self.status not in ('Cancelled', 'Completed') and self.date <= date.today()

    def refresh_status(self):
        """Mark the slot Full when no seats are left and Available again when one frees up."""
        if self.status in ('Cancelled', 'Completed'):
            return
        self.status = 'Full' if self.available_seats <= 0 else 'Available'

    @staticmethod
    def find_clash(examiner_id, slot_date, start, end, exclude_id=None):
        """Return another non-cancelled slot of the examiner that overlaps this time."""
        query = Slot.query.filter(Slot.examiner_id == examiner_id, Slot.date == slot_date,
                                  Slot.status != 'Cancelled',
                                  Slot.start_time < end, Slot.end_time > start)
        if exclude_id:
            query = query.filter(Slot.id != exclude_id)
        return query.first()

    def to_dict(self):
        return {
            'id': self.id, 'exam_id': self.exam_id, 'exam_name': self.exam.name,
            'course_code': self.exam.course.code,
            'examiner_id': self.examiner_id, 'examiner_name': self.examiner.name,
            'date': iso(self.date), 'start_time': hhmm(self.start_time),
            'end_time': hhmm(self.end_time), 'label': self.label,
            'capacity': self.capacity, 'available_seats': self.available_seats,
            'booked_count': len(self.active_bookings),
            'venue': self.venue, 'meeting_link': self.meeting_link, 'status': self.status,
            'can_modify': self.can_be_modified(),
            'can_complete': self.can_be_completed(),
            'is_bookable': self.is_bookable(),
        }

    @staticmethod
    def eager():
        """Loader options for lists of slots (avoids one query per row in to_dict)."""
        return (selectinload(Slot.bookings), joinedload(Slot.examiner),
                joinedload(Slot.exam).joinedload(Examination.course))


class Booking(db.Model):
    __tablename__ = 'bookings'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    slot_id = db.Column(db.Integer, db.ForeignKey('slots.id'), nullable=False, index=True)
    # exam_id is copied from the slot so the database itself can block a second
    # booking for the same examination (see the unique index below).
    exam_id = db.Column(db.Integer, db.ForeignKey('examinations.id'), nullable=False, index=True)
    booked_at = db.Column(db.DateTime, default=datetime.now, index=True)
    status = db.Column(db.String(20), nullable=False, default='Booked', index=True)
    cancelled_at = db.Column(db.DateTime)

    # Safety net: at most ONE non-cancelled booking per student per examination.
    __table_args__ = (
        db.Index('uq_one_active_booking_per_exam', 'student_id', 'exam_id', unique=True,
                 sqlite_where=db.text("status != 'Cancelled'")),
    )

    student = db.relationship('User', backref='bookings')
    exam = db.relationship('Examination')
    evaluation = db.relationship('Evaluation', backref='booking', uselist=False,
                                 cascade='all, delete-orphan')
    logs = db.relationship('BookingLog', backref='booking', cascade='all, delete-orphan',
                           order_by='BookingLog.created_at')

    def can_cancel(self):
        return (self.status == 'Booked' and self.exam.booking_is_open()
                and self.slot.date >= date.today())

    def result_is_published(self):
        return self.evaluation is not None and self.evaluation.status == 'Published'

    @staticmethod
    def active_for(student_id, exam_id):
        """The student's non-cancelled booking for an examination (used to prevent duplicates)."""
        return Booking.query.filter(Booking.student_id == student_id, Booking.exam_id == exam_id,
                                    Booking.status != 'Cancelled').first()

    @staticmethod
    def student_clash(student_id, slot, exclude_id=None):
        """Another active booking of the student that overlaps the slot's time."""
        query = (Booking.query.join(Slot, Booking.slot_id == Slot.id)
                 .filter(Booking.student_id == student_id, Booking.status == 'Booked',
                         Slot.date == slot.date, Slot.start_time < slot.end_time,
                         Slot.end_time > slot.start_time))
        if exclude_id:
            query = query.filter(Booking.id != exclude_id)
        return query.first()

    @staticmethod
    def eager():
        """Loader options for lists of bookings (avoids one query per row in to_dict)."""
        return (joinedload(Booking.student).joinedload(User.student_profile),
                joinedload(Booking.exam).joinedload(Examination.course),
                joinedload(Booking.slot).joinedload(Slot.examiner),
                selectinload(Booking.evaluation))

    def to_dict(self, with_logs=False):
        student = self.student
        data = {
            'id': self.id, 'status': self.status,
            'booked_at': iso(self.booked_at), 'cancelled_at': iso(self.cancelled_at),
            'student_id': student.id, 'student_name': student.name,
            'student_email': student.email,
            'roll_number': student.student_profile.roll_number if student.student_profile else None,
            'exam_id': self.exam_id, 'exam_name': self.exam.name, 'exam_type': self.exam.exam_type,
            'course_code': self.exam.course.code, 'course_name': self.exam.course.name,
            'exam_status': self.exam.status, 'max_marks': self.exam.max_marks,
            'slot': {
                'id': self.slot.id, 'date': iso(self.slot.date),
                'start_time': hhmm(self.slot.start_time), 'end_time': hhmm(self.slot.end_time),
                'label': self.slot.label, 'venue': self.slot.venue,
                'meeting_link': self.slot.meeting_link, 'status': self.slot.status,
                'examiner_id': self.slot.examiner_id, 'examiner_name': self.slot.examiner.name,
            },
            'can_cancel': self.can_cancel(),
            'is_evaluated': self.evaluation is not None,
            'result_published': self.result_is_published(),
        }
        if with_logs:
            data['logs'] = [log.to_dict() for log in self.logs]
        return data


class BookingLog(db.Model):
    """Audit trail so the complete history of every booking is kept."""
    __tablename__ = 'booking_logs'
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    action = db.Column(db.String(50), nullable=False)
    details = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.now)

    actor = db.relationship('User')

    def to_dict(self):
        return {'id': self.id, 'action': self.action, 'details': self.details,
                'actor': self.actor.name, 'actor_role': self.actor.role,
                'created_at': iso(self.created_at)}


class Evaluation(db.Model):
    __tablename__ = 'evaluations'
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id'), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    examiner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    total_marks = db.Column(db.Float, nullable=False, default=0)
    remarks = db.Column(db.Text)
    evaluated_at = db.Column(db.DateTime, default=datetime.now)
    status = db.Column(db.String(20), nullable=False, default='Submitted',
                       index=True)  # Submitted / Published

    student = db.relationship('User', foreign_keys=[student_id])
    examiner = db.relationship('User', foreign_keys=[examiner_id])
    scores = db.relationship('RubricScore', backref='evaluation', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id, 'booking_id': self.booking_id, 'student_id': self.student_id,
            'examiner_id': self.examiner_id, 'examiner_name': self.examiner.name,
            'total_marks': self.total_marks, 'max_marks': self.booking.exam.max_marks,
            'remarks': self.remarks, 'evaluated_at': iso(self.evaluated_at),
            'status': self.status,
            'scores': [{'rubric_id': s.rubric_id, 'criterion': s.rubric.criterion,
                        'max_marks': s.rubric.max_marks, 'weightage': s.rubric.weightage,
                        'marks': s.marks} for s in self.scores],
        }


class RubricScore(db.Model):
    """Marks given for one rubric criterion inside an evaluation."""
    __tablename__ = 'rubric_scores'
    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(db.Integer, db.ForeignKey('evaluations.id'), nullable=False,
                              index=True)
    rubric_id = db.Column(db.Integer, db.ForeignKey('rubrics.id'), nullable=False)
    marks = db.Column(db.Float, nullable=False)

    rubric = db.relationship('Rubric')
