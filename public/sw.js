const CACHE_NAME = 'chainlit-pwa-v1';
const urlsToCache = [
  '/',
  '/public/manifest.json',
  '/public/favicon.png',
  '/public/favicon_192.png',
  // Add other static assets as needed, e.g., '/logo_light.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(urlsToCache))
  );
});

self.addEventListener('fetch', (event) => {
  event.respondWith(
    caches.match(event.request)
      .then((response) => response || fetch(event.request))
  );
});