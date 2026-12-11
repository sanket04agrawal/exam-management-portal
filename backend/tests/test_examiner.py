"""Examiner features: dashboard, slots (with all timing rules), evaluation, absence."""
from app.extensions import db
from tests.base import ApiTestCase


def slot_body(day, start='10:00', end='10:30', **change):
    body = {'date': day, 'start_time': start, 'end_time': end, 'capacity': 5,
            'venue': 'Exam Hall B', 'meeting_link': ''}
    body.update(change)
    return body


class ExaminerDashboardTests(ApiTestCase):
    def test_dashboard_counts(self):
        data = self.get('/api/examiner/dashboard', 'ananya')
        self.assertEqual(data['counts'], {'assigned_exams': 3, 'slots': 3, 'booked_students': 6,
                                          'pending_evaluations': 1})
        self.assertEqual([b['student_name'] for b in data['pending']], ['Aman Verma'])

    def test_only_assigned_exams(self):
        names = [e['name'] for e in self.get('/api/examiner/exams', 'kavita')['exams']]
        self.assertEqual(sorted(names), ['Quiz 1 Assessment', 'Quiz 2 Assessment'])
        quiz2 = self.exam('Quiz 2 Assessment')
        self.assertError(self.get(f'/api/examiner/exams/{quiz2.id}', 'ananya', expect=403), 403)
        detail = self.get(f'/api/examiner/exams/{quiz2.id}', 'kavita')
        self.assertTrue(detail['can_create_slots'])
        self.assertEqual(len(detail['slots']), 1)


class SlotTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.quiz2 = self.exam('Quiz 2 Assessment')  # slot creation open, booking from day +3
        self.url = f'/api/examiner/exams/{self.quiz2.id}/slots'

    def test_create_slot(self):
        body = self.post(self.url, 'kavita', json=slot_body(self.day(4)), expect=201)
        self.assertEqual(body['slot']['available_seats'], 5)
        self.assertEqual(body['slot']['status'], 'Available')

    def test_slot_rules(self):
        cases = [
            (slot_body(self.day(2)), 400, 'booking start date'),
            (slot_body(self.day(4), '10:00', '10:20'), 400, 'at least 30 minutes'),
            (slot_body(self.day(4), '11:00', '10:00'), 400, 'end time must be after'),
            (slot_body(self.day(6), '10:30', '11:30'), 409, 'overlaps'),
            (slot_body(self.day(4), venue=''), 400, 'venue or a meeting link'),
            (slot_body(self.day(4), venue='', meeting_link='ftp://x'), 400, 'http'),
            (slot_body(self.day(4), capacity=0), 400, 'at least 1'),
            (slot_body('2026-02-30'), 400, 'valid date'),
            (slot_body(self.day(4), start='25:00'), 400, 'valid time'),
        ]
        for body, status, message in cases:
            with self.subTest(body=body):
                self.assertError(self.post(self.url, 'kavita', json=body, expect=status),
                                 status, message)

    def test_cannot_create_outside_slot_creation(self):
        practical = self.exam('SQL Lab Practical')  # booking already open
        self.assertError(self.post(f'/api/examiner/exams/{practical.id}/slots', 'ananya',
                                   json=slot_body(self.day(5)), expect=409), 409, 'not open')
        self.assertError(self.post(self.url, 'ananya', json=slot_body(self.day(4)),
                                   expect=403), 403, 'not assigned')

    def test_update_and_remove_before_booking(self):
        slot = self.slot_of('Quiz 2 Assessment', 'kavita', 6)
        body = self.put(f'/api/examiner/slots/{slot.id}', 'kavita',
                        json=slot_body(self.day(7), '09:00', '10:00', capacity=8))
        self.assertEqual((body['slot']['date'], body['slot']['capacity']), (self.day(7), 8))
        self.assertError(self.put(f'/api/examiner/slots/{slot.id}', 'rahul', expect=403,
                                  json=slot_body(self.day(7))), 403, 'another examiner')
        self.delete(f'/api/examiner/slots/{slot.id}', 'kavita')

    def test_cannot_change_slot_once_booking_started(self):
        lab1 = self.slot_of('SQL Lab Practical', 'rahul', 1)
        self.assertError(self.put(f'/api/examiner/slots/{lab1.id}', 'rahul', expect=409,
                                  json=slot_body(self.day(2), '09:00', '11:00')), 409)
        self.assertError(self.delete(f'/api/examiner/slots/{lab1.id}', 'rahul', expect=409), 409)


class EvaluationTests(ApiTestCase):
    def scores(self, booking, values):
        return {str(r.id): v for r, v in zip(booking.exam.rubrics, values)}

    def test_evaluate_student(self):
        aman = self.booking_of('aman', 'Final Project Viva')
        page = self.get(f'/api/examiner/bookings/{aman.id}', 'ananya')
        self.assertTrue(page['can_evaluate'])
        body = self.post(f'/api/examiner/bookings/{aman.id}/evaluation', 'ananya', json={
            'scores': self.scores(aman, [10, 10, 5]), 'remarks': 'Excellent'})
        self.assertEqual(body['evaluation']['total_marks'], 100)
        self.assertEqual(body['evaluation']['status'], 'Submitted')
        db.session.refresh(aman)
        self.assertEqual(aman.status, 'Completed')
        # students do not see unpublished marks
        self.assertNotIn('Final Project Viva',
                         [r['exam_name'] for r in self.get('/api/student/results', 'aman')['results']])

    def test_weighted_total(self):
        aman = self.booking_of('aman', 'Final Project Viva')
        body = self.post(f'/api/examiner/bookings/{aman.id}/evaluation', 'ananya', json={
            'scores': self.scores(aman, [5, 10, 2.5]), 'remarks': 'ok'})
        # 5/10*40 + 10/10*40 + 2.5/5*20 = 20 + 40 + 10 = 70
        self.assertEqual(body['evaluation']['total_marks'], 70)

    def test_evaluation_validation(self):
        aman = self.booking_of('aman', 'Final Project Viva')
        url = f'/api/examiner/bookings/{aman.id}/evaluation'
        cases = [
            ({'scores': self.scores(aman, ['nan', 1, 1]), 'remarks': 'x'}, 'number'),  # regression
            ({'scores': self.scores(aman, [11, 1, 1]), 'remarks': 'x'}, 'at most 10'),
            ({'scores': self.scores(aman, [-1, 1, 1]), 'remarks': 'x'}, 'at least 0'),
            ({'scores': self.scores(aman, [1, 1]), 'remarks': 'x'}, 'must be a number'),
            ({'scores': self.scores(aman, [1, 1, 1]), 'remarks': ''}, 'remarks is required'),
        ]
        for body, message in cases:
            with self.subTest(body=body):
                self.assertError(self.post(url, 'ananya', json=body, expect=400), 400, message)

    def test_only_own_students_and_only_on_or_after_exam_date(self):
        rohan = self.booking_of('rohan', 'Final Project Viva')  # Prof. Rahul's slot, today
        self.assertError(self.post(f'/api/examiner/bookings/{rohan.id}/evaluation', 'ananya',
                                   json={}, expect=403), 403, 'own slots')
        self.post(f'/api/examiner/bookings/{rohan.id}/evaluation', 'rahul', json={
            'scores': self.scores(rohan, [6, 6, 3]), 'remarks': 'Good'})
        neha = self.booking_of('neha', 'SQL Lab Practical')  # in 4 days
        self.assertError(self.post(f'/api/examiner/bookings/{neha.id}/evaluation', 'ananya',
                                   json={'scores': self.scores(neha, [1, 1, 1]), 'remarks': 'x'},
                                   expect=400), 400, 'on or after')

    def test_published_result_is_locked_and_resubmission_updates(self):
        published = self.booking_of('priya', 'Milestone Viva')
        self.assertError(self.post(f'/api/examiner/bookings/{published.id}/evaluation', 'ananya',
                                   json={'scores': self.scores(published, [1, 1, 1]),
                                         'remarks': 'x'}, expect=409), 409, 'already published')
        submitted = self.booking_of('priya', 'Final Project Viva')
        self.post(f'/api/examiner/bookings/{submitted.id}/evaluation', 'ananya', json={
            'scores': self.scores(submitted, [9, 9, 5]), 'remarks': 'Revised'})
        logs = self.get(f'/api/examiner/bookings/{submitted.id}', 'ananya')['booking']['logs']
        self.assertEqual(logs[-1]['action'], 'Evaluation updated')

    def test_mark_absent_and_complete_slot(self):
        aman = self.booking_of('aman', 'Final Project Viva')
        slot_id = aman.slot_id
        self.assertError(self.post(f'/api/examiner/slots/{slot_id}/complete', 'ananya',
                                   expect=409), 409, 'still need')
        self.post(f'/api/examiner/bookings/{aman.id}/absent', 'ananya')
        self.assertError(self.post(f'/api/examiner/bookings/{aman.id}/absent', 'ananya',
                                   expect=409), 409, 'only booked')
        body = self.post(f'/api/examiner/slots/{slot_id}/complete', 'ananya')
        self.assertEqual(body['slot']['status'], 'Completed')
        lab2 = self.slot_of('SQL Lab Practical', 'ananya', 4)
        self.assertError(self.post(f'/api/examiner/slots/{lab2.id}/complete', 'ananya',
                                   expect=400), 400, 'on or after')

    def test_booked_students_and_evaluations_lists(self):
        rows = self.get('/api/examiner/bookings?status=Booked', 'ananya')['bookings']
        self.assertEqual(sorted(b['student_name'] for b in rows), ['Aman Verma', 'Neha Gupta'])
        rows = self.get('/api/examiner/bookings?q=21F1000001', 'ananya')['bookings']
        self.assertEqual({b['student_name'] for b in rows}, {'Priya Sharma'})
        self.assertEqual(len(self.get('/api/examiner/evaluations', 'ananya')['evaluations']), 4)
        page = self.get('/api/examiner/evaluations?page=1&per_page=3', 'ananya')
        self.assertEqual(page['pagination']['total'], 4)
