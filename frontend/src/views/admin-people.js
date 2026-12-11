// Admin: examiners (add, edit, activate/deactivate) and students (search, view, activate/deactivate).
import { adminApi } from '../api/index.js';
import { PAGE_SIZE, debounce, formatDate, formatDateTime, marks } from '../helpers.js';
import { actions, loader } from '../mixins.js';

const EMPTY_EXAMINER = { id: null, name: '', email: '', phone: '', department: '', designation: '', password: '', is_active: true };

export const AdminExaminers = {
  mixins: [loader, actions],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
      <div><h3 class="page-title">Examiners</h3><div class="text-muted small">Examiners can log in only after the admin adds them</div></div>
      <button v-if="!form" class="btn btn-primary" @click="edit(null)">+ Add examiner</button>
    </div>

    <form v-if="form" class="card mb-3" @submit.prevent="save">
      <div class="card-body">
        <h6>{{ form.id ? 'Edit examiner' : 'Add examiner' }}</h6>
        <div class="row g-3">
          <div class="col-md-4"><label class="form-label" for="xn">Name *</label>
            <input id="xn" class="form-control" v-model.trim="form.name" required maxlength="100"></div>
          <div class="col-md-4"><label class="form-label" for="xe">Email (login) *</label>
            <input id="xe" type="email" class="form-control" v-model.trim="form.email" required maxlength="120"></div>
          <div class="col-md-4"><label class="form-label" for="xp">Phone</label>
            <input id="xp" type="tel" class="form-control" v-model.trim="form.phone" pattern="[0-9+\\- ]{7,15}" title="7 to 15 digits"></div>
          <div class="col-md-4"><label class="form-label" for="xd">Department *</label>
            <input id="xd" class="form-control" v-model.trim="form.department" required maxlength="100"></div>
          <div class="col-md-4"><label class="form-label" for="xg">Designation</label>
            <input id="xg" class="form-control" v-model.trim="form.designation" maxlength="100"></div>
          <div class="col-md-4"><label class="form-label" for="xw">{{ form.id ? 'New password (optional)' : 'Password *' }}</label>
            <input id="xw" type="password" class="form-control" v-model="form.password" :required="!form.id" minlength="8" autocomplete="new-password"></div>
          <div class="col-12" v-if="form.id">
            <div class="form-check form-switch">
              <input class="form-check-input" type="checkbox" id="xa" v-model="form.is_active">
              <label class="form-check-label" for="xa">Active (inactive examiners cannot log in)</label>
            </div>
          </div>
        </div>
      </div>
      <div class="card-footer bg-white text-end">
        <button type="button" class="btn btn-light me-2" @click="form = null">Cancel</button>
        <button class="btn btn-primary" :disabled="busy">Save examiner</button>
      </div>
    </form>

    <div class="card"><div class="card-body">
      <input class="form-control mb-3" type="search" v-model.trim="q" placeholder="Search name, email or department" aria-label="Search examiners" @input="onSearch">
      <loading-block :loading="loading" :error="error">
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Name</th><th>Email</th><th>Department</th><th>Assigned examinations</th><th>Slots</th><th>Booked</th><th>Evaluated</th><th>Status</th><th></th></tr></thead>
            <tbody>
              <tr v-for="e in examiners" :key="e.id">
                <td class="fw-semibold">{{ e.name }}<div class="small text-muted">{{ e.designation }}</div></td>
                <td>{{ e.email }}<div class="small text-muted">{{ e.phone }}</div></td>
                <td>{{ e.department }}</td>
                <td class="wrap small">{{ e.assigned_exams.map(x => x.name).join(', ') || '-' }}</td>
                <td>{{ e.slots }}</td><td>{{ e.booked }}</td><td>{{ e.evaluated }}</td>
                <td><status-badge :status="e.status"></status-badge></td>
                <td class="text-end">
                  <router-link class="btn btn-sm btn-outline-secondary me-1" :to="'/admin/slots?examiner_id=' + e.id">Slots</router-link>
                  <button class="btn btn-sm btn-outline-primary" @click="edit(e)">Edit</button>
                </td>
              </tr>
              <tr v-if="!examiners.length"><td colspan="9" class="text-center text-muted py-3">No examiners found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </loading-block>
    </div></div>
  </div>`,
  data() {
    return { examiners: [], q: this.$route.query.q || '', form: null, page: 1, pagination: null };
  },
  created() {
    this.onSearch = debounce(this.reload, 300);
  },
  mounted() {
    this.load();
  },
  methods: {
    load() {
      return this.fetchData(
        () => adminApi.examiners({ q: this.q, page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.examiners = data.examiners; this.pagination = data.pagination; },
      );
    },
    reload() {
      this.page = 1;
      this.load();
    },
    goToPage(page) {
      this.page = page;
      this.load();
    },
    edit(examiner) {
      this.form = { ...EMPTY_EXAMINER, ...(examiner || {}), password: '' };
      if (!this.form.phone) this.form.phone = '';
      window.scrollTo(0, 0);
    },
    async save() {
      const { id, name, email, phone, department, designation, password, is_active } = this.form;
      const examiner = { name, email, phone, department, designation, password, is_active };
      const data = await this.runAction(() => (id ? adminApi.updateExaminer(id, examiner) : adminApi.createExaminer(examiner)));
      if (!data) return;
      this.form = null;
      this.load();
    },
  },
};

export const AdminStudents = {
  mixins: [loader, actions],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">Students</h3>
    <p class="text-muted small">Registered students. Deactivated students cannot log in.</p>
    <div class="card"><div class="card-body">
      <div class="row g-2 mb-3">
        <div class="col-md-6"><input class="form-control" type="search" v-model.trim="q" placeholder="Search name, email, roll number or program" aria-label="Search students" @input="onSearch"></div>
        <div class="col-6 col-md-3">
          <select class="form-select" v-model="status" @change="reload" aria-label="Filter by status">
            <option value="">All students</option><option>Active</option><option>Inactive</option>
          </select>
        </div>
        <div class="col-6 col-md-3">
          <select class="form-select" v-model="sort" @change="reload" aria-label="Sort students">
            <option value="name">Sort: name</option><option value="roll_number">Sort: roll number</option>
            <option value="-created_at">Sort: newest first</option>
          </select>
        </div>
      </div>
      <loading-block :loading="loading" :error="error">
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Name</th><th>Roll number</th><th>Email</th><th>Program</th><th>Bookings</th><th>Registered</th><th>Status</th><th></th></tr></thead>
            <tbody>
              <tr v-for="s in students" :key="s.id">
                <td class="fw-semibold"><router-link :to="'/admin/students/' + s.id">{{ s.name }}</router-link></td>
                <td>{{ s.roll_number }}</td><td>{{ s.email }}</td><td>{{ s.program || '-' }}</td>
                <td>{{ s.booking_count }}</td><td>{{ formatDate(s.created_at) }}</td>
                <td><status-badge :status="s.is_active ? 'Active' : 'Inactive'"></status-badge></td>
                <td class="text-end">
                  <button class="btn btn-sm" :class="s.is_active ? 'btn-outline-danger' : 'btn-outline-success'" :disabled="busy" @click="toggle(s)">
                    {{ s.is_active ? 'Deactivate' : 'Activate' }}</button>
                </td>
              </tr>
              <tr v-if="!students.length"><td colspan="8" class="text-center text-muted py-3">No students found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </loading-block>
    </div></div>
  </div>`,
  data() {
    return { students: [], q: '', status: '', sort: 'name', page: 1, pagination: null };
  },
  created() {
    this.onSearch = debounce(this.reload, 300);
  },
  mounted() {
    this.load();
  },
  methods: {
    formatDate,
    load() {
      return this.fetchData(
        () => adminApi.students({ q: this.q, status: this.status, sort: this.sort, page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.students = data.students; this.pagination = data.pagination; },
      );
    },
    reload() {
      this.page = 1;
      this.load();
    },
    goToPage(page) {
      this.page = page;
      this.load();
    },
    async toggle(student) {
      if (student.is_active && !confirm(`Deactivate ${student.name}? They will not be able to log in.`)) return;
      if (await this.runAction(() => adminApi.setStudentActive(student.id, !student.is_active))) this.load();
    },
  },
};

export const AdminStudentDetail = {
  mixins: [loader],
  template: `
  <div class="container py-4">
    <router-link to="/admin/students" class="small">&larr; All students</router-link>
    <loading-block :loading="loading" :error="error">
      <div class="card my-3"><div class="card-body">
        <h4 class="mb-1">{{ student.name }} <status-badge :status="student.is_active ? 'Active' : 'Inactive'"></status-badge></h4>
        <div class="text-muted">{{ student.roll_number }} &middot; {{ student.email }} &middot; {{ student.phone || 'no phone' }} &middot; {{ student.program || 'no program' }}</div>
        <div class="small text-muted">Registered {{ formatDateTime(student.created_at) }}</div>
      </div></div>
      <div class="card"><div class="card-body">
        <h6>Examination history</h6>
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Examination</th><th>Course</th><th>Slot</th><th>Examiner</th><th>Booking</th><th>Marks</th><th>Result</th></tr></thead>
            <tbody>
              <tr v-for="b in bookings" :key="b.id" role="button" @click="$router.push('/admin/bookings/' + b.id)">
                <td>{{ b.exam_name }}</td><td>{{ b.course_code }}</td><td>{{ b.slot.label }}</td><td>{{ b.slot.examiner_name }}</td>
                <td><status-badge :status="b.status"></status-badge></td>
                <td>{{ b.evaluation ? marks(b.evaluation.total_marks) + ' / ' + b.max_marks : '-' }}</td>
                <td><status-badge v-if="b.evaluation" :status="b.evaluation.status"></status-badge></td>
              </tr>
              <tr v-if="!bookings.length"><td colspan="7" class="text-muted text-center py-3">No bookings yet.</td></tr>
            </tbody>
          </table>
        </div>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return { student: null, bookings: [] };
  },
  mounted() {
    this.fetchData(() => adminApi.student(this.$route.params.id), (data) => {
      this.student = data.student;
      this.bookings = data.bookings;
    });
  },
  methods: { formatDateTime, marks },
};
