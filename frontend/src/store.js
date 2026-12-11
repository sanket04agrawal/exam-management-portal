// Shared state for the whole app: the logged-in user, the JWT token and toast messages.
// The token is kept in localStorage and sent as 'Authorization: Bearer ...' by js/api/client.js.
// Vue's reactive() makes every component re-render when these values change.
import { reactive } from 'vue';

// localStorage can be unavailable (private mode, blocked storage): never let that break the app
function readSaved(key) {
  try {
    return localStorage.getItem(key);
  } catch (e) {
    return null;
  }
}

function save(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch (e) {
    // the session then only lasts until the page is reloaded
  }
}

function readUser() {
  try {
    return JSON.parse(readSaved('emp_user') || 'null');
  } catch (e) {
    return null;
  }
}

export const store = reactive({
  token: readSaved('emp_token'),
  user: readSaved('emp_token') ? readUser() : null, // no token = not logged in
  toasts: [],
});

export function setSession(token, user) {
  store.token = token;
  store.user = user;
  save('emp_token', token);
  save('emp_user', JSON.stringify(user));
}

export function updateUser(user) {
  store.user = user;
  save('emp_user', JSON.stringify(user));
}

export function clearSession() {
  store.token = null;
  store.user = null;
  save('emp_token', null);
  save('emp_user', null);
}

let nextToastId = 1;

// notify('Saved!')  or  notify('Something failed', 'danger')
export function notify(message, type = 'success', seconds = 4) {
  const id = nextToastId++;
  store.toasts.push({ id, message, type });
  setTimeout(() => {
    store.toasts = store.toasts.filter((t) => t.id !== id);
  }, seconds * 1000);
}
