// Keeps a copy of the app on the phone so it opens without internet. scripts/stamp.mjs fills in the next two lines.
const VERSION = 'lock-in-120d7f192684';
const FILES = ["app.js","focus.js","fonts/figtree.woff2","hub.js","icons/180.png","icons/192.png","icons/512.png","./","manifest.webmanifest","records.js","screens/checkin.js","screens/forms.js","screens/missed.js","screens/month.js","screens/settings.js","screens/setup.js","screens/today.js","style.css","times.js","ui.js","vendor/adhan.js"];

self.addEventListener('install', e => e.waitUntil(
  caches.open(VERSION).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting()))); // the next opening gets the new version
// Other apps can share this address, so only this app's old copies are deleted.
self.addEventListener('activate', e => e.waitUntil(
  caches.keys().then(all => Promise.all(all.filter(k => k.startsWith('lock-in-') && k !== VERSION).map(k => caches.delete(k))))));
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const key = e.request.mode === 'navigate' ? './' : url.origin + url.pathname;
  e.respondWith(caches.open(VERSION).then(c => c.match(key)).then(hit => hit ?? fetch(e.request)));
});
