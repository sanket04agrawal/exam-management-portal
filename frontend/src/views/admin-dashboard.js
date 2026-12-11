// Admin: dashboard (statistics + charts), reports and global search.
import { adminApi } from '../api/index.js';
import { formatDate, formatDateTime, marks } from '../helpers.js';
import { loader } from '../mixins.js';
import { notify } from '../store.js';

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// {students: 2, emails_sent: 2} -> "students: 2, emails sent: 2"
function describeResult(result) {
  if (!result || typeof result !== 'object') return String(result ?? 'done');
  return Object.entries(result).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${v}`).join(', ');
}

export const AdminDashboard = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
      <div>
        <h3 class="page-title">Admin Dashboard</h3>
        <div class="text-muted small">Overview of the whole examination system</div>
      </div>
      <div class="d-flex flex-wrap gap-2">
        <button class="btn btn-outline-primary btn-sm" :disabled="!!job" @click="runJob('reminders', 'Daily reminders')">Send daily reminders now</button>
        <button class="btn btn-outline-primary btn-sm" :disabled="!!job" @click="runJob('monthly-report', 'Monthly report')">Send monthly report now</button>
      </div>
    </div>
    <div v-if="job" class="alert alert-info py-2"><span class="spinner-border spinner-border-sm me-2"></span>{{ job }} is running in Celery...</div>

    <loading-block :loading="loading" :error="error">
      <div class="row g-3 mb-3">
        <div class="col-6 col-md-3" v-for="tile in tiles" :key="tile[0]">
          <stat-card :label="tile[0]" :value="tile[1]" :colour="tile[2]"></stat-card>
        </div>
      </div>

      <div class="row g-3 mb-3">
        <div class="col-lg-7">
          <div class="card h-100"><div class="card-body">
            <h6 class="card-title">Booking trend (last 14 days)</h6>
            <chart-box type="line" :labels="data.booking_trend.labels" :datasets="charts.trend"></chart-box>
          </div></div>
        </div>
        <div class="col-lg-5">
          <div class="card h-100"><div class="card-body">
            <h6 class="card-title">Popular examinations (active bookings)</h6>
            <chart-box :horizontal="true" :labels="data.popular_exams.labels" :datasets="charts.popular"></chart-box>
          </div></div>
        </div>
        <div class="col-lg-7">
          <div class="card h-100"><div class="card-body">
            <h6 class="card-title">Examiner workload</h6>
            <chart-box :labels="charts.workloadLabels" :datasets="charts.workload"></chart-box>
          </div></div>
        </div>
        <div class="col-lg-5">
          <div class="card h-100"><div class="card-body">
            <h6 class="card-title">Examinations by status</h6>
            <chart-box :horizontal="true" :labels="charts.statusLabels" :datasets="charts.status"></chart-box>
          </div></div>
        </div>
      </div>

      <div class="card"><div class="card-body">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <h6 class="card-title mb-0">Recent bookings</h6>
          <router-link to="/admin/bookings" class="small">View all</router-link>
        </div>
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Student</th><th>Examination</th><th>Slot</th><th>Examiner</th><th>Status</th><th>Booked at</th></tr></thead>
            <tbody>
              <tr v-for="b in data.recent_bookings" :key="b.id" role="button" @click="$router.push('/admin/bookings/' + b.id)">
                <td>{{ b.student_name }}</td><td>{{ b.exam_name }}</td><td>{{ b.slot.label }}</td>
                <td>{{ b.slot.examiner_name }}</td><td><status-badge :status="b.status"></status-badge></td>
                <td>{{ formatDateTime(b.booked_at) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return { data: null, job: '' };
  },
  computed: {
    tiles() {
      const c = this.data.counts;
      return [
        ['Courses', c.courses, 'primary'], ['Examinations', c.exams, 'primary'],
        ['Students', c.students, 'primary'], ['Examiners', c.examiners, 'primary'],
        ['Examination slots', c.slots, 'success'], ['Bookings', c.bookings, 'success'],
        ['Pending evaluations', c.pending_evaluations, 'warning'], ['Published results', c.published_results, 'success'],
      ];
    },
    // Chart data lives in a computed property so charts are rebuilt only when the data changes
    charts() {
      const d = this.data;
      const rows = d.examiner_workload;
      return {
        trend: [{ label: 'Bookings', data: d.booking_trend.values }],
        popular: [{ label: 'Bookings', data: d.popular_exams.values }],
        workloadLabels: rows.map((r) => r.name),
        workload: [
          { label: 'Slots', data: rows.map((r) => r.slots) },
          { label: 'Booked students', data: rows.map((r) => r.booked) },
          { label: 'Evaluated', data: rows.map((r) => r.evaluated) },
        ],
        statusLabels: Object.keys(d.exam_status),
        status: [{ label: 'Examinations', data: Object.values(d.exam_status) }],
      };
    },
  },
  mounted() {
    this.fetchData(() => adminApi.dashboard(), (data) => { this.data = data; });
  },
  methods: {
    formatDateTime,
    // Start a Celery job, then ask the API every 1.5 s whether it has finished
    async runJob(name, label) {
      try {
        this.job = label;
        const { task_id } = await adminApi.runJob(name);
        for (let i = 0; i < 40; i++) {
          await wait(1500);
          const status = await adminApi.jobStatus(task_id);
          if (status.state === 'SUCCESS') {
            notify(`${label} finished: ${describeResult(status.result)}`, 'success', 8);
            return;
          }
          if (status.state === 'FAILURE') {
            notify(`${label} failed: ${status.error}`, 'danger', 8);
            return;
          }
        }
        notify(`${label} is still running. Check the Celery worker window.`, 'warning');
      } catch (e) {
        notify(e.message, 'danger');
      } finally {
        this.job = '';
      }
    },
  },
};

export const AdminReports = {
  mixins: [loader],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <h3 class="page-title">Reports & Statistics</h3>
    <p class="text-muted small">Complete historical data of every examination.</p>
    <loading-block :loading="loading" :error="error">
      <div class="card mb-3"><div class="card-body">
        <div class="d-flex flex-wrap align-items-end gap-2 mb-3">
          <h6 class="card-title me-auto mb-0">Monthly summary - {{ data.monthly.month_label }}</h6>
          <div>
            <label class="form-label small mb-0" for="month">Month</label>
            <input id="month" type="month" class="form-control form-control-sm" v-model="month" @change="load">
          </div>
        </div>
        <div class="row g-3">
          <div class="col-6 col-md-4 col-xl-2" v-for="tile in monthlyTiles" :key="tile[0]">
            <stat-card :label="tile[0]" :value="tile[1]" :colour="tile[2]"></stat-card>
          </div>
        </div>
        <div class="mt-3 small" v-if="data.monthly.active_examiners.length">
          <span class="fw-semibold">Most active examiners:</span>
          <span v-for="(e, i) in data.monthly.active_examiners" :key="e.name">{{ i ? ', ' : ' ' }}{{ e.name }} ({{ e.evaluations }})</span>
        </div>
      </div></div>

      <div class="card mb-3"><div class="card-body">
        <h6 class="card-title">Average marks by examination (% of maximum)</h6>
        <chart-box :labels="averageChart.labels" :datasets="averageChart.datasets"></chart-box>
      </div></div>

      <div class="card mb-3"><div class="card-body">
        <h6 class="card-title">Examination statistics</h6>
        <div class="table-responsive">
          <table class="table table-sm table-hover mb-0">
            <thead><tr><th>Examination</th><th>Course</th><th>Status</th><th>Slots</th><th>Bookings</th><th>Cancelled</th>
              <th>Evaluated</th><th>Absent</th><th>Pending</th><th>Average</th><th>Highest</th><th>Lowest</th><th>Results</th></tr></thead>
            <tbody>
              <tr v-for="r in data.exams" :key="r.id" role="button" @click="$router.push('/admin/exams/' + r.id)">
                <td>{{ r.name }}</td><td>{{ r.course_code }}</td><td><status-badge :status="r.status"></status-badge></td>
                <td>{{ r.slots }}</td><td>{{ r.bookings }}</td><td>{{ r.cancelled }}</td><td>{{ r.evaluated }}</td>
                <td>{{ r.absent }}</td><td>{{ r.pending }}</td>
                <td>{{ r.average === null ? '-' : r.average + ' / ' + r.max_marks }}</td>
                <td>{{ marks(r.highest) }}</td><td>{{ marks(r.lowest) }}</td>
                <td><span class="badge" :class="r.results_published ? 'text-bg-success' : 'text-bg-light'">{{ r.results_published ? 'Published' : 'Not published' }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div></div>

      <div class="card"><div class="card-body">
        <h6 class="card-title">Examiner workload</h6>
        <div class="table-responsive">
          <table class="table table-sm mb-0">
            <thead><tr><th>Examiner</th><th>Slots</th><th>Booked students</th><th>Evaluated</th><th>Pending evaluations</th></tr></thead>
            <tbody><tr v-for="e in data.examiners" :key="e.id"><td>{{ e.name }}</td><td>{{ e.slots }}</td><td>{{ e.booked }}</td><td>{{ e.evaluated }}</td><td>{{ e.pending }}</td></tr></tbody>
          </table>
        </div>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    const now = new Date();
    return {
      data: null,
      month: `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`,
    };
  },
  computed: {
    monthlyTiles() {
      const m = this.data.monthly;
      return [
        ['Examinations conducted', m.exams_conducted, 'primary'], ['Students evaluated', m.students_evaluated, 'success'],
        ['Completed bookings', m.completed_bookings, 'success'], ['Pending evaluations', m.pending_evaluations, 'warning'],
        ['New bookings', m.new_bookings, 'primary'], ['Cancellations', m.cancellations, 'danger'],
      ];
    },
    averageChart() {
      const rows = this.data.exams.filter((r) => r.average !== null);
      return {
        labels: rows.map((r) => r.name),
        datasets: [{ label: 'Average %', data: rows.map((r) => Math.round((r.average / r.max_marks) * 100)) }],
      };
    },
  },
  mounted() {
    this.load();
  },
  methods: {
    marks,
    load() {
      if (!this.month) return;
      const [year, month] = this.month.split('-');
      this.fetchData(() => adminApi.reports(year, Number(month)), (data) => { this.data = data; });
    },
  },
};

export const AdminSearch = {
  mixins: [loader],
  template: `
  <div class="container py-4">
    <h3 class="page-title">Search</h3>
    <p class="text-muted small">Search students, examiners, examinations and bookings at once.</p>
    <form class="input-group mb-4" @submit.prevent="search">
      <input class="form-control" v-model.trim="q" placeholder="Name, email, roll number, exam or course..." required minlength="2">
      <button class="btn btn-primary">Search</button>
    </form>
    <loading-block :loading="loading" :error="error">
      <div v-if="results" class="row g-3">
        <div class="col-lg-6">
          <div class="card h-100"><div class="card-body">
            <h6>Students ({{ results.students.length }})</h6>
            <div class="list-group list-group-flush">
              <router-link v-for="s in results.students" :key="s.id" :to="'/admin/students/' + s.id" class="list-group-item list-group-item-action">
                {{ s.name }} <span class="text-muted small">- {{ s.roll_number }}, {{ s.email }}</span>
              </router-link>
            </div>
            <div v-if="!results.students.length" class="text-muted small">No students found.</div>
          </div></div>
        </div>
        <div class="col-lg-6">
          <div class="card h-100"><div class="card-body">
            <h6>Examiners ({{ results.examiners.length }})</h6>
            <div class="list-group list-group-flush">
              <router-link v-for="e in results.examiners" :key="e.id" :to="'/admin/examiners?q=' + encodeURIComponent(e.email)" class="list-group-item list-group-item-action">
                {{ e.name }} <span class="text-muted small">- {{ e.department }}, {{ e.email }}</span>
              </router-link>
            </div>
            <div v-if="!results.examiners.length" class="text-muted small">No examiners found.</div>
          </div></div>
        </div>
        <div class="col-lg-6">
          <div class="card h-100"><div class="card-body">
            <h6>Examinations ({{ results.exams.length }})</h6>
            <div class="list-group list-group-flush">
              <router-link v-for="e in results.exams" :key="e.id" :to="'/admin/exams/' + e.id" class="list-group-item list-group-item-action">
                {{ e.name }} <span class="text-muted small">- {{ e.course_code }}, {{ e.exam_type }}</span>
                <status-badge class="ms-1" :status="e.status"></status-badge>
              </router-link>
            </div>
            <div v-if="!results.exams.length" class="text-muted small">No examinations found.</div>
          </div></div>
        </div>
        <div class="col-lg-6">
          <div class="card h-100"><div class="card-body">
            <h6>Bookings ({{ results.bookings.length }})</h6>
            <div class="list-group list-group-flush">
              <router-link v-for="b in results.bookings" :key="b.id" :to="'/admin/bookings/' + b.id" class="list-group-item list-group-item-action">
                {{ b.student_name }} - {{ b.exam_name }} <span class="text-muted small">({{ formatDate(b.slot.date) }})</span>
                <status-badge class="ms-1" :status="b.status"></status-badge>
              </router-link>
            </div>
            <div v-if="!results.bookings.length" class="text-muted small">No bookings found.</div>
          </div></div>
        </div>
      </div>
    </loading-block>
  </div>`,
  data() {
    return { q: this.$route.query.q || '', results: null };
  },
  mounted() {
    this.loading = false;
    if (this.q) this.search();
  },
  methods: {
    formatDate,
    search() {
      this.loading = true;
      this.fetchData(() => adminApi.search(this.q), (data) => {
        this.results = data;
        this.$router.replace({ query: { q: this.q } });
      });
    },
  },
};
