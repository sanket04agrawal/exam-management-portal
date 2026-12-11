// The one HTTP client used to talk to the Flask REST API.
// - the API address comes from frontend/.env (VITE_API_BASE_URL via src/config.js), never from components
// - adds the JWT token, sends/receives JSON, applies a timeout
// - turns every failure into an ApiError with a message that can be shown to the user
import { config } from '../config.js';
import { clearSession, store } from '../store.js';

export const API_BASE_URL = config.apiBaseUrl;
const TIMEOUT_MS = config.requestTimeoutMs;

export class ApiError extends Error {
  constructor(message, status = 0, code = 'error', details = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status; // HTTP status (0 = the server could not be reached)
    this.code = code; // e.g. "conflict", "not_found", "network_error"
    this.details = details;
  }
}

// Build "?a=1&b=2" from an object, skipping empty values
export function queryString(params = {}) {
  const parts = Object.entries(params)
    .filter(([, value]) => value !== '' && value !== null && value !== undefined)
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(value)}`);
  return parts.length ? `?${parts.join('&')}` : '';
}

function sessionExpired() {
  clearSession();
  const next = window.location.hash.replace(/^#/, '');
  if (!next.startsWith('/login')) {
    window.location.hash = `#/login${next && next !== '/' ? `?next=${encodeURIComponent(next)}` : ''}`;
  }
}

export async function request(path, { method = 'GET', body, query, raw = false } = {}) {
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (store.token) headers.Authorization = `Bearer ${store.token}`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}${queryString(query)}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (e) {
    if (e.name === 'AbortError') {
      throw new ApiError('The server took too long to respond. Please try again.', 0, 'timeout');
    }
    throw new ApiError(`Cannot reach the server at ${API_BASE_URL}. Is the backend running?`, 0, 'network_error');
  } finally {
    clearTimeout(timer);
  }

  if (raw && response.ok) return response; // e.g. downloading a file

  let data = {};
  try {
    data = await response.json();
  } catch (e) {
    data = {};
  }

  // Token expired or account deactivated -> back to the login page
  if (response.status === 401 && store.token) sessionExpired();
  if (!response.ok) {
    throw new ApiError(data.message || `Request failed (${response.status})`, response.status,
      data.error || 'error', data.details || null);
  }
  return data;
}

export const http = {
  get: (path, query) => request(path, { query }),
  post: (path, body) => request(path, { method: 'POST', body }),
  put: (path, body) => request(path, { method: 'PUT', body }),
  patch: (path, body) => request(path, { method: 'PATCH', body }),
  delete: (path) => request(path, { method: 'DELETE' }),
};

// Download a file from the API (with the token) and save it under `filename`
export async function download(path, filename) {
  const response = await request(path, { raw: true });
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
