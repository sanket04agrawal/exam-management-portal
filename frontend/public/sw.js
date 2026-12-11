// Service worker: makes the portal installable ("Add to desktop / home screen").
// Registered only by the built app (npm run build), never during development.
// Network first: always try the server, so you never see outdated pages or data.
// Only the built JS/CSS bundles (assets/, names contain a content hash) are cached,
// as an offline fallback. API calls go to the backend's origin and are never touched.
const CACHE = 'emp-assets-v3';

self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  // Remove caches of older versions of this service worker
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin
      || !url.pathname.includes('/assets/')) return;
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        return response;
      })
      .catch(() => caches.match(event.request)),
  );
});
