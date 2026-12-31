/* Pricing (pricing.html): what CommunicateWeather makes for businesses and trips, with the tools working on the visitor's own town.
   Payments are Stripe payment links in pricing.html; the email buttons send us the setup. The forecast and the work-hour rules are in workday.js, the website weather is mybox.html. */
window.pricingPage=function(){
const MAIL="CommunicateWx@gmail.com",SITE="https://communicatewx.com/",$=id=>document.getElementById(id);
// ---- Plus: the price, and tomorrow's map from our own model (one of its free days)
const pay=y=>{$("ppM").setAttribute("aria-pressed",String(!y));$("ppY").setAttribute("aria-pressed",String(y));$("ppP").textContent=y?"$29.99":"$4.99";$("ppPer").textContent=y?"a year":"a month";$("ppNote").textContent=y?"About $2.50 a month. Renews every year until you cancel.":"Renews every month until you cancel."};$("ppM").onclick=()=>pay(false);$("ppY").onclick=()=>pay(true);
fetch("plus.json").then(r=>r.json()).then(c=>{if(c.on!==true){$("ppBuy").textContent="Opens soon";$("ppBuy").removeAttribute("href")}}).catch(()=>{});
fetch("https://maps.communicatewx.com/aimodel/live.json?t="+Math.floor(Date.now()/3e5)).then(r=>r.json()).then(L=>{const m=L.models.find(x=>x.id==="cwxai");return hpThumb(m,"conus","ptype",24)}).then(u=>{if(!u)return;const i=$("ppMap");i.src=u;i.alt="Precipitation type map of the United States from the newest CommunicateWeather One run";i.hidden=false}).catch(()=>{});
const TRADE={roof:["Roofing",30,30,40,"roofing"],paint:["Painting",20,20,45,"painting"],concrete:["Concrete",30,30,40,"concrete"],land:["Landscaping",40,30,35,"landscaping"],tree:["Tree work",40,25,25,"tree work"],patio:["Patio dining",20,20,55,"the patio"],golf:["Golf",40,25,40,"golf"]};
const keep=(k,v)=>{try{if(v===undefined)return JSON.parse(localStorage.getItem(k)||"null");localStorage.setItem(k,JSON.stringify(v))}catch(e){return null}};
const own=PLACE.get(),S={p:own&&own.lat!=null&&own.n?{n:own.n,st:own.st,lat:own.lat,lon:own.lon}:{n:"Hampton",st:"VA",lat:37.03,lon:-76.35},mine:!!(own&&own.n),trade:"roof",from:7,to:18,...{rain:30,wind:30,cold:40}};
const old=keep("cwx.work");if(old&&TRADE[old.trade])for(const k of["trade","from","to","rain","wind","cold"])if(old[k]!=null)S[k]=old[k];
let F=null,turn=0;
const place=()=>`${S.p.n}, ${S.p.st}`,fmtDay=(d,o={weekday:"long"})=>new Date(d+"T12:00:00Z").toLocaleDateString("en-US",{timeZone:"UTC",...o});
const stamp=ms=>new Date(ms).toLocaleString("en-US",{timeZone:F.tz,month:"long",day:"numeric",hour:"numeric",minute:"2-digit",timeZoneName:"short"});
const mail=(subject,body)=>`mailto:${MAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
const WHY={rain:"rain chance",wind:"wind",cold:"cold",storms:"storms",missing:"no forecast"};
const max=(a,f)=>Math.max(...a.map(f).filter(v=>v!=null)),min=(a,f)=>Math.min(...a.map(f).filter(v=>v!=null));

// ---- the town, shared by all three tools
const inp=$("prTown"),sug=$("prSug"),msg=$("prMsg");let opts=[],act=-1,tm;
const hide=()=>{sug.hidden=true;inp.setAttribute("aria-expanded","false");inp.removeAttribute("aria-activedescendant");act=-1};
function pick(n,st,lat,lon){S.p={n,st,lat,lon};S.mine=true;inp.value="";hide();msg.textContent="";run()}
async function find(go){const q=inp.value.trim();if(q.length<2){hide();if(go)msg.textContent="Type your town, like Hampton, VA, or a 5-digit ZIP code.";return}
  try{if(/^\d+$/.test(q)){hide();if(q.length<5)return;ZIPS=ZIPS||await WD.J("zips.json",1);const Z=ZIPS[q];if(Z)return pick(Z[2],Z[3],Z[0]/100,Z[1]/100);msg.textContent="That ZIP code isn't in our list. Try the town's name.";return}
    const P=await loadPlaces();if(inp.value.trim()!==q)return;opts=placeMatches(P,q).filter(r=>ST_NAMES[r[1]]);}catch(e){msg.textContent="The town list didn't load. Please try again in a minute.";return}
  if(go&&opts.length){const r=opts[Math.max(act,0)];return pick(r[0],r[1],r[2]/100,r[3]/100)}
  act=-1;msg.textContent=opts.length?"":"No US town by that name. Try a ZIP code.";if(!opts.length)return hide();
  sug.replaceChildren(...opts.map((r,i)=>h("div",{class:"pr-opt",role:"option",id:"prOpt"+i,"aria-selected":"false",onpointerdown(e){e.preventDefault()},onclick(){pick(r[0],r[1],r[2]/100,r[3]/100)}},[h("b",{text:r[0]}),`, ${r[1]}`])));sug.hidden=false;inp.setAttribute("aria-expanded","true")}
inp.oninput=()=>{clearTimeout(tm);tm=setTimeout(()=>find(false),130)};inp.onblur=()=>setTimeout(hide,150);
inp.onkeydown=e=>{if(e.key==="Escape")hide();else if(e.key==="Enter"){e.preventDefault();clearTimeout(tm);find(true)}else if((e.key==="ArrowDown"||e.key==="ArrowUp")&&!sug.hidden){e.preventDefault();act=(act+(e.key==="ArrowDown"?1:-1)+opts.length)%opts.length;[...sug.children].forEach((c,i)=>c.setAttribute("aria-selected",String(i===act)));inp.setAttribute("aria-activedescendant","prOpt"+act)}};
$("prGo").onclick=()=>find(true);

// ---- the limits
const seg=$("prTrades");seg.replaceChildren(...Object.entries(TRADE).map(([k,t])=>h("button",{type:"button","data-k":k,text:t[0],onclick(){S.trade=k;[,S.rain,S.wind,S.cold]=t;limits()}})));
const STEP={rain:[5,0,95,v=>v+"%"],wind:[5,5,60,v=>v+" mph"],cold:[5,-10,75,v=>v+"°"]};
for(const b of document.querySelectorAll("[data-step]"))b.onclick=()=>{const[k,d]=b.dataset.step.split(" "),[s,lo,hi]=STEP[k];S[k]=Math.min(hi,Math.max(lo,S[k]+s*d));limits()};
const hours=(el,a,b,k)=>{el.replaceChildren(...Array.from({length:b-a+1},(_,i)=>h("option",{value:a+i,text:WD.hr(a+i)})));el.value=S[k];el.onchange=()=>{S[k]=+el.value;limits()}};
hours($("prFrom"),4,12,"from");hours($("prTo"),13,22,"to");
function limits(){keep("cwx.work",{trade:S.trade,from:S.from,to:S.to,rain:S.rain,wind:S.wind,cold:S.cold});
  for(const b of seg.children)b.setAttribute("aria-pressed",String(b.dataset.k===S.trade));for(const k in STEP)$("prV-"+k).textContent=STEP[k][3](S[k]);if(F)draw()}

// ---- the work days
const reasons=hs=>{const n={};for(const x of hs)if(x.why)n[x.why]=(n[x.why]||0)+1;return Object.keys(n).sort((a,b)=>n[b]-n[a])};
const bad=(w,hs)=>w==="rain"?`${max(hs.filter(x=>x.why==="rain"),x=>x.rain)}% rain chance`:w==="wind"?`gusts to ${max(hs.filter(x=>x.why==="wind"),WD.blow)} mph`:w==="cold"?`as cold as ${min(hs.filter(x=>x.why==="cold"),x=>x.temp)}°`:w==="storms"?"thunderstorms possible":"part of the forecast is missing";
const verdict=d=>!d.good.length?"No hours fit":d.good.length===1&&d.good[0][0]===d.hs[0].h&&d.good[0][1]===S.to?(d.part?`Good from now to ${WD.hr(S.to)}`:"Good all day"):`Good ${WD.say(d.good)}`;
const nice=d=>{const r=reasons(d.hs);return r.length?`${d.good.length?"The other hours: ":""}${r.map(w=>bad(w,d.hs)).join(", ")}`:`${min(d.hs,x=>x.temp)}° to ${max(d.hs,x=>x.temp)}°, rain chance ${max(d.hs,x=>x.rain)}% at most, gusts to ${max(d.hs,WD.blow)} mph`};
const cap=s=>s[0].toUpperCase()+s.slice(1);
function draw(){const D=WD.days(F,S),box=$("prDays"),open=new Set([...box.querySelectorAll("details[open]")].map(x=>x.dataset.day));
  $("prWhere").textContent=`${cap(TRADE[S.trade][4])} hours in ${place()}`;
  box.replaceChildren(...D.map(d=>h("details",{class:"pr-day","data-day":d.day,open:open.has(d.day)},[
    h("summary",{},[h("span",{class:"pr-dn"},[h("b",{text:fmtDay(d.day)}),h("small",{text:fmtDay(d.day,{month:"short",day:"numeric"})})]),
      h("span",{class:"pr-dv"},[h("b",{text:verdict(d)}),h("small",{text:cap(nice(d))})]),
      h("span",{class:"pr-bar","aria-hidden":"true"},d.hs.map(x=>{const i=h("i",{class:x.why?"":"on"});return i}))]),
    h("div",{class:"pr-tw"},[h("table",{},[h("thead",{},[h("tr",{},["Hour","Temp","Rain","Gusts",""].map(t=>h("th",{scope:"col",text:t})))]),
      h("tbody",{},d.hs.map(x=>h("tr",{class:x.why?"":"on"},[h("th",{scope:"row",text:WD.hr(x.h)}),h("td",{text:x.temp+"°"}),h("td",{text:x.rain==null?"–":x.rain+"%"}),h("td",{text:WD.blow(x)==null?"–":WD.blow(x)+" mph"}),h("td",{text:x.why?cap(x.why==="missing"?"no data":x.why==="cold"?"too cold":x.why==="wind"?"too windy":x.why):"Good"})])))])])])));
  $("prSrc").textContent=`National Weather Service hourly forecast for ${place()}, updated ${stamp(F.updated)}. Yellow hours fit your limits.${F.hours.every(x=>x.gust==null)?" Gusts are missing right now, so this uses the steady wind.":""}`;
  letter(D)}

// ---- the morning email, written from the same numbers. The first day is the next one with a whole work day ahead.
function letter(D){const d=D.find(x=>!x.part)||D[0];if(!d)return;const i=D.indexOf(d),good=WD.say(d.good),job=TRADE[S.trade][4];
  const sub=d.good.length?`${fmtDay(d.day)}: ${verdict(d).toLowerCase().replace(/\b(am|pm)\b/g,x=>x.toUpperCase())} for ${job}`:`${fmtDay(d.day)}: no good hours for ${job}`;
  const L=["Good morning,","",`${fmtDay(d.day,{weekday:"long",month:"long",day:"numeric"})}, ${place()}`,d.good.length?`Hours that fit your limits: ${good}.`:"No hours fit your limits.",
    ...reasons(d.hs).map(w=>{const hs=d.hs.filter(x=>x.why===w);return`${WD.say(WD.spans(hs.map(x=>x.h)))}: ${bad(w,hs)}.`}),
    `During the work day: ${min(d.hs,x=>x.temp)}° to ${max(d.hs,x=>x.temp)}°, rain chance up to ${max(d.hs,x=>x.rain)}%, gusts up to ${max(d.hs,WD.blow)} mph.`,"","The days after",
    ...D.slice(i+1,i+5).map(x=>`${fmtDay(x.day)}: ${verdict(x)}${x.good.length&&!reasons(x.hs).length?"":`. ${x.good.length?"Other hours: ":""}${reasons(x.hs).map(w=>bad(w,x.hs)).join(", ")}.`}`),"",
    `Your limits: rain chance ${S.rain}%, gusts ${S.wind} mph, ${S.cold}° or warmer, ${WD.hr(S.from)} to ${WD.hr(S.to)}.`,`Source: National Weather Service, updated ${stamp(F.updated)}. For planning only. Follow official warnings.`];
  $("prSub").textContent=sub;$("prMail").textContent=L.join("\n");
  $("prAsk").href=mail(`Business setup for ${place()}`,`Hi, here is my setup for the Business plan.\n\nBusiness name:\nWork: ${TRADE[S.trade][0]}\nAddress or town: ${place()}\nSend it to these emails:\n\nMy limits: rain chance ${S.rain}%, gusts ${S.wind} mph, ${S.cold} degrees or warmer, ${WD.hr(S.from)} to ${WD.hr(S.to)}`)}
$("prCopy").onclick=async()=>{const t=`${$("prSub").textContent}\n\n${$("prMail").textContent}`,o=$("prSay");try{await navigator.clipboard.writeText(t);o.textContent="Copied."}catch(e){o.textContent="Your browser blocked copying. Select the email and copy it by hand."}};

// ---- our own short-range model next to the Weather Service, tomorrow's work hours at the nearest airport
async function second(me){const box=$("prTwo");box.hidden=true;try{
  const m=(await WD.J("https://maps.communicatewx.com/aimodel-hr/live.json?t="+Math.floor(Date.now()/3e5),1)).models[0];if(!m||Date.now()-Date.parse(m.run+"Z")>24*36e5)return;
  const s=await WD.J(`${m.mbase}/${S.p.st}.json`,1),a=nearPoint(Object.values(s.airports),S.p.lat,S.p.lon);if(!a||a.mi>25||me!==turn)return;
  const at=new Map(),R=Date.parse(m.run+"Z"),V=a.a.v.t2m;      // every hour at first, then every 3 hours: a straight line in between
  s.hours.forEach((x,i)=>{if(V[i]==null)return;const p=s.hours[i-1],n=i&&V[i-1]!=null&&x-p<=3?x-p:1;for(let k=0;k<n;k++)at.set(R+(x-k)*36e5,k?V[i]+(V[i-1]-V[i])*k/n:V[i])});
  const d=WD.days(F,{...S,from:7,to:18}).find(x=>!x.part);if(!d)return;
  const two=d.hs.map(x=>[x.temp,at.get(x.ms)]);if(two.some(x=>x[1]==null))return;const nws=Math.max(...two.map(x=>x[0])),ours=Math.round(Math.max(...two.map(x=>x[1]))),gap=Math.abs(nws-ours);
  box.replaceChildren(h("h3",{text:gap<=3?`${fmtDay(d.day)}: both forecasts are close`:`${fmtDay(d.day)}: the forecasts don't agree yet`}),
    h("div",{class:"pr-vs"},[["National Weather Service",nws],["Our short-range AI model",ours]].map(([t,v])=>h("div",{},[h("span",{text:t}),h("b",{text:v+"°"}),h("small",{text:"warmest, 7 AM to 6 PM"})]))),
    h("p",{class:"note",text:`${gap<=3?`They are ${gap?`${gap}° apart`:"the same"}, which is a good sign.`:`They are ${gap}° apart, so check again in the morning.`} Our model is for ${a.a.n}, ${Math.round(a.mi)} miles away. It is made from NOAA and ECMWF data, and it's still being tested. The hours above use only the Weather Service.`}));box.hidden=false}catch(e){console.warn("second forecast:",e)}}

async function run(){const me=++turn;F=null;$("prNow").textContent=S.mine?place():`${place()} (an example until you pick your town)`;$("prDays").replaceChildren(h("p",{class:"note",text:"Loading the forecast…"}));$("prAlert").hidden=$("prTwo").hidden=true;$("prSrc").textContent=$("prSub").textContent="";$("prMail").textContent="Loading the forecast…";box();
  WD.alerts(S.p.lat,S.p.lon).then(A=>{if(me!==turn||!A.length)return;$("prAlert").textContent=`Active now from the National Weather Service: ${A.join(", ")}. Read it before you plan any work.`;$("prAlert").hidden=false}).catch(()=>{if(me===turn){$("prAlert").textContent="Weather Service alerts didn't load. Check weather.gov before you plan any work.";$("prAlert").hidden=false}});
  try{const f=await WD.load(S.p.lat,S.p.lon);if(me!==turn)return;F=f}catch(e){if(me!==turn)return;const t="The Weather Service forecast didn't load.";$("prMail").textContent=t;$("prDays").replaceChildren(h("p",{class:"note",text:t+" It's usually back within a minute."}),h("button",{class:"pr-b2",type:"button",text:"Try again",onclick:run}));return}
  draw();second(me)}

// ---- the weather for their own website
const W={name:$("wbName"),color:$("wbColor"),deal:$("wbDeal"),at:$("wbAt"),sign:$("wbSign"),from:$("wbFrom"),to:$("wbTo")};let bt;
const days=[...document.querySelectorAll("[name=wbDay]")];
for(const[el,a,b,v]of[[W.from,5,12,10],[W.to,13,23,18]]){el.replaceChildren(...Array.from({length:b-a+1},(_,i)=>h("option",{value:a+i,text:WD.hr(a+i)})));el.value=v}
function box(){$("wbHours").hidden=!W.sign.checked;$("wbDealAt").hidden=!W.deal.value.trim();
  const q=new URLSearchParams({lat:S.p.lat.toFixed(3),lon:S.p.lon.toFixed(3),town:place(),color:W.color.value});const n=W.name.value.trim();if(n)q.set("name",n);if(W.deal.value.trim()){q.set("deal",W.deal.value.trim());q.set("at",W.at.value)}
  if(W.sign.checked){q.set("open",W.from.value);q.set("close",W.to.value);q.set("days",days.filter(x=>x.checked).map(x=>x.value).join(""))}
  const u="mybox.html?"+q;if($("wbFrame").getAttribute("src")!==u)$("wbFrame").src=u;
  $("wbAsk").href=mail(`Website weather for ${n||place()}`,`Hi, here is my setup for the website weather.\n\nMy website:\nMy setup: ${SITE}${u}`)}
// the preview is our own page, so the frame can be exactly as tall as what's in it
$("wbFrame").onload=()=>{const m=$("wbFrame").contentDocument.getElementById("my"),fit=()=>{$("wbFrame").style.height=m.offsetHeight+2+"px"};if(m){fit();new ResizeObserver(fit).observe(m)}};
for(const e of[...Object.values(W),...days])e.addEventListener("input",()=>{clearTimeout(bt);bt=setTimeout(box,350)});
limits();run();
};
