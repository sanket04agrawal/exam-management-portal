// Vue Router: which component is shown for which URL, and who may open it.
// Hash mode (#/admin/...) means any static web server can host the built files (one index.html).
import { createRouter, createWebHashHistory } from 'vue-router';
import { HOME } from './helpers.js';
import { store } from './store.js';
import { HomeView, LoginView, ProfileView, RegisterView } from './views/common.js';
import { AdminDashboard, AdminReports, AdminSearch } from './views/admin-dashboard.js';
import { AdminCourses, AdminExamForm, AdminExams } from './views/admin-catalog.js';
import { AdminExamDetail } from './views/admin-exam-detail.js';
import { AdminExaminers, AdminStudentDetail, AdminStudents } from './views/admin-people.js';
import { AdminBookingDetail, AdminBookings, AdminSlots } from './views/admin-schedule.js';
import {
  ExaminerBookings, ExaminerDashboard, ExaminerEvaluate, ExaminerEvaluations, ExaminerExamDetail, ExaminerExams,
} from './views/examiner.js';
import {
  StudentBookings, StudentDashboard, StudentExamDetail, StudentExams, StudentResults, StudentScorecard,
} from './views/student.js';

const admin = { role: 'admin' };
const examiner = { role: 'examiner' };
const student = { role: 'student' };

const routes = [
  { path: '/', component: HomeView, meta: { guestOnly: true } },
  { path: '/login', component: LoginView, meta: { guestOnly: true } },
  { path: '/register', component: RegisterView, meta: { guestOnly: true } },
  { path: '/profile', component: ProfileView, meta: { role: 'any' } },

  { path: '/admin', component: AdminDashboard, meta: admin },
  { path: '/admin/courses', component: AdminCourses, meta: admin },
  { path: '/admin/exams', component: AdminExams, meta: admin },
  { path: '/admin/exams/new', component: AdminExamForm, meta: admin },
  { path: '/admin/exams/:id', component: AdminExamDetail, meta: admin },
  { path: '/admin/exams/:id/edit', component: AdminExamForm, meta: admin },
  { path: '/admin/examiners', component: AdminExaminers, meta: admin },
  { path: '/admin/students', component: AdminStudents, meta: admin },
  { path: '/admin/students/:id', component: AdminStudentDetail, meta: admin },
  { path: '/admin/slots', component: AdminSlots, meta: admin },
  { path: '/admin/bookings', component: AdminBookings, meta: admin },
  { path: '/admin/bookings/:id', component: AdminBookingDetail, meta: admin },
  { path: '/admin/reports', component: AdminReports, meta: admin },
  { path: '/admin/search', component: AdminSearch, meta: admin },

  { path: '/examiner', component: ExaminerDashboard, meta: examiner },
  { path: '/examiner/exams', component: ExaminerExams, meta: examiner },
  { path: '/examiner/exams/:id', component: ExaminerExamDetail, meta: examiner },
  { path: '/examiner/bookings', component: ExaminerBookings, meta: examiner },
  { path: '/examiner/bookings/:id', component: ExaminerEvaluate, meta: examiner },
  { path: '/examiner/evaluations', component: ExaminerEvaluations, meta: examiner },

  { path: '/student', component: StudentDashboard, meta: student },
  { path: '/student/exams', component: StudentExams, meta: student },
  { path: '/student/exams/:id', component: StudentExamDetail, meta: student },
  { path: '/student/bookings', component: StudentBookings, meta: student },
  { path: '/student/results', component: StudentResults, meta: student },
  { path: '/student/results/:id', component: StudentScorecard, meta: student },

  { path: '/:pathMatch(.*)*', redirect: '/' },
];

export const router = createRouter({
  history: createWebHashHistory(),
  routes,
  scrollBehavior() {
    return { top: 0 };
  },
});

// Route guard: runs before every page change.
// (This only improves the user experience - the API checks the role again on every request.)
router.beforeEach((to) => {
  const user = store.user;
  if (to.meta.guestOnly && user) return HOME[user.role];
  if (to.meta.role) {
    if (!user) return { path: '/login', query: { next: to.fullPath } };
    if (to.meta.role !== 'any' && to.meta.role !== user.role) return HOME[user.role];
  }
  return true;
});
