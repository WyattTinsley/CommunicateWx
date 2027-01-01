// CommunicateWeather home screen app helper. It does NOT store maps or website pages (weather has to be fresh, and the site
// already reloads itself when a new version goes live). Its jobs: if a page can't load because there's no connection,
// show a friendly offline page instead of the browser's error; and for people who turned on "Notify me", open the
// right page when an alert notification is tapped and (where the browser allows background checks) look for new alerts.
const C="cwx-offline-3",SET="cwx-set",OFF="offline.html";
// The phone app (phone.html) does open with no signal: its own few files are kept, always replaced by the newest copy when online.
const PH="cwx-phone",PHF=/\/(phone\.(html|js|css)|smooth\.js|logo-app\.svg|manifest\.webmanifest)$/;
self.addEventListener("install",e=>{e.waitUntil(caches.open(C).then(c=>c.addAll([OFF,"icon-192.png","style.css"])).then(()=>self.skipWaiting()))});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C&&k!==SET&&k!==PH).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{const u=new URL(e.request.url);
  if(e.request.method==="GET"&&u.origin===location.origin&&PHF.test(u.pathname)&&!u.pathname.startsWith("/test/")){
    e.respondWith(fetch(e.request).then(r=>{if(r.ok){const k=r.clone();e.waitUntil(caches.open(PH).then(c=>c.put(u.pathname,k)))}return r}).catch(()=>caches.open(PH).then(c=>c.match(u.pathname)).then(r=>r||caches.open(C).then(c=>c.match(OFF)))));return}
  if(e.request.mode!=="navigate")return;
  e.respondWith(fetch(e.request).catch(()=>caches.open(C).then(c=>c.match(OFF))))});
self.addEventListener("notificationclick",e=>{e.notification.close();const u=new URL((e.notification.data&&e.notification.data.url)||"index.html",self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({type:"window",includeUncontrolled:true}).then(cs=>{const c=cs.find(x=>"focus"in x);
    if(c)return c.focus().then(w=>w&&w.navigate?w.navigate(u).catch(()=>{}):null).catch(()=>self.clients.openWindow(u));return self.clients.openWindow(u)}))});
// Background check (Chrome on Android, with the site installed): the same test the pages run, against the National Weather Service
const RANK=e=>/Warning/.test(e)?3:/Watch/.test(e)?2:/Advisory/.test(e)?1:0;
async function alertSync(){const c=await caches.open(SET),r=await c.match("alertme.json");if(!r)return;const s=await r.json();if(!s.on||!s.ap)return;
  const j=await fetch(`https://api.weather.gov/alerts/active?status=actual&point=${(+s.ap.lat).toFixed(4)},${(+s.ap.lon).toFixed(4)}`,{headers:{Accept:"application/geo+json"}}).then(x=>x.ok?x.json():null);if(!j)return;
  const seen=s.seen||{},now=Date.now(),lv=+s.lvl||2;
  for(const f of j.features||[]){const p=f.properties||{};if(RANK(p.event||"")<lv||/^\/O\.(CAN|UPG)\./.test(((p.parameters||{}).VTEC||[])[0]))continue;      // CAN, UPG: cancelled or replaced
    const m=/\/O\.\w+\.(\w{4})\.(\w\w)\.(\w)\.(\d{4})\./.exec(((p.parameters||{}).VTEC||[])[0]||""),k=m?[m[1].slice(1),m[2]+"."+m[3],+m[4]].join("."):(p.event||"")+"|"+(p.ends||p.expires||"");
    if(!seen[k]){const end=p.ends||p.expires;await self.registration.showNotification(`${p.event} · ${s.ap.n}`,{body:(end?`Until ${new Date(end).toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit",...(s.ap.tz?{timeZone:s.ap.tz}:{})})}. `:"")+"From the National Weather Service. Tap for the details.",tag:"cwx-"+k,icon:"icon-192.png",badge:"icon-192.png",data:{url:"forecast.html#ap="+s.ap.id}})}
    seen[k]=Date.parse(p.ends||p.expires)||now+864e5}
  for(const k in seen)if(seen[k]<now-36e5)delete seen[k];
  s.seen=seen;await c.put("alertme.json",new Response(JSON.stringify(s),{headers:{"content-type":"application/json"}}))}
self.addEventListener("periodicsync",e=>{if(e.tag==="cwx-alerts")e.waitUntil(alertSync().catch(()=>{}))});
