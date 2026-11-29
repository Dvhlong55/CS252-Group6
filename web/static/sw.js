const CACHE_NAME = 'smartroute-v3-static';

self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  // Always bypass SW for API calls and non-GET requests
  if (event.request.method !== 'GET' || url.pathname.startsWith('/api/')) return;
  // Network-first so UI fixes are always reflected immediately on refresh
  event.respondWith(
    fetch(event.request)
      .then((resp) => {
        if (resp && resp.ok && (url.pathname.startsWith('/static/') || url.pathname.startsWith('/assets/'))) {
          const clone = resp.clone();
          caches.open(CACHE_NAME).then((c) => c.put(event.request, clone)).catch(() => {});
        }
        return resp;
      })
      .catch(() => caches.match(event.request))
  );
});
