"""Admin features: courses, examinations, timeline, rubrics, examiners, students,
slots, bookings, results, search, reports and on-demand jobs."""
from datetime import date, timedelta

from app.extensions import db
from app.models import Booking, Slot
from tests.base import ApiTestCase


def exam_body(course_id, **change):
    today = date.today()
    body = {'course_id': course_id, 'name': 'Lab Viva', 'exam_type': 'Viva',
            'duration_minutes': 20, 'max_marks': 50,
            'slot_creation_start': today.isoformat(),
            'slot_creation_end': (today + timedelta(days=2)).isoformat(),
            'booking_start': (today + timedelta(days=3)).isoformat(),
            'booking_end': (today + timedelta(days=6)).isoformat()}
    body.update(change)
    return body


class DashboardTests(ApiTestCase):
    def test_dashboard_counts(self):
        counts = self.get('/api/admin/dashboard', 'admin')['counts']
        self.assertEqual((counts['courses'], counts['exams'], counts['students'],
                          counts['examiners']), (4, 6, 6, 4))
        self.assertEqual(counts['bookings'], 11)  # 12 bookings, 1 cancelled
        self.assertEqual(counts['slots'], 8)

    def test_dashboard_charts(self):
        data = self.get('/api/admin/dashboard', 'admin')
        self.assertEqual(len(data['booking_trend']['labels']), 14)
        self.assertEqual(set(data['exam_status']),
                         {'Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed'})


class CourseTests(ApiTestCase):
    def test_create_update_delete(self):
        body = self.post('/api/admin/courses', 'admin', json={
            'code': 'cs3001', 'name': 'Compilers', 'credits': 4, 'status': 'Active'}, expect=201)
        course = body['course']
        self.assertEqual(course['code'], 'CS3001')
        body = self.put(f'/api/admin/courses/{course["id"]}', 'admin', json=dict(
            course, name='Compiler Design'))
        self.assertEqual(body['course']['name'], 'Compiler Design')
        self.delete(f'/api/admin/courses/{course["id"]}', 'admin')
        self.assertEqual(self.get('/api/admin/courses?q=CS3001', 'admin')['courses'], [])

    def test_validation(self):
        cases = [({'code': 'CS2001'}, 409, 'already exists'),
                 ({'code': 'bad code!'}, 400, 'letters, digits'),
                 ({'credits': 'abc'}, 400, 'whole number'),
                 ({'credits': 2.5}, 400, 'whole number'),
                 ({'status': 'Paused'}, 400, 'status must be one of')]
        for change, status, message in cases:
            with self.subTest(change=change):
                body = dict({'code': 'NEW1', 'name': 'New', 'status': 'Active'}, **change)
                self.assertError(self.post('/api/admin/courses', 'admin', json=body,
                                           expect=status), status, message)

    def test_course_with_exams_cannot_be_deleted(self):
        self.assertError(self.delete('/api/admin/courses/1', 'admin', expect=409), 409,
                         'inactive instead')

    def test_search_filter_paginate_sort(self):
        self.assertEqual(len(self.get('/api/admin/courses?status=Inactive', 'admin')['courses']), 1)
        self.assertEqual(len(self.get('/api/admin/courses?q=data', 'admin')['courses']), 2)
        # LIKE wildcards are matched literally (used to return every course)
        self.assertEqual(self.get('/api/admin/courses?q=%25', 'admin')['courses'], [])
        page = self.get('/api/admin/courses?page=2&per_page=3&sort=-code', 'admin')
        self.assertEqual(page['pagination'], {'page': 2, 'per_page': 3, 'total': 4, 'pages': 2})
        self.assertEqual([c['code'] for c in page['courses']], ['CS2001'])
        self.assertError(self.get('/api/admin/courses?sort=password', 'admin', expect=400), 400)
        self.assertError(self.get('/api/admin/courses?page=0', 'admin', expect=400), 400)

    def test_per_page_is_capped(self):
        body = self.get('/api/admin/bookings?page=1&per_page=5000', 'admin')
        self.assertEqual(body['pagination']['per_page'], 100)

    def test_inactive_course_hides_its_exams_from_students(self):
        self.get('/api/student/exams/4', 'priya')  # warm the cache
        course = self.get('/api/admin/courses?q=CS2001', 'admin')['courses'][0]
        self.put(f'/api/admin/courses/{course["id"]}', 'admin', json=dict(course, status='Inactive'))
        self.assertError(self.get('/api/student/exams/4', 'priya', expect=404), 404)
        names = [e['name'] for e in self.get('/api/student/exams', 'priya')['exams']]
        self.assertNotIn('SQL Lab Practical', names)


class ExamTests(ApiTestCase):
    def test_create_exam_starts_as_draft(self):
        body = self.post('/api/admin/exams', 'admin', json=exam_body(1), expect=201)
        self.assertEqual(body['exam']['status'], 'Draft')

    def test_timeline_must_be_in_order(self):
        self.assertError(self.post('/api/admin/exams', 'admin', expect=400, json=exam_body(
            1, booking_start=date.today().isoformat())), 400, 'slot creation must end')
        self.assertError(self.post('/api/admin/exams', 'admin', expect=404,
                                   json=exam_body(999)), 404, 'course')
        self.assertError(self.post('/api/admin/exams', 'admin', expect=400,
                                   json=exam_body(1, exam_type='Oral')), 400, 'type')

    def test_completed_exam_cannot_be_edited_and_booked_exam_not_deleted(self):
        exam = self.get('/api/admin/exams/2', 'admin')['exam']
        self.assertError(self.put('/api/admin/exams/2', 'admin', json=exam, expect=409), 409)
        self.assertError(self.delete('/api/admin/exams/3', 'admin', expect=409), 409)
        self.delete('/api/admin/exams/6', 'admin')  # draft without bookings

    def test_max_marks_locked_after_evaluation(self):
        exam = self.get('/api/admin/exams/3', 'admin')['exam']
        self.assertError(self.put('/api/admin/exams/3', 'admin', expect=409,
                                  json=dict(exam, max_marks=80)), 409, 'maximum marks')

    def test_full_lifecycle_of_a_new_exam(self):
        exam = self.post('/api/admin/exams', 'admin', json=exam_body(2), expect=201)['exam']
        url = f'/api/admin/exams/{exam["id"]}'
        # cannot open slot creation without examiners and a 100% rubric
        self.assertError(self.post(f'{url}/status', 'admin', json={'action': 'open_slot_creation'},
                                   expect=400), 400, 'examiner')
        rahul = self.user('rahul')
        self.put(f'{url}/examiners', 'admin', json={'examiner_ids': [rahul.id]})
        self.assertError(self.post(f'{url}/status', 'admin', json={'action': 'open_slot_creation'},
                                   expect=400), 400, 'rubric')
        self.post(f'{url}/rubrics', 'admin', json={'criterion': 'Theory', 'max_marks': 10,
                                                   'weightage': 60}, expect=201)
        self.assertError(self.post(f'{url}/status', 'admin', json={'action': 'open_slot_creation'},
                                   expect=400), 400, '100%')
        self.post(f'{url}/rubrics', 'admin', json={'criterion': 'Practice', 'max_marks': 10,
                                                   'weightage': 40}, expect=201)
        self.assertError(self.post(f'{url}/rubrics', 'admin', expect=400, json={
            'criterion': 'Extra', 'max_marks': 5, 'weightage': 1}), 400, 'exceed 100')
        body = self.post(f'{url}/status', 'admin', json={'action': 'open_slot_creation'})
        self.assertEqual(body['exam']['status'], 'Slot Creation')
        self.assertIsNone(body['warning'])
        # booking cannot open before slots exist
        self.assertError(self.post(f'{url}/status', 'admin', json={'action': 'open_booking'},
                                   expect=400), 400, 'slots')
        self.post(f'/api/examiner/exams/{exam["id"]}/slots', 'rahul', expect=201, json={
            'date': self.day(4), 'start_time': '10:00', 'end_time': '11:00', 'capacity': 2,
            'venue': 'Lab 3'})
        body = self.post(f'{url}/status', 'admin', json={'action': 'open_booking'})
        self.assertEqual(body['exam']['status'], 'Booking Open')
        self.assertIn('outside the booking dates', body['warning'])  # booking starts in 3 days
        self.assertError(self.post(f'{url}/status', 'admin', json={'action': 'complete'},
                                   expect=409), 409, 'not possible')
        self.post(f'{url}/status', 'admin', json={'action': 'close_booking'})
        self.post(f'{url}/status', 'admin', json={'action': 'complete'})
        self.assertError(self.post(f'{url}/status', 'admin', json={'action': 'explode'},
                                   expect=400), 400, 'unknown action')

    def test_complete_blocked_while_students_wait(self):
        self.assertError(self.post('/api/admin/exams/3/status', 'admin', expect=409,
                                   json={'action': 'complete'}), 409, 'still need evaluation')

    def test_list_filters_and_counts(self):
        exams = self.get('/api/admin/exams?status=Booking%20Open', 'admin')['exams']
        self.assertEqual([e['name'] for e in exams], ['SQL Lab Practical'])
        self.assertEqual((exams[0]['slot_count'], exams[0]['booking_count']), (3, 2))
        self.assertEqual(len(self.get('/api/admin/exams?exam_type=Viva', 'admin')['exams']), 3)
        self.assertEqual(len(self.get('/api/admin/exams?q=quiz', 'admin')['exams']), 2)


class ExaminerAssignmentTests(ApiTestCase):
    def test_non_integer_ids_are_rejected(self):
        # Regression: used to crash with HTTP 500
        self.assertError(self.put('/api/admin/exams/6/examiners', 'admin', expect=400,
                                  json={'examiner_ids': ['abc']}), 400, 'ids')
        self.assertError(self.put('/api/admin/exams/6/examiners', 'admin', expect=400,
                                  json={'examiner_ids': 'abc'}), 400, 'list')

    def test_inactive_examiner_cannot_be_newly_assigned(self):
        arjun = self.user('arjun@emp.com')
        self.assertError(self.put('/api/admin/exams/6/examiners', 'admin', expect=400,
                                  json={'examiner_ids': [arjun.id]}), 400, 'inactive')

    def test_examiner_with_slots_cannot_be_removed(self):
        self.assertError(self.put('/api/admin/exams/4/examiners', 'admin', expect=409,
                                  json={'examiner_ids': [self.user('rahul').id]}), 409, 'slots')

    def test_unknown_examiner(self):
        self.assertError(self.put('/api/admin/exams/6/examiners', 'admin', expect=404,
                                  json={'examiner_ids': [9999]}), 404)


class RubricTests(ApiTestCase):
    def test_rubric_locked_after_evaluations(self):
        rubric = self.get('/api/admin/exams/3', 'admin')['rubrics'][0]
        self.assertError(self.put(f'/api/admin/rubrics/{rubric["id"]}', 'admin', expect=409,
                                  json=dict(rubric, weightage=30)), 409, 'locked')
        self.assertError(self.delete(f'/api/admin/rubrics/{rubric["id"]}', 'admin',
                                     expect=409), 409)

    def test_rubric_crud_on_unlocked_exam(self):
        body = self.post('/api/admin/exams/6/rubrics', 'admin', expect=201, json={
            'criterion': 'Theory', 'max_marks': 10, 'weightage': 50, 'description': 'x'})
        rid = body['rubric']['id']
        self.put(f'/api/admin/rubrics/{rid}', 'admin', json={'criterion': 'Theory',
                                                            'max_marks': 5, 'weightage': 100})
        self.assertError(self.put(f'/api/admin/rubrics/{rid}', 'admin', expect=400, json={
            'criterion': 'T', 'max_marks': 'nan', 'weightage': 10}), 400, 'number')
        self.delete(f'/api/admin/rubrics/{rid}', 'admin')


class PeopleTests(ApiTestCase):
    EXAMINER = {'name': 'Dr. New', 'email': 'new@emp.com', 'department': 'Physics',
                'password': 'examiner123', 'phone': '9800011111'}

    def test_add_examiner_who_can_then_log_in(self):
        body = self.post('/api/admin/examiners', 'admin', json=self.EXAMINER, expect=201)
        self.assertEqual(body['examiner']['role'], 'examiner')
        self.post('/api/auth/login', json={'email': 'new@emp.com', 'password': 'examiner123'})
        self.assertError(self.post('/api/admin/examiners', 'admin', json=self.EXAMINER,
                                   expect=409), 409, 'email')

    def test_is_active_must_be_a_real_boolean(self):
        kavita = self.get('/api/admin/examiners?q=kavita', 'admin')['examiners'][0]
        # Regression: the string "false" used to be treated as True
        body = self.put(f'/api/admin/examiners/{kavita["id"]}', 'admin',
                        json=dict(kavita, is_active='false'))
        self.assertFalse(body['examiner']['is_active'])
        self.assertError(self.put(f'/api/admin/examiners/{kavita["id"]}', 'admin', expect=400,
                                  json=dict(kavita, is_active='maybe')), 400, 'true or false')

    def test_deactivating_examiner_with_upcoming_bookings_warns(self):
        rahul = self.get('/api/admin/examiners?q=rahul', 'admin')['examiners'][0]
        body = self.put(f'/api/admin/examiners/{rahul["id"]}', 'admin',
                        json=dict(rahul, is_active=False))
        self.assertIn('upcoming booking', body['warning'])

    def test_examiner_list_has_workload(self):
        ananya = self.get('/api/admin/examiners?q=ananya', 'admin')['examiners'][0]
        self.assertEqual((ananya['slots'], ananya['booked'], ananya['evaluated']), (3, 6, 4))

    def test_student_status_requires_explicit_boolean(self):
        vikram = self.user('vikram')
        # Regression: an empty body used to silently deactivate the student
        self.assertError(self.put(f'/api/admin/students/{vikram.id}/status', 'admin', json={},
                                  expect=400), 400)
        self.assertTrue(self.user('vikram').is_active)
        body = self.put(f'/api/admin/students/{vikram.id}/status', 'admin',
                        json={'is_active': False})
        self.assertFalse(body['student']['is_active'])

    def test_students_list_detail_and_filters(self):
        self.assertEqual(len(self.get('/api/admin/students', 'admin')['students']), 6)
        self.assertEqual(len(self.get('/api/admin/students?q=21F1000003', 'admin')['students']), 1)
        page = self.get('/api/admin/students?page=1&per_page=2&sort=-roll_number', 'admin')
        self.assertEqual(page['students'][0]['roll_number'], '21F1000006')
        priya = self.user('priya')
        detail = self.get(f'/api/admin/students/{priya.id}', 'admin')
        self.assertEqual(len(detail['bookings']), 4)
        self.assertError(self.get(f'/api/admin/students/{self.user("ananya").id}', 'admin',
                                  expect=404), 404)


class SlotAdminTests(ApiTestCase):
    def test_list_and_filter_slots(self):
        self.assertEqual(len(self.get('/api/admin/slots', 'admin')['slots']), 8)
        self.assertEqual(len(self.get('/api/admin/slots?status=Full', 'admin')['slots']), 1)
        self.assertEqual(len(self.get(f'/api/admin/slots?date={self.day(1)}', 'admin')['slots']), 1)
        self.assertError(self.get('/api/admin/slots?date=tomorrow', 'admin', expect=400), 400)

    def test_reschedule_slot_validates_and_notifies(self):
        lab1 = self.slot_of('SQL Lab Practical', 'rahul', 1)
        url = f'/api/admin/slots/{lab1.id}/reschedule'
        # Regression: a 1-minute slot with no venue used to be accepted
        self.assertError(self.put(url, 'admin', expect=400, json={
            'date': self.day(2), 'start_time': '10:00', 'end_time': '10:01',
            'venue': 'Lab'}), 400, 'at least 60 minutes')
        self.assertError(self.put(url, 'admin', expect=400, json={
            'date': self.day(2), 'start_time': '10:00', 'end_time': '12:00'}), 400, 'venue')
        body = self.put(url, 'admin', json={'date': self.day(2), 'start_time': '13:00',
                                            'end_time': '15:00', 'venue': 'Lab 9'})
        self.assertIn('1 student(s) notified', body['message'])
        self.assertTrue(any(s.startswith('Booking rescheduled') for s in self.subjects()))
        logs = self.get(f'/api/admin/bookings/{self.booking_of("priya", "SQL Lab Practical").id}',
                        'admin')['booking']['logs']
        self.assertEqual(logs[-1]['action'], 'Rescheduled')

    def test_change_slot_examiner(self):
        lab1 = self.slot_of('SQL Lab Practical', 'rahul', 1)
        url = f'/api/admin/slots/{lab1.id}/examiner'
        self.assertError(self.put(url, 'admin', expect=400,
                                  json={'examiner_id': self.user('kavita').id}), 400, 'not assigned')
        self.assertError(self.put(url, 'admin', expect=409,
                                  json={'examiner_id': self.user('rahul').id}), 409, 'already')
        body = self.put(url, 'admin', json={'examiner_id': self.user('ananya').id})
        self.assertEqual(body['slot']['examiner_name'], 'Dr. Ananya Rao')

    def test_cancel_slot_rules(self):
        completed = self.slot_of('Milestone Viva', 'ananya', -15)
        # Regression: completed slots could be "cancelled" again through the API
        self.assertError(self.post(f'/api/admin/slots/{completed.id}/cancel', 'admin',
                                   expect=409), 409, 'already completed')
        lab1 = self.slot_of('SQL Lab Practical', 'rahul', 1)
        self.assertError(self.post(f'/api/admin/slots/{lab1.id}/cancel', 'admin', expect=409),
                         409, 'students are booked')
        empty = self.slot_of('SQL Lab Practical', 'rahul', 6)
        self.assertEqual(self.post(f'/api/admin/slots/{empty.id}/cancel', 'admin')['slot']['status'],
                         'Cancelled')


class BookingAdminTests(ApiTestCase):
    def test_list_search_filter_paginate(self):
        self.assertEqual(len(self.get('/api/admin/bookings', 'admin')['bookings']), 12)
        self.assertEqual(len(self.get('/api/admin/bookings?status=Cancelled', 'admin')['bookings']), 1)
        self.assertEqual(len(self.get('/api/admin/bookings?q=priya', 'admin')['bookings']), 4)
        page = self.get('/api/admin/bookings?page=3&per_page=5', 'admin')
        self.assertEqual((len(page['bookings']), page['pagination']['pages']), (2, 3))
        first = self.get('/api/admin/bookings?sort=student', 'admin')['bookings'][0]
        self.assertEqual(first['student_name'], 'Aman Verma')

    def test_reschedule_booking_moves_seat_and_examiner(self):
        booking = self.booking_of('priya', 'SQL Lab Practical')
        old_slot = booking.slot
        target = self.slot_of('SQL Lab Practical', 'rahul', 6)
        detail = self.get(f'/api/admin/bookings/{booking.id}', 'admin')['booking']
        self.assertIn(target.id, [s['id'] for s in detail['slot_options']])
        self.put(f'/api/admin/bookings/{booking.id}/reschedule', 'admin', json={'slot_id': target.id})
        self.assertEqual(db.session.get(Slot, old_slot.id).available_seats, 5)
        self.assertEqual(db.session.get(Slot, target.id).available_seats, 3)

    def test_reschedule_booking_rules(self):
        booking = self.booking_of('priya', 'SQL Lab Practical')
        full = self.slot_of('SQL Lab Practical', 'ananya', 4)
        self.assertError(self.put(f'/api/admin/bookings/{booking.id}/reschedule', 'admin',
                                  json={'slot_id': full.id}, expect=409), 409, 'full')
        other_exam = self.slot_of('Quiz 2 Assessment', 'kavita', 6)
        self.assertError(self.put(f'/api/admin/bookings/{booking.id}/reschedule', 'admin',
                                  json={'slot_id': other_exam.id}, expect=400), 400, 'same examination')
        done = self.booking_of('priya', 'Milestone Viva')
        self.assertError(self.put(f'/api/admin/bookings/{done.id}/reschedule', 'admin',
                                  json={'slot_id': other_exam.id}, expect=409), 409, 'only active')


class ResultsTests(ApiTestCase):
    def test_publish_results_emails_students(self):
        body = self.post('/api/admin/exams/3/publish', 'admin')
        self.assertIn('Published 1 result', body['message'])
        self.assertIn('2 student(s) are still waiting', body['message'])
        self.assertIn('Result published: Final Project Viva', self.subjects())
        results = self.get('/api/student/results', 'priya')['results']
        self.assertIn('Final Project Viva', [r['exam_name'] for r in results])
        self.assertError(self.post('/api/admin/exams/3/publish', 'admin', expect=409), 409,
                         'no new evaluations')


class SearchAndReportTests(ApiTestCase):
    def test_search(self):
        self.assertError(self.get('/api/admin/search?q=a', 'admin', expect=400), 400)
        found = self.get('/api/admin/search?q=viva', 'admin')
        self.assertEqual(len(found['exams']), 3)
        self.assertTrue(found['bookings'])
        found = self.get('/api/admin/search?q=Mathematics', 'admin')
        self.assertEqual([e['name'] for e in found['examiners']], ['Dr. Kavita Iyer'])

    def test_reports(self):
        data = self.get('/api/admin/reports', 'admin')
        final = next(r for r in data['exams'] if r['name'] == 'Final Project Viva')
        self.assertEqual((final['bookings'], final['cancelled'], final['evaluated'],
                          final['pending']), (3, 1, 1, 2))
        milestone = next(r for r in data['exams'] if r['name'] == 'Milestone Viva')
        self.assertEqual(milestone['average'], 81.33)  # (84 + 72 + 88) / 3
        self.assertIn('month_label', data['monthly'])
        self.assertError(self.get('/api/admin/reports?month=13', 'admin', expect=400), 400)


class JobTests(ApiTestCase):
    def test_daily_reminders_job(self):
        body = self.post('/api/admin/jobs/reminders', 'admin', expect=202)
        status = self.get(f'/api/admin/jobs/status/{body["task_id"]}', 'admin')
        self.assertEqual(status['state'], 'SUCCESS')
        # Rohan has an exam today and Priya one tomorrow
        self.assertEqual(status['result']['students'], 2)
        self.assertEqual(self.subjects().count('Reminder: your upcoming examination'), 2)

    def test_monthly_report_job(self):
        body = self.post('/api/admin/jobs/monthly-report', 'admin', expect=202)
        status = self.get(f'/api/admin/jobs/status/{body["task_id"]}', 'admin')
        self.assertEqual(status['state'], 'SUCCESS')
        import os
        self.assertTrue(os.path.exists(status['result']['saved_to']))
        self.assertTrue(any(s.startswith('Monthly Examination Report') for s in self.subjects()))

    def test_unknown_job(self):
        self.assertError(self.post('/api/admin/jobs/delete-everything', 'admin', expect=404), 404)
        self.assertEqual(Booking.query.count(), 12)
