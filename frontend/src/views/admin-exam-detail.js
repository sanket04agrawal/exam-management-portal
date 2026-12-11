// Admin: one examination - timeline/status actions, examiners, rubric, slots, bookings, results.
import { adminApi } from '../api/index.js';
import { formatDate, formatDateTime, marks, todayIso } from '../helpers.js';
import { actions, loader } from '../mixins.js';
import { notify } from '../store.js';

const ACTION_LABELS = {
  open_slot_creation: ['Open slot creation', 'btn-info'],
  close_slot_creation: ['Close slot creation', 'btn-outline-secondary'],
  open_booking: ['Open student booking', 'btn-success'],
  close_booking: ['Close booking', 'btn-warning'],
  complete: ['Mark examination completed', 'btn-dark'],
};
const EMPTY_RUBRIC = { id: null, criterion: '', max_marks: 10, weightage: '', description: '' };

export const AdminExamDetail = {
  mixins: [loader, actions],
  template: `
  <div class="container-fluid px-3 px-lg-4 py-4">
    <router-link to="/admin/exams" class="small">&larr; All examinations</router-link>
    <loading-block :loading="loading" :error="error">
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mt-2 mb-3">
        <div>
          <h3 class="page-title">{{ exam.name }} <status-badge :status="exam.status"></status-badge></h3>
          <div class="text-muted">{{ exam.course_code }} - {{ exam.course_name }} &middot; {{ exam.exam_type }}
            &middot; {{ exam.duration_minutes }} min &middot; {{ exam.max_marks }} marks</div>
        </div>
        <div class="d-flex flex-wrap gap-2">
          <button v-for="action in allowedActions" :key="action" class="btn btn-sm" :class="ACTION_LABELS[action][1]"
                  :disabled="busy" @click="changeStatus(action)">{{ ACTION_LABELS[action][0] }}</button>
          <button v-if="unpublished" class="btn btn-sm btn-primary" :disabled="busy" @click="publish">Publish results ({{ unpublished }})</button>
          <router-link v-if="exam.status !== 'Completed'" class="btn btn-sm btn-outline-primary" :to="'/admin/exams/' + exam.id + '/edit'">Edit</router-link>
          <button v-if="!bookings.length" class="btn btn-sm btn-outline-danger" @click="removeExam">Delete</button>
        </div>
      </div>

      <div class="row g-3 mb-3">
        <div class="col-lg-8">
          <div class="card h-100"><div class="card-body">
            <h6>Timeline</h6>
            <div class="row small g-2">
              <div class="col-sm-6">
                <div class="border rounded p-2" :class="{ 'border-info': exam.slot_creation_open }">
                  <div class="fw-semibold">Examiner slot creation</div>
                  {{ formatDate(exam.slot_creation_start) }} - {{ formatDate(exam.slot_creation_end) }}
                  <div :class="exam.slot_creation_open ? 'text-success' : 'text-muted'">{{ exam.slot_creation_open ? 'Open now' : 'Not open now' }}</div>
                </div>
              </div>
              <div class="col-sm-6">
                <div class="border rounded p-2" :class="{ 'border-success': exam.booking_open }">
                  <div class="fw-semibold">Student booking</div>
                  {{ formatDate(exam.booking_start) }} - {{ formatDate(exam.booking_end) }}
                  <div :class="exam.booking_open ? 'text-success' : 'text-muted'">{{ exam.booking_open ? 'Open now' : 'Not open now' }}</div>
                </div>
              </div>
            </div>
            <p class="small mt-3 mb-1" v-if="exam.description"><b>Description:</b> {{ exam.description }}</p>
            <p class="small mb-0" v-if="exam.instructions"><b>Instructions:</b> {{ exam.instructions }}</p>
            <p class="small mb-0 mt-2" v-if="exam.results_published"><b>Results published:</b> {{ formatDateTime(exam.results_published_at) }}</p>
          </div></div>
        </div>
        <div class="col-lg-4">
          <div class="card h-100"><div class="card-body">
            <h6>Assigned examiners</h6>
            <div class="form-check" v-for="e in allExaminers" :key="e.id">
              <input class="form-check-input" type="checkbox" :id="'ex' + e.id" :value="e.id" v-model="selectedExaminers">
              <label class="form-check-label" :for="'ex' + e.id">{{ e.name }} <span class="text-muted small">({{ e.department }})</span></label>
            </div>
            <button class="btn btn-sm btn-outline-primary mt-2" :disabled="busy" @click="saveExaminers">Save examiners</button>
          </div></div>
        </div>
      </div>

      <ul class="nav nav-tabs mb-0">
        <li class="nav-item" v-for="tab in tabs" :key="tab[0]">
          <button class="nav-link" :class="{ active: activeTab === tab[0] }" @click="activeTab = tab[0]">{{ tab[1] }}</button>
        </li>
      </ul>
      <div class="card rounded-top-0"><div class="card-body">

        <!-- Rubric -->
        <div v-if="activeTab === 'rubric'">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <div>Total weightage: <b :class="totalWeightage === 100 ? 'text-success' : 'text-danger'">{{ totalWeightage }}%</b>&nbsp;
              <span class="small text-muted">(must be 100% before slot creation opens)</span></div>
            <button v-if="!rubricsLocked && !rubricForm" class="btn btn-sm btn-primary" @click="rubricForm = { ...EMPTY_RUBRIC }">+ Add criterion</button>
          </div>
          <div v-if="rubricsLocked" class="alert alert-secondary py-2 small">Rubric is locked because students have already been evaluated.</div>
          <form v-if="rubricForm" class="border rounded p-3 mb-3 bg-light" @submit.prevent="saveRubric">
            <div class="row g-2">
              <div class="col-md-4"><label class="form-label small">Criterion name *</label>
                <input class="form-control form-control-sm" v-model.trim="rubricForm.criterion" required maxlength="100"></div>
              <div class="col-6 col-md-2"><label class="form-label small">Maximum marks *</label>
                <input type="number" class="form-control form-control-sm" v-model.number="rubricForm.max_marks" required min="0.5" max="1000" step="0.5"></div>
              <div class="col-6 col-md-2"><label class="form-label small">Weightage % *</label>
                <input type="number" class="form-control form-control-sm" v-model.number="rubricForm.weightage" required min="0.5" max="100" step="0.5"></div>
              <div class="col-md-4"><label class="form-label small">Description</label>
                <input class="form-control form-control-sm" v-model.trim="rubricForm.description" maxlength="500"></div>
            </div>
            <div class="text-end mt-2">
              <button type="button" class="btn btn-sm btn-light me-2" @click="rubricForm = null">Cancel</button>
              <button class="btn btn-sm btn-primary" :disabled="busy">Save criterion</button>
            </div>
          </form>
          <div class="table-responsive">
            <table class="table table-sm mb-0">
              <thead><tr><th>Criterion</th><th>Maximum marks</th><th>Weightage</th><th>Description</th><th></th></tr></thead>
              <tbody>
                <tr v-for="r in rubrics" :key="r.id">
                  <td class="fw-semibold">{{ r.criterion }}</td><td>{{ r.max_marks }}</td><td>{{ r.weightage }}%</td>
                  <td class="wrap small">{{ r.description }}</td>
                  <td class="text-end" v-if="!rubricsLocked">
                    <button class="btn btn-sm btn-outline-primary me-1" @click="rubricForm = { ...r }">Edit</button>
                    <button class="btn btn-sm btn-outline-danger" @click="deleteRubric(r)">Delete</button>
                  </td><td v-else></td>
                </tr>
                <tr v-if="!rubrics.length"><td colspan="5" class="text-muted text-center py-3">No criteria yet.</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Slots -->
        <div v-if="activeTab === 'slots'">
          <div v-if="slotEdit" class="border rounded p-3 mb-3 bg-light">
            <form v-if="slotEdit.mode === 'reschedule'" @submit.prevent="rescheduleSlot">
              <h6>Reschedule slot (exceptional situation) - booked students are emailed</h6>
              <div class="row g-2">
                <div class="col-6 col-md-3"><label class="form-label small">Date *</label>
                  <input type="date" class="form-control form-control-sm" v-model="slotEdit.date" :min="today" required></div>
                <div class="col-3 col-md-2"><label class="form-label small">Start *</label>
                  <input type="time" class="form-control form-control-sm" v-model="slotEdit.start_time" required></div>
                <div class="col-3 col-md-2"><label class="form-label small">End *</label>
                  <input type="time" class="form-control form-control-sm" v-model="slotEdit.end_time" required></div>
                <div class="col-md-2"><label class="form-label small">Venue</label>
                  <input class="form-control form-control-sm" v-model.trim="slotEdit.venue" maxlength="200"></div>
                <div class="col-md-3"><label class="form-label small">Meeting link</label>
                  <input type="url" class="form-control form-control-sm" v-model.trim="slotEdit.meeting_link" maxlength="300"></div>
              </div>
              <div class="text-end mt-2">
                <button type="button" class="btn btn-sm btn-light me-2" @click="slotEdit = null">Cancel</button>
                <button class="btn btn-sm btn-primary" :disabled="busy">Reschedule</button>
              </div>
            </form>
            <form v-else @submit.prevent="changeExaminer">
              <h6>Change examiner of {{ slotEdit.label }}</h6>
              <div class="d-flex flex-wrap gap-2">
                <select class="form-select form-select-sm w-auto" v-model="slotEdit.examiner_id" required>
                  <option value="" disabled>Choose examiner</option>
                  <option v-for="e in exam.examiners" :key="e.id" :value="e.id" :disabled="e.id === slotEdit.current">{{ e.name }}</option>
                </select>
                <button type="button" class="btn btn-sm btn-light" @click="slotEdit = null">Cancel</button>
                <button class="btn btn-sm btn-primary" :disabled="busy">Change examiner</button>
              </div>
              <div class="small text-muted mt-1">Only examiners assigned to this examination are listed.</div>
            </form>
          </div>
          <div class="table-responsive">
            <table class="table table-sm table-hover mb-0">
              <thead><tr><th>Date & time</th><th>Examiner</th><th>Venue / link</th><th>Capacity</th><th>Booked</th><th>Seats left</th><th>Status</th><th class="text-end">Actions</th></tr></thead>
              <tbody>
                <tr v-for="s in slots" :key="s.id">
                  <td>{{ s.label }}</td><td>{{ s.examiner_name }}</td>
                  <td class="small">{{ s.venue }} <a v-if="s.meeting_link" :href="s.meeting_link" target="_blank" rel="noopener">link</a></td>
                  <td>{{ s.capacity }}</td><td>{{ s.booked_count }}</td><td>{{ s.available_seats }}</td>
                  <td><status-badge :status="s.status"></status-badge></td>
                  <td class="text-end">
                    <template v-if="s.status !== 'Cancelled' && s.status !== 'Completed'">
                      <button class="btn btn-sm btn-outline-primary me-1" @click="startReschedule(s)">Reschedule</button>
                      <button class="btn btn-sm btn-outline-primary me-1" @click="slotEdit = { mode: 'examiner', id: s.id, label: s.label, current: s.examiner_id, examiner_id: '' }">Change examiner</button>
                      <button v-if="!s.booked_count" class="btn btn-sm btn-outline-danger" @click="cancelSlot(s)">Cancel</button>
                    </template>
                  </td>
                </tr>
                <tr v-if="!slots.length"><td colspan="8" class="text-muted text-center py-3">Examiners have not created slots yet.</td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Bookings -->
        <div v-if="activeTab === 'bookings'">
          <div class="table-responsive">
            <table class="table table-sm table-hover mb-0">
              <thead><tr><th>Student</th><th>Roll no.</th><th>Slot</th><th>Examiner</th><th>Booking</th><th>Marks</th><th>Result</th><th>Booked at</th></tr></thead>
              <tbody>
                <tr v-for="b in bookings" :key="b.id" role="button" @click="$router.push('/admin/bookings/' + b.id)">
                  <td>{{ b.student_name }}</td><td>{{ b.roll_number }}</td><td>{{ b.slot.label }}</td><td>{{ b.slot.examiner_name }}</td>
                  <td><status-badge :status="b.status"></status-badge></td>
                  <td>{{ b.evaluation ? marks(b.evaluation.total_marks) + ' / ' + exam.max_marks : '-' }}</td>
                  <td><status-badge v-if="b.evaluation" :status="b.evaluation.status"></status-badge></td>
                  <td>{{ formatDateTime(b.booked_at) }}</td>
                </tr>
                <tr v-if="!bookings.length"><td colspan="8" class="text-muted text-center py-3">No bookings yet.</td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div></div>
    </loading-block>
  </div>`,
  data() {
    return {
      ACTION_LABELS, EMPTY_RUBRIC,
      exam: null, rubrics: [], rubricsLocked: false, slots: [], bookings: [], allExaminers: [],
      allowedActions: [], unpublished: 0, selectedExaminers: [],
      activeTab: 'rubric', rubricForm: null, slotEdit: null, today: todayIso(),
    };
  },
  computed: {
    examId() {
      return this.$route.params.id;
    },
    // Calculated by the backend (it also enforces the 100% rule)
    totalWeightage() {
      return this.exam ? Math.round(this.exam.total_weightage * 100) / 100 : 0;
    },
    tabs() {
      return [['rubric', `Rubric (${this.rubrics.length})`], ['slots', `Slots (${this.slots.length})`], ['bookings', `Bookings (${this.bookings.length})`]];
    },
  },
  mounted() {
    this.load();
  },
  methods: {
    formatDate, formatDateTime, marks,
    load() {
      return this.fetchData(() => adminApi.exam(this.examId), (data) => {
        Object.assign(this, {
          exam: data.exam, rubrics: data.rubrics, rubricsLocked: data.rubrics_locked, slots: data.slots,
          bookings: data.bookings, allExaminers: data.all_examiners, allowedActions: data.allowed_actions,
          unpublished: data.unpublished, selectedExaminers: data.exam.examiners.map((e) => e.id),
        });
      });
    },
    // Runs an API call, shows its message (and warning) and reloads the page data
    async act(request) {
      const data = await this.runAction(request);
      if (data) await this.load();
      return !!data;
    },
    changeStatus(action) {
      if (confirm(`${ACTION_LABELS[action][0]}?`)) this.act(() => adminApi.changeExamStatus(this.examId, action));
    },
    publish() {
      if (confirm(`Publish ${this.unpublished} result(s)? Students will be emailed.`)) this.act(() => adminApi.publishResults(this.examId));
    },
    async removeExam() {
      if (!confirm('Delete this examination?')) return;
      if (await this.runAction(() => adminApi.deleteExam(this.examId))) this.$router.push('/admin/exams');
    },
    saveExaminers() {
      this.act(() => adminApi.assignExaminers(this.examId, this.selectedExaminers));
    },
    async saveRubric() {
      const { id, criterion, max_marks, weightage, description } = this.rubricForm;
      const rubric = { criterion, max_marks, weightage, description };
      const ok = await this.act(() => (id ? adminApi.updateRubric(id, rubric) : adminApi.createRubric(this.examId, rubric)));
      if (ok) this.rubricForm = null;
    },
    deleteRubric(r) {
      if (confirm(`Remove criterion "${r.criterion}"?`)) this.act(() => adminApi.deleteRubric(r.id));
    },
    startReschedule(s) {
      this.slotEdit = { mode: 'reschedule', id: s.id, date: s.date, start_time: s.start_time, end_time: s.end_time,
        venue: s.venue || '', meeting_link: s.meeting_link || '' };
    },
    async rescheduleSlot() {
      const { id, date, start_time, end_time, venue, meeting_link } = this.slotEdit;
      if (end_time <= start_time) {
        notify('End time must be after start time.', 'danger');
        return;
      }
      if (!venue && !meeting_link) {
        notify('Enter a venue or a meeting link.', 'danger');
        return;
      }
      const ok = await this.act(() => adminApi.rescheduleSlot(id, { date, start_time, end_time, venue, meeting_link }));
      if (ok) this.slotEdit = null;
    },
    async changeExaminer() {
      if (await this.act(() => adminApi.changeSlotExaminer(this.slotEdit.id, this.slotEdit.examiner_id))) this.slotEdit = null;
    },
    cancelSlot(s) {
      if (confirm(`Cancel the slot on ${s.label}?`)) this.act(() => adminApi.cancelSlot(s.id));
    },
  },
};
