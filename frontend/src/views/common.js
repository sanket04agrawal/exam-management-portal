// Pages used by everyone: home, login, student registration and profile.
import { authApi } from '../api/index.js';
import { config } from '../config.js';
import { HOME } from '../helpers.js';
import { actions } from '../mixins.js';
import { notify, setSession, store, updateUser } from '../store.js';

// Demo logins (only shown when VITE_SHOW_DEMO_ACCOUNTS=true in frontend/.env, i.e. local demos)
const DEMO_ACCOUNTS = [
  ['admin@emp.com', 'admin123', 'admin'],
  ['ananya@emp.com', 'examiner123', 'examiner'],
  ['rahul@emp.com', 'examiner123', 'examiner'],
  ['priya@student.com', 'student123', 'student'],
];

export const HomeView = {
  template: `
  <div class="container py-4 py-lg-5">
    <div class="hero p-4 p-lg-5 mb-4">
      <h1 class="fw-bold">Examination Management Portal</h1>
      <p class="lead mb-4">Schedule vivas, practicals and assessments, book slots, evaluate with rubrics
        and publish results - all in one place.</p>
      <router-link to="/login" class="btn btn-light btn-lg me-2 mb-2">Login</router-link>
      <router-link to="/register" class="btn btn-outline-light btn-lg mb-2">Register as Student</router-link>
    </div>
    <div class="row g-3">
      <div class="col-md-4" v-for="card in cards" :key="card.title">
        <div class="card h-100"><div class="card-body">
          <h5 class="card-title">{{ card.title }}</h5>
          <p class="card-text text-muted mb-0">{{ card.text }}</p>
        </div></div>
      </div>
    </div>
  </div>`,
  data() {
    return {
      cards: [
        { title: 'Admin', text: 'Creates courses, examinations and rubrics, adds examiners, opens slot creation and booking, reschedules and publishes results.' },
        { title: 'Examiner', text: 'Creates slots during the slot creation period, sees booked students and evaluates them with the rubric.' },
        { title: 'Student', text: 'Registers, books one slot per examination, cancels before the deadline and views results and feedback.' },
      ],
    };
  },
};

export const LoginView = {
  template: `
  <div class="container py-5" style="max-width: 440px;">
    <div class="card"><div class="card-body p-4">
      <h3 class="mb-1">Login</h3>
      <p class="text-muted small">Admin, examiners and students log in here.</p>
      <form @submit.prevent="login">
        <div class="mb-3">
          <label class="form-label" for="email">Email</label>
          <input id="email" type="email" class="form-control" v-model.trim="form.email" required autocomplete="username">
        </div>
        <div class="mb-3">
          <label class="form-label" for="password">Password</label>
          <input id="password" type="password" class="form-control" v-model="form.password" required autocomplete="current-password">
        </div>
        <div v-if="error" class="alert alert-danger py-2">{{ error }}</div>
        <button class="btn btn-primary w-100" :disabled="busy">{{ busy ? 'Logging in...' : 'Login' }}</button>
      </form>
      <p class="mt-3 mb-0 small text-center">New student? <router-link to="/register">Register here</router-link></p>
    </div></div>
    <div v-if="demos.length" class="card mt-3"><div class="card-body small">
      <div class="fw-semibold mb-1">Demo accounts (after running seed.py)</div>
      <div v-for="demo in demos" :key="demo[0]">
        <a href="#" @click.prevent="fill(demo)">{{ demo[0] }}</a> / {{ demo[1] }} <span class="text-muted">({{ demo[2] }})</span>
      </div>
    </div></div>
  </div>`,
  data() {
    return {
      form: { email: '', password: '' },
      error: '',
      busy: false,
      demos: config.showDemoAccounts ? DEMO_ACCOUNTS : [],
    };
  },
  methods: {
    fill(demo) {
      this.form.email = demo[0];
      this.form.password = demo[1];
    },
    async login() {
      this.busy = true;
      this.error = '';
      try {
        const data = await authApi.login(this.form.email, this.form.password);
        setSession(data.token, data.user);
        notify(`Welcome, ${data.user.name}!`);
        // only follow "next" to a page of this user's own role
        const next = this.$route.query.next;
        const home = HOME[data.user.role];
        this.$router.push(next && (next.startsWith(home) || next === '/profile') ? next : home);
      } catch (e) {
        this.error = e.message;
      } finally {
        this.busy = false;
      }
    },
  },
};

export const RegisterView = {
  template: `
  <div class="container py-5" style="max-width: 560px;">
    <div class="card"><div class="card-body p-4">
      <h3 class="mb-1">Student Registration</h3>
      <p class="text-muted small">Examiners are added by the admin and do not register here.</p>
      <form @submit.prevent="register">
        <div class="row g-3">
          <div class="col-md-6">
            <label class="form-label" for="name">Full name *</label>
            <input id="name" class="form-control" v-model.trim="form.name" required maxlength="100">
          </div>
          <div class="col-md-6">
            <label class="form-label" for="roll">Roll number *</label>
            <input id="roll" class="form-control" v-model.trim="form.roll_number" required maxlength="30" pattern="[A-Za-z0-9]+" title="Letters and digits only">
          </div>
          <div class="col-md-6">
            <label class="form-label" for="remail">Email *</label>
            <input id="remail" type="email" class="form-control" v-model.trim="form.email" required maxlength="120">
          </div>
          <div class="col-md-6">
            <label class="form-label" for="phone">Phone</label>
            <input id="phone" type="tel" class="form-control" v-model.trim="form.phone" pattern="[0-9+\\- ]{7,15}" title="7 to 15 digits">
          </div>
          <div class="col-12">
            <label class="form-label" for="program">Program</label>
            <input id="program" class="form-control" v-model.trim="form.program" maxlength="100" placeholder="e.g. BS Data Science">
          </div>
          <div class="col-md-6">
            <label class="form-label" for="rpass">Password *</label>
            <input id="rpass" type="password" class="form-control" v-model="form.password" required minlength="8" autocomplete="new-password">
            <div class="form-text">At least 8 characters.</div>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="rpass2">Confirm password *</label>
            <input id="rpass2" type="password" class="form-control" v-model="confirm" required minlength="8" autocomplete="new-password">
          </div>
        </div>
        <div v-if="error" class="alert alert-danger py-2 mt-3">{{ error }}</div>
        <button class="btn btn-primary w-100 mt-3" :disabled="busy">{{ busy ? 'Creating account...' : 'Register' }}</button>
      </form>
      <p class="mt-3 mb-0 small text-center">Already registered? <router-link to="/login">Login</router-link></p>
    </div></div>
  </div>`,
  data() {
    return {
      form: { name: '', email: '', roll_number: '', program: '', phone: '', password: '' },
      confirm: '',
      error: '',
      busy: false,
    };
  },
  methods: {
    async register() {
      this.error = '';
      if (this.form.password !== this.confirm) {
        this.error = 'Passwords do not match.';
        return;
      }
      this.busy = true;
      try {
        const data = await authApi.register(this.form);
        setSession(data.token, data.user);
        notify('Registration successful. Welcome!');
        this.$router.push('/student');
      } catch (e) {
        this.error = e.message;
      } finally {
        this.busy = false;
      }
    },
  },
};

export const ProfileView = {
  mixins: [actions],
  template: `
  <div class="container py-4" style="max-width: 760px;">
    <h3 class="page-title">My Profile</h3>
    <p class="text-muted">Update your details or change your password.</p>
    <form class="card mb-3" @submit.prevent="save">
      <div class="card-body">
        <div class="row g-3">
          <div class="col-md-6">
            <label class="form-label">Email</label>
            <input class="form-control" :value="user.email" disabled>
          </div>
          <div class="col-md-6">
            <label class="form-label">Role</label>
            <input class="form-control text-capitalize" :value="user.role" disabled>
          </div>
          <div class="col-md-6" v-if="user.roll_number">
            <label class="form-label">Roll number</label>
            <input class="form-control" :value="user.roll_number" disabled>
          </div>
          <div class="col-md-6" v-if="user.department">
            <label class="form-label">Department</label>
            <input class="form-control" :value="user.department" disabled>
          </div>
          <div class="col-md-6">
            <label class="form-label" for="pname">Name *</label>
            <input id="pname" class="form-control" v-model.trim="form.name" required maxlength="100">
          </div>
          <div class="col-md-6">
            <label class="form-label" for="pphone">Phone</label>
            <input id="pphone" type="tel" class="form-control" v-model.trim="form.phone" pattern="[0-9+\\- ]{7,15}" title="7 to 15 digits">
          </div>
          <div class="col-md-6" v-if="user.role === 'student'">
            <label class="form-label" for="pprog">Program</label>
            <input id="pprog" class="form-control" v-model.trim="form.program" maxlength="100">
          </div>
          <div class="col-md-6" v-if="user.role === 'examiner'">
            <label class="form-label" for="pdes">Designation</label>
            <input id="pdes" class="form-control" v-model.trim="form.designation" maxlength="100">
          </div>
        </div>
        <hr>
        <h6>Change password <span class="text-muted small fw-normal">(leave empty to keep the current one)</span></h6>
        <div class="row g-3">
          <div class="col-md-6">
            <label class="form-label" for="cur">Current password</label>
            <input id="cur" type="password" class="form-control" v-model="form.current_password" :required="!!form.new_password" autocomplete="current-password">
          </div>
          <div class="col-md-6">
            <label class="form-label" for="newp">New password</label>
            <input id="newp" type="password" class="form-control" v-model="form.new_password" minlength="8" autocomplete="new-password">
          </div>
        </div>
      </div>
      <div class="card-footer bg-white text-end">
        <button class="btn btn-primary" :disabled="busy">Save changes</button>
      </div>
    </form>
  </div>`,
  data() {
    const user = store.user || {};
    return {
      form: {
        name: user.name, phone: user.phone || '', program: user.program || '',
        designation: user.designation || '', current_password: '', new_password: '',
      },
    };
  },
  computed: {
    user() {
      return store.user || {};
    },
  },
  async mounted() {
    // Refresh the saved copy of the user (the admin may have changed something)
    try {
      const { user } = await authApi.me();
      updateUser(user);
      Object.assign(this.form, { name: user.name, phone: user.phone || '', program: user.program || '',
        designation: user.designation || '' });
    } catch (e) {
      // keep the saved copy; a 401 already sends the user to the login page
    }
  },
  methods: {
    async save() {
      const data = await this.runAction(() => authApi.updateProfile(this.form));
      if (!data) return;
      updateUser(data.user);
      this.form.current_password = '';
      this.form.new_password = '';
    },
  },
};
