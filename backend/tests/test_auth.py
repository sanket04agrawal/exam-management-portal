"""Authentication, registration, profile and role-based access control."""
from tests.base import ApiTestCase


class LoginTests(ApiTestCase):
    def test_every_role_can_log_in(self):
        for who, role in (('admin', 'admin'), ('ananya', 'examiner'), ('priya', 'student')):
            from tests.base import PASSWORDS, SHORT
            body = self.post('/api/auth/login', json={'email': SHORT[who],
                                                      'password': PASSWORDS[SHORT[who]]})
            self.assertTrue(body['token'])
            self.assertEqual(body['user']['role'], role)

    def test_email_is_case_insensitive(self):
        self.post('/api/auth/login', json={'email': '  PRIYA@student.com ',
                                           'password': 'student123'})

    def test_wrong_password_is_401_with_json_error(self):
        body = self.post('/api/auth/login', json={'email': 'priya@student.com',
                                                  'password': 'nope12345'}, expect=401)
        self.assertError(body, 401, 'invalid email or password')

    def test_missing_fields_is_400(self):
        self.assertError(self.post('/api/auth/login', json={}, expect=400), 400, 'required')

    def test_deactivated_user_cannot_log_in(self):
        body = self.post('/api/auth/login', json={'email': 'arjun@emp.com',
                                                  'password': 'examiner123'}, expect=403)
        self.assertError(body, 403, 'deactivated')

    def test_repeated_failures_lock_the_email(self):
        for _ in range(3):  # LOGIN_MAX_ATTEMPTS = 3 in TestConfig
            self.post('/api/auth/login', json={'email': 'rohan@student.com', 'password': 'bad'},
                      expect=401)
        body = self.post('/api/auth/login', json={'email': 'rohan@student.com',
                                                  'password': 'student123'}, expect=429)
        self.assertError(body, 429, 'too many')


class RegistrationTests(ApiTestCase):
    VALID = {'name': 'New Student', 'email': 'new@student.com', 'password': 'secret123',
             'roll_number': '22f1000099', 'program': 'BS', 'phone': '9876543210'}

    def test_student_can_register_and_is_logged_in(self):
        body = self.post('/api/auth/register', json=self.VALID, expect=201)
        self.assertEqual(body['user']['role'], 'student')
        self.assertEqual(body['user']['roll_number'], '22F1000099')  # stored upper-case
        me = self.client.get('/api/auth/me',
                             headers={'Authorization': f'Bearer {body["token"]}'}).get_json()
        self.assertEqual(me['user']['email'], 'new@student.com')

    def test_duplicate_email_and_roll_number_are_conflicts(self):
        self.assertError(self.post('/api/auth/register', json=dict(
            self.VALID, email='priya@student.com'), expect=409), 409, 'email')
        self.assertError(self.post('/api/auth/register', json=dict(
            self.VALID, roll_number='21F1000001'), expect=409), 409, 'roll number')

    def test_invalid_input_is_rejected(self):
        cases = [
            ({'email': 'not-an-email'}, 'valid email'),
            ({'password': 'short'}, 'at least 8'),
            ({'roll_number': '<b>x y</b>'}, 'letters and digits'),
            ({'phone': 'abc'}, 'phone'),
            ({'name': ''}, 'name is required'),
            ({'name': {'a': 1}}, 'must be text'),
        ]
        for change, message in cases:
            with self.subTest(change=change):
                body = self.post('/api/auth/register', json=dict(self.VALID, **change),
                                 expect=400)
                self.assertError(body, 400, message)

    def test_cannot_register_as_admin_or_examiner(self):
        body = self.post('/api/auth/register', json=dict(self.VALID, role='admin'), expect=201)
        self.assertEqual(body['user']['role'], 'student')


class TokenTests(ApiTestCase):
    def test_protected_endpoint_needs_a_token(self):
        self.assertError(self.get('/api/auth/me', expect=401), 401, 'log in')

    def test_invalid_token_is_rejected(self):
        r = self.client.get('/api/auth/me', headers={'Authorization': 'Bearer garbage'})
        self.assertEqual(r.status_code, 401)
        self.assertError(r.get_json(), 401)

    def test_roles_are_enforced(self):
        self.assertError(self.get('/api/admin/dashboard', 'priya', expect=403), 403)
        self.assertError(self.get('/api/admin/dashboard', 'ananya', expect=403), 403)
        self.assertError(self.get('/api/examiner/dashboard', 'priya', expect=403), 403)
        self.assertError(self.get('/api/student/dashboard', 'admin', expect=403), 403)
        self.get('/api/admin/dashboard', 'admin')

    def test_deactivated_student_loses_access_immediately(self):
        self.get('/api/student/dashboard', 'vikram')
        vikram = self.user('vikram')
        self.put(f'/api/admin/students/{vikram.id}/status', 'admin', json={'is_active': False})
        self.assertError(self.get('/api/student/dashboard', 'vikram', expect=401), 401)


class ProfileTests(ApiTestCase):
    def test_update_profile(self):
        body = self.put('/api/auth/profile', 'priya', json={'name': 'Priya S', 'phone': '9123456780',
                                                           'program': 'BSc'})
        self.assertEqual(body['user']['name'], 'Priya S')
        self.assertEqual(body['user']['program'], 'BSc')

    def test_change_password_requires_current_password(self):
        body = self.put('/api/auth/profile', 'priya', json={
            'name': 'Priya', 'current_password': 'wrong', 'new_password': 'newpass123'},
            expect=400)
        self.assertError(body, 400, 'current password')
        self.put('/api/auth/profile', 'priya', json={
            'name': 'Priya', 'current_password': 'student123', 'new_password': 'newpass123'})
        self.post('/api/auth/login', json={'email': 'priya@student.com',
                                           'password': 'newpass123'})

    def test_examiner_can_update_designation(self):
        body = self.put('/api/auth/profile', 'ananya', json={'name': 'Dr. Ananya Rao',
                                                            'designation': 'Professor'})
        self.assertEqual(body['user']['designation'], 'Professor')

    def test_meta_lists_every_dropdown(self):
        meta = self.get('/api/auth/meta')
        self.assertIn('Viva', meta['exam_types'])
        for key in ('exam_statuses', 'course_statuses', 'slot_statuses', 'booking_statuses',
                    'evaluation_statuses'):
            self.assertTrue(meta[key])
