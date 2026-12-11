// Small reusable components, registered globally in main.js.
import { Collapse } from 'bootstrap';
import Chart from 'chart.js/auto';
import { clearSession, store } from './store.js';
import { HOME, statusColour } from './helpers.js';

const LINKS = {
  admin: [
    ['/admin', 'Dashboard'], ['/admin/courses', 'Courses'], ['/admin/exams', 'Examinations'],
    ['/admin/examiners', 'Examiners'], ['/admin/students', 'Students'], ['/admin/slots', 'Slots'],
    ['/admin/bookings', 'Bookings'], ['/admin/reports', 'Reports'], ['/admin/search', 'Search'],
  ],
  examiner: [
    ['/examiner', 'Dashboard'], ['/examiner/exams', 'My Examinations'],
    ['/examiner/bookings', 'Booked Students'], ['/examiner/evaluations', 'Evaluations'],
  ],
  student: [
    ['/student', 'Dashboard'], ['/student/exams', 'Examinations'],
    ['/student/bookings', 'My Bookings'], ['/student/results', 'Results'],
  ],
};

export const AppNavbar = {
  template: `
  <nav class="navbar navbar-expand-lg navbar-dark bg-primary sticky-top shadow-sm">
    <div class="container-fluid px-3 px-lg-4">
      <router-link class="navbar-brand" :to="home">Exam Portal</router-link>
      <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mainNav"
              aria-controls="mainNav" aria-expanded="false" aria-label="Toggle navigation">
        <span class="navbar-toggler-icon"></span>
      </button>
      <div class="collapse navbar-collapse" id="mainNav">
        <ul class="navbar-nav me-auto" v-if="store.user">
          <li class="nav-item" v-for="[path, label] in links" :key="path">
            <router-link class="nav-link" :class="{ active: isActive(path) }" :to="path">{{ label }}</router-link>
          </li>
        </ul>
        <ul class="navbar-nav ms-auto align-items-lg-center" v-if="store.user">
          <li class="nav-item">
            <router-link class="nav-link" to="/profile">
              {{ store.user.name }} <span class="badge text-bg-light ms-1 text-capitalize">{{ store.user.role }}</span>
            </router-link>
          </li>
          <li class="nav-item ms-lg-2">
            <button class="btn btn-sm btn-outline-light my-2 my-lg-0" @click="logout">Logout</button>
          </li>
        </ul>
        <ul class="navbar-nav ms-auto" v-else>
          <li class="nav-item"><router-link class="nav-link" to="/login">Login</router-link></li>
          <li class="nav-item"><router-link class="nav-link" to="/register">Student Registration</router-link></li>
        </ul>
      </div>
    </div>
  </nav>`,
  data() {
    return { store };
  },
  computed: {
    links() {
      return this.store.user ? LINKS[this.store.user.role] : [];
    },
    home() {
      return this.store.user ? HOME[this.store.user.role] : '/';
    },
  },
  watch: {
    // Close the mobile menu after clicking a link
    $route() {
      const menu = document.getElementById('mainNav');
      if (menu && menu.classList.contains('show')) Collapse.getOrCreateInstance(menu).hide();
    },
  },
  methods: {
    isActive(path) {
      const current = this.$route.path;
      return HOME[this.store.user.role] === path ? current === path : current.startsWith(path);
    },
    logout() {
      clearSession();
      this.store.toasts = []; // do not show the previous user's messages to the next one
      this.$router.push('/login');
    },
  },
};

export const ToastArea = {
  template: `
  <div class="toast-area" aria-live="polite">
    <div v-for="toast in store.toasts" :key="toast.id"
         class="alert shadow-sm py-2 mb-2" :class="'alert-' + toast.type" role="alert">
      {{ toast.message }}
    </div>
  </div>`,
  data() {
    return { store };
  },
};

export const StatusBadge = {
  props: ['status'],
  template: `<span class="badge" :class="'text-bg-' + colour">{{ status }}</span>`,
  computed: {
    colour() {
      return statusColour(this.status);
    },
  },
};

export const StatCard = {
  props: ['label', 'value', 'colour'],
  template: `
  <div class="card stat-card h-100">
    <div class="card-body">
      <div class="stat-value" :class="'text-' + (colour || 'primary')">{{ value }}</div>
      <div class="stat-label">{{ label }}</div>
    </div>
  </div>`,
};

// Page navigation for paginated lists: <pagination-bar :pagination="pagination" @change="goToPage">
export const PaginationBar = {
  props: ['pagination'],
  emits: ['change'],
  template: `
  <div v-if="pagination && pagination.total" class="d-flex flex-wrap justify-content-between align-items-center gap-2 mt-3 small">
    <span class="text-muted">Showing {{ first }}-{{ last }} of {{ pagination.total }}</span>
    <nav v-if="pagination.pages > 1" aria-label="Pages">
      <ul class="pagination pagination-sm mb-0">
        <li class="page-item" :class="{ disabled: pagination.page <= 1 }">
          <button class="page-link" type="button" @click="go(pagination.page - 1)" aria-label="Previous page">&laquo;</button>
        </li>
        <li v-for="p in pages" :key="p" class="page-item" :class="{ active: p === pagination.page, disabled: p === '...' }">
          <button class="page-link" type="button" @click="p !== '...' && go(p)">{{ p }}</button>
        </li>
        <li class="page-item" :class="{ disabled: pagination.page >= pagination.pages }">
          <button class="page-link" type="button" @click="go(pagination.page + 1)" aria-label="Next page">&raquo;</button>
        </li>
      </ul>
    </nav>
  </div>`,
  computed: {
    first() {
      return (this.pagination.page - 1) * this.pagination.per_page + 1;
    },
    last() {
      return Math.min(this.pagination.page * this.pagination.per_page, this.pagination.total);
    },
    // 1 ... 4 5 6 ... 10 (always the first, the last and the pages around the current one)
    pages() {
      const { page, pages } = this.pagination;
      const list = [];
      for (let p = 1; p <= pages; p++) {
        if (p === 1 || p === pages || Math.abs(p - page) <= 1) list.push(p);
        else if (list[list.length - 1] !== '...') list.push('...');
      }
      return list;
    },
  },
  methods: {
    go(page) {
      if (page >= 1 && page <= this.pagination.pages && page !== this.pagination.page) this.$emit('change', page);
    },
  },
};

export const LoadingBlock = {
  props: ['loading', 'error'],
  template: `
  <div v-if="loading" class="text-center text-muted py-5">
    <div class="spinner-border spinner-border-sm me-2" role="status"></div> Loading...
  </div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>
  <slot v-else></slot>`,
};

// Chart.js wrapper. Colours: validated categorical palette (blue, orange, aqua).
export const SERIES_COLOURS = ['#2a78d6', '#eb6834', '#1baf7a'];

export const ChartBox = {
  props: {
    type: { type: String, default: 'bar' },
    labels: { type: Array, default: () => [] },
    datasets: { type: Array, default: () => [] },
    horizontal: { type: Boolean, default: false },
    height: { type: Number, default: 260 },
  },
  template: `
  <div class="chart-box" :style="{ height: height + 'px' }">
    <canvas ref="canvas" role="img" :aria-label="ariaLabel"></canvas>
  </div>`,
  computed: {
    ariaLabel() {
      return this.datasets.map((d) => d.label).join(', ') + ' chart';
    },
  },
  mounted() {
    this.draw();
  },
  watch: {
    labels() { this.draw(); },
    datasets: { deep: true, handler() { this.draw(); } },
  },
  beforeUnmount() {
    if (this.chart) this.chart.destroy();
  },
  methods: {
    draw() {
      if (this.chart) this.chart.destroy();
      const isLine = this.type === 'line';
      const datasets = this.datasets.map((d, i) => {
        const colour = SERIES_COLOURS[i % SERIES_COLOURS.length];
        return isLine
          ? { borderColor: colour, backgroundColor: colour, borderWidth: 2, pointRadius: 4,
              pointHoverRadius: 6, tension: 0, fill: false, ...d }
          : { backgroundColor: colour, borderRadius: 4, borderSkipped: 'start',
              maxBarThickness: 28, ...d };
      });
      const valueAxis = { beginAtZero: true, ticks: { precision: 0, color: '#6c757d' }, grid: { color: '#eef0f3' }, border: { display: false } };
      const categoryAxis = { grid: { display: false }, ticks: { color: '#6c757d' } };
      // this.chart is NOT in data(), so Vue does not make it reactive (Chart.js dislikes proxies)
      this.chart = new Chart(this.$refs.canvas, {
        type: this.type,
        data: { labels: this.labels, datasets },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          indexAxis: this.horizontal ? 'y' : 'x',
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { display: datasets.length > 1, position: 'bottom', labels: { boxWidth: 12, color: '#212529' } },
          },
          scales: this.horizontal ? { x: valueAxis, y: categoryAxis } : { x: categoryAxis, y: valueAxis },
        },
      });
    },
  },
};
