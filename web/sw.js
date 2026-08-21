const CACHE_NAME = "lims-concreto-v23";
const ASSETS = [
  "/",
  "/index.html",
  "/styles.css?v=visual-4",
  "/styles/base.css",
  "/styles/layout.css",
  "/styles/forms.css",
  "/styles/auth.css",
  "/styles/muestreo/draft.css",
  "/styles/muestreo/evidence.css",
  "/styles/muestreo/panels.css",
  "/styles/muestreo/specimens.css",
  "/styles/muestreo/stepper.css",
  "/styles/inventario.css",
  "/styles/operacion.css",
  "/styles/tablero.css",
  "/styles/trazabilidad.css",
  "/styles/rupturas.css",
  "/styles/ensayes.css",
  "/styles/migracion.css",
  "/styles/responsive.css",
  "/app.js?v=visual-4",
  "/js/api.js",
  "/js/auth.js",
  "/js/admin.js",
  "/js/catalogos.js",
  "/js/dom.js",
  "/js/ensayes.js",
  "/js/inventario.js",
  "/js/migracion.js",
  "/js/muestreo.js",
  "/js/muestreo/build.js",
  "/js/muestreo/draft.js",
  "/js/muestreo/especimenes.js",
  "/js/muestreo/evidencia.js",
  "/js/muestreo/reset.js",
  "/js/muestreo/resumen.js",
  "/js/muestreo/validacion.js",
  "/js/operacion.js",
  "/js/records.js",
  "/js/rupturas.js",
  "/js/store.js",
  "/js/tablero.js",
  "/js/toast.js",
  "/js/trazabilidad.js",
  "/js/shared/sync.js",
  "/js/shared/state.js",
  "/js/shared/ui.js",
  "/manifest.json",
];

self.addEventListener("install", (event) => {
  self.skipWaiting();
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        return response;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match("/"))),
  );
});
