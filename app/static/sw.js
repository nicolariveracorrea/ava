/* Ava — service worker (PWA) */
const CACHE = "ava-shell-v19";
const ASSETS = [
  "/static/styles.css",
  "/static/theme-studio.css",
  "/static/theme-neon.css",
  "/static/app.js?v=19",
  "/static/icon.svg",
  "/static/icon-64.png",
  "/static/icon-192.png",
  "/static/icon-512.png",
  "/static/ava_welcome.mp3",
  "/static/offline.html",
  "/manifest.webmanifest",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET" || url.pathname.startsWith("/api/")) {
    return;
  }

  // El HTML lleva el token de la app: siempre red, nunca caché.
  if (url.pathname === "/" || url.pathname === "/index.html") {
    event.respondWith(fetch(request).catch(() => caches.match("/static/offline.html")));
    return;
  }

  event.respondWith(
    caches.match(request).then((hit) => {
      if (hit) return hit;
      return fetch(request).then((response) => {
        if (response.ok && url.origin === self.location.origin) {
          const clone = response.clone();
          caches.open(CACHE).then((cache) => cache.put(request, clone));
        }
        return response;
      });
    })
  );
});
