"""Shared test setup: a fresh app + database with the demo data for every test.

Run all tests (inside backend/):   python -m unittest discover -s tests -v

Nothing external is needed: SQLite is a temporary file, the cache is in memory,
Celery runs tasks immediately (eager mode) and emails are kept in memory.
"""
import os
import shutil
import tempfile
import unittest
from datetime import date, time, timedelta

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import Booking, Examination, Slot, User
from seed import seed_demo_data

PASSWORDS = {'admin@emp.com': 'admin123', 'priya@student.com': 'student123',
             'aman@student.com': 'student123', 'neha@student.com': 'student123',
             'rohan@student.com': 'student123', 'sara@student.com': 'student123',
             'vikram@student.com': 'student123', 'ananya@emp.com': 'examiner123',
             'rahul@emp.com': 'examiner123', 'kavita@emp.com': 'examiner123'}
SHORT = {'admin': 'admin@emp.com', 'priya': 'priya@student.com', 'aman': 'aman@student.com',
         'neha': 'neha@student.com', 'rohan': 'rohan@student.com', 'sara': 'sara@student.com',
         'vikram': 'vikram@student.com', 'ananya': 'ananya@emp.com', 'rahul': 'rahul@emp.com',
         'kavita': 'kavita@emp.com'}


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.app = create_app(TestConfig,
                              SQLALCHEMY_DATABASE_URI=f'sqlite:///{self.tmp}/test.db',
                              EXPORT_FOLDER=os.path.join(self.tmp, 'exports'),
                              REPORT_FOLDER=os.path.join(self.tmp, 'reports'))
        self.ctx = self.app.app_context()
        self.ctx.push()
        seed_demo_data(self.app)
        self.client = self.app.test_client()
        self._tokens = {}

    def tearDown(self):
        db.session.remove()
        db.engine.dispose()
        self.ctx.pop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---------- HTTP helpers ----------

    def headers(self, who):
        if who is None:
            return {}
        if who not in self._tokens:
            email = SHORT.get(who, who)
            r = self.client.post('/api/auth/login',
                                 json={'email': email, 'password': PASSWORDS[email]})
            self.assertEqual(r.status_code, 200, r.get_json())
            self._tokens[who] = r.get_json()['token']
        return {'Authorization': f'Bearer {self._tokens[who]}'}

    def call(self, method, path, who=None, json=None, expect=None, **kwargs):
        r = self.client.open(path, method=method, headers=self.headers(who), json=json, **kwargs)
        if expect is not None:
            self.assertEqual(r.status_code, expect,
                             f'{method} {path} -> {r.status_code} {r.get_data(as_text=True)[:300]}')
        return r

    def get(self, path, who=None, expect=200, **kw):
        return self.call('GET', path, who, expect=expect, **kw).get_json()

    def post(self, path, who=None, json=None, expect=200):
        return self.call('POST', path, who, json=json, expect=expect).get_json()

    def put(self, path, who=None, json=None, expect=200):
        return self.call('PUT', path, who, json=json, expect=expect).get_json()

    def delete(self, path, who=None, expect=200):
        return self.call('DELETE', path, who, expect=expect).get_json()

    def assertError(self, body, status, contains=None):
        """Every error has the same shape: {message, error, status}."""
        self.assertEqual(body['status'], status)
        self.assertIn('error', body)
        self.assertTrue(body['message'])
        if contains:
            self.assertIn(contains.lower(), body['message'].lower())

    # ---------- data helpers ----------

    def user(self, who):
        return User.query.filter_by(email=SHORT.get(who, who)).one()

    def exam(self, name):
        return Examination.query.filter_by(name=name).one()

    def outbox(self):
        return self.app.extensions.get('mail_outbox', [])

    def subjects(self):
        return [m['Subject'] for m in self.outbox()]

    def slot_of(self, exam_name, examiner, day_offset):
        exam = self.exam(exam_name)
        return Slot.query.filter_by(exam_id=exam.id, examiner_id=self.user(examiner).id,
                                    date=date.today() + timedelta(days=day_offset)).one()

    def booking_of(self, student, exam_name):
        return Booking.query.filter_by(student_id=self.user(student).id,
                                       exam_id=self.exam(exam_name).id).first()

    def add_slot(self, exam_name, examiner, day_offset, start, end, capacity=3):
        slot = Slot(exam=self.exam(exam_name), examiner=self.user(examiner),
                    date=date.today() + timedelta(days=day_offset), start_time=time(start),
                    end_time=time(end), capacity=capacity, available_seats=capacity,
                    venue='Room 1')
        db.session.add(slot)
        db.session.commit()
        return slot

    @staticmethod
    def day(offset):
        return (date.today() + timedelta(days=offset)).isoformat()
