// Version stamp of this script (the build adds ?v=). If a newer site has gone live since this page was opened,
// refresh once so an old page never runs against new data.
const APPV=(()=>{try{return new URL(document.currentScript.src).searchParams.get("v")||""}catch(e){return""}})();
// GitHub Pages has no /app/ or /radar/ (extra slash): its 404 page loads this script, so send people on without the slash.
if(document.body&&document.body.dataset.nf&&/^\/[\w-]+(\.html)?\/$/.test(location.pathname))location.replace(location.pathname.slice(0,-1)+location.search+location.hash);
// One look for everyone (the old look and ?look=old were retired Dec 19, 2026)
try{localStorage.removeItem("cwx.look")}catch(e){}
document.documentElement.classList.add("nl");if(!document.getElementById("nlcss")){const l=document.createElement("link");l.rel="stylesheet";l.href="newlook.css?v="+APPV;document.head.append(l)}
async function verCheck(){try{const L=await(await fetch("data/live.json?t="+Date.now(),{cache:"no-store"})).json();
  if(L&&L.app&&APPV&&L.app>APPV){const k="cwxReload"+L.app;try{if(sessionStorage.getItem(k))return;sessionStorage.setItem(k,"1")}catch(e){}
    await fetch(location.pathname,{cache:"reload"}).catch(()=>{});location.reload()}}catch(e){}}
verCheck();setInterval(verCheck,5*60*1000);document.addEventListener("visibilitychange",()=>{if(!document.hidden)verCheck()});

// ---- Home screen app: register the small offline helper (sw.js) so pages work better on a home screen
if("serviceWorker" in navigator&&document.body?.dataset.page!=="box"&&location.protocol==="https:")addEventListener("load",()=>navigator.serviceWorker.register("sw.js").catch(()=>{}));
// The iPhone app's address on the App Store. The same address and words are in index.html and app.html.
const APP_STORE="https://apps.apple.com/us/app/communicate-weather/id6852573990";
// The page where people join the Android test (Google Play closed test). Empty hides the button on Home.
const ANDROID_TEST="";
const LIVE="https://maps.communicatewx.com/live";
// Optional pieces are often null/false; never let the DOM print them as the words "null" or "false".
for(const fn of ["append","prepend","replaceChildren"]){const o=Element.prototype[fn];Element.prototype[fn]=function(...a){return o.apply(this,a.filter(x=>x!=null&&x!==false))}}
// The Pages manifest has everything; the always-on server publishes fresher entries for the models it watches.
// Use the server's entry when it is for the same or a newer run.
// Turn this on once the always-on server is running (it publishes maps.communicatewx.com/live/...).
// While it is off the site doesn't ask for those files, so visitors see no 404s and R2 gets no extra reads.
const HAS_SERVER=true;
// Gives up on a file that never answers, so one stuck source can't leave a whole page blank
const within=(s,o={})=>AbortSignal.timeout?{...o,signal:AbortSignal.timeout(s*1e3)}:o;
// One model run drawn in two places: the always-on server draws the big maps the minute data lands, GitHub's parallel
// machines draw the state and regional close-ups. Each map/region takes whichever copy has more hours; .alt holds the other.
function mergeSrc(e,g){const m={...e,alt:g,src:{}},pr=new Map(e.params.map(p=>[p.id,p]));
  m.params=[...e.params.map(p=>({...p,regions:{...p.regions}})),...g.params.filter(p=>!pr.has(p.id)).map(p=>({...p,regions:{}}))];
  m.params.forEach(p=>{const gp=g.params.find(x=>x.id===p.id);if(!gp)return;for(const[r,h]of Object.entries(gp.regions||{}))if(h.length>(p.regions[r]||[]).length){p.regions[r]=h;m.src[r+"/"+p.id]=1}});
  const ids=new Set(e.regions.map(r=>r.id));m.regions=[...e.regions,...g.regions.filter(r=>!ids.has(r.id))];
  m.nh=Math.max(e.nh||0,g.nh||0);if(g.older)m.older=g.older;return m}
// The fast lane: GitHub machines that draw every region of these models within a couple of minutes of each hour coming
// out (scripts/lane.py). Its copy stands in for the site build's copy of the same run until the build has as many hours.
const LANES=["gfs","ifs","aigfs","gdps"],laneGet=(id,x="")=>HAS_SERVER?fetch(`${LIVE}/lane-${id}${x}.json?t=${Date.now()}`,within(10,{cache:"no-store"})).then(r=>r.ok?r.json():null).catch(()=>null):null;
function addLane(P,L){const e=L&&L.models&&L.models[0],ms=P.models||[],i=e?ms.findIndex(x=>x.id===e.id):-1;if(i<0)return;const g=ms[i],a=e.tag||"",b=g.tag||"";
  if(a>b)ms[i]={...g,...e,older:g.hp?g:undefined,prev:g.hp?[{tag:g.tag,run:g.run,init:g.init,v:g.v,nh:g.nh,base:g.base},...(g.prev||[])]:g.prev};
  else if(a===b&&(e.nh||0)>(g.nh||0))ms[i]={...g,...e,prev:g.prev}}
// Europe (scripts/europe.py): its own copy of a run, drawn after the US maps of that run. The page asks for it only once the
// US map is on screen, or when a link opens a Europe map, so it never holds up the US ones.
// Our AI model may use Google's WeatherNext 3, whose terms don't allow offering it in these countries, so it isn't on the page there. Cloudflare says which country the visitor is in.
const NO_AI=["JP","KR","ID","CU","IR","KP","UA"];let ownAt;
const ownGet=async()=>{const c=await(ownAt=ownAt||fetch("/cdn-cgi/trace",within(6)).then(r=>r.ok?r.text():"").then(t=>(/^loc=(\w+)/m.exec(t)||[])[1]).catch(()=>""));if(NO_AI.includes(c))return null;
  const [a,b]=await Promise.all(["aimodel","aimodel-hr"].map(k=>fetch(`https://maps.communicatewx.com/${k}/live.json?t=${Date.now()}`,within(10,{cache:"no-store"})).then(r=>r.ok?r.json():null).catch(()=>null)));
  const L=[...(a&&a.models||[]),...(b&&b.models||[])];
  // Hours in Plus (scripts/blend/lock.py): the old classic maps list them only for someone who is signed in
  if(!hasPlus())for(const m of L)if(m.locked!=null)for(const p of m.params||[])for(const r in p.regions)p.regions[r]=p.regions[r].filter(f=>f<=m.locked);
  return {models:L}};   // our own AI model and its short-range version (scripts/blend/run.py and hires.py)
const hasPlus=()=>{try{return!!localStorage.getItem("cwx.plus")}catch(e){return false}},plusUrl=async k=>{if(!window.PLUS)await new Promise((ok,no)=>{const s=document.createElement("script");s.src="plusid.js";s.onload=ok;s.onerror=no;document.head.append(s)});return PLUS.url(k)},
  plusHours=X=>{if(X.more&&hasPlus())X.h={...X.h,...X.more};return X};
const ownOn=()=>["models","meteo","one","pricing","home"].includes(document.body.dataset.page);
const EU_IDS=["gfs","ifs"],isEu=r=>/^eu(_|$)/.test(r||""),euGet=(id,x="")=>fetch(`https://maps.communicatewx.com/eu/live/lane-${id}${x}.json?t=${Date.now()}`,within(10,{cache:"no-store"})).then(r=>r.ok?r.json():null).catch(()=>null);
// Until a real photo.jpg is added, show initials in the photo's frame instead of an empty box
function photoFallback(sel){document.querySelectorAll(sel).forEach(i=>{i.loading="eager";const sw=()=>{if(!i.isConnected)return;const d=h("div",{class:i.className+" photofb","aria-label":i.alt,role:"img",text:(i.alt||"").split(/\s+/).map(w=>w[0]||"").join("").slice(0,2)});i.replaceWith(d)};
  i.addEventListener("error",sw);if(i.complete&&!i.naturalWidth)sw()})}
async function loadManifest(){
  const [P,R,...LN]=await Promise.all([fetch("data/manifest.json?t="+Date.now(),within(45,{cache:"no-store"})).then(r=>r.json()),
    HAS_SERVER?fetch(LIVE+"/models.json?t="+Date.now(),within(10,{cache:"no-store"})).then(r=>r.ok?r.json():null).catch(()=>null):null,...LANES.map(id=>laneGet(id))]);
  LN.forEach(L=>addLane(P,L));
  if(R&&R.models)R.models.forEach(e=>{const ms=P.models||(P.models=[]),i=ms.findIndex(x=>x.id===e.id);if(i<0){ms.push(e);return}const g=ms[i];
    if(e.hp&&g.hp&&e.tag===g.tag&&e.base!==g.base)ms[i]=mergeSrc(e,g);              // same run: server's big maps + GitHub's close-ups
    else if(!g.tag||(e.tag||"")>g.tag||(e.tag===g.tag&&(e.nh||0)>=(g.nh||0))){if((e.tag||"")>g.tag&&g.hp)e.older=g;ms[i]=e}});   // .older: the last run with every region, used until the new run's close-ups are drawn
  if(ownOn()){const X=await ownGet();if(X&&X.models)P.models=[...X.models,...(P.models||[])]}                             // our own AI model next to the others
  const AP=P.ap||{};(P.models||[]).forEach(m=>["meteo","hourly"].forEach(k=>{const v=m[k];        // airports are stored once per state; models list state codes
    if(Array.isArray(v)&&typeof v[0]==="string")m[k]=v.filter(st=>AP[st]).map(st=>({st,name:AP[st].name,airports:AP[st].airports}))}));
  return P}
async function liveStamp(){const [a,b,...c]=await Promise.all([fetch("data/live.json?t="+Date.now(),{cache:"no-store"}).then(r=>r.json()).catch(()=>null),
  HAS_SERVER?fetch(LIVE+"/live.json?t="+Date.now(),{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null):null,...LANES.map(id=>laneGet(id,"-v")),ownOn()?ownGet().then(X=>X&&{v:X.models.map(m=>m.v+m.nh).join()}):null]);return JSON.stringify([a&&a.v,b&&b.v,c.map(x=>x&&x.v)])}
// ---- Phone view: on automatically for small screens; anyone can switch it on or off (remembered on this device)
const PHONE_MQ=matchMedia("(max-width: 760px)");
const phoneSetting=()=>{try{return localStorage.getItem("cwxPhone")||"auto"}catch(e){return"auto"}};
const isPhone=()=>{const v=phoneSetting();return v==="on"||(v==="auto"&&PHONE_MQ.matches)};
function applyPhone(){const on=isPhone();document.documentElement.classList.toggle("phone",on);
  shortLabels();backToPhone()}
// Someone who picked Desktop view on a phone-size screen gets a small pill at the bottom to go back (the More menu
// that holds the switch only exists in phone view, so without this there was no way back)
function backToPhone(){let b=document.querySelector(".backphone");const want=!isPhone()&&PHONE_MQ.matches;
  if(!want){b?.remove();return}if(b||!document.body)return;
  try{document.body.append(h("button",{class:"backphone",type:"button",onclick(){try{localStorage.removeItem("cwxPhone")}catch(e){}applyPhone();phoneSides()}},["📱 Back to phone view"]))}catch(e){}}   // (h isn't defined yet on the very first call; init() calls this again)
// header buttons: full words on wide screens, icons when space is tight, so every menu tab (About included) stays visible
function shortLabels(){const on=isPhone(),tight=on||innerWidth<1500,t=document.querySelector(".themeb"),pb=document.querySelector(".phoneb");
  if(t)iconLab(t,tight,"theme","Theme","Light / dark");const cb=document.querySelector(".supb");if(cb)iconLab(cb,tight,"cup","Coffee","Buy me a coffee");if(pb)iconLab(pb,tight,on?"desk":"phone",on?"Desktop":"Phone","Phone view")}
// On narrow screens a header button is an icon with a small word under it, so nobody has to guess what it does
// small line icons (no emoji) for the header buttons
const ICO={theme:'<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 0 0 17z" fill="currentColor"/>',phone:'<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>',desk:'<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M9 20h6M12 16v4"/>',
  cup:'<path d="M4 9h12v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/><path d="M16 10h1.5a2.5 2.5 0 0 1 0 5H16M8 3.5c0 1.2 1 1.3 1 2.5M12 3.5c0 1.2 1 1.3 1 2.5"/>'};
function icoEl(k){const sp=h("span",{class:"ii"});if(ICO[k])sp.innerHTML=`<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICO[k]}</svg>`;else sp.textContent=k;return sp}
function iconLab(b,tight,icon,word,full){if(!tight){b.textContent=full;b.classList.remove("ilab");return}
  b.replaceChildren(icoEl(icon),h("small",{text:word}));b.classList.add("ilab")}
addEventListener("resize",()=>shortLabels());
applyPhone();PHONE_MQ.addEventListener?.("change",()=>{applyPhone();phoneSides()});
function phoneToggle(){const b=h("button",{class:"phoneb",title:"Phone view: bigger buttons, a tab bar at the bottom and swipeable panels",onclick(){
    try{localStorage.setItem("cwxPhone",isPhone()?"off":"on")}catch(e){}applyPhone();phoneSides()}});
  iconLab(b,isPhone()||innerWidth<1500,isPhone()?"desk":"phone",isPhone()?"Desktop":"Phone","Phone view");b.title=isPhone()?"Switch to the full desktop layout":"Phone view: bigger buttons, a tab bar at the bottom and swipeable panels";return b}
const NAV_ICON={accuracy:"✓",snow:"❄",home:"⌂",forecast:"☀",radar:"◉",models:"▦",one:"①",meteo:"📈",learn:"?",mjo:"↻",outlooks:"⚠",tropical:"🌀",obs:"◎",race:"⚑",pricing:"$",about:"i"};
function phoneTabs(){
  if(document.querySelector(".ptabs"))return;
  const main=["home","forecast","radar","models"],more=NAV.filter(([k])=>!main.includes(k));
  const sheet=h("div",{class:"psheet",hidden:true},[...more.map(([k,u,t])=>h("a",{href:u,"aria-current":k===D.page?"page":false},[h("span",{class:"pti",text:NAV_ICON[k]||"•"}),t])),
    h("a",{href:"accuracy.html",class:"psa","aria-current":D.page==="accuracy"?"page":false},[h("span",{class:"pti",text:NAV_ICON.accuracy}),"Model accuracy"]),
    h("a",{href:"snow.html",class:"psn","aria-current":D.page==="snow"?"page":false},[h("span",{class:"pti",text:NAV_ICON.snow}),"Snow"]),
    h("a",{href:"whatsnew.html",class:"psu","aria-current":D.page==="whatsnew"?"page":false},[h("span",{class:"pti",text:"★"}),"What's new"]),
    h("button",{class:"psu",onclick(){try{localStorage.setItem("cwx.units",UNITS()==="metric"?"us":"metric")}catch(e){}location.reload()}},[h("span",{class:"pti",text:"°"}),UNITS()==="metric"?"Units: metric (tap for °F)":"Units: °F, inches (tap for metric)"])]);
  // one place that opens or closes the menu, so the icon, the word and the menu can't disagree
  const setMenu=open=>{sheet.hidden=!open;moreB.setAttribute("aria-expanded",String(open));moreB.classList.toggle("open",open);moreB.lastChild.textContent=open?"Close":"More";moreB.querySelector(".pti").replaceChildren(nlSvg(open?"close":"more",22))};
  const moreB=h("button",{class:"ptab"+(more.some(([k])=>k===D.page)?" on":""),"aria-expanded":"false",onclick(){setMenu(sheet.hidden)}},[h("span",{class:"pti",text:"☰"}),h("span",{text:"More"})]);
  document.body.append(sheet,h("nav",{class:"ptabs","aria-label":"Main"},[...NAV.filter(([k])=>main.includes(k)).map(([k,u,t])=>h("a",{class:"ptab"+(k===D.page?" on":""),href:u,"aria-current":k===D.page?"page":false},[h("span",{class:"pti",text:NAV_ICON[k]}),h("span",{text:t.replace("My ","")})])),moreB]));
  document.addEventListener("click",e=>{const p=e.composedPath();if(!sheet.hidden&&!p.includes(sheet)&&!p.includes(moreB))setMenu(false)});   // (the path, not contains(): the tapped icon has already been swapped out)
}
// On phones the product and region/airport side panels become pull-up sheets opened from a small bar above the map or chart.
function phoneSides(){
  document.querySelectorAll(".pbar").forEach(x=>x.remove());document.querySelectorAll(".side.open").forEach(x=>x.classList.remove("open"));
  if(!isPhone())return;
  const sides=[...document.querySelectorAll(".side.prod,.side.reg")];if(!sides.length)return;
  const lab=el=>el.classList.contains("prod")?(D.page==="meteo"?"Charts":"Maps"):(D.page==="meteo"?"Airport":"Hours");
  document.querySelectorAll(".pscrim").forEach(x=>x.remove());
  const close=()=>{sides.forEach(x=>x.classList.remove("open"));scrim.hidden=true};
  const scrim=h("div",{class:"pscrim",hidden:true,onclick:close});
  const bar=h("div",{class:"pbar"},sides.map(el=>h("button",{text:lab(el)+" ▴",onclick(){const o=!el.classList.contains("open");close();if(o){el.classList.add("open");scrim.hidden=false;
      if(!el.querySelector(".pclose"))el.prepend(h("button",{class:"pclose",text:"Done",onclick:close}))}}})));
  const host=document.querySelector(".vwrap,.mwrap2,.mgrid")||sides[0].parentElement;const slot=document.querySelector(".nl-mtitle");if(slot&&(D.page==="models"||D.page==="meteo"))slot.append(bar);else host.parentElement.insertBefore(bar,host);document.body.append(scrim);
  sides.forEach(el=>{if(el._pc)return;el._pc=1;el.addEventListener("click",e=>{const b=e.target.closest("button");if(b&&!b.matches(".gh,.pclose,.linkb,[aria-expanded]")&&el.classList.contains("open"))setTimeout(()=>{el.classList.remove("open");const sc=document.querySelector(".pscrim");if(sc)sc.hidden=true},150)})});
}
const NAV=[["home","index.html","Home"],["forecast","forecast.html","My Forecast"],["radar","radar.html","Radar"],["models","models.html","Models"],["one","cwone.html","CW One"],["meteo","meteograms.html","Meteograms"],["obs","obs.html","Observations"],["learn","learn.html","Learn"],["outlooks","outlooks.html","NWS Outlooks"],["tropical","tropical.html","Tropical"],["race","race.html","Race Weather"],["pricing","pricing.html","Pricing"],["about","about.html","About"]];
// (style goes through the CSS object model: the pages' security policy blocks style="..." attributes)
const h=(t,a={},k=[])=>{const e=document.createElement(t);for(const n in a){if(n==="class")e.className=a[n];else if(n==="text")e.textContent=a[n];else if(n==="style")e.style.cssText=a[n];else if(n.startsWith("on"))e[n]=a[n];else if(a[n]!==false)e.setAttribute(n,a[n]===true?"":a[n])}[].concat(k).forEach(c=>c!=null&&e.append(c));return e};
const D=document.body.dataset,app=document.getElementById("app");
// no saved choice: follow the phone/computer setting, so every [data-theme=dark] rule also applies in system dark mode
// (before, a phone in dark mode got white text on the light pastel pills, e.g. "Do the models agree?")
try{const t=localStorage.getItem("theme"),mq=matchMedia("(prefers-color-scheme:dark)"),sys=()=>{try{if(!localStorage.getItem("theme"))document.documentElement.dataset.theme=mq.matches?"dark":"light"}catch(e){}};
  if(t)document.documentElement.dataset.theme=t;else sys();mq.addEventListener&&mq.addEventListener("change",sys)}catch(e){}
let M,T="";
const src=f=>f+"?t="+encodeURIComponent(T);
const fmt=v=>(v>0?"+":"")+v.toFixed(2);

// ---- Units: the site works in °F, inches, mph and feet; with metric on, everything shown is converted as it appears
const UNITS=()=>{try{return localStorage.getItem("cwx.units")==="metric"?"metric":"us"}catch(e){return"us"}};
const UC={F:v=>(v-32)*5/9,in:v=>v*25.4,sn:v=>v*2.54,mph:v=>v*1.609344,ft:v=>v*.3048};
const UN={F:"°C",in:"mm",sn:"cm",mph:"km/h",ft:"m"};
function uFmt(k,v,src){const x=UC[k](v),dec=(String(src).split(".")[1]||"").length;
  const d=k==="F"||k==="mph"||k==="ft"?0:k==="in"?(Math.abs(x)<10&&dec>0?1:0):(Math.abs(x)<10?1:0);
  let t=(+x.toFixed(d)).toLocaleString("en-US",{maximumFractionDigits:d});return t==="-0"?"0":t}
const NUM="([-−]?\\d[\\d,]*(?:\\.\\d+)?|[-−]?\\.\\d+)",nv=x=>parseFloat(String(x).replace(/,/g,"").replace("−","-"));
const U_RULES=[
  // a change in temperature ("2° warmer", "5° above normal") scales by 5/9 without the 32° offset
  [new RegExp("([+-]?\\d+(?:\\.\\d+)?)°F?(?=\\s*(?:warmer|colder|cooler|higher|lower|above|below|swing|drop|rise|on average|change))","g"),(m,a)=>{const v=nv(a)*5/9;return(a.startsWith("+")&&v>0?"+":"")+(+v.toFixed(Math.abs(v)<3?1:0))+(m.includes("°F")?"°\u200bC":"°\u200b")}],
  // a size or spread in degrees ("each color band is 2°F", "off by 3°") is a difference too
  [new RegExp("((?:bands? (?:is|are|of)|every|off by|by|spread of|within|±)\\s*)(\\d+(?:\\.\\d+)?)\\s?°F?(?![\\dCNSEW])","g"),(m,pre,a)=>{const v=nv(a)*5/9;return pre+(+v.toFixed(v<3?1:0))+"°\u200bC"}],
  [new RegExp(NUM+"(\\s?(?:to|–|-)\\s?)"+NUM+"\\s?(in\\b(?!\\s*\\d)(?![a-z])|″|°F\\b|°(?![CF\\d])|mph\\b)","g"),(m,a,sep,b,u)=>{const k=u==="″"?"sn":u.startsWith("in")?"in":u.startsWith("°")?"F":"mph";
    return uFmt(k,nv(a),a)+sep+uFmt(k,nv(b),b)+(k==="F"?(u==="°F"?"°C":"°\u200b"):" "+UN[k])}],
  [/(\d{1,3})°(?= ?(?:wind|from|dir))/g,m=>m+"\u200b"],
  [new RegExp(NUM+"\\s?°F\\b","g"),(m,a)=>uFmt("F",nv(a),a)+"°C"],
  // a temperature: whole degrees only (0.25° is a grid spacing), and never a compass bearing or latitude (37°N)
  [new RegExp("([-−]?\\d[\\d,]*)°(?![CFNSEWnsew\\d\\u200b.])","g"),(m,a,off,str)=>str[off-1]==="."||/\d\.$/.test(str.slice(Math.max(0,off-3),off))?m:uFmt("F",nv(a),a)+"°"],
  [new RegExp(NUM+"\\s?mph\\b","gi"),(m,a)=>uFmt("mph",nv(a),a)+" km/h"],
  [new RegExp(NUM+"\\s?ft\\b","g"),(m,a)=>uFmt("ft",nv(a),a)+" m"],
  [new RegExp(NUM+"\\s?(?:″|\"|in\\.? (?:of )?snow)","g"),(m,a)=>uFmt("sn",nv(a),a)+" cm"+(/snow/.test(m)?" snow":"")],
  [new RegExp(NUM+"\\s?in\\b(?!\\s*\\d)(?![a-z])","g"),(m,a)=>uFmt("in",nv(a),a)+" mm"],
  [/°F\b/g,()=>"°C"],[/\bmph\b/g,()=>"km/h"],[/\bMPH\b/g,()=>"KM/H"],
  [/(snow[^()]*\()(in|IN)(?=[,)])/gi,(m,a,u)=>a+(u==="IN"?"CM":"cm")],[/\((in|IN)(?=[,)])/g,(m,u)=>"("+(u==="IN"?"MM":"mm")],[/(^|· )in(?= ·|$|"|\))/g,(m,a)=>a+"mm"],[/\(ft\)/g,()=>"(m)"]];
const uSeen=new WeakMap();
function uText(n){const t=n.nodeValue;if(!t||uSeen.get(n)===t||!/[°″"]|mph|\bin\b|\bft\b|\(IN\)|MPH/i.test(t))return;
  const el=n.parentElement;if(!el||el.closest("script,style,textarea,input,.nounits"))return;let o=t;for(const[re,f]of U_RULES)o=o.replace(re,f);uSeen.set(n,o);if(o!==t)n.nodeValue=o}
function uTick(el){const k=el.getAttribute("data-u"),t=el.textContent;if(!UC[k]||el._u===t)return;const v=nv(t);if(!isFinite(v))return;el.textContent=uFmt(k,v,t.replace(/[^\d.-]/g,""));el._u=el.textContent}
function uWalk(root){if(UNITS()!=="metric")return;if(root.nodeType===3){uText(root);return}if(root.nodeType!==1)return;
  if(root.hasAttribute&&root.hasAttribute("data-u"))uTick(root);root.querySelectorAll&&root.querySelectorAll("[data-u]").forEach(uTick);
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode())if(!n.parentElement||!n.parentElement.hasAttribute("data-u"))uText(n);
  root.querySelectorAll&&root.querySelectorAll("[title],[aria-valuetext]").forEach(e=>{for(const a of["title","aria-valuetext"]){const v=e.getAttribute(a);if(!v)continue;let o=v;for(const[re,f]of U_RULES)o=o.replace(re,f);if(o!==v)e.setAttribute(a,o)}})}
function unitsWatch(){if(UNITS()!=="metric")return;document.documentElement.classList.add("metric");uWalk(document.body);
  new MutationObserver(L=>{for(const r of L){if(r.type==="characterData")uText(r.target);else r.addedNodes.forEach(uWalk)}}).observe(document.body,{subtree:true,childList:true,characterData:true})}
function unitToggle(){return h("button",{class:"unitb",text:UNITS()==="metric"?"°C":"°F","aria-label":"Switch between °F and °C units",title:UNITS()==="metric"?"Showing metric (°C, mm, km/h). Tap for °F, inches, mph":"Showing °F, inches, mph. Tap for metric (°C, mm, km/h)",
  onclick(){try{localStorage.setItem("cwx.units",UNITS()==="metric"?"us":"metric")}catch(e){}location.reload()}})}
// Buy Me a Coffee, top right on every page
const BMC="https://buymeacoffee.com/communicateweather";
// A button (not a link to buymeacoffee.com) with a plain class name: ad blockers hide links to that site and "bmc" classes.
function coffeeBtn(){const b=h("button",{type:"button",class:"supb","aria-label":"Buy me a coffee (opens Buy Me a Coffee)",title:"Help keep the maps running",onclick(){window.open(BMC,"_blank","noopener")}});
  iconLab(b,isPhone()||innerWidth<1500,"cup","Coffee","Buy me a coffee");return b}
// The $3 and $5 membership buttons on Home and Pricing (buttons for the same ad blocker reason)
document.addEventListener("click",e=>{if(e.target.closest("[data-join]"))window.open(BMC,"_blank","noopener")});
// The logo: red COMMUNICATE tag and yellow WEATHER tag, drawn as shapes [fill, path, white outline width] on a 264 x 44 grid,
// so it needs no extra font. Used in the header and on post-ready pictures.
const LOGO=[["#ff4d3d","M8.6 9.2 140.6 5.8C143.3 5.7 145.6 7.9 145.7 10.6L146.3 31.6C146.3 34.4 144.1 36.7 141.4 36.8L9.4 40.2C6.7 40.3 4.4 38.1 4.3 35.4L3.7 14.4C3.7 11.6 5.9 9.3 8.6 9.2Z",2.4],["#fff","M18.3 34.3Q16.1 34.4 14.8 33.1Q13.4 31.8 13.4 29.5L13.1 20.6Q13.1 17.8 14.2 16.3Q15.3 14.7 17.9 14.7Q19.3 14.6 20.4 15.1Q21.5 15.6 22.1 16.6Q22.8 17.6 22.8 19.1L22.9 22.4L19 22.5L18.9 19.7Q18.9 18.8 18.6 18.5Q18.4 18.2 17.9 18.2Q17.4 18.2 17.2 18.6Q17 19 17 19.7L17.3 29.3Q17.3 30.1 17.6 30.4Q17.8 30.8 18.3 30.8Q18.8 30.7 19 30.3Q19.2 29.9 19.2 29.3L19.1 25.8L23.1 25.7L23.1 29.3Q23.2 31.9 21.9 33.1Q20.6 34.3 18.3 34.3ZM29.3 34Q26.9 34.1 25.7 32.7Q24.4 31.4 24.3 28.7L24.1 19.6Q24 17.1 25.2 15.8Q26.4 14.4 28.8 14.4Q31.2 14.3 32.5 15.6Q33.8 16.8 33.8 19.3L34.1 28.5Q34.1 31.1 32.9 32.5Q31.7 34 29.3 34ZM29.3 30.5Q30.2 30.4 30.1 28.7L29.9 19.3Q29.8 17.9 29 17.9Q28 18 28 19.4L28.3 28.8Q28.3 29.7 28.5 30.1Q28.7 30.5 29.3 30.5ZM35.8 33.7 35.3 14.4 41.3 14.2 43.3 25.9 44.7 14.1 50.8 14 51.3 33.3 47.6 33.4 47.3 19.5 45.4 33.4 41.8 33.5 39 19.7 39.4 33.6ZM53 33.2 52.5 13.9 58.5 13.8 60.5 25.5 61.9 13.7 68 13.5 68.5 32.8 64.8 32.9 64.5 19 62.6 33 59 33.1 56.2 19.2 56.6 33.1ZM74.8 32.8Q72.3 32.9 71.1 31.6Q69.9 30.3 69.9 27.6L69.5 13.5L73.3 13.4L73.7 27.4Q73.7 27.8 73.8 28.3Q73.8 28.7 74.1 29Q74.3 29.3 74.7 29.3Q75.2 29.3 75.4 29Q75.6 28.7 75.6 28.2Q75.6 27.8 75.6 27.3L75.3 13.3L79.1 13.2L79.5 27.4Q79.6 30 78.4 31.4Q77.3 32.8 74.8 32.8ZM81.1 32.5 80.6 13.2 84.7 13.1 86.8 22.3 86.5 13 90.4 12.9 90.9 32.2 87 32.3 84.8 22.7 85 32.4ZM92.5 32.2 92 12.9 95.8 12.8 96.3 32.1ZM102.5 32.1Q100.3 32.2 99 30.9Q97.6 29.6 97.6 27.3L97.3 18.4Q97.3 15.6 98.4 14.1Q99.5 12.5 102.1 12.5Q103.5 12.4 104.6 12.9Q105.7 13.4 106.3 14.4Q107 15.3 107 16.9L107.1 20.2L103.2 20.3L103.1 17.5Q103.1 16.6 102.9 16.3Q102.6 16 102.2 16Q101.6 16 101.4 16.4Q101.2 16.8 101.3 17.5L101.5 27.1Q101.5 27.9 101.8 28.2Q102 28.6 102.5 28.6Q103 28.5 103.2 28.1Q103.4 27.7 103.4 27.1L103.3 23.6L107.3 23.5L107.4 27.1Q107.4 29.7 106.1 30.9Q104.8 32 102.5 32.1ZM108.3 31.8 109.7 12.4 116.4 12.3 118.8 31.5 115 31.6 114.7 28.5 112.3 28.6 112.1 31.7ZM112.5 25.5 114.3 25.4 113.2 15.6 113 15.6ZM121.7 31.4 121.3 15.8 118.9 15.9 118.8 12.2 127.5 12 127.6 15.7 125.2 15.7 125.7 31.3ZM129.1 31.2 128.6 11.9 136.5 11.7 136.6 15.5 132.7 15.6 132.8 19.3 136.6 19.2 136.7 22.9 132.9 23 133 27.4 137.2 27.3 137.3 31Z",0],["#ffd02b","M148.9 0.7 254.8 5.3C258.1 5.5 260.7 8.3 260.5 11.6L259.4 37.6C259.2 40.9 256.4 43.4 253.1 43.3L147.2 38.7C143.9 38.5 141.3 35.7 141.5 32.4L142.6 6.4C142.8 3.1 145.6 0.6 148.9 0.7Z",2.4],["#0a1b30","M152.7 32.7 151 7.1 156 7.3 156.8 23.4 158.9 7.4 163.7 7.6 164.4 23.8 166.5 7.7 171.6 8 167.7 33.3 161.5 33 160.7 20.7 159 32.9ZM172 33.5 173.1 8 183.5 8.5 183.3 13.4 178.2 13.2 178 18.1 182.8 18.3 182.6 23.1 177.8 22.9 177.5 28.8 182.9 29 182.7 34ZM183.7 34 187.3 8.6 196.1 9 197.4 34.6 192.5 34.4 192.3 30.3 189.2 30.1 188.7 34.2ZM189.8 26.1 192.1 26.2 191.5 13.2 191.3 13.2ZM201.2 34.8 202.1 14.2 199 14.1 199.2 9.2 210.5 9.7 210.3 14.5 207.3 14.4 206.4 35ZM210.9 35.2 212 9.7 217.1 9.9 216.7 19 219.1 19.2 219.5 10 224.7 10.3 223.6 35.7 218.4 35.5 218.9 24 216.5 23.9 216 35.4ZM225.9 35.8 227 10.4 237.3 10.8 237.1 15.7 232 15.5 231.8 20.5 236.7 20.7 236.4 25.5 231.6 25.3 231.3 31.1 236.7 31.3 236.5 36.3ZM238.2 36.4 239.3 10.9 247.3 11.3Q249.2 11.3 250.2 12.3Q251.2 13.2 251.5 14.8Q251.7 16.4 251.6 18.6Q251.5 20.7 251 21.9Q250.4 23.1 248.9 23.5Q250.1 23.8 250.5 24.8Q251 25.8 250.9 27.3L250.5 36.9L245.4 36.7L245.8 26.7Q245.9 25.6 245.4 25.3Q245 25 244 25L243.4 36.6ZM244.2 20.6 245.4 20.6Q246.5 20.7 246.6 18.4Q246.7 16.9 246.4 16.4Q246.2 15.9 245.6 15.9L244.4 15.9Z",0]];
// Desktop and tablet header: every page has its own tab, all year (Model accuracy opens from the Models page)
function topNav(){
  return h("nav",{"aria-label":"Main"},NAV.map(([k,u,t])=>h("a",{href:u,text:t,"aria-current":k===D.page||(k==="outlooks"&&["mjo","enso","tele"].includes(D.page))||(k==="models"&&D.page==="accuracy")?"page":false})))}
function shell(){
  const mark=h("span");mark.innerHTML='<svg viewBox="0 0 264 44" width="216" height="36" aria-hidden="true">'+LOGO.map(([f,d,w])=>`<path fill="${f}" d="${d}"${w?` stroke="#fff" stroke-width="${w}"`:""}/>`).join("")+"</svg>";
  const tb=h("button",{class:"themeb",text:"Light / dark","aria-label":"Switch light or dark theme",onclick(){const d=document.documentElement.dataset,dark=d.theme?d.theme==="dark":matchMedia("(prefers-color-scheme:dark)").matches;d.theme=dark?"light":"dark";try{localStorage.setItem("theme",d.theme)}catch(e){}}});
  document.body.prepend(h("header",{class:"top"},[h("a",{class:"brand",href:"index.html","aria-label":"CommunicateWeather, home"},[mark]),topNav(),typeof modeToggle==="function"?modeToggle():null,phoneToggle(),unitToggle(),tb,coffeeBtn()]),h("div",{class:"tick",id:"tick"}));
}
// A thin legal strip at the bottom of every page except Home (Home has its own footer) and the about/terms/privacy pages' own text
function legalFoot(){if(D.page==="home"||document.querySelector(".sitelegal"))return;
  document.body.append(h("footer",{class:"sitelegal"},[h("span",{text:"© "+new Date().getFullYear()+" CommunicateWeather · Not an official forecast: for warnings, see the "}),h("a",{href:"https://www.weather.gov/",rel:"noopener",text:"National Weather Service"}),h("span",{text:" · "}),h("a",{href:"terms.html",text:"Terms"}),h("span",{text:" · "}),h("a",{href:"privacy.html",text:"Privacy"}),h("span",{text:" · "}),h("a",{href:"about.html#legal",text:"Data credits"})]))}
function ticker(){
  const t=document.getElementById("tick");if(!M){t.textContent="Waiting for first data build";return}
  const L=M.latest||{};
  [["ao","AO"],["nao","NAO"],["pna","PNA"],["aao","AAO"]].forEach(([k,n])=>{if(L[k])t.append(h("span",{title:"Latest GFS analysis, "+L[k].d},[n+" ",h("b",{class:L[k].v>=0?"p":"n",text:fmt(L[k].v)})]))});
  if(L.oni)t.append(h("span",{title:"Oceanic Niño Index, "+L.oni.s},["ONI ",h("b",{class:L.oni.v>=0?"p":"n",text:fmt(L.oni.v)})]));
  t.append(h("span",{class:"u",text:"Data built "+M.generated}));
}
function card(p){
  const img=h("img",{src:src(p.frames[0].img),alt:p.title,loading:"lazy"});
  const c=h("article",{class:"card"},[h("h3",{text:p.title}),img]);
  if(p.frames.length>1){const lab=h("span",{text:p.frames[0].label}),r=h("input",{type:"range",min:0,max:p.frames.length-1,value:0,"aria-label":"Forecast hour",oninput(){const f=p.frames[r.value];img.src=src(f.img);lab.textContent=f.label}});c.append(h("div",{class:"ctl"},[r,lab]))}
  c.append(h("div",{class:"meta"},[h("span",{text:"Updated "+p.updated}),p.source?h("a",{href:p.source,target:"_blank",rel:"noopener",text:"Source"}):null]));return c;
}
function groupPage(){
  const ps=M.panels.filter(p=>p.group===D.group);
  app.append(h("h1",{text:D.title}));app.append(h("p",{class:"lede",text:D.blurb||""}));
  app.append(ps.length?h("div",{class:"grid"},ps.map(card)):h("p",{class:"note",text:"Nothing here yet. If this section should have maps, check the build log in the Actions tab."}));
}
// Maps in a page (Radar, Observations): the scroll wheel scrolls the page until the map is clicked, Ctrl/⌘ is held, or the map is full screen
function wheelGuard(map,mapEl){map.scrollWheelZoom.disable();let armed=false,hintT=0;const full=()=>document.body.classList.contains("rsfull"),hint=h("div",{class:"rs-wheelhint",hidden:true,text:"Click the map, or hold Ctrl while scrolling, to zoom"});mapEl.append(hint);
  const on=()=>{armed=true;map.scrollWheelZoom.enable()},off=()=>{if(full())return;armed=false;map.scrollWheelZoom.disable()};
  mapEl.addEventListener("pointerdown",on);mapEl.addEventListener("mouseleave",off);
  mapEl.addEventListener("wheel",e=>{if(armed||full())return;
    if(e.ctrlKey||e.metaKey){e.preventDefault();map.setZoomAround(map.mouseEventToContainerPoint(e),map.getZoom()+(e.deltaY<0?.5:-.5));return}
    hint.hidden=false;clearTimeout(hintT);hintT=setTimeout(()=>hint.hidden=true,1400)},{passive:false});
  let was=false;new MutationObserver(()=>{const f=full();if(f===was)return;was=f;if(f)on();else off()}).observe(document.body,{attributes:true,attributeFilter:["class"]})}
// Credit bar under a saved or shared map/radar image: what it shows on the left, the site's address on the right (yellow,
// so it reads on any map). Used by the Models page images and GIFs and the radar's images and GIFs.
function creditBar(c,W,y,bh,left){c.save();c.fillStyle="#0b0f17";c.fillRect(0,y,W,bh);c.textBaseline="middle";const fs=Math.max(11,Math.min(15,Math.round(bh*.56)));
  c.font=`700 ${fs}px system-ui,sans-serif`;const brand="communicatewx.com",bw=c.measureText(brand).width;c.textAlign="right";c.fillStyle="#f2b230";c.fillText(brand,W-10,y+bh/2);
  c.font=`600 ${fs}px system-ui,sans-serif`;c.textAlign="left";c.fillStyle="#cfd6e4";let t=left;const room=W-bw-30;
  while(t.length>4&&c.measureText(t).width>room)t=t.slice(0,-2);if(t!==left)t=t.replace(/.$/,"…");c.fillText(t,10,y+bh/2);c.restore()}
window.creditBar=creditBar;
// Maps recoloured in a map version: a map drawn before it is never put next to one drawn after it, or read with the new colour key.
const RECOLORED={11:/^(snow|snod|hail|uh$|stp$|wchill|pwat)/},styleOf=m=>+(/^v(\d+)/.exec(m&&m.sig||"")||[])[1]||0;
const sameColors=(pid,a,b)=>{if(!a||!b||a===b)return true;const[lo,hi]=a<b?[a,b]:[b,a];return!Object.entries(RECOLORED).some(([v,re])=>+v>lo&&+v<=hi&&re.test(pid))};
const SNOW_RATIO=[["snow_ai","AI-trained"],["snow_tot","10:1 ratio"],["snow_kuch","Kuchera ratio"]];
// Change maps (newest run minus the run before it): which one goes with each product. They live behind the Trend button, not in the product list.
const CHG={snow_tot:"d_snow_tot",snow_kuch:"d_snow_tot",qpf_tot:"d_qpf_tot",z500:"d_z500",z500_anom:"d_z500",mslp:"d_msl",t2m:"d_t2m",t2m_anom:"d_t2m"},CHG_MODELS=["gfs","ifs","aifs","aigfs","gdps"],
  isChg=id=>/^d_/.test(id||""),chgBase=id=>Object.keys(CHG).find(k=>CHG[k]===id),
  CHG_KEY={d_snow_tot:[["#3f86d3","More snow than the last run"],["#e87421","Less snow"]],d_qpf_tot:[["#3a9f4a","Wetter than the last run"],["#ae7a35","Drier"]],d_z500:[["#db5a45","Higher heights than the last run"],["#4f8fd2","Lower heights (deeper dip)"]],
    d_msl:[["#3aa390","Higher pressure than the last run"],["#8762d2","Lower pressure (stronger storm)"]],d_t2m:[["#db5a45","Warmer than the last run"],["#4f8fd2","Colder"]]};
// Maps that stand for a day, a stretch of days or a month say so instead of an hour, on the classic and the interactive map ("Fri, Dec 25", "Dec 24 to Dec 31", "January 2027")
const AVGD={t2m_a5:5,t2m_a7:7,t2m_a10:10};
function mapDay(p,run,f,short){const r0=Date.parse(run+"Z"),D=(ms,o)=>new Date(ms).toLocaleDateString("en-US",{timeZone:"UTC",...o}),md={month:"short",day:"numeric"},e=r0+f*36e5;
  if(p==="hiday")return D(e-432e5,{weekday:"short"})+(short?" "+D(e-432e5,{day:"numeric"}):", "+D(e-432e5,md));
  if(p==="loday")return D(e,{weekday:"short"})+(short?" "+D(e,{day:"numeric"}):" morning, "+D(e,md));
  if(AVGD[p])return D(e-AVGD[p]*864e5,md)+" to "+D(e,md);
  if(p==="t2m_mon")return D(e,short?{month:"short"}:{month:"long",year:"numeric"});
  return null}
async function models(){
  const MS=M.models||[];
  const EU=new Map(),euLoad=async id=>{const L=await euGet(id),e=L&&L.models&&L.models[0];if(e&&(e.params||[]).length&&e.nh)EU.set(id,{...e,area:"eu"});return EU.get(id)},usOf=m=>m.area?MS.find(x=>x.id===m.id)||m:m;
  {const q=decodeURIComponent(location.hash.slice(1)).split("/");if(q[0]==="classic")q.shift();if(isEu(q[1])&&EU_IDS.includes(q[0])||q[0]==="interactive"&&q[3]==="eu")await Promise.all(EU_IDS.map(euLoad))}
  const soon=["HRRR","RRFS"].filter(n=>!MS.some(x=>x.name.includes(n)));
  if(!MS.length){app.append(h("h1",{text:"Models"}),h("p",{class:"note",text:"No model maps in the latest build. Check the Actions tab for the model maps step."}));return}
  const hp=decodeURIComponent(location.hash.slice(1)).split("/"),old=onlyOld((hp[0]==="classic"?hp.splice(0,1)&&hp:hp)[1],hp[2],hp[0]);   // an old classic link opens the new map too, unless only the old one has it
  const nowF=m=>{const r=Date.parse((m&&m.run||"")+"Z");return isFinite(r)?Math.max(0,Math.round((Date.now()-r)/3600e3)):0};   // open on the hour closest to now, not the run start
  const IM={on:false,stale:false};                                  // the interactive map (imap.js), a second way to look at every model
  const S={m:MS.find(x=>x.id===hp[0])||D.own&&MS.find(x=>x.id==="cwxai")||MS.find(x=>x.id==="gfs")||MS[0],r:hp[1],p:hp[2],f:0,pop:false,speed:1,open:{},q:"",playing:false,gen:0};
  S.f=nowF(S.m);
  const wantF=/^f(\d+)$/.exec(hp[3]||""),wantRun=/^\d{10}$/.test(hp[4]||"")?hp[4]:null;
  if(wantF)S.f=+wantF[1];
  window.addEventListener("hashchange",()=>{const id=decodeURIComponent(location.hash.slice(1)).split("/")[0];if(id&&(id==="interactive"||id==="classic"||MS.some(x=>x.id===id)))location.reload()});   // a pasted map link (same model too, e.g. an older run) opens it
  const cur=()=>S.m.params.find(p=>p.id===S.p);
  const regOK=(r,p)=>!!p.regions[r];
  // A new run starts with only the big maps; the states and regions follow. Until the region on screen is drawn for the
  // new run, keep showing it from the run before instead of dropping it from the menu.
  const lacks=(m,r)=>!m.params.some(p=>(p.regions[r]||[]).length);
  const holdOver=()=>{if(S.m.area)return;const L=S.m.auto?S.m.live:S.m,from=S.m;if(L.old||!S.r)return;
    if(L.older&&lacks(L,S.r)&&!lacks(L.older,S.r)){if(!S.m.auto||S.m.tag!==L.older.tag)S.m={...L.older,old:true,auto:true,live:L}}else if(S.m.auto)S.m=L;
    if(S.m!==from&&S.m.run!==from.run)S.f=Math.max(0,S.f+Math.round((Date.parse(from.run+"Z")-Date.parse(S.m.run+"Z"))/3600e3))};   // same valid time in the other run
  // Europe's maps are a separate entry of the same model: swap it in or out when the region changes, at the same valid time
  const euSwap=()=>{const from=S.m,to=isEu(S.r)?(S.m.area?S.m:EU.get(S.m.id)):usOf(S.m);if(!to||to===from)return;S.m=to;S.f=Math.max(0,S.f+Math.round((Date.parse(from.run+"Z")-Date.parse(to.run+"Z"))/3600e3))};
  const fix=()=>{
    euSwap();holdOver();
    if(isChg(S.p)&&!(cur()&&regOK(S.r,cur())))S.p=S.base||chgBase(S.p);          // no change map for this model or area: back to the map itself
    const has=r=>S.m.regions.some(x=>x.id===r)&&S.m.params.some(p=>regOK(r,p)&&(p.regions[r]||[]).length);   // region with at least one map hour
    if(!has(S.r))S.r=has("conus")?"conus":(S.m.regions.find(x=>has(x.id))||S.m.regions[0]).id;
    if(!cur()||!regOK(S.r,cur()))S.p=(["t2m","tcwind","wave_h","t2m_mon"].map(id=>S.m.params.find(p=>p.id===id&&regOK(S.r,p))).find(Boolean)||S.m.params.find(p=>regOK(S.r,p))||S.m.params[0]).id;   // each kind of model opens on its main map
    // Simple view offers the everyday maps, but a link to a specific map (shared, or from the guide pages) opens that map
    if(typeof isSimple==="function"&&isSimple()&&!SIMPLE_MAPS.some(x=>x[0]===S.p)&&!(S.p===hp[2]&&cur())&&!isChg(S.p)){const e=SIMPLE_MAPS.map(x=>S.m.params.find(p=>p.id===x[0]&&regOK(S.r,p))).find(Boolean);if(e)S.p=e.id}};
  fix();
  const pad=n=>String(n).padStart(3,"0"),srcFor=(m,pp=S.p)=>m.alt&&m.src&&m.src[S.r+"/"+pp]?m.alt:m,url=(f,m=S.m,pp=S.p)=>m.hp?`hp:${srcFor(m,pp).base}/${m.id}/${m.tag}/${m.sig||""}/${S.r}/${pp}/${pad(f)}`:`${m.base?m.base+"/":"data/models/"}${m.id}/${S.r}/${pp}/${pad(f)}.webp?r=${encodeURIComponent(m.v||m.run)}`;
  const tagOf=m=>m.tag||(m.run||"").replace(/[-:T]/g,"").slice(0,10);
  const hrs=()=>cur().regions[S.r]||[];
  // ---- frame cache + canvas: every frame is decoded before it is shown, so stepping and playing never flicker
  const cache=new Map(),cv=h("canvas",{class:"mapcv"}),ctx=cv.getContext("2d");
  const status=h("span",{class:"ldg"});
  // Bundled maps: one .pk file per model/region/product holds every hour. Read its index once (small Range
  // request), then each hour's bytes with another Range request. If Range is refused, fetch the file once.
  const packs=new Map();
  function packIdx(m=S.m,pp=S.p){const pu=`${m.base}/${m.id}/${S.r}/${pp}.pk?v=${encodeURIComponent(m.v||m.run)}`;if(packs.has(pu))return packs.get(pu);
    const pr=(async()=>{const r=await fetch(pu);if(!r.ok)throw new Error(r.status);const b=new Uint8Array(await r.arrayBuffer()),dv=new DataView(b.buffer);
      if(String.fromCharCode(...b.slice(0,4))!=="WWP1")throw new Error("bad bundle");const n=dv.getUint16(4,true),idx=new Map();
      for(let i=0;i<n;i++){const o=6+10*i;idx.set(dv.getUint16(o,true),[dv.getUint32(o+2,true),dv.getUint32(o+6,true)])}
      return {pu,idx,whole:r.status===200?b:null}})();
    packs.set(pu,pr);pr.catch(()=>packs.delete(pu));return pr}
  async function packBlob(f,m=S.m,pp=S.p){const P=await packIdx(m,pp),e=P.idx.get(f);if(!e)return null;const [o,l]=e;
    if(!P.whole){try{const r=await fetch(P.pu,{headers:{Range:`bytes=${o}-${o+l-1}`}});if(r.status===206)return new Blob([await r.arrayBuffer()],{type:"image/webp"});
        if(r.ok)P.whole=new Uint8Array(await r.arrayBuffer())}catch(err){P.whole=P.whole||new Uint8Array(await (await fetch(P.pu)).arrayBuffer())}}
    return new Blob([P.whole.subarray(o,o+l)],{type:"image/webp"})}
  // Live runs: one file per forecast hour with every region/product frame, plus one index per run (see scripts/pack.py)
  const hidx=new Map();
  const SRC_URL={cwxai:"cwone.html#about",cwxhr:"cwone.html#short",cwxaiens:"cwone.html#about",gfs:"https://registry.opendata.aws/noaa-gfs-bdp-pds/",gefs:"https://registry.opendata.aws/noaa-gefs/",hrrr:"https://registry.opendata.aws/noaa-hrrr-pds/",rrfs:"https://nomads.ncep.noaa.gov/",
  aigfs:"https://nomads.ncep.noaa.gov/",aigefs:"https://nomads.ncep.noaa.gov/",gefsx:"https://registry.opendata.aws/noaa-gefs/",cfs:"https://registry.opendata.aws/noaa-cfs/",icon:"https://opendata.dwd.de/weather/nwp/",rgem:"https://dd.weather.gc.ca/",nbm:"https://registry.opendata.aws/noaa-nbm/",hrrrak:"https://registry.opendata.aws/noaa-hrrr-pds/",iconeu:"https://opendata.dwd.de/weather/nwp/",icond2:"https://opendata.dwd.de/weather/nwp/",arome:"https://www.data.gouv.fr/datasets/paquets-arome-resolution-0-025deg",ukv:"https://registry.opendata.aws/met-office-uk-deterministic/",ifs:"https://www.ecmwf.int/en/forecasts/datasets/open-data",aifs:"https://www.ecmwf.int/en/forecasts/datasets/open-data",
  eps:"https://www.ecmwf.int/en/forecasts/datasets/open-data",aifsens:"https://www.ecmwf.int/en/forecasts/datasets/open-data",gdps:"https://eccc-msc.github.io/open-data/msc-data/nwp_gdps/readme_gdps_en/",
  geps:"https://eccc-msc.github.io/open-data/msc-data/nwp_geps/readme_geps_en/",reps:"https://eccc-msc.github.io/open-data/msc-data/nwp_reps/readme_reps_en/",
  ukmo:"https://registry.opendata.aws/met-office-global-deterministic/",gfswave:"https://registry.opendata.aws/noaa-gfs-bdp-pds/",gfssat:"https://registry.opendata.aws/noaa-gfs-bdp-pds/",gfsplus:"https://registry.opendata.aws/noaa-gfs-bdp-pds/",ifsplus:"https://www.ecmwf.int/en/forecasts/datasets/open-data",rrfsplus:"https://nomads.ncep.noaa.gov/",refs:"https://nomads.ncep.noaa.gov/",hafs:"https://registry.opendata.aws/noaa-nws-hafs-pds/",hafsb:"https://registry.opendata.aws/noaa-nws-hafs-pds/"};
const srcUrl=id=>SRC_URL[id]||"https://registry.opendata.aws/noaa-gfs-bdp-pds/";
function hpIndex(m=S.m){const k=m.base+"|"+m.id+"|"+m.v;if(!hidx.has(k)){const pr=fetch(`${m.base}/h/${m.id}/${m.tag}/index.json?v=${encodeURIComponent(m.v)}`).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(plusHours).then(X=>{X.ki=new Map(X.keys.map((k,i)=>[k,i]));X.cum={};return X});hidx.set(k,pr);pr.catch(()=>hidx.delete(k))}return hidx.get(k)}
  async function hpBlob(f,m=S.m,pp=S.p){const r0=S.r,X=await hpIndex(m),e=X.h[String(f)];if(!e)return null;const i=X.ki.get(r0+"/"+pp),L=e[1];if(i==null||i>=L.length||!L[i])return null;
    let c=X.cum[f];if(!c){c=[0];for(const n of L)c.push(c[c.length-1]+n);X.cum[f]=c}
    const o=c[i],l=L[i],u0=`${m.base}/h/${m.id}/${m.tag}/${e[0]}.pk`,u=+f>(X.locked??1e9)?await plusUrl(new URL(u0).pathname.slice(1)):u0,r=await fetch(u,{headers:{Range:`bytes=${o}-${o+l-1}`}});
    if(r.status===206)return new Blob([await r.arrayBuffer()],{type:"image/webp"});
    if(r.ok){const b=new Uint8Array(await r.arrayBuffer());return new Blob([b.subarray(o,o+l)],{type:"image/webp"})}return null}
  function fetchFrame(f,m=S.m,pp=S.p){const key=url(f,m,pp);if(cache.has(key))return cache.get(key);
    const im=new Image();im.decoding="async";const pr=new Promise(res=>{im.onload=()=>{(im.decode?im.decode():Promise.resolve()).catch(()=>{}).then(()=>res(im))};im.onerror=()=>res(null)});
    if(m.hp)hpBlob(f,srcFor(m,pp),pp).then(b=>{if(b)im.src=URL.createObjectURL(b);else res0()}).catch(()=>res0());
    else if(m.pack)packBlob(f,m,pp).then(b=>{if(b)im.src=URL.createObjectURL(b);else res0()}).catch(()=>res0());else im.src=key;
    function res0(){im.onerror()}
    cache.set(key,pr);pr.then(v=>{if(!v)setTimeout(()=>{if(cache.get(key)===pr)cache.delete(key)},15000);if(v){cache.set(key+"#",v);if(m===S.m&&pp===S.p)markHour(f)}});return pr}
  const ready=f=>cache.get(url(f)+"#");
  // Changing product, region or member keeps the newest frames, so going back and forth doesn't download them again
  function trimCache(keep){const ks=[...cache.keys()].filter(k=>!k.endsWith("#"));for(const k of ks.slice(0,Math.max(0,ks.length-keep))){const v=cache.get(k+"#");if(v&&v.src.startsWith("blob:"))URL.revokeObjectURL(v.src);cache.delete(k);cache.delete(k+"#")}}
  let drawn="";
  // layers over the picture, and keyboard shortcuts (mapx.js)
  const MX_A={region:()=>S.r,value:()=>null,busy:()=>false,again(){if(!cv.isConnected)return;drawn="";show(S.f);if(S.cmp!=null)renderB(S.f)},times(){setView()},toast:t=>toast(t),keepIn:m=>keepIn(m),compare:()=>cmpb.click(),
    hour(end){const H=hrs();stop();S.f=end?H[H.length-1]:H[0];render()},
    map(d){const L=S.m.params.filter(p=>regOK(S.r,p)&&(p.regions[S.r]||[]).length&&!isChg(p.id)&&!p.memof&&(!isSimple()||SIMPLE_MAPS.some(x=>x[0]===p.id))),i=L.findIndex(p=>p.id===S.p);if(!L.length)return;stop();S.p=L[(i+d+L.length)%L.length].id;setView();side()}};
  const MX=MapX(MX_A);
  // Color strength: maps are drawn on white, so fading the colors toward white is the same as lowering their opacity.
  // Dark gray lines and text (borders, coastlines, isobars, labels) are left alone so they stay crisp, but a gray or near-gray
  // that is one of this map's own colours fades like the rest. Rain maps and the rain/snow type map start at 70%; snow, ice,
  // sleet, snow chances and everything else at 100%. Each visitor's choice is remembered on their device.
  const WINTER=/^(snow|snod|frzr|sleet|ps\d|pr_s\d)/,PRECIP=/^(refc|precip\d|ptype|qpf|pq)/,opKey=()=>WINTER.test(S.p)?"winter":PRECIP.test(S.p)?"precip":"other";
  const keyOf=()=>{const K=M&&M.keys,p=cur();if(!K||!p||!sameColors(S.p,M.style||10,styleOf(S.m)))return null;const id=p.memof||S.p;return S.r!=="nh"&&K[id+"@bc"]||K[id]||null};   // this map's colour scale
  const opGet=()=>{try{const v=localStorage.getItem("cwx.op."+opKey());if(v!=null)return +v}catch(e){}return opKey()==="precip"?.7:1};
  function fade(c,cx){const a=opGet();if(a>=.995||!c.width)return;const W=c.width,H=c.height,y0=Math.round(H*.07),y1=H;
    const own=(keyOf()||[]).map(k=>parseInt(k[2].slice(1),16)).map(v=>[v>>16,(v>>8)&255,v&255]).filter(q=>Math.max(...q)<206&&Math.max(...q)-Math.min(...q)<48);   // the map's own grays and browns
    const d=cx.getImageData(0,y0,W,y1-y0),p=d.data,k=1-a;
    for(let i=0;i<p.length;i+=4){const r=p[i],g=p[i+1],b=p[i+2],mx=r>g?(r>b?r:b):(g>b?g:b),mn=r<g?(r<b?r:b):(g<b?g:b);
      if(mx-mn<30&&mx<200){let hit=false;for(const q of own)if(Math.abs(r-q[0])<15&&Math.abs(g-q[1])<15&&Math.abs(b-q[2])<15){hit=true;break}if(!hit)continue}p[i]=r+(255-r)*k;p[i+1]=g+(255-g)*k;p[i+2]=b+(255-b)*k}
    cx.putImageData(d,0,y0)}
  const raw=document.createElement("canvas"),rctx=raw.getContext("2d",{willReadFrequently:true});
  function show(f){const im=ready(f);if(!im)return false;if(cv.width!==im.naturalWidth||cv.height!==im.naturalHeight){cv.width=im.naturalWidth;cv.height=im.naturalHeight;cv.style.setProperty("--ar",(im.naturalWidth/im.naturalHeight).toFixed(4))}else ctx.clearRect(0,0,cv.width,cv.height);ctx.drawImage(im,0,0);
    if(raw.width!==cv.width||raw.height!==cv.height){raw.width=cv.width;raw.height=cv.height}rctx.drawImage(im,0,0);fade(cv,ctx);MX.draw(ctx,cv.width);drawn=url(f);stage.classList.remove("ldg","miss");return true}
  // safety net: if the map on screen isn't the one selected (a refresh or a slow first load got in the way), draw it again
  setInterval(()=>{if(document.hidden||S.playing||!cv.isConnected||drawn===url(S.f))return;if(!show(S.f))fetchFrame(S.f).then(()=>show(S.f))},2000);
  async function preload(){const g=++S.gen,H=hrs(),i0=Math.max(H.indexOf(S.f),0),order=[...H.slice(i0),...H.slice(0,i0)];let n=0;
    const q=order.slice();const worker=async()=>{while(q.length&&g===S.gen){const f=q.shift();await fetchFrame(f);n++;if(g===S.gen)status.textContent=n<order.length?`Loading ${n}/${order.length}`:""}};
    await Promise.all([worker(),worker(),worker(),worker(),worker(),worker()])}
  const left=h("aside",{class:"side prod"}),right=h("aside",{class:"side reg"}),bar=h("div",{class:"vbar"}),stage=h("div",{class:"stage vstage ldg"}),cap=h("div",{class:"meta"});
  // custom slider on pointer events: mouse, touch and pen all drag and click-to-seek the same way
  const fill=h("div",{class:"sf"}),thumb=h("div",{class:"st"}),slider=h("div",{class:"slider",role:"slider",tabindex:"0","aria-label":"Forecast hour"},[h("div",{class:"sr"}),fill,thumb]);
  slider.setIdx=i=>{const n=hrs().length-1,pc=n>0?i/n*100:0;fill.style.width=pc+"%";thumb.style.left=pc+"%"};
  const seek=e=>{const r=slider.getBoundingClientRect(),H=hrs(),i=Math.round(Math.min(1,Math.max(0,(e.clientX-r.left)/r.width))*(H.length-1));if(H[i]!==S.f){S.f=H[i];render()}};
  slider.addEventListener("pointerdown",e=>{stop();slider.setPointerCapture(e.pointerId);slider.dragging=true;seek(e);e.preventDefault()});
  slider.addEventListener("pointermove",e=>{if(slider.dragging)seek(e)});
  const end=e=>{slider.dragging=false;try{slider.releasePointerCapture(e.pointerId)}catch(_){}};
  slider.addEventListener("pointerup",end);slider.addEventListener("pointercancel",end);
  slider.addEventListener("keydown",e=>{if(e.key==="ArrowRight"||e.key==="ArrowLeft"){e.preventDefault();e.stopPropagation();stop();step(e.key==="ArrowRight"?1:-1)}});
  const lab=h("span",{class:"hr"}),play=h("button",{class:"go",text:"Play"});
  const hsel=h("select",{class:"hsel","aria-label":"Forecast hour",onchange(){stop();S.f=+hsel.value;render()}});
  // hour menus lead with your local time; Expert view adds the forecast hour and Z time forecasters use
  const dayLab=(f,short)=>mapDay(S.p,S.m.run,f,short);
  const utc=()=>MX.utc(),inUtc=()=>utc()?{timeZone:"UTC",hour12:false,hour:"2-digit"}:{},locLabel=f=>new Date(Date.parse(S.m.run+"Z")+f*3600e3).toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric",...inUtc()})+(utc()?"Z":""),
    hourOpt=f=>dayLab(f)||(isSimple()||utc()?`${locLabel(f)} (+${f} h)`:`${locLabel(f)} · ${hrLabel(f)}`);
  const hrLabel=f=>{const dl=dayLab(f);if(dl)return dl;const d=new Date(Date.parse(S.m.run+"Z")+f*3600e3);return "F"+String(f).padStart(3,"0")+" · "+["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][d.getUTCDay()]+" "+String(d.getUTCHours()).padStart(2,"0")+"Z"};
  // Copy / save the map exactly as shown, with a small credit line so it can be pasted into a post or chat
  function mapPng(){return new Promise((ok,no)=>{const pad=26,o=document.createElement("canvas");o.width=cv.width;o.height=cv.height+pad;const c=o.getContext("2d");
    c.fillStyle="#0b0f17";c.fillRect(0,0,o.width,o.height);c.drawImage(cv,0,0);
    const p=(S.m.params||[]).find(q=>q.id===S.p);creditBar(c,o.width,cv.height,pad,`${S.m.name} · ${p?(p.label||p.name):S.p} · ${S.m.init} run · ${hrLabel(S.f)}`);
    o.toBlob(b=>b?ok(b):no(new Error("no image")),"image/png")})}
  const mapName=()=>[S.m.id,S.m.tag||tagOf(S.m),S.r,S.p,"f"+pad(S.f)].join("-")+".png";
  function saveBlob(b,n){const a=document.createElement("a");a.href=URL.createObjectURL(b);a.download=n;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000)}
  const copyb=h("button",{class:"mi",text:"Copy image",title:"Copy this map image to paste into a post or message",async onclick(){
    stop();try{if(!navigator.clipboard||!window.ClipboardItem)throw new Error("no clipboard");
      await navigator.clipboard.write([new ClipboardItem({"image/png":mapPng()})]);toast("Map copied. Paste it anywhere.")}
    catch(e){try{saveBlob(await mapPng(),mapName());toast("This browser can't copy images, so it was saved instead")}catch(_){toast("Couldn't copy the map")}}}});
  const saveb=h("button",{class:"mi",text:"Download image",title:"Download this map as a PNG",async onclick(){stop();try{saveBlob(await mapPng(),mapName())}catch(e){toast("Couldn't save the map")}}});
  // Post-ready pictures: the map on a branded card sized for social apps. Square (1080 x 1080) suits Instagram, Facebook
  // and X posts; tall (1080 x 1920) suits stories, Reels and TikTok. The title, valid time and site address are drawn big
  // enough to read on a phone, so a shared map always says what it is and where it came from.
  function socialPng(tall){return new Promise((ok,no)=>{if(!cv.width)return no(new Error("no map"));
    const W=1080,H=tall?1920:1080,o=document.createElement("canvas");o.width=W;o.height=H;const c=o.getContext("2d"),F='"Barlow Condensed",Barlow,system-ui,sans-serif';
    const p=cur(),rg=S.m.regions.find(r=>r.id===S.r),vt=new Date(Date.parse(S.m.run+"Z")+S.f*3600e3);
    const fit=(t,max,size,wt)=>{let fs=size;do{c.font=`${wt} ${fs}px ${F}`;if(c.measureText(t).width<=max)break;fs-=2}while(fs>18);return fs};
    c.fillStyle="#0a1b30";c.fillRect(0,0,W,H);
    const headH=tall?430:226,footH=tall?300:106,avail=H-headH-footH,sc=Math.min(W/cv.width,avail/cv.height),mw=Math.round(cv.width*sc),mh=Math.round(cv.height*sc),mx=Math.round((W-mw)/2),my=headH+Math.round((avail-mh)/2);
    c.fillStyle="#06101f";c.fillRect(0,headH,W,avail);c.imageSmoothingQuality="high";c.drawImage(cv,mx,my,mw,mh);
    // brand row: the logo
    const by=tall?120:58,ls=tall?1.75:1.5;c.save();c.translate(36,by-22*ls);c.scale(ls,ls);c.strokeStyle="#ffffff";
    for(const[f,d,w]of LOGO){const q=new Path2D(d);c.fillStyle=f;c.fill(q);if(w){c.lineWidth=w;c.stroke(q)}}c.restore();c.textBaseline="middle";
    c.textAlign="right";c.fillStyle="#9fb0c6";c.font=`600 ${tall?30:26}px ${F}`;c.fillText(`${S.m.name} · ${S.m.init} run`,W-40,by);
    const title=p?(p.label||p.name||S.p):S.p,when=dayLab(S.f)||vt.toLocaleString([],{weekday:"long",month:"short",day:"numeric",hour:"numeric",timeZoneName:"short"});
    c.textAlign="left";c.fillStyle="#ffffff";fit(title,W-80,tall?76:58,700);c.fillText(title,40,tall?250:128);
    c.fillStyle="#f2b230";fit(when,W-80,tall?50:36,700);c.fillText(when,40,tall?335:182);
    if(tall){c.fillStyle="#cfd6e4";c.font=`600 34px ${F}`;c.fillText(`${rg?rg.label:""} · forecast hour ${S.f}`,40,395)}
    // footer: where to get the map
    const fy=H-footH/2;c.fillStyle="#f2b230";c.textAlign="right";c.font=`700 ${tall?64:44}px ${F}`;c.fillText("communicatewx.com",W-40,tall?fy+80:fy);
    c.textAlign="left";c.fillStyle="#cfd6e4";c.font=`600 ${tall?36:26}px ${F}`;
    if(tall){c.fillText("Free weather model maps, radar",40,fy-64);c.fillText("and forecasts for your town",40,fy-18)}else c.fillText(`${rg?rg.label+" · ":""}free model maps`,40,fy);
    o.toBlob(b=>b?ok(b):no(new Error("no image")),"image/png")})}
  async function socialSave(tall){stop();try{const b=await socialPng(tall),n=mapName().replace(/\.png$/,tall?"-story.png":"-post.png");
      // on a phone, hand the picture to the share sheet so it can go straight into an app; elsewhere save it
      if(matchMedia("(pointer:coarse)").matches&&navigator.canShare){const f=new File([b],n,{type:"image/png"});if(navigator.canShare({files:[f]})){try{await navigator.share({files:[f]});return}catch(e){if(e&&e.name==="AbortError")return}}}
      saveBlob(b,n);toast(tall?"Saved a story-size picture (1080 × 1920) for Instagram, Facebook or TikTok stories":"Saved a square picture (1080 × 1080) ready to post")}
    catch(e){toast("Couldn't make the picture")}}
  const postb=h("button",{class:"mi",text:"Post picture (square)",title:"A square, branded picture of this map, sized for Instagram, Facebook and X posts",onclick(){socialSave(false)}});
  const storyb=h("button",{class:"mi",text:"Story picture (tall)",title:"A tall 9:16 picture of this map for stories, Reels and TikTok",onclick(){socialSave(true)}});
  // Link that opens exactly this map: model, region, field, hour and run (older runs too)
  // popular US maps have a share page whose link preview shows the map itself (built each run: data/og.json)
  let OG=[];fetch("data/og.json?t="+Math.floor(Date.now()/36e5)).then(r=>r.ok?r.json():[]).then(x=>{OG=x||[]}).catch(()=>{});
  const shareURL=()=>{const hs="#"+["classic",S.m.id,S.r,S.p,"f"+pad(S.f),S.m.tag||tagOf(S.m)].join("/"),k=`${S.m.id}-${S.p}`;
    return(S.r==="conus"&&OG.includes(k)?`${location.origin}/map-${k}.html`:location.origin+location.pathname)+hs};
  const linkb=h("button",{class:"mi",text:"Copy link",title:"Copy a link that opens this exact map",async onclick(){shareMenu.hidden=true;const u=shareURL();
    try{await navigator.clipboard.writeText(u);toast("Link copied. Anyone who opens it sees this exact map.")}catch(e){prompt("Copy this link:",u)}}});
  const nshb=navigator.share?h("button",{class:"mi",text:"Share…",title:"Open your device's share sheet",async onclick(){shareMenu.hidden=true;stop();
    const p=cur();try{let files;try{const f=new File([await mapPng()],mapName(),{type:"image/png"});if(navigator.canShare&&navigator.canShare({files:[f]}))files=[f]}catch(_){}
      await navigator.share({title:`${S.m.name} ${p?p.label||p.name:""}`,text:`${S.m.name} · ${hrLabel(S.f)} · CommunicateWeather`,url:shareURL(),...(files?{files}:{})})}catch(e){}}}):null;
  const shareMenu=h("div",{class:"smenu",hidden:true,role:"menu"},[nshb,linkb,copyb,saveb,postb,storyb].filter(Boolean));
  const keepIn=m=>{m.style.marginLeft="";if(m.hidden)return;const x=m.getBoundingClientRect().right-document.documentElement.clientWidth+8;if(x>0)m.style.marginLeft=-x+"px"};   // a menu near the right edge slides back onto the screen
  const shareb=h("button",{class:"shareb",text:"Share ▾","aria-haspopup":"menu",title:"Share or save this map",onclick(e){e.stopPropagation();gifFill();shareMenu.hidden=!shareMenu.hidden;keepIn(shareMenu)}});
  // Right-click the map (desktop): Copy image / Download / Copy link right where you clicked. Shift+right-click still gives the browser's menu.
  const ctxm=h("div",{class:"smenu ctxm",hidden:true,role:"menu"});document.body.append(ctxm);
  cv.addEventListener("contextmenu",e=>{if(e.shiftKey||matchMedia("(pointer:coarse)").matches)return;e.preventDefault();
    const it=(t,fn)=>h("button",{class:"mi",text:t,onclick(){ctxm.hidden=true;fn()}});
    ctxm.replaceChildren(it("Copy image",()=>copyb.onclick()),it("Download image",()=>saveb.onclick()),it("Copy link to this map",()=>linkb.onclick()),it("Sounding here",()=>cv._snd&&cv._snd(e)));
    ctxm.hidden=false;ctxm.style.left=Math.min(innerWidth-ctxm.offsetWidth-8,e.clientX)+"px";ctxm.style.top=Math.min(innerHeight-ctxm.offsetHeight-8,e.clientY)+"px"});
  document.addEventListener("click",()=>{ctxm.hidden=true});addEventListener("scroll",()=>{ctxm.hidden=true},{passive:true});
  // Ctrl/Cmd+C on the Models page copies the map when nothing is selected
  document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key==="c"&&!String(getSelection())&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName||""))copyb.onclick()});
  document.addEventListener("click",e=>{if(!shareMenu.hidden&&!shareMenu.contains(e.target)&&e.target!==shareb)shareMenu.hidden=true});
  shareMenu.addEventListener("click",e=>{if(e.target.classList.contains("mi")&&e.target!==linkb&&e.target!==gifb)setTimeout(()=>shareMenu.hidden=true,50)});
  const shareWrap=h("span",{class:"swrap"},[shareb,shareMenu]);
  const opLab=h("span",{class:"op-lab"}),opIn=h("input",{type:"range",min:30,max:100,step:5,"aria-label":"Map color strength",oninput(){
      try{localStorage.setItem("cwx.op."+opKey(),String(opIn.value/100))}catch(e){}opSync();drawn="";show(S.f);if(S.cmp!=null)renderB(S.f)}});
  const opReset=h("button",{class:"mi",text:"Reset",onclick(){try{localStorage.removeItem("cwx.op."+opKey())}catch(e){}opSync();drawn="";show(S.f);if(S.cmp!=null)renderB(S.f)}});
  const opMenu=h("div",{class:"smenu opmenu",hidden:true},[h("div",{class:"op-h"},[opLab]),opIn,h("div",{class:"op-ends"},[h("span",{text:"Lighter"}),h("span",{text:"Stronger"})]),opReset]);
  const opb=h("button",{class:"opb",text:"◐","aria-haspopup":"true",title:"Map color strength (lighter shows the borders and towns underneath better)","aria-label":"Map color strength",onclick(e){e.stopPropagation();opSync();opMenu.hidden=!opMenu.hidden;shareMenu.hidden=true;keepIn(opMenu)}});
  function opSync(){const v=Math.round(opGet()*100);opIn.value=v;opLab.textContent=({precip:"Rain map colors: ",winter:"Snow and ice colors: "}[opKey()]||"Map colors: ")+v+"%"}
  document.addEventListener("click",e=>{if(!opMenu.hidden&&!opMenu.contains(e.target)&&e.target!==opb)opMenu.hidden=true});
  const opWrap=h("span",{class:"swrap"},[opb,opMenu]);
  // Favorites: star a map to get a one-tap shortcut on the Home page
  const favb=h("button",{class:"favb","aria-pressed":"false",onclick(){const F=favs(),k=[S.m.id,S.r,S.p].join("/"),i=F.findIndex(x=>x.k===k);
    if(i>=0){F.splice(i,1);toast("Removed from your Home page")}else{F.unshift({k,m:S.m.id,r:S.r,p:S.p});toast("Added to Your maps on the Home page")}saveFavs(F.slice(0,12));favState()}});
  const favState=()=>{favb.hidden=isEu(S.r);const on=favs().some(x=>x.k===[S.m.id,S.r,S.p].join("/"));favb.textContent=on?"★":"☆";favb.setAttribute("aria-pressed",on);
    favb.title=on?"Remove from Your maps on the Home page":"Add to Your maps on the Home page";favb.setAttribute("aria-label",favb.title)};
  const gifb=h("button",{class:"mi",text:"Save loop as GIF",title:"Save this loop as an animated GIF",async onclick(){
    if(gifb.disabled)return;stop();gifb.disabled=true;const A=hrs(),a0=+gfrom.value,a1=+gto.value,lo=Math.min(a0,a1),hi=Math.max(a0,a1);
    const H=A.filter(f=>f>=lo&&f<=hi),key=[S.m.id,S.r,S.p,"f"+pad(lo)+"-"+pad(hi)].join("-");if(!H.length){gifb.disabled=false;return}
    try{const {GIFEncoder,quantize,applyPalette}=await import("https://cdn.jsdelivr.net/npm/gifenc@1.0.3/dist/gifenc.esm.js");
      // every frame carries the same credit bar as the saved image: what it is on the left, communicatewx.com on the right
      const g=GIFEncoder(),W=Math.min(cv.width,760),Mh=Math.round(cv.height*W/cv.width),bh=24,Hh=Mh+bh,oc=document.createElement("canvas");oc.width=W;oc.height=Hh;const oc2=oc.getContext("2d",{willReadFrequently:true});
      const p=(S.m.params||[]).find(q=>q.id===S.p),what=`${S.m.name} · ${p?(p.label||p.name):S.p} · ${S.m.init} run`;
      for(let i=0;i<H.length;i++){gifb.textContent=`GIF ${i+1}/${H.length}`;const im=await fetchFrame(H[i]);if(!im)continue;
        oc2.fillStyle="#0b0f17";oc2.fillRect(0,0,W,Hh);oc2.drawImage(im,0,0,W,Mh);MX.draw(oc2,W,false);creditBar(oc2,W,Mh,bh,`${what} · ${hrLabel(H[i])}`);
        const d=oc2.getImageData(0,0,W,Hh).data,pal=quantize(d,256);g.writeFrame(applyPalette(d,pal),W,Hh,{palette:pal,delay:i===H.length-1?1200:Math.round(450/S.speed)});await new Promise(r=>setTimeout(r))}
      g.finish();const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([g.bytes()],{type:"image/gif"}));a.download=key+".gif";document.body.append(a);a.click();a.remove()
    }catch(e){status.textContent="GIF failed";console.error(e)}
    gifb.disabled=false;gifb.textContent="Save loop as GIF"}});
  // GIF hour range (e.g. 228 to 384): two pickers above the GIF button, filled when the menu opens
  const gfrom=h("select",{"aria-label":"GIF from hour"}),gto=h("select",{"aria-label":"GIF to hour"});
  const gifRow=h("div",{class:"gifrow"},[h("span",{text:"GIF hours"}),gfrom,h("span",{text:"to"}),gto]);
  function gifFill(){const H=hrs(),k=[S.m.id,S.r,S.p].join("/"),o=f=>h("option",{value:f,text:"F"+pad(f)});
    if(gifFill.k===k&&gfrom.options.length===H.length)return;gifFill.k=k;gfrom.replaceChildren(...H.map(o));gto.replaceChildren(...H.map(o));gfrom.value=H[0];gto.value=H[H.length-1]}
  [gfrom,gto].forEach(x=>x.addEventListener("click",e=>e.stopPropagation()));
  // Phones: a plain picture of the map, so press-and-hold gives the phone's own Copy / Save / Share
  const holdb=h("button",{class:"mi",text:"Open image to copy",title:"Opens the map as a picture: press and hold it to copy or save",async onclick(){stop();
    try{const u=URL.createObjectURL(await mapPng()),close=()=>{w.remove();URL.revokeObjectURL(u)};
      const w=h("div",{class:"imgview",onclick(e){if(e.target===w)close()}},[h("div",{class:"iv-top"},[h("span",{text:matchMedia("(pointer:coarse)").matches?"Press and hold the map to copy or save it":"Right-click the map to copy or save it"}),h("button",{class:"sm-x",text:"✕","aria-label":"Close",onclick:close})]),h("img",{src:u,alt:"Map image"})]);
      document.body.append(w)}catch(e){toast("Couldn't make the image")}}});
  const spd=h("select",{"aria-label":"Playback speed",onchange(){S.speed=+spd.value}},[[.5,"0.5×"],[1,"1×"],[2,"2×"],[4,"4×"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===1})));
  let raf=0;
  function stop(){S.playing=false;cancelAnimationFrame(raf);play.textContent="Play"}
  const step=d=>{const H=hrs(),i=H.indexOf(S.f);S.f=H[(Math.max(i,0)+d+H.length)%H.length];render()};
  function loop(){ // advance only when the next frame is decoded; dwell on the last frame
    let last=0;const tick=async t=>{if(!S.playing)return;const H=hrs(),nx=H[(H.indexOf(S.f)+1)%H.length],dwell=H.indexOf(S.f)===H.length-1?900:0;
      if(t-last>=(450/S.speed)+dwell){const im=await fetchFrame(nx);if(!S.playing)return;if(im){last=t;S.f=nx;render()}}
      raf=requestAnimationFrame(tick)};raf=requestAnimationFrame(tick)}
  play.onclick=()=>{if(S.playing){stop();return}S.playing=true;play.textContent="Pause";loop()};
  bar.append(h("button",{text:"⏮","aria-label":"First hour",onclick(){stop();S.f=hrs()[0];render()}}),h("button",{text:"◀","aria-label":"Previous hour",onclick(){stop();step(-1)}}),play,h("button",{text:"▶","aria-label":"Next hour",onclick(){stop();step(1)}}),h("button",{text:"⏭","aria-label":"Last hour",onclick(){stop();const H=hrs();S.f=H[H.length-1];render()}}),slider,hsel,spd,shareWrap,opWrap,...MX.el,favb,lab,status);shareMenu.append(holdb,gifRow,gifb);
  // ---- compare: the same product, region and valid time from a second model, side by side or with a swipe divider
  const cv2=h("canvas",{class:"mapcv"}),ctx2=cv2.getContext("2d"),labA=h("div",{class:"cmpl"}),labB=h("div",{class:"cmpl"}),
    paneA=h("div",{class:"cmpp"},[labA]),paneB=h("div",{class:"cmpp"},[labB,cv2]),cmpWrap=h("div",{class:"cmpw"}),msgB=h("div",{class:"cmpmsg"});
  const cmpSel=h("select",{"aria-label":"Model to compare with",onchange(){S.cmp=cmpSel.value;render()}}),cmpMode=h("select",{"aria-label":"Compare layout",onchange(){S.cmode=cmpMode.value;layout();render()}},[["side","Side by side"],["swipe","Swipe"]].map(([v,t])=>h("option",{value:v,text:t})));
  const swipe=h("input",{type:"range",min:0,max:100,value:50,class:"swipe","aria-label":"Swipe position",oninput(){paneB.style.clipPath=`inset(0 0 0 ${swipe.value}%)`}});
  const cmpBar=h("div",{class:"cmpbar"},[h("span",{text:"Compare with"}),cmpSel,cmpMode,h("a",{href:"learn.html#models",text:"Why models disagree →"})]);
  const cmpb=h("button",{class:"cmpb",text:"Compare",title:"Show a second model next to this one",onclick(){S.cmp=S.cmp?null:"";if(S.cmp!=null){S.trend=false;trLoopStop()}layout();render()}});
  const cmpMS=()=>S.m.area?[...EU.values()]:MS,cmpOK=m=>m!==S.m&&m.params.some(p=>p.id===S.p&&p.regions[S.r]);
  function layout(){cmpb.setAttribute("aria-pressed",S.cmp!=null?"true":"false");trendb.setAttribute("aria-pressed",S.trend?"true":"false");
    trSync();if(S.trend&&trMode==="change"){trKey.replaceChildren(...(CHG_KEY[S.p]||[]).map(([c,t])=>h("span",{},[h("i",{style:"background:"+c}),t])),h("span",{class:"note",text:"Newest run minus the run before it, for the same moment. The top of the map names both."}));stage.replaceChildren(trBar,trKey,cv,cap,helpBox);return}
    if(S.trend){stage.replaceChildren(trBar,trMsg,trMode==="grid"?trGrid:h("div",{class:"trloop"},[trBigLab,trBig]),cap,helpBox);return}
    if(S.cmp==null){stage.replaceChildren(cv,cap,helpBox);return}
    const opts=cmpMS().filter(cmpOK);if(!opts.some(m=>m.id===S.cmp))S.cmp=(opts.find(m=>m.id===(S.m.id==="ifs"?"gfs":"ifs"))||opts[0]||{}).id||"";
    cmpSel.replaceChildren(...opts.map(m=>h("option",{value:m.id,text:m.name,selected:m.id===S.cmp})));
    cmpWrap.className="cmpw "+(S.cmode==="swipe"?"swp":"side");paneA.replaceChildren(labA,cv);paneB.style.clipPath=S.cmode==="swipe"?`inset(0 0 0 ${swipe.value}%)`:"";
    cmpWrap.replaceChildren(paneA,paneB,...(S.cmode==="swipe"?[swipe]:[]));stage.replaceChildren(cmpBar,cmpWrap,msgB,cap,helpBox)}
  async function renderB(f){stage.classList.remove("ldg");const B=cmpMS().find(m=>m.id===S.cmp);labA.textContent=`${S.m.name} · Init ${S.m.init}`;if(!B){msgB.textContent=opts0()?"":"No other model has this map for this region.";return}
    const vt=Date.parse(S.m.run+"Z")+f*3600e3,fB=Math.round((vt-Date.parse(B.run+"Z"))/3600e3),pB=B.params.find(p=>p.id===S.p),HB=pB&&pB.regions[S.r]||[];
    labB.textContent=`${B.name} · Init ${B.init} · F${pad(fB)}`;
    if(!HB.includes(fB)){ctx2.clearRect(0,0,cv2.width,cv2.height);msgB.textContent=`${B.name} has no map for this exact time (its run started at a different hour or hasn't reached it yet). Step to another hour.`;return}
    if(!sameColors(S.p,styleOf(S.m),styleOf(B))){ctx2.clearRect(0,0,cv2.width,cv2.height);msgB.textContent=`${styleOf(B)<styleOf(S.m)?B.name:S.m.name} is still being redrawn in the new colors, so the two can't be compared yet. Check back within a few hours.`;return}
    msgB.textContent="";const im=await fetchFrame(fB,B);if(!im||S.f!==f)return;if(cv2.width!==im.naturalWidth||cv2.height!==im.naturalHeight){cv2.width=im.naturalWidth;cv2.height=im.naturalHeight}else ctx2.clearRect(0,0,cv2.width,cv2.height);ctx2.drawImage(im,0,0);fade(cv2,ctx2);MX.draw(ctx2,cv2.width,false)}
  const opts0=()=>cmpMS().some(cmpOK);
  const helpBox=h("div",{class:"helpbox"});
  // ---- Trend: the same map, region and valid time from the last few runs, oldest first, to see how the forecast changed
  const trendb=h("button",{class:"cmpb",text:"Trend",title:"See how this forecast changed: the same time from the last few runs",onclick(){S.trend=!S.trend;if(S.trend){S.cmp=null;const c=chgOf();if(c){trMode="change";trGo(c)}else if(trMode==="change")trMode="grid"}else if(isChg(S.p))trGo(S.base||chgBase(S.p));trLoopStop();layout();render()}});
  // the change map for the product on screen, when this run has one
  const chgOf=()=>{const id=CHG[S.p],p=id&&S.m.params.find(q=>q.id===id);return p&&(p.regions[S.r]||[]).length?id:null};
  const trGo=id=>{if(id===S.p)return;stop();if(isChg(id))S.base=S.p;S.p=id;setView();side()};
  // keeps the Trend mode and the product in step, whichever one changed (a new product, area or model, or a shared link)
  function trSync(){if(isChg(S.p)){if(!S.base)S.base=chgBase(S.p);if(!S.trend||trMode!=="change"){S.trend=true;S.cmp=null;trMode="change"}}
    else if(S.trend&&trMode==="change"){const c=chgOf();if(c){S.base=S.p;S.p=c}else trMode="grid"}
    const b=trSeg.children,can=isChg(S.p)||chgOf(),why=can?"":S.m.area?"Change maps are made for North America only":!CHG[S.p]?"Change maps are made for snowfall, precipitation, 500 mb heights, pressure and temperature":!CHG_MODELS.includes(S.m.id)?"Change maps are made for the GFS, Euro, Canadian and the two AI models":"The change map for this run and area isn't out yet";
    [...b].forEach(x=>{x.setAttribute("aria-pressed",String(x.dataset.k===trMode));if(x.dataset.k==="change"){x.disabled=!can;x.title=why}});trWhy.textContent=why?why+".":""}
  const trGrid=h("div",{class:"trgrid"}),trBig=h("canvas",{class:"mapcv"}),trBigLab=h("div",{class:"cmpl"}),trMsg=h("p",{class:"note trmsg"});
  let trMode="grid",trTimer=0,trFrames=[];
  const trSeg=h("div",{class:"trseg",role:"group","aria-label":"Trend layout"},[["change","Change map"],["grid","Side by side"],["loop","Loop"]].map(([k,t])=>h("button",{type:"button","data-k":k,"aria-pressed":"false",text:t,onclick(){if(trMode===k)return;trMode=k;trLoopStop();
    const to=k==="change"?chgOf():isChg(S.p)?S.base||chgBase(S.p):null;if(to)trGo(to);layout();render()}}))),trWhy=h("span",{class:"note"}),trKey=h("div",{class:"trkey"});
  const trBar=h("div",{class:"cmpbar"},[h("b",{text:"Trend"}),trSeg,trWhy,h("a",{href:"learn.html#models",text:"Why forecasts change →"})]);
  function trLoopStop(){clearInterval(trTimer);trTimer=0}
  function drawOn(c,im){if(c.width!==im.naturalWidth||c.height!==im.naturalHeight){c.width=im.naturalWidth;c.height=im.naturalHeight}const x=c.getContext("2d",{willReadFrequently:true});x.clearRect(0,0,c.width,c.height);x.drawImage(im,0,0);fade(c,x);MX.draw(x,c.width,false)}
  async function renderTrend(f){stage.classList.remove("ldg");const live=S.m.live||S.m,vt=Date.parse(S.m.run+"Z")+f*3600e3,gen=++trGen;
    const tags=[...new Set([live.tag,...(live.prev||[]).map(p=>p.tag),...((live.alt&&live.alt.prev)||[]).map(p=>p.tag)].filter(Boolean))].sort().reverse().slice(0,live.id==="hrrr"?6:5).reverse();
    const ents=await Promise.all(tags.map(t=>t===live.tag?Promise.resolve(live):runEntry(live,t).catch(()=>null)));if(gen!==trGen)return;
    const newest=Math.max(...ents.map(styleOf));const items=ents.map((e,i)=>{if(!e)return{tag:tags[i],miss:"not saved"};const fr=Math.round((vt-Date.parse(e.run+"Z"))/3600e3),p=e.params.find(q=>q.id===S.p),H=p&&p.regions[S.r]||[];
      return{e,fr,tag:tags[i],miss:!p?"no such map":fr<0?"starts later":!H.includes(fr)?"not out yet":!sameColors(S.p,newest,styleOf(e))?"drawn in the old colors":null}});
    const lab=it=>`${(it.e||live).name} · ${it.e?it.e.init:it.tag.slice(8)+"Z"} run${it.e&&!it.miss?" · F"+pad(it.fr):""}`;
    trMsg.textContent=`Valid ${new Date(vt).toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric"})}. When run after run lands in the same place, confidence is higher; big jumps mean the models are still unsure.`;
    if(trMode==="grid"){trGrid.replaceChildren(...items.map(it=>{const c=h("canvas",{class:"mapcv"}),cell=h("div",{class:"trcell"},[h("div",{class:"cmpl",text:lab(it)}),it.miss?h("div",{class:"trmiss",text:it.miss}):c]);
        if(!it.miss)fetchFrame(it.fr,it.e).then(im=>{if(im&&gen===trGen)drawOn(c,im)});return cell}))}
    else{trFrames=await Promise.all(items.filter(it=>!it.miss).map(async it=>({it,im:await fetchFrame(it.fr,it.e)})));if(gen!==trGen)return;trFrames=trFrames.filter(x=>x.im);
      let k=0;const step=()=>{if(!trFrames.length){trBigLab.textContent="No saved runs reach this time yet.";return}const x=trFrames[k%trFrames.length];drawOn(trBig,x.im);trBigLab.textContent=lab(x.it)+(k%trFrames.length===trFrames.length-1?" (newest)":"");k++};
      trLoopStop();step();trTimer=setInterval(step,1100)}}
  let trGen=0;
  bar.prepend(trendb);bar.prepend(cmpb);stage.append(cv,cap,helpBox);
  // ---- Member snowfall (ensembles): the grid of every member (click one) and each member's own map, with ‹ › to step through them
  const memBar=h("div",{class:"membar",hidden:true}),memSide=h("div",{class:"memside",hidden:true}),memImg=h("img",{alt:"Every member's snowfall. Click one to open it."}),memHi=h("div",{class:"memhi"});
  memSide.append(h("div",{class:"memt",text:"All members (click one)"}),h("div",{class:"memwrap"},[memImg,memHi]));
  stage.insertBefore(memBar,cv);cv.after(memSide);
  const memBase=()=>{const p=cur();return !p?null:p.mem?p:p.memof?S.m.params.find(q=>q.id===p.memof&&q.mem)||null:null};
  const memLab=nm=>/^(0|c00|000)$/.test(nm)?"Control":"#"+(String(nm).replace(/^p?0*/,"")||"0");
  const memGo=pid=>{if(!S.m.params.some(q=>q.id===pid&&regOK(S.r,q))){toast("That member's map isn't ready yet");return}stop();S.p=pid;setView();side()};
  const memPick=(B,x,y)=>{const g=B.grid,c=Math.floor((x-g.x0)/g.gw),r=Math.floor((y-g.y0)/g.gh);if(c<0||c>=g.cols||r<0||r>=g.rows)return null;const i=r*g.cols+c;return i<B.mem.length?B.mem[i]:null};
  function memUI(){const B=memBase(),p=cur(),one=!!(B&&p.memof);stage.classList.toggle("memmode",one);stage.classList.toggle("memgrid",!!(B&&!one));memBar.hidden=!B;memSide.hidden=!one;
    if(!B)return;
    const i=one?B.mem.indexOf(p.id.slice(B.id.length+1)):-1,pidOf=k=>k>=0&&k<B.mem.length?B.id+"_"+B.mem[k]:null;
    const btn=(t,pid,ttl)=>h("button",{text:t,title:ttl,disabled:!pid,onclick(){if(pid)memGo(pid)}});
    memBar.replaceChildren(...(one?[btn("‹ "+(i>0?memLab(B.mem[i-1]):""),pidOf(i-1),"Previous member"),h("b",{text:(i>=0?(memLab(B.mem[i])==="Control"?"Control run":"Member "+memLab(B.mem[i]).slice(1)):"")+` · ${B.mem.length} in all`}),
        btn((i<B.mem.length-1?memLab(B.mem[i+1]):"")+" ›",pidOf(i+1),"Next member"),btn("▦ All members",B.id,"Back to the grid of every member")]
      :[h("b",{text:`${B.mem.length} members`}),h("span",{text:"Click any small map to open that member big, then step through them with ‹ ›."})]));
    if(one){const g=B.grid,key=url(S.f,S.m,B.id);memHi.hidden=i<0||!memImg.getAttribute("src");      // the highlight moves at once; the picture only changes with the hour or run
      if(i>=0){const c=i%g.cols,r=Math.floor(i/g.cols);Object.assign(memHi.style,{left:(g.x0+c*g.gw)*100+"%",top:(g.y0+r*g.gh)*100+"%",width:g.gw*100+"%",height:g.gh*100+"%"})}
      if(memImg._k!==key)fetchFrame(S.f,S.m,B.id).then(im=>{if(!im||S.f+S.m.id+B.id!==f0)return;memImg._k=key;memImg.src=im.src;memHi.hidden=i<0});
      const f0=S.f+S.m.id+B.id;[i+1,i-1].forEach(k=>{const id=pidOf(k);if(id)fetchFrame(S.f,S.m,id)})}}      // the members next door load ahead, so ‹ › is instant
  memImg.addEventListener("click",e=>{const B=memBase();if(!B)return;const r=memImg.getBoundingClientRect(),nm=memPick(B,(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height);if(nm)memGo(B.id+"_"+nm)});
  // swipe left/right on the map to step through hours (set up before the member click below, which stops the event: the swipe has to hear the release first, or hovering keeps changing the hour)
  {let x0=null,acc=0;cv.style.touchAction="pan-y";cv.addEventListener("pointerdown",e=>{x0=e.clientX;acc=0;cv.setPointerCapture(e.pointerId);stop()});
  cv.addEventListener("pointermove",e=>{if(x0===null)return;const n=Math.trunc((e.clientX-x0)/28);if(n!==acc){step(n-acc);acc=n}});
  const up=()=>{x0=null};cv.addEventListener("pointerup",up);cv.addEventListener("pointercancel",up)}
  {let md=null;cv.addEventListener("pointerdown",e=>{md=[e.clientX,e.clientY]});
   cv.addEventListener("pointerup",e=>{const p=cur();if(!p||!p.mem)return;e.stopImmediatePropagation();const tap=md&&Math.hypot(e.clientX-md[0],e.clientY-md[1])<6;md=null;if(!tap)return;   // the member grid: a click opens that member (no sounding)
     const r=cv.getBoundingClientRect(),nm=memPick(p,(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height);if(nm)memGo(p.id+"_"+nm)})}
  // Point at (or tap) the map to read the value: the colour under the pointer is matched to the map's colour scale.
  {const tip=h("div",{class:"valtip",hidden:true,role:"status"});document.body.append(tip);let tHide=0,down=null;
    const fmt=v=>v==null?"":Math.abs(v)>=100?String(Math.round(v)):String(+v.toFixed(Math.abs(v)<1?2:1)).replace(/^0\./,".").replace(/^-0\./,"-.");
    const TY={rain:"Rain",frzr:"Freezing rain",sleet:"Sleet",snow:"Snow"};
    const valAt=e=>valPx(e.offsetX/cv.clientWidth,e.offsetY/cv.clientHeight);
    // One pixel can be a border, a coast or a printed number, so a small square around the town votes. Only close matches to the
    // color bar count, and a mostly white square is "nothing here", so a line's color can never turn into an inch of snow.
    MX_A.value=(fx,fy,short)=>{const v=vote(fx,fy,short,110);return v==null&&/°/.test(cur().units||"")?vote(fx,fy,short,45):v};      // temperature covers all land, so a town under a printed number looks a little wider
    const vote=(fx,fy,short,part)=>{const key=keyOf();if(!key||!cv.width)return null;const R=Math.max(5,Math.round(cv.width/part)),x=Math.round(fx*cv.width)-R,y=Math.round(fy*cv.height)-R;if(x<0||y<0||x+2*R>=cv.width||y+2*R>=cv.height)return null;
      const d=rctx.getImageData(x,y,2*R+1,2*R+1).data,C=key.map(k=>parseInt(k[2].slice(1),16)),n=key.map(()=>0),N=d.length/4;let white=0;
      for(let i=0;i<d.length;i+=4){let j=-1,m=150;C.forEach((c,q)=>{const v=(d[i]-(c>>16))**2+(d[i+1]-((c>>8)&255))**2+(d[i+2]-(c&255))**2;if(v<m){m=v;j=q}});if(j>=0)n[j]++;else if(d[i]>246&&d[i+1]>246&&d[i+2]>246)white++}
      const tot=n.reduce((q,v)=>q+v,0);if(tot<N*.08||white>tot&&!/°/.test(cur().units||""))return null;let h2=tot/2,j=0;const ty=key.some(k=>k[3]);
      if(ty)j=n.indexOf(Math.max(...n));else while(h2>n[j]&&j<n.length-1)h2-=n[j++];                                   // the middle value of the square, or the most common type
      return say(key[j],short)};
    // true where the picture already has a number printed (temperature and snow or rain total maps)
    MX_A.busy=(x,y,w,ht)=>{if(!cv.width)return true;const d=rctx.getImageData(Math.round((x-w/2)*cv.width),Math.round((y-ht/2)*cv.height),Math.max(1,Math.round(w*cv.width)),Math.max(1,Math.round(ht*cv.height))).data;let n=0;for(let i=0;i<d.length;i+=4){const a=d[i],b=d[i+1],c=d[i+2];if(a<60&&b<60&&c<60&&Math.abs(a-b)<12&&Math.abs(b-c)<12)n++}return n>d.length/4*.035};show(S.f);
    // the value at a spot (0 to 1 across and down)
    function valPx(fx,fy){const key=keyOf();if(!key||!cv.width)return null;
      const x=Math.round(fx*cv.width),y=Math.round(fy*cv.height);if(x<0||y<0||x>=cv.width||y>=cv.height)return null;
      const d=rctx.getImageData(Math.max(0,x-1),Math.max(0,y-1),3,3).data;let r=0,g=0,b=0,n=0;for(let i=0;i<d.length;i+=4)if(d[i+3]>200){r+=d[i];g+=d[i+1];b+=d[i+2];n++}if(!n)return null;r/=n;g/=n;b/=n;
      let best=null,bd=1e9;for(const k of key){const c=parseInt(k[2].slice(1),16),dd=(r-(c>>16))**2+(g-((c>>8)&255))**2+(b-(c&255))**2;if(dd<bd){bd=dd;best=k}}
      if(!best||bd>26*26)return null;return say(best)}
    // `short` gives one number for the city numbers: the middle of a color band, or its low end on rain and snow maps
    function say(best,short){const u=cur().units||"";
      if(short)return best[3]?TY[best[3]]:best[1]==null||/^(in|in\/hr)$/.test(u)?(best[0]>0||best[1]==null?fmt(best[0])+(u==="in"?"\u2033":""):null):String(Math.round((best[0]+best[1])/2*(Math.abs(best[1])<10?10:1))/(Math.abs(best[1])<10?10:1))+(u[0]==="°"?"°":"");
      const rng=best[1]==null?`${fmt(best[0])}+ ${u}`:`${fmt(best[0])}–${fmt(best[1])} ${u}`;return(best[3]?TY[best[3]]+" · ":"")+rng.trim()}
    function showTip(e,txt){if(!txt){tip.hidden=true;return}tip.textContent="≈ "+txt;tip.hidden=false;const W=innerWidth;tip.style.left=Math.min(W-tip.offsetWidth-8,e.clientX+14)+"px";tip.style.top=Math.max(8,e.clientY-38)+"px"}
    cv.addEventListener("pointermove",e=>{if(e.pointerType==="mouse"&&!e.buttons)showTip(e,valAt(e))});cv.title="Click for a sounding at that spot";cv.style.cursor="crosshair";
    cv.addEventListener("pointerleave",()=>{tip.hidden=true});
    cv.addEventListener("pointerdown",e=>{down=[e.clientX,e.clientY]});
    cv.addEventListener("pointerup",e=>{const tap=down&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<6;down=null;if(!tap)return;
      if(e.pointerType==="mouse"){soundAt(e);return}
      tip.textContent="";const v=valAt(e);tip.append((v?"≈ "+v+"  ":""),h("button",{class:"sndbtn",text:"Sounding here ›",onclick(){tip.hidden=true;soundAt(e)}}));
      tip.hidden=false;tip.style.left=Math.min(innerWidth-tip.offsetWidth-8,e.clientX+14)+"px";tip.style.top=Math.max(8,e.clientY-38)+"px";clearTimeout(tHide);tHide=setTimeout(()=>tip.hidden=true,5000)});
    // Click the map for a sounding at that spot (like Tropical Tidbits): pixel -> lat/lon from data/geo/{region}.json, then tools.js draws it
    const geo={};cv._snd=e=>soundAt(e);async function soundAt(e){const x=e.offsetX*cv.width/cv.clientWidth,y=e.offsetY*cv.height/cv.clientHeight;
      try{const G=geo[S.r]||(geo[S.r]=await fetch(`data/geo/${S.r}.json`).then(r=>r.ok?r.json():Promise.reject(r.status)));
        const sx=G.w/cv.width,fx=x*sx/G.step,fy=y*sx/G.step,i=Math.floor(fx),j=Math.floor(fy);if(i<0||j<0||i>=G.nx-1||j>=G.ny-1)return;
        const c=[G.ll[j*G.nx+i],G.ll[j*G.nx+i+1],G.ll[(j+1)*G.nx+i],G.ll[(j+1)*G.nx+i+1]];if(c.some(q=>!q))return toast("No sounding off the map edge.");
        const ax=fx-i,ay=fy-j,uw=c.map(q=>q[0]);if(Math.max(...uw)-Math.min(...uw)>180)return;
        const lerp=k=>(c[0][k]*(1-ax)+c[1][k]*ax)*(1-ay)+(c[2][k]*(1-ax)+c[3][k]*ax)*ay,lat=lerp(1),lon=lerp(0);
        if(!window.openSounding)await new Promise((ok,no)=>{const sc=document.createElement("script");sc.src="tools.js?v="+(((document.querySelector('script[src^="app.js"]')||{}).src||"").split("?v=")[1]||"");sc.onload=ok;sc.onerror=no;document.head.append(sc)});
        window.openSounding(lat,lon,S.m.id,Date.parse(S.m.run+"Z")+S.f*3600e3)}catch(err){toast("Soundings aren't available for this map yet.")}}
    addEventListener("scroll",()=>{tip.hidden=true},{passive:true})}
  const runp=h("div",{class:"runp"}),selbar=h("div",{class:"selbar"}),optbar=h("div",{class:"cmpbar optbar",hidden:true});
  // Quick picks above the map for the maps that come in a few flavors: high or low and the day, 5/7/10 days, smoke at the ground or in the whole sky, the month, the city
  const FLAV=[[["hiday","High"],["loday","Low"]],[["t2m_a5","5 days"],["t2m_a7","7 days"],["t2m_a10","10 days"]],[["smoke","Near the ground"],["smoke_col","Whole sky"]]];
  function options(){const seg=(lab,items)=>items.length>1?[h("div",{class:"trseg",role:"group","aria-label":lab},items.map(([t,on,go])=>h("button",{type:"button","aria-pressed":String(!!on),text:t,onclick(){if(!on){stop();go()}}})))]:[];
    const fl=(FLAV.find(x=>x.some(y=>y[0]===S.p))||[]).filter(([id])=>S.m.params.some(p=>p.id===id&&(p.regions[S.r]||[]).length)),rg=S.m.regions.find(r=>r.id===S.r),
      city=rg&&rg.group==="Cities"?S.m.regions.filter(r=>r.group==="Cities"&&S.m.params.some(p=>(p.regions[r.id]||[]).length)):[],days=["hiday","loday","t2m_mon"].includes(S.p)?hrs():[];
    const kids=[...seg("Kind of map",fl.map(([id,t])=>[t,id===S.p,()=>{const e=S.f;S.p=id;S.f=hrs().find(f=>f>=e)??hrs()[hrs().length-1]??e;setView();side()}])),
      ...seg("Day",days.map(f=>[dayLab(f,true),f===S.f,()=>{S.f=f;render()}])),
      ...seg("City",city.length?[...city.map(r=>[r.label,r.id===S.r,()=>{S.r=r.id;fix();setView();side()}]),["← Whole US",false,()=>{S.r="conus";fix();setView();side()}]]:[])];
    if(S.p==="t2m_mon")kids.push(h("span",{class:"note",text:"A lean, not a forecast: seasonal outlooks are often wrong for any one place."}));
    optbar.hidden=!kids.length;optbar.replaceChildren(...kids)}
  const fmtLocal=ms=>{const d=new Date(ms);if(utc())return`${String(d.getUTCHours()).padStart(2,"0")}Z ${d.toLocaleDateString([],{month:"short",day:"numeric",timeZone:"UTC"})}`;return d.toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})+" "+d.toLocaleDateString([],{month:"short",day:"numeric"})};
  function runPanel(){
    const m=S.m,daily=!!memBase(),all=(m.all&&m.all.length?m.all:hrs()).filter(f=>!daily||(f>0&&f%24===0)||hrs().includes(f)).sort((a,b)=>a-b),have=new Set(hrs()),r0=Date.parse(m.run+"Z");
    // complete = every hour of the run is in. Hours are drawn in parallel, so the last one can land before the middle ones:
    // the last hour alone only counts when the model's own hour count says nothing is missing (some maps have no hour 0).
    const lastAll=all[all.length-1],lastHave=Math.max(0,...have),whole=!(m.all_n>0&&m.nh>=0)||m.old||m.nh>=m.all_n,done=have.size>=all.length||(lastHave>=lastAll&&whole);
    // Run menu: the newest run plus the last few, kept on R2
    const live=m.live||m,rl=t=>{const d=new Date(Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10)));return`${t.slice(8,10)}Z ${d.toLocaleString("en-US",{month:"short",day:"numeric",timeZone:"UTC"})}`};
    const o2=live.alt||live.older,tags=[...new Set([live.tag,live.older&&live.older.tag,...(live.prev||[]).map(p=>p.tag),...((o2&&o2.prev)||[]).map(p=>p.tag)].filter(Boolean))].sort().reverse().slice(0,8);
    const sel=h("select",{class:"runsel","aria-label":"Run time",title:"Pick an older run to compare",onchange(){openRun(live,sel.value)}},
      tags.map((t,i)=>h("option",{value:t,text:isPhone()?rl(t)+(i===0?" · new":""):rl(t)+" run"+(live.id==="hrrr"&&+t.slice(8,10)%6===0?" · 48 h":"")+(i===0?" · latest":""),selected:t===(m.tag||tagOf(m))})));
    const grid=h("div",{class:"hgrid",role:"group","aria-label":"Forecast hours"},(dayLab(S.f)?all.filter(f=>have.has(f)):all).map(f=>{const ok=have.has(f),ld=!!ready(f);
      return h("button",{"data-f":f,class:ok?(ld?"ld":"nl"):"un",disabled:!ok,"aria-current":f===S.f?"true":false,title:ok?dayLab(f)||fmtLocal(r0+f*3600e3):"Not out yet",text:pad(f),onclick(){stop();S.f=f;render()}})}));
    const um=m.area?usOf(m):m,eu=m.area?live:EU.get(m.id),older=!um.old&&um.older,here=new Set(um.regions.filter(r=>r.id===S.r||um.params.some(p=>regOK(r.id,p))).map(r=>r.id)),        // regions the new run doesn't have yet come from the run before
      regs=[...um.regions.filter(r=>here.has(r.id)),...(older?older.regions.filter(r=>!here.has(r.id)&&!lacks(older,r.id)).map(r=>({...r,run:older.init.slice(0,3)})):[]),...(eu?eu.regions.filter(r=>!lacks(eu,r.id)).map(r=>({...r,run:eu.tag<(um.live||um).tag?eu.init.slice(0,3):""})):[])];
    const rsel=h("select",{class:"regsel","aria-label":"Region",title:"Pick the area of the map",onchange(){const id=rsel.value,was=S.m;stop();S.r=id;
        fix();if(S.m!==was){tabs();if(S.m.auto)toast(`The ${live.init.slice(0,3)} maps for this area are still being drawn. Showing the ${S.m.init.slice(0,3)} run until they're in.`);else if(S.m.area&&S.m.tag<(usOf(S.m).tag||""))toast(`Europe maps are drawn after the US ones. Showing the ${S.m.init.slice(0,3)} run for now.`)}setView();side()}},
      [...new Set(regs.map(r=>r.group))].map(g=>{const rs=regs.filter(r=>r.group===g);
        return rs.length?h("optgroup",{label:g},rs.map(r=>h("option",{value:r.id,text:r.label+(r.run?" · "+r.run+" run":""),selected:r.id===S.r}))):null}).filter(Boolean));
    // Snow ratio: the 10:1 and Kuchera snowfall maps are the same forecast with a different snow-to-liquid ratio, so on
    // either one a small menu flips to the other (same run, region and hour) without hunting through the product list.
    const rt=SNOW_RATIO.filter(([id])=>S.m.params.some(p=>p.id===id&&(p.regions[S.r]||[]).length));
    const ratio=rt.length>1&&rt.some(([id])=>id===S.p)?h("label",{class:"selb ratiob",title:"10:1 counts every inch of water as 10 inches of snow. Kuchera changes the ratio with the temperature above the ground: more in cold, fluffy snow, less in wet snow."+(rt[0][0]==="snow_ai"?" AI-trained is learned from millions of real snow measurements.":"")},[h("span",{text:"Snow ratio"}),
      h("select",{class:"ratiosel","aria-label":"Snow ratio",onchange(e){const id=e.target.value;if(id===S.p)return;stop();S.p=id;try{localStorage.setItem("cwx.slr",id)}catch(_){}setView();side()}},rt.map(([id,t])=>h("option",{value:id,text:t,selected:id===S.p})))]):null;
    selbar.replaceChildren(h("label",{class:"selb"},[h("span",{text:"Run"}),sel]),h("label",{class:"selb"},[h("span",{text:"Region"}),rsel]),ratio);
    if(isSimple()&&!m.old){runp.hidden=true;selbar.firstChild.hidden=true;return}          // Simple view: Play, the slider and one date; the run menu and the hour grid are in Expert view
    runp.hidden=false;
    runp.replaceChildren(h("div",{class:"ftl",text:dayLab(S.f)?"This map is for:":utc()?"Forecast time (UTC):":"Forecast time (local):"}),h("div",{class:"ftv"},[h("b",{text:`(+${S.f} hr) `}),dayLab(S.f)||fmtLocal(r0+S.f*3600e3)]),
      h("div",{class:"prog"+(done?" done":""),text:done?`Model run complete: ${lastHave}/${lastAll}`:`Model run in progress: ${lastHave}/${lastAll}`}),
      h("div",{class:"hleg"},[h("span",{class:"ld",text:"Loaded"}),h("span",{class:"nl",text:"Not Loaded"}),h("span",{class:"un",text:"Unavailable"})]),grid,
      daily?h("p",{class:"note",text:"Member maps are made once a day of the forecast: hour 24, 48, 72 and so on."}):null,
      ...(["ifs","eps"].includes(m.id)?[euroNote()]:[]));
  }
  // Load an older run: its maps' hours come from that run's index on R2; labels come from the newest run's entry
  // An older run's entry (hours per map from that run's index on R2; labels from the newest run). Cached.
  const runCache=new Map();
  function runEntry(live,tag){const k=(live.area||"")+live.id+"|"+tag;if(runCache.has(k))return runCache.get(k);
    const one=async(e)=>{const p=(e.prev||[]).find(x=>x.tag===tag);if(!p)return null;const base=p.base||e.base;
      const X=await fetch(`${base}/h/${e.id}/${tag}/index.json?v=${encodeURIComponent(p.v||"")}`).then(r=>r.json()).then(plusHours);const reg={};
      X.keys.forEach((k,i)=>{const[r,pid]=k.split("/");const hs=Object.entries(X.h).filter(([f,v])=>v[1][i]>0).map(([f])=>+f).sort((a,b)=>a-b);if(hs.length)(reg[pid]=reg[pid]||{})[r]=hs});
      const params=[...(live.params||[]),...((o2&&o2.params)||[])].filter((q,i,a)=>a.findIndex(z=>z.id===q.id)===i&&reg[q.id]).map(q=>({...q,regions:reg[q.id]}));
      return{...e,alt:undefined,src:undefined,all:undefined,mbase:undefined,sig:X.sig||"",tag,run:p.run,init:p.init,v:p.v,base,nh:p.nh,params,hp:true,prev:e.prev}};
    const o2=live.alt||live.older;
    const pr=(async()=>{let a=await one(live).catch(()=>null),b=!o2?null:o2.tag===tag?{...o2}:await one(o2).catch(()=>null);if(!a&&b){a=b;b=null}if(!a)return null;const e=b?mergeSrc(a,b):a;e.live=live;e.old=true;return e})();
    runCache.set(k,pr);pr.then(v=>{if(!v)runCache.delete(k)});return pr}
  async function openRun(live,tag){
    if(tag===live.tag){stop();if(lacks(live,S.r)){const n=(S.m.regions.find(r=>r.id===S.r)||{}).label;S.r="conus";toast(`The newest run isn't drawn for ${n||"that area"} yet, so here is CONUS`)}S.m=live;fix();tabs();side();setView();return}
    try{const e=await runEntry(live,tag);if(!e){toast("That run isn't saved anymore");return}stop();S.m=e;
      if(!hrs().includes(S.f))S.f=(hrs()[0]??0);fix();tabs();side();setView();toast(`Showing the older ${e.name} ${e.init} run`)}
    catch(err){toast("Couldn't load that run")}}
  function markHour(f){const b=runp.querySelector(`[data-f="${f}"]`);if(b&&b.className==="nl")b.className="ld"}
  function setView(){ // new product or region: restart the frame cache
    if(IM.on){IM.stale=true;return}                                 // hidden behind the interactive map: catch up when it is back on screen
    const wasT=S.trend+trMode;trSync();
    S.gen++;trimCache(isPhone()?40:90);const H=hrs();if(!H.includes(S.f))S.f=H.reduce((a,b)=>Math.abs(b-S.f)<Math.abs(a-S.f)?b:a,H[0]);
    hsel.replaceChildren(...H.map(f=>h("option",{value:f,text:hourOpt(f)})));
    if(typeof helpCard==="function"){const sn=(typeof SIMPLE_MAPS!=="undefined"&&isSimple())?(SIMPLE_MAPS.find(x=>x[0]===S.p)||[])[1]:null;helpBox.replaceChildren(helpCard((cur()&&cur().memof)||S.p,sn))}
    if(S.cmp!=null||isChg(S.p)||wasT!==S.trend+trMode)layout();render();preload();if(!IM.on)history.replaceState(null,"","#"+["classic",S.m.id,S.r,S.p].join("/"));favState();
  }
  async function render(){
    if(!hrs().length&&S.m.locked!=null){stop();stage.classList.remove("ldg","miss");stage.replaceChildren(h("div",{class:"vplus"},[h("h2",{text:"This model is in Plus"}),h("p",{text:"Every day from CommunicateWeather One, the ensemble too, for $4.99 a month or $29.99 a year."}),h("a",{class:"btn",href:"plus.html",text:"See Plus"}),h("a",{href:"plus.html#account",text:"Already have it? Sign in"})]));stage.dataset.plus=1;return}
    if(stage.dataset.plus){delete stage.dataset.plus;layout()}
    const p=cur(),H=hrs(),f=S.f;slider.setIdx(H.indexOf(f));hsel.value=f;slider.setAttribute("aria-valuetext",dayLab(f)||"Hour "+f);runPanel();options();
    lab.textContent=`Init: ${S.m.init}   Hour: ${f} / ${H[H.length-1]}`;
    const vt=new Date(Date.parse(S.m.run+"Z")+f*3600e3),rg=S.m.regions.find(r=>r.id===S.r);
    cap.replaceChildren(h("span",{text:`${S.m.name} ${S.m.res} · ${p.label} · ${rg.label}`}),h("span",{text:dayLab(f)||"Valid "+vt.toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit",timeZoneName:"short"})+(isSimple()?"":" ("+vt.toUTCString().slice(17,22)+"Z)")}),h("a",{href:srcUrl(S.m.id),target:"_blank",rel:"noopener",text:"Data source"}),h("a",{href:"accuracy.html",text:"Which model has been closest lately?"}),...(S.m.src==="aimodel"?[h("span",{class:"owncap",text:"Our own experimental model, not an official forecast. Made from "+(S.m.id==="cwxhr"?"NOAA and ECMWF":"NOAA, ECMWF, DWD and Canadian")+" open data (CC BY 4.0), modified."+(S.m.wn?" Includes Google WeatherNext 3, © 2024-6 Google LLC: experimental data, not validated or approved for real world use.":"")}),...(S.m.wn?[h("a",{class:"owncap",href:"aimodel.html#google",text:"About Google's data"})]:[])]:[]));
    if(S.cmp!=null)renderB(f);
    if(S.trend&&trMode!=="change")renderTrend(f);
    memUI();
    if(!show(f)){await fetchFrame(f);if(S.f===f)show(f)}
  }
  function side(){
    const filt=h("div",{class:"seg"},[["All",false],["Popular",true]].map(([t,v])=>h("button",{text:t,"aria-current":S.pop===v?"true":false,onclick(){S.pop=v;side()}})));
    const avail=S.m.params.filter(p=>regOK(S.r,p)&&!p.memof&&!isChg(p.id)),selP=(cur()&&cur().memof)||(isChg(S.p)?S.base||chgBase(S.p):S.p),groups=[...new Set(avail.map(p=>p.group))];
    const easy=typeof isSimple==="function"&&isSimple()?SIMPLE_MAPS.map(([id,nm])=>[avail.find(p=>p.id===id),nm]).filter(x=>x[0]):[];
    const fam=(FLAV.find(x=>x.some(y=>y[0]===S.p))||[]).map(y=>y[0]),lit=p=>p.id===selP||(fam.includes(p.id)&&!easy.some(([q])=>q.id===selP));   // 5 or 10 days lights up the 7-day entry, Low lights up High
    if(easy.length&&cur()&&!isChg(S.p)&&!easy.some(([p])=>lit(p)))easy.push([cur(),cur().label]);       // the map a link opened stays in the list
    if(easy.length)left.replaceChildren(h("h3",{text:"Main products"}),...easy.map(([p,nm])=>h("button",{class:"pi",text:nm,"aria-current":lit(p)?"true":false,onclick(){stop();S.p=p.id;setView();side()}})),
        h("p",{class:"simple-more"},["Simple view shows the most-used products. ",h("button",{class:"linkb",text:`Show all ${avail.length} products (Expert view)`,onclick(){setMode("expert")}})]));
    else{const secs=typeof sectionOf==="function"?[...new Map(groups.map(g=>{const x=sectionOf(g);return[x[0],x]})).values()].sort((a,b)=>{const i=x=>{const k=SECTIONS.findIndex(y=>y[0]===x[0]);return k<0?99:k};return i(a)-i(b)}):groups.map(g=>[g,"",[g]]);
      left.replaceChildren(h("h3",{text:"Product Selection"}),filt,...secs.map(([name,ico,gs])=>{
        const inside=gs.filter(g=>groups.includes(g)),ps=avail.filter(p=>inside.includes(p.group)&&(!S.pop||p.popular));if(!ps.length)return null;
        const op=S.open[name]!==undefined?S.open[name]:ps.some(p=>p.id===selP);
        const items=inside.flatMap(g=>{const q=ps.filter(p=>p.group===g);if(!q.length)return[];const sh=inside.length>1&&typeof SUBHEAD!=="undefined"?SUBHEAD[g]:null;
          return[sh?h("div",{class:"psub",text:sh}):null,...q.map(p=>h("button",{class:"pi",text:p.label+" ("+p.units+")","aria-current":p.id===selP?"true":false,onclick(){stop();S.p=p.id;setView();side()}}))]});
        return h("div",{class:"grp"},[h("button",{class:"gh sec","aria-expanded":op?"true":"false",onclick(){S.open[name]=!op;side()}},[ico?h("span",{class:"sico","aria-hidden":"true",text:ico}):null,h("span",{text:name}),h("span",{class:"scount",text:String(ps.length)}),h("span",{class:"chev",text:op?"▾":"▸"})]),...(op?items:[])]);
      }))}
    // companion models (GFS satellite, the "More maps" sets) are drawn as models of their own so they never hold up the main maps: link them both ways
    const COMP={gfs:[["gfssat","Simulated Satellite (Infrared)"],["gfsplus","More maps: advection, frontogenesis, severe"]],ifs:[["ifsplus","More maps: advection, frontogenesis, moisture"]],rrfs:[["rrfsplus","More maps: severe, winter, upper air"]]};
    const PAR={gfssat:"gfs",gfsplus:"gfs",ifsplus:"ifs",rrfsplus:"rrfs"},par=PAR[S.m.id]&&MS.find(m=>m.id===PAR[S.m.id]);
    const links=par?[[par,"← All "+(par.id==="ifs"?"Euro":par.name)+" maps"]]:(COMP[S.m.id]||[]).map(([id,t])=>[MS.find(m=>m.id===id),t]).filter(x=>x[0]);
    const more=left.querySelector(".simple-more");
    for(const[to,t]of links)(more||left).insertAdjacentElement(more?"beforebegin":"beforeend",h("button",{class:"pi",text:t,onclick(){const r=S.r;pick(to);if(S.r!==r)toast(`Showing ${S.m.regions.find(x=>x.id===S.r).label}`)}}));
    right.replaceChildren(runp);   // the Run and Region menus sit above the map (selbar), so the map gets the room
  }
  const pick=m=>{if(m===S.m)return;stop();S.m=m;S.f=nowF(m);S.open={};fix();tabs();side();setView()};
  const MT=modelTabs(MS,()=>S.m,pick,soon),mtabs2=MT.el;const tabs=MT.render;
  tabs();
  // One-time tips for first visitors (dismissed for good on this device)
  let tipEl=null;try{if(!localStorage.getItem("cwx.tips1")&&(FIRST||!localStorage.getItem("cwx.tipsSeen"))){localStorage.setItem("cwx.tipsSeen","1");const ph=isPhone();
    const li=(b,t)=>h("li",{},[h("b",{text:b}),t]);
    const tipList=h("ul",{hidden:true},[
      li(ph?"Maps ▴ ":"Left column: ","pick what to show, such as temperature, snow or radar."),
      li("Run and Region ","menus above the map pick an older run or another area."+(isSimple()?"":(ph?" Hours ▴ ":" The right column ")+"shows which forecast hours are loaded.")),
      li("▶ Play ","animates the forecast. "+(ph?"Swipe the slider":"Use the ← → keys")+" to step hour by hour."),
      li("Share ▾ ","copies the image or a link to this exact map."),
      li("☆ ","pins the map to Your maps on the Home page.")]);
    const tipT=h("button",{class:"tips-h tips-open","aria-expanded":"false",text:"New here? Quick tips ▾",onclick(){const o=tipList.hidden;tipList.hidden=!o;tipT.setAttribute("aria-expanded",String(o));tipT.textContent=o?"New here? Quick tips ▴":"New here? Quick tips ▾"}});
    tipEl=h("div",{class:"tips tips-mini",role:"note"},[tipT,tipList,
      h("button",{class:"tips-x",text:"Got it",onclick(){try{localStorage.setItem("cwx.tips1","1")}catch(e){}tipEl.remove()}})])}}catch(e){}
  setTimeout(()=>{if(stage.classList.contains("ldg")&&!drawn)stage.classList.add("miss");stage.classList.remove("ldg")},20000);   // nothing after 20 s: say so instead of an empty box
  // The page is the interactive map (imap.js). The old maps open only for what it can't show yet (onlyOld), and when a browser can't draw it.
  const swEl=h("div",{class:"mapkind"},[h("button",{type:"button","aria-pressed":"true",text:"← Back to the new map",onclick(){goInter()}})]),imBox=h("div",{class:"imbox"});
  const barH=()=>{const t=imBox.getBoundingClientRect().top+scrollY;if(IM.on)document.documentElement.style.setProperty("--bar",Math.round(t)+"px")};new ResizeObserver(barH).observe(document.querySelector(".top"));addEventListener("resize",barH);
  const mark=()=>{document.documentElement.classList.toggle("im-on",IM.on)};
  async function goInter(o){if(IM.on&&!o)return;stop();const hash0=location.hash;IM.on=true;mark();
    try{await imLoad();
      const M1=await window.openInteractive(imBox,o||{model:S.m.id,map:S.p,when:Date.parse(S.m.run+"Z")+S.f*3600e3,...(S.m.area?{area:S.m.area,place:(S.m.regions.find(r=>r.id===S.r)||{}).label}:{})},()=>IM.on,srcUrl,EU);IM.map=M1}
    catch(err){console.error(err);IM.on=false;mark();history.replaceState(null,"",o?"#":hash0);if(IM.stale){IM.stale=false;setView()}toast("The new map did not load in this browser. Here are the old maps.")}}
  app.append(h("h1",{text:"Models"}),swEl,mtabs2,imBox,h("div",{class:"vwrap modwrap"},[left,h("div",{class:"vmid"},[tipEl,selbar,optbar,bar,stage]),right]));
  document.onkeydown=e=>{if(IM.on||e.target.tagName==="INPUT"||e.target.tagName==="SELECT"||e.target===slider)return;if(MX.key(e)){e.preventDefault();return}if(e.key==="ArrowRight"){stop();step(1)}if(e.key==="ArrowLeft"){stop();step(-1)}if(e.key===" "){e.preventDefault();play.click()}};
  // #interactive/model/map/area/fHOUR/run, or an old link: #model/region/map/fHOUR/run. See onlyOld for what is still only on the old maps.
  if(hp[0]==="interactive"){const F=+(/^f(\d+)$/.exec(hp[4]||"")||[])[1],t=/^\d{10}$/.test(hp[5]||"")?hp[5]:null,t0=t&&Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8));goInter({model:hp[1]||"gfs",map:hp[2]||"ptype",when:t&&F>=0?t0+F*36e5:Date.now(),run:t,area:/^(eu|ak)$/.test(hp[3]||"")?hp[3]:"",tool:hp[6]})}
  else if(!old)goInter({tool:/^d_/.test(hp[2]||"")?"chg":hp[1]==="nh"?"pole":"",model:S.m.id,map:hp[2]||"ptype",when:(wantRun&&wantF?Date.UTC(+wantRun.slice(0,4),+wantRun.slice(4,6)-1,+wantRun.slice(6,8),+wantRun.slice(8)):Date.parse((S.m.run||"")+"Z"))+S.f*36e5||Date.now(),run:wantRun,...(isEu(hp[1])?{area:"eu"}:/^s_(ak|hi)$/.test(hp[1]||"")?{area:"ak",place:hp[1]}:hp[1]?{place:hp[1]}:{})});
  barH();side();setView();
  if(wantRun&&wantRun!==(S.m.tag||tagOf(S.m))){const f0=S.f;openRun(S.m,wantRun).then(()=>{if(wantF&&hrs().includes(+wantF[1])){S.f=+wantF[1];render()}});void f0}
  if(!EU.size)setTimeout(()=>Promise.all(EU_IDS.map(euLoad)).then(()=>{if(!EU.size)return;if(!IM.on)runPanel();else if(IM.map)IM.map.lists()}),2500);
  let lastV=Object.fromEntries(MS.map(m=>[m.id,m.v])),lastStamp=null;liveStamp().then(x=>{lastStamp=x}).catch(()=>{});
  let tick=0;
  async function poll(){
    if(document.hidden)return;
    if(++tick%3&&!(((S.m.live||S.m).nh||0)<((S.m.live||S.m).all_n||0)))return;        // every 20 s while a run is coming in, every minute otherwise
    if(S.m.area&&!S.m.old){const e0=S.m,v=await euGet(e0.id,"-v");
      if(v&&v.v!==e0.v){const had=hrs().length,e=await euLoad(e0.id);if(e&&S.m===e0){S.m=e;S.f+=Math.round((Date.parse(e0.run+"Z")-Date.parse(e.run+"Z"))/3600e3);fix();tabs();side();setView();
        if(e.tag!==e0.tag)toast(`${e.name} ${e.init} run is coming in for Europe`);else if(hrs().length>had)toast(`New ${e.name} hours for Europe`)}}}
    if(IM.on&&IM.map&&IM.map.area()){const i=IM.map.on(),v=await euGet(i,"-v");if(v&&v.v!==(EU.get(i)||{}).v)await euLoad(i)}      // imap.js notices the new entry by itself
    let L;try{L=await liveStamp()}catch(e){return}
    if(L===lastStamp)return;lastStamp=L;
    let N;try{N=await loadManifest()}catch(e){return}
    const before=hrs().slice(),oldTag=tagOf(S.m);
    (N.models||[]).forEach(n=>{const m=MS.find(x=>x.id===n.id);if(m&&m.v!==n.v){for(const k in m)delete m[k];Object.assign(m,n)}});
    lastV=Object.fromEntries(MS.map(m=>[m.id,m.v]));T=N.generated||T;
    fix();tabs();
    if(S.m.old){runPanel();return}                                  // looking at an older run: leave it alone
    if(tagOf(S.m)!==oldTag){S.f=nowF(S.m);side();setView();toast(`${S.m.name} ${S.m.init} run is coming in`);return}
    const H=hrs(),add=H.filter(f=>!before.includes(f));
    hsel.replaceChildren(...H.map(f=>h("option",{value:f,text:hourOpt(f)})));render();
    if(add.length){add.forEach(f=>fetchFrame(f));toast(`New ${S.m.name} hours: F${pad(add[0])}${add.length>1?"–F"+pad(add[add.length-1]):""}`)}
  }
  const tst=h("div",{class:"toast",role:"status"});document.body.append(tst);
  function toast(t){if(IM.on)return;tst.textContent=t;tst.classList.add("on");clearTimeout(tst._t);tst._t=setTimeout(()=>tst.classList.remove("on"),6000)}
  setInterval(poll,20000);document.addEventListener("visibilitychange",()=>{if(!document.hidden){tick=2;poll()}});
}
// Model tabs shared by the Models and Meteograms pages: regular models, then one button per group
// (AI Single, Ensembles) that opens a second row with that group's models.
// Three dropdowns: short-range (hours to 2–3 days), global (out to 1–2 weeks, AI models at the end) and ensembles.
const MGROUPS=[{k:"short",label:"Short-range",soon:[]},{k:"global",label:"Global",soon:[]},{k:"ocean",label:"Ocean",soon:[]},{k:"trop",label:"Tropical",soon:[],always:true,empty:"No storms active right now. The HAFS hurricane model shows up here when one forms."},{k:"ens",label:"Ensembles",soon:["ECMWF EPS","ECMWF AIFS Ens","CMC GEPS","NOAA AIGEFS"]},{k:"long",label:"Long Range",soon:[]}];
const SHORT_IDS=["cwxhr","hrrr","rrfs","rrfsplus","rgem","nbm","nam","nam3k","hrw"],TROP_IDS=["hafs","hafsb"],LONG_IDS=["gefsx","cfs"],OCEAN_IDS=["gfswave","gfssat"],OTHER_IDS=["gfsplus","ifsplus"];
const mrank=m=>OTHER_IDS.includes(m.id)?2:m.ai?1:0,MHEAD=["","AI models","Other"];                                    // order inside a menu: physics models, AI models, then the "More maps" sets
const mgroup=m=>OCEAN_IDS.includes(m.id)?"ocean":m.long||LONG_IDS.includes(m.id)?"long":(m.tropical||TROP_IDS.includes(m.id))?"trop":m.ens?"ens":(m.short||SHORT_IDS.includes(m.id))?"short":"global";
function modelTabs(MS,cur,pick,soon=[]){
  // Regular models are tabs; each group (AI Single, Ensembles) is a tab that opens a dropdown menu of its models.
  const top=h("div",{class:"tabs"}),menu=h("div",{class:"mmenu",role:"menu",hidden:true}),el=h("div",{class:"mtabwrap"},[top,menu]);
  let openK=null;
  const close=()=>{if(!openK)return;const k=openK;openK=null;menu.hidden=true;render();top.querySelector(`[data-k="${k}"]`)?.focus()};
  document.addEventListener("pointerdown",e=>{if(openK&&!el.contains(e.target)&&!menu.contains(e.target))close()});
  document.addEventListener("keydown",e=>{if(e.key==="Escape"&&openK){e.preventDefault();close()}});
  // phones fire resize when the address bar slides; only a real width change closes the menu
    let lastW=innerWidth;window.addEventListener("resize",()=>{if(innerWidth===lastW)return;lastW=innerWidth;if(openK)close()});top.addEventListener("scroll",()=>{if(openK&&!menu.classList.contains("msheet"))close()});
    const scrim=h("div",{class:"mscrim",hidden:true,onclick(){close()}});
    new MutationObserver(()=>{scrim.hidden=menu.hidden||!menu.classList.contains("msheet")}).observe(menu,{attributes:true,attributeFilter:["hidden","class"]});
  const btn=(m,c)=>h("button",{text:m.name,"aria-current":c&&m.id===c.id?"true":false,onclick(){pick(m)}});
  function open(G){
    const c=cur();openK=G.k;
    const gm=MS.filter(m=>mgroup(m)===G.k).sort((a,b)=>mrank(a)-mrank(b));   // physics models first, then AI, then Other
    menu.replaceChildren(h("div",{class:"mmh",text:G.label}),...gm.flatMap((m,i)=>[...(i>0&&mrank(m)>mrank(gm[i-1])?[h("div",{class:"mmh",text:MHEAD[mrank(m)]})]:[]),h("button",{role:"menuitemradio","aria-checked":m.id===c.id?"true":"false",text:m.name,onclick(){openK=null;menu.hidden=true;if(m!==cur())pick(m);render()}})]),
      ...G.soon.filter(n=>!MS.some(m=>m.name===n)).map(n=>h("button",{role:"menuitem",disabled:true,text:n+" · coming soon"})),
      ...(!gm.length&&G.empty?[h("p",{class:"mmempty",text:G.empty})]:[]));
    if(typeof isPhone==="function"&&isPhone()){menu.classList.add("msheet");menu.style.left=menu.style.top="";if(menu.parentElement!==document.body)document.body.append(scrim,menu);
      menu.append(h("button",{class:"msdone",text:"Done",onclick(){close()}}));menu.hidden=false;render();menu.scrollTop=0}
    else{menu.classList.remove("msheet");if(menu.parentElement!==el)el.append(menu);
    menu.hidden=false;render();
    const b=top.querySelector(`[data-k="${G.k}"]`),wr=el.getBoundingClientRect(),br=b.getBoundingClientRect();
    menu.style.left=Math.max(0,Math.min(br.left-wr.left,wr.width-menu.offsetWidth))+"px";menu.style.top=(br.bottom-wr.top+2)+"px"}
    (menu.querySelector('[aria-checked="true"]')||menu.querySelector("button:not(:disabled)"))?.focus();
  }
  menu.addEventListener("keydown",e=>{const bs=[...menu.querySelectorAll("button:not(:disabled)")],i=bs.indexOf(document.activeElement);
    if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();bs[(i+(e.key==="ArrowDown"?1:-1)+bs.length)%bs.length]?.focus()}
    else if(e.key==="Tab")close()});
  function render(){const c=cur(),g=mgroup(c);
    top.replaceChildren(...MS.filter(m=>!mgroup(m)).map(m=>btn(m,c)),
      ...MGROUPS.filter(G=>(G.always&&D.page!=="meteo")||MS.some(m=>mgroup(m)===G.k)).map(G=>h("button",{class:"ensb","data-k":G.k,"aria-haspopup":"menu","aria-expanded":openK===G.k?"true":"false","aria-current":g===G.k?"true":false,
        title:g===G.k?G.label+": "+c.name:"Choose a model",onclick(){openK===G.k?close():open(G)}},[g===G.k?G.label+" · "+c.name:G.label,h("span",{class:"car",text:"▾","aria-hidden":"true"})])),
      ...soon.map(n=>h("button",{text:n,disabled:true,title:"Coming soon"})));
    if(!openK)menu.hidden=true}
  render();return {el,render}}
function tabbed(items,sel,pick,big){return h("div",{class:"tabs"+(big?" big":"")},items.map(n=>h("button",{text:n,"aria-current":n===sel?"true":false,onclick(){pick(n)}})))}
// MJO, the stratosphere and the teleconnection indices (AO, NAO, PNA, AAO, ENSO) all live on one page
const TELE_INFO={AO:["Arctic Oscillation","Pressure over the Arctic. Negative lets cold air spill south into the US and Europe; positive keeps it locked up near the pole."],
  NAO:["North Atlantic Oscillation","The pressure seesaw between Iceland and the Azores. Negative often means a colder, stormier East Coast in winter; positive, milder."],
  PNA:["Pacific-North American pattern","The jet stream shape over North America. Positive builds a ridge in the West and a trough in the East (cold East); negative flips it."],
  AAO:["Antarctic Oscillation","The Southern Hemisphere's version of the AO, around Antarctica."],
  ENSO:["El Niño & La Niña","Water temperatures in the tropical Pacific that tilt whole seasons. El Niño often means a stormier southern US in winter; La Niña, a drier South and colder North."]};
function mjo(){
  const T=M.panels.filter(p=>p.group==="Tropics"),S=M.panels.filter(p=>p.group==="Stratosphere");
  const P=M.panels.filter(p=>p.group==="Teleconnections"),key=p=>p.title.split(" ")[0],rk=p=>/deterministic/.test(p.title)?0:/ensemble forecast/.test(p.title)?1:/observed/.test(p.title)?2:3;
  const EN=M.panels.filter(p=>p.group==="ENSO"),names=["AO","NAO","PNA","AAO"].filter(n=>P.some(p=>key(p)===n)).concat(EN.length?["ENSO"]:[]);
  const subs=[...new Set(T.map(p=>p.tab||"Other"))].concat(window.mjoAI?["Our AI","Extended"]:[]),hash=decodeURIComponent(location.hash.slice(1));
  let top=hash==="Stratosphere"?"Stratosphere":(hash==="Teleconnections"||names.includes(hash))?"Teleconnections":"MJO",sub=subs.includes(hash)?hash:subs[0],tsel=names.includes(hash)?hash:names[0];
  const box=h("div");app.append(h("h1",{text:"MJO & Teleconnections"}),glossify(h("p",{class:"lede",text:"The slow patterns that steer the weather weeks ahead: the MJO in the tropics, the stratosphere over the pole, and the big pressure patterns (AO, NAO, PNA) and ENSO."})),box);
  const tops=["MJO","Stratosphere"].concat(names.length?["Teleconnections"]:[]);
  function draw(){
    box.replaceChildren(tabbed(tops,top,n=>{top=n;location.hash=n==="MJO"?sub:n==="Teleconnections"?tsel:n;draw()},true));
    if(top==="MJO"&&(sub==="Our AI"||sub==="Extended"))box.append(tabbed(subs,sub,n=>{sub=n;location.hash=n;draw()}),window.mjoAI(sub==="Extended"?"ext":""));
    else if(top==="MJO")box.append(tabbed(subs,sub,n=>{sub=n;location.hash=n;draw()}),sub==="Phase Composites"?glossify(h("div",{class:"lede mjoc"},[
        h("p",{text:"What the MJO usually does to US weather. Each map set averages 30 years (1979-2008) of days when the MJO was in each of its 8 phases, for one 3-month season. Use the slider to change the season; it opens on this one."}),
        h("p",{},[h("b",{text:"Left side, composites: "}),"the typical anomaly in each phase. Orange and red are warmer (or wetter) than normal, blue colder (or drier)."]),
        h("p",{},[h("b",{text:"Right side, significance: "}),"how likely that pattern is just chance. Purple and blue (low %) mean the signal is real and reliable; red and orange (high %) mean don't lean on it."]),
        h("p",{},[h("b",{text:"How to use it: "}),"check which phase the MJO forecasts show it heading into (the Observed and model tabs), then look at that phase here for the current season."])])):null,
      h("div",{class:"grid"+(sub==="Phase Composites"?" one":"")},T.filter(p=>(p.tab||"Other")===sub).map(card)));
    else if(top==="Stratosphere")box.append(h("p",{class:"lede",text:"GFS 10 mb height for watching the polar vortex."}),h("div",{class:"grid"},S.map(card)));
    else{const I=TELE_INFO[tsel]||[tsel,""];
      box.append(tabbed(names,tsel,n=>{tsel=n;location.hash=n;draw()}),h("section",{class:"tsec"},[h("h2",{text:`${tsel} · ${I[0]}`}),glossify(h("p",{class:"lede",text:I[1]})),
        tsel==="ENSO"?h("div",{class:"grid"},EN.map(card)):h("div",{class:"grid one"},P.filter(p=>key(p)===tsel).sort((a,b)=>rk(a)-rk(b)).map(card))]))}
  }
  draw();
}
function tele(){const hh=decodeURIComponent(location.hash.slice(1));location.replace("mjo.html#"+(hh||"Teleconnections"))}
const SCHED=[
  ["GFS","Live",[0,6,12,18],[4,0],"Out to day 16 (384 h)"],
  ["GEFS","Planned",[0,6,12,18],[5,0],"31 members, out to day 16"],
  ["ECMWF IFS","Planned",[0,12],[8,0],"Out to day 15; 06z and 18z runs reach day 6"],
  ["ECMWF AIFS","Planned",[0,6,12,18],[7,0],"AI model, out to day 15"],
  ["NOAA AIGFS","Planned",[0,6,12,18],[4,30],"AI model, out to day 16"],
  ["CommunicateWeather One Global","Live",[0,6,12,18],[3,50],"Our own AI model, out to day 16, hour by hour along with the GFS (a trial since January 1, 2027). The first 84 hours are our short-range model"],
  ["CommunicateWeather One Short Range","Live",[0,6,12,18],[2,20],"Our own 2-mile model for the lower 48 states, out to 84 h. First from the HRRR (to 48 h), then updated with the RRFS, REFS, GFS and the Euro AI"],
  ["CMC GDPS","Planned",[0,12],[4,30],"Out to day 10"],
  ["HRRR","Planned",[...Array(24).keys()],[1,0],"Hourly; 00/06/12/18z reach 48 h, others 18 h"],
  ["RRFS","Planned",[0,6,12,18],[2,0],"Replaces NAM (retired Aug 31, 2026). 3 km; maps out to 60 h from the 00/06/12/18z runs"],
  ["NOAA REFS","Planned",[0,6,12,18],[2,30],"14-member 3 km ensemble (replaced the HREF), out to 60 h"],
  ["UKMO Global","Planned",[0,6,12,18],[6,0],"00z and 12z reach day 7; 06z and 18z reach 66 h"],
  ["CMC REPS","Planned",[0,6,12,18],[4,0],"21-member regional ensemble, out to 72 h"],
  ["GFS-Wave","Planned",[0,6,12,18],[4,0],"Ocean waves, out to day 10"]];
function schedule(){
  const z=document.getElementById("sched");if(!z)return;
  const base=new Date();base.setUTCHours(0,0,0,0);
  const loc=(hh,[dh,dm])=>{const d=new Date(base.getTime()+((hh+dh)*60+dm)*60000);return d.toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})};
  const IDS={"CommunicateWeather One Global":"cwxai","CommunicateWeather One Short Range":"cwxhr","GFS":"gfs","GEFS":"gefs","ECMWF IFS":"ifs","ECMWF AIFS":"aifs","NOAA AIGFS":"aigfs","CMC GDPS":"gdps","HRRR":"hrrr","RRFS":"rrfs","NOAA REFS":"refs","UKMO Global":"ukmo","CMC REPS":"reps","GFS-Wave":"gfswave"},byId=new Map(SCHED.map(r=>[IDS[r[0]],r]));
  // every model in the menus, in the menus' order. A model without its own line in SCHED gets its run times from the runs the
  // site has, and its reach from its hours; the site doesn't guess when its maps are ready.
  const MS=((M&&M.models)||[]),row=m=>{const r=byId.get(m.id);if(r)return[m.name,"Live",...r.slice(2)];
    const tags=[m.tag,...(m.prev||[]).map(p=>p.tag)].filter(Boolean),hh=[...new Set(tags.map(t=>+t.slice(8,10)))].sort((a,b)=>a-b),end=Math.max(0,...(m.all||[]));
    return[m.name,"Live",hh,null,(m.ens?"Ensemble, o":"O")+(end>=72?`ut to day ${Math.floor(end/24)}`:`ut to ${end} h`)+(/^hafs/.test(m.id)?"; runs only while a storm is active":"")]};
  const list=MGROUPS.flatMap(G=>MS.filter(m=>mgroup(m)===G.k)).map(row);
  const rows=list.map(([n,st,runs,dl,note])=>{
    const many=runs.length>6,tz=Intl.DateTimeFormat([],{timeZoneName:"short"}).formatToParts(base).find(x=>x.type==="timeZoneName").value;
    return h("tr",{},[h("th",{text:n}),h("td",{},[h("span",{class:"chip "+(st==="Live"?"live":""),text:st})]),
      h("td",{text:many?"Every hour":runs.map(r=>String(r).padStart(2,"0")+"Z").join("  ")}),
      h("td",{text:!dl?"Varies by run":many?"About "+dl[0]+" h after each run":runs.map(r=>loc(r,dl)).join("  ")+" "+tz}),h("td",{class:"nt",text:note})])});
  z.append(h("h2",{text:"Model update schedule"}),h("p",{class:"lede",text:"When each model starts running and when its maps usually show up, in your local time. Times are approximate and depend on when NOAA and ECMWF publish."}),
    h("div",{class:"tw",tabindex:"0"},[h("table",{},[h("thead",{},[h("tr",{},["Model","Status","Runs (UTC)","Maps usually ready","Range"].map(t=>h("th",{text:t})))]),h("tbody",{},rows)])]));
}
// ---- Home: the next 18 hours for your town, hour by hour, from the short-range models (HRRR, else RRFS)
async function next18(ap=savedAp()){
  const box=document.getElementById("next18");if(!box||!M)return;
  const m=(M.models||[]).find(x=>x.id==="hrrr"&&x.hourly)||(M.models||[]).find(x=>x.hourly);if(!m)return;
  const all=m.hourly.flatMap(s=>s.airports.map(a=>({...a,st:s.st}))),a=all.find(x=>x.id===ap);if(!a)return;
  let D;try{D=await fetch(`${m.mbase||"data/meteo/"+m.id}/${a.st}.json?t=${encodeURIComponent(m.v||M.generated||"")}`).then(r=>r.json())}catch(e){}
  // a run that is still coming in has only a few hours: use the newest earlier run that is complete, until this one is
  const whole=X=>X&&X.airports&&X.airports[a.id]&&Date.parse(X.run+"Z")+Math.max(...X.hours)*36e5>=Date.now()+12*36e5&&X.hours.length>=12;
  if(!whole(D)&&m.base)for(const t of (m.mruns||[]).filter(t=>t<(m.tag||"")).slice(0,3)){
    const X=await fetch(`${m.base}/meteo/${m.id}/${t}/${a.st}.json`).then(r=>r.ok?r.json():null).catch(()=>null);if(whole(X)){D=X;break}}
  if(!D)return;
  const A=D.airports[a.id];if(!A)return;const V=A.v,r0=Date.parse(D.run+"Z"),now=Date.now(),tz=A.tz;
  const rows=D.hours.map((f,i)=>({ms:r0+f*3600e3,t:V.t2m&&V.t2m[i],p:V.p1&&V.p1[i],ty:V.ty&&V.ty[i],c:V.tcc&&V.tcc[i],g:V.gust&&V.gust[i]})).filter(r=>r.ms>=now-1800e3&&r.ms<=now+18.5*3600e3&&r.t!=null);
  if(rows.length<4)return;
  const hr=ms=>new Intl.DateTimeFormat("en-US",{timeZone:tz,hour:"numeric"}).format(new Date(ms)).replace(" ","").toLowerCase();
  const kind=r=>r.p>=.005?(["rain","snow","sleet","freezing rain"][r.ty==null?0:r.ty]||"rain"):"";
  const wet=rows.filter(r=>kind(r));let say;
  if(!wet.length){const t0=Math.round(Math.min(...rows.map(r=>r.t))),t1=Math.round(Math.max(...rows.map(r=>r.t)));say=`Dry for the next 18 hours. Temperatures between ${t0}° and ${t1}°.`}
  else{const first=wet[0],last=wet[wet.length-1],k=kind(first),tot=wet.reduce((s,r)=>s+r.p,0),started=first.ms<=now+3600e3;
    const kinds=[...new Set(wet.map(kind))];
    say=`${started?`${k[0].toUpperCase()+k.slice(1)} now`:`${k[0].toUpperCase()+k.slice(1)} starting around ${hr(first.ms)}`}${last.ms<rows[rows.length-1].ms-3600e3?`, ending around ${hr(last.ms+3600e3)}`:", lasting through the next 18 hours"}. About ${tot<.05?"a trace to .05":tot.toFixed(2)} in${kinds.length>1?` (${kinds.join(", then ")})`:""}.`}
  const col=r=>{const k=kind(r);return k==="snow"?"#6c8ff0":k==="sleet"?"#9b6be0":k==="freezing rain"?"#e0407c":k?"#2fa35a":"transparent"};
  {const nowH=rows[0];const bub=rows.filter((r,i)=>i%2===0).slice(0,10).map((r,i)=>{const k=kind(r);
      return h("div",{class:"nl-n18b"+(k?" wet":"")},[h("span",{class:"nl-n18h",text:new Intl.DateTimeFormat("en-US",{timeZone:tz,hour:"numeric"}).format(new Date(r.ms))}),h("b",{text:Math.round(r.t)+"°"}),
        h("small",{style:k?"color:"+col(r):"",text:k?(r.p>=.01?r.p.toFixed(2)+" in":k.replace("freezing rain","ice")):(r.c==null?"":r.c>70?"cloudy":r.c<30?"clear":"some clouds")})])});
    box.replaceChildren(h("div",{class:"n18in nl-n18"},[h("div",{class:"n18top"},[h("h3",{},["Next 18 hours",h("small",{class:"n18src",text:` · ${m.name} model forecast`})])]),
      h("div",{class:"nl-n18row",tabindex:"0",role:"region","aria-label":"Next 18 hours, hour by hour"},bub),h("p",{class:"n18say",text:say})]));box.hidden=false;}}
// ---- One forecast for a town, used by Home, My Forecast and the town pages, so the same town never shows two sets of numbers.
const FC={
  // A model day counts as wet from 0.03 in. Models drizzle: days with less stay dry (July to December 2026 at 114 towns: 27% of days were wet,
  // the models said 33 to 42% when 0.01 in counted).
  WET:.03,
  covEnd:X=>Date.parse(X.run+"Z")+Math.max(...X.hours)*36e5,
  // Every model's numbers for one airport. A run that is still coming in doesn't reach the end of the week yet: its last complete run is used.
  async load(a){const J=u=>fetch(u,within(20)).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}),MS=(M&&M.models)||[],covEnd=FC.covEnd;
    const prevRun=m=>m.nh!=null&&m.all_n&&m.nh<m.all_n?(m.mruns||[]).find(t=>t<(m.tag||"")):null;
    const runBase=(m,t)=>/\d{10}\/?$/.test(m.mbase||"")?m.mbase.replace(/\d{10}\/?$/,t):`${m.base}/meteo/${m.id}/${t}`;
    const file=m=>`${m.mbase||"data/meteo/"+m.id}/${a.st}.json?t=${encodeURIComponent(m.v||"")}`;
    const [dets,hrly]=await Promise.all([
      Promise.all(MS.filter(m=>m.meteo&&m.meteo.length).map(async m=>{
        const cur=await J(file(m)).then(D=>({m,D,A:D.airports[a.id]})).catch(()=>null),pv=prevRun(m);
        if(!pv||(cur&&cur.A&&covEnd(cur.D)>=Date.now()+7*864e5))return cur;
        const old=await J(`${runBase(m,pv)}/${a.st}.json`).then(D=>({m,D,A:D.airports[a.id],older:pv,newer:m.tag})).catch(()=>null);
        return old&&old.A&&(!cur||!cur.A||covEnd(old.D)>covEnd(cur.D))?old:cur})),
      // hour-by-hour short-range models (HRRR, RRFS): CONUS airports only
      // While a new run is still coming in (or is one of the HRRR's 18-hour runs), the newest older run that reaches further fills in behind it.
      Promise.all(MS.filter(m=>m.hourly&&m.hourly.length).map(async m=>{const now=Date.now(),cur=await J(file(m)).then(X=>({m,X,A:X.airports[a.id]})).catch(()=>null),out=[cur];
        if(!cur||covEnd(cur.X)<now+36*36e5){const t=(m.mruns||[]).find(t=>t<(m.tag||"")&&(m.id!=="hrrr"||+t.slice(8)%6===0)),o=t&&await J(`${runBase(m,t)}/${a.st}.json`).then(X=>({m,X,A:X.airports[a.id],older:t})).catch(()=>null);
          if(o&&(!cur||covEnd(o.X)>covEnd(cur.X)))out.push(o)}
        return out})).then(L=>L.flat())]);
    return{dets:dets.filter(x=>x&&x.A),hrly:hrly.filter(x=>x&&x.A)}},
  pct:(a,q)=>{const s=a.filter(x=>x!=null&&isFinite(x)).sort((x,y)=>x-y);if(!s.length)return null;const i=(s.length-1)*q,lo=Math.floor(i);return s[lo]+(s[Math.min(lo+1,s.length-1)]-s[lo])*(i-lo)},
  med:a=>FC.pct(a,.5),
  dayKey:(ms,tz)=>new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(ms)),
  hourOf:(ms,tz)=>+new Intl.DateTimeFormat("en-US",{timeZone:tz,hour:"numeric",hourCycle:"h23"}).format(new Date(ms)),
  // Hour by hour: the newest hourly model that covers the hour (HRRR, then RRFS); after those run out, the middle of the global models.
  hours(dets,hrly){
    const series=(m,X,A)=>{const r0=Date.parse(X.run+"Z");return{name:m.name,init:X.run.slice(11,13)+"Z",r0,hrs:X.hours.map(f=>r0+f*36e5),v:A.v,step:X.hours.length>1?Math.min(...X.hours.slice(1).map((f,i)=>f-X.hours[i])):6}};
    const fine=hrly.slice().sort((x,y)=>(x.m.id==="hrrr"?0:1)-(y.m.id==="hrrr"?0:1)||Date.parse(y.X.run)-Date.parse(x.X.run)).map(d=>series(d.m,d.X,d.A)),glob=dets.map(d=>series(d.m,d.D,d.A));
    // a value at time t: exact hour, or straight-line between the two nearest hours of that model (no more than 6 h apart)
    const at=(s,k,t)=>{const a=s.v[k];if(!a)return null;const i=s.hrs.findIndex(x=>x>=t);if(i<0)return null;if(s.hrs[i]===t)return a[i];if(i===0)return null;
      const t0=s.hrs[i-1],t1=s.hrs[i];if(t1-t0>6*36e5||a[i-1]==null||a[i]==null)return null;return a[i-1]+(a[i]-a[i-1])*(t-t0)/(t1-t0)};
    const src=t=>fine.find(s=>at(s,"t2m",t)!=null)||null;
    return{fine,glob,at,src,val:(k,t)=>{const s=src(t);return s?at(s,k,t):FC.med(glob.map(g=>at(g,k,t)))}}},
  // The warmest and coldest of each 6 hours. Most models have a temperature only every 6 hours, which misses the afternoon peak by 2 to 7 degrees;
  // the GFS has the true ones, so its own peak is moved by how far apart the two models are at both ends (the same way as scripts/proof.py).
  ends(d,gf){const V=d.A.v,H=d.D.hours,mx=V.tmax||[],mn=V.tmin||[],none={mx,mn};if(!V.t2m||!gf||gf.A===d.A||mx.some(x=>x!=null))return none;
    const G=gf.A.v;if(!G.tmax||!G.tmin||!G.t2m)return none;const off=(Date.parse(d.D.run+"Z")-Date.parse(gf.D.run+"Z"))/36e5,at=new Map(gf.D.hours.map((f,i)=>[f-off,i]));
    const fill=(k,worst)=>H.map((f,i)=>{const g=at.get(f),p=at.get(f-6),j=i-1;if(g==null||p==null||H[j]!==f-6||[G[k][g],G.t2m[g],G.t2m[p],V.t2m[i],V.t2m[j]].some(x=>x==null))return null;
      return worst(G[k][g]+(V.t2m[i]-G.t2m[g]+V.t2m[j]-G.t2m[p])/2,V.t2m[i],V.t2m[j])});
    return{mx:fill("tmax",Math.max),mn:fill("tmin",Math.min)}},
  // The next 8 local days. det: each model's own numbers for the day; hi/lo: the day's high and the low of the night after it,
  // from the hourly models where they cover the whole afternoon (or night), because 6-hour values miss the peak.
  days(dets,hrly,tz){
    const now=Date.now(),{dayKey,covEnd,med}=FC,lab=(ms,o)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,...o}).format(new Date(ms)),days=[];
    for(let k=0;k<8;k++){const ms=now+k*864e5,full=lab(ms,{weekday:"long",month:"short",day:"numeric"});days.push({key:dayKey(ms,tz),ms,i:k,label:k===0?"Today":k===1?"Tomorrow":full.split(",")[0],full,det:[],eq:[],es:[],et:[]})}
    const D=Object.fromEntries(days.map(d=>[d.key,d])),blank=()=>({hi:[],lo:[],q:0,s:0,z:0,c:[],w:[],n:0});
    const gf=dets.find(d=>d.m.id==="gfs");
    dets.forEach(({m,D:X,A})=>{const V=A.v,E=FC.ends({D:X,A},gf),r0=Date.parse(X.run+"Z"),per={},endK=dayKey(covEnd(X),tz);
      X.hours.forEach((f,i)=>{const ms=r0+f*3600e3;if(ms<=now)return;                 // only what is still ahead: today's card starts now, not at the model run
        const kt=dayKey(ms,tz),kp=dayKey(ms-3*3600e3,tz),o=per[kt]||(per[kt]=blank()),p=per[kp]||(per[kp]=blank());
        const whole=dayKey(ms-6*3600e3+1,tz)===kt&&ms-6*3600e3>=now;                    // 6 h max/min only when the whole window is in this day and still ahead
        if(V.t2m&&V.t2m[i]!=null){const hr=FC.hourOf(ms,tz),t=V.t2m[i],mx=E.mx[i],mn=E.mn[i];
          o.hi.push(hr>=11&&whole&&mx!=null?Math.max(mx,t):t);
          // the low belongs to the night that follows the day: 6 pm to 9 am next morning. A window that ends by noon holds the sunrise low out west;
          // if it is coldest at its end, that is the next day cooling off, not last night's low
          const late=hr>9&&hr<=12&&mn!=null&&mn<t-1;
          if(hr>=18||hr<=9||late){const nk=hr<=12?dayKey(ms-13*36e5,tz):kt,n=per[nk]||(per[nk]=blank());n.lo.push(hr<=12&&mn!=null?Math.min(mn,t):t)}}
        if(V.tcc&&V.tcc[i]!=null)o.c.push(V.tcc[i]);
        if(V.wind&&V.wind[i]!=null)o.w.push(V.wind[i]);
        if(f>0&&V.apcp&&V.apcp[i]!=null){const g=i>0?(f-X.hours[i-1])/6:1;p.q+=V.apcp[i]*g;p.n++;if(V.sn6&&V.sn6[i]!=null)p.s+=V.sn6[i]*g}
        if(f>0&&V.zr&&V.zr[i]!=null&&i>0&&V.zr[i-1]!=null)p.z+=Math.max(0,V.zr[i]-V.zr[i-1])});
      Object.entries(per).forEach(([k,o])=>{if(D[k]&&o.hi.length>=2)D[k].det.push({m:m.name,hi:Math.max(...o.hi),lo:o.lo.length?Math.min(...o.lo):null,q:o.q,s:V.sn6?o.s:null,z:o.z,c:o.c.length?o.c.reduce((x,y)=>x+y,0)/o.c.length:null,w:o.w.length?Math.max(...o.w):null,full:o.n>=3&&endK>k})})});
    // hourly highs and lows: only when every hour that matters is there
    const H=FC.hours(dets,hrly),hi={},lo={};
    if(H.fine.length)for(let t=Math.ceil(now/36e5)*36e5,n=0;n<72;n++,t+=36e5){const s=H.src(t),v=s?H.at(s,"t2m",t):null,hr=FC.hourOf(t,tz),k=dayKey(t,tz);
      const a=hi[k]||(hi[k]={v:[],ok:true});if(v!=null)a.v.push(v);else if(hr<=18)a.ok=false;
      if(hr>=18||hr<=9){const b=lo[hr<=9?dayKey(t-12*36e5,tz):k]||(lo[hr<=9?dayKey(t-12*36e5,tz):k]={v:[],ok:true,end:false});if(v!=null)b.v.push(v);else b.ok=false;if(hr===9)b.end=true}}
    days.forEach(d=>{d.use=d.det.filter(z=>z.full||d.i===0);if(!d.use.length)return;const a=hi[d.key],b=lo[d.key];
      d.hi=a&&a.ok&&a.v.length?Math.max(...a.v):med(d.use.map(z=>z.hi));d.lo=b&&b.ok&&b.end&&b.v.length?Math.min(...b.v):med(d.use.map(z=>z.lo).filter(v=>v!=null));
      d.q=med(d.use.map(z=>z.q));d.any=d.use.filter(z=>z.q>=FC.WET).length/d.use.length;const sv=d.use.filter(z=>z.s!=null);d.sn=sv.length?med(sv.map(z=>z.s)):null});
    return days},
  // Home: the same snow number as My Forecast's day cards (the middle of all the ensemble runs), fetched only when snow is in the week
  async ensSnow(a,days,tz){if(!days.some(d=>(d.sn||0)>=.5)||a.lat==null)return;const now=Date.now(),D=Object.fromEntries(days.map(d=>[d.key,d])),J=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
    await Promise.all(((M&&M.models)||[]).filter(m=>m.ensmeteo&&m.base).map(async m=>{try{const E=m.ensmeteo,u=p=>`${m.base}/ens/${m.id}/${E.tag}/${p}?v=${encodeURIComponent(m.v||E.tag)}`,X=await J(u("index.json"));let best=null,bd=1e9,bst=null;
      X.states.forEach(s=>s.airports.forEach(e=>{const d=(e.lat-a.lat)**2+((e.lon-a.lon)*Math.cos(a.lat*Math.PI/180))**2;if(d<bd){bd=d;best=e;bst=s.st}}));if(!best||bd>1.2)return;
      const S=await J(u(bst+"/snow.json")),g=E.tag,r0=Date.UTC(+g.slice(0,4),+g.slice(4,6)-1,+g.slice(6,8),+g.slice(8,10));
      const out={};(S.ap[best.id]||[]).forEach((row,mi)=>row.forEach((v,i)=>{const t=r0+S.hours[i]*36e5;if(!S.hours[i]||v==null||t<=now)return;const k=FC.dayKey(t-3*36e5,tz);if(D[k])(out[k]=out[k]||{})[mi]=((out[k]||{})[mi]||0)+v/S.scale}));
      Object.entries(out).forEach(([k,o])=>D[k].es.push(...Object.values(o)))}catch(e){}}));
    days.forEach(d=>{if(d.es.length>=20)d.snE=FC.med(d.es)})},
  // The week in a sentence or two, from those same daily numbers
  sentence(days,tz){
    // the same seven days as the day cards: in the evening today has no high any more, so the week starts tomorrow. any: the card's own chance where there is one
    const L=days.filter(d=>d.hi!=null).slice(0,7).map(d=>({k:d.key,i:d.i,hi:d.hi,q:d.q||0,s:(d.snE??d.sn)||0,any:(d.view?d.view.chance:d.any)||0,ms:d.ms}));if(L.length<4)return"";
    const HOL={"12-24":"Christmas Eve","12-25":"Christmas Day","12-31":"New Year's Eve","01-01":"New Year's Day","07-04":"the Fourth of July"},thanks=k=>/-11-2[2-8]$/.test(k)&&new Date(k+"T12:00Z").getUTCDay()===4?"Thanksgiving":"";
    const name=d=>HOL[d.k.slice(5)]||thanks(d.k)||(d.i===0?"today":d.i===1?"tomorrow":new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"long"}).format(new Date(d.ms)));
    const cap=t=>t[0].toUpperCase()+t.slice(1),range=v=>{const a=Math.round(Math.min(...v)),b=Math.round(Math.max(...v));return b-a<3?`near ${b}°`:`from ${a}° to ${b}°`};
    const bits=[],inSpan=new Set(),wet=L.findIndex(d=>d.q>=.25||d.s>=1);
    if(wet>=0){let j=wet;while(j+1<L.length&&(L[j+1].q>=.1||L[j+1].s>=.5))j++;const span=L.slice(wet,j+1);span.forEach(d=>inSpan.add(d.k));const q=span.reduce((x,d)=>x+d.q,0),sn=span.reduce((x,d)=>x+d.s,0);
      const kind=sn>=1&&sn>=q*5?"Snow":sn>=1?"Rain and snow":"Rain";
      bits.push(`${kind} ${name(L[wet])}${j>wet?` into ${name(L[j])}`:""}: about ${kind==="Snow"?Math.round(sn)+" in of snow":q.toFixed(2)+" in"}${kind==="Rain and snow"?` (${Math.round(sn)} in of snow possible)`:""}, with highs ${range(span.map(d=>d.hi))}.`)}
    else{const bit=L.filter(d=>d.q>=.03||d.s>=.3||d.any>=.3);      // no big day, but don't call a week with a wet day "dry"
      if(bit.length){const d=bit.reduce((x,y)=>y.any-x.any>.05||(y.any>=x.any-.05&&y.q>x.q)?y:x);inSpan.add(d.k);bits.push(`${d.any>=.5?"Only light amounts this week.":"Mostly dry this week."} The best chance of ${d.hi<=34||d.s>=.5?"light snow":"light rain"} is ${name(d)}. Highs ${range(L.map(d=>d.hi))}.`)}
      else bits.push(`${L.some(d=>d.any>0)?"Mostly dry":"Dry"} for the week ahead, with highs ${range(L.map(d=>d.hi))}.`)}
    const hol=L.find(d=>HOL[d.k.slice(5)]&&!inSpan.has(d.k)),hot=L.reduce((x,d)=>d.hi>x.hi?d:x),cold=L.reduce((x,d)=>d.hi<x.hi?d:x);
    if(hol)bits.push(`${cap(name(hol))}: ${hol.hi<hot.hi-6?"cooler, ":hol.hi>cold.hi+6?"milder, ":""}around ${Math.round(hol.hi)}°${hol.q>=.1?" with some rain or snow":""}.`);
    else if(hot.hi-cold.hi>=12)bits.push(`${cap(name(hot))} is the warmest day at ${Math.round(hot.hi)}°; ${name(cold)} the coolest at ${Math.round(cold.hi)}°.`);
    return bits.join(" ")}};
// ---- Home: one line for your town (now, high and low, alerts, the week in a sentence). Everything else is on My Forecast.
const dayIcon=d=>{const s=(d.snE??d.sn)||0,q=d.q||0,c=FC.med(d.use.map(z=>z.c)),wet=q>=.03||s>=.5;
  return s>=.5?"❄️":wet?(d.hi<=34?"🌨️":"🌧️"):(d.any||0)>=.3?"🌦️":c==null||c<=35?"☀️":c<=70?"⛅":"☁️"};
async function homeTown(){
  const box=document.getElementById("yourwx"),a=myTown();if(!box)return;if(!a){askTown();return}
  const url="forecast.html"+(a.id?"#ap="+a.id:""),now=h("span",{class:"hs-now"},[h("b",{text:"–"}),h("span",{},[h("strong",{text:"Loading…"}),h("small")])]),al=h("a",{class:"hs-al",href:url,hidden:true}),say=h("span",{class:"hs-say"});
  box.replaceChildren(h("a",{class:"hs-town",href:url+(a.id?"&change":"#change"),title:"Change town"},[nlSvg("pin",16),a.n]),now,al,say,h("a",{class:"hs-go",href:url,text:"Full forecast"}));
  nwsObs(a).then(o=>{if(!o||o.temperature.value==null)throw 0;now.firstChild.textContent=Math.round(o.temperature.value*9/5+32)+"°";now.querySelector("strong").textContent=o.textDescription||"Right now"})
    .catch(()=>{now.querySelector("strong").textContent="No current reading"});
  if(a.lat!=null)nwsAlerts(a.lat,a.lon,a).then(L=>{al.classList.toggle("on",!!L.length);al.textContent=L.length?L[0].event+(L.length>1?` + ${L.length-1} more`:""):"No alerts"}).catch(()=>{al.textContent="Alerts not available right now"}).finally(()=>al.hidden=false);
  if(a.none)return;
  const{dets,hrly}=await FC.load(a);if(!dets.length)return;const tz=dets[0].A.tz,days=FC.days(dets,hrly,tz);await FC.ensSnow(a,days,tz).catch(()=>{});
  const L=days.filter(d=>d.hi!=null),t=L[FC.hourOf(Date.now(),tz)>=17&&L[1]?1:0];
  if(t)now.querySelector("small").textContent=`${t.i===0?"Today":"Tomorrow"}: high ${Math.round(t.hi)}°${t.lo==null?"":`, low ${Math.round(t.lo)}°`}`;
  say.textContent=FC.sentence(days,tz).replace(/ (Highs|[A-Z][a-z' ]+ is the warmest day) .*$/,"");
  document.getElementById("htDays")?.replaceChildren(h("span",{class:"ht-d"},L.slice(0,4).map(d=>h("span",{},[d.i===0?"Today":new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short"}).format(new Date(d.ms)),h("i",{"aria-hidden":"true",text:dayIcon(d)}),h("b",{text:Math.round(d.hi)+"°"})]))))}
// Home's Radar tile: the newest US radar scan (the same file the Radar page draws, one small picture), on the state map from us.json
async function homeRadar(){
  const box=document.getElementById("htRadar");if(!box)return;const B="https://maps.communicatewx.com/radar/";
  const[X,U]=await Promise.all([fetch(B+"index.json?t="+Math.floor(Date.now()/6e4)).then(r=>r.json()),fetch("us.json").then(r=>r.json())]),L=X.s[X.s.length-1];if(!L||Date.now()/1e3-L[0]>1800)return;
  const r=await fetch(`${B}${L[1]}.pk`,{headers:{Range:`bytes=${L[2][0]}-${L[2][0]+L[2][1]-1}`}});if(!r.ok)return;let b=await r.arrayBuffer();if(r.status===200)b=b.slice(L[2][0],L[2][0]+L[2][1]);
  const im=await createImageBitmap(new Blob([b],{type:"image/webp"})),g=h("canvas",{width:im.width,height:im.height}).getContext("2d",{willReadFrequently:true});g.drawImage(im,0,0);
  const P=g.getImageData(0,0,im.width,im.height).data,iw=im.width,main=im.height/1.25,W=720,H=Math.round(W*U.h/U.w),cv=h("canvas",{width:W,height:H,role:"img","aria-label":"US radar right now"}),c=cv.getContext("2d"),out=c.createImageData(W,H),k=U.w/W;
  const RAIN=[[12,[60,205,72]],[22,[10,168,44]],[30,[0,124,34]],[38,[255,232,30]],[44,[255,176,0]],[50,[244,40,20]],[62,[232,0,160]]],SNOW=[[8,[140,206,255]],[17,[40,150,250]],[25,[20,98,226]],[32,[34,56,186]],[40,[70,30,150]]];
  const n=Math.PI/180,A=(Math.sin(29.5*n)+Math.sin(45.5*n))/2,C=Math.cos(29.5*n)**2+2*A*Math.sin(29.5*n),R0=Math.sqrt(C-2*A*Math.sin(37.5*n))/A;      // us.json's projection, run backwards for each point
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){const px=(x*k-U.x)/U.k,py=R0+(y*k-U.y)/U.k,R=Math.hypot(px,py),la=Math.asin((C-(R*A)**2)/(2*A))/n,lo=Math.atan2(px,py)/A/n-96;
    const u=Math.round((lo+130)*25+24),v=Math.round((55-la)*25+24);if(u<0||v<0||u>=iw||v>=main)continue;const d=P[(v*iw+u)*4]/3.5-10;if(d<8)continue;
    const T=P[((Math.floor(v/4)+main)*iw+Math.floor(u/4))*4]>127?SNOW:RAIN;let q=null;for(const e of T)if(d>=e[0])q=e[1];if(q)out.data.set([...q,255],(y*W+x)*4)}
  const layer=h("canvas",{width:W,height:H});layer.getContext("2d").putImageData(out,0,0);
  const S=Object.values(U.st).map(e=>new Path2D(e[0]));c.scale(1/k,1/k);c.fillStyle="#13294a";S.forEach(p=>c.fill(p));c.setTransform(1,0,0,1,0,0);c.drawImage(layer,0,0);c.scale(1/k,1/k);c.strokeStyle="rgba(255,255,255,.42)";c.lineWidth=1;S.forEach(p=>c.stroke(p));
  box.replaceChildren(cv,h("em",{text:new Date(L[0]*1e3).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}))}
// ---- My Forecast, Models tab: what changed for your town since the previous ensemble run (written from the numbers, every run)
async function whatChanged(ap=savedAp()){
  const box=document.getElementById("changed");if(!box||!M)return;
  const ens=(M.models||[]).filter(m=>m.ensmeteo&&(m.ensmeteo.runs||[]).length>=2&&m.base);if(!ens.length)return;
  const pts=(M.models||[]).flatMap(m=>(m.meteo||m.hourly||[]).flatMap(s=>s.airports||[]));const me=pts.find(x=>x.id===ap);if(!me||me.lat==null)return;
  const J=u=>fetch(u).then(r=>{if(!r.ok)throw 0;return r.json()});const lines=[];
  for(const m of ens.slice(0,3)){const E=m.ensmeteo,[t1,t0]=E.runs;try{
    const X=await J(`${m.base}/ens/${m.id}/${t1}/index.json`);let best=null,bd=1e9,bst=null;
    X.states.forEach(s=>s.airports.forEach(e=>{const d=(e.lat-me.lat)**2+((e.lon-me.lon)*Math.cos(me.lat*Math.PI/180))**2;if(d<bd){bd=d;best=e;bst=s.st}}));if(!best||bd>1.2)continue;
    const [C,P]=await Promise.all([J(`${m.base}/ens/${m.id}/${t1}/${bst}/mean.json`),J(`${m.base}/ens/${m.id}/${t0}/${bst}/mean.json`)]);
    const r0=t=>Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10)),a=Date.now(),b=Math.min(a+7*864e5,r0(t1)+Math.max(...C.hours)*3600e3),nd=Math.round((b-a)/864e5);if(nd<1)continue;
    const agg=(X,t,v,avg)=>{const A=X.ap[best.id]&&X.ap[best.id][v];if(!A)return null;let s=0,n=0;X.hours.forEach((f,i)=>{const ms=r0(t)+f*3600e3;if(ms>a&&ms<=b&&A[i]!=null){s+=A[i];n++}});return n?(avg?s/n:s):null};
    const dq=(agg(C,t1,"apcp")??0)-(agg(P,t0,"apcp")??0),ds=(agg(C,t1,"snow")??0)-(agg(P,t0,"snow")??0),tc=agg(C,t1,"t2m",1),tp=agg(P,t0,"t2m",1),dt_=tc!=null&&tp!=null?tc-tp:0;
    const bits=[];if(Math.abs(dq)>=.1)bits.push(`${dq>0?"wetter":"drier"} (${dq>0?"+":"−"}${Math.abs(dq).toFixed(2)} in)`);if(Math.abs(ds)>=.5)bits.push(`${ds>0?"snowier":"less snowy"} (${ds>0?"+":"−"}${Math.abs(ds).toFixed(1)} in)`);if(Math.abs(dt_)>=1.5)bits.push(`${Math.abs(dt_).toFixed(0)}° ${dt_>0?"warmer":"colder"} on average`);
    const fr=t=>t.slice(8,10)+"z";lines.push(`${m.name} (${fr(t0)} → ${fr(t1)} run): `+(bits.length?`the next ${nd} days turned `+bits.join(", ")+".":`little change for the next ${nd} days.`))}catch(e){}}
  if(!lines.length)return;
  {const ic=h("span",{class:"nl-chi"});ic.innerHTML='<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 0 0-14.5-4.5L4 8M4 4v4h4M4 13a8 8 0 0 0 14.5 4.5L20 16M20 20v-4h-4"/></svg>';
    box.replaceChildren(h("div",{class:"nl-chg"},[ic,h("div",{},[h("b",{text:"What changed since the last run"}),...lines.map(t=>h("span",{text:t}))])]));box.hidden=false;}}
// ---- Your town: the saved airport (My Forecast / Meteograms), a saved town with no model point nearby (none:true), or null when nobody has picked one
function myTown(){const id=savedAp(),A=M&&M.ap?Object.entries(M.ap).flatMap(([st,s])=>s.airports.map(a=>({...a,st}))):[],a=id&&A.find(a=>a.id===id);
  if(a)return withPlace(a);const p=noPlace();return p?{id:"",n:`${p.n}, ${p.st}`,st:p.st,lat:p.lat,lon:p.lon,place:p,none:true}:null}
// ---- National Weather Service: active alerts for a point, and the latest observation at (or near) an airport
const NWS="https://api.weather.gov",nwsJ=u=>fetch(NWS+u,{headers:{Accept:"application/geo+json"},signal:AbortSignal.timeout?AbortSignal.timeout(8000):undefined}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
// weather.gov refuses some browsers outright (Akamai "Access Denied"), so the Iowa Environmental Mesonet (IEM), which
// copies the same NWS observations and alerts, is tried first and weather.gov is the backup.
const IEMB="https://iem.weather.im",iemJ=u=>fetch(IEMB+u,{signal:AbortSignal.timeout?AbortSignal.timeout(10000):undefined}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
const iemId=id=>/^K[A-Z0-9]{3}$/.test(id)?id.slice(1):id;
const _iemNet={};
async function iemStation(a){   // the airport's IEM station: its latest reading, network, NWS office and zone
  const c=await iemJ(`/api/1/currents.json?station=${iemId(a.id)}`);
  const rows=(c.data||[]).filter(r=>/_ASOS|AWOS/.test(r.network||"")).sort((x,y)=>Date.parse(y.utc_valid)-Date.parse(x.utc_valid));
  const r=rows.find(r=>r.tmpf!=null)||rows[0];if(!r)throw 0;
  if(!_iemNet[r.network])_iemNet[r.network]=iemJ(`/geojson/network/${r.network}.geojson`).catch(()=>null);
  const net=await _iemNet[r.network],f=net&&(net.features||[]).find(x=>(x.properties.sid||x.id)===r.station);
  return{cur:r,meta:f?f.properties:{}}}
const _iemSt={},iemSt=a=>_iemSt[a.id]||(_iemSt[a.id]=iemStation(a).catch(e=>{delete _iemSt[a.id];throw e}));
function iemWx(r){   // plain words for the sky and weather in an IEM reading
  const w=(r.wxcodes||[]).join(" ");
  const k=[[/TS/,"Thunderstorm"],[/FZRA|FZDZ/,"Freezing rain"],[/PL/,"Sleet"],[/SN|SG/,"Snow"],[/RA|DZ|SH/,"Rain"],[/FG/,"Fog"],[/BR|HZ/,"Mist"]].find(([re])=>re.test(w));
  const lvl=/(^|\s)-/.test(w)?"Light ":/\+/.test(w)?"Heavy ":"";
  if(k)return(k[1]==="Mist"||k[1]==="Fog"?"":lvl)+(lvl?k[1].toLowerCase():k[1]);
  const cov=["skyc1","skyc2","skyc3","skyc4"].map(x=>r[x]).filter(Boolean),top=["OVC","BKN","SCT","FEW","CLR","SKC"].find(x=>cov.includes(x));
  return{OVC:"Cloudy",BKN:"Mostly cloudy",SCT:"Partly cloudy",FEW:"Mostly clear",CLR:"Clear",SKC:"Clear"}[top]||""}
async function iemObs(a){const{cur:r}=await iemSt(a);if(r.tmpf==null)throw 0;
  const C=f=>f==null?null:(f-32)*5/9,K=kt=>kt==null?null:kt*1.852;
  const feel=r.feel!=null&&Math.abs(r.feel-r.tmpf)>=1?C(r.feel):null;
  return{timestamp:r.utc_valid,station:a.id,textDescription:iemWx(r),temperature:{value:C(r.tmpf)},dewpoint:{value:C(r.dwpf)},relativeHumidity:{value:r.relh},
    windSpeed:{value:K(r.sknt)},windGust:{value:K(r.gust)},windDirection:{value:r.drct},windChill:{value:feel!=null&&r.feel<r.tmpf?feel:null},heatIndex:{value:feel!=null&&r.feel>r.tmpf?feel:null},
    visibility:{value:r.vsby==null?null:r.vsby*1609.34},seaLevelPressure:{value:r.mslp!=null?r.mslp*100:r.alti!=null?r.alti*3386.39:null}}}
// NWS text products (warnings, discussions) through IEM: the raw text, minus the coded header lines
const iemText=pid=>fetch(`${IEMB}/api/1/nwstext/${pid}`).then(r=>{if(!r.ok)throw 0;return r.text()});
function cleanProduct(t){return t.replace(/\r/g,"").split("\n").filter(l=>!/^\/[OEXTKC]\.|^\/[A-Z0-9]{5}\.|^[A-Z]{2}[CZ]\d{3}.*-\s*$|^\d{3}\s*$|^[A-Z]{4}\d{2} [A-Z]{4} \d{6}|^[A-Z]{3}[A-Z0-9]{3}\s*$/.test(l.trim())).join("\n").replace(/\$\$[\s\S]*$/,"").replace(/\n{3,}/g,"\n\n").trim()}
const ALERT_RANK=e=>/Warning/.test(e)?3:/Watch/.test(e)?2:/Advisory/.test(e)?1:0;
// The local NWS office's Area Forecast Discussion: the forecasters' own reasoning behind the forecast
async function nwsAFD(lat,lon,a){
  if(a)try{const{meta}=await iemSt(a);const cwa=meta.wfo;if(cwa){const L=await iemJ(`/api/1/nws/afos/list.json?pil=AFD${cwa}`),it=(L.data||[]).sort((x,y)=>Date.parse(y.entered)-Date.parse(x.entered))[0];
    if(it){const t=await iemText(it.product_id);return{cwa,office:{},time:it.entered,text:t}}}}catch(e){}
  const pt=await nwsJ(`/points/${lat.toFixed(4)},${lon.toFixed(4)}`),cwa=pt.properties.cwa;
  const L=await nwsJ(`/products/types/AFD/locations/${cwa}`),id=((L["@graph"]||[])[0]||{}).id;if(!id)throw 0;const P=await nwsJ(`/products/${id}`);
  return{cwa,office:(pt.properties.relativeLocation&&pt.properties.relativeLocation.properties)||{},time:P.issuanceTime,text:P.productText||""}}
function afdBox(apo){const body=h("div",{class:"afd-body"},[h("p",{class:"al-none loadmsg",text:"Loading…"})]),sum=h("summary",{},[h("b",{text:"Forecaster discussion"}),h("span",{class:"afd-from",text:" from your local National Weather Service office"})]);
  const box=h("details",{class:"afd"},[sum,body]);let done=false;
  box.addEventListener("toggle",()=>{if(!box.open||done)return;done=true;nwsAFD(apo.lat,apo.lon,apo).then(d=>{
    // drop the header lines and the $$ / && separators; keep the sections (KEY MESSAGES, SHORT TERM, ...) as paragraphs
    const t=d.text.replace(/\r/g,"").split("\n").slice(0).join("\n"),start=t.search(/^\.[A-Z]/m),secs=(start>=0?t.slice(start):t).replace(/\$\$[\s\S]*$/,"").split(/\n&&\n/);
    body.replaceChildren(h("p",{class:"afd-meta",text:`NWS ${d.cwa} · issued ${alTime(d.time,apo.tz)}`}),
      ...secs.map(x=>x.trim()).filter(Boolean).map(x=>{const m=x.match(/^\.([^.]+?)\.{2,}\s*([\s\S]*)$/);return h("section",{},[m?h("h4",{text:m[1].trim().replace(/\/.*$/,"")}):null,h("p",{text:(m?m[2]:x).replace(/\n(?![\n\-*•])/g," ").replace(/\n\n+/g,"\n\n")})])}),
      h("a",{href:`https://forecast.weather.gov/product.php?site=${d.cwa}&issuedby=${d.cwa}&product=AFD`,target:"_blank",rel:"noopener",text:"Read it on weather.gov →"}))})
    .catch(()=>{done=false;body.replaceChildren(h("p",{class:"al-none",text:"Couldn't reach the National Weather Service. Close and open this again in a minute."}))})});
  return box}
async function iemAlerts(a){   // active watches/warnings/advisories for the airport's county and forecast zone
  const{meta}=await iemSt(a),ugc=new Set([meta.ugc_zone,meta.ugc_county].filter(Boolean));if(!ugc.size)throw 0;
  const [cz,st]=await Promise.all([iemJ("/api/1/vtec/county_zone.json"),iemJ("/api/1/vtec/events_status.json").catch(()=>({data:[]}))]);
  if(!Array.isArray(cz.data))throw 0;      // an odd answer must not read as "no alerts"
  const now=Date.now(),seen=new Set();
  const act=cz.data.filter(e=>ugc.has(e.ugc)&&Date.parse(e.utc_expire)>now).filter(e=>{const k=e.wfo+e.ph_sig+e.eventid;if(seen.has(k))return false;seen.add(k);return true});
  return Promise.all(act.map(async e=>{const s=(st.data||[]).find(x=>x.wfo===e.wfo&&x.eventid===e.eventid&&x.phenomena===e.phenomena&&x.significance===e.significance);
    let text="";if(s&&s.last_product_id)try{text=cleanProduct(await iemText(s.last_product_id))}catch(_){}
    return{event:e.event_label||e.ph_sig,ends:e.utc_expire,headline:"",description:text,senderName:e.wfo,key:[e.wfo,e.ph_sig,+e.eventid].join(".")}}))
    .then(L=>L.sort((x,y)=>ALERT_RANK(y.event)-ALERT_RANK(x.event)))}
async function nwsAlerts(lat,lon,a){if(a&&!a.place)try{return await iemAlerts(a)}catch(e){}
  if(a&&a.place)try{return await nwsPointAlerts(lat,lon)}catch(e){return iemAlerts(a)}
  return nwsPointAlerts(lat,lon)}
async function nwsPointAlerts(lat,lon){
  const j=await nwsJ(`/alerts/active?status=actual&point=${lat.toFixed(4)},${lon.toFixed(4)}`);
  // the Weather Service keeps an alert on its list for a while after it is cancelled (CAN) or replaced by another one (UPG)
  return (j.features||[]).filter(f=>!/^\/O\.(CAN|UPG)\./.test(((f.properties.parameters||{}).VTEC||[])[0])).map(f=>{const p=f.properties,m=/\/O\.\w+\.(\w{4})\.(\w\w)\.(\w)\.(\d{4})\./.exec(((p.parameters||{}).VTEC||[])[0]||"");
    return m?{...p,key:[m[1].slice(1),m[2]+"."+m[3],+m[4]].join(".")}:p})
    // an alert with no tracking number (avalanche warnings) is sent again for each update: keep the newest, which comes first
    .filter((a,i,L)=>a.key||L.findIndex(b=>!b.key&&b.event===a.event&&b.senderName===a.senderName&&(b.ends||b.expires)===(a.ends||a.expires))===i)
    .sort((a,b)=>ALERT_RANK(b.event)-ALERT_RANK(a.event))}
// ---- "Notify me": a notification on this device when the National Weather Service issues an alert for your town.
// It runs in the browser: while any CommunicateWeather page is open (or the home screen app is running) the alerts are checked
// every few minutes, and anything new pops up as a system notification. There is no server that could push to a closed
// phone, so the box says so plainly and points people to their phone's own emergency alerts for warnings.
const ALM={get(){try{return JSON.parse(localStorage.getItem("cwx.alertme")||"null")||{}}catch(e){return{}}},
  set(v){try{localStorage.setItem("cwx.alertme",JSON.stringify(v))}catch(e){}
    // a copy the offline helper (sw.js) can read: it cannot see localStorage
    try{if(window.caches)caches.open("cwx-set").then(c=>c.put("alertme.json",new Response(JSON.stringify(v),{headers:{"content-type":"application/json"}}))).catch(()=>{})}catch(e){}}};
const ALM_LV=[[3,"Warnings only"],[2,"Warnings and watches"],[1,"Everything, advisories too"]];
const almKey=a=>a.key||((a.event||"")+"|"+(a.ends||a.expires||""));
const almOK=()=>"Notification"in window&&Notification.permission==="granted";
async function almNotify(title,body,tag,url){try{const o={body,tag,icon:"icon-192.png",badge:"icon-192.png",data:{url}};
    const reg=navigator.serviceWorker?await Promise.race([navigator.serviceWorker.getRegistration(),new Promise(r=>setTimeout(r,1500))]):null;
    if(reg&&reg.showNotification)await reg.showNotification(title,o);else{const n=new Notification(title,o);n.onclick=()=>{window.focus();location.href=url}}}catch(e){}}
async function almCheck(first){const s=ALM.get();if(!s.on||!s.ap||!almOK())return null;
  const now=Date.now();if(!first){try{if(now-(+localStorage.getItem("cwx.alertme.t")||0)<150e3)return null;localStorage.setItem("cwx.alertme.t",String(now))}catch(e){}}   // several tabs open: one check, not one each
  let L;try{L=await nwsAlerts(s.ap.lat,s.ap.lon,s.ap)}catch(e){return null}
  const seen=s.seen||{},lv=+s.lvl||2,fresh=[];
  for(const a of L){if(ALERT_RANK(a.event)<lv)continue;const k=almKey(a);if(!seen[k])fresh.push(a);seen[k]=Date.parse(a.ends||a.expires)||now+864e5}
  for(const k in seen)if(seen[k]<now-36e5)delete seen[k];
  const z=ALM.get();if(!z.on)return L;z.seen=seen;ALM.set(z);
  if(!first)for(const a of fresh.slice(0,3)){const end=a.ends||a.expires;
    almNotify(`${a.event} · ${s.ap.n}`,(end?`Until ${alTime(end,s.ap.tz)}. `:"")+"From the National Weather Service. Tap for the details.","cwx-"+almKey(a),`forecast.html#ap=${s.ap.id}`)}
  return L}
// an alert's end in the town's own time, or with the time zone named when the town's isn't known
const alTime=(d,tz)=>d?new Date(d).toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit",...(tz?{timeZone:tz}:{timeZoneName:"short"})}):"";
function almBox(a){const box=h("div",{class:"almbox"});if(!a||a.lat==null)return box;
  const bell=()=>{const sp=h("span",{class:"alm-i"});sp.innerHTML='<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21a2 2 0 0 0 4 0"/></svg>';return sp};
  const note=t=>h("p",{class:"alm-note",text:t});
  const start=async()=>{ALM.set({on:true,lvl:+(ALM.get().lvl)||2,ap:{id:a.id,n:a.n,lat:a.lat,lon:a.lon,tz:a.tz,place:a.place?1:0},seen:{}});draw();
    const L=await almCheck(true),act=[...new Set((L||[]).filter(x=>ALERT_RANK(x.event)>=1).map(x=>x.event))];
    almNotify(`Alerts are on for ${a.n}`,act.length?`In effect now: ${act.join(", ")}.`:"No alerts right now. A notification like this one shows up when the National Weather Service issues one.","cwx-on",`forecast.html#ap=${a.id}`);
    try{const r=await navigator.serviceWorker.ready;if("periodicSync"in r&&(await navigator.permissions.query({name:"periodic-background-sync"})).state==="granted")await r.periodicSync.register("cwx-alerts",{minInterval:30*60*1000})}catch(e){}};
  function draw(msg){const s=ALM.get();
    if(!("Notification"in window)){const ios=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1);
      box.replaceChildren(note(ios?"Want a notification when an alert is issued? On iPhone or iPad, add CommunicateWeather to your Home Screen first (Share, then Add to Home Screen) and open it from there.":"This browser can't show notifications."));return}
    if(s.on&&s.ap&&almOK()){const lv=h("select",{class:"alm-lv","aria-label":"Which alerts to notify me about",onchange(){const z=ALM.get();z.lvl=+lv.value;z.seen={};ALM.set(z);almCheck(true)}},ALM_LV.map(([v,t])=>h("option",{value:v,text:t,selected:v===(+s.lvl||2)})));
      box.replaceChildren(h("div",{class:"alm-on"},[h("b",{},[bell(),`Notifications on for ${s.ap.n}`]),lv,
          s.ap.id!==a.id?h("button",{class:"linkb",text:`Switch to ${a.n}`,onclick:start}):null,h("button",{class:"linkb",text:"Turn off",onclick(){const z=ALM.get();z.on=false;ALM.set(z);draw()}})]),
        note("Notifications arrive while CommunicateWeather is open in a tab or running as the home screen app. A closed browser can't be woken up, so keep your phone's own emergency alerts on for warnings."));return}
    box.replaceChildren(h("button",{class:"alm-btn",async onclick(){let p="denied";try{p=await Notification.requestPermission()}catch(e){}
        if(p!=="granted"){draw("Notifications are blocked for this site. Allow them in your browser's site settings (the icon next to the address), then tap again.");return}start()}},[bell(),`Notify me about alerts for ${a.n}`]),msg?note(msg):null)}
  draw();return box}
function almWatch(){if(!ALM.get().on)return;almCheck();setInterval(()=>almCheck(),3*60*1000);document.addEventListener("visibilitychange",()=>{if(!document.hidden)almCheck()})}
function alertList(list,town,tz){if(!list.length)return h("p",{class:"al-none al-ok",text:`No active alerts for ${town}.`});
  const fmt=d=>alTime(d,tz);
  return h("div",{class:"al-list"},list.map(a=>h("details",{class:"al al"+ALERT_RANK(a.event)},[h("summary",{},[h("b",{text:a.event}),h("span",{text:(a.ends||a.expires)?" until "+fmt(a.ends||a.expires):""})]),
    h("p",{class:"al-head",text:a.headline||""}),h("p",{class:"al-body",text:(a.description||"").replace(/\n(?!\n)/g," ")}),...(a.instruction?[h("p",{class:"al-do"},[h("b",{text:"What to do: "}),a.instruction.replace(/\n(?!\n)/g," ")])]:[]),
    h("p",{class:"note",text:"From the National Weather Service "+(a.senderName||"")})])))}
async function nwsObs(a){
  let io=null;if(a.id)try{io=await iemObs(a);if((Date.now()-Date.parse(io.timestamp))/6e4<=90)return io}catch(e){}
  // newest reading without waiting for NWS quality control (that can lag an hour+); if the airport's own station is
  // still over an hour old, use the nearest station with a current reading
  const age=o=>(Date.now()-Date.parse(o.timestamp))/6e4;
  const one=async id=>{const j=await nwsJ(`/stations/${id}/observations/latest?require_qc=false`);const p=j.properties;if(!p||p.temperature.value==null)throw 0;return{...p,station:id}};
  let best=null;if(a.id)try{best=await one(a.id)}catch(e){}
  if(best&&age(best)<=70)return best;
  try{const st=await nwsJ(`/points/${a.lat.toFixed(4)},${a.lon.toFixed(4)}/stations`);
    for(const f of (st.features||[]).slice(0,4)){const id=f.properties.stationIdentifier;if(id===a.id)continue;
      try{const o=await one(id).catch(()=>iemObs({id}));if(!best||age(o)<age(best))best=o;if(age(o)<=70)break}catch(e){}}}catch(e){}
  if(io&&(!best||Date.parse(io.timestamp)>Date.parse(best.timestamp)))best=io;
  return best}
function obsCard(o,town,a){if(!o)return h("p",{class:"al-none",text:"Current conditions aren't available right now."});
  const F=c=>c==null?null:Math.round(c*9/5+32),mph=k=>k==null?null:Math.round(k/1.609),dir=d=>d==null?"":["N","NE","E","SE","S","SW","W","NW"][Math.round(d/45)%8]+" ";
  const t=F(o.temperature.value),fl=F((o.windChill&&o.windChill.value)??(o.heatIndex&&o.heatIndex.value)),w=mph(o.windSpeed.value),g=mph(o.windGust&&o.windGust.value),mins=Math.round((Date.now()-Date.parse(o.timestamp))/6e4);
  return h("div",{class:"obs nl-obs"},[h("div",{class:"obs-t",text:t+"°"}),h("div",{},[h("b",{text:"Right now"+(o.textDescription?" · "+o.textDescription:"")}),
    h("div",{class:"nl-chips2"},[fl!=null&&Math.abs(fl-t)>=2?`Feels ${fl}°`:"",w!=null?(w<1?"Calm":`${dir(o.windDirection.value)}${w} mph${g?` G${g}`:""}`):"",o.relativeHumidity.value!=null?`Humidity ${Math.round(o.relativeHumidity.value)}%`:"",o.dewpoint.value!=null?`Dew point ${F(o.dewpoint.value)}°`:""].filter(Boolean).map(x=>h("span",{text:x}))),
    h("small",{text:`Observed at ${o.station} ${mins<2?"just now":mins+" min ago"}`})]),a&&a.lat!=null?rnMore(a,o):null]);}
// Right now, the rest of it: visibility, pressure, sun times, and today's normal and record temperatures at the nearest
// climate station (data/clim.json, made once a day in scripts/build.py from the weather service's daily climate reports)
function sunTimes(lat,lon,ms=Date.now()){   // the sunrise and sunset nearest to that moment's local day, to the minute; null where the sun doesn't rise or set
  const noon=Math.round((ms/36e5+lon/15-12)/24)*24+12-lon/15,at=h0=>h0*36e5,up=t=>sunUp(lat,lon,t);let t0=at(noon-12),rise=null,set=null;
  const cross=(a,b)=>{const A=up(a);while(b-a>3e4){const m=(a+b)/2;if(up(m)===A)a=m;else b=m}return b};
  for(let k=0;k<72;k++){const a=t0+k*12e5,b=a+12e5;if(up(a)!==up(b)){if(up(b))rise=rise||cross(a,b);else if(rise)set=set||cross(a,b)}}
  return rise&&set?{rise,set}:null}
const CLIM_MI=45;let _clim=null;
async function climFor(a){_clim=_clim||fetch("data/clim.json?t="+Math.floor(Date.now()/36e5)).then(r=>{if(!r.ok)throw 0;return r.json()}).catch(()=>null);const C=await _clim;if(!C)return null;
  const b=nearPoint(C.st.map(s=>({n:s[0],lat:s[1],lon:s[2],d:s[3]})),a.lat,a.lon);if(!b||b.mi>CLIM_MI)return null;
  const day=new Intl.DateTimeFormat("en-CA",{timeZone:a.tz||undefined,month:"2-digit",day:"2-digit"}).format(new Date()).slice(-5),i=C.days.indexOf(day);return i<0||!b.a.d[i]?null:{n:b.a.n,mi:b.mi,v:b.a.d[i]}}
function rnMore(a,o){
  const val=k=>o[k]&&o[k].value,mi=val("visibility")==null?null:val("visibility")/1609.34,pa=val("seaLevelPressure")??val("barometricPressure"),g=val("windGust"),S=sunTimes(a.lat,a.lon);
  const tm=t=>new Date(t).toLocaleTimeString([],{hour:"numeric",minute:"2-digit",...(a.tz?{timeZone:a.tz}:{})});
  const cell=(k,v,s)=>h("div",{},[h("span",{text:k}),h("b",{text:v}),s?h("small",{text:s}):null]);
  const box=h("div",{class:"rn-more"},[g?cell("Gusts",Math.round(g/1.609)+" mph"):null,
    mi==null?null:cell("Visibility",mi>=9.9?"10+ mi":(mi<3?mi.toFixed(1):Math.round(mi))+" mi",mi<.3?"Very foggy":mi<1?"Low":""),
    pa==null?null:cell("Pressure",(pa/3386.39).toFixed(2)+" in",Math.round(pa/100)+" mb"),
    S?cell("Sunrise",tm(S.rise)):null,S?cell("Sunset",tm(S.set)):null].filter(Boolean));
  climFor(a).then(c=>{if(!c)return;const[nh,nl,rh,ry,rl,ly]=c.v,pair=(k,x,y,s)=>x==null||y==null?null:cell(k,`${x}° / ${y}°`,s);
    box.append(...[pair("Normal high / low",nh,nl,c.mi>10?`At ${c.n}`:""),pair("Record high / low",rh,rl,ry&&ly?`${ry} / ${ly}`:"")].filter(Boolean));box.title="Normals and records for today: "+c.n+", National Weather Service"});
  return box}
// Home with no town saved yet: ask for one, instead of showing somebody else's weather
function askTown(){const box=document.getElementById("yourwx");if(!box)return;
  const all=M&&M.ap?Object.entries(M.ap).flatMap(([st,s])=>s.airports.map(x=>({...x,st,sn:s.name||st}))):[],done=()=>location.reload();if(!all.length)return;
  box.classList.add("hs-ask");
  box.replaceChildren(h("div",{class:"hs-q"},[h("b",{text:"Where are you?"}),h("small",{text:"See your weather, alerts and week. Remembered on this device only."})]),townPicker(all,"",id=>{try{localStorage.setItem("meteoAirport",id)}catch(e){}done()},null,true,done).el)}
// ---- My places: up to five saved towns, one tap apart. Saved on this device only: localStorage "cwx.places" = [{n,st,lat,lon,ap}],
// the same shape as "cwx.place" (the town the whole site uses, see learn.js). Shown on Home and My Forecast.
const MAXP=5,MYP={key:p=>`${p.n}|${p.st}|${p.ap||""}`,get(){try{const L=JSON.parse(localStorage.getItem("cwx.places")||"[]");return Array.isArray(L)?L.filter(p=>p&&p.n&&p.lat!=null):[]}catch(e){return[]}},set(L){try{localStorage.setItem("cwx.places",JSON.stringify(L.slice(0,MAXP)))}catch(e){}}};
function myPlaces(host,onGo){
  if(!M||!M.ap)return;const all=Object.entries(M.ap).flatMap(([st,s])=>s.airports.map(x=>({...x,st,sn:s.name||st})));
  const cur=()=>{const t=myTown();if(!t)return null;const p=t.place;return p?{n:p.n,st:p.st,lat:p.lat,lon:p.lon,ap:t.id||""}:{n:t.n,st:t.st,lat:t.lat,lon:t.lon,ap:t.id,air:1}};
  const go=p=>{if(p.air){PLACE.clear();try{localStorage.setItem("meteoAirport",p.ap)}catch(e){}}else savePlace(p.n,p.st,p.lat,p.lon,p.ap);onGo(p)};
  const row=h("div",{class:"myp",role:"group","aria-label":"My places"}),pick=h("div",{class:"myp-pick",hidden:true});let msgT="";
  function draw(){const c=cur();if(!c){host.replaceChildren();return}let L=MYP.get();if(!L.length){L=[c];MYP.set(L)}
    const ck=MYP.key(c),saved=L.some(p=>MYP.key(p)===ck),list=saved?L:[...L,c];
    const chip=p=>{const on=MYP.key(p)===ck,known=saved||!on,deg=h("em");if(p.ap)iemObs({id:p.ap}).then(o=>deg.textContent=Math.round(o.temperature.value*9/5+32)+"°").catch(()=>{});
      return h("span",{class:"myp-c"+(on?" on":"")},[h("button",{class:"myp-go",type:"button","aria-pressed":String(on),onclick(){if(!on)go(p)}},[h("b",{text:/,/.test(p.n)?p.n:p.n+", "+p.st}),deg]),
        known?(L.length>1?h("button",{class:"myp-x",type:"button",title:"Remove","aria-label":`Remove ${p.n} from my places`,text:"×",onclick(){const N=L.filter(x=>MYP.key(x)!==MYP.key(p));MYP.set(N);if(on&&N[0])go(N[0]);else draw()}}):null)
          :L.length<MAXP?h("button",{class:"myp-s",type:"button",text:"Save","aria-label":`Save ${p.n} to my places`,onclick(){MYP.set([...L,c]);draw()}}):null])};
    row.replaceChildren(...list.map(chip),L.length<MAXP?h("button",{class:"myp-add",type:"button","aria-expanded":String(!pick.hidden),text:pick.hidden?"+ Add a place":"Close",onclick(){pick.hidden=!pick.hidden;if(!pick.hidden&&!pick.firstChild){
        const add=p=>{const L=MYP.get();if(!L.some(x=>MYP.key(x)===MYP.key(p))&&L.length<MAXP)MYP.set([...L,p]);onGo(p)};
        pick.append(townPicker(all,"",()=>add(cur()),null,true,()=>add(cur())).el)}draw();if(!pick.hidden)pick.querySelector("input")?.focus({preventScroll:true})}}):h("small",{class:"myp-full",text:"5 of 5 saved. Remove one to add another."}))}
  host.replaceChildren(row,pick);draw()}
// ---- Home: a strip of the newest model maps, each opening on the Models page
// ---- First visit: tours show only during a visitor's first visit; when they come back another day, they are gone
const FIRST=(()=>{try{if(!localStorage.getItem("cwx.v1")){localStorage.setItem("cwx.v1",String(Date.now()));sessionStorage.setItem("cwx.first","1")}return sessionStorage.getItem("cwx.first")==="1"}catch(e){return false}})();
function firstOnce(k){if(!FIRST)return false;try{if(sessionStorage.getItem(k))return false;sessionStorage.setItem(k,"1");return true}catch(e){return false}}
// Step-by-step tour: dims the page, lights up one part at a time and explains it
function tour(steps){
  steps=steps.filter(st=>!st.sel||(()=>{const e=document.querySelector(st.sel);return e&&!e.hidden&&e.getClientRects().length>0})());if(!steps.length)return;
  let i=0;const hole=h("div",{class:"tour-hole"}),card=h("div",{class:"tour-card",role:"dialog","aria-modal":"true","aria-labelledby":"tour-t"}),wrap=h("div",{class:"tour"},[hole,card]);
  const end=()=>{wrap.remove();removeEventListener("resize",place);removeEventListener("keydown",key)};
  const key=e=>{if(e.key==="Escape")end();if(e.key==="ArrowRight")go(1);if(e.key==="ArrowLeft")go(-1)};
  function place(){const st=steps[i],el=st.sel&&document.querySelector(st.sel);
    if(!el){hole.hidden=true;card.classList.add("mid");card.style.left=card.style.top="";return}
    hole.hidden=false;card.classList.remove("mid");const r=el.getBoundingClientRect(),pd=8;
    Object.assign(hole.style,{left:r.left-pd+"px",top:r.top-pd+"px",width:r.width+pd*2+"px",height:r.height+pd*2+"px"});
    const cw=Math.min(360,innerWidth-24),ch=card.offsetHeight,below=r.bottom+pd+14+ch<innerHeight;
    card.style.left=Math.max(12,Math.min(innerWidth-cw-12,r.left+r.width/2-cw/2))+"px";
    card.style.top=(below?r.bottom+pd+14:Math.max(12,r.top-pd-14-ch))+"px"}
  function go(d){const n=i+d;if(n<0)return;if(n>=steps.length){end();return}i=n;const st=steps[i],el=st.sel&&document.querySelector(st.sel);
    card.replaceChildren(h("div",{class:"tour-n",text:steps.length>1?`${i+1} of ${steps.length}`:""}),h("h3",{id:"tour-t",text:st.t}),h("p",{text:st.d}),
      h("div",{class:"tour-b"},[h("button",{class:"tour-skip",text:i===0?"Skip tour":"Close",onclick:end}),i>0?h("button",{class:"tour-back",text:"Back",onclick(){go(-1)}}):null,
        h("button",{class:"tour-next",text:i===steps.length-1?"Done":i===0?"Show me around":"Next",onclick(){go(1)}})]));
    if(el){el.scrollIntoView({block:"center",behavior:"smooth"});setTimeout(place,420)}place();card.querySelector(".tour-next").focus()}
  document.body.append(wrap);addEventListener("resize",place);addEventListener("keydown",key);addEventListener("scroll",()=>{if(wrap.isConnected)place()},{passive:true});go(0)}
function homeTour(){const ph=isPhone();tour([
  {t:"Welcome to CommunicateWeather",d:"The maps the pros use, explained for everyone. Want a 30-second look around?"},
  {sel:".ht",t:"Start here",d:"Radar is live. Models has the same maps forecasters use. Meteograms chart one town. Forecast gives your town's week from every model."},
  {sel:"#yourwx",t:"Your weather",d:"Pick your town and this line shows what it's doing there now, any alerts and the week. Tap Full forecast for the rest."},
  {sel:"#latest",t:"Latest maps",d:"Pick a map, then drag, zoom or press Play. On the Models page, ☆ pins a map to this page and Share copies the image or a link."},
  {sel:".modeb",t:"Simple or Expert",d:"Simple view lists the most-used products. Expert view lists every product."},
  {sel:ph?".ptabs":"header nav",t:"Getting around",d:ph?"These tabs take you anywhere. Under More you'll find Meteograms, Learn, Outlooks and the °F/°C switch.":"Every page is here. Learn explains how to read every map. The °F button in the corner switches to metric."}])}
function favs(){try{return JSON.parse(localStorage.getItem("cwx.favs")||"[]")}catch(e){return[]}}
function saveFavs(F){try{localStorage.setItem("cwx.favs",JSON.stringify(F))}catch(e){}}
// "What's new": a plain changelog kept in whatsnew.json (newest first)
// The Euro shows up later here than on paid sites: ECMWF gives paying customers the run first, then releases it free
const euroNote=()=>h("details",{class:"eunote"},[h("summary",{text:"ⓘ Why is the Euro later here?"}),h("p",{text:"The Euro (ECMWF) is a paid service. ECMWF sends each run to paying customers first and releases the free copy about an hour later, so sites that pay for it show the Euro about an hour before we can. The Euro AI (AIFS) is free right away."})]);
// Home: the newest updates, so visitors see what changed (the full list is on whatsnew.html)
async function homeNew(){const box=document.getElementById("notes");if(!box)return;
  try{const L=await fetch("whatsnew.json?t="+Math.floor(Date.now()/600000)).then(r=>r.json()),items=L.flatMap(d=>d.items.map(x=>({d:d.date,k:x[0],t:x[1]}))).slice(0,1);
    if(!items.length){box.remove();return}
    box.querySelectorAll(".hn-static").forEach(e=>e.remove());   // the copy build.py writes into the page for search engines and link previews
    const TAG={new:"New",improved:"Improved",fixed:"Fixed",fix:"Fixed"},dl=d=>new Date(d+"T12:00:00").toLocaleDateString("en-US",{month:"short",day:"numeric"});
    box.append(h("ul",{class:"hn-list"},items.map(x=>h("li",{},[h("span",{class:"hn-tag hn-"+(x.k==="fix"?"fixed":x.k),text:TAG[x.k]||"New"}),h("span",{class:"hn-t",text:x.t}),h("time",{class:"hn-d",datetime:x.d,text:dl(x.d)})]))),
      h("a",{class:"hn-more",href:"whatsnew.html",text:"Every update"}))}
  catch(e){box.remove()}}
async function whatsNew(){const box=document.getElementById("wnList");if(!box)return;
  try{const L=await fetch("whatsnew.json?t="+Math.floor(Date.now()/600000)).then(r=>r.json()),TAG={new:"New",improved:"Improved",fixed:"Fixed"};
    L.forEach(d=>d.items.forEach(x=>{if(x[0]==="fix")x[0]="fixed"}));box.replaceChildren(...L.map(d=>h("article",{class:"wn-day"},[h("h2",{text:new Date(d.date+"T12:00:00").toLocaleDateString([],{weekday:"long",month:"long",day:"numeric",year:"numeric"})}),
      ...["new","improved","fixed"].filter(k=>d.items.some(x=>x[0]===k)).map(k=>h("div",{class:"wn-grp"},[h("h3",{class:"wn-tag wn-"+k,text:TAG[k]}),h("ul",{},d.items.filter(x=>x[0]===k).map(x=>h("li",{text:x[1]})))]))])))}
  catch(e){box.replaceChildren(h("p",{class:"note",text:"Couldn't load the list. Try again in a minute."}))}}
const imLoad=async()=>{if(!window.openInteractive)await new Promise((ok,no)=>{const sc=document.createElement("script");sc.src="imap.js?v="+(((document.querySelector('script[src^="app.js"]')||{}).src||"").split("?v=")[1]||"");sc.onload=ok;sc.onerror=no;document.head.append(sc)});};
// The interactive map with only our own model in it, inside another page (cwone.html, pricing.html). told(model, map) hears what is on it. Gives back a function that shows another map
async function oneMap(host,map,told=()=>{}){
  const get=async()=>{const m=await loadManifest();m.models=m.models.filter(x=>/^cwx(ai|hr|aiens)$/.test(x.id));if(!m.models.length)throw Error("no runs");M=m},src=()=>"cwone.html#about";
  await get();await imLoad();const box=await window.openInteractive(host,{model:"cwxai",map,when:Date.now()+12*36e5,embed:told},()=>true,src);
  setInterval(()=>{if(!document.hidden)get().then(()=>box.lists()).catch(()=>{})},3e5);
  return map=>box.start({model:"cwxai",map})}
// The home page's map: the visitor's starred maps and a few favorites as buttons, all on one interactive map. Maps it can't draw yet open on the Models page
// hasIn: what a model's numbers cover besides the US ("nh" the hemisphere, "mem" every ensemble member), from scripts/pack.py
const hasIn=(id,k)=>{const m=((M&&M.models)||[]).find(x=>x.id===id);return!!m&&[m,m.live,m.alt,m.older].some(e=>e&&(e.has||[]).includes(k))};
const onlyOld=(r,p,m)=>/^(lows|mem24|stories)$/.test(p||"")&&!hasIn(m,"own")||/^snow_mem/.test(p||"")&&!hasIn(m,"mem")||r==="nh"&&!hasIn(m,"nh")||/^s_(ak|hi)$/.test(r||"")&&!["gfs","ifs","nbm","hrrrak"].includes(m)&&!hasIn(m,"nh");
async function homeMap(){const box=document.getElementById("latest"),row=document.getElementById("lmPick"),host=document.getElementById("lmLive"),go=document.getElementById("lmOpen");if(!box||!M)return;
  const MS=(M.models||[]).filter(x=>x.hp),nav=document.getElementById("lmModels"),NM={gfs:"GFS",ifs:"Euro",hrrr:"HRRR",rrfs:"RRFS",aigfs:"AI GFS",aifs:"AI Euro",gdps:"Canadian",ukmo:"UKMO"},has=(id,p)=>MS.some(m=>m.id===id&&(m.params||[]).some(q=>q.id===p&&Object.keys(q.regions||{}).length));
  if(!MS.length){box.hidden=true;return}
  nav.replaceChildren(...Object.keys(NM).filter(k=>MS.some(x=>x.id===k)).map(k=>h("a",{href:"models.html#"+k,text:NM[k]})),h("a",{class:"on",href:"models.html",text:`All ${MS.length} models`}));
  const HR=36e5,END=1e5*HR,now=()=>Date.now(),pick=[["hrrr","refc",3*HR,"HRRR future radar"],["gfs","t2m",24*HR,"GFS temperature"],["ifs","qpf_tot",END,"Euro total precipitation"],["gfs","snow_tot",END,"GFS total snowfall"]].filter(x=>has(x[0],x[1])).map(([m,p,ahead,t])=>({m,p,r:"conus",ahead,t}));
  let cur=null,map=null;const link=x=>`models.html#${x.m}/${x.r}/${x.p}`,opt=x=>({model:x.m,map:x.p,when:now()+x.ahead,place:x.r});
  const mark=()=>row.querySelectorAll("[data-k]").forEach(b=>b.setAttribute("aria-pressed",String(!!cur&&b.dataset.k===cur.m+x3(cur))));const x3=x=>"/"+x.r+"/"+x.p;
  const show=x=>{if(host.hidden){location.href=link(x);return}cur=x;mark();go.href=link(x);if(map)map.start(opt(x))};
  const list=()=>{const mine=favs().filter(x=>has(x.m,x.p)).map(x=>{const m=MS.find(y=>y.id===x.m),p=m.params.find(q=>q.id===x.p);return{...x,mine:1,ahead:0,t:`${m.name} ${p.label||x.p}`}});
    row.replaceChildren(...mine.map(x=>h("span",{class:"lp-mine"},[onlyOld(x.r,x.p,x.m)?h("a",{href:link(x),text:"★ "+x.t}):h("button",{type:"button","data-k":x.m+x3(x),text:"★ "+x.t,onclick(){show(x)}}),
      h("button",{class:"lp-x",type:"button",text:"✕","aria-label":`Remove ${x.t} from your maps`,title:"Remove",onclick(){saveFavs(favs().filter(y=>y.k!==x.k));list()}})])),...pick.map(x=>h("button",{type:"button","data-k":x.m+x3(x),text:x.t,onclick(){show(x)}})));mark();return[...mine.filter(x=>!onlyOld(x.r,x.p,x.m)),...pick]};
  const first=list()[0];if(!first){host.hidden=go.hidden=true;return}show(first);
  try{await imLoad();const x=cur;map=await window.openInteractive(host,{...opt(x),embed:()=>{}},()=>true,()=>"about.html");document.getElementById("lmSay")?.remove();if(cur!==x)map.start(opt(cur));
    setInterval(()=>{if(!document.hidden)loadManifest().then(m=>{M=m;map.lists()}).catch(()=>{})},3e5);
    const u=await map.shot();if(u)document.getElementById("htModels")?.replaceChildren(h("img",{src:u,alt:""}))}
  catch(e){console.warn("home map:",e.message);host.hidden=go.hidden=true}}
// New look: line icons on the menu, and on phones the round buttons sit at the top under the logo
const NLI={pricing:"M20.500 12.500L12 21l-9-9V3h9zM7.500 6.500a1 1 0 1 0 0 2a1 1 0 1 0 0-2",pin:"M12 21c4-4.500 6.500-7.700 6.500-11a6.500 6.500 0 0 0-13 0c0 3.300 2.500 6.500 6.500 11zM12 7.500a2.500 2.500 0 1 0 0 5a2.500 2.500 0 1 0 0-5",snow:"M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9M9.5 4.5L12 7l2.5-2.5M9.5 19.5L12 17l2.5 2.5",accuracy:"M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8M12 11.5v1",search:"M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13M15.5 15.5L20 20",moon:"M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",home:"M3 11l9-7 9 7v9h-6v-6H9v6H3z",forecast:"M12 7.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 1 0 0-9M12 1.5v2.5M12 20v2.5M1.5 12H4M20 12h2.5M4.6 4.6l1.8 1.8M17.6 17.6l1.8 1.8M4.6 19.4l1.8-1.8M17.6 6.4l1.8-1.8",
  radar:"M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 12l5.5-5.5",models:"M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",meteo:"M3 17l5-6 4 3 6-8 3 3",
  obs:"M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12zM12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6",learn:"M3 5h7.5v14H3zM13.5 5H21v14h-7.5z",
  outlooks:"M12 3l10 18H2zM12 10v4.5M12 17.5v.5",tropical:"M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6M12 3a9 9 0 0 1 9 9M12 21a9 9 0 0 1-9-9M5 5.5A9 9 0 0 1 12 3M19 18.5A9 9 0 0 1 12 21",
  race:"M5 21V4h12l-2.5 4.5L17 13H5",about:"M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 11v6M12 7.5v.5",mjo:"M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4",
  more:"M5 12h.01M12 12h.01M19 12h.01",close:"M6 6l12 12M18 6L6 18",whatsnew:"M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8 6.6 19.7l1.1-6.1L3.2 9.4l6.1-.8z",units:"M8 4a3 3 0 1 0 0 6a3 3 0 1 0 0-6M14 20l6-14",coffee:"M4 9h12v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM16 10h1.5a2.5 2.5 0 0 1 0 5H16"};
function nlSvg(k,s=18){const sp=h("span",{class:"nli"});sp.innerHTML=`<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${NLI[k]||NLI.more}"/></svg>`;return sp}
// New look header: search box for towns, maps and pages
async function nlSearchIndex(){if(nlSearchIndex.c)return nlSearchIndex.c;const out=[];
  NAV.forEach(([k,u,t])=>out.push({t,u,k:"Page"}));
  [["Is your state getting snow?","snow.html"],["Who got the most snow? Snow totals","snow-totals.html"],["This winter's snow race","snow-race.html"],["Get the phone app","app.html"],["Weather box for your website","weather-box.html"],["Model accuracy scorecard","accuracy.html"],["AI model scoreboard","scoreboard.html"],["What's new","whatsnew.html"],["MJO & Teleconnections","mjo.html"],["ENSO: El Niño & La Niña","mjo.html#ENSO"],["Town forecasts","towns.html"],["Terms of Use","terms.html"],["Privacy Policy","privacy.html"]].forEach(([t,u])=>out.push({t,u,k:"Page"}));
  // what people actually type: alerts, satellite, snow ratio, and every Learn guide by name
  [["Weather alerts and warnings map","radar.html","alerts warnings watches advisories tornado severe"],["Alerts for my town","forecast.html","alert notifications"],["Satellite images","radar.html#sat","goes clouds visible infrared water vapor"],["Satellite on the radar map","radar.html#satmap","goes clouds"],["Rain or snow radar","radar.html","us national live"],["Future radar","radar.html#future","hrrr"]].forEach(([t,u,s])=>out.push({t,u,k:"Page",s}));
  if(typeof GUIDES!=="undefined")GUIDES.forEach(([id,t])=>out.push({t,u:"learn.html#"+id,k:"Learn",s:{snow:"snow ratio ratios",severe:"cape shear",runs:"update times schedule"}[id]||""}));
  try{const m=M||await loadManifest();M=M||m;
    const NICK={cwxai:"our own model cw one communicatewx ai blend",cwxaiens:"our own model communicatewx ai ensemble blend members",cwxhr:"our own model communicatewx ai short range high resolution snow hrrr",gfs:"american us",gfsplus:"american us gfs advection frontogenesis heat index lapse rate supercell cape humidity",ifsplus:"euro european ecmwf advection frontogenesis heat index lapse rate humidity",cfs:"seasonal outlook months climate winter",ifs:"euro european ecmwf hres",eps:"euro ensemble european",aifs:"euro ai european",aifsens:"euro ai ensemble european",gdps:"canadian ggem cmc",geps:"canadian ensemble",rgem:"canadian regional",reps:"canadian ensemble regional",ukmo:"uk met office ukmet british",icon:"german dwd",nbm:"blend",hrrr:"high resolution rapid refresh",rrfs:"nam",rrfsplus:"nam high resolution severe supercell tornado cape cap helicity hail lapse rate vorticity satellite smoke",gefs:"gfs ensemble american",aigfs:"american ai graphcast",aigefs:"american ai ensemble",hafs:"hurricane",gfswave:"waves ocean surf",gfssat:"simulated satellite infrared clouds",refs:"href ensemble",gefsx:"long range month 35 day"};
    (m.models||[]).forEach(x=>out.push({t:x.name+" maps",u:"models.html#"+x.id,k:"Model",s:x.id+" "+(NICK[x.id]||"")}));
    if(!(m.models||[]).some(x=>x.id==="cwxai"))out.push({t:"CommunicateWeather One maps",u:"models.html#cwxai",k:"Model",s:NICK.cwxai},{t:"CommunicateWeather One Ensemble maps",u:"models.html#cwxaiens",k:"Model",s:NICK.cwxaiens});
    const g=(m.models||[]).find(x=>x.id==="gfs")||(m.models||[])[0];
    if(g)(g.params||[]).forEach(p=>out.push({t:(p.label||p.name||p.id),u:`models.html#${g.id}/conus/${p.id}`,k:"Map"}));
    // "gfs snow", "euro temp": every model's maps by model and map name, only shown once two words are typed
    (m.models||[]).forEach(x=>(x.params||[]).forEach(p=>{const r=Object.keys(p.regions||{});if(r.length)out.push({t:`${x.name.replace(/ More Maps$/,"")}: ${p.label||p.name||p.id}`,u:`models.html#${x.id}/${r.includes("conus")?"conus":r[0]}/${p.id}`,k:"Map",s:x.id+" "+(NICK[x.id]||"")+(/Reflectivity/.test(p.label)?" future radar":/Precip/.test(p.label)?" rain":""),two:1})}));
    const mm=(m.models||[]).find(x=>x.meteo&&x.meteo.length);
    if(mm)mm.meteo.forEach(st=>st.airports.forEach(a=>out.push({t:`${a.n} (${a.id})`,u:`forecast.html#ap=${a.id}`,k:"Town · "+st.st,s:st.name})))}catch(e){}
  return nlSearchIndex.c=out}
function nlSearch(){
  const inp=h("input",{type:"search",placeholder:"Search a city, ZIP, map or model","aria-label":"Search a city, ZIP code, map or model",autocomplete:"off"}),res=h("div",{class:"nl-sres",role:"listbox",hidden:true});
  let hits=[];const SITE=["Model","Page","Learn"],rk=x=>{const i=SITE.indexOf(x.k);return i>=0?i:x.k==="Map"?3:4};
  const go=x=>{if(!x)return;if(x.place){const [n,st,la,lo]=x.place,lat=la/100,lon=lo/100,A=M&&M.ap?Object.values(M.ap).flatMap(v=>v.airports).filter(a=>a.lat!=null):[];
      const b=nearPoint(A,lat,lon),ok=b&&b.mi<=NEAR_MI;                     // too far from any model point: My Forecast says so instead of borrowing a faraway town
      if(b){savePlace(n,st,lat,lon,ok?b.a.id:"");const u="forecast.html"+(ok?"#ap="+b.a.id:""),same=location.pathname.endsWith("/forecast.html");location.href=u;if(same)location.reload();return}}
    location.href=x.u};
  const run=async()=>{const q=inp.value.trim().toLowerCase();if(q.length<2){res.hidden=true;return}
    const all=await nlSearchIndex(),w=q.split(/\s+/);
    hits=all.filter(x=>{const tt=(x.t+" "+(x.s||"")).toLowerCase();return(!x.two||w.length>1)&&w.every(z=>tt.includes(z))})
      .sort((a,b)=>rk(a)-rk(b)||(a.two===1&&w.includes(a.u.split(/[#/]/)[1])?0:1)-(b.two===1&&w.includes(b.u.split(/[#/]/)[1])?0:1)||(a.t.toLowerCase().startsWith(q)?0:1)-(b.t.toLowerCase().startsWith(q)?0:1)).slice(0,8);
    // real cities and towns (and ZIP codes): the place is saved, and My Forecast opens on its nearest airport's models
    try{let C=[];if(/^\d{5}$/.test(q)){ZIPS=ZIPS||await fetch("zips.json").then(r=>r.json());const Z=ZIPS[q];if(Z)C=[[Z[2],Z[3],Z[0],Z[1]]]}
      else if(typeof placeMatches==="function"&&!/\d/.test(q)&&q.length>=3)C=placeMatches(await loadPlaces(),q).slice(0,4);
      if(inp.value.trim().toLowerCase()!==q)return;
      const city=C.map(r=>({t:`${r[0]}, ${r[1]}`,u:"forecast.html",k:"City",place:r}));const st=hits.filter(x=>SITE.includes(x.k));hits=[...st.slice(0,city.length?5:8),...city,...hits.filter(x=>!SITE.includes(x.k))].slice(0,8)}catch(e){}
    res.replaceChildren(...(hits.length?hits.map(x=>h("a",{href:x.u,role:"option",onclick(e){if(x.place){e.preventDefault();go(x)}}},[h("b",{text:x.t}),h("span",{text:x.k})])):[h("p",{text:"Nothing found. Try a town, a ZIP code or a map name."})]));res.hidden=false};
  inp.addEventListener("input",run);inp.addEventListener("focus",()=>{nlSearchIndex();if(inp.value)run()});
  inp.addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();go(hits[0])}if(e.key==="Escape"){res.hidden=true;inp.blur()}});
  document.addEventListener("pointerdown",e=>{if(!box.contains(e.target))res.hidden=true});
  const box=h("div",{class:"nl-search"},[nlSvg("search",16),inp,res]);return box}
function nlInit(){
  const keyOf=u=>u==="accuracy.html"?"accuracy":u==="snow.html"?"snow":(NAV.find(n=>n[1]===u)||[])[0];
  {const top=document.querySelector(".top"),brand=top&&top.querySelector(".brand");
    if(brand){brand.after(nlSearch());
      const tb=top.querySelector(".themeb");
      const sb=h("button",{class:"nl-searchb",type:"button","aria-label":"Search","aria-expanded":"false",onclick(){const on=!top.classList.contains("nl-sopen");top.classList.toggle("nl-sopen",on);sb.setAttribute("aria-expanded",String(on));sb.setAttribute("aria-label",on?"Close search":"Search");sb.replaceChildren(nlSvg(on?"close":"search",18));if(on)top.querySelector(".nl-search input").focus()}},[nlSvg("search",18)]);
      top.append(sb,h("button",{class:"nl-themeb","aria-label":"Switch light or dark theme",title:"Light / dark",onclick(){tb&&tb.click()}},[nlSvg("moon",18)]),
        h("button",{class:"nl-coffee","aria-label":"Buy me a coffee",title:"Buy me a coffee",onclick(){window.open(BMC,"_blank","noopener")}},[h("span",{class:"bmc-i","aria-hidden":"true",text:"☕"}),h("span",{class:"bmc-t",text:"Buy me a coffee"})]))}}
  document.querySelectorAll(".top nav a").forEach(a=>a.prepend(nlSvg(keyOf(a.getAttribute("href")))));
  const tabs=document.querySelector(".ptabs"),sheet=document.querySelector(".psheet"),top=document.querySelector(".top");
  if(tabs&&top){top.after(tabs);tabs.after(sheet);
    tabs.querySelectorAll(".ptab").forEach(t=>{const p=t.querySelector(".pti");if(!p)return;const k=t.tagName==="A"?keyOf(t.getAttribute("href")):"more";p.replaceChildren(nlSvg(k,22))});
    sheet.querySelectorAll("a,button").forEach(a=>{const p=a.querySelector(".pti");if(!p)return;const k=a.classList.contains("psa")?"accuracy":a.classList.contains("psu")?(a.tagName==="A"?"whatsnew":"units"):keyOf(a.getAttribute("href"));p.replaceChildren(nlSvg(k,20));
      if(k==="units"&&a.lastChild&&a.lastChild.nodeType===3){a.title=a.lastChild.textContent;a.lastChild.textContent=UNITS()==="metric"?"Units: metric":"Units: °F"}});
    const mode=document.querySelector(".top .modeb"),pb=document.querySelector(".top .phoneb");
    if(mode)sheet.append(h("button",{class:"psu",onclick(){mode.click()}},[h("span",{class:"pti"},[nlSvg("learn",20)]),isSimple()?"Switch to Expert view":"Switch to Simple view"]));
    if(pb)sheet.append(h("button",{class:"psu",onclick(){pb.click()}},[h("span",{class:"pti"},[nlSvg("models",20)]),"Desktop view"]));
    sheet.append(h("button",{class:"psu nlcoffee",onclick(){window.open(BMC,"_blank","noopener")}},[h("span",{class:"pti"},[nlSvg("coffee",20)]),"Coffee"]))}
}
// New look, Models: "How to read" and "Model update times" become two small buttons next to Play, so the map gets the room
function nlModels(){const bar=document.querySelector(".modwrap .vbar"),vmid=document.querySelector(".modwrap .vmid"),sw=document.querySelector(".schedwrap");if(!bar||!vmid)return;
  vmid.classList.add("nl-hidehelp");
  const hb=h("button",{class:"nl-tb","aria-pressed":"false",onclick(){const on=vmid.classList.toggle("nl-showhelp");hb.setAttribute("aria-pressed",String(on));if(on)document.querySelector(".modwrap .helpbox")?.scrollIntoView({block:"nearest",behavior:"smooth"})}},[nlSvg("about",16),h("span",{class:"nl-tbl",text:"How to read"})]);hb.title="How to read this map";
  const sb=sw&&h("button",{class:"nl-tb","aria-pressed":"false",onclick(){const on=sw.classList.toggle("nl-on");sw.open=on;sb.setAttribute("aria-pressed",String(on));if(on)sw.scrollIntoView({block:"nearest",behavior:"smooth"})}},[nlSvg("mjo",16),h("span",{class:"nl-tbl",text:"Model update times"})]);if(sb)sb.title="Model update times";
  const ab=h("a",{class:"nl-tb nl-tba",href:"accuracy.html",title:"Model accuracy: how close each model has been to real airport readings"},[nlSvg("accuracy",16),h("span",{class:"nl-tbl",text:"Model accuracy"})]);
  if(sw)vmid.append(sw);
  // one row: step and play, the slider, the time, then My town, Layers, Share, the star, and Tools with everything used less often
  const q=c=>bar.querySelector(c),menu=h("div",{class:"smenu nl-tools",hidden:true}),tb=h("button",{class:"nl-toolb","aria-expanded":"false",text:"Tools ▾",onclick(){const o=menu.hidden;menu.hidden=!o;tb.setAttribute("aria-expanded",String(o))}}),tw=h("span",{class:"swrap"},[tb,menu]);
  const shut=()=>{menu.hidden=true;tb.setAttribute("aria-expanded","false")};
  menu.append(...[...bar.querySelectorAll(":scope>.cmpb"),hb,sb,ab,h("div",{class:"nl-toolr"},[q("[aria-label='First hour']"),q("[aria-label='Last hour']"),q("[aria-label='Playback speed']")]),q(".opb")?.closest(".swrap")].filter(Boolean));menu.querySelector(".opb")?.append(" Map color strength");
  menu.addEventListener("click",e=>{if(e.target.closest(".cmpb,.nl-tb"))shut()});
  document.addEventListener("pointerdown",e=>{if(!tw.contains(e.target))shut()});document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!menu.hidden){shut();tb.focus()}});
  const lit=()=>tb.classList.toggle("on",!!menu.querySelector("[aria-pressed=true]"));new MutationObserver(lit).observe(menu,{subtree:true,attributes:true,attributeFilter:["aria-pressed"]});lit();
  bar.append(tw);
  // title row from the Final mockup: Models, the model groups, then Run and Region on the right
  const h1=document.querySelector("main>h1"),mt=document.querySelector(".mtabwrap"),sel=document.querySelector(".modwrap .selbar"),sw2=document.querySelector(".mapkind");
  if(h1&&mt){const row=h("div",{class:"nl-mtitle"});h1.before(row);row.append(...[h1,sw2,mt].filter(Boolean));if(sel)row.append(sel)}}
// About: the legal text folds into sections, beside where the data comes from (the rest of the page is laid out in about.html)
function nlAbout(){
  const q=c=>document.querySelector(c);
  const give=q(".ab-give"),nw=q(".ab-new"),data=q(".ab-data"),legal=q(".ab-legal"),why=q(".ab-why");if(!why||!legal)return;
  document.body.classList.add("nl-about");
  const nwl=nw&&nw.querySelector("a");if(nwl&&data){nwl.textContent="What's new on the site →";data.append(h("p",{class:"nl-abnew"},[nwl]));nw.remove()}
  const G=[["Not an official forecast · No warranty",[]],["Data sources and credits",[]],["Privacy and copyright",[]]],map={"Not an official forecast":0,"No warranty":0,"Data sources and credits":1,"Privacy":2,"Copyright":2};
  let gi=0;[...legal.children].forEach(el=>{if(el.tagName==="H2")return;if(el.tagName==="H3"&&map[el.textContent]!=null)gi=map[el.textContent];G[gi][1].push(el)});
  const h2=legal.querySelector("h2");h2.textContent="Legal and credits";
  legal.replaceChildren(h2,...G.map(([t,els],i)=>h("details",{class:"nl-abd",...(i===0&&location.hash==="#legal"?{open:true}:{})},[h("summary",{text:t}),...els])),h("p",{class:"note",text:"For warnings, always go to the National Weather Service. In an emergency, call 911."}));
  const gp=give.querySelector("p:not(.note)"),gn=give.querySelector(".note"),gb=give.querySelector(".btn"),gh=give.querySelector("h2");
  give.replaceChildren(h("span",{class:"nl-abcup",text:"☕"}),h("div",{},[gh,gp,gn]),gb);
  give.after(h("div",{class:"nl-ab3"},[data,legal]))}
// Home: the app first (index.html has the words), icons on the pill links, and the App Store version of the top once the app is out
function nlHome(){
  const an=document.getElementById("android"),jt=document.getElementById("anTest");if(ANDROID_TEST){jt.href=ANDROID_TEST;jt.hidden=false}
  if(/Android/.test(navigator.userAgent))document.querySelector(".ha").before(an);                      // on an Android phone its own section comes first
  const q=c=>document.querySelector(c),store=APP_STORE;
  if(store){q(".ha-soon")?.remove();q("#hero-h").textContent="Weather you can actually understand, now in your pocket.";q(".ha-sub").textContent="Live radar, your forecast and weather alerts in the free iPhone app. No ads, no sign-up.";
    const b=q("#haBtn");b.href=store;b.className="ha-badge";b.replaceChildren(h("img",{src:"app-store-badge.svg",alt:"Download on the App Store",width:168,height:56}));q("#haAlt").hidden=false}
  const K={"snow.html":"snow","obs.html":"obs","outlooks.html":"outlooks","tropical.html":"tropical","race.html":"race","learn.html":"learn","accuracy.html":"accuracy"};
  document.querySelectorAll(".hm a").forEach(a=>a.prepend(nlSvg(K[a.getAttribute("href")],16)));
  [["#htRadar","radar"],["#htModels","models"],["#htDays","forecast"]].forEach(([s,k])=>q(s)?.append(nlSvg(k,44)))}
async function init(){
  if(D.page==="box"){window.boxPage();return}      // the weather box inside other sites (box.html): no header, footer or tabs
  shell();legalFoot();phoneTabs();nlInit();applyPhone();unitsWatch();almWatch();
  if(D.page==="home"){document.getElementById("tick").remove();
    nlHome();
    homeNew();
    photoFallback(".homefoot .photo");
    const sky=document.getElementById("heroSky"),cap=document.getElementById("heroCap");      // live satellite hero, refreshed every 10 min
    if(sky){let looping=false;const G="https://cdn.star.nesdis.noaa.gov/GOES19/ABI/CONUS/GEOCOLOR/",upd=()=>{if(looping)return;const q="?t="+Math.floor(Date.now()/600000);   // the page already loads the newest picture (NOAA sends no-cache), so only refresh from the next 10 min on
      sky.srcset=`${G}625x375.jpg${q} 625w, ${G}1250x750.jpg${q} 1250w`;sky.src=G+"625x375.jpg"+q;cap.textContent=CAP},CAP="Live from the GOES-19 satellite";cap.textContent=CAP;setInterval(()=>{if(!document.hidden)upd()},600000);
      // the last hour as a loop, on request (NOAA's loop is about 8 MB, too much to load for everyone)
      const pb=h("button",{class:"nl-satplay",type:"button",text:"▶ Play the last hour",onclick(){if(looping){looping=false;pb.textContent="▶ Play the last hour";upd();return}
        looping=true;pb.textContent="Loading the loop…";const im=new Image();im.onload=()=>{if(!looping)return;sky.removeAttribute("srcset");sky.src=im.src;pb.textContent="■ Stop";cap.textContent="The last hour from GOES-19"};
        im.onerror=()=>{looping=false;pb.textContent="Loop not available right now"};im.src="https://cdn.star.nesdis.noaa.gov/GOES19/ABI/CONUS/GEOCOLOR/GOES19-CONUS-GEOCOLOR-625x375.gif?t="+Math.floor(Date.now()/300000)}});
      cap.after(pb)}
    try{M=await loadManifest()}catch(e){}homeTown().catch(e=>console.warn("your town:",e));(window.requestIdleCallback||setTimeout)(()=>{homeRadar().catch(()=>{});homeMap().catch(e=>console.warn("home map:",e))});
    if(firstOnce("cwx.tourHome")){const b=h("button",{class:"nl-tourbtn",text:"New here? Take the 1-minute tour",onclick(){b.remove();homeTour()}});document.querySelector(".hm").before(b)}return}
  if(D.page==="towns"){document.getElementById("tick")?.remove();return}
  if(D.page==="tropical"){document.getElementById("tick")?.remove();window.tropicalApp();return}
  if(D.page==="boxmaker"){document.getElementById("tick")?.remove();window.boxMaker();return}
  if(D.page==="pricing"){document.getElementById("tick")?.remove();window.pricingPage();return}
  if(D.page==="one"){document.getElementById("tick")?.remove();window.onePage();return}
  if(D.page==="plus"){document.getElementById("tick")?.remove();window.plusPage();return}
  if(D.page==="snow"){document.getElementById("tick")?.remove();window.snowPage();return}
  if(D.page==="scoreboard"){document.getElementById("tick")?.remove();window.scoreboardPage();return}
  if(["obs","race","accuracy"].includes(D.page)){document.getElementById("tick")?.remove();({obs:window.obsPage,race:window.racePage,accuracy:window.accuracyPage})[D.page]();return}
  if(D.page==="guide"){document.getElementById("tick").remove();return}      // search landing pages (aigfs-maps.html etc.): plain text and links
  if(D.page==="whatsnew"){document.getElementById("tick").remove();whatsNew();return}
  if(D.page==="about"){document.getElementById("tick").remove();photoFallback(".ab-people img.photo");
    document.querySelectorAll("a[data-todo]").forEach(a=>{if(a.getAttribute("href")!=="#")return;a.removeAttribute("href");a.classList.add("soon");a.setAttribute("aria-disabled","true");
      const sp=a.querySelector("span");if(sp)sp.textContent="Coming soon";else a.append(h("span",{text:"Coming soon"}))});nlAbout();return}
  if(D.page!=="mjo")document.getElementById("tick").remove();

  if(D.page==="models"&&!/^#classic/.test(location.hash)){const v=(((document.querySelector('script[src^="app.js"]')||{}).src||"").split("?v=")[1]||"");for(const[as,u]of[["script","imap.js"],["style","imap.css"]])document.head.append(h("link",{rel:"preload",as,href:u+"?v="+v}))}      // the map's own files come in while the model list does
  for(let k=0;k<2&&!M;k++)try{if(k)await new Promise(r=>setTimeout(r,1500));M=await loadManifest();T=M.generated}catch(e){}      // one more try: a phone that just woke up often loses its first request
  if(D.page==='mjo'&&document.getElementById('tick'))ticker();
  if(!M){app.append(h("h1",{text:"This page didn't load"}),h("p",{class:"note",text:"We couldn't get the newest weather data. Check your connection, or try again in a minute."}),h("a",{class:"btn",href:location.href,text:"Try again",onclick(e){e.preventDefault();location.reload()}}));return}
  await ({models,mjo,outlooks:window.outlooksPage,enso:groupPage,tele,meteo:window.meteo,radar:window.radar,forecast:window.forecastPage,learn:window.learnPage})[D.page]();
  setTimeout(phoneSides,600);
  if(M.errors&&M.errors.length)console.warn("Build notes:",M.errors);          // for the site owner, not visitors
  if(D.page==="models"){const z=h("section",{class:"sched",id:"sched"});app.append(h("details",{class:"schedwrap"},[h("summary",{text:"When each model updates"}),z]));schedule()
    nlModels()}
}
init();setInterval(()=>{if(!document.hidden&&D.page!=="box"&&D.page!=="boxmaker"&&D.page!=="models"&&D.page!=="meteo"&&D.page!=="home"&&D.page!=="radar")location.reload()},30*60*1000);
// Home: current conditions, alerts and the next 18 hours go stale. Coming back to a Home tab opened over 20 minutes ago reloads it.
if(D.page==="home"){const t0=Date.now();document.addEventListener("visibilitychange",()=>{if(!document.hidden&&Date.now()-t0>20*60*1000)location.reload()})}
