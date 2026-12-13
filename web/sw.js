/* Service worker simple para JCEL Dashboard (PWA instalable).
   - API (/api/): network-only (datos reales, no cachear).
   - Assets estáticos: cache-first con actualización en segundo plano.
*/

const CACHE = "jcel-shell-v2";
const SHELL = [
  "/",
  "/index.html",
  "/css/theme.css",
  "/css/mobile.css",
  "/js/main.js",
  "/js/api.js",
  "/js/auth.js",
  "/js/nav.js",
  "/js/ui.js",
  "/js/scanner.js",
  "/js/views/home.js",
  "/js/views/inventory.js",
  "/js/views/sales.js",
  "/js/views/repairs.js",
  "/js/views/portability.js",
  "/assets/logo.png",
  "/manifest.webmanifest",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // nunca cachear API

  event.respondWith(
    caches.match(req).then((cached) => {
      const fetchPromise = fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() => cached);
      return cached || fetchPromise;
    })
  );
});
