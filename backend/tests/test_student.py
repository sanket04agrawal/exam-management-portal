"""Student features: browse/search, booking rules, cancellation, history, results, CSV export."""
import csv
import io
from datetime import date, timedelta

from app.extensions import db
from app.models import Booking
from tests.base import ApiTestCase


class BrowseTests(ApiTestCase):
    def test_dashboard(self):
        data = self.get('/api/student/dashboard', 'aman')
        self.assertEqual([e['name'] for e in data['available_exams']], ['SQL Lab Practical'])
        self.assertEqual(len(data['available_slots']), 2)  # the third slot is Full
        self.assertEqual(data['counts']['results'], 2)
        self.assertEqual(self.get('/api/student/dashboard', 'priya')['counts']['upcoming'], 1)

    def test_exam_list_hides_drafts_and_supports_filters(self):
        names = [e['name'] for e in self.get('/api/student/exams', 'priya')['exams']]
        self.assertEqual(len(names), 5)
        self.assertNotIn('Normalisation Viva', names)
        self.assertEqual(len(self.get('/api/student/exams?q=viva', 'priya')['exams']), 2)
        self.assertEqual(len(self.get('/api/student/exams?status=Completed', 'priya')['exams']), 2)
        self.assertEqual(len(self.get('/api/student/exams?exam_type=Assessment&course_id=3',
                                      'priya')['exams']), 2)
        exam = self.get('/api/student/exams?q=SQL', 'priya')['exams'][0]
        self.assertEqual(exam['my_booking']['status'], 'Booked')

    def test_exam_detail(self):
        detail = self.get(f'/api/student/exams/{self.exam("SQL Lab Practical").id}', 'aman')
        self.assertEqual(len(detail['slots']), 3)
        self.assertEqual(len(detail['rubrics']), 3)
        self.assertEqual([s['is_bookable'] for s in detail['slots']], [True, False, True])
        self.assertError(self.get(f'/api/student/exams/{self.exam("Normalisation Viva").id}',
                                  'aman', expect=404), 404)

    def test_courses_for_filter(self):
        codes = [c['code'] for c in self.get('/api/student/courses', 'priya')['courses']]
        self.assertEqual(codes, ['CS2001', 'CS2006', 'MA1001'])  # inactive HS1002 hidden


class BookingTests(ApiTestCase):
    def test_book_slot(self):
        lab1 = self.slot_of('SQL Lab Practical', 'rahul', 1)
        body = self.post('/api/student/bookings', 'aman', json={'slot_id': lab1.id}, expect=201)
        self.assertEqual(body['booking']['status'], 'Booked')
        db.session.refresh(lab1)
        self.assertEqual(lab1.available_seats, 3)
        self.assertIn('Booking booked: SQL Lab Practical (CS2001)', self.subjects())
        # the cached schedule shows the new seat count straight away
        detail = self.get(f'/api/student/exams/{lab1.exam_id}', 'rohan')
        self.assertEqual(next(s for s in detail['slots'] if s['id'] == lab1.id)['available_seats'], 3)

    def test_only_one_booking_per_exam(self):
        lab1 = self.slot_of('SQL Lab Practical', 'rahul', 1)
        other = self.slot_of('SQL Lab Practical', 'rahul', 6)
        self.assertError(self.post('/api/student/bookings', 'priya', json={'slot_id': other.id},
                                   expect=409), 409, 'already booked')
        self.assertError(self.post('/api/student/bookings', 'priya', json={'slot_id': lab1.id},
                                   expect=409), 409, 'already booked')

    def test_no_overbooking_and_slot_becomes_full(self):
        slot = self.slot_of('SQL Lab Practical', 'rahul', 6)  # capacity 4
        for who in ('aman', 'rohan', 'sara', 'vikram'):
            self.post('/api/student/bookings', who, json={'slot_id': slot.id}, expect=201)
        db.session.refresh(slot)
        self.assertEqual((slot.available_seats, slot.status), (0, 'Full'))
        token = self.post('/api/auth/register', expect=201, json={
            'name': 'Late', 'email': 'late@student.com', 'password': 'student123',
            'roll_number': 'L1'})['token']
        r = self.client.post('/api/student/bookings', json={'slot_id': slot.id},
                             headers={'Authorization': f'Bearer {token}'})
        self.assertEqual(r.status_code, 409)
        self.assertError(r.get_json(), 409, 'full')
        self.assertEqual(Booking.query.filter_by(slot_id=slot.id).count(), 4)

    def test_last_seat_cannot_be_taken_twice(self):
        """Two requests racing for the last seat: the second one sees a stale
        in-memory slot (1 seat left) but the atomic UPDATE still refuses it."""
        from app.services.booking_service import take_seat
        from app.utils.errors import ApiError
        slot = self.add_slot('SQL Lab Practical', 'rahul', 3, 9, 10, capacity=1)
        stale_copy_seats = slot.available_seats
        db.session.execute(db.text('UPDATE slots SET available_seats = 0, status = :s '
                                   'WHERE id = :id'), {'s': 'Full', 'id': slot.id})
        self.assertEqual(stale_copy_seats, 1)
        with self.assertRaises(ApiError) as ctx:
            take_seat(slot)
        self.assertEqual(ctx.exception.status, 409)
        db.session.rollback()

    def test_booking_window_rules(self):
        quiz2_slot = self.slot_of('Quiz 2 Assessment', 'kavita', 6)  # booking not open yet
        self.assertError(self.post('/api/student/bookings', 'aman', json={'slot_id': quiz2_slot.id},
                                   expect=409), 409, 'not open')
        self.assertError(self.post('/api/student/bookings', 'aman', json={'slot_id': 9999},
                                   expect=404), 404)
        self.assertError(self.post('/api/student/bookings', 'aman', json={'slot_id': 'abc'},
                                   expect=400), 400)

    def test_cannot_book_two_exams_at_the_same_time(self):
        quiz2 = self.exam('Quiz 2 Assessment')
        quiz2.status = 'Booking Open'
        quiz2.booking_start = date.today()
        db.session.commit()
        clash = self.add_slot('Quiz 2 Assessment', 'kavita', 1, 10, 11)  # priya: lab 09-11
        self.assertError(self.post('/api/student/bookings', 'priya', json={'slot_id': clash.id},
                                   expect=409), 409, 'overlapping')

    def test_cancel_frees_the_seat_and_allows_rebooking(self):
        booking = self.booking_of('neha', 'SQL Lab Practical')  # the only seat of a Full slot
        body = self.post(f'/api/student/bookings/{booking.id}/cancel', 'neha')
        self.assertIn('cancelled', body['message'])
        db.session.refresh(booking)
        self.assertEqual((booking.slot.available_seats, booking.slot.status), (1, 'Available'))
        self.assertIn('Booking cancelled: SQL Lab Practical (CS2001)', self.subjects())
        lab1 = self.slot_of('SQL Lab Practical', 'rahul', 1)
        self.post('/api/student/bookings', 'neha', json={'slot_id': lab1.id}, expect=201)

    def test_cancel_rules(self):
        neha = self.booking_of('neha', 'SQL Lab Practical')
        self.assertError(self.post(f'/api/student/bookings/{neha.id}/cancel', 'priya',
                                   expect=404), 404)  # someone else's booking
        done = self.booking_of('priya', 'Milestone Viva')
        self.assertError(self.post(f'/api/student/bookings/{done.id}/cancel', 'priya',
                                   expect=409), 409, 'no longer be cancelled')

    def test_cannot_cancel_after_booking_deadline(self):
        practical = self.exam('SQL Lab Practical')
        practical.booking_end = date.today() - timedelta(days=1)
        db.session.commit()
        booking = self.booking_of('priya', 'SQL Lab Practical')
        self.assertError(self.post(f'/api/student/bookings/{booking.id}/cancel', 'priya',
                                   expect=409), 409)

    def test_history_includes_cancelled(self):
        rows = self.get('/api/student/bookings', 'sara')['bookings']
        self.assertEqual(sorted(b['status'] for b in rows), ['Cancelled', 'Completed'])
        self.assertEqual(len(self.get('/api/student/bookings?status=Cancelled', 'sara')['bookings']), 1)
        self.assertTrue(rows[0]['logs'])
        page = self.get('/api/student/bookings?page=1&per_page=1', 'sara')
        self.assertEqual(page['pagination']['pages'], 2)


class ResultTests(ApiTestCase):
    def test_only_published_results_are_visible(self):
        results = self.get('/api/student/results', 'priya')['results']
        self.assertEqual(sorted(r['exam_name'] for r in results),
                         ['Milestone Viva', 'Quiz 1 Assessment'])
        milestone = next(r for r in results if r['exam_name'] == 'Milestone Viva')
        self.assertEqual((milestone['total_marks'], milestone['percentage']), (84, 84.0))
        self.assertTrue(milestone['remarks'])

    def test_scorecard(self):
        published = self.booking_of('priya', 'Milestone Viva')
        card = self.get(f'/api/student/results/{published.id}', 'priya')
        self.assertEqual(len(card['result']['scores']), 3)
        self.assertEqual(card['student']['roll_number'], '21F1000001')
        unpublished = self.booking_of('priya', 'Final Project Viva')
        self.assertError(self.get(f'/api/student/results/{unpublished.id}', 'priya', expect=404),
                         404, 'not published')
        self.assertError(self.get(f'/api/student/results/{published.id}', 'aman', expect=404), 404)


class ExportTests(ApiTestCase):
    def test_csv_export_flow(self):
        body = self.post('/api/student/exports', 'priya', expect=202)
        status = self.get(f'/api/student/exports/{body["task_id"]}', 'priya')
        self.assertEqual((status['state'], status['rows'], status['email_sent']),
                         ('SUCCESS', 4, True))
        r = self.call('GET', f'/api/student/exports/{body["task_id"]}/download', 'priya', expect=200)
        self.assertIn('attachment', r.headers['Content-Disposition'])
        rows = list(csv.reader(io.StringIO(r.get_data(as_text=True))))
        r.close()
        self.assertEqual(rows[0][:5], ['Student ID', 'Roll Number', 'Student Name',
                                       'Examination Name', 'Course'])
        self.assertEqual(len(rows), 5)
        marks = {row[3]: row[9] for row in rows[1:]}
        self.assertEqual(marks['Final Project Viva'], '')  # not published yet
        self.assertEqual(marks['Milestone Viva'], '84.0')
        self.assertIn('Your examination history export is ready', self.subjects())

    def test_exports_are_private(self):
        task_id = self.post('/api/student/exports', 'priya', expect=202)['task_id']
        self.assertError(self.get(f'/api/student/exports/{task_id}', 'aman', expect=404), 404)
        self.assertError(self.get(f'/api/student/exports/{task_id}/download', 'aman', expect=404),
                         404)

    def test_unknown_or_foreign_task_ids(self):
        self.assertEqual(self.get('/api/student/exports/not-a-task', 'priya')['state'], 'PENDING')
        self.assertError(self.get('/api/student/exports/not-a-task/download', 'priya',
                                  expect=409), 409, 'not ready')
        # Regression: a task whose result is not an export used to crash with HTTP 500
        job = self.post('/api/admin/jobs/reminders', 'admin', expect=202)['task_id']
        self.assertError(self.get(f'/api/student/exports/{job}', 'priya', expect=404), 404)
