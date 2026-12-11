// Frontend settings, read from frontend/.env by Vite (only VITE_* variables reach this code).
// The values are fixed when `npm run dev` starts or when `npm run build` runs,
// so restart / rebuild after changing .env.
const env = import.meta.env;

function flag(value, fallback) {
  return value === undefined || value === '' ? fallback : String(value).toLowerCase() === 'true';
}

export const config = {
  apiBaseUrl: (env.VITE_API_BASE_URL || 'http://localhost:5001/api').replace(/\/+$/, ''),
  requestTimeoutMs: Number(env.VITE_REQUEST_TIMEOUT_MS) || 20000,
  // Demo logins on the login page: on in development unless .env says otherwise
  showDemoAccounts: flag(env.VITE_SHOW_DEMO_ACCOUNTS, env.DEV),
};
