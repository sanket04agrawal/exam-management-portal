// Shared loading / error / busy handling, so every page behaves the same way.
//
//   mixins: [loader]
//   this.fetchData(() => adminApi.courses(params), (data) => { this.courses = data.courses; })
//     - shows the spinner on the first load, keeps the old rows on later reloads
//     - clears the previous error before every request
//     - ignores out-of-date responses (e.g. from earlier keystrokes in a search box)
//
//   mixins: [actions]
//   const data = await this.runAction(() => adminApi.deleteCourse(id));
//     - disables buttons while busy, shows the API's message (and warning) as a toast
import { notify } from './store.js';

export const loader = {
  data() {
    return { loading: true, refreshing: false, error: '' };
  },
  created() {
    this.latestRequest = 0;
  },
  methods: {
    async fetchData(request, apply) {
      const id = ++this.latestRequest;
      this.refreshing = true;
      this.error = '';
      try {
        const data = await request();
        if (id !== this.latestRequest) return null; // a newer request was started meanwhile
        apply(data);
        return data;
      } catch (e) {
        if (id === this.latestRequest) this.error = e.message;
        return null;
      } finally {
        if (id === this.latestRequest) {
          this.loading = false;
          this.refreshing = false;
        }
      }
    },
  },
};

export const actions = {
  data() {
    return { busy: false };
  },
  methods: {
    async runAction(request, { quiet = false } = {}) {
      if (this.busy) return null;
      this.busy = true;
      try {
        const data = await request();
        if (!quiet && data && data.message) notify(data.message);
        if (data && data.warning) notify(data.warning, 'warning', 8);
        return data || {};
      } catch (e) {
        notify(e.message, 'danger', 6);
        return null;
      } finally {
        this.busy = false;
      }
    },
  },
};
