// Hikari phone app: opens instantly and still shows the app shell when the hub can't be reached.
// The Lock-in app shares this address and keeps its own copy (lock-in-*): leave that one alone.
// Network first (so updates show at once), cached copy only as a fallback. API calls are never cached.
var CACHE = "hikari-shell-v5";
var SHELL = ["/", "/history.html", "/stats.html", "/camera.html", "/app.css", "/orb.js", "/tabs.js", "/manifest.json",
             "/icon.svg", "/icon-180.png"];
self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(SHELL); }).catch(function () {}));
  self.skipWaiting();
});
self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k.indexOf("hikari-") === 0 && k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener("fetch", function (e) {
  var u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || SHELL.indexOf(u.pathname) < 0) return;
  e.respondWith(fetch(e.request).then(function (r) {
    var copy = r.clone();
    if (r.ok) caches.open(CACHE).then(function (c) { c.put(u.pathname, copy); });
    return r;
  }).catch(function () { return caches.match(u.pathname); }));
});

// Web Push from the hub (hub/web_push.py): show it, and open the app (or the page it names) when tapped.
self.addEventListener("push", function (e) {
  var d = {};
  try { d = e.data ? e.data.json() : {}; } catch (x) { d = { body: e.data ? e.data.text() : "" }; }
  var shown = self.registration.showNotification(d.title || "Hikari", {
    body: d.body || "", icon: "/icon-180.png", badge: "/icon-180.png", tag: d.tag || undefined,
    data: { url: d.url || "/" }
  });
  var badge = navigator.setAppBadge ? navigator.setAppBadge().catch(function () {}) : Promise.resolve();
  e.waitUntil(Promise.all([shown, badge]));
});
self.addEventListener("notificationclick", function (e) {
  e.notification.close();
  var url = (e.notification.data && e.notification.data.url) || "/";
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(function (list) {
    for (var i = 0; i < list.length; i++) { if ("focus" in list[i]) { list[i].navigate(url).catch(function () {}); return list[i].focus(); } }
    return self.clients.openWindow(url);
  }));
});
