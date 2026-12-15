// Offline support: the festival grounds can have weak signal.
const V = "awda-v3";
const CORE = ["./", "index.html", "s.html", "passport.html", "explore.html", "join.html", "rafeeq.html", "impact.html", "verify.html", "pitch.html", "test.html",
  "assets/app.css", "assets/app.js", "assets/i18n.js", "assets/icon.svg", "data/producers.json", "data/partners.json"];
self.addEventListener("install", e => e.waitUntil(caches.open(V).then(c => c.addAll(CORE)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  // our own pages and data: network first, so every visit gets the latest version; the cache is only for weak signal
  // fonts and libraries never change: cache first
  if (u.origin === location.origin) {
    e.respondWith(fetch(e.request).then(r => { if (r.ok) { const c = r.clone(); caches.open(V).then(x => x.put(e.request, c)); } return r; })
      .catch(() => caches.match(e.request, { ignoreSearch: !u.pathname.includes("/data/") })));
  } else {
    e.respondWith(caches.match(e.request).then(m => m || fetch(e.request).then(r => {
      if (r.ok && (u.hostname.endsWith("gstatic.com") || u.hostname.endsWith("googleapis.com") || u.hostname === "cdn.jsdelivr.net")) { const c = r.clone(); caches.open(V).then(x => x.put(e.request, c)); }
      return r;
    })));
  }
});
