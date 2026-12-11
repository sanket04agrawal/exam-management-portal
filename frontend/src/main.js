// Entry point of the VueJS frontend (Vite builds the app from this file).
// The frontend is a separate app: it only talks to the Flask API through src/api/.
import 'bootstrap/dist/css/bootstrap.min.css';
import './assets/style.css';
import { createApp } from 'vue';
import { AppNavbar, ChartBox, LoadingBlock, PaginationBar, StatCard, StatusBadge, ToastArea } from './components.js';
import { router } from './router.js';

const App = {
  template: `
    <app-navbar></app-navbar>
    <toast-area></toast-area>
    <main><router-view :key="$route.path"></router-view></main>`,
};

const app = createApp(App);
app.component('app-navbar', AppNavbar);
app.component('toast-area', ToastArea);
app.component('status-badge', StatusBadge);
app.component('stat-card', StatCard);
app.component('loading-block', LoadingBlock);
app.component('chart-box', ChartBox);
app.component('pagination-bar', PaginationBar);
app.use(router);
app.mount('#app');

// "Add to desktop": the service worker (public/sw.js) is used only in the built app.
// During development it is removed so it can never serve outdated files.
if ('serviceWorker' in navigator) {
  if (import.meta.env.PROD) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('./sw.js').catch(() => {});
    });
  } else {
    navigator.serviceWorker.getRegistrations().then((list) => list.forEach((r) => r.unregister()));
  }
}
