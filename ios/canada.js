// ---- Canada (Wyatt, Dec 29 2026). Forecasts, readings, warnings and radar come from Environment and Climate Change Canada's open data, read by the phone itself.
// Towns, province lines and highways are packed in by prepare.py from canada.json (canada.py). prepare.py puts this file last, because it wraps what the others made.
const CAP={AB:"alberta",BC:"british columbia",MB:"manitoba",NB:"new brunswick",NL:"newfoundland and labrador",NS:"nova scotia",ON:"ontario",PE:"prince edward island",QC:"quebec",SK:"saskatchewan",YT:"yukon",NT:"northwest territories",NU:"nunavut"};
const CA=c=>!!c&&Object.hasOwn(CAP,c.st),ECC="https://api.weather.gc.ca/collections/",ECM="https://geo.weather.gc.ca/geomet?service=WMS&version=1.3.0&",ECN="Environment and Climate Change Canada";
// The town a spot belongs to: {d (degrees), x (a row of places.json)}. Downtown Buffalo and Detroit are closer to the middle of a Canadian town than to their own, so near the border
// the country is looked up first: the weather service knows which spots are inside a US county. A spot that comes with its state or province stays in that country.
async function townAt(la,lo,st){await script("learn.js");const k=Math.cos(la*Math.PI/180);let u=null,c=null;for(const x of await loadPlaces()){const d=Math.hypot(x[2]/100-la,(x[3]/100-lo)*k);if(CA({st:x[1]})){if(!c||d<c.d)c={d,x}}else if(!u||d<u.d)u={d,x}}
  if(!u||!c)return u||c;if(st)return CA({st})?c:u;const b=u.d<=c.d?u:c;if(b.d<.002||Math.max(u.d,c.d)>.6)return b;
  try{return(await twice(`https://api.weather.gov/zones?type=county&point=${la.toFixed(3)},${lo.toFixed(3)}`)).features.length?u:c.d<=u.d*2.5?c:u}catch(e){console.warn("which country:",e.message);return b}}
window.cwxCA=CAP;   // learn.js reads this so "toronto ontario" works in the town box
// the southern strip that the HRRR model covers (its own map grid, less 25 miles at the edges) gets the national radar and future radar; farther north has its own radar below
const inHR=c=>{const r=Math.PI/180,n=Math.sin(38.5*r),K=6371.229*Math.cos(38.5*r)*Math.tan(Math.PI/4+38.5*r/2)**n/n,p=(la,lo)=>{const q=K/Math.tan(Math.PI/4+la*r/2)**n,a=n*(lo+97.5)*r;return[q*Math.sin(a),-q*Math.cos(a)]},[x0,y0]=p(21.138123,-122.719528),[x,y]=p(c.la,c.lo);return x-x0>40&&y-y0>40&&x-x0<5354&&y-y0<3134};
{const f=FAR,d=dom;FAR=c=>CA(c)?!inHR(c):f(c);dom=c=>CA(c)?inHR(c)?undefined:"EC":d(c)}

// ---- the forecast: the closest of 840 city pages
let CAS=null;const caSites=()=>CAS||(CAS=J(window.cwxTest?"iphone-test.ca.json":"ca.json").catch(e=>{CAS=null;throw e}));
const caFar=(a,s)=>Math.hypot(s[1]-a.la,(s[2]-a.lo)*Math.cos(a.la*Math.PI/180));
async function caNear(p){const X=await caSites(),s=X.sites.reduce((a,b)=>caFar(p,b)<caFar(p,a)?b:a);return{id:s[0],tz:X.tz[s[3]],km:Math.round(caFar(p,s)*111)}}
const caN=o=>{const v=o&&o.value&&o.value.en;return v==null||v===""||isNaN(v)?null:+v},caS=o=>o&&typeof o.en==="string"?o.en:"",KMI=.621371,CF=c=>c==null?null:Math.round(c*1.8+32);
// a clock time in a time zone, as a time
const caAt=(k,h,z)=>{const u=Date.parse(`${k}T${String(h).padStart(2,"0")}:00:00Z`),off=t=>{const p=Object.fromEntries(new Intl.DateTimeFormat("en-US",{timeZone:z,hourCycle:"h23",year:"numeric",month:"numeric",day:"numeric",hour:"numeric",minute:"numeric"}).formatToParts(t).map(x=>[x.type,+x.value]));return Date.UTC(p.year,p.month-1,p.day,p.hour,p.minute)-t};return u-off(u-off(u))};
const caNext=k=>new Date(Date.parse(k+"T12:00:00Z")+864e5).toISOString().slice(0,10),caWet=t=>/rain|drizzle|shower|snow(?!ing)|flurr|sleet|ice pellets|thunder|hail|blizzard/i.test(t.replace(/(blowing|drifting) snow/gi,""));
// One city page as the app keeps weather: the same lists load1 in phone.js makes from weather.gov.
function caRead(P,tz,c={}){const o={h:[],d:[]},iso=t=>new Date(t).toISOString();
  for(const x of(P.hourlyForecastGroup||{}).hourlyForecasts||[]){const t=Date.parse(x.timestamp),T1=caN(x.temperature),w=x.wind||{},d=sunUp(c,t)>-.83?1:0;if(!t||T1==null)continue;const dir=caS((w.direction||{}).windDirFull)||caS((w.direction||{}).value)||caS(w.direction);
    o.h.push([iso(t),CF(T1),caN(x.lop)||0,(caN(w.speed)||0)*KMI,caDir(dir),caS(x.condition),d,caN(w.gust)?caN(w.gust)*KMI:null])}
  let k=null,was=null;for(const x of(P.forecastGroup||{}).forecasts||[]){const nm=caS((x.period||{}).textForecastName),n=/night/i.test(nm)?1:0,tp=((x.temperatures||{}).temperature||[])[0],T1=caN(tp),txt=caS(x.textSummary),sh=caS((x.abbreviatedForecast||{}).textSummary);
    if(k==null){const at=Date.parse(caS(P.forecastGroup.timestamp)),h=+new Date(at).toLocaleString("en-US",{hour:"numeric",hourCycle:"h23",timeZone:tz});k=dkey(n&&h<5?at-864e5:at,tz)}else if(!n||was)k=caNext(k);was=n;
    if(T1==null||!sh)continue;const a=caAt(k,n?18:6,tz),b=caAt(n?caNext(k):k,n?6:18,tz),in1=o.h.filter(h=>Date.parse(h[0])>=a&&Date.parse(h[0])<b).map(h=>h[2]),said=Math.max(0,...[...txt.matchAll(/(\d+) percent chance/g)].map(m=>+m[1]));
    // The forecast only gives a number from 30 to 70 percent. Rain or snow without a number means 80 or more; dry means under 30.
    o.d.push([nm.replace(" night"," Night"),n?0:1,CF(T1),Math.max(said,...in1,!said&&caWet(sh)&&!/^(chance|risk)/i.test(sh)?80:0),sh,txt.replace(/\bminus (\d)/g,"−$1").replace(/\bplus (\d)/g,"$1").replace(/(\d) percent/g,"$1%"),iso(a),iso(b)])}
  const q=P.currentConditions||{},t=caN(q.temperature),at=caS(q.timestamp);if(t!=null&&at){const w=(q.wind||{}).speed,W1=w&&caS(w.value)==="calm"?0:caN(w),W2=(q.wind||{}),wc=caN(q.windChill),hx=caN(q.humidex),kp=caN(q.pressure),v=caN(q.visibility);
    o.o={t:CF(t),fl:CF(wc??hx??t),dp:CF(caN(q.dewpoint)),w:W1==null?null:W1*KMI,g:caN(W2.gust)==null?null:caN(W2.gust)*KMI,wd:caN(W2.bearing),rh:caN(q.relativeHumidity),vis:v==null?null:Math.min(10,v*KMI),p:kp==null?null:(kp/3.38639).toFixed(2),at,s:caS((q.station||{}).value).replace(/ (Int'l|International) Airport| Airport$/,"")+" weather station",tx:caS(q.condition)}}
  return o}
const caDir=s=>{const m=/^(north|south)?\s?(east|west)?$/i.exec(s.trim());return m&&s?((m[1]||" ")[0]+(m[2]||" ")[0]).trim().toUpperCase():/^[NSEW]{1,3}$/.test(s)?s:""};
// the warnings whose area the town is in
const caTitle=s=>s.replace(/\b[a-z]/g,x=>x.toUpperCase()).replace(/\b(And|Of|In|The)\b/g,x=>x.toLowerCase()),caEnd=p=>{const L=[p.event_end_datetime,p.expiration_datetime].map(x=>Date.parse(x)).filter(Boolean);return L.length?new Date(Math.max(...L)).toISOString():null};
const caAlert=p=>{const col=p.risk_colour_en,more=[col&&`${col[0].toUpperCase()+col.slice(1)} level`,p.impact_en&&`Impact: ${p.impact_en}`,p.confidence_en&&`Confidence: ${p.confidence_en}`].filter(Boolean).join(". ");return{e:caTitle(p.alert_name_en||"weather alert"),h:p.feature_name_en||"",d:(more?more+".\n\n":"")+(p.alert_text_en||""),i:null,s:col==="red"?"Extreme":col==="orange"?"Severe":"Moderate",x:caEnd(p),by:ECN}};
async function caAlerts(la,lo){const j=await caTwice(`${ECC}weather-alerts/items?f=json&limit=100&skipGeometry=true&bbox=${[lo,la,lo+.001,la+.001].map(v=>v.toFixed(3))}`),o=new Map();if(!Array.isArray(j.features))throw Error("alerts");
  for(const f of j.features){const p=f.properties;if(p.status_en==="ended"||!p.alert_name_en)continue;const a=caAlert(p);if(a.x&&Date.parse(a.x)<Date.now())continue;const k=a.e+a.d;if(!o.has(k))o.set(k,a)}return[...o.values()]}
const caTwice=async u=>{try{return await J(u)}catch(e){await new Promise(r=>setTimeout(r,1200));return J(u)}},caPage=async id=>(await caTwice(`${ECC}citypageweather-realtime/items/${id}?f=json`)).properties;
{const f=load1;load1=async id=>{const p=S.places[id];if(!CA(p))return f(id);
  if(!localStorage.getItem("cwxapp1.ca")){try{localStorage.setItem("cwxapp1.ca","1")}catch(e){}if(S.mine.every(i=>CA(S.places[i]))){S.c=true;save()}}   // Canada's first town: Celsius and kilometers
  const old=W[id]&&W[id].la===p.la&&W[id].lo===p.lo?W[id]:{},c={...old,...p,pt:null,sts:null};
  await Promise.all([(async()=>{if(ok(c)&&!c.err&&c.o&&Date.now()-c.at<9*6e4)return;try{const s=await caNear(p),r=caRead(await caPage(s.id),s.tz,p);if(!r.d.length||!r.h.length)throw Error("the city page is empty");Object.assign(c,{h:r.h,d:r.d,o:r.o||null,tz:s.tz,cs:s.id,at:Date.now(),err:0})}catch(e){c.err=1;console.warn("forecast:",e.message)}})(),
    (async()=>{try{c.a=await caAlerts(p.la,p.lo);c.aerr=0;c.aat=Date.now()}catch(e){c.aerr=1}})()]);
  if(!S.places[id])return;c.a=(c.a||[]).filter(a=>!a.x||Date.parse(a.x)>Date.now());c.d||=[];c.h||=[];tidyTime(c);W[id]=c;keep();return c}}
// Canada's words for the sky
{const f=kind;kind=(t,d=1)=>/^(ice )?(fog|mist|haze)|ice fog/i.test(t)?"cloud":/^ice crystals/i.test(t)?"snow":/^freezing fog/i.test(t)?"cloud":!caWet(t)&&!/snow|freez|ice/i.test(t)&&/mix of sun|cloudy periods|few clouds|mainly (sunny|clear)|clearing|increasing cloud|sunny.*cloud/i.test(t)?d?"part":"night":f(t,d)}

// ---- radar: pictures from Canada's own radars, turned back into numbers by their color
const ECL=[[.1,0x99ccff],[1,0x0099ff],[2,0x00ff66],[4,0x00cc00],[8,0x009900],[12,0x006600],[16,0xffff00],[24,0xffcc00],[32,0xff9900],[50,0xff6600],[64,0xff0000],[100,0xff0299],[125,0x9933cc],[200,0x660099]].map(([r,c])=>[10*Math.log10(200*r**1.6),c>>16,c>>8&255,c&255]);
const ecC=new Map(),ecDbz=(r,g,b)=>{const k=r<<16|g<<8|b;let v=ecC.get(k);if(v==null){let m=1e9;for(let i=1;i<ECL.length;i++){const[p,a1,a2,a3]=ECL[i-1],[q,b1,b2,b3]=ECL[i],x=b1-a1,y=b2-a2,z=b3-a3,f=Math.max(0,Math.min(1,((r-a1)*x+(g-a2)*y+(b-a3)*z)/(x*x+y*y+z*z))),d=(r-a1-f*x)**2+(g-a2-f*y)**2+(b-a3-f*z)**2;if(d<m){m=d;v=p+(q-p)*f}}ecC.set(k,v)}return v};
// Canada's map server answers "try again" now and then
async function ecGet(u,kind){for(let i=0;;i++)try{const r=await fetch(u,{signal:AbortSignal.timeout?AbortSignal.timeout(2e4):undefined});if(!r.ok||!kind.test(r.headers.get("content-type")||""))throw Error("Canada's radar "+r.status);return r}catch(e){if(i>2)throw e;await new Promise(r=>setTimeout(r,500*2**i))}}
async function ecPic(layer,style,t,box,w,h,crs="EPSG:4326"){const r=await ecGet(`${ECM}request=GetMap&layers=${layer}&styles=${style}&crs=${crs}&bbox=${box}&width=${w}&height=${h}&format=image/png&transparent=true${t?"&time="+new Date(t).toISOString().slice(0,19)+"Z":""}`,/png/);
  const u=await createImageBitmap(await r.blob()),e=document.createElement("canvas");e.width=w;e.height=h;const x=e.getContext("2d",{willReadFrequently:true});x.drawImage(u,0,0);return x.getImageData(0,0,w,h).data}
let ecT={at:0};const ecNew=()=>Date.now()-ecT.at<6e4?ecT.p:(ecT={at:Date.now()}).p=ecGet(ECM+"request=GetCapabilities&layer=RADAR_1KM_RRAI",/xml/).then(r=>r.text()).then(x=>{const t=Date.parse((/<Dimension name="time"[^>]*default="([^"]+)"/.exec(x)||[])[1]);if(!t||Date.now()-t>3e6)throw Error("Canada's radar is late");return t}).catch(e=>{ecT.at=0;throw e});
const ECR="RADARURPPRECIPR14-LINEAR",ecSeen={};
// can a radar see the town at all?
const ecSee=async(la,lo)=>{const k=la+","+lo;return ecSeen[k]??=await ecPic("RADAR_COVERAGE_RRAI.INV","",0,[la-.05,lo-.05,la+.05,lo+.05],8,8).then(z=>z[36*4-1]<9||z[27*4+3]<9)};
{const f=mrAround;mrAround=async(d,la,lo)=>{if(d!=="EC")return f(d,la,lo);const t0=await ecNew();if(!await ecSee(la,lo))throw Error("no radar sees this town");const N=32768,R=20037508.34,X=lo/180*R,Y=Math.asinh(Math.tan(la*Math.PI/180))/Math.PI*R,q=R/N*256,no=new Float32Array(65536).fill(-32);
  const at=async t=>{const z=await ecPic("RADAR_1KM_RRAI",ECR,t,[X-q,Y-q,X+q,Y+q],256,256,"EPSG:3857"),o=new Float32Array(65536).fill(-32);for(let i=0;i<65536;i++)if(z[i*4+3]>127)o[i]=ecDbz(z[i*4],z[i*4+1],z[i*4+2]);return o},[a,b]=await Promise.all([at(t0),at(t0-18e5)]);
  return{valid:t0,frames:[a,no,no,b],mpp:40075/N*Math.cos(la*Math.PI/180)}}}   // radarMotion compares now with 30 minutes ago; a scan every 6 minutes has none at 20
{const s=soon;soon=async()=>{const c=city();if(!CA(c)||dom(c))return s();await script("forecast.js").catch(()=>{});const r=radarAround;radarAround=(a,o)=>a===c.la&&o===c.lo?mrAround("EC",a,o):r(a,o);try{await s()}finally{radarAround=r}}}
{const f=mrScans;mrScans=async(d,min)=>{if(d!=="EC")return f(d,min);const c=(M&&M.c)||city(),t0=await ecNew(),la=Math.max(47,Math.round(c.la)),lo=Math.round(c.lo),w=Math.round(7/Math.cos(la*Math.PI/180)),o=[];for(let t=t0;t>=t0-min*6e4;t-=72e4)o.unshift({t,ec:[la-7,lo-w,la+7,lo+w],key:"ec",id:["EC",la,lo,t].join()});return o}}
{const f=mrHour;mrHour=async q=>{if(!q.ec)return f(q);const[s,w,n,e]=q.ec,W2=900,H=900,k=12,A=W2/k,z=await ecPic("RADAR_1KM_RRAI",ECR,q.t,q.ec,W2,H),y=await ecPic("Radar_1km_SfcPrecipType","",q.t,q.ec,A,A).catch(()=>null),v=new Uint8Array(W2*H),P=new Uint8Array(A*A).fill(1);
  for(let i=0;i<v.length;i++)if(z[i*4+3]>127)v[i]=Math.max(9,Math.min(75,ecDbz(z[i*4],z[i*4+1],z[i*4+2])))*3;
  if(y){const G=new Uint8Array(A*A);for(let i=0;i<G.length;i++)if(y[i*4+3]>127){const r=y[i*4],g=y[i*4+1],b=y[i*4+2];G[i]=g>r&&g>b?1:b>=g&&b>r*1.15?2:r>g&&b>g&&Math.abs(r-b)<70?4:3}   // greens rain, blues snow, purples mix, reds freezing
    const Q=[];for(let i=0;i<G.length;i++)if(G[i]){P[i]=G[i];Q.push(i)}for(let j=0;j<Q.length;j++){const i=Q[j],x=i%A;for(const u of[x&&i-1,x<A-1&&i+1,i-A,i+A])if(u!==false&&u>=0&&u<G.length&&(u||i===1||i===A)&&!G[u]){G[u]=G[i];P[u]=G[i];Q.push(u)}}}
  const g=(X,Y,N,V)=>({w:X,h:Y,west:w+(e-w)/X/2,north:n-(n-s)/Y/2,dx:(e-w)/X,dy:(n-s)/Y,v:V}),Z=g(W2,H,0,v);return{Z,P:g(A,A,0,P),s:shrink(v,W2,H,8,1/3,15)}}}
// The storm view reads US radars, so it only opens by itself for towns one of them can see well
{const f=mapInit;mapInit=()=>{const c=city(),was=STV;if(CA(c)&&!NXS.some(s=>km(c,s)<230))STV=0;f();if(M&&CA(c))M.map.attributionControl.addAttribution("Canada: "+ECN);STV=STV&&was}}
// the small radar on Today gets our own lines, since the line pictures under it stop at the border
{const f=miniOn;miniOn=async()=>{const c=city(),r=f(),m=mini;if(CA(c)&&m)nxLines().then(d=>{if(m.off)return;const b=m.map.getBounds().pad(.2),R=L.canvas({pane:"lab"});for(const k of["st","hi"])L.polyline(d[k].filter(l=>l.e>b.getWest()&&l.w<b.getEast()&&l.n>b.getSouth()&&l.s<b.getNorth()).map(l=>l.p),{renderer:R,interactive:false,...NLS[k][0],weight:1,opacity:k==="st"?.7:.4}).addTo(m.map)}).catch(()=>{});return r}}
// Canada's warnings on the map, around the town
{const f=warns;warns=async()=>{await f();const m=M,c=m&&m.c;if(!m||m.off||!CA(c))return;try{const j=await J(`${ECC}weather-alerts/items?f=json&limit=300&alert_type=warning&bbox=${[c.lo-9,c.la-6,c.lo+9,c.la+6].map(v=>v.toFixed(1))}`);if(M!==m||m.off)return;
  L.geoJSON({type:"FeatureCollection",features:j.features.filter(x=>x.geometry&&x.properties.alert_type==="warning"&&x.properties.status_en!=="ended"&&!(Date.parse(caEnd(x.properties))<Date.now()))},{style:x=>({color:WC(caTitle(x.properties.alert_name_en)),weight:1.6,fillOpacity:.1}),onEachFeature:(x,l)=>l.on("click",()=>{const a=caAlert(x.properties);sheet(`<h2>${esc(a.e)}</h2><p style="color:var(--blue);font-weight:600">${esc(a.h)}</p>${a.x?`<p>Until ${day(a.x,c.tz)} ${tm(a.x,c.tz)}</p>`:""}<p>${esc(tidy(a.d))}</p><p class="mu">From ${ECN}.</p>`)})}).addTo(m.wl);const b=document.querySelector('[data-act="warn"]');if(b)b.textContent="Warnings"}catch(e){console.warn("Canada's warnings:",e.message)}}}

// ---- the Coffee tab: Apple only allows a link to pay outside the app in its US store, so it shows once the phone says that is where the app came from.
// The website link goes too, because the site has the same tip button. On Android android.js takes the tab out for everyone.
let usStore=!!window.cwxTest,tipTab=null,tipFind=null,tipInMore=0;   // tipInMore: trust.js moved it into the More page
if(!window.cwxTest&&!/Android/.test(navigator.userAgent)){let shown=true;const tip=on=>{usStore=on;if(on===shown)return;shown=on;const i=TABS.findIndex(t=>t[0]==="coffee"),j=PLACES2.findIndex(p=>p[2]==="coffee"||p[3]==="coffee");if(!on){if(i>=0)[tipTab]=TABS.splice(i,1);[tipFind]=PLACES2.splice(j,1);if(S.tab==="coffee")S.tab="today";if(S.sub==="coffee")S.sub=""}else{if(!tipInMore)TABS.splice(-1,0,tipTab);PLACES2.push(tipFind)}return 1};
  let was="";try{was=localStorage.getItem("cwxapp1.store")||""}catch(e){}tip(was==="USA");native("store").then(v=>{try{localStorage.setItem("cwxapp1.store",v)}catch(e){}if(tip(v==="USA"))draw(1)}).catch(()=>{});
  const f=PG.more;PG.more=()=>usStore?f():f().replace(/<a[^>]*href="[^"]*index\.html"(?:(?!<\/a>).)*<\/a>/s,"")}

// rain starting soon, with the app closed, is read from the national radar picture, which ends at 55 north and 60 west
{const f=PG.alertset;PG.alertset=()=>{const L=S.mine.map(i=>S.places[i]).filter(c=>CA(c)&&(c.la>54.3||c.lo<-129.3||c.lo>-60.7)).map(c=>c.n),h=f();return L.length?h.replace(/(data-act="almsoon"(?:(?!<\/section>).)*<\/section>)/s,`$1<p class="mu">Rain or snow starting soon doesn't reach ${esc(L.join(", "))} yet. Warnings do.</p>`):h}}

// ---- drives: the stops that are in Canada
async function caDrive(p){const b=await townAt(p.la,p.lo);
  if(!b||!CA({st:b.x[1]}))return null;const s=await caNear(p),[P,a]=await Promise.all([caPage(s.id),caAlerts(p.la,p.lo).catch(()=>null)]),r=caRead(P,s.tz,p);if(!r.h.length)throw Error("no hours");
  return{at:Date.now(),tz:s.tz,h:r.h.map(h=>({t:Date.parse(h[0]),T:h[1],P:h[2],W:Math.round(h[3]),s:h[5],d:h[6]})),a:a&&a.filter(x=>/Warning|Watch|Advisory/.test(x.e)&&!/coastal|surge/i.test(x.e)).map(x=>({e:x.e,s:0,x:x.x?Date.parse(x.x):Date.now()+H36*12}))}}

// ---- numbers and names on the screens of a Canadian town
const caK=()=>CA(city())&&S.c,caV=v=>caK()?Math.round(v/KMI)+" km/h":Math.round(v)+" mph";
for(const k of["W","G"]){const f=NUM[k][1];NUM[k][1]=v=>CA(city())?caV(v):f(v)}
const caSay=h=>h.replace(/(\d+(?:\.\d+)?)((?:<\/?small>)?) mph/g,(x,v,t)=>caK()?`${Math.round(v/KMI)}${t} km/h`:`${Math.round(v)}${t} mph`).replace(/--((?:<\/?small>)?) mph/g,(x,t)=>caK()?`--${t} km/h`:x).replace("Wind in mph",caK()?"Wind in km/h":"$&")
  .replace(/(<div class="v">)(\d+\.\d\d) in</g,(x,a,v)=>caK()?`${a}${(v*3.38639).toFixed(1)} kPa<`:x).replace(/(<div class="v">)(\d+(?:\.\d+)?) mi</g,(x,a,v)=>caK()?`${a}${+v>=9.9?"16+":+(v/KMI).toFixed(v<6?1:0)} km<`:`${a}${Math.round(v*10)/10} mi<`)
  .replace(/(the |The )?National Weather Service('s)?( forecast)?/g,(x,a,b,d)=>d&&!b&&a?`the Environment Canada forecast`:`Environment Canada${b||""}${d||""}`).replace(/[Tt]he Weather Service/g,"Environment Canada").replace(/weather\.gov/g,"weather.gc.ca").replace(/state's 511/g,"province's 511").replace("At the airport","At the station")
  .replace(/<button[^>]*data-sub="guess"(?:(?!<\/button>).)*<\/button>/gs,"");
function caW(v){const s=`${v??"--"}<small> mph</small>`;return CA(city())?caSay(s):s}   // a wind reading under the charts
{const f=answer;answer=q=>CA(city())?caSay(f(q)):f(q)}
const CA_NO=new Set(["about","more","settings","setup","coffee","places","score"]);
for(const k of Object.keys(PG)){if(CA_NO.has(k))continue;const f=PG[k];PG[k]=()=>{const h=f();return CA(city())?k==="drive"?caSay(h).replace("Forecast: Environment Canada","Forecast: Environment Canada and the National Weather Service"):caSay(h):h}}
{const f=B.hours;B.hours=c=>f(CA(c)?{...c,h:c.h.map(h=>[h[0],h[1],h[2],Math.round(caK()?h[3]/KMI:h[3]),...h.slice(4)])}:c)}
{const f=B.foot;B.foot=c=>CA(c)?f(c).replace("Forecast: National Weather Service.",`Forecast and warnings: ${ECN}. It gives a number for a chance of rain or snow from 30% to 70%, so 0% here means under 30% and 80% means 80% or more.`):f(c)}
today=PG.today;
// these read models that are only kept for US towns
for(const[k,t]of[["sure","How sure is it?"],["snow","Snow chances"]]){const f=PG[k];PG[k]=()=>{const c=city(),x=HOW[S.city];return CA(c)&&!(x&&x.days)&&x&&x.bad?head(t,`${esc(c.n)}, ${c.st}`,"today")+`<div class="pg"><section class="card"><p style="margin:0">In Canada this only covers places close to the US border for now.</p></section></div>`:f()}}
{const f=ACT.sources;ACT.sources=()=>{const c=city();if(!CA(c))return f();const l=(t,s)=>`<p><b>${t}</b><br>${s}</p>`;sheet(`<h2>Where this comes from</h2>${l("Forecast, chances and warnings",`${ECN}. Loaded ${ago(c)}.`)}${c.o?l("Weather now",`${esc(c.o.s)}, ${tm(c.o.at,c.tz)}.`):""}${l("Radar",dom(c)?`${ECN}'s radars.`:`NOAA MRMS, which uses radars in both countries. Next 2 hours uses ${ECN}'s radars. Future radar is NOAA's HRRR model.`)}${l("Towns","GeoNames.")}<p class="mu">Contains information licenced under the Data Server End-use Licence of ${ECN}. This app isn't official or endorsed by them.</p>`)}}
{const f=PG.about;PG.about=()=>f().replace("Forecasts, warnings and radar are from NOAA and the National Weather Service.",`$& In Canada they are from ${ECN}.`).replace("go to the National Weather Service and","go to the National Weather Service, or weather.gc.ca in Canada, and")}
