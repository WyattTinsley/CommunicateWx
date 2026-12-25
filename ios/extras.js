// ---- only in the iPhone app: prepare.py puts this file at the end of phone.js, inside its block, so it can use everything in there.
const native=(k,v="")=>window.webkit&&webkit.messageHandlers.native?webkit.messageHandlers.native.postMessage({k,v}):Promise.reject(Error("not in the app"));
const MAPS="/_maps",runAt=t=>Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10)),pctl=(L,p)=>{const s=[...L].sort((a,b)=>a-b),x=(s.length-1)*p,i=Math.floor(x);return s[i]+((s[i+1]??s[i])-s[i])*(x-i)};
let MAN=null,manAt=0;
const manifest=()=>MAN&&Date.now()-manAt<10*6e4?MAN:(manAt=Date.now(),MAN=J("https://communicatewx.com/data/manifest.json").then(j=>j.models).catch(e=>{MAN=null;throw e}));

// ---- How sure is the forecast? Every run of three ensembles (about 120) at the nearest big airport, scored the way My Forecast on the website does it.
const ENSM=["eps","aifsens","geps"];
async function sureFor(c){const ms=(await manifest()).filter(m=>ENSM.includes(m.id)&&m.ensmeteo),D={},dk=t=>new Date(t).toLocaleDateString("en-CA",{timeZone:c.tz}),now=Date.now();let used=0,town="";
  await Promise.all(ms.map(async m=>{try{const T=m.ensmeteo.tag,at=`${MAPS}/ens/${m.id}/${T}/`,X=await J(at+"index.json");let b=null;
    for(const s of X.states)for(const a of s.airports){const d=Math.hypot(a.lat-c.la,(a.lon-c.lo)*Math.cos(c.la*Math.PI/180));if(!b||d<b.d)b={d,a,st:s.st}}
    if(!b||b.d>1.1)return;const[t,q,s]=await Promise.all(["t2m","apcp","snow"].map(v=>J(`${at}${b.st}/${v}.json`))),r0=runAt(T);town=b.a.n;
    const each=(X,k,shift,f)=>{const o={};(X.ap[b.a.id]||[]).forEach((row,mi)=>row.forEach((v,i)=>{const t=r0+X.hours[i]*36e5;if(v==null||t<=now||shift&&!X.hours[i])return;const y=o[dk(t-shift)]??={};y[mi]=f(y[mi],v/X.scale)}));for(const y in o)((D[y]??={t:[],q:[],s:[]})[k]).push(...Object.values(o[y]))};
    each(t,"t",0,(a,v)=>Math.max(a??-999,v));each(q,"q",108e5,(a,v)=>(a||0)+v);each(s,"s",108e5,(a,v)=>(a||0)+v);used+=m.ensmeteo.n}catch(e){console.warn("how sure:",m.id,e.message)}}));
  if(!used)throw Error("no ensembles");
  const days=weekD(c).map(([p],i)=>{const x=D[dk(p[6])];if(!x||x.t.length<20||x.q.length<20)return null;const lo=pctl(x.t,.1),hi=pctl(x.t,.9),wet=x.q.filter(v=>v>=.01).length/x.q.length,q1=pctl(x.q,.1),q9=pctl(x.q,.9),s1=x.s.length?pctl(x.s,.1):0,s9=x.s.length?pctl(x.s,.9):0;
    let n=hi-lo>12?2:hi-lo>6?1:0;n+=wet>.3&&wet<.7?2:wet>.15&&wet<.85?1:0;if(q9-q1>1)n++;if(s9-s1>4)n++;if(i>=5)n=Math.max(n,2);
    return{p,lo,hi,wet,s1,s9,lv:n<=1?0:n<=2?1:2}}).filter(Boolean);
  if(!days.length)throw Error("no days");return{days,used,town,at:now}}
const SURE=[["Very sure","g","The models agree"],["Fairly sure","y","Some models differ"],["Not sure yet","r","The models are far apart"]];
const HOW={};   // by place id
async function sureLoad(){const c=city(),id=S.city;if(!ok(c)||HOW[id]&&(HOW[id].busy||Date.now()-HOW[id].at<36e5))return;const old=HOW[id];HOW[id]={...old,busy:1,at:Date.now()};
  try{HOW[id]=await sureFor(c)}catch(e){console.warn("how sure:",e.message);HOW[id]={...old,busy:0,at:Date.now()-33e5,bad:1}}if(id===S.city&&!busy())draw(1)}
const dots=l=>`<span class="dots ${SURE[l][1]}" aria-hidden="true">${[0,1,2].map(i=>`<i${i<3-l?"":' class="o"'}></i>`).join("")}</span>`;
B.sure=c=>{const h=HOW[c.id];if(!h||!h.days)return"";const d=h.days[0],off=h.days.find(x=>x.lv===2);return`<button class="card tapc" data-sub="sure"><h2>How sure is the forecast?</h2><span class="sp"><span><b>${SURE[d.lv][0]} about ${dl(c,d.p)==="Today"?"today":dl(c,d.p)}</b><br><span class="mu">${off&&off!==d?`Less sure from ${dl(c,off.p)} on`:SURE[d.lv][2]}</span></span>${dots(d.lv)}</span></button>`};
PG.sure=()=>{const c=city(),h=HOW[S.city],hd=head("How sure is it?",`${esc(c.n)}, ${c.st}`,"today");if(!h||!h.days)return hd+`<div class="pg"><section class="card"><p style="margin:0">${h&&h.bad?"The model runs didn't load. Try again in a few minutes.":"Reading the model runs…"}</p></section></div>`;
  const rng=(a,b)=>{const x=T(a),y=T(b);return x===y?`about ${x}`:`${x} to ${y}`},inch=v=>v<.95?"under 1":Math.round(v);
  return hd+`<div class="pg"><section class="card" style="padding-bottom:6px">${h.days.map(d=>`<div class="row sure"><b style="flex:none;width:58px">${dl(c,d.p)}</b><span style="flex:1"><b>${SURE[d.lv][0]}</b><small>Highs in the models: ${rng(d.lo,d.hi)}</small><small>${Math.round(d.wet*100)}% of them have rain or snow${d.s9>=1?`, snow ${inch(d.s1)} to ${inch(d.s9)} in`:""}</small></span>${dots(d.lv)}</div>`).join("")}</section>
  <p class="mu">Compares ${h.used} runs of the European, European AI and Canadian models near ${esc(h.town)}. When they agree, the forecast is more likely to be right. The ranges leave out the highest and lowest 10%. Model highs can differ a little from the official forecast.</p></div>`};
BLK.splice(4,0,["sure","How sure is it?"]);
{const b=today;today=()=>{sureLoad();return b()};PG.today=today;const p=put;B.week=(w=>c=>w(c)+(S.hide.includes("sure")?"":B.sure(c)))(B.week)}

// ---- Future radar: the HRRR model's own numbers from our map server, up to 48 hours ahead:
// every hour for the first 18, then every 3 hours. The newest run first, the last long run (00, 06, 12 or 18Z) after that.
async function gridAt(run,hh,id){const[file,o,n]=run.at[hh][id],r=await fetch(`${MAPS}/h/hrrr/${run.tag}/${file}.pk`,{headers:{Range:`bytes=${o}-${o+n-1}`}});if(!r.ok)throw Error("future radar "+r.status);let b=new Uint8Array(await r.arrayBuffer());if(r.status!==206)b=b.subarray(o,o+n);
  const d=new DataView(b.buffer,b.byteOffset),w=d.getUint16(4,true),h=d.getUint16(6,true),[west,north,dx,dy,off,sc]=[8,12,16,20,24,28].map(i=>d.getFloat32(i,true)),N=w*h,z=new Uint8Array(await new Response(new Blob([b.subarray(36)]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());
  const v=new Float32Array(N);for(let y=0,i=0;y<h;y++){let a=0;for(let x=0;x<w;x++,i++){a=a+(z[i]<<8|z[N+i])&65535;v[i]=a===65535?0:off+a*sc}}
  return{w,h,west,north,dx,dy,v,ty:d.getUint8(32)?z.subarray(2*N):null}}
const RUNS=new Map(),PICS=new Map();   // run indexes; drawn hours (picture address and edges)
async function hrrrRun(m,tag,v){const k=tag+v;if(!RUNS.has(k))RUNS.set(k,J(`${MAPS}/h/hrrr/${tag}/index.json?v=${encodeURIComponent(v)}`).then(X=>{const at={};for(const[hh,[file,len]]of Object.entries(X.h)){let o=0;len.forEach((n,i)=>{if(n&&/^grid\/(x_refc|0_ptype)$/.test(X.keys[i]))(at[+hh]??={})[X.keys[i].slice(5)]=[file,o,n];o+=n})}return{tag,at}}).catch(e=>{RUNS.delete(k);throw e}));return RUNS.get(k)}
async function futureHours(){const m=(await manifest()).find(x=>x.id==="hrrr"),runs=(await Promise.all([m,...(m.prev||[])].map(r=>hrrrRun(m,r.tag,r.v).catch(()=>null)))).filter(Boolean),out=[],h0=Math.floor(Date.now()/36e5)*36e5;
  for(let k=1;k<=48;k++){const t=h0+k*36e5;if(t<Date.now()+12e5)continue;const r=runs.find(r=>{const a=r.at[(t-runAt(r.tag))/36e5];return a&&a.x_refc&&a["0_ptype"]});if(r)out.push({t,k:"f",u:`hrrr|${r.tag}|${(t-runAt(r.tag))/36e5}`,run:r})}return out}
// colors go with the key under the map: rain, snow, ice (freezing rain), sleet, from light to heavy
const RAMP={1:[[126,205,126],[40,150,62],[246,214,60],[226,74,40],[160,0,100]],2:[[170,226,240],[0,128,170],[10,70,140],[12,28,96]],3:[[190,188,226],[136,133,190],[92,80,160]],4:[[250,190,178],[247,89,63],[180,30,40]]};
const shade=(()=>{const c={};return(t,z)=>{const k=t*100+Math.min(75,z|0);if(c[k])return c[k];const r=RAMP[t],x=Math.min(.999,Math.max(0,(z-10)/(t===2?30:55)))*(r.length-1),i=x|0,f=x-i;return c[k]=r[i].map((v,j)=>v+(r[i+1][j]-v)*f)}})();
async function picture(f){if(PICS.has(f.u))return PICS.get(f.u);const p=(async()=>{const hh=f.u.split("|")[2],[Z,P]=await Promise.all([gridAt(f.run,hh,"x_refc"),gridAt(f.run,hh,"0_ptype")]),{w,h,west,north,dx,dy}=Z;
  const merc=a=>Math.log(Math.tan(Math.PI/4+a*Math.PI/360)),top=merc(north+dy/2),bot=merc(north-dy*(h-.5)),H=Math.round(h*1.35),cv=document.createElement("canvas");cv.width=w;cv.height=H;const g=cv.getContext("2d"),im=g.createImageData(w,H);
  for(let y=0;y<H;y++){const la=360/Math.PI*Math.atan(Math.exp(top+(bot-top)*(y+.5)/H))-90,r=Math.min(h-1,Math.max(0,Math.round((north-la)/dy))),pr=Math.min(P.h-1,Math.max(0,Math.round((P.north-la)/P.dy)));
    for(let x=0;x<w;x++){const z=Z.v[r*w+x];if(z<10)continue;const t=P.ty[pr*P.w+Math.min(P.w-1,Math.max(0,Math.round((west+x*dx-P.west)/P.dx)))]||(z>=25?1:0);if(!t||t!==2&&z<15)continue;const c=shade(t,z),i=(y*w+x)*4;im.data[i]=c[0];im.data[i+1]=c[1];im.data[i+2]=c[2];im.data[i+3]=z<18?165:225}}
  g.putImageData(im,0,0);const b=await new Promise(r=>cv.toBlob(r));return{u:URL.createObjectURL(b),b:[[north-dy*(h-.5),west-dx/2],[north+dy/2,west+dx*(w-.5)]]}})();
  PICS.set(f.u,p);p.catch(()=>PICS.delete(f.u));for(const[k,q]of PICS)if(PICS.size>60){PICS.delete(k);q.then(x=>URL.revokeObjectURL(x.u)).catch(()=>{})}else break;return p}
{const t0=tile;tile=(m,f)=>{if(!f.run)return t0(m,f);
  // a full-size hour takes about 10 MB on the map, so only the ones near the time on screen stay there
  const near=new Set(m.fr.slice(Math.max(0,Math.round(m.i)-2),Math.round(m.i)+4).map(x=>x.u));for(const[u,l]of m.k)if(/^hrrr/.test(u)&&u!==f.u&&!near.has(u)){m.map.removeLayer(l);m.k.delete(u)}
  let l=m.k.get(f.u);if(!l){l=L.layerGroup();l.op=0;l.setOpacity=o=>{l.op=o;if(l.pic)l.pic.setOpacity(o)};m.k.set(f.u,l);l.addTo(m.map);
    picture(f).then(p=>{if(m.off||m.k.get(f.u)!==l)return;l.pic=L.imageOverlay(p.u,p.b,{pane:"rad",opacity:l.op}).addTo(l);l.pic.on("load",()=>l.ok=1)}).catch(e=>{console.warn(e.message);m.k.delete(f.u);if(M===m&&m.fr[Math.round(m.i)]===f)$("#ms").textContent="This hour didn't load"})}return l}}
{const f0=frames;frames=async first=>{await f0(first);const m=M,z=m&&m.fr.at(-1),e=$("#lbe");if(e&&z&&z.k==="f")e.textContent=Math.round((z.t-Date.now())/36e5)+" hr ahead"}}

// ---- the town goes to the widgets
{const d0=draw;let was="";draw=k=>{d0(k);const c=S.places[S.city],v=JSON.stringify(c?{n:c.n,st:c.st,la:c.la,lo:c.lo,c:S.c}:{});if(v!==was){was=v;native("town",v).catch(()=>{})}}}

// ---- alerts when the app is closed: the choices live here, server/alerts.py watches the weather and sends them
const ALM={on:false,soon:true,types:["storm","winter","flood","other"],more:true,quiet:false,from:22,to:7,off:[]};try{Object.assign(ALM,JSON.parse(localStorage.getItem("cwxapp1.push")||"{}"))}catch(e){}
const KINDS=[["storm","warn","r","Tornado and thunderstorm","Tornadoes, severe thunderstorms and hurricanes"],["winter","snow","b","Winter","Snow, ice and blizzards"],["flood","drop","g","Flooding","Flash floods, rivers and coasts"],["other","wind","y","Everything else","Wind, heat, cold, fog and fire"]];
const almPlaces=()=>S.mine.map(i=>S.places[i]).filter(p=>p&&!ALM.off.includes(p.id));
const almBody=token=>({v:1,token,tz:Intl.DateTimeFormat().resolvedOptions().timeZone,places:almPlaces().map(({id,n,st,la,lo})=>({id,n,st,la:+la.toFixed(3),lo:+lo.toFixed(3)})),soon:ALM.soon,types:ALM.types,more:ALM.more,quiet:ALM.quiet?[ALM.from,ALM.to]:null});
let almT,almNote="";const almKeep=()=>{try{localStorage.setItem("cwxapp1.push",JSON.stringify(ALM))}catch(e){}};
// what the server has is remembered as ALM.sent; anything different is sent again, also after a failed try
async function almSync(ask){if(!ALM.on&&!ALM.sent)return;let t=ALM.token;const show=n=>{if(n!==almNote){almNote=n;if(S.sub==="alertset")draw(1)}};
  if(!ALM.on){try{await native("remove",JSON.stringify({token:t}));ALM.sent="";almKeep();show("")}catch(e){show("Your phone is still signed up because the server didn't answer. The app will try again.")}return}
  try{t=await native("push")}catch(e){if(ask){ALM.on=false;almKeep();almNote="";draw(1);sheet(`<h2>Alerts are turned off for this app</h2><p>Turn on notifications for CommunicateWeather in your iPhone's Settings, then try again.</p><button class="btn" data-act="phoneset">Open Settings</button>`)}else show("Notifications are turned off for this app in your iPhone's Settings.");return}
  const v=JSON.stringify(almBody(t));if(v===ALM.sent&&Date.now()-(ALM.at||0)<3*864e5)return show("");
  try{await native("signup",v);ALM.token=t;ALM.sent=v;ALM.at=Date.now();almKeep();show("")}catch(e){show("Not saved yet: the alert server didn't answer. The app will try again.")}}
const almSoon=ask=>{almKeep();clearTimeout(almT);almT=setTimeout(()=>almSync(ask),ask?0:900)};
const hourName=h=>`${h%12||12} ${h<12?"AM":"PM"}`,hourPick=(k,v)=>`<select data-alm="${k}" aria-label="${k==="from"?"Quiet from":"Quiet until"}">${Array.from({length:24},(_,h)=>`<option value="${h}"${h===v?" selected":""}>${hourName(h)}</option>`).join("")}</select>`;
const almRow=(i,cl,t,s,on,act)=>`<div class="row"><span class="ti ${cl}">${ic(i)}</span><span><b>${t}</b><small>${s}</small></span>${sw(on,act,t)}</div>`;
PG.alertset=()=>head("Alert settings","Sent to your phone, even when the app is closed",S.tab==="alerts"?"alerts":"settings")+`<div class="pg">${window.cwxTest?`<section class="card"><b>This is the test page.</b> <span class="mu">You can try the switches, but no alerts are sent from here.</span></section>`:""}${almNote?`<section class="card"><b>${almNote}</b></section>`:""}<section class="card" style="padding:4px 16px">${almRow("bell","y","Alerts on this phone",ALM.on?"On":"Off",ALM.on,"almon")}</section>${ALM.on?`
  <section class="card" style="padding:4px 16px">${almRow("drop","b","Rain or snow starting soon","About 10 to 30 minutes ahead, from radar",ALM.soon,"almsoon")}</section>
  <section class="card" style="padding:14px 16px 4px"><h2>Warnings</h2>${KINDS.map(([k,i,cl,t,s])=>almRow(i,cl,t,s,ALM.types.includes(k),"almt-"+k)).join("")}${almRow("eye","","Watches and advisories too","Off means warnings only",ALM.more,"almmore")}</section>
  <section class="card" style="padding:14px 16px 4px"><h2>Places</h2>${S.mine.map(i=>S.places[i]).map((p,n)=>almRow("pin","",`${esc(p.n)}, ${p.st}`,ALM.off.includes(p.id)?"No alerts":"Alerts on",!ALM.off.includes(p.id),"almp-"+n)).join("")}<button class="btn q" data-tab="places" style="margin:10px 0">Add a family member's town</button></section>
  <section class="card" style="padding:4px 16px">${almRow("moonI","","Quiet hours","Tornado and flash flood warnings still come through",ALM.quiet,"almquiet")}${ALM.quiet?`<div class="fl2" style="padding:0 0 14px"><label>From${hourPick("from",ALM.from)}</label><label>Until${hourPick("to",ALM.to)}</label></div>`:""}</section>`:""}
  <p class="mu">Warnings come from the National Weather Service. An alert can be late or missed if your phone has no signal, so keep your iPhone's emergency alerts turned on. The server keeps your phone's address, these places and these choices, and deletes them when you turn alerts off.</p></div>`;
const almTog=f=>()=>{f();almSoon();draw(1)},flipIn=(k,v)=>{ALM[k]=ALM[k].includes(v)?ALM[k].filter(x=>x!==v):[...ALM[k],v]};
Object.assign(ACT,{almon:()=>{ALM.on=!ALM.on;almNote="";almSoon(1);draw(1)},almsoon:almTog(()=>ALM.soon=!ALM.soon),almmore:almTog(()=>ALM.more=!ALM.more),almquiet:almTog(()=>ALM.quiet=!ALM.quiet),phoneset:()=>{close();native("phone-settings").catch(()=>{})}});
for(const[k]of KINDS)ACT["almt-"+k]=almTog(()=>flipIn("types",k));for(let n=0;n<13;n++)ACT["almp-"+n]=almTog(()=>flipIn("off",S.mine[n]));
document.addEventListener("change",e=>{const k=e.target.dataset.alm;if(k){ALM[k]=+e.target.value;almSoon();draw(1)}});
{const a=PG.alerts,s=PG.settings,box=()=>`<section class="card" style="padding:4px 16px">${item("alertset","bell","y",ALM.on?"Alert settings":"Get alerts on your phone",ALM.on?"Types, places and quiet hours":"Warnings, and rain or snow starting soon")}</section>`;
  PG.alerts=()=>a().replace('<div class="pg">','<div class="pg">'+box()).replace(" It can't wake your phone, so keep"," Keep");PG.settings=()=>s().replace('<div class="pg">','<div class="pg">'+box());
  const d0=draw;let mine="";draw=k=>{d0(k);const v=JSON.stringify(S.mine);if(v!==mine){mine=v;almSoon()}}}
// ---- About, at the bottom of More: the short version of the website's About page
ICONS.info='<circle cx="12" cy="12" r="9"></circle><path d="M12 11v6M12 7.5v.5"></path>';
{const m=PG.more;PG.more=()=>m().replace('<p class="mu"><a href="privacy.html"',`<section class="card" style="padding:4px 16px">${item("about","info","b","About","Who makes this, and where the weather comes from")}</section>$&`)}
PG.about=()=>{const f=t=>`<p style="margin:0 0 12px">${t}</p>`;return head("About","CommunicateWeather","more")+`<div class="pg"><section class="card"><div style="display:flex;gap:14px;align-items:center;margin-bottom:14px"><img src="wyatt-sm.jpg" alt="Wyatt Tinsley" width="84" height="84" style="border-radius:50%;flex:none"><span><b class="c" style="font-size:24px">Wyatt Tinsley</b><br><span class="mu">Founder<br>Hampton, Virginia</span></span></div>
  ${f("I'm 20 years old and from Hampton, Virginia. Ever since I was 7, I've been fascinated by the weather. I'd sit and watch storms roll through and watch the snow come down every winter, and it turned into a passion that never went away. I'm working on a degree in meteorology and hope to have it by 2030.")}${f("When I'm not looking at the weather, I'm racing. I compete full time in the eNASCAR Coca-Cola iRacing Series for the Kansas City Pioneers. In 2024 I won the Clash at Daytona and the season opener at Daytona, and in 2026 I made the Championship 4 at the NASCAR Hall of Fame.")}${link("https://x.com/WyattTinsley20","share","","My X","@WyattTinsley20")}</section>
  <section class="card"><h2>Why I built CommunicateWeather</h2>${f("I originally built this just for me, so I could have all my weather stuff in one place instead of jumping between a bunch of different sites.")}<p style="margin:0">Then I had a thought: this could be a place where anyone can learn about the weather. That's what CommunicateWeather is about: communicating the weather to everyone.</p></section>
  <section class="card" style="padding:4px 16px">${link("https://www.facebook.com/CommunicateWeather","share","b","Facebook","CommunicateWeather")}${link("https://x.com/CommunicateWx","share","","X","@CommunicateWx")}</section>
  <section class="card"><h2>Where the weather comes from</h2>${f("Forecasts, warnings and radar are from NOAA and the National Weather Service. How sure is it? uses models from ECMWF (Europe, CC BY 4.0) and Environment and Climate Change Canada. Backup radar is from Iowa State University. Maps are from Esri and OpenStreetMap.")}<p class="mu" style="margin:0">CommunicateWeather isn't affiliated with any of them.</p></section>
  <section class="card"><h2>Not an official forecast</h2><p style="margin:0">It can be delayed or wrong, so don't rely on it alone when safety is at stake. For official warnings, go to the National Weather Service and follow your local officials. In an emergency, call 911.</p></section></div>`};

// a tapped alert opens that town
window.cwxOpen=id=>{if(!S.places[id])return;const i=id;go({city:i,tab:"alerts",sub:""});refresh()};
native("ready").catch(()=>{});document.addEventListener("visibilitychange",()=>{if(!document.hidden)almSoon()});
