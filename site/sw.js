// CommunicateWx home screen app helper. It does NOT store maps or pages (weather has to be fresh, and the site
// already reloads itself when a new version goes live). Its only job: if a page can't load because there's no
// connection, show a friendly offline page instead of the browser's error.
const C="cwx-offline-1",OFF="offline.html";
self.addEventListener("install",e=>{e.waitUntil(caches.open(C).then(c=>c.addAll([OFF,"icon-192.png","style.css"])).then(()=>self.skipWaiting()))});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{if(e.request.mode!=="navigate")return;
  e.respondWith(fetch(e.request).catch(()=>caches.open(C).then(c=>c.match(OFF))))});
