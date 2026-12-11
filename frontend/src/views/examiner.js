// Examiner pages: dashboard, assigned examinations, slots, booked students and evaluation.
import { authApi, examinerApi } from '../api/index.js';
import { PAGE_SIZE, debounce, formatDate, formatDateTime, marks, previewTotal, todayIso } from '../helpers.js';
import { actions, loader } from '../mixins.js';
import { notify } from '../store.js';

export const ExaminerDashboard = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">Examiner Dashboard</h3>
    <p class="text-muted small">Your examinations, slots and pending evaluations</p>
    <loading-block :loading="loading" :error="error">
      <div class="row g-3 mb-3">
        <div class="col-6 col-md-3"><stat-card label="Assigned examinations" :value="data.counts.assigned_exams"></stat-card></div>
        <div class="col-6 col-md-3"><stat-card label="Slots created" :value="data.counts.slots"></stat-card></div>
        <div class="col-6 col-md-3"><stat-card label="Booked students" :value="data.counts.booked_students" colour="success"></stat-card></div>
        <div class="col-6 col-md-3"><stat-card label="Pending evaluations" :value="data.counts.pending_evaluations" colour="warning"></stat-card></div>
      </div>
      <div class="row g-3">
        <div class="col-lg-7">
          <div class="card h-100"><div class="card-body">
            <h6>Assigned examinations</h6>
            <div class="table-responsive">
              <table class="table table-sm table-hover mb-0">
                <thead><tr><th>Examination</th><th>Status</th><th>My slots</th><th>Booked</th><th>Pending</th></tr></thead>
                <tbody>
                  <tr v-for="e in data.exams" :key="e.id" role="button" @click="$router.push('/examiner/exams/' + e.id)">
                    <td>{{ e.name }} <span class="small text-muted">{{ e.course_code }}</span>
                      <span v-if="e.slot_creation_open" class="badge text-bg-info ms-1">Create slots now</span></td>
                    <td><status-badge :status="e.status"></status-badge></td>
                    <td>{{ e.my_slots }}</td><td>{{ e.my_booked }}</td><td>{{ e.my_pending }}</td>
                  </tr>
                  <tr v-if="!data.exams.length"><td colspan="5" class="text-muted text-center py-3">No examinations assigned yet.</td></tr>
                </tbody>
              </table>
            </div>
          </div></div>
        </div>
        <div class="col-lg-5">
          <div class="card mb-3"><div class="card-body">
            <h6>Pending evaluations</h6>
            <div class="list-group list-group-flush">
              <router-link v-for="b in data.pending" :key="b.id" :to="'/examiner/bookings/' + b.id" class="list-group-item list-group-item-action px-0">
                {{ b.student_name }} - {{ b.exam_name }}<div class="small text-muted">{{ b.slot.label }}</div>
              </router-link>
            </div>
            <div v-if="!data.pending.length" class="text-muted small">Nothing pending.</div>
          </div></div>
          <div class="card"><div class="card-body">
            <h6>Upcoming slots</h6>
            <ul class="list-group list-group-flush">
              <li v-for="s in data.upcoming_slots" :key="s.id" class="list-group-item px-0 small">
                <b>{{ s.label }}</b> - {{ s.exam_name }}<div class="text-muted">{{ s.booked_count }} / {{ s.capacity }} booked &middot; {{ s.venue || s.meeting_link }}</div>
              </li>
            </ul>
            <div v-if="!data.upcoming_slots.length" class="text-muted small">No upcoming slots.</div>
          </div></div>
        </div>
      </div>
    </loading-block>
  </div>`,
  data() {
    return { data: null };
  },
  mounted() {
    this.fetchData(() => examinerApi.dashboard(), (data) => { this.data = data; });
  },
};

export const ExaminerExams = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">My Examinations</h3>
    <p class="text-muted small">Examinations the admin has assigned to you</p>
    <loading-block :loading="loading" :error="error">
      <div class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="e in exams" :key="e.id">
          <div class="card h-100"><div class="card-body">
            <div class="d-flex justify-content-between"><h5 class="mb-1">{{ e.name }}</h5><status-badge :status="e.status"></status-badge></div>
            <div class="text-muted small mb-2">{{ e.course_code }} - {{ e.course_name }} &middot; {{ e.exam_type }} &middot; {{ e.duration_minutes }} min</div>
            <div class="small">Slot creation: {{ formatDate(e.slot_creation_start) }} - {{ formatDate(e.slot_creation_end) }}</div>
            <div class="small mb-2">Booking: {{ formatDate(e.booking_start) }} - {{ formatDate(e.booking_end) }}</div>
            <div class="small">My slots: <b>{{ e.my_slots }}</b> &middot; Booked: <b>{{ e.my_booked }}</b> &middot; Pending: <b>{{ e.my_pending }}</b></div>
          </div>
          <div class="card-footer bg-white">
            <router-link class="btn btn-sm btn-primary" :to="'/examiner/exams/' + e.id">{{ e.slot_creation_open ? 'Create slots' : 'Open' }}</router-link>
          </div></div>
        </div>
        <div v-if="!exams.length" class="text-muted">No examinations assigned yet.</div>
      </div>
    </loading-block>
  </div>`,
  data() {
    return { exams: [] };
  },
  mounted() {
    this.fetchData(() => examinerApi.exams(), (data) => { this.exams = data.exams; });
  },
  methods: { formatDate },
};

const EMPTY_SLOT = { id: null, date: '', start_time: '10:00', end_time: '11:00', capacity: 5, venue: '', meeting_link: '' };

export const ExaminerExamDetail = {
  mixins: [loader, actions],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <router-link to="/examiner/exams" class="small">&larr; My examinations</router-link>
    <loading-block :loading="loading" :error="error">
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mt-2 mb-3">
        <div>
          <h3 class="page-title">{{ exam.name }} <status-badge :status="exam.status"></status-badge></h3>
          <div class="text-muted">{{ exam.course_code }} - {{ exam.course_name }} &middot; {{ exam.exam_type }} &middot; {{ exam.duration_minutes }} min &middot; {{ exam.max_marks }} marks</div>
        </div>
        <button v-if="canCreate && !form" class="btn btn-primary" @click="form = { ...EMPTY_SLOT, date: exam.booking_start > today ? exam.booking_start : today }">+ Create slot</button>
      </div>
      <div class="alert py-2 small" :class="canCreate ? 'alert-info' : 'alert-secondary'">
        <span v-if="canCreate">Slot creation is open until {{ formatDate(exam.slot_creation_end) }}. Slots can be changed or removed until a student books them.</span>
        <span v-else>Slot creation is closed for this examination (window: {{ formatDate(exam.slot_creation_start) }} - {{ formatDate(exam.slot_creation_end) }}).</span>
      </div>

      <form v-if="form" class="card mb-3" @submit.prevent="saveSlot">
        <div class="card-body">
          <h6>{{ form.id ? 'Edit slot' : 'New slot' }}</h6>
          <div class="row g-2">
            <div class="col-6 col-md-2"><label class="form-label small">Date *</label>
              <input type="date" class="form-control form-control-sm" v-model="form.date" :min="minDate" required></div>
            <div class="col-3 col-md-2"><label class="form-label small">Start time *</label>
              <input type="time" class="form-control form-control-sm" v-model="form.start_time" required></div>
            <div class="col-3 col-md-2"><label class="form-label small">End time *</label>
              <input type="time" class="form-control form-control-sm" v-model="form.end_time" required></div>
            <div class="col-6 col-md-2"><label class="form-label small">Max students *</label>
              <input type="number" class="form-control form-control-sm" v-model.number="form.capacity" min="1" max="200" required></div>
            <div class="col-6 col-md-2"><label class="form-label small">Venue</label>
              <input class="form-control form-control-sm" v-model.trim="form.venue" maxlength="200" placeholder="Room / lab"></div>
            <div class="col-md-2"><label class="form-label small">Meeting link</label>
              <input type="url" class="form-control form-control-sm" v-model.trim="form.meeting_link" maxlength="300" placeholder="https://..."></div>
          </div>
          <div class="small text-muted mt-1">A slot must be at least {{ exam.duration_minutes }} minutes and on or after {{ formatDate(exam.booking_start) }}. Enter a venue or a meeting link.</div>
        </div>
        <div class="card-footer bg-white text-end">
          <button type="button" class="btn btn-sm btn-light me-2" @click="form = null">Cancel</button>
          <button class="btn btn-sm btn-primary" :disabled="busy">Save slot</button>
        </div>
      </form>

      <div class="row g-3">
        <div class="col-lg-8">
          <h6>My slots</h6>
          <div v-for="s in slots" :key="s.id" class="card mb-2"><div class="card-body py-2">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
              <div><b>{{ s.label }}</b> <status-badge :status="s.status"></status-badge>
                <div class="small text-muted">{{ s.venue }} <a v-if="s.meeting_link" :href="s.meeting_link" target="_blank" rel="noopener">{{ s.meeting_link }}</a>
                  &middot; {{ s.booked_count }} / {{ s.capacity }} booked</div></div>
              <div>
                <template v-if="s.can_modify">
                  <button class="btn btn-sm btn-outline-primary me-1" @click="editSlot(s)">Edit</button>
                  <button class="btn btn-sm btn-outline-danger" :disabled="busy" @click="removeSlot(s)">Remove</button>
                </template>
                <button v-if="s.can_complete" class="btn btn-sm btn-outline-dark" :disabled="busy" @click="completeSlot(s)">Mark completed</button>
              </div>
            </div>
            <table v-if="s.bookings.length" class="table table-sm small mt-2 mb-0">
              <tbody>
              <tr v-for="b in s.bookings" :key="b.id">
                <td>{{ b.student_name }} <span class="text-muted">{{ b.roll_number }}</span></td>
                <td><status-badge :status="b.status"></status-badge></td>
                <td class="text-end"><router-link :to="'/examiner/bookings/' + b.id">{{ b.status === 'Booked' ? 'Evaluate' : 'View' }}</router-link></td>
              </tr>
              </tbody>
            </table>
          </div></div>
          <div v-if="!slots.length" class="text-muted small">You have not created any slots for this examination.</div>
        </div>
        <div class="col-lg-4">
          <div class="card"><div class="card-body">
            <h6>Evaluation rubric</h6>
            <table class="table table-sm small mb-0">
              <tbody>
              <tr v-for="r in rubrics" :key="r.id"><td>{{ r.criterion }}<div class="text-muted">{{ r.description }}</div></td><td class="text-end">{{ r.max_marks }} marks<div class="text-muted">{{ r.weightage }}%</div></td></tr>
              </tbody>
            </table>
            <p class="small mt-2 mb-0" v-if="exam.instructions"><b>Instructions:</b> {{ exam.instructions }}</p>
          </div></div>
        </div>
      </div>
    </loading-block>
  </div>`,
  data() {
    return { EMPTY_SLOT, exam: null, rubrics: [], slots: [], canCreate: false, form: null, today: todayIso() };
  },
  computed: {
    minDate() {
      return this.exam.booking_start > this.today ? this.exam.booking_start : this.today;
    },
  },
  mounted() {
    this.load();
  },
  methods: {
    formatDate,
    load() {
      return this.fetchData(() => examinerApi.exam(this.$route.params.id), (data) => {
        Object.assign(this, { exam: data.exam, rubrics: data.rubrics, slots: data.slots, canCreate: data.can_create_slots });
      });
    },
    // Runs an API call, shows its message and reloads the page data
    async act(request) {
      const data = await this.runAction(request);
      if (data) await this.load();
      return !!data;
    },
    editSlot(s) {
      const { id, date, start_time, end_time, capacity } = s;
      this.form = { id, date, start_time, end_time, capacity, venue: s.venue || '', meeting_link: s.meeting_link || '' };
    },
    async saveSlot() {
      if (this.form.end_time <= this.form.start_time) {
        notify('End time must be after start time.', 'danger');
        return;
      }
      if (!this.form.venue && !this.form.meeting_link) {
        notify('Enter a venue or a meeting link.', 'danger');
        return;
      }
      const { id, ...slot } = this.form;
      const ok = await this.act(() => (id ? examinerApi.updateSlot(id, slot) : examinerApi.createSlot(this.exam.id, slot)));
      if (ok) this.form = null;
    },
    removeSlot(s) {
      if (confirm(`Remove the slot on ${s.label}?`)) this.act(() => examinerApi.deleteSlot(s.id));
    },
    completeSlot(s) {
      if (confirm(`Mark the slot on ${s.label} as completed?`)) this.act(() => examinerApi.completeSlot(s.id));
    },
  },
};

export const ExaminerBookings = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">Booked Students</h3>
    <p class="text-muted small">Students booked into your slots. You can evaluate only these students.</p>
    <div class="card"><div class="card-body">
      <div class="row g-2 mb-3">
        <div class="col-md-5"><input class="form-control" type="search" v-model.trim="filters.q" placeholder="Student name or roll number" aria-label="Search students" @input="onSearch"></div>
        <div class="col-md-4">
          <select class="form-select" v-model="filters.exam_id" @change="reload" aria-label="Filter by examination">
            <option value="">All my examinations</option><option v-for="e in exams" :key="e.id" :value="e.id">{{ e.name }}</option>
          </select>
        </div>
        <div class="col-md-3">
          <select class="form-select" v-model="filters.status" @change="reload" aria-label="Filter by status">
            <option value="">All statuses</option><option v-for="s in statuses" :key="s">{{ s }}</option>
          </select>
        </div>
      </div>
      <loading-block :loading="loading" :error="error">
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Student</th><th>Roll no.</th><th>Examination</th><th>Slot</th><th>Status</th><th>Marks</th><th>Result</th><th></th></tr></thead>
            <tbody>
              <tr v-for="b in bookings" :key="b.id">
                <td>{{ b.student_name }}</td><td>{{ b.roll_number }}</td><td>{{ b.exam_name }}</td><td>{{ b.slot.label }}</td>
                <td><status-badge :status="b.status"></status-badge></td>
                <td>{{ b.total_marks === null ? '-' : marks(b.total_marks) + ' / ' + b.max_marks }}</td>
                <td><status-badge v-if="b.evaluation_status" :status="b.evaluation_status"></status-badge></td>
                <td class="text-end"><router-link class="btn btn-sm" :class="b.status === 'Booked' ? 'btn-primary' : 'btn-outline-secondary'" :to="'/examiner/bookings/' + b.id">{{ b.status === 'Booked' ? 'Evaluate' : 'View' }}</router-link></td>
              </tr>
              <tr v-if="!bookings.length"><td colspan="8" class="text-center text-muted py-3">No students found.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </loading-block>
    </div></div>
  </div>`,
  data() {
    return {
      bookings: [], exams: [], statuses: [], page: 1, pagination: null,
      filters: { q: '', exam_id: '', status: this.$route.query.status || '' },
    };
  },
  created() {
    this.onSearch = debounce(this.reload, 300);
  },
  mounted() {
    // Examiners never see cancelled bookings, so that status is not offered
    authApi.meta().then((meta) => { this.statuses = meta.booking_statuses.filter((s) => s !== 'Cancelled'); }).catch(() => {});
    examinerApi.exams().then((data) => { this.exams = data.exams; }).catch(() => {});
    this.load();
  },
  methods: {
    marks,
    load() {
      return this.fetchData(
        () => examinerApi.bookings({ ...this.filters, page: this.page, per_page: PAGE_SIZE }),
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

export const ExaminerEvaluate = {
  mixins: [loader, actions],
  template: `
  <div class="container py-4" style="max-width: 900px;">
    <a href="#" class="small" @click.prevent="$router.back()">&larr; Back</a>
    <loading-block :loading="loading" :error="error">
      <div class="card my-3"><div class="card-body">
        <h4 class="mb-1">{{ booking.student_name }} <status-badge :status="booking.status"></status-badge></h4>
        <div class="text-muted">{{ booking.roll_number }} &middot; {{ booking.student_email }}</div>
        <div>{{ booking.exam_name }} ({{ booking.course_code }}) &middot; {{ booking.slot.label }}</div>
      </div></div>

      <div v-if="evaluation && evaluation.status === 'Published'" class="alert alert-success py-2">The result has been published, so it can no longer be changed.</div>
      <div v-else-if="!canEvaluate && booking.status === 'Booked'" class="alert alert-secondary py-2">You can evaluate on or after the examination date ({{ formatDate(booking.slot.date) }}).</div>

      <form class="card" @submit.prevent="submit">
        <div class="card-body">
          <h6>Rubric evaluation</h6>
          <div class="table-responsive">
            <table class="table table-sm align-middle">
              <thead><tr><th>Criterion</th><th>Weightage</th><th style="width: 160px;">Marks</th></tr></thead>
              <tbody>
                <tr v-for="r in rubrics" :key="r.id">
                  <td class="wrap">{{ r.criterion }}<div class="small text-muted">{{ r.description }}</div></td>
                  <td>{{ r.weightage }}%</td>
                  <td><div class="input-group input-group-sm">
                    <input type="number" class="form-control" v-model.number="scores[r.id]" :min="0" :max="r.max_marks" step="0.5" required :disabled="!canEvaluate">
                    <span class="input-group-text">/ {{ r.max_marks }}</span></div></td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="fs-5 mb-3">Total (weighted): <b>{{ total }}</b> / {{ booking.max_marks }}
            <span v-if="canEvaluate" class="small text-muted">(preview - the server calculates the final total)</span></div>
          <label class="form-label" for="remarks">Remarks / feedback for the student *</label>
          <textarea id="remarks" class="form-control" rows="3" v-model.trim="remarks" required maxlength="1000" :disabled="!canEvaluate"></textarea>
        </div>
        <div class="card-footer bg-white d-flex flex-wrap justify-content-between gap-2">
          <button v-if="booking.status === 'Booked' && canEvaluate" type="button" class="btn btn-outline-danger" :disabled="busy" @click="markAbsent">Mark absent</button>
          <span v-else></span>
          <button class="btn btn-primary" :disabled="!canEvaluate || busy">{{ evaluation ? 'Update evaluation' : 'Submit evaluation' }}</button>
        </div>
      </form>

      <div class="card mt-3"><div class="card-body">
        <h6>Booking history</h6>
        <ul class="list-group list-group-flush small">
          <li v-for="log in booking.logs" :key="log.id" class="list-group-item px-0"><b>{{ log.action }}</b> - {{ log.details }}
            <span class="text-muted">({{ formatDateTime(log.created_at) }}, {{ log.actor }})</span></li>
        </ul>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return { booking: null, rubrics: [], evaluation: null, canEvaluate: false, scores: {}, remarks: '' };
  },
  computed: {
    // Saved evaluations show the server's total; while typing, a live preview is shown
    total() {
      if (this.evaluation && !this.canEvaluate) return marks(this.evaluation.total_marks);
      return previewTotal(this.rubrics, this.scores, this.booking.max_marks);
    },
  },
  mounted() {
    this.load();
  },
  methods: {
    formatDate, formatDateTime,
    load() {
      return this.fetchData(() => examinerApi.booking(this.$route.params.id), (data) => {
        Object.assign(this, { booking: data.booking, rubrics: data.rubrics, evaluation: data.evaluation, canEvaluate: data.can_evaluate });
        const scores = {};
        data.rubrics.forEach((r) => { scores[r.id] = ''; });
        if (data.evaluation) {
          data.evaluation.scores.forEach((s) => { scores[s.rubric_id] = s.marks; });
          this.remarks = data.evaluation.remarks;
        }
        this.scores = scores;
      });
    },
    async submit() {
      const data = await this.runAction(() => examinerApi.evaluate(this.booking.id, this.scores, this.remarks), { quiet: true });
      if (!data) return;
      notify(data.message, 'success', 6);
      await this.load();
    },
    async markAbsent() {
      if (!confirm(`Mark ${this.booking.student_name} as absent?`)) return;
      if (await this.runAction(() => examinerApi.markAbsent(this.booking.id))) await this.load();
    },
  },
};

export const ExaminerEvaluations = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">My Evaluations</h3>
    <p class="text-muted small">Every evaluation you have submitted</p>
    <loading-block :loading="loading" :error="error">
      <div class="card"><div class="card-body">
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Student</th><th>Examination</th><th>Marks</th><th>Remarks</th><th>Evaluated</th><th>Status</th></tr></thead>
            <tbody>
              <tr v-for="e in evaluations" :key="e.id" role="button" @click="$router.push('/examiner/bookings/' + e.booking_id)">
                <td>{{ e.student_name }}</td><td>{{ e.exam_name }} <span class="small text-muted">{{ e.course_code }}</span></td>
                <td>{{ marks(e.total_marks) }} / {{ e.max_marks }}</td><td class="wrap small">{{ e.remarks }}</td>
                <td>{{ formatDateTime(e.evaluated_at) }}</td><td><status-badge :status="e.status"></status-badge></td>
              </tr>
              <tr v-if="!evaluations.length"><td colspan="6" class="text-center text-muted py-3">No evaluations yet.</td></tr>
            </tbody>
          </table>
        </div>
        <pagination-bar :pagination="pagination" @change="goToPage"></pagination-bar>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return { evaluations: [], page: 1, pagination: null };
  },
  mounted() {
    this.load();
  },
  methods: {
    marks, formatDateTime,
    load() {
      return this.fetchData(
        () => examinerApi.evaluations({ page: this.page, per_page: PAGE_SIZE }),
        (data) => { this.evaluations = data.evaluations; this.pagination = data.pagination; },
      );
    },
    goToPage(page) {
      this.page = page;
      this.load();
    },
  },
};
