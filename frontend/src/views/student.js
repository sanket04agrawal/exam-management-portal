// Student pages: dashboard (+ CSV export), search & book examinations, bookings, results, scorecard.
import { authApi, studentApi } from '../api/index.js';
import { PAGE_SIZE, debounce, formatDate, formatDateTime, marks } from '../helpers.js';
import { actions, loader } from '../mixins.js';
import { notify, store } from '../store.js';

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export const StudentDashboard = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
      <div><h3 class="page-title">Hello, {{ me.name }}</h3><div class="text-muted small">{{ me.roll_number }} &middot; {{ me.program }}</div></div>
      <div class="d-flex flex-wrap gap-2 align-items-center">
        <button class="btn btn-outline-primary" :disabled="exporting" @click="startExport">
          <span v-if="exporting" class="spinner-border spinner-border-sm me-1"></span>{{ exporting ? 'Preparing CSV...' : 'Export history as CSV' }}</button>
        <button v-if="exportFile" class="btn btn-success" @click="download">Download {{ exportFile.rows }} record(s)</button>
      </div>
    </div>
    <loading-block :loading="loading" :error="error">
      <div class="row g-3 mb-3">
        <div class="col-6 col-md-3"><stat-card label="Examinations to book" :value="data.counts.open_exams"></stat-card></div>
        <div class="col-6 col-md-3"><stat-card label="Upcoming examinations" :value="data.counts.upcoming" colour="success"></stat-card></div>
        <div class="col-6 col-md-3"><stat-card label="My bookings (not cancelled)" :value="data.counts.bookings"></stat-card></div>
        <div class="col-6 col-md-3"><stat-card label="Published results" :value="data.counts.results" colour="success"></stat-card></div>
      </div>
      <div class="row g-3">
        <div class="col-lg-6">
          <div class="card mb-3"><div class="card-body">
            <h6>Upcoming examinations (booked)</h6>
            <div v-for="b in data.upcoming" :key="b.id" class="border rounded p-2 mb-2">
              <div class="d-flex justify-content-between"><b>{{ b.exam_name }}</b><status-badge :status="b.status"></status-badge></div>
              <div class="small">{{ b.slot.label }} with {{ b.slot.examiner_name }}</div>
              <div class="small text-muted">{{ b.slot.venue }} <a v-if="b.slot.meeting_link" :href="b.slot.meeting_link" target="_blank" rel="noopener">Join meeting</a></div>
            </div>
            <div v-if="!data.upcoming.length" class="text-muted small">No upcoming examinations. <router-link to="/student/exams">Book one</router-link>.</div>
          </div></div>
          <div class="card"><div class="card-body">
            <div class="d-flex justify-content-between"><h6>Published results</h6><router-link to="/student/results" class="small">All results</router-link></div>
            <div v-for="r in data.results" :key="r.id" class="d-flex justify-content-between border-bottom py-2">
              <div>{{ r.exam_name }}<div class="small text-muted">{{ r.course_code }}</div></div>
              <div class="text-end"><b>{{ marks(r.total_marks) }} / {{ r.max_marks }}</b><div class="small"><router-link :to="'/student/results/' + r.booking_id">Scorecard</router-link></div></div>
            </div>
            <div v-if="!data.results.length" class="text-muted small">No results published yet.</div>
          </div></div>
        </div>
        <div class="col-lg-6">
          <div class="card mb-3"><div class="card-body">
            <h6>Available examinations</h6>
            <router-link v-for="e in data.available_exams" :key="e.id" :to="'/student/exams/' + e.id" class="d-block border rounded p-2 mb-2 text-decoration-none text-body">
              <b>{{ e.name }}</b> <span class="small text-muted">{{ e.course_code }} &middot; {{ e.exam_type }}</span>
              <div class="small">Book before {{ formatDate(e.booking_end) }}</div>
            </router-link>
            <div v-if="!data.available_exams.length" class="text-muted small">No examination is waiting for your booking right now.</div>
          </div></div>
          <div class="card"><div class="card-body">
            <h6>Available slots</h6>
            <div class="table-responsive">
              <table class="table table-sm mb-0">
                <tbody>
                <tr v-for="s in data.available_slots" :key="s.id">
                  <td>{{ s.exam_name }}</td><td>{{ s.label }}</td><td>{{ s.available_seats }} left</td>
                  <td class="text-end"><router-link class="btn btn-sm btn-primary" :to="'/student/exams/' + s.exam_id">Book</router-link></td>
                </tr>
                </tbody>
              </table>
            </div>
            <div v-if="!data.available_slots.length" class="text-muted small">No free slots right now.</div>
          </div></div>
        </div>
      </div>
    </loading-block>
  </div>`,
  data() {
    return { data: null, exporting: false, exportFile: null, taskId: null };
  },
  computed: {
    // store.user becomes null the moment the user logs out (or the session expires),
    // while this page may still be on screen for a moment
    me() {
      return store.user || {};
    },
  },
  mounted() {
    this.fetchData(() => studentApi.dashboard(), (data) => { this.data = data; });
  },
  beforeUnmount() {
    this.leaving = true; // stop polling the export when the student leaves the page
  },
  methods: {
    formatDate, marks,
    // 1) ask the API to start the Celery job  2) check every second until it finishes  3) alert the student
    async startExport() {
      this.exporting = true;
      this.exportFile = null;
      try {
        const { task_id, message } = await studentApi.startExport();
        notify(message, 'info');
        this.taskId = task_id;
        for (let i = 0; i < 60 && !this.leaving; i++) {
          await wait(1000);
          const status = await studentApi.exportStatus(task_id);
          if (status.state === 'SUCCESS') {
            this.exportFile = status;
            notify(`Your CSV export is ready (${status.rows} records)${status.email_sent ? ' and has been emailed to you' : ''}.`, 'success', 8);
            return;
          }
          if (status.state === 'FAILURE') throw new Error(status.error);
        }
        if (!this.leaving) notify('The export is taking longer than expected. Please try again later.', 'warning');
      } catch (e) {
        notify(e.message, 'danger');
      } finally {
        this.exporting = false;
      }
    },
    async download() {
      try {
        await studentApi.downloadExport(this.taskId, this.exportFile.file);
      } catch (e) {
        notify(e.message, 'danger');
      }
    },
  },
};

export const StudentExams = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">Examinations</h3>
    <p class="text-muted small">Search and filter examinations, then open one to book a slot.</p>
    <div class="card mb-3"><div class="card-body">
      <div class="row g-2">
        <div class="col-md-4"><input class="form-control" type="search" v-model.trim="filters.q" placeholder="Search name or course" aria-label="Search examinations" @input="onSearch"></div>
        <div class="col-md-3">
          <select class="form-select" v-model="filters.course_id" @change="load" aria-label="Filter by course">
            <option value="">All courses</option><option v-for="c in courses" :key="c.id" :value="c.id">{{ c.code }} - {{ c.name }}</option>
          </select>
        </div>
        <div class="col-6 col-md-2">
          <select class="form-select" v-model="filters.exam_type" @change="load" aria-label="Filter by type">
            <option value="">All types</option><option v-for="t in meta.exam_types" :key="t">{{ t }}</option>
          </select>
        </div>
        <div class="col-6 col-md-3">
          <select class="form-select" v-model="filters.status" @change="load" aria-label="Filter by status">
            <option value="">All statuses</option><option v-for="s in statuses" :key="s">{{ s }}</option>
          </select>
        </div>
      </div>
    </div></div>
    <loading-block :loading="loading" :error="error">
      <div class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="e in exams" :key="e.id">
          <div class="card h-100"><div class="card-body">
            <div class="d-flex justify-content-between gap-2"><h5 class="mb-1">{{ e.name }}</h5><status-badge :status="e.status"></status-badge></div>
            <div class="small text-muted mb-2">{{ e.course_code }} - {{ e.course_name }} &middot; {{ e.exam_type }} &middot; {{ e.duration_minutes }} min &middot; {{ e.max_marks }} marks</div>
            <div class="small">Booking: {{ formatDate(e.booking_start) }} - {{ formatDate(e.booking_end) }}
              <span v-if="e.booking_open" class="badge text-bg-success ms-1">Open now</span></div>
            <div v-if="e.my_booking" class="small mt-2">Your booking: <status-badge :status="e.my_booking.status"></status-badge> {{ e.my_booking.slot_label }}</div>
          </div>
          <div class="card-footer bg-white">
            <router-link class="btn btn-sm" :class="e.booking_open && !e.my_booking ? 'btn-primary' : 'btn-outline-secondary'" :to="'/student/exams/' + e.id">
              {{ e.booking_open && !e.my_booking ? 'View slots & book' : 'View details' }}</router-link>
          </div></div>
        </div>
        <div v-if="!exams.length" class="text-muted">No examinations match your search.</div>
      </div>
    </loading-block>
  </div>`,
  data() {
    return {
      exams: [], courses: [], meta: { exam_types: [] }, statuses: [],
      filters: { q: '', course_id: '', exam_type: '', status: '' },
    };
  },
  created() {
    this.onSearch = debounce(this.load, 300);
  },
  mounted() {
    // Students never see Draft examinations, so that status is not offered
    authApi.meta().then((meta) => {
      this.meta = meta;
      this.statuses = meta.exam_statuses.filter((s) => s !== 'Draft');
    }).catch(() => {});
    studentApi.courses().then((data) => { this.courses = data.courses; }).catch(() => {});
    this.load();
  },
  methods: {
    formatDate,
    load() {
      return this.fetchData(() => studentApi.exams(this.filters), (data) => { this.exams = data.exams; });
    },
  },
};

export const StudentExamDetail = {
  mixins: [loader, actions],
  template: `
  <div class="container py-4">
    <router-link to="/student/exams" class="small">&larr; All examinations</router-link>
    <loading-block :loading="loading" :error="error">
      <div class="card my-3"><div class="card-body">
        <div class="d-flex flex-wrap justify-content-between gap-2">
          <div>
            <h3 class="page-title">{{ exam.name }} <status-badge :status="exam.status"></status-badge></h3>
            <div class="text-muted">{{ exam.course_code }} - {{ exam.course_name }} &middot; {{ exam.exam_type }} &middot; {{ exam.duration_minutes }} min &middot; {{ exam.max_marks }} marks</div>
          </div>
          <div class="small text-md-end">Booking period<br><b>{{ formatDate(exam.booking_start) }} - {{ formatDate(exam.booking_end) }}</b></div>
        </div>
        <p class="mt-2 mb-1 small" v-if="exam.description">{{ exam.description }}</p>
        <p class="mb-0 small" v-if="exam.instructions"><b>Instructions:</b> {{ exam.instructions }}</p>
      </div></div>

      <div v-if="exam.my_booking" class="alert alert-primary">
        You have booked this examination: <b>{{ exam.my_booking.slot_label }}</b> ({{ exam.my_booking.status }}).
        <router-link to="/student/bookings">Manage your booking</router-link>
      </div>
      <div v-else-if="!exam.booking_open" class="alert alert-secondary">Booking is not open for this examination right now.</div>

      <div class="row g-3">
        <div class="col-lg-8">
          <h6>Examination schedule</h6>
          <div class="row g-2">
            <div class="col-sm-6" v-for="s in slots" :key="s.id">
              <div class="border rounded p-3 bg-white h-100" :class="{ 'slot-option': bookable(s), selected: selected === s.id, 'opacity-50': !bookable(s) }"
                   @click="bookable(s) && (selected = s.id)">
                <div class="d-flex justify-content-between"><b>{{ s.label }}</b><status-badge :status="s.status"></status-badge></div>
                <div class="small">Examiner: {{ s.examiner_name }}</div>
                <div class="small text-muted">{{ s.venue || 'Online' }}</div>
                <div class="small">{{ s.available_seats }} of {{ s.capacity }} seats left</div>
              </div>
            </div>
            <div v-if="!slots.length" class="text-muted small">No slots have been published yet.</div>
          </div>
          <button v-if="canBook" class="btn btn-primary mt-3" :disabled="!selected || busy" @click="book">
            {{ selected ? 'Book selected slot' : 'Select a slot to book' }}</button>
        </div>
        <div class="col-lg-4">
          <div class="card"><div class="card-body">
            <h6>Evaluation rubric</h6>
            <table class="table table-sm small mb-0">
              <tbody>
              <tr v-for="r in rubrics" :key="r.id"><td>{{ r.criterion }}<div class="text-muted">{{ r.description }}</div></td><td class="text-end">{{ r.weightage }}%</td></tr>
              </tbody>
            </table>
          </div></div>
        </div>
      </div>
    </loading-block>
  </div>`,
  data() {
    return { exam: null, rubrics: [], slots: [], selected: null };
  },
  computed: {
    canBook() {
      return this.exam.booking_open && !this.exam.my_booking;
    },
  },
  mounted() {
    this.load();
  },
  methods: {
    formatDate,
    // The backend decides whether a slot can be booked (seats, status, date)
    bookable(slot) {
      return this.canBook && slot.is_bookable;
    },
    load() {
      return this.fetchData(() => studentApi.exam(this.$route.params.id), (data) => {
        Object.assign(this, { exam: data.exam, rubrics: data.rubrics, slots: data.slots });
      });
    },
    async book() {
      const slot = this.slots.find((s) => s.id === this.selected);
      if (!slot || !confirm(`Book ${this.exam.name} on ${slot.label}?`)) return;
      const data = await this.runAction(() => studentApi.book(this.selected), { quiet: true });
      if (data) {
        notify(`${data.message} A confirmation email is on its way.`, 'success', 6);
        this.$router.push('/student/bookings');
      } else {
        this.selected = null;
        this.load(); // the slot may have just become full
      }
    },
  },
};

export const StudentBookings = {
  mixins: [loader, actions],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">My Bookings</h3>
    <p class="text-muted small">Your complete examination history. Bookings can be cancelled until the booking deadline.</p>
    <ul class="nav nav-pills mb-3">
      <li class="nav-item" v-for="s in tabs" :key="s"><button class="nav-link" :class="{ active: status === s }" @click="setStatus(s)">{{ s || 'All' }}</button></li>
    </ul>
    <loading-block :loading="loading" :error="error">
      <div class="card"><div class="card-body">
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Examination</th><th>Date & time</th><th>Examiner</th><th>Venue / link</th><th>Status</th><th>Booked at</th><th class="text-end">Actions</th></tr></thead>
            <tbody>
              <template v-for="b in bookings" :key="b.id">
                <tr>
                  <td>{{ b.exam_name }}<div class="small text-muted">{{ b.course_code }} &middot; {{ b.exam_type }}</div></td>
                  <td>{{ b.slot.label }}</td><td>{{ b.slot.examiner_name }}</td>
                  <td class="small">{{ b.slot.venue }} <a v-if="b.slot.meeting_link" :href="b.slot.meeting_link" target="_blank" rel="noopener">link</a></td>
                  <td><status-badge :status="b.status"></status-badge>
                    <div v-if="b.status === 'Completed' && !b.result_published" class="small text-muted">Awaiting result</div></td>
                  <td>{{ formatDateTime(b.booked_at) }}</td>
                  <td class="text-end">
                    <router-link v-if="b.result_published" class="btn btn-sm btn-success me-1" :to="'/student/results/' + b.id">Result</router-link>
                    <button v-if="b.can_cancel" class="btn btn-sm btn-outline-danger me-1" :disabled="busy" @click="cancel(b)">Cancel</button>
                    <button class="btn btn-sm btn-outline-secondary" @click="open = open === b.id ? null : b.id">History</button>
                  </td>
                </tr>
                <tr v-if="open === b.id"><td colspan="7" class="bg-light small">
                  <div v-for="log in b.logs" :key="log.id"><b>{{ log.action }}</b> - {{ log.details }} <span class="text-muted">({{ formatDateTime(log.created_at) }}, {{ log.actor }})</span></div>
                </td></tr>
              </template>
              <tr v-if="!bookings.length"><td colspan="7" class="text-center text-muted py-3">No bookings found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return { bookings: [], tabs: ['', 'Booked', 'Completed', 'Cancelled', 'Absent'], status: '', open: null, page: 1, pagination: null };
  },
  mounted() {
    authApi.meta().then((meta) => { this.tabs = ['', ...meta.booking_statuses]; }).catch(() => {});
    this.load();
  },
  methods: {
    formatDateTime,
    load() {
      return this.fetchData(
        () => studentApi.bookings({ status: this.status, page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.bookings = data.bookings; this.pagination = data.pagination; },
      );
    },
    setStatus(status) {
      this.status = status;
      this.page = 1;
      this.load();
    },
    goToPage(page) {
      this.page = page;
      this.load();
    },
    async cancel(b) {
      if (!confirm(`Cancel your booking for ${b.exam_name} on ${b.slot.label}?`)) return;
      if (await this.runAction(() => studentApi.cancelBooking(b.id))) this.load();
    },
  },
};

export const StudentResults = {
  mixins: [loader],
  template: `
  <div class="container py-4">
    <h3 class="page-title">My Results</h3>
    <p class="text-muted small">Results appear here after the admin publishes them.</p>
    <loading-block :loading="loading" :error="error">
      <div class="card mb-3" v-for="r in results" :key="r.id"><div class="card-body">
        <div class="d-flex flex-wrap justify-content-between gap-2">
          <div><h5 class="mb-0">{{ r.exam_name }}</h5><div class="small text-muted">{{ r.course_code }} - {{ r.course_name }} &middot; {{ r.exam_type }} &middot; {{ r.slot_label }}</div></div>
          <div class="text-end"><div class="fs-4 fw-bold">{{ marks(r.total_marks) }} / {{ r.max_marks }}</div><div class="small text-muted">{{ r.percentage }}%</div></div>
        </div>
        <div class="progress my-2" role="progressbar" :aria-valuenow="r.percentage" aria-valuemin="0" aria-valuemax="100" style="height: 6px;">
          <div class="progress-bar" :style="{ width: r.percentage + '%' }"></div>
        </div>
        <div class="small mb-2"><b>Examiner feedback ({{ r.examiner_name }}):</b> {{ r.remarks }}</div>
        <router-link class="btn btn-sm btn-outline-primary" :to="'/student/results/' + r.booking_id">View scorecard</router-link>
      </div></div>
      <div v-if="!results.length" class="text-muted">No results published yet.</div>
    </loading-block>
  </div>`,
  data() {
    return { results: [] };
  },
  mounted() {
    this.fetchData(() => studentApi.results(), (data) => { this.results = data.results; });
  },
  methods: { marks },
};

export const StudentScorecard = {
  mixins: [loader],
  template: `
  <div class="container py-4" style="max-width: 760px;">
    <div class="d-flex justify-content-between mb-3 no-print">
      <router-link to="/student/results" class="small">&larr; My results</router-link>
      <button class="btn btn-primary btn-sm" @click="print">Download / Print scorecard</button>
    </div>
    <loading-block :loading="loading" :error="error">
      <div class="card"><div class="card-body p-4">
        <div class="text-center border-bottom pb-3 mb-3">
          <h4 class="mb-0">Examination Scorecard</h4>
          <div class="text-muted small">Examination Management Portal</div>
        </div>
        <div class="row small mb-3">
          <div class="col-6"><b>Student:</b> {{ student.name }}<br><b>Roll number:</b> {{ student.roll_number }}<br><b>Program:</b> {{ student.program || '-' }}</div>
          <div class="col-6"><b>Examination:</b> {{ result.exam_name }} ({{ result.exam_type }})<br><b>Course:</b> {{ result.course_code }} - {{ result.course_name }}<br>
            <b>Date:</b> {{ result.slot_label }}<br><b>Examiner:</b> {{ result.examiner_name }}</div>
        </div>
        <table class="table table-bordered table-sm">
          <thead class="table-light"><tr><th>Criterion</th><th>Weightage</th><th class="text-end">Marks</th></tr></thead>
          <tbody>
            <tr v-for="s in result.scores" :key="s.rubric_id"><td>{{ s.criterion }}</td><td>{{ s.weightage }}%</td><td class="text-end">{{ s.marks }} / {{ s.max_marks }}</td></tr>
          </tbody>
          <tfoot><tr class="fw-bold"><td colspan="2">Total (weighted)</td><td class="text-end">{{ marks(result.total_marks) }} / {{ result.max_marks }} ({{ result.percentage }}%)</td></tr></tfoot>
        </table>
        <p class="small mb-1"><b>Examiner feedback:</b> {{ result.remarks }}</p>
        <p class="small text-muted mb-0">Evaluated on {{ formatDateTime(result.evaluated_at) }}</p>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return { result: null, student: null };
  },
  mounted() {
    this.fetchData(() => studentApi.scorecard(this.$route.params.id), (data) => {
      this.result = data.result;
      this.student = data.student;
    });
  },
  methods: {
    marks, formatDateTime,
    print() {
      window.print(); // the browser's print dialog can "Save as PDF"
    },
  },
};
