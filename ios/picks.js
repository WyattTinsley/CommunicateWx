// ---- Wyatt's app picks (Dec 25 2026). Like extras.js, this is only in the iPhone app and its test page; prepare.py puts it right after extras.js.

// ---- Follow my location: a place called "here" that moves with the phone. It is checked when the app opens or comes back, never in the background.
const spot=()=>new Promise((ok,no)=>navigator.geolocation?navigator.geolocation.getCurrentPosition(p=>ok(p.coords),no,{timeout:12000,maximumAge:0}):no());
let finding=0;async function locate(quiet,auto){if(finding)return;finding=1;try{if(!quiet)toast("Finding you…");let p;try{p=await spot()}catch(e){if(quiet)return;if(!e||e.code!==1)return toast("No location. Type your town instead.");
      try{localStorage.setItem("cwxapp1.asked","no")}catch(x){}toast("");if(!auto)return sheet("<h2>The app can't see your location</h2><p>If you turned location off for this app, turn it on in your phone's Settings. Or type your town instead.</p>");if(!S.mine.length&&!busy())draw(1);return}
    if(auto&&(S.mine.length||($("#q")||{}).value))return;                                       // a town was typed or picked while the question was up
    const la=+p.latitude.toFixed(3),lo=+p.longitude.toFixed(3),was=S.places.here,far=(a,b)=>Math.hypot(a-la,(b-lo)*Math.cos(la*Math.PI/180));if(quiet&&(!was||far(was.la,was.lo)<.04))return;
    let b=null;try{b=await townAt(la,lo)}catch(e){return quiet||toast("The town list didn't load. Try again.")}
    if(!b||b.d>1.5)return quiet||toast("The app covers the US and Canada for now.");
    const first=!S.mine.length;if(LD.here)await LD.here.catch(()=>{});if(quiet&&!S.places.here)return;delete W.here;S.places.here={id:"here",n:b.x[0],st:b.x[1],la,lo};S.mine=["here",...S.mine.filter(i=>i!=="here")];if(S.mine.length>12)drop(S.mine.at(-1));save();
    if(quiet){if(!busy())draw(1);load("here").then(()=>{if(!busy())draw(1)})}else{go({city:"here",tab:"today",sub:"",q:""});if(first)hello();refresh()}}finally{finding=0}}
// a new phone is asked for its location once, right after the first screen is up (Wyatt, Dec 26 2026). A no leaves the town box, and it isn't asked again by itself.
setTimeout(()=>{if(S.mine.length)return;try{if(localStorage.getItem("cwxapp1.asked"))return;localStorage.setItem("cwxapp1.asked","1")}catch(e){return}locate(0,1)},900);
ACT.gps=()=>locate();const follow=()=>{if(S.places.here&&!document.hidden)locate(1)};document.addEventListener("visibilitychange",follow);setTimeout(follow,1500);
{const p=PG.places;PG.places=()=>p().replace(/(data-city="here"[\s\S]*?<span class="n">)/,`$1${ic("locate",16)} `)+(S.places.here?`<div class="pg" style="padding-top:0"><p class="mu">${ic("locate",14)} moves with you. It updates each time you open the app.</p></div>`:"")}

// ---- First open: after the first town, one screen with the choices people look for later
const hello=()=>{let seen=1;try{seen=localStorage.getItem("cwxapp1.hello");localStorage.setItem("cwxapp1.hello","1")}catch(e){}if(!seen)go({sub:"setup"})};
{const a=add;add=(...v)=>{const first=!S.mine.length;a(...v);if(first)hello()}}
const deg=()=>almRow("sun","","Celsius",`Now showing ${S.c?"°C":"°F"}`,S.c,"c"),txt=()=>almRow("eye","","Bigger text","Easier to read",S.big,"big");
PG.setup=()=>{const c=S.places[S.city];return head("You're all set",c?`${esc(c.n)}, ${c.st}`:"")+`<div class="pg"><section class="card" style="padding:14px 16px 4px"><h2>Before you start</h2>${almRow("bell","y","Alerts on this phone","Warnings, and rain or snow starting soon",ALM.on,"almon")}${deg()}${txt()}</section><button class="btn" data-tab="today">See my weather</button><p class="mu">You can change all of this later in More, then Settings.</p></div>`};

// ---- A fuller Today: wind or rain in the hourly strip, and how much rain and snow is coming (the weather service's own amounts)
let strip="rain";ACT.stripr=()=>{strip="rain";draw(1)};ACT.stripw=()=>{strip="wind";draw(1)};
B.hours=c=>`<section class="card"><div class="sp"><h2>Hour by hour</h2><span class="chips seg"><button data-act="stripr" aria-pressed="${strip==="rain"}">Rain</button><button data-act="stripw" aria-pressed="${strip==="wind"}">Wind</button></span></div><div class="hs" tabindex="0" aria-label="Hourly forecast">${c.h.slice(0,36).map((h,i)=>`<div class="hr"><span>${i?hr(h[0],c.tz):"Now"}</span>${wx(i?kind(h[5],h[6]):nowKind(c),32)}<b>${T(i?h[1]:cur(c))}</b><em>${strip==="wind"?`${h[4]} ${h[3]}`:h[2]+"%"}</em></div>`).join("")}</div>${strip==="wind"?'<p class="mu" style="margin:8px 0 0">Wind in mph, and where it blows from</p>':""}</section>`+(S.hide.includes("ahead")?"":B.ahead(c));
BLK.splice(3,0,["ahead","Rain and snow coming"]);
const AHEAD={},H36=36e5;
const span=s=>{const[a,d]=s.split("/"),m=/^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?$/.exec(d)||[];return[Date.parse(a),Date.parse(a)+((+m[1]||0)*24+(+m[2]||0)+(+m[3]||0)/60)*H36]};
// millimetres that fall between two times; null when the forecast doesn't reach that far
const fall=(g,a,b)=>{const V=(g&&g.values||[]).map(v=>[...span(v.validTime),v.value||0]);if(!V.length||Math.max(...V.map(v=>v[1]))<b)return null;return V.reduce((s,[x,y,v])=>s+v*Math.max(0,Math.min(y,b)-Math.max(x,a))/(y-x),0)};
async function aheadLoad(){const id=S.city,c=W[id];if(!ok(c)||!c.pt||AHEAD[id]&&AHEAD[id].k===c.la+","+c.lo&&(AHEAD[id].busy||Date.now()-AHEAD[id].at<H36))return;const k=c.la+","+c.lo,old=AHEAD[id]&&AHEAD[id].k===k?AHEAD[id]:{};AHEAD[id]={...old,k,busy:1,at:Date.now()};
  try{const p=(await twice(c.pt.forecast.replace(/\/forecast$/,""))).properties,n=Date.now(),D=[[n,n+24*H36],[n+24*H36,n+48*H36]].map(([a,b])=>({q:fall(p.quantitativePrecipitation,a,b),s:fall(p.snowfallAmount,a,b),i:fall(p.iceAccumulation,a,b)}));AHEAD[id]={k,at:n,D,p}}
  catch(e){console.warn("amounts:",e.message);AHEAD[id]={...old,k,at:Date.now()-55*6e4,bad:1}}if(id===S.city&&!busy())draw(1)}
B.ahead=c=>{const A=AHEAD[c.id];if(!A||!A.D||A.k!==c.la+","+c.lo||A.D[0].q==null)return"";const u=mm=>S.c?mm<1?"under 1 mm":mm>=20?`${Math.round(mm/10)} cm`:`${Math.round(mm)} mm`:mm<2.54?"under 0.1 in":`${(mm/25.4).toFixed(1)} in`;
  // the hourly words say it all falls as snow: never call a light amount "rain" then
  const allSnow=i=>{const a=A.at+i*24*H36,w=c.h.filter(h=>{const t=Date.parse(h[0]);return t>=a-H36&&t<a+24*H36}).map(h=>h[5]).join(" ");return/snow|flurr/i.test(w)&&!/rain|drizzle|shower/i.test(w.replace(/snow showers?/gi,"snow"))};
  const line=d=>[d.s>=.25?["snow",`${u(d.s)} of snow`]:0,d.i>=.25?["snow",`${u(d.i)} of ice`]:0,d.q>=.25&&!(d.s>=.25&&d.s>d.q*5)?["drop",d.s>=.25||!allSnow(A.D.indexOf(d))?`${u(d.q)} of ${d.s>=.25?"rain and melted snow":"rain"}`:d.q<2.54?"Light snow":`${u(d.q)} of melted snow`]:0].filter(Boolean),row=(t,d)=>{const L=line(d);return`<div class="sp" style="min-height:40px"><b>${t}</b><span style="text-align:right">${L.map(l=>l[1]).join("<br>")||'<span class="mu">Dry</span>'}</span></div>`};
  const two=A.D[1].q!=null;return`<section class="card" style="padding-bottom:8px"><h2>Rain and snow coming</h2>${!line(A.D[0]).length&&(!two||!line(A.D[1]).length)?`<p style="margin:0 0 8px">None expected in the next ${two?"2 days":"24 hours"}.</p>`:row("Next 24 hours",A.D[0])+(two?row("24 to 48 hours",A.D[1]):"")}</section>`};
{const t=PG.today;today=()=>{aheadLoad();return t()};PG.today=today}

// ---- Radar for one thumb: jump buttons above the slider
const JUMP=[["Now",0],["3 hr",3],["12 hr",12],["24 hr",24]];
{const r=PG.radar;PG.radar=()=>r().replace('<div id="tl">',`$&<div class="chips hop" role="group" aria-label="Jump to a time">${JUMP.map(([t],i)=>`<button data-act="jump${i}"${i?` aria-label="${t} ahead"`:""}>${i?"+":""}${t}</button>`).join("")}</div>`)}
JUMP.forEach(([,h],i)=>ACT["jump"+i]=()=>{const m=M;if(!m||!m.fr.length)return;pause();if(!h)return seek(m.now);const t=Date.now()+h*H36;if(m.fr.at(-1).k!=="f"||m.fr.at(-1).t<t)return toast(S.mode==="sat"?"Satellite only shows the past":"That hour isn't in yet");seek(posAt(m,t))});

// ---- No signal: say so at once, and catch up when it comes back
{const a=B.alert;B.alert=c=>(navigator.onLine===false?`<section class="card"><b>No signal.</b> <span class="mu">This is the last weather your phone saved, from ${ago(c)}. New warnings can't come in.</span></section>`:"")+a(c)}
addEventListener("offline",()=>{if(!busy())draw(1)});addEventListener("online",()=>{if(S.city)refresh(1);if(M)frames();follow()});
{const f=frames;frames=async x=>{const m=M;await f(x);if(M===m&&m&&navigator.onLine===false)$("#ms").textContent="No signal. Radar needs the internet."}}

// ---- Follows the iPhone's own text size until "Bigger text" is changed by hand
try{const e=document.createElement("span");e.style.font="-apple-system-body";document.body.append(e);const px=e.style.font?parseFloat(getComputedStyle(e).fontSize):17;e.remove();if(localStorage.getItem("cwxapp1.text")!==String(px)){if(px>=20)S.big=true;localStorage.setItem("cwxapp1.text",px);save()}}catch(e){}

// ---- Backup without an account, and deleting everything
const backup=()=>JSON.stringify({app:"CommunicateWeather",v:1,at:new Date().toISOString(),s:Object.fromEntries(["dark","hide","kit","wins","act","big","c","city","mine","places"].map(k=>[k,S[k]])),a:(({soon,types,more,quiet,from,to,off,daily,dhour,shift})=>({soon,types,more,quiet,from,to,off,daily,dhour,shift}))(ALM)},null,1);
// a file can come from anywhere, so only known things with the right shape are taken
function restore(t){const o=JSON.parse(t);if(!o||o.app!=="CommunicateWeather"||!o.s)throw Error("not a backup");const s=o.s,a=o.a||{},P={},yes=v=>v===true,hour=(v,d)=>Number.isInteger(v)&&v>=0&&v<24?v:d;
  for(const i of Array.isArray(s.mine)?s.mine.slice(0,12):[]){const p=typeof i==="string"&&/^[a-z0-9-]+$/.test(i)&&Object.hasOwn(s.places||{},i)&&s.places[i];if(p&&typeof p.n==="string"&&/^[A-Z]{2}$/.test(p.st)&&Math.abs(p.la)<=90&&Math.abs(p.lo)<=180)P[i]={id:i,n:p.n.slice(0,60),st:p.st,la:+p.la,lo:+p.lo}}
  const mine=Object.keys(P),keep=(L,f)=>Array.isArray(L)?L.filter(f):[];if(!mine.length)throw Error("no places");
  Object.assign(S,{places:P,mine,city:P[s.city]?s.city:mine[0],dark:typeof s.dark==="boolean"?s.dark:null,big:yes(s.big),c:yes(s.c),hide:keep(s.hide,k=>BLK.some(b=>b[0]===k)),kit:keep(s.kit,k=>/^\d-\d$/.test(k)),act:Object.hasOwn(ACTS,s.act)?s.act:"Cookout",wins:[0,1].map(i=>Math.max(0,parseInt((s.wins||[])[i])||0))});
  Object.assign(ALM,{soon:a.soon!==false,more:a.more!==false,quiet:yes(a.quiet),types:Array.isArray(a.types)?a.types.filter(k=>KINDS.some(x=>x[0]===k)):ALM.types,daily:yes(a.daily),shift:yes(a.shift),dhour:hour(a.dhour,7),from:hour(a.from,22),to:hour(a.to,7),off:keep(a.off,i=>P[i])});almKeep();save()}
ACT.backup=async()=>{const t=backup(),n="CommunicateWeather backup.json";if(!window.cwxTest)return native("file",JSON.stringify({n,t})).catch(()=>toast("The backup didn't save. Try again."));const u=URL.createObjectURL(new Blob([t],{type:"application/json"})),l=document.createElement("a");l.href=u;l.download=n;l.click();setTimeout(()=>URL.revokeObjectURL(u),5e3)};
document.addEventListener("change",async e=>{if(e.target.id!=="bk")return;const f=e.target.files[0];if(!f)return;try{if(f.size>2e5)throw Error("too big");restore(await f.text());draw();toast("Your places and settings are back");refresh(1)}catch(x){toast("That file isn't a CommunicateWeather backup.")}});
ACT.wipe=()=>sheet(`<h2>Delete everything?</h2><p>This removes your places, settings and alerts from this phone, and takes your phone off the alert server. It can't be undone.</p><button class="btn" data-act="wipeyes">Delete everything</button>`);
ACT.wipeyes=async()=>{close();if(ALM.token||ALM.sent)try{await native("remove",JSON.stringify({token:ALM.token}))}catch(e){return toast("The alert server didn't answer, so nothing was deleted. Try again.")}
  clearTimeout(almT);ALM.on=false;ALM.sent=ALM.token="";try{for(const k of Object.keys(localStorage))if(/^cwxapp1/.test(k)&&k!=="cwxapp1.added")localStorage.removeItem(k)}catch(e){}native("town","{}").catch(()=>{});location.reload()};
ICONS.save='<path d="M12 4v11M7 10l5 5 5-5M5 20h14"></path>';ICONS.trash='<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"></path>';
const doRow=(act,i,cl,t,s)=>`<button class="row" data-act="${act}"><i class="ti ${cl}" style="font-style:normal">${ic(i)}</i><span><b>${t}</b><small>${s}</small></span>${ic("chev",20)}</button>`;
{const s=PG.settings;PG.settings=()=>s().replace(/<\/div>$/,`<section class="card" style="padding:4px 16px">${doRow("backup","save","b","Save a backup","Your places and settings in one file, no account")}<label class="row"><span class="ti g">${ic("check")}</span><span><b>Restore a backup</b><small>Pick the file you saved</small></span>${ic("chev",20)}<input id="bk" type="file" accept=".json,application/json" class="vh"></label>${doRow("wipe","trash","r","Delete my data","From this phone and the alert server")}</section></div>`)}

// ---- Storm timer on the Lock Screen: counts down to a warning's end, or to when rain or snow should start. The person starts it.
const TIM={};try{Object.assign(TIM,JSON.parse(localStorage.getItem("cwxapp1.timer")||"{}"))}catch(e){}
let ask=null;const timerB=(o,t)=>{const h=(o.end-Date.now())/H36;ask=h>.03&&h<8?o:null;return ask?`<button class="btn" data-act="timer" style="margin:4px 0 12px">${ic("bell",20)}${t}</button>`:""};
ACT.timer=async()=>{const o=ask;if(!o)return;if(window.cwxTest)return toast("The timer only runs in the iPhone app");try{await native("timer",JSON.stringify(o));TIM.id=o.id;TIM.end=o.end;try{localStorage.setItem("cwxapp1.timer",JSON.stringify(TIM))}catch(e){}toast("The timer is on your Lock Screen")}catch(e){toast("Turn on Live Activities for this app in your iPhone's Settings.")}};
{const o=openAlert;openAlert=v=>{o(v);const[id,i,raw]=v.split("|"),c=by(id),a=raw?c.a[i]:listAlerts(c)[i];if(!a||!a.x||!/Warning/.test(a.e))return;const b=timerB({id:`${id}|${a.e}`,title:a.e,town:`${c.n}, ${c.st}`,label:"Ends in",done:"This warning's time is up",end:Date.parse(a.x)},"Timer on my Lock Screen"),h=$("#sheet h2");if(b)(h.nextElementSibling||h).insertAdjacentHTML("afterend",b)}}
{const n=PG.next2;PG.next2=()=>{const c=city(),h=n();if(!ok(c)||!c.q)return h;const k=c.q.findIndex(x=>x&&x[0]>0),t=two(c);if(k<1||t.off)return h;const b=timerB({id:`${c.id}|start`,title:`${low(c.q[k][1])} on the way`,town:`${c.n}, ${c.st}`,label:"Starts in",done:"Should be starting now",end:Date.parse(c.q0)+k*9e5},"Timer on my Lock Screen");return h.replace('<div class="pg">','<div class="pg">'+b)}}
// a warning that was cancelled or changed takes its timer down the next time the app has fresh alerts
function timers(){if(!TIM.id||window.cwxTest)return;const[id,e]=TIM.id.split("|"),c=W[id];let keep=Date.now()<TIM.end;if(keep&&e!=="start"){if(c&&(c.aerr||!c.aat))return;keep=!!c&&(c.a||[]).some(a=>a.e===e)}if(keep&&!c&&!S.places[id])keep=false;native("timers",keep?TIM.id:"").catch(()=>{});if(!keep){delete TIM.id;try{localStorage.removeItem("cwxapp1.timer")}catch(e){}}}
{const l=load1;load1=async id=>{const c=await l(id);timers();return c}}
