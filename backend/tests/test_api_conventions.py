"""Cross-cutting API behaviour: CORS, error format, security headers, health, docs."""
from tests.base import ApiTestCase

FRONTEND = 'http://localhost:8080'


class CorsTests(ApiTestCase):
    def test_allowed_origin_gets_cors_headers(self):
        r = self.client.get('/api/auth/meta', headers={'Origin': FRONTEND})
        self.assertEqual(r.headers['Access-Control-Allow-Origin'], FRONTEND)
        self.assertIn('Authorization', r.headers['Access-Control-Allow-Headers'])
        self.assertIn('Origin', r.headers['Vary'])

    def test_unknown_origin_gets_no_cors_headers(self):
        r = self.client.get('/api/auth/meta', headers={'Origin': 'http://evil.example'})
        self.assertNotIn('Access-Control-Allow-Origin', r.headers)

    def test_preflight_on_protected_route_does_not_need_a_token(self):
        # Regression: this used to crash with HTTP 500
        r = self.client.open('/api/student/dashboard', method='OPTIONS', headers={
            'Origin': FRONTEND, 'Access-Control-Request-Method': 'GET',
            'Access-Control-Request-Headers': 'authorization'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers['Access-Control-Allow-Origin'], FRONTEND)
        self.assertIn('GET', r.headers['Access-Control-Allow-Methods'])

    def test_error_responses_also_carry_cors_headers(self):
        r = self.client.get('/api/admin/dashboard', headers={'Origin': FRONTEND})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.headers['Access-Control-Allow-Origin'], FRONTEND)


class ErrorFormatTests(ApiTestCase):
    def test_unknown_route_is_json_404(self):
        self.assertError(self.get('/api/does-not-exist', expect=404), 404)

    def test_wrong_method_is_json_405(self):
        self.assertError(self.call('DELETE', '/api/auth/login', expect=405).get_json(), 405)

    def test_missing_record_is_json_404(self):
        self.assertError(self.get('/api/admin/exams/9999', 'admin', expect=404), 404,
                         'examination not found')

    def test_non_object_json_body_is_validation_error(self):
        r = self.client.post('/api/admin/courses', data='[1, 2]',
                             content_type='application/json', headers=self.headers('admin'))
        self.assertEqual(r.status_code, 400)
        self.assertError(r.get_json(), 400)

    def test_oversized_body_is_rejected(self):
        r = self.client.post('/api/auth/login', data='x' * (2 * 1024 * 1024),
                             content_type='application/json')
        self.assertEqual(r.status_code, 413)
        self.assertError(r.get_json(), 413)

    def test_unexpected_exception_is_json_500(self):
        from app.services import course_service
        original = course_service.list_courses
        course_service.list_courses = lambda *a, **k: 1 / 0
        try:
            with self.assertLogs(self.app.logger, level='ERROR'):  # the error is logged
                r = self.call('GET', '/api/admin/courses', 'admin', expect=500)
        finally:
            course_service.list_courses = original
        self.assertError(r.get_json(), 500, 'something went wrong')

    def test_security_headers(self):
        r = self.client.get('/api/auth/meta')
        self.assertEqual(r.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(r.headers['X-Frame-Options'], 'DENY')
        self.assertEqual(r.headers['Cache-Control'], 'no-store')


class SystemTests(ApiTestCase):
    def test_index_and_health(self):
        self.assertIn('docs', self.get('/'))
        health = self.get('/api/health')
        self.assertEqual(health['checks']['database'], 'ok')
        self.assertEqual(health['checks']['cache'], 'ok')

    def test_openapi_documents_every_api_route(self):
        spec = self.get('/api/docs/openapi.json')
        documented = {(path, method.upper()) for path, ops in spec['paths'].items()
                      for method in ops}
        for rule in self.app.url_map.iter_rules():
            if not rule.rule.startswith('/api') or rule.endpoint == 'static':
                continue
            path = rule.rule
            for converter in ('int:', 'string:'):
                path = path.replace(f'<{converter}', '<')
            path = path.replace('<', '{').replace('>', '}')
            for method in rule.methods - {'HEAD', 'OPTIONS'}:
                self.assertIn((path, method), documented, f'{method} {path} is not documented')

    def test_endpoint_list(self):
        rows = self.get('/api/docs')['endpoints']
        self.assertTrue(any(r['path'] == '/api/student/bookings' and r['method'] == 'POST'
                            for r in rows))
