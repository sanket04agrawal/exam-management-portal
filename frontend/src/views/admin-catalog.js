// Admin: courses (create/update/remove), examinations list and examination form.
import { adminApi, authApi } from '../api/index.js';
import { PAGE_SIZE, debounce, formatDate } from '../helpers.js';
import { actions, loader } from '../mixins.js';
import { notify } from '../store.js';

const EMPTY_COURSE = { id: null, code: '', name: '', description: '', credits: '', status: 'Active' };

export const AdminCourses = {
  mixins: [loader, actions],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
      <div><h3 class="page-title">Courses</h3><div class="text-muted small">Courses under which examinations are conducted</div></div>
      <button class="btn btn-primary" @click="edit(null)" v-if="!form">+ New course</button>
    </div>

    <form v-if="form" class="card mb-3" @submit.prevent="save">
      <div class="card-body">
        <h6>{{ form.id ? 'Edit course' : 'New course' }}</h6>
        <div class="row g-3">
          <div class="col-md-3">
            <label class="form-label" for="ccode">Course code *</label>
            <input id="ccode" class="form-control text-uppercase" v-model.trim="form.code" required maxlength="20" pattern="[A-Za-z0-9\\-]+" title="Letters, digits and -">
          </div>
          <div class="col-md-5">
            <label class="form-label" for="cname">Course name *</label>
            <input id="cname" class="form-control" v-model.trim="form.name" required maxlength="150">
          </div>
          <div class="col-6 col-md-2">
            <label class="form-label" for="ccred">Credits</label>
            <input id="ccred" type="number" class="form-control" v-model="form.credits" min="1" max="20">
          </div>
          <div class="col-6 col-md-2">
            <label class="form-label" for="cstat">Status *</label>
            <select id="cstat" class="form-select" v-model="form.status" required>
              <option v-for="s in statuses" :key="s">{{ s }}</option>
            </select>
          </div>
          <div class="col-12">
            <label class="form-label" for="cdesc">Description</label>
            <textarea id="cdesc" class="form-control" rows="2" v-model.trim="form.description" maxlength="1000"></textarea>
          </div>
        </div>
      </div>
      <div class="card-footer bg-white text-end">
        <button type="button" class="btn btn-light me-2" @click="form = null">Cancel</button>
        <button class="btn btn-primary" :disabled="busy">Save course</button>
      </div>
    </form>

    <div class="card"><div class="card-body">
      <div class="row g-2 mb-3">
        <div class="col-md-6"><input class="form-control" type="search" v-model.trim="q" placeholder="Search by code or name" aria-label="Search courses" @input="onSearch"></div>
        <div class="col-md-3">
          <select class="form-select" v-model="status" @change="reload" aria-label="Filter by status">
            <option value="">All statuses</option><option v-for="s in statuses" :key="s">{{ s }}</option>
          </select>
        </div>
      </div>
      <loading-block :loading="loading" :error="error">
        <div class="table-responsive">
          <table class="table table-hover table-sm mb-0">
            <thead><tr><th>Code</th><th>Name</th><th>Credits</th><th>Examinations</th><th>Status</th><th class="text-end">Actions</th></tr></thead>
            <tbody>
              <tr v-for="c in courses" :key="c.id">
                <td class="fw-semibold">{{ c.code }}</td>
                <td class="wrap">{{ c.name }}<div class="small text-muted">{{ c.description }}</div></td>
                <td>{{ c.credits || '-' }}</td>
                <td><router-link :to="'/admin/exams?course_id=' + c.id">{{ c.exam_count }}</router-link></td>
                <td><status-badge :status="c.status"></status-badge></td>
                <td class="text-end">
                  <button class="btn btn-sm btn-outline-primary me-1" @click="edit(c)">Edit</button>
                  <button class="btn btn-sm btn-outline-danger" @click="remove(c)">Delete</button>
                </td>
              </tr>
              <tr v-if="!courses.length"><td colspan="6" class="text-center text-muted py-3">No courses found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </loading-block>
    </div></div>
  </div>`,
  data() {
    return { courses: [], q: '', status: '', form: null, page: 1, pagination: null, statuses: ['Active', 'Inactive'] };
  },
  created() {
    this.onSearch = debounce(this.reload, 300);
  },
  mounted() {
    authApi.meta().then((meta) => { this.statuses = meta.course_statuses; }).catch(() => {});
    this.load();
  },
  methods: {
    load() {
      return this.fetchData(
        () => adminApi.courses({ q: this.q, status: this.status, page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.courses = data.courses; this.pagination = data.pagination; },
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
    edit(course) {
      this.form = { ...EMPTY_COURSE, ...(course || {}) };
      if (this.form.credits === null) this.form.credits = '';
      window.scrollTo(0, 0);
    },
    async save() {
      const { id, code, name, description, credits, status } = this.form;
      const course = { code, name, description, credits, status };
      const data = await this.runAction(() => (id ? adminApi.updateCourse(id, course) : adminApi.createCourse(course)));
      if (!data) return;
      this.form = null;
      this.load();
    },
    async remove(course) {
      if (!confirm(`Delete course ${course.code}?`)) return;
      if (await this.runAction(() => adminApi.deleteCourse(course.id))) this.load();
    },
  },
};

export const AdminExams = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
      <div><h3 class="page-title">Examinations</h3><div class="text-muted small">Create, configure and track every examination</div></div>
      <router-link class="btn btn-primary" to="/admin/exams/new">+ New examination</router-link>
    </div>
    <div class="card"><div class="card-body">
      <div class="row g-2 mb-3">
        <div class="col-md-4"><input class="form-control" type="search" v-model.trim="filters.q" placeholder="Search name or course" aria-label="Search examinations" @input="onSearch"></div>
        <div class="col-6 col-md-3">
          <select class="form-select" v-model="filters.course_id" @change="reload" aria-label="Filter by course">
            <option value="">All courses</option>
            <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} - {{ c.name }}</option>
          </select>
        </div>
        <div class="col-6 col-md-2">
          <select class="form-select" v-model="filters.exam_type" @change="reload" aria-label="Filter by type">
            <option value="">All types</option><option v-for="t in meta.exam_types" :key="t">{{ t }}</option>
          </select>
        </div>
        <div class="col-md-3">
          <select class="form-select" v-model="filters.status" @change="reload" aria-label="Filter by status">
            <option value="">All statuses</option><option v-for="s in meta.exam_statuses" :key="s">{{ s }}</option>
          </select>
        </div>
      </div>
      <loading-block :loading="loading" :error="error">
        <div class="table-responsive">
          <table class="table table-hover table-sm mb-0">
            <thead><tr><th>Examination</th><th>Course</th><th>Type</th><th>Status</th><th>Slot creation</th><th>Booking</th>
              <th>Examiners</th><th>Slots</th><th>Bookings</th><th>Results</th></tr></thead>
            <tbody>
              <tr v-for="e in exams" :key="e.id" role="button" @click="$router.push('/admin/exams/' + e.id)">
                <td class="fw-semibold">{{ e.name }}</td><td>{{ e.course_code }}</td><td>{{ e.exam_type }}</td>
                <td><status-badge :status="e.status"></status-badge></td>
                <td>{{ formatDate(e.slot_creation_start) }} - {{ formatDate(e.slot_creation_end) }}</td>
                <td>{{ formatDate(e.booking_start) }} - {{ formatDate(e.booking_end) }}</td>
                <td>{{ e.examiners.length }}</td><td>{{ e.slot_count }}</td><td>{{ e.booking_count }}</td>
                <td><span class="badge" :class="e.results_published ? 'text-bg-success' : 'text-bg-light'">{{ e.results_published ? 'Published' : '-' }}</span></td>
              </tr>
              <tr v-if="!exams.length"><td colspan="10" class="text-center text-muted py-3">No examinations found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </loading-block>
    </div></div>
  </div>`,
  data() {
    return {
      exams: [], courses: [], meta: { exam_types: [], exam_statuses: [] },
      filters: { q: '', course_id: this.$route.query.course_id || '', exam_type: '', status: this.$route.query.status || '' },
      page: 1, pagination: null,
    };
  },
  created() {
    this.onSearch = debounce(this.reload, 300);
  },
  mounted() {
    // Dropdown options load in the background; the list does not wait for them
    authApi.meta().then((meta) => { this.meta = meta; }).catch(() => {});
    adminApi.courses().then((data) => { this.courses = data.courses; }).catch(() => {});
    this.load();
  },
  methods: {
    formatDate,
    load() {
      return this.fetchData(
        () => adminApi.exams({ ...this.filters, page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.exams = data.exams; this.pagination = data.pagination; },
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
  },
};

export const AdminExamForm = {
  mixins: [loader, actions],
  template: `
  <div class="container py-4" style="max-width: 900px;">
    <router-link :to="examId ? '/admin/exams/' + examId : '/admin/exams'" class="small">&larr; Back</router-link>
    <h3 class="page-title mt-2">{{ examId ? 'Edit examination' : 'New examination' }}</h3>
    <p class="text-muted small">New examinations start as <b>Draft</b>. Add rubrics and examiners, then open slot creation.</p>
    <loading-block :loading="loading" :error="error">
      <form class="card" @submit.prevent="save">
        <div class="card-body">
          <div class="row g-3">
            <div class="col-md-6">
              <label class="form-label" for="ecourse">Course *</label>
              <select id="ecourse" class="form-select" v-model="form.course_id" required>
                <option value="" disabled>Choose a course</option>
                <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} - {{ c.name }}{{ c.status === 'Inactive' ? ' (inactive)' : '' }}</option>
              </select>
            </div>
            <div class="col-md-6">
              <label class="form-label" for="ename">Examination name *</label>
              <input id="ename" class="form-control" v-model.trim="form.name" required maxlength="150">
            </div>
            <div class="col-md-4">
              <label class="form-label" for="etype">Examination type *</label>
              <select id="etype" class="form-select" v-model="form.exam_type" required>
                <option v-for="t in examTypes" :key="t">{{ t }}</option>
              </select>
            </div>
            <div class="col-6 col-md-4">
              <label class="form-label" for="edur">Duration (minutes) *</label>
              <input id="edur" type="number" class="form-control" v-model.number="form.duration_minutes" required min="5" max="600">
            </div>
            <div class="col-6 col-md-4">
              <label class="form-label" for="emax">Maximum marks *</label>
              <input id="emax" type="number" class="form-control" v-model.number="form.max_marks" required min="1" max="1000">
            </div>
            <div class="col-12">
              <label class="form-label" for="edesc">Description</label>
              <textarea id="edesc" class="form-control" rows="2" v-model.trim="form.description" maxlength="1000"></textarea>
            </div>
            <div class="col-12">
              <label class="form-label" for="einst">Instructions for students <span class="text-muted small">(included in the daily reminder)</span></label>
              <textarea id="einst" class="form-control" rows="2" v-model.trim="form.instructions" maxlength="1000"></textarea>
            </div>
          </div>
          <h6 class="mt-4">Examination timeline</h6>
          <div class="row g-3">
            <div class="col-6 col-md-3">
              <label class="form-label small" for="d1">Slot creation start *</label>
              <input id="d1" type="date" class="form-control" v-model="form.slot_creation_start" required>
            </div>
            <div class="col-6 col-md-3">
              <label class="form-label small" for="d2">Slot creation end *</label>
              <input id="d2" type="date" class="form-control" v-model="form.slot_creation_end" required :min="form.slot_creation_start">
            </div>
            <div class="col-6 col-md-3">
              <label class="form-label small" for="d3">Booking start *</label>
              <input id="d3" type="date" class="form-control" v-model="form.booking_start" required :min="form.slot_creation_end">
            </div>
            <div class="col-6 col-md-3">
              <label class="form-label small" for="d4">Booking end *</label>
              <input id="d4" type="date" class="form-control" v-model="form.booking_end" required :min="form.booking_start">
            </div>
          </div>
          <div v-if="formError" class="alert alert-danger py-2 mt-3 mb-0">{{ formError }}</div>
        </div>
        <div class="card-footer bg-white text-end">
          <button class="btn btn-primary" :disabled="busy">{{ examId ? 'Save changes' : 'Create examination' }}</button>
        </div>
      </form>
    </loading-block>
  </div>`,
  data() {
    return {
      examId: this.$route.params.id || null,
      courses: [], examTypes: [], formError: '',
      form: {
        course_id: '', name: '', exam_type: 'Viva', duration_minutes: 20, max_marks: 100, description: '',
        instructions: '', slot_creation_start: '', slot_creation_end: '', booking_start: '', booking_end: '',
      },
    };
  },
  mounted() {
    this.fetchData(
      () => Promise.all([authApi.meta(), adminApi.courses(), this.examId ? adminApi.exam(this.examId) : null]),
      ([meta, courses, detail]) => {
        this.examTypes = meta.exam_types;
        this.courses = courses.courses;
        if (detail) Object.keys(this.form).forEach((key) => { this.form[key] = detail.exam[key] ?? ''; });
      },
    );
  },
  methods: {
    async save() {
      // Frontend check of the timeline order (the API checks it again)
      const f = this.form;
      if (f.slot_creation_end < f.slot_creation_start || f.booking_start < f.slot_creation_end || f.booking_end < f.booking_start) {
        this.formError = 'Dates must be in order: slot creation start <= end <= booking start <= booking end.';
        return;
      }
      this.formError = '';
      this.busy = true;
      try {
        const data = this.examId ? await adminApi.updateExam(this.examId, f) : await adminApi.createExam(f);
        notify(data.message);
        this.$router.push(`/admin/exams/${data.exam.id}`);
      } catch (e) {
        this.formError = e.message; // shown inside the form, next to the fields
      } finally {
        this.busy = false;
      }
    },
  },
};
