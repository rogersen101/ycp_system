const CACHE_NAME = "ycp-shell-v1";
const OFFLINE_URL = "/static/pwa/offline.html";
const SHELL_ASSETS = [
  OFFLINE_URL,
  "/static/pwa/manifest.webmanifest",
  "/static/pwa/pwa.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(SHELL_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key.startsWith("ycp-shell-") && key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Never cache POST/PUT/PATCH/DELETE requests or cross-origin requests.
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  // Cache only static assets. Do not cache authenticated HTML, API responses,
  // evidence uploads, downloads, or other private user data.
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((response) => {
          if (response.ok && response.type === "basic") {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return response;
        });
      })
    );
    return;
  }

  // Navigation requests use the network. If unavailable, show the generic
  // offline page; do not store or replay private page content.
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() => caches.match(OFFLINE_URL))
    );
  }
});
