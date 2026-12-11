// Admin: all examiner slots, all bookings and one booking (history + reschedule / reassign).
import { adminApi, authApi } from '../api/index.js';
import { PAGE_SIZE, debounce, formatDate, formatDateTime, marks } from '../helpers.js';
import { actions, loader } from '../mixins.js';
import { notify } from '../store.js';

export const AdminSlots = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">Examiner Slots</h3>
    <p class="text-muted small">Every slot created by examiners. Open an examination to reschedule a slot or change its examiner.</p>
    <div class="card"><div class="card-body">
      <div class="row g-2 mb-3">
        <div class="col-md-4">
          <select class="form-select" v-model="filters.exam_id" @change="reload" aria-label="Filter by examination">
            <option value="">All examinations</option>
            <option v-for="e in exams" :key="e.id" :value="e.id">{{ e.name }} ({{ e.course_code }})</option>
          </select>
        </div>
        <div class="col-md-3">
          <select class="form-select" v-model="filters.examiner_id" @change="reload" aria-label="Filter by examiner">
            <option value="">All examiners</option>
            <option v-for="e in examiners" :key="e.id" :value="e.id">{{ e.name }}</option>
          </select>
        </div>
        <div class="col-6 col-md-2">
          <select class="form-select" v-model="filters.status" @change="reload" aria-label="Filter by status">
            <option value="">All statuses</option><option v-for="s in statuses" :key="s">{{ s }}</option>
          </select>
        </div>
        <div class="col-6 col-md-3"><input type="date" class="form-control" v-model="filters.date" @change="reload" aria-label="Filter by date"></div>
      </div>
      <loading-block :loading="loading" :error="error">
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Date & time</th><th>Examination</th><th>Examiner</th><th>Venue / link</th><th>Capacity</th><th>Booked</th><th>Seats left</th><th>Status</th></tr></thead>
            <tbody>
              <tr v-for="s in slots" :key="s.id" role="button" @click="$router.push('/admin/exams/' + s.exam_id)">
                <td>{{ s.label }}</td><td>{{ s.exam_name }} <span class="text-muted small">{{ s.course_code }}</span></td>
                <td>{{ s.examiner_name }}</td><td class="small">{{ s.venue || s.meeting_link }}</td>
                <td>{{ s.capacity }}</td><td>{{ s.booked_count }}</td><td>{{ s.available_seats }}</td>
                <td><status-badge :status="s.status"></status-badge></td>
              </tr>
              <tr v-if="!slots.length"><td colspan="8" class="text-center text-muted py-3">No slots found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </loading-block>
    </div></div>
  </div>`,
  data() {
    return {
      slots: [], exams: [], examiners: [], statuses: [],
      filters: { exam_id: '', examiner_id: this.$route.query.examiner_id || '', status: '', date: '' },
      page: 1, pagination: null,
    };
  },
  mounted() {
    // Dropdown options load in the background; the list does not wait for them
    authApi.meta().then((meta) => { this.statuses = meta.slot_statuses; }).catch(() => {});
    adminApi.exams().then((data) => { this.exams = data.exams; }).catch(() => {});
    adminApi.examiners().then((data) => { this.examiners = data.examiners; }).catch(() => {});
    this.load();
  },
  methods: {
    load() {
      return this.fetchData(
        () => adminApi.slots({ ...this.filters, page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.slots = data.slots; this.pagination = data.pagination; },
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

export const AdminBookings = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">Bookings</h3>
    <p class="text-muted small">All bookings, including cancelled ones. Click a booking to reschedule it or see its history.</p>
    <div class="card"><div class="card-body">
      <div class="row g-2 mb-3">
        <div class="col-md-4"><input class="form-control" type="search" v-model.trim="filters.q" placeholder="Student name, email, roll no. or exam" aria-label="Search bookings" @input="onSearch"></div>
        <div class="col-md-3">
          <select class="form-select" v-model="filters.exam_id" @change="reload" aria-label="Filter by examination">
            <option value="">All examinations</option>
            <option v-for="e in exams" :key="e.id" :value="e.id">{{ e.name }} ({{ e.course_code }})</option>
          </select>
        </div>
        <div class="col-6 col-md-2">
          <select class="form-select" v-model="filters.status" @change="reload" aria-label="Filter by status">
            <option value="">All statuses</option><option v-for="s in statuses" :key="s">{{ s }}</option>
          </select>
        </div>
        <div class="col-6 col-md-3">
          <select class="form-select" v-model="filters.sort" @change="reload" aria-label="Sort bookings">
            <option value="-booked_at">Newest bookings first</option><option value="booked_at">Oldest bookings first</option>
            <option value="slot_date">Exam date (earliest)</option><option value="-slot_date">Exam date (latest)</option>
            <option value="student">Student name</option>
          </select>
        </div>
      </div>
      <loading-block :loading="loading" :error="error">
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>#</th><th>Student</th><th>Roll no.</th><th>Examination</th><th>Slot</th><th>Examiner</th><th>Status</th><th>Booked at</th></tr></thead>
            <tbody>
              <tr v-for="b in bookings" :key="b.id" role="button" @click="$router.push('/admin/bookings/' + b.id)">
                <td>{{ b.id }}</td><td>{{ b.student_name }}</td><td>{{ b.roll_number }}</td>
                <td>{{ b.exam_name }} <span class="text-muted small">{{ b.course_code }}</span></td>
                <td>{{ b.slot.label }}</td><td>{{ b.slot.examiner_name }}</td>
                <td><status-badge :status="b.status"></status-badge></td><td>{{ formatDateTime(b.booked_at) }}</td>
              </tr>
              <tr v-if="!bookings.length"><td colspan="8" class="text-center text-muted py-3">No bookings found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </loading-block>
    </div></div>
  </div>`,
  data() {
    return {
      bookings: [], exams: [], statuses: [],
      filters: { q: '', exam_id: this.$route.query.exam_id || '', status: '', sort: '-booked_at' },
      page: 1, pagination: null,
    };
  },
  created() {
    this.onSearch = debounce(this.reload, 300);
  },
  mounted() {
    authApi.meta().then((meta) => { this.statuses = meta.booking_statuses; }).catch(() => {});
    adminApi.exams().then((data) => { this.exams = data.exams; }).catch(() => {});
    this.load();
  },
  methods: {
    formatDateTime,
    load() {
      return this.fetchData(
        () => adminApi.bookings({ ...this.filters, page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.bookings = data.bookings; this.pagination = data.pagination; },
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

export const AdminBookingDetail = {
  mixins: [loader, actions],
  template: `
  <div class="container py-4" style="max-width: 980px;">
    <router-link to="/admin/bookings" class="small">&larr; All bookings</router-link>
    <loading-block :loading="loading" :error="error">
      <div class="card my-3"><div class="card-body">
        <div class="d-flex flex-wrap justify-content-between gap-2">
          <div>
            <h4 class="mb-1">Booking #{{ b.id }} <status-badge :status="b.status"></status-badge></h4>
            <div><router-link :to="'/admin/students/' + b.student_id">{{ b.student_name }}</router-link> ({{ b.roll_number }}, {{ b.student_email }})</div>
            <div><router-link :to="'/admin/exams/' + b.exam_id">{{ b.exam_name }}</router-link> - {{ b.course_code }} {{ b.course_name }}</div>
            <div class="text-muted">{{ b.slot.label }} with {{ b.slot.examiner_name }} &middot; {{ b.slot.venue || b.slot.meeting_link }}</div>
          </div>
        </div>
      </div></div>

      <div class="row g-3">
        <div class="col-lg-6">
          <div class="card h-100"><div class="card-body">
            <h6>Reschedule / reassign examiner</h6>
            <p class="small text-muted">Move this student to another slot of the same examination. Choosing a slot of a different examiner reassigns the student to that examiner.</p>
            <div v-if="b.status !== 'Booked'" class="alert alert-secondary py-2 small mb-0">Only active (Booked) bookings can be rescheduled.</div>
            <form v-else-if="b.slot_options.length" @submit.prevent="reschedule">
              <select class="form-select mb-2" v-model="newSlot" required>
                <option value="" disabled>Choose a new slot</option>
                <option v-for="s in b.slot_options" :key="s.id" :value="s.id">{{ s.label }} - {{ s.examiner_name }} ({{ s.available_seats }} seat(s) left)</option>
              </select>
              <button class="btn btn-primary btn-sm" :disabled="busy">Move student</button>
            </form>
            <div v-else class="alert alert-warning py-2 small mb-0">No other slot with free seats is available for this examination.</div>
          </div></div>
        </div>
        <div class="col-lg-6">
          <div class="card h-100"><div class="card-body">
            <h6>Evaluation</h6>
            <div v-if="!b.evaluation" class="text-muted small">Not evaluated yet.</div>
            <div v-else>
              <div class="fs-4 fw-bold">{{ marks(b.evaluation.total_marks) }} / {{ b.max_marks }} <status-badge :status="b.evaluation.status"></status-badge></div>
              <div class="small text-muted mb-2">by {{ b.evaluation.examiner_name }}, {{ formatDateTime(b.evaluation.evaluated_at) }}</div>
              <table class="table table-sm small">
                <tbody>
                <tr v-for="s in b.evaluation.scores" :key="s.rubric_id"><td>{{ s.criterion }} ({{ s.weightage }}%)</td><td class="text-end">{{ s.marks }} / {{ s.max_marks }}</td></tr>
                </tbody>
              </table>
              <div class="small"><b>Remarks:</b> {{ b.evaluation.remarks }}</div>
            </div>
          </div></div>
        </div>
      </div>

      <div class="card mt-3"><div class="card-body">
        <h6>Complete history</h6>
        <ul class="list-group list-group-flush small">
          <li class="list-group-item px-0" v-for="log in b.logs" :key="log.id">
            <b>{{ log.action }}</b> - {{ log.details }}
            <div class="text-muted">{{ formatDateTime(log.created_at) }} by {{ log.actor }} ({{ log.actor_role }})</div>
          </li>
        </ul>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return { b: null, newSlot: '' };
  },
  mounted() {
    this.load();
  },
  methods: {
    formatDate, formatDateTime, marks,
    load() {
      return this.fetchData(() => adminApi.booking(this.$route.params.id), (data) => { this.b = data.booking; });
    },
    async reschedule() {
      const data = await this.runAction(() => adminApi.rescheduleBooking(this.b.id, this.newSlot), { quiet: true });
      if (!data) return;
      notify(`${data.message} The student has been emailed.`);
      this.newSlot = '';
      await this.load();
    },
  },
};
