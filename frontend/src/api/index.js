// Reusable API functions, one per backend endpoint, grouped by role.
// Components import these instead of writing URLs, so the frontend depends only on the
// REST contract (see docs/API.md), never on how the backend is built.
import { download, http } from './client.js';

let metaPromise = null;

export const authApi = {
  login: (email, password) => http.post('/auth/login', { email, password }),
  register: (form) => http.post('/auth/register', form),
  me: () => http.get('/auth/me'),
  updateProfile: (form) => http.put('/auth/profile', form),
  // Dropdown values (exam types, statuses). They never change while the app runs,
  // so the first response is reused.
  meta() {
    if (!metaPromise) metaPromise = http.get('/auth/meta').catch((e) => { metaPromise = null; throw e; });
    return metaPromise;
  },
};

export const adminApi = {
  dashboard: () => http.get('/admin/dashboard'),

  courses: (params) => http.get('/admin/courses', params),
  createCourse: (course) => http.post('/admin/courses', course),
  updateCourse: (id, course) => http.put(`/admin/courses/${id}`, course),
  deleteCourse: (id) => http.delete(`/admin/courses/${id}`),

  exams: (params) => http.get('/admin/exams', params),
  exam: (id) => http.get(`/admin/exams/${id}`),
  createExam: (exam) => http.post('/admin/exams', exam),
  updateExam: (id, exam) => http.put(`/admin/exams/${id}`, exam),
  deleteExam: (id) => http.delete(`/admin/exams/${id}`),
  changeExamStatus: (id, action) => http.post(`/admin/exams/${id}/status`, { action }),
  assignExaminers: (id, examinerIds) => http.put(`/admin/exams/${id}/examiners`, { examiner_ids: examinerIds }),
  publishResults: (id) => http.post(`/admin/exams/${id}/publish`),

  createRubric: (examId, rubric) => http.post(`/admin/exams/${examId}/rubrics`, rubric),
  updateRubric: (id, rubric) => http.put(`/admin/rubrics/${id}`, rubric),
  deleteRubric: (id) => http.delete(`/admin/rubrics/${id}`),

  examiners: (params) => http.get('/admin/examiners', params),
  createExaminer: (examiner) => http.post('/admin/examiners', examiner),
  updateExaminer: (id, examiner) => http.put(`/admin/examiners/${id}`, examiner),

  students: (params) => http.get('/admin/students', params),
  student: (id) => http.get(`/admin/students/${id}`),
  setStudentActive: (id, isActive) => http.put(`/admin/students/${id}/status`, { is_active: isActive }),

  slots: (params) => http.get('/admin/slots', params),
  rescheduleSlot: (id, slot) => http.put(`/admin/slots/${id}/reschedule`, slot),
  changeSlotExaminer: (id, examinerId) => http.put(`/admin/slots/${id}/examiner`, { examiner_id: examinerId }),
  cancelSlot: (id) => http.post(`/admin/slots/${id}/cancel`),

  bookings: (params) => http.get('/admin/bookings', params),
  booking: (id) => http.get(`/admin/bookings/${id}`),
  rescheduleBooking: (id, slotId) => http.put(`/admin/bookings/${id}/reschedule`, { slot_id: slotId }),

  search: (q) => http.get('/admin/search', { q }),
  reports: (year, month) => http.get('/admin/reports', { year, month }),
  runJob: (name) => http.post(`/admin/jobs/${name}`),
  jobStatus: (taskId) => http.get(`/admin/jobs/status/${taskId}`),
};

export const examinerApi = {
  dashboard: () => http.get('/examiner/dashboard'),
  exams: () => http.get('/examiner/exams'),
  exam: (id) => http.get(`/examiner/exams/${id}`),
  createSlot: (examId, slot) => http.post(`/examiner/exams/${examId}/slots`, slot),
  updateSlot: (id, slot) => http.put(`/examiner/slots/${id}`, slot),
  deleteSlot: (id) => http.delete(`/examiner/slots/${id}`),
  completeSlot: (id) => http.post(`/examiner/slots/${id}/complete`),
  bookings: (params) => http.get('/examiner/bookings', params),
  booking: (id) => http.get(`/examiner/bookings/${id}`),
  evaluate: (id, scores, remarks) => http.post(`/examiner/bookings/${id}/evaluation`, { scores, remarks }),
  markAbsent: (id) => http.post(`/examiner/bookings/${id}/absent`),
  evaluations: (params) => http.get('/examiner/evaluations', params),
};

export const studentApi = {
  dashboard: () => http.get('/student/dashboard'),
  courses: () => http.get('/student/courses'),
  exams: (params) => http.get('/student/exams', params),
  exam: (id) => http.get(`/student/exams/${id}`),
  book: (slotId) => http.post('/student/bookings', { slot_id: slotId }),
  bookings: (params) => http.get('/student/bookings', params),
  cancelBooking: (id) => http.post(`/student/bookings/${id}/cancel`),
  results: () => http.get('/student/results'),
  scorecard: (bookingId) => http.get(`/student/results/${bookingId}`),
  startExport: () => http.post('/student/exports'),
  exportStatus: (taskId) => http.get(`/student/exports/${taskId}`),
  downloadExport: (taskId, filename) => download(`/student/exports/${taskId}/download`, filename),
};
