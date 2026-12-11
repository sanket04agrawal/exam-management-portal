"""Redis caching: data is served from the cache, invalidated on change, and the API
keeps working when the cache backend fails."""
from unittest import mock

from app.services import cache_service
from tests.base import ApiTestCase


class CacheTests(ApiTestCase):
    def test_exam_list_is_cached_until_invalidated(self):
        with mock.patch.object(cache_service, '_load_visible_exams',
                               wraps=cache_service._load_visible_exams) as loader:
            self.get('/api/student/exams', 'priya')
            self.get('/api/student/exams', 'priya')
            self.get('/api/student/dashboard', 'aman')
            self.assertEqual(loader.call_count, 1)  # read from SQLite once, then from the cache
            exam = self.get('/api/admin/exams/4', 'admin')['exam']
            self.put('/api/admin/exams/4', 'admin', json=dict(exam, name='SQL Lab Practical II'))
            names = [e['name'] for e in self.get('/api/student/exams', 'priya')['exams']]
            self.assertIn('SQL Lab Practical II', names)
            self.assertEqual(loader.call_count, 2)

    def test_examiner_rename_refreshes_cached_schedules(self):
        exam_id = self.exam('SQL Lab Practical').id
        self.get(f'/api/student/exams/{exam_id}', 'aman')
        rahul = self.get('/api/admin/examiners?q=rahul', 'admin')['examiners'][0]
        self.put(f'/api/admin/examiners/{rahul["id"]}', 'admin', json=dict(rahul, name='Prof. R. Mehta'))
        slots = self.get(f'/api/student/exams/{exam_id}', 'aman')['slots']
        self.assertIn('Prof. R. Mehta', {s['examiner_name'] for s in slots})

    def test_api_works_when_cache_backend_fails(self):
        broken = mock.Mock(side_effect=ConnectionError('redis down'))
        with mock.patch.object(cache_service, '_cached_visible_exams', broken), \
                mock.patch.object(cache_service, '_cached_exam_schedule', broken), \
                mock.patch.object(cache_service.cache, 'delete_memoized', broken):
            self.assertEqual(len(self.get('/api/student/exams', 'priya')['exams']), 5)
            slot = self.slot_of('SQL Lab Practical', 'rahul', 6)
            # the booking is saved even though clearing the cache fails afterwards
            self.post('/api/student/bookings', 'aman', json={'slot_id': slot.id}, expect=201)
