// Vite configuration for the Vue frontend.
//   npm run dev      -> development server with hot reload   (http://127.0.0.1:8080)
//   npm run build    -> production files in dist/
//   npm run preview  -> serve dist/ locally to check the build
// Settings come from frontend/.env (see .env.example). The backend has its own
// backend/.env, so no backend secret is ever in a file Vite reads.
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), ''); // all variables, for this file only
  const apiOrigin = new URL(env.VITE_API_BASE_URL || 'http://localhost:5001/api').origin;
  const host = env.FRONTEND_HOST || '127.0.0.1';
  const port = Number(env.FRONTEND_PORT) || 8080;

  // Only our own files, Vue's runtime template compiler ('unsafe-eval'), and calls to the API.
  const headers = {
    'Content-Security-Policy': [
      "default-src 'self'",
      "script-src 'self' 'unsafe-eval'",
      "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data: blob:",
      `connect-src 'self' ${apiOrigin}`,
      "frame-ancestors 'none'",
      "base-uri 'self'",
      "form-action 'self'",
    ].join('; '),
    'X-Content-Type-Options': 'nosniff',
  };

  return {
    base: './', // relative asset paths: dist/ can be hosted from any folder
    resolve: {
      // The components write their templates as strings, so the build of Vue that
      // includes the template compiler is used.
      alias: { vue: 'vue/dist/vue.esm-bundler.js' },
    },
    define: {
      __VUE_OPTIONS_API__: 'true',
      __VUE_PROD_DEVTOOLS__: 'false',
      __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: 'false',
    },
    server: { host, port, strictPort: true, headers },
    preview: { host, port, strictPort: true, headers },
    build: { outDir: 'dist', chunkSizeWarningLimit: 900 },
  };
});
