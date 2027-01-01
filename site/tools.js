// CommunicateWeather tools: map soundings (the GFS files scripts/sound.py
// makes), Observations (IEM station data + NOHRSC observed snowfall) and Race Weather.
const SND_P=[1000,975,950,925,900,850,800,750,700,650,600,550,500,450,400,350,300,250,200,150,100];
const svgNS="http://www.w3.org/2000/svg";
const S_=(n,a={},kids=[])=>{const e=document.createElementNS(svgNS,n);for(const k in a)e.setAttribute(k,a[k]);kids.forEach(c=>c&&e.append(c));return e};
const T_=(x,y,t,anc="start",sz=11,fill="currentColor",extra={})=>{const e=S_("text",{x,y,"text-anchor":anc==="mid"?"middle":anc,"font-size":sz,fill,...extra});e.textContent=t;return e};
const dark=()=>{const t=document.documentElement.dataset.theme;return t?t==="dark":matchMedia("(prefers-color-scheme:dark)").matches};
function baseMap(map){const G=dark()?"Dark":"Light",E="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/";
  L.tileLayer(E+`World_${G}_Gray_Base/MapServer/tile/{z}/{y}/{x}`,{maxZoom:12,attribution:'Base map © <a href="https://www.esri.com/">Esri</a>, HERE, Garmin, © OpenStreetMap contributors'}).addTo(map);
  map.createPane("labels");map.getPane("labels").style.zIndex=450;map.getPane("labels").style.pointerEvents="none";
  L.tileLayer(E+`World_${G}_Gray_Reference/MapServer/tile/{z}/{y}/{x}`,{maxZoom:12,pane:"labels"}).addTo(map)}
// Leaflet measures its box once; when the page layout settles (fonts, the phone layout) it has to measure again
const fixSize=(map,el)=>{[60,400,1200].forEach(t=>setTimeout(()=>map.invalidateSize(),t));if(window.ResizeObserver)new ResizeObserver(()=>map.invalidateSize()).observe(el)};
const nwsCredit=()=>h("p",{class:"note"},["Forecast from the ",h("a",{href:"https://www.weather.gov/",target:"_blank",rel:"noopener",text:"National Weather Service"}),"."]);

// ------------------------------------------------------------------ Soundings: click a Models map (like Tropical Tidbits)
// Our own files (scripts/sound.py): the GFS, from the ground to 100 mb at every US airport, every 3 to 6 hours for 5 days.
const SND_URL="https://maps.communicatewx.com/snd/gfs/",SND_MI=90,_snd={};
const sndFile=(tag,st)=>_snd[tag+st]=_snd[tag+st]||fetch(`${SND_URL}${tag}/${st}.json`).then(r=>{if(!r.ok)throw Error("no file "+r.status);return r.json()}).catch(e=>{delete _snd[tag+st];throw e});
// The profile at the airport nearest to a spot, in the shape the drawings below read: {hourly, elevation, n, mi}. tag: a run, or the newest.
async function gfsSnd(lat,lon,tag){if(typeof M==="undefined"||!M||!M.ap)M=await loadManifest();
  const mi=a=>Math.hypot((a.lat-lat)*69,(Math.abs(a.lon-lon)>180?360-Math.abs(a.lon-lon):a.lon-lon)*69*Math.cos(lat*Math.PI/180));
  const near=Object.entries(M.ap).flatMap(([st,s])=>s.airports.map(a=>({...a,st}))).filter(a=>a.lat!=null).map(a=>({...a,mi:mi(a)})).filter(a=>a.mi<=SND_MI).sort((a,b)=>a.mi-b.mi).slice(0,6);
  if(!near.length)throw Error("far");
  tag=tag||(await fetch(SND_URL+"latest.json?t="+Math.floor(Date.now()/3e5)).then(r=>{if(!r.ok)throw Error(r.status);return r.json()})).tag;
  for(const a of near){const J=await sndFile(tag,a.st),X=J.ap[a.id];if(!X)continue;const run=Date.parse(J.run+"Z"),H={time:J.hours.map(f=>new Date(run+f*36e5).toISOString().slice(0,16))},ws=(u,v)=>Math.hypot(u,v),wd=(u,v)=>(Math.atan2(-u,-v)*180/Math.PI+360)%360;
    H.surface_pressure=X.s.map(s=>s[0]);H.temperature_2m=X.s.map(s=>s[1]);H.dew_point_2m=X.s.map(s=>s[2]);H.wind_speed_10m=X.s.map(s=>ws(s[3],s[4]));H.wind_direction_10m=X.s.map(s=>wd(s[3],s[4]));
    SND_P.forEach(p=>{const k=J.levels.indexOf(p),g=f=>J.hours.map((_,i)=>k<0?null:f(i));H[`temperature_${p}hPa`]=g(i=>X.t[i][k]);H[`dew_point_${p}hPa`]=g(i=>X.d[i][k]);H[`wind_speed_${p}hPa`]=g(i=>ws(X.u[i][k],X.v[i][k]));H[`wind_direction_${p}hPa`]=g(i=>wd(X.u[i][k],X.v[i][k]));H[`geopotential_height_${p}hPa`]=g(i=>X.z[i][k])});
    // the model's ground height, read off the heights around the surface pressure
    const L=J.levels,ps=X.s[0][0];let k=L.findIndex(p=>p<ps);if(k<0)continue;const z=X.z[0],el=k>0?z[k-1]+(z[k]-z[k-1])*Math.log(L[k-1]/ps)/Math.log(L[k-1]/L[k]):z[0]-8000*Math.log(ps/L[0]);
    return{hourly:H,elevation:el,n:a.n,mi:Math.round(a.mi),lat:a.lat,lon:a.lon,run}}
  throw Error("far")}
  // ---- Skew-T log-P
function skewTView(H,i,j,mname,pt){
    const W=760,Ht=640,Lf=48,Rt=W-70,T0=34,B0=Ht-34,P0=1050,P1=100,y=p=>T0+(Math.log(p)-Math.log(P1))/(Math.log(P0)-Math.log(P1))*(B0-T0);
    const kx=7.2,x=(t,p)=>Lf+(t+40)*kx+(B0-y(p))*.9,svg=S_("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart sndsvg",role:"img","aria-label":"Skew-T sounding"});
    const dk=dark(),ink=dk?"#dde3ea":"#1b2430",gr=dk?"#3a4654":"#d5dbe2",cid="tlclip"+Math.random().toString(36).slice(2,7);
    svg.append(S_("defs",{},[S_("clipPath",{id:cid},[S_("rect",{x:Lf,y:T0,width:Rt-Lf,height:B0-T0})])]));const g=S_("g",{"clip-path":`url(#${cid})`});svg.append(g);
    for(let t=-100;t<=50;t+=10)g.append(S_("line",{x1:x(t,P0),y1:y(P0),x2:x(t,P1),y2:y(P1),stroke:t===0?"#3b82f6":gr,"stroke-width":t===0?1.6:1}));
    for(let th=-30;th<=170;th+=10){let d="";for(let p=P0;p>=P1;p-=25){const t=(th+273.15)*Math.pow(p/1000,.286)-273.15;d+=(d?"L":"M")+x(t,p).toFixed(1)+","+y(p).toFixed(1)}g.append(S_("path",{d,fill:"none",stroke:dk?"#5a4a3a":"#ecd9c4","stroke-width":1}))}
    [1000,850,700,500,400,300,250,200,150,100].forEach(p=>{svg.append(S_("line",{x1:Lf,x2:Rt,y1:y(p),y2:y(p),stroke:gr}),T_(Lf-6,y(p)+4,p,"end",11,ink))});
    for(let t=-40;t<=40;t+=10)svg.append(T_(x(t,P0),B0+16,t+"°","mid",11,t===0?"#3b82f6":ink));
    const sp=H.surface_pressure[i],get=(k,p)=>H[`${k}_${p}hPa`][i];
    const lv=SND_P.filter(p=>p<sp-3&&get("temperature",p)!=null).map(p=>({p,t:get("temperature",p),d:get("dew_point",p),ws:get("wind_speed",p),wd:get("wind_direction",p),z:get("geopotential_height",p)}));
    const prof=[{p:sp,t:H.temperature_2m[i],d:H.dew_point_2m[i],ws:H.wind_speed_10m[i],wd:H.wind_direction_10m[i],z:j.elevation},...lv].filter(o=>o.t!=null&&o.p);
    const path=(key,c)=>g.append(S_("path",{d:prof.filter(o=>o[key]!=null).map((o,k)=>(k?"L":"M")+x(o[key],o.p).toFixed(1)+","+y(o.p).toFixed(1)).join(""),fill:"none",stroke:c,"stroke-width":2.6,"stroke-linejoin":"round"}));
    path("d","#1f9d55");path("t","#d62a22");
    svg.append(S_("rect",{x:Lf,y:T0,width:Rt-Lf,height:B0-T0,fill:"none",stroke:ink}));
    prof.filter((o,k)=>k===0||o.p%100===0||o.p===925||o.p===250).forEach(o=>{if(o.ws==null)return;const yy=y(o.p),cx=Rt+36,g2=S_("g",{transform:`translate(${cx},${yy})`});
      if(o.ws<2.5){g2.append(S_("circle",{r:4,fill:"none",stroke:ink}));svg.append(g2);return}
      const dir=(o.wd||0)*Math.PI/180,len=30,ux=Math.sin(dir),uy=-Math.cos(dir);g2.append(S_("line",{x1:0,y1:0,x2:ux*len,y2:uy*len,stroke:ink,"stroke-width":1.5}));
      let s=Math.round(o.ws/5)*5,pos=len;const px=-uy,py=ux;
      while(s>=50){g2.append(S_("path",{d:`M${ux*pos},${uy*pos} L${ux*pos+px*12},${uy*pos+py*12} L${ux*(pos-7)},${uy*(pos-7)} Z`,fill:ink}));pos-=9;s-=50}
      while(s>=10){g2.append(S_("line",{x1:ux*pos,y1:uy*pos,x2:ux*pos+px*12+ux*4,y2:uy*pos+py*12+uy*4,stroke:ink,"stroke-width":1.5}));pos-=5;s-=10}
      if(s>=5)g2.append(S_("line",{x1:ux*pos,y1:uy*pos,x2:ux*pos+px*6+ux*2,y2:uy*pos+py*6+uy*2,stroke:ink,"stroke-width":1.5}));svg.append(g2)});
    // what it says
    const ft=z=>z==null||j.elevation==null?null:Math.round((z-j.elevation)*3.281/100)*100,tF=c=>Math.round(c*9/5+32),notes=[];
    let fz=null;for(let k=1;k<prof.length;k++){const a=prof[k-1],b=prof[k];if(a.t>0&&b.t<=0&&a.z!=null&&b.z!=null){fz=a.z+(b.z-a.z)*(a.t/(a.t-b.t));break}}
    if(prof[0].t<=0&&prof.every(o=>o.p<500||o.t<=0))notes.push("The whole column below 500 mb is at or below freezing: any precipitation falls as snow.");
    else if(fz!=null)notes.push(`Freezing level about ${ft(fz)?.toLocaleString()} ft above the ground.`);
    const warm=prof.filter(o=>o.p<prof[0].p-20&&o.p>=600&&o.t>0);
    if(prof[0].t<=1&&warm.length){const w=warm.reduce((a,b)=>b.t>a.t?b:a);notes.push(`Warm layer aloft: up to ${w.t.toFixed(1)}°C near ${w.p} mb over colder air at the ground. Snow melts in it; it can refreeze into sleet, or fall as freezing rain if the cold layer is shallow.`)}
    const t8=prof.find(o=>o.p===850),t5=prof.find(o=>o.p===500);
    if(t8)notes.push(`850 mb temperature ${t8.t.toFixed(1)}°C (${tF(t8.t)}°F).`);if(t5)notes.push(`500 mb temperature ${t5.t.toFixed(1)}°C.`);
    const sat=prof.filter(o=>o.d!=null&&o.t-o.d<=2&&o.p>=400);if(sat.length)notes.push(`Saturated (cloud) from about ${sat[0].p} to ${sat[sat.length-1].p} mb.`);
    const mx=prof.filter(o=>o.ws!=null).reduce((a,b)=>b.ws>a.ws?b:a,{ws:0});if(mx.ws)notes.push(`Strongest wind ${Math.round(mx.ws)} kt at ${mx.p} mb.`);
    const mn=mname;
    return[h("div",{class:"snd-wrap"},[svg,h("div",{class:"snd-side"},[h("h3",{text:"What it shows"}),h("ul",{class:"snd-say"},notes.map(t=>h("li",{text:t}))),
      h("p",{class:"note",text:`${mn} at ${pt[0].toFixed(2)}°, ${pt[1].toFixed(2)}° (model ground ${j.elevation!=null?Math.round(j.elevation*3.281).toLocaleString()+" ft":"?"}). Red: temperature, green: dew point, barbs: wind (kt). Where the lines touch, the air is saturated.`})])])]}
// host: a box on the page to draw a small one in (the Models page's chart); without it, a window over the page
window.openSounding=async function(lat,lon,mid,validMs,host){
  const mname="GFS",why=/^gfs/.test(mid)?"":"Soundings come from the GFS, whichever model the map shows.";let pt=[lat,lon];
  const body=h("div",{class:"sm-body"},[h("p",{class:"note loadmsg",text:"Loading the sounding…"})]),when=h("b",{class:"tl-when"});
  const close=()=>{wrap.remove();removeEventListener("keydown",key)},key=e=>{if(e.key==="Escape")close();if(e.key==="ArrowRight")step(1);if(e.key==="ArrowLeft")step(-1)};
  const prev=h("button",{class:"btn2",text:"◀","aria-label":"Earlier hour",onclick(){step(-1)}}),next=h("button",{class:"btn2",text:"▶","aria-label":"Later hour",onclick(){step(1)}});
  let full=false;try{full=localStorage.getItem("cwx.snd")==="full"}catch(e){}
  const sw=h("div",{class:"seg sm-sw",role:"group","aria-label":"Kind of sounding"},[["Simple",false],["Full",true]].map(([t,v])=>h("button",{type:"button",text:t,"aria-pressed":String(full===v),onclick(){full=v;try{localStorage.setItem("cwx.snd",v?"full":"simple")}catch(e){}sw.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String((b.textContent==="Full")===full)));draw()}})));
  const head=h("b",{text:mname+" sounding"});
  const wrap=h("div",{class:"sm-wrap",role:"dialog","aria-modal":"true","aria-label":"Sounding",onclick(e){if(e.target===wrap)close()}},[h("div",{class:"sm-box"},[
    h("div",{class:"sm-head"},[head,h("button",{class:"sm-x","aria-label":"Close",text:"✕",onclick:close})]),
    h("div",{class:"tl-time"},[prev,when,next,sw]),body,
    h("p",{class:"note"},[why?why+" ":"","NOAA's GFS at the airport nearest to your spot, out to 5 days. Tap anywhere else on the map for another one."])])]);
  if(host)host.replaceChildren(body);else{document.body.append(wrap);addEventListener("keydown",key)}
  const iso=ms=>new Date(ms).toISOString().slice(0,13)+":00";
  let H=null,j=null,i=0;
  function step(d){if(!H)return;const n=i+d;if(n<0||n>=H.time.length)return;i=n;draw()}
  const small=()=>{const[w0]=skewTView(H,i,j,mname,pt),svg=w0.querySelector("svg"),li=[...w0.querySelectorAll("li")].slice(0,3).map(x=>x.textContent);
    body.replaceChildren(h("div",{class:"im-snd2"},[svg,h("div",{},[h("h3",{text:"Sounding"}),h("b",{text:new Date(H.time[i]+"Z").toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric"})}),...li.map(t=>h("p",{text:t})),h("p",{class:"im-snd-n",text:`Red: temperature. Green: dew point. ${mname} at ${j.n}${j.mi>=3?`, ${j.mi} miles from your spot`:""}.`}),h("button",{type:"button",class:"im-sndb",text:"Full sounding",onclick(){window.openSounding(lat,lon,mid,Date.parse(H.time[i]+"Z"))}})])]))};
  async function draw(){if(!H)return;if(host)return small();wrap.firstChild.classList.toggle("sm-full",full);when.textContent=new Date(H.time[i]+"Z").toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric"});
    prev.disabled=i<=0;next.disabled=i>=H.time.length-1;
    if(full){try{if(!window.fullSnd)await new Promise((ok,no)=>{const s=document.createElement("script");s.src="sounding.js?v="+(((document.querySelector('script[src*="app.js"]')||{}).src||"").split("?v=")[1]||"");s.onload=ok;s.onerror=no;document.head.append(s)});if(full)body.replaceChildren(fullSnd(omProf(H,i,j.elevation),{title:`${mname} sounding, ${j.n} · ${when.textContent}`}));return}catch(e){console.warn("full sounding:",e)}}
    body.replaceChildren(...skewTView(H,i,j,mname,pt))}
  try{j=await gfsSnd(lat,lon);H=j.hourly;pt=[j.lat,j.lon];head.textContent=`${mname} sounding · ${j.n}`;
    const last=Date.parse(H.time[H.time.length-1]+"Z");if(validMs>last+3*36e5)throw Error("late");
    i=H.time.reduce((b,t,k)=>Math.abs(Date.parse(t+"Z")-validMs)<Math.abs(Date.parse(H.time[b]+"Z")-validMs)?k:b,0);draw();
    if(host)host.to=ms=>{const T0=H.time.map(t=>Date.parse(t+"Z"));if(ms<T0[0]-54e5||ms>T0[T0.length-1]+54e5)return false;i=T0.reduce((b,t,k)=>Math.abs(t-ms)<Math.abs(T0[b]-ms)?k:b,0);draw();return true}}
  catch(e){const w=e.message;body.replaceChildren(h("p",{class:"note",text:w==="far"?"No sounding here: they're made at US airports, and none is within 90 miles.":w==="late"?"No sounding for this hour: they go 5 days ahead.":"The sounding didn't load. Try again in a minute."}))}};

// ------------------------------------------------------------------ Observations (IEM station data, NOHRSC snowfall)
const OBS_VARS=[["tmpf","Temperature","°F"],["dwpf","Dew point","°F"],["feel","Feels like","°F"],["wind","Wind & gusts","kt"],["max_tmpf","Today's high","°F"],["min_tmpf","Today's low","°F"],
  ["pday","Today's precipitation","in"],["snow","Today's snowfall (reports)","in"],["max_gust","Today's peak gust","kt"],["mslp","Sea level pressure","mb"],["vsby","Visibility","mi"]];
const TCOL=[[-20,"#b9a2e8"],[0,"#6c4bc4"],[10,"#3a5fd0"],[20,"#2d8fe0"],[32,"#4fc3e8"],[40,"#59b86a"],[50,"#b6d94a"],[60,"#f2e04a"],[70,"#f5a93a"],[80,"#ee6a2a"],[90,"#d62a22"],[100,"#a0141c"]];
const tcolO=v=>{let c=TCOL[0][1];for(const [t,cc] of TCOL)if(v>=t)c=cc;return c};
window.obsPage=function(){
  const st=(()=>{try{return JSON.parse(localStorage.getItem("cwx.obs")||"{}")}catch(e){return{}}})();
  const S={tab:st.tab||"st",v:st.v||"tmpf",sn:st.sn||"24h",center:st.center||[38.5,-92],zoom:Math.max(3,Math.min(12,st.zoom||5))};
  const save=()=>{try{const c=map.getCenter();localStorage.setItem("cwx.obs",JSON.stringify({tab:S.tab,v:S.v,sn:S.sn,center:[c.lat,c.lng],zoom:map.getZoom()}))}catch(e){}};
  const mapEl=h("div",{class:"ob-map"}),when=h("span",{class:"ob-when"}),key=h("div",{class:"ob-key"});
  const vsel=h("select",{"aria-label":"What to show"},OBS_VARS.map(([k,n])=>h("option",{value:k,text:n,selected:k===S.v})));
  const ssel=h("select",{"aria-label":"Snowfall period"},[["24h","Last 24 hours"],["48h","Last 48 hours"],["72h","Last 72 hours"],["season","Season to date"]].map(([k,n])=>h("option",{value:k,text:n,selected:k===S.sn})));
  const tabs=[["st","Station observations"],["snow","Observed snowfall"],["air","Airport reports"],["bal","Weather balloons"]].map(([k,t])=>h("button",{text:t,"aria-pressed":String(S.tab===k),onclick(){S.tab=k;tabs.forEach(b=>b.setAttribute("aria-pressed",String(b===this)));save();show()}}));
  const vl=h("label",{class:"selb"},[h("span",{text:"Show"}),vsel]),sl=h("label",{class:"selb"},[h("span",{text:"Period"}),ssel]);
  const snowImg=h("img",{class:"ob-snow",alt:"NOHRSC observed snowfall analysis"}),snowBox=h("div",{class:"ob-snowbox",hidden:true},[snowImg,h("p",{class:"note"},["Observed snowfall from the ",h("a",{href:"https://www.nohrsc.noaa.gov/snowfall/",target:"_blank",rel:"noopener",text:"National Gridded Snowfall Analysis (NOAA NOHRSC)"}),", built from snow reports, radar and models. Updated every 6 hours."])]);
  app.append(h("h1",{text:"Observations"}),h("p",{class:"lede tl-lede",text:"What's happening right now: the latest reading from about 2,500 airport weather stations, and how much snow actually fell."}),
    h("div",{class:"tl-bar"},[h("div",{class:"seg"},tabs),vl,sl,when]),mapEl,key,snowBox,
    h("p",{class:"note"},["Station data: NWS/FAA ASOS and AWOS stations via the ",h("a",{href:"https://mesonet.agron.iastate.edu/",target:"_blank",rel:"noopener",text:"Iowa Environmental Mesonet"}),". \"Today\" runs from local midnight at each station."]));
  let obCard=null;const exBox=h("div",{class:"ob-ex",role:"group","aria-label":"Today's extremes"}),airBox=h("div",{class:"ob-air",hidden:true}),balBox=h("div",{class:"ob-bal",hidden:true});
  {vl.classList.add("nl-off");const cw=h("div",{class:"nl-obchips",role:"group","aria-label":"What to show"});
    const paint=()=>cw.querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",String(x.dataset.k===S.v)));
    const SH={pday:"Precipitation",snow:"Snowfall reports",max_gust:"Peak gust",mslp:"Pressure"};cw.append(...OBS_VARS.map(([k,n])=>h("button",{"data-k":k,text:SH[k]||n,onclick(){vsel.value=k;vsel.onchange();paint()}})));paint();
    const wrap=h("div",{class:"nl-obwrap"});mapEl.replaceWith(wrap);obCard=h("div",{class:"nl-obcard",hidden:true});wrap.append(mapEl,cw,obCard);
    new MutationObserver(()=>{wrap.style.display=mapEl.style.display}).observe(mapEl,{attributes:true,attributeFilter:["style"]});
    // Final mockup: title row with the two tabs and the updated note; no lede; legend sits on the map
    const lede=app.querySelector(".tl-lede"),bar=tabs[0].closest(".tl-bar");if(lede)lede.remove();
    tabs[0].textContent="Station readings";key.classList.add("nl-oblegend");wrap.append(key);wrap.after(exBox,airBox,balBox);
    app.querySelector("h1").replaceWith(h("div",{class:"nl-obtitle"},[h("h1",{text:"Observations"}),h("div",{class:"seg nl-obseg"},tabs),sl,when]));if(bar)bar.remove()}
  const map=L.map(mapEl,{zoomSnap:.5,worldCopyJump:true,minZoom:3}).setView(S.center,S.zoom);wheelGuard(map,mapEl);baseMap(map);fixSize(map,mapEl);
  map.on("moveend",()=>{save();plot()});
  const layer=L.layerGroup().addTo(map);let D=null;
  async function data(){if(D&&Date.now()-D.t<5*6e4)return D;const j=await fetch("data/obs.json?t="+Math.floor(Date.now()/3e5)).then(r=>{if(!r.ok)throw 0;return r.json()});D={...j,t:Date.now()};return D}
  let exFor=null;
  function extremes(){const X=obsExtremes(D.st).filter(x=>x[2]);exBox.replaceChildren(h("h2",{text:"Today's extremes"}),h("div",{class:"ob-exr"},X.map(([t,k,o,f])=>h("button",{type:"button",onclick(){S.v=k;vsel.value=k;app.querySelectorAll(".nl-obchips button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.k===k)));save();show();map.setView([o.lat,o.lon],8);mapEl.scrollIntoView({block:"center",behavior:"smooth"})}},[h("span",{text:t}),h("b",{text:f(o[k])}),h("small",{text:o.name+(o.state?", "+o.state:"")})]))),
    h("p",{class:"note",text:"Lower 48, airport stations, since midnight local time. A reading that nearby stations don't back up is left out."}))}
  function val(o){const k=S.v;if(k==="wind")return o.sknt;if(k==="mslp")return o.mslp;return o[k]}
  function txt(o){const k=S.v,v=val(o);if(v==null)return null;if(k==="wind")return(o.sknt<1?"calm":`${Math.round(o.sknt)}`+(o.gust?`G${Math.round(o.gust)}`:""));
    if(k==="pday"||k==="snow")return v<.005?(v>0?"T":"0"):v.toFixed(k==="snow"?1:2).replace(/^0/,"");if(k==="vsby")return v>=10?"10":String(+v.toFixed(1));if(k==="mslp")return String(Math.round(v));return String(Math.round(v))}
  function col(o){const k=S.v,v=val(o);if(["tmpf","dwpf","feel","max_tmpf","min_tmpf"].includes(k))return tcolO(v);
    if(k==="pday")return v>=1?"#5a3fc4":v>=.5?"#1d4fb8":v>=.1?"#2f8f5b":v>0?"#7cce6a":"#9aa4ae";if(k==="snow"){let c="#9aa4ae";SNOW_SCALE.lv.forEach((t,i)=>{if(v>=t)c=SNOW_SCALE.c[i]});return c}   // the same colors as the model snowfall maps
    if(k==="wind"||k==="max_gust"){const g=k==="wind"?(o.gust||o.sknt):v;return g>=50?"#a0141c":g>=35?"#ee6a2a":g>=25?"#f2b230":g>=15?"#3a86e0":"#8aa0b3"}
    if(k==="vsby")return v<1?"#d62a22":v<3?"#f2b230":v<5?"#3a86e0":"#8aa0b3";return dark()?"#e6eef5":"#1b2430"}
  const light=c=>{const v=parseInt(c.slice(1),16);return(v>>16)*.299+((v>>8)&255)*.587+(v&255)*.114>150};
  async function plot(){if(S.tab!=="st")return;let d;try{d=await data()}catch(e){when.textContent="Couldn't load the observations. Try again in a minute.";return}
    if(D!==exFor){exFor=D;extremes()}
    layer.clearLayers();const nl=true,b=map.getBounds().pad(.05),z=map.getZoom(),minPx=nl?(z>=8?44:z>=7?56:z>=6?72:88):z>=8?26:z>=6?30:34,taken=[];
    const list=d.st.filter(o=>b.contains([o.lat,o.lon])&&val(o)!=null&&(!nl||z>=7||o.big||S.v==="pday"||S.v==="snow")).sort((a,c)=>(c.big||0)-(a.big||0));
    for(const o of list){const p=map.latLngToContainerPoint([o.lat,o.lon]);if(taken.some(q=>Math.abs(q.x-p.x)<minPx&&Math.abs(q.y-p.y)<(nl?(z>=7?30:44):16)))continue;taken.push(p);
      const t=txt(o);if(t==null)continue;
      const html=(nl?`<span class="nlb" style="background:${S.v==="mslp"?"#33475f":col(o)}${S.v==="snow"&&light(col(o))?";color:#0b1a2c;text-shadow:none":""}">${t}</span>`:`<span style="color:${col(o)}">${t}</span>`)+(S.v==="wind"&&o.sknt>=1&&o.drct!=null?`<i style="transform:rotate(${o.drct+180}deg)">↑</i>`:"");
      L.marker([o.lat,o.lon],{icon:L.divIcon({className:"ob-pt",html,iconSize:nl?[48,24]:[44,18],iconAnchor:nl?[24,12]:[22,9]})}).bindTooltip(`${o.id} · ${o.name}<br>${OBS_VARS.find(x=>x[0]===S.v)[1]}: ${t} ${OBS_VARS.find(x=>x[0]===S.v)[2]}<br>${new Date(o.t).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}`).on("click",()=>{if(!obCard)return;const V=OBS_VARS.find(x=>x[0]===S.v);
        obCard.replaceChildren(h("button",{class:"nl-obx","aria-label":"Close",text:"×",onclick(){obCard.hidden=true}}),h("b",{text:o.name}),h("span",{class:"nl-obid",text:o.id}),
          h("div",{class:"nl-obv"},[h("i",{class:"nl-dot"}),`${V[1]}: ${t} ${V[2]}`]),
          h("small",{text:[o.tmpf!=null&&S.v!=="tmpf"?`Temp ${Math.round(o.tmpf)}°F`:"",o.dwpf!=null&&S.v!=="dwpf"?`Dew point ${Math.round(o.dwpf)}°F`:"",o.sknt!=null&&S.v!=="wind"?`Wind ${o.sknt<1?"calm":Math.round(o.sknt)+" kt"}`:""].filter(Boolean).join(" · ")}),
          h("small",{text:"Reported "+new Date(o.t).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}));
        obCard.querySelector(".nl-dot").style.background=S.v==="mslp"?"#33475f":col(o);obCard.hidden=false}).addTo(layer)}
    const old=Date.now()-Date.parse(d.at)>90*6e4;
    when.textContent=old?`These readings are from ${new Date(d.at).toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit"})}. The station feed isn't answering right now.`:(nl&&z<7?"Biggest cities shown · zoom in for all ~2,500 stations · updated ":"Updated ")+new Date(d.at).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"});
    if(nl&&["tmpf","dwpf","feel","max_tmpf","min_tmpf"].includes(S.v)){const L2=[[0,"under 15°"],[10,"15–24°"],[20,"25–31°"],[32,"32–39°"],[40,"40–49°"],[50,"50–59°"],[60,"60–69°"],[70,"70°+"]];
      key.replaceChildren(...L2.map(([v,t])=>{const i=h("i");i.style.background=tcolO(v===0?5:v);return h("span",{},[i,t])}))}
    if(S.v==="snow"){const{lv,c}=SNOW_SCALE,top=Math.max(6,...list.map(o=>val(o)||0));key.replaceChildren(...[.1,1,2,3,4,5,6,8,10,12,15,20,25,30,36,42,48].filter(t=>t<=top).map(t=>{const k=h("i");k.style.background=c[lv.indexOf(t)];return h("span",{},[k,(t<1?"under 1":t)+"″"])}))}}
  function show(){const vis=(e,on)=>{e.style.display=on?"":"none"};vis(vl,S.tab==="st");vis(sl,S.tab==="snow");vis(mapEl,S.tab==="st");vis(snowBox,S.tab==="snow");vis(key,S.tab==="st");snowBox.hidden=false;
    exBox.hidden=S.tab!=="st";airBox.hidden=S.tab!=="air";when.hidden=S.tab==="air"||S.tab==="bal";balBox.hidden=S.tab!=="bal";
    if(S.tab==="bal"){if(!balBox.firstChild)balloons(balBox);return}
    if(S.tab==="air"){if(!airBox.firstChild)data().catch(()=>{}).then(()=>{if(!airBox.firstChild)airportReports(airBox,()=>D?D.st:[])});return}
    if(S.tab==="st"){setTimeout(()=>map.invalidateSize(),0);plot();key.textContent=S.v==="wind"?"Wind in knots: speed, G = gust; arrows point where the wind blows.":S.v==="mslp"?"Sea level pressure in millibars (mb).":"Tap a number for the station and time."}
    else snow()}
  async function snow(){const now=new Date(),tries=[],per=S.sn==="48h"?"48h":S.sn==="72h"?"72h":S.sn==="season"?"season":"24h";for(let k=0;k<6;k++){const t=new Date(Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate(),Math.floor(now.getUTCHours()/6)*6)-k*6*36e5);
      const ym=t.toISOString().slice(0,7).replace("-",""),stamp=t.toISOString().slice(0,13).replace(/[-T]/g,"");
      tries.push(`https://www.nohrsc.noaa.gov/snowfall/data/${ym}/sfav2_CONUS_${per==="season"?"2025093012_to_"+stamp:per+"_"+stamp}.png`)}
    const own=await fetch("data/obs-snow.json?t="+Math.floor(Date.now()/3e5)).then(r=>r.ok?r.json():null).catch(()=>null);if(S.tab!=="snow"||S.sn!==per)return;   // our own drawing in the model snowfall colors; NOAA's picture is the backup
    if(own&&own[per])tries.unshift(`data/${own[per].file}?v=${encodeURIComponent(own[per].valid)}`);
    let k=0;const none=snowBox.querySelector(".note b");if(none)none.remove();snowImg.style.display="";
    snowImg.onerror=()=>{k++;if(k<tries.length){snowImg.src=tries[k];return}snowImg.style.display="none";if(!snowBox.querySelector(".note b"))snowBox.querySelector(".note").prepend(h("b",{text:"The latest snowfall map isn't available right now. "}))};
    if(per==="season"){const y=now.getUTCMonth()>=9?now.getUTCFullYear():now.getUTCFullYear()-1;tries.forEach((u,i)=>tries[i]=u.replace(/\d{10}_to_/,`${y}093012_to_`))}
    snowImg.src=tries[0]}
  vsel.onchange=()=>{S.v=vsel.value;save();show()};ssel.onchange=()=>{S.sn=ssel.value;save();snow()};
  show();setInterval(()=>{if(!document.hidden&&S.tab==="st"){D=null;plot()}},5*6e4)};

// ------------------------------------------------------------------ Race Weather: NASCAR tracks
const TRACKS=[["Daytona International Speedway","Daytona Beach, FL",29.1852,-81.0705],["Talladega Superspeedway","Lincoln, AL",33.5667,-86.0654],["EchoPark Speedway (Atlanta)","Hampton, GA",33.3839,-84.3165],
  ["Charlotte Motor Speedway","Concord, NC",35.3523,-80.6828],["Bristol Motor Speedway","Bristol, TN",36.5157,-82.2570],["Martinsville Speedway","Ridgeway, VA",36.6340,-79.8514],["Richmond Raceway","Richmond, VA",37.5918,-77.4196],
  ["Darlington Raceway","Darlington, SC",34.2955,-79.9055],["Dover Motor Speedway","Dover, DE",39.1898,-75.5301],["Pocono Raceway","Long Pond, PA",41.0547,-75.5115],["Watkins Glen International","Watkins Glen, NY",42.3369,-76.9272],
  ["New Hampshire Motor Speedway","Loudon, NH",43.3631,-71.4603],["Michigan International Speedway","Brooklyn, MI",42.0664,-84.2412],["Indianapolis Motor Speedway","Speedway, IN",39.7950,-86.2347],
  ["World Wide Technology Raceway","Madison, IL",38.6512,-90.1360],["Iowa Speedway","Newton, IA",41.6770,-93.0141],["Kansas Speedway","Kansas City, KS",39.1157,-94.8311],["Texas Motor Speedway","Fort Worth, TX",33.0372,-97.2828],
  ["Circuit of the Americas","Austin, TX",30.1328,-97.6411],["Nashville Superspeedway","Lebanon, TN",36.0453,-86.4115],["Homestead-Miami Speedway","Homestead, FL",25.4517,-80.4089],["Phoenix Raceway","Avondale, AZ",33.3747,-112.3112],
  ["Las Vegas Motor Speedway","Las Vegas, NV",36.2719,-115.0103],["Sonoma Raceway","Sonoma, CA",38.1615,-122.4547],["Los Angeles Memorial Coliseum","Los Angeles, CA",34.0141,-118.2879],["Chicago Street Course","Chicago, IL",41.8758,-87.6189],
  ["North Wilkesboro Speedway","North Wilkesboro, NC",36.1440,-81.0739],["Bowman Gray Stadium","Winston-Salem, NC",36.0849,-80.2348],["Rockingham Speedway","Rockingham, NC",34.9776,-79.6101],["Autódromo Hermanos Rodríguez","Mexico City",19.4042,-99.0907],
  ["Chicagoland Speedway","Joliet, IL",41.4747,-88.0583],["Naval Base Coronado","Coronado, CA",32.6990,-117.2150]];
// 2027 Cup Series (NASCAR's released schedule). Start times: only the Clash and Daytona 500 are out so far; the rest say "not announced",
// and race-day forecasts use a usual start (3 p.m. ET day races, 7:30 p.m. ET night races) until NASCAR posts the real ones. [date, ET "HH:MM" or "", night?, race, track]
const CUP27=[["2027-02-13","20:00",1,"Clash at Daytona (exhibition)","Daytona International Speedway"],["2027-02-18","",1,"Duels at Daytona","Daytona International Speedway"],
  ["2027-02-21","14:30",0,"Daytona 500","Daytona International Speedway"],["2027-02-28","",0,"Autotrader 400","EchoPark Speedway (Atlanta)"],["2027-03-07","",0,"Texas Grand Prix","Circuit of the Americas"],
  ["2027-03-14","",0,"Straight Talk Wireless 500","Phoenix Raceway"],["2027-03-21","",0,"Pennzoil 400","Las Vegas Motor Speedway"],["2027-04-04","",0,"Goodyear 400","Darlington Raceway"],
  ["2027-04-11","",0,"Food City 500","Bristol Motor Speedway"],["2027-04-18","",0,"Cook Out 400","Martinsville Speedway"],["2027-04-25","",0,"Jack Link's 500","Talladega Superspeedway"],
  ["2027-05-02","",0,"Würth 400","Texas Motor Speedway"],["2027-05-09","",0,"AdventHealth 400","Kansas Speedway"],["2027-05-16","",0,"Dover 400","Dover Motor Speedway"],
  ["2027-05-23","",1,"All-Star Race (exhibition)","North Wilkesboro Speedway"],["2027-05-30","",1,"Coca-Cola 600","Charlotte Motor Speedway"],["2027-06-06","",0,"Cracker Barrel 400","Nashville Superspeedway"],
  ["2027-06-13","",0,"Pocono 400","Pocono Raceway"],["2027-06-20","",0,"FireKeepers Casino 400","Michigan International Speedway"],["2027-06-27","",0,"Chicagoland 400","Chicagoland Speedway"],
  ["2027-07-04","",1,"Iowa Corn 350","Iowa Speedway"],["2027-07-11","",0,"Toyota / Save Mart 350","Sonoma Raceway"],["2027-07-18","",0,"Quaker State 400","EchoPark Speedway (Atlanta)"],
  ["2027-07-25","",0,"Brickyard 400","Indianapolis Motor Speedway"],["2027-08-01","",0,"San Diego street race","Naval Base Coronado"],["2027-08-14","",1,"Bristol Night Race","Bristol Motor Speedway"],
  ["2027-08-22","",0,"Enjoy Illinois 300","World Wide Technology Raceway"],["2027-08-28","",1,"Coke Zero Sugar 400","Daytona International Speedway"],["2027-09-05","",1,"Southern 500","Darlington Raceway"],
  ["2027-09-11","",1,"Cook Out 400 (Chase)","Richmond Raceway"],["2027-09-19","",0,"Watkins Glen (Chase)","Watkins Glen International"],["2027-09-26","",0,"New Hampshire (Chase)","New Hampshire Motor Speedway"],
  ["2027-10-03","",0,"Hollywood Casino 400 (Chase)","Kansas Speedway"],["2027-10-10","",1,"South Point 400 (Chase)","Las Vegas Motor Speedway"],["2027-10-17","",0,"Bank of America 400 (Chase)","Charlotte Motor Speedway"],
  ["2027-10-24","",0,"Phoenix (Chase)","Phoenix Raceway"],["2027-10-31","",0,"YellaWood 500 (Chase)","Talladega Superspeedway"],["2027-11-07","",0,"Xfinity 500 (Chase)","Martinsville Speedway"],
  ["2027-11-14","",0,"Championship Race","Homestead-Miami Speedway"]];
// a race's start as a UTC time (ET start; Eastern is UTC-5 until Mar 14, 2027 and after Nov 7, 2027, else UTC-4)
// The Weather Service's own forecast for a track, hour by hour for about 7 days: local times, °F, mph, inches
const _trk={};
function trackWx(t){return _trk[t[0]]=_trk[t[0]]||(async()=>{
  const P=(await nwsJ(`/points/${t[2]},${t[3]}`)).properties,G=(await nwsJ(P.forecastGridData.replace(NWS,""))).properties,tz=P.timeZone;
  const span=x=>{const[a,d]=x.validTime.split("/"),m=/P(?:(\d+)D)?(?:T(?:(\d+)H)?)?/.exec(d),s=Date.parse(a);return[s,s+((+m[1]||0)*24+(+m[2]||0))*36e5,x.value]};
  const S=k=>((G[k]||{}).values||[]).map(span),at=(L,ms)=>{const r=L.find(x=>ms>=x[0]&&ms<x[1]);return r?r[2]:null};
  const f=new Intl.DateTimeFormat("en-CA",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",hourCycle:"h23"}),loc=ms=>{const o={};f.formatToParts(ms).forEach(x=>o[x.type]=x.value);return`${o.year}-${o.month}-${o.day}T${o.hour}:00`};
  const T=S("temperature"),pop=S("probabilityOfPrecipitation"),q=S("quantitativePrecipitation"),g=S("windGust"),sk=S("skyCover"),w=S("weather"),F=c=>c==null?null:c*9/5+32,H={ms:[],time:[],temp:[],pop:[],gust:[],sky:[],code:[]};
  for(let ms=Math.floor(Date.now()/36e5)*36e5,end=T[T.length-1][1];ms<end;ms+=36e5){const c=at(T,ms);if(c==null)continue;const v=(at(w,ms)||[]).map(x=>x.weather||"").join(),k=at(sk,ms);
    H.ms.push(ms);H.time.push(loc(ms));H.temp.push(F(c));H.pop.push(at(pop,ms));const u=at(g,ms);H.gust.push(u==null?null:u/1.609);H.sky.push(k);const r=H.pop[H.pop.length-1]||0;H.code.push(r>=35&&/thunder/.test(v)?95:r>=25&&/snow/.test(v)?71:k>=70?3:k>=35?2:0)}
  if(H.ms.length<24)throw Error("short forecast");
  const hi=Object.fromEntries(S("maxTemperature").map(x=>[loc(x[0]).slice(0,10),F(x[2])])),day=[...new Set(H.time.map(x=>x.slice(0,10)))].filter(d=>H.time.filter(x=>x.startsWith(d)).length>=(d===H.time[0].slice(0,10)?1:18)).slice(0,7);
  return{H,day,hi:day.map(d=>hi[d]??Math.max(...H.temp.filter((_,i)=>H.time[i].startsWith(d)))),lo:day.map(d=>Math.min(...H.temp.filter((_,i)=>H.time[i].startsWith(d)))),
    rain:day.map(d=>q.reduce((n,x)=>n+(loc(x[0]).startsWith(d)?x[2]||0:0),0)/25.4)}})().catch(e=>{delete _trk[t[0]];throw e})}
const raceStart=r=>{const tm=r[1]||(r[2]?"19:30":"15:00"),dst=r[0]>="2027-03-14"&&r[0]<"2027-11-07";return Date.parse(`${r[0]}T${tm}:00${dst?"-04:00":"-05:00"}`)};
window.racePage=function(){
  let cur=(()=>{try{return localStorage.getItem("cwx.track")||TRACKS[0][0]}catch(e){return TRACKS[0][0]}})();
  const sel=h("select",{"aria-label":"Track"},TRACKS.map(t=>h("option",{value:t[0],text:`${t[0]} (${t[1]})`,selected:t[0]===cur})));
  const out=h("div",{class:"rc-out"}),top=h("div",{class:"rc-top"}),sched=h("section",{class:"rc-sched"});
  const nl=true,chart72=h("section",{class:"nl-rc72"}),rhero=h("section",{class:"nl-rchero"}),pills=h("div",{class:"nl-rcpills"});
  if(nl){// Final mockup: track pills in the title row, a dark next-race card with a countdown, then cards
    const now0=Date.now(),seen=[];CUP27.filter(r=>raceStart(r)>now0-4*36e5).forEach(r=>{if(!seen.includes(r[4])&&seen.length<8)seen.push(r[4])});
    const short=n=>n.replace(/ International Speedway| Motor Speedway| Speedway| Raceway| International/,"").replace("Circuit of the Americas","COTA").replace(/ \(Atlanta\)/,"").replace("EchoPark","Atlanta").replace("Homestead-Miami","Homestead");
    const drawPills=()=>pills.replaceChildren(...seen.map(n=>h("button",{text:short(n),"aria-pressed":String(n===cur),onclick(){sel.value=n;cur=n;try{localStorage.setItem("cwx.track",cur)}catch(e){}drawPills();go()}})),h("label",{class:"nl-rcall"},[sel]));
    sel.addEventListener("change",()=>setTimeout(drawPills,0));drawPills();racePage._pills=drawPills;
    app.append(h("div",{class:"nl-rctitle"},[h("h1",{text:"Race Weather"}),pills]),rhero,top,out,h("div",{class:"nl-rcbot"},[chart72,sched]),nwsCredit());
    // phone: the three lower cards fold open from their titles (Final phone mockup)
    [out,chart72,sched].forEach(sec=>sec.addEventListener("click",e=>{if(document.documentElement.classList.contains("phone")&&e.target.closest("h2")&&!e.target.closest("button"))sec.classList.toggle("nl-open")}))}
  else app.append(h("h1",{text:"Race Weather"}),h("p",{class:"lede tl-lede",text:"Will it rain at the track? Live radar, the race-day forecast and the next 7 days at every NASCAR track, plus the 2027 Cup schedule."}),
    h("div",{class:"tl-bar"},[h("label",{class:"selb"},[h("span",{text:"Track"}),sel])]),top,out,sched,nwsCredit());
  // small live radar (the last hour: our smooth radar, or the IEM mosaic) centred on the track
  const radEl=h("div",{class:"rc-radar",role:"region","aria-label":"Live radar near the track"}),radT=h("span",{class:"rc-rt"}),nextEl=h("div",{class:"rc-next"});
  top.append(h("div",{class:"rc-rbox"},[h("div",{class:"rc-rh"},[h("b",{text:"Live radar around the track"}),radT]),radEl,h("a",{class:"rc-rl",href:"radar.html",text:"Full radar ›"})]),nextEl);
  let rmap=null,rlay=[],rk=0,rtimer=0,rgot=false,rdone=false;
  function radar(t){if(!window.L)return;if(!rmap){rmap=L.map(radEl,{zoomControl:false,attributionControl:false,scrollWheelZoom:false});baseMap(rmap);fixSize(rmap,radEl)}
    rmap.setView([t[2],t[3]],7);if(rmap._pin)rmap._pin.remove();rmap._pin=L.circleMarker([t[2],t[3]],{radius:5,color:"#111",weight:2,fillColor:"#f2a900",fillOpacity:1}).addTo(rmap);
    if(!rtimer){rtimer=1;ownRadar().catch(e=>{console.warn("smooth radar:",e.message);iemRadar()})}}
  // our own smooth radar (smooth.js) first; the Iowa State tiles when it can't run or has fallen behind
  async function ownRadar(){let fr=await smoothScans(60),k=fr.length-1,rest=2,off=false;rmap.createPane("rad").style.zIndex=300;
    const sm=new SmoothRadar({pane:"rad",opacity:.85});sm.addTo(rmap);sm.setFrames(fr);
    const show=()=>{sm.draw(fr[k].t);radT.textContent=`${Math.max(1,Math.round((Date.now()-fr[k].t)/6e4))} min ago`},
      stop=()=>{if(off)return;off=true;clearInterval(rtimer);clearInterval(fresh);rmap.removeLayer(sm);iemRadar()},
      fresh=setInterval(()=>{if(!document.hidden)smoothScans(60).then(f=>{if(off)return;fr=f;k=Math.min(k,f.length-1);sm.setFrames(f)}).catch(()=>{})},3e5);
    sm.on("lost",stop);sm.on("progress",()=>{if(sm.failed())stop()});show();
    // the loop runs over the scans that are here already, and rests on the newest
    rtimer=setInterval(()=>{if(document.hidden)return;const a=sm.start();if(k<fr.length-1)k++;else if(rest-->0)return;else{rest=2;k=a==null?k:Math.max(0,fr.findIndex(f=>f.t>=a))}show()},700)}
  function iemRadar(){const m=[50,40,30,20,10,0];rlay=m.map(x=>L.tileLayer(`https://iem.weather.im/cache/tile.py/1.0.0/nexrad-n0q-900913${x?"-m"+String(x).padStart(2,"0")+"m":""}/{z}/{x}/{y}.png?t=${Math.floor(Date.now()/3e5)}`,{opacity:0,zIndex:5}).on("tileload",()=>{rgot=true}).on("load",()=>{rdone=true}).addTo(rmap));rlay.ago=m;
      clearInterval(rtimer);rtimer=setInterval(()=>{if(document.hidden)return;rlay.forEach((l,i)=>l.setOpacity(i===rk?.75:0));const a=rlay.ago[rk];radT.textContent=rdone&&!rgot?"Radar isn't loading right now":a?`${a} min ago`:"Now";rk=(rk+1)%rlay.length},700)}
  function nextRace(t){const now=Date.now(),R=CUP27.filter(r=>r[4]===t[0]&&raceStart(r)>now-4*36e5);
    if(!R.length){if(nl)rhero.replaceChildren(h("div",{},[h("span",{class:"nl-rck",text:"Next race · NASCAR Cup"}),h("h2",{text:t[0]}),h("p",{text:"No Cup race at this track on the 2027 schedule."})]));
      nextEl.replaceChildren(h("h3",{text:nl?"Race-day forecast":"Next race"}),h("p",{class:"note",text:"No Cup race at this track on the 2027 schedule."}));return}
    const r=R[0],st=raceStart(r),days=Math.ceil((st-now)/864e5),when=new Date(st);
    const fmt=when.toLocaleString([],{weekday:"long",month:"long",day:"numeric",hour:"numeric",minute:"2-digit",timeZone:"America/New_York"})+" ET";
    const fc=h("div",{class:"rc-fc"},[h("p",{class:"note"+(days>7?"":" loadmsg"),text:days>7?`Race-day forecast shows up ${days-7} days from now (a week before the race).`:"Loading the race-day forecast…"})]);
    if(nl){const box=n=>h("div",{class:"nl-rccd"},[h("b",{}),h("span",{text:n})]),cd=h("div",{class:"nl-rccds"},[box("days"),box("hours"),box("min")]);
      const tick=()=>{const ms=Math.max(0,st-Date.now()),v=[Math.floor(ms/864e5),Math.floor(ms/36e5)%24,Math.floor(ms/6e4)%60];cd.querySelectorAll("b").forEach((b,k)=>b.textContent=String(v[k]).padStart(2,"0"))};tick();clearInterval(racePage._cd);racePage._cd=setInterval(tick,30000);
      rhero.replaceChildren(h("div",{},[h("span",{class:"nl-rck",text:"Next race · NASCAR Cup"}),h("h2",{text:r[3]}),h("p",{text:`${r[4]} · ${(r[1]?"":"about ")+fmt}${r[1]?"":" (start time not posted yet)"}`})]),cd)}
    nextEl.replaceChildren(h("h3",{text:nl?"Race-day forecast":"Next race"}),nl?null:h("div",{class:"rc-nn",text:r[3]}),nl?null:h("div",{class:"rc-nw",text:(r[1]?"":"About ")+fmt}),
      r[1]?null:h("p",{class:"note",text:"NASCAR hasn't posted this start time yet. The forecast uses a usual start for now."}),fc,R.length>1?h("p",{class:"note",text:`Also here in 2027: ${R.slice(1).map(x=>x[3]+" ("+new Date(x[0]+"T12:00").toLocaleDateString([],{month:"short",day:"numeric"})+")").join(", ")}`}):null);
    if(days>7)return;
    trackWx(t).then(({H})=>{const i=H.ms.findIndex(x=>x+36e5>st);if(i<0)throw 0;const span=[i,i+1,i+2,i+3].filter(k=>k<H.ms.length);
      const P=span.map(k=>H.pop[k]).filter(v=>v!=null),pop=P.length?Math.max(...P):null,T=Math.round(H.temp[i]),G=Math.round(Math.max(...span.map(k=>H.gust[k]||0))),C=H.sky[i];
      const say=pop==null?"":pop<15?"Dry":pop<35?"Small chance of rain":pop<60?"Rain possible":"Rain likely, delays possible";
      fc.replaceChildren(h("div",{class:"rc-fcg"},[h("div",{},[h("b",{text:`${T}°`}),h("span",{text:"at the green flag"})]),h("div",{},[h("b",{text:pop==null?"–":pop+"%"}),h("span",{text:"chance of rain during the race"})]),
        h("div",{},[h("b",{text:`${G} mph`}),h("span",{text:"top gusts"})]),h("div",{},[h("b",{text:C>=70?"Cloudy":C>=35?"Partly cloudy":"Mostly sunny"}),h("span",{text:"sky"})])]),h("p",{class:"rc-say",text:say}))})
      .catch(()=>fc.replaceChildren(h("p",{class:"note",text:"Couldn't load the race-day forecast right now."})))}
  // the season list: tap a race to see that track
  {const now=Date.now(),nx=CUP27.find(r=>raceStart(r)>now-4*36e5);
    if(nl){const all=h("button",{class:"linkb nl-rcallb",text:`All ${CUP27.length} races ›`,onclick(){sched.classList.add("nl-open");const o=sched.classList.toggle("nl-all");this.textContent=o?"Show fewer ‹":`All ${CUP27.length} races ›`}});
      sched.append(h("div",{class:"nl-rch"},[h("h2",{text:"2027 Cup schedule"}),all]))}
    else sched.append(h("h2",{text:"2027 Cup Series schedule"}));
    sched.append(nl?h("p",{class:"note nl-rcsn",text:"Times are Eastern. Tap a race for that track's weather."}):h("p",{class:"note",text:"Times are Eastern. Tap a race for that track's weather. Start times fill in as NASCAR releases them."}),
      h("ol",{class:"rc-list"},CUP27.map((r,k)=>h("li",{class:(r===nx?"nx ":"")+(raceStart(r)<now-4*36e5?"done":"")+(k-CUP27.indexOf(nx)>=5?" nl-far":"")},[h("button",{class:"rc-lb",onclick(){sel.value=r[4];cur=r[4];try{localStorage.setItem("cwx.track",cur)}catch(e){}if(racePage._pills)racePage._pills();go();scrollTo({top:0,behavior:"smooth"})}},[
        h("span",{class:"rc-ld",text:new Date(r[0]+"T12:00").toLocaleDateString([],nl?{month:"short",day:"numeric"}:{weekday:"short",month:"short",day:"numeric"})}),h("span",{class:"rc-ln",text:r[3]}),
        h("span",{class:"rc-lt",text:r[4]}),h("span",{class:"rc-lh",text:r[1]?new Date(raceStart(r)).toLocaleTimeString([],{hour:"numeric",minute:"2-digit",timeZone:"America/New_York"}):"TBA"})])]))))}
  sel.onchange=()=>{cur=sel.value;try{localStorage.setItem("cwx.track",cur)}catch(e){}go()};
  async function go(){const t=TRACKS.find(x=>x[0]===cur)||TRACKS[0];radar(t);nextRace(t);out.replaceChildren(h("p",{class:"note loadmsg",text:"Loading…"}));
    try{const{H,day,hi:dHi,lo:dLo,rain}=await trackWx(t);if(t[0]!==cur)return;const pop=H.pop;
      const days=day.map((d,k)=>{const idx=H.time.map((t2,i)=>t2.startsWith(d)?i:-1).filter(i=>i>=0),dp=idx.map(i=>pop[i]).filter(v=>v!=null),mx=dp.length?Math.max(...dp):null;
        const wet=idx.filter(i=>(pop[i]||0)>=40).map(i=>+H.time[i].slice(11,13));
        const say=mx==null?"":mx<15?"Dry":mx<35?"Small chance of a shower":mx<60?"Rain possible":"Rain likely";
        return h("article",{class:"rc-day"+(mx>=60?" wet":mx>=35?" maybe":"")},[h("h3",{text:new Date(d+"T12:00").toLocaleDateString([],{weekday:"long",month:"short",day:"numeric"})}),
          h("div",{class:"rc-t",text:`${Math.round(dHi[k])}° / ${Math.round(dLo[k])}°`}),
          h("div",{class:"rc-p",text:`${say}${mx!=null?` · ${mx}%`:""}`}),
          wet.length?h("div",{class:"rc-w",text:`Wettest hours: ${hrs(wet)}`}):null,
          h("div",{class:"rc-x",text:`Rain: ${rain[k].toFixed(2)} in`})])});
      // hourly strip for the next 72 hours
      const now=Date.now(),hh=H.time.map((t2,i)=>i).filter(i=>H.ms[i]>=now-36e5).slice(0,72);
      const W=1000,Ht=210,Lf=36,Rt=W-10,X=k=>Lf+k/(hh.length-1)*(Rt-Lf),svg=S_("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart",role:"img","aria-label":"Rain chance by hour"});
      const dk=dark(),ink=dk?"#dde3ea":"#1b2430";
      hh.forEach((i,k)=>{const p=pop[i]||0;svg.append(S_("rect",{x:X(k)-5,y:150-p*1.3,width:10,height:p*1.3,fill:p>=60?"#1d4fb8":p>=35?"#3a86e0":"#9cc7f2"}));
        if(H.time[i].endsWith("T00:00")||k===0)svg.append(T_(X(k),172,new Date(H.time[i]).toLocaleDateString([],{weekday:"short"}),"start",12,ink),S_("line",{x1:X(k),x2:X(k),y1:10,y2:152,stroke:ink,"stroke-opacity":.2}));
        if(+H.time[i].slice(11,13)%6===0)svg.append(T_(X(k),190,(+H.time[i].slice(11,13)%12||12)+(+H.time[i].slice(11,13)<12?"a":"p"),"mid",10,ink))});
      [0,50,100].forEach(v=>svg.append(T_(Lf-4,150-v*1.3+4,v+"%","end",10,ink)));
      if(nl){const ico=(c,p)=>c>=71&&c<=77||c===85||c===86?"🌨️":c>=95?"⛈️":(p||0)>=60?"🌧️":(p||0)>=35?"🌦️":c>=3?"☁️":c>=2?"⛅":"☀️";
        const tiles=day.map((d,k)=>{const idx=H.time.map((t2,i)=>t2.startsWith(d)?i:-1).filter(i=>i>=0),dp=idx.map(i=>pop[i]).filter(v=>v!=null),mx=dp.length?Math.max(...dp):null;
          const wc=Math.max(...idx.filter(i=>{const hr=+H.time[i].slice(11,13);return hr>=8&&hr<=20}).map(i=>H.code[i]),0);
          return h("div",{class:"nl-rcd",title:`${rain[k].toFixed(2)} in of rain or melted snow`},[h("span",{class:"nl-rcdn",text:k?new Date(d+"T12:00").toLocaleDateString([],{weekday:"short"}):"Today"}),
            h("span",{class:"nl-rcdi"},[wxi(ico(wc,mx))]),h("span",{class:"nl-rcdt"},[h("b",{text:Math.round(dHi[k])+"°"})," ",h("i",{text:Math.round(dLo[k])+"°"})]),
            h("span",{class:"nl-rcdp",text:mx==null?"":mx+"% rain"})])});
        out.replaceChildren(h("h2",{text:"Next 7 days at the track"}),h("div",{class:"nl-rcds"},tiles));
        // next 72 hours: temperature line over rain-chance bars
        const tv=hh.map(i=>H.temp[i]),lo=Math.floor(Math.min(...tv)/10)*10,hi=Math.ceil(Math.max(...tv)/10)*10||lo+10,W2=600,H2=230,L2=34,R2=W2-8,Y=v=>20+(1-(v-lo)/((hi-lo)||10))*110,X2=k=>L2+k/(hh.length-1)*(R2-L2);
        const g=S_("svg",{viewBox:`0 0 ${W2} ${H2}`,class:"nl-rcsvg",role:"img","aria-label":"Temperature and rain chance, next 72 hours"});
        for(let v=lo;v<=hi;v+=10)g.append(S_("line",{x1:L2,x2:R2,y1:Y(v),y2:Y(v),stroke:ink,"stroke-opacity":.12}),T_(L2-4,Y(v)+4,v+"°","end",11,ink));
        hh.forEach((i,k)=>{const p=pop[i]||0;if(p)g.append(S_("rect",{x:X2(k)-2.5,y:195-p*.5,width:5,height:p*.5,rx:2,fill:p>=60?"#1d4fb8":p>=35?"#3a86e0":"#9cc7f2"}));
          if(H.time[i].endsWith("T00:00")&&k)g.append(S_("line",{x1:X2(k),x2:X2(k),y1:14,y2:196,stroke:ink,"stroke-opacity":.25,"stroke-dasharray":"3 4"}),T_(X2(k)+4,214,new Date(H.time[i]).toLocaleDateString([],{weekday:"short"}),"start",12,ink))});
        g.append(S_("path",{d:hh.map((i,k)=>(k?"L":"M")+X2(k).toFixed(1)+","+Y(H.temp[i]).toFixed(1)).join(""),fill:"none",stroke:"#d9662e","stroke-width":3,"stroke-linejoin":"round"}));
        chart72.replaceChildren(h("h2",{text:"Next 72 hours"}),h("div",{class:"nl-rcbox"},[g]),h("p",{class:"note",text:"Orange line: temperature. Blue bars: chance of rain or snow. Times are local to the track."}));
        return}
      out.replaceChildren(h("h2",{text:`${t[0]} · ${t[1]}`}),h("div",{class:"rc-days"},days),h("h3",{text:"Chance of rain, next 72 hours"}),svg,
        h("p",{class:"note",text:"Chance of rain or snow from the National Weather Service. Times are local to the track."}))}
    catch(e){console.warn("race forecast:",e);if(nl)chart72.replaceChildren();out.replaceChildren(h("p",{class:"note",text:"Couldn't load the forecast right now. The National Weather Service may be busy; try again in a little while."}))}}
  const hrs=a=>{const r=[];let s=a[0],p=a[0];for(const x of a.slice(1)){if(x===p+1){p=x;continue}r.push([s,p]);s=p=x}r.push([s,p]);const f=x=>`${x%12||12}${x<12?"am":"pm"}`;return r.map(([s2,e])=>s2===e?f(s2):`${f(s2)}–${f((e+1)%24)}`).join(", ")};
  go()};

// ------------------------------------------------------------------ Tropical: hurricane model tracks (NHC ATCF), intensity, outlooks
window.tropicalPage=function(){
  const box=h("div",{class:"tp-box"}),head=h("div",{class:"tp-storms"});
  app.append(h("h1",{text:"Tropical"}),h("p",{class:"lede tl-lede",text:"Hurricanes and tropical storms: where every model takes each storm, how strong they make it, and the National Hurricane Center's outlook."}),head,box,
    h("p",{class:"note"},["Tracks and intensity from the ",h("a",{href:"https://ftp.nhc.noaa.gov/atcf/",target:"_blank",rel:"noopener",text:"National Hurricane Center's public model guidance (ATCF)"}),". Always follow the official forecast at ",h("a",{href:"https://www.nhc.noaa.gov/",target:"_blank",rel:"noopener",text:"nhc.noaa.gov"}),"."]));
  const J=u=>fetch(u).then(r=>{if(!r.ok)throw 0;return r.json()});
  J("data/tracks/index.json?t="+Math.floor(Date.now()/6e5)).catch(()=>({storms:[]})).then(I=>{
    const S=I.storms||[];
    const outlook=h("section",{class:"tp-out"},[h("h2",{text:"7-day tropical weather outlook"}),
      h("div",{class:"tp-twos"},[["atl","Atlantic"],["pac","Eastern Pacific"]].map(([k,n])=>h("figure",{},[h("img",{src:`https://www.nhc.noaa.gov/xgtwo/two_${k}_7d0.png?t=${Math.floor(Date.now()/36e5)}`,alt:`NHC 7-day outlook, ${n}`,loading:"lazy"}),h("figcaption",{text:n})])))]);
    if(!S.length){head.replaceChildren(h("p",{class:"tp-none"},["No active tropical storms or hurricanes in the Atlantic or eastern Pacific right now. ",
        h("button",{class:"linkb",text:"See how this page looks with a past storm →",onclick(){J("tracks-demo.json").then(d=>storm(d,true)).catch(()=>{})}})]));box.replaceChildren(outlook);return}
    head.replaceChildren(...S.map((s,k)=>h("button",{class:"tp-sb","aria-pressed":String(k===0),text:`${s.cls||""} ${s.name||s.id}`.trim(),onclick(){head.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b===this)));J(`data/tracks/${s.id}.json?c=${s.cycle}`).then(d=>storm(d))}})));
    J(`data/tracks/${S[0].id}.json?c=${S[0].cycle}`).then(d=>storm(d));
    function storm(d,demo){box.replaceChildren(drawStorm(d,demo),outlook)}
  });
  function drawStorm(d,demo){
    const cy=d.cycle,c0=Date.UTC(+cy.slice(0,4),+cy.slice(4,6)-1,+cy.slice(6,8),+cy.slice(8,10)),M=Object.fromEntries(d.models.map(m=>[m[0],m]));
    const show=new Set(Object.keys(d.tracks).filter(k=>M[k]&&M[k][3]!=="statistical")),mem=Object.keys(d.tracks).filter(k=>/^AP\d\d$/.test(k));let showMem=true;
    const wrap=h("section",{class:"tp-storm"}),mapEl=h("div",{class:"tp-map"}),leg=h("div",{class:"tp-leg"}),chart=h("div",{class:"tp-chart"});
    const t=new Date(c0).toUTCString().slice(0,22).replace(":00 ","Z ");
    wrap.append(h("h2",{text:`${demo?"Example: ":""}${d.name||d.id.toUpperCase()}`}),h("p",{class:"note",text:demo?`A past storm, replayed: the ${t} model run, about 3 days before its peak. Grey lines are the 30 GFS ensemble members; black is the storm's actual path up to then.`:`Model run ${t}. Late models (GFS, Euro, HAFS) can be from the run before. Grey lines are the 30 GFS ensemble members.`}),
      h("div",{class:"tp-grid"},[mapEl,leg]),h("h3",{text:"Intensity (maximum sustained wind)"}),chart);
    setTimeout(()=>{const map=L.map(mapEl,{zoomSnap:.5,worldCopyJump:true});baseMap(map);fixSize(map,mapEl);const grp=L.layerGroup().addTo(map),all=[];
      const kt=v=>v>=137?"#c10a8a":v>=113?"#d62a22":v>=96?"#f05a20":v>=83?"#f59a1c":v>=64?"#f2c230":v>=34?"#2a9e3a":"#3a86e0";
      function draw(){grp.clearLayers();
        if(showMem)mem.forEach(k=>L.polyline(d.tracks[k].pts.map(p=>[p[1],p[2]]),{color:"#8a94a0",weight:1,opacity:.55,interactive:false}).addTo(grp));
        [...show].sort((a,b)=>(a==="OFCL")-(b==="OFCL")).forEach(k=>{const T=d.tracks[k].pts,m=M[k];const ll=T.map(p=>[p[1],p[2]]);all.push(...ll);
          L.polyline(ll,{color:m[2],weight:k==="OFCL"?4:2.4,dashArray:m[3]==="consensus"?"6 5":null}).bindTooltip(m[1]).addTo(grp);
          T.forEach(p=>{if(p[0]%24===0&&p[0]>0)L.circleMarker([p[1],p[2]],{radius:k==="OFCL"?5:3,color:m[2],weight:1,fillColor:kt(p[3]||0),fillOpacity:1}).bindTooltip(`${m[1]} · +${p[0]} h · ${p[3]??"?"} kt`).addTo(grp)})});
        if(d.best.length){const b=d.best.map(p=>[p[2],p[3]]);L.polyline(b,{color:dark()?"#fff":"#000",weight:3}).addTo(grp);all.push(...b);
          const l=d.best[d.best.length-1];L.circleMarker([l[2],l[3]],{radius:7,color:"#fff",weight:2,fillColor:kt(l[4]||0),fillOpacity:1}).bindTooltip(`Storm at ${l[0].slice(8,10)}Z: ${l[4]} kt`).addTo(grp)}}
      draw();const fit=()=>{map.invalidateSize();if(all.length)map.fitBounds(L.latLngBounds(all).pad(.15))};fit();setTimeout(fit,450);
      const items=d.models.filter(m=>d.tracks[m[0]]).filter((m,i,a)=>a.findIndex(x=>x[1]===m[1])===i);
      leg.replaceChildren(h("label",{class:"tp-li"},[h("input",{type:"checkbox",checked:showMem,onchange(){showMem=this.checked;draw()}}),h("i",{style:"background:#8a94a0"}),`GFS ensemble members (${mem.length})`]),
        ...items.map(m=>h("label",{class:"tp-li"+(m[3]==="statistical"?" stat":"")},[h("input",{type:"checkbox",checked:show.has(m[0]),onchange(){this.checked?show.add(m[0]):show.delete(m[0]);draw();inten()}}),h("i",{style:`background:${m[2]}`}),m[1]])),
        h("p",{class:"note",text:"Dots every 24 hours, coloured by strength: blue depression, green tropical storm, yellow to red category 1–4, pink category 5."}));
      function inten(){const W=1000,Ht=300,Lf=46,Rt=W-12,Tp=12,B=Ht-30,ks=Object.keys(d.tracks).filter(k=>(show.has(k)||(M[k]&&M[k][3]==="statistical"))&&M[k]);
        const mx=Math.max(70,...ks.flatMap(k=>d.tracks[k].pts.map(p=>p[3]||0)),...d.best.map(p=>p[4]||0)),tm=Math.max(120,...ks.flatMap(k=>d.tracks[k].pts.map(p=>p[0])));
        const X=f=>Lf+f/tm*(Rt-Lf),Y=v=>B-v/(mx+10)*(B-Tp),svg=S_("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart",role:"img","aria-label":"Intensity forecasts"}),ink=dark()?"#dde3ea":"#1b2430";
        [[34,"TS"],[64,"Cat 1"],[83,"Cat 2"],[96,"Cat 3"],[113,"Cat 4"],[137,"Cat 5"]].filter(x=>x[0]<mx+10).forEach(([v,n])=>svg.append(S_("line",{x1:Lf,x2:Rt,y1:Y(v),y2:Y(v),stroke:kt(v),"stroke-dasharray":"4 4"}),T_(Rt-4,Y(v)-3,n,"end",10,kt(v))));
        for(let f=0;f<=tm;f+=24)svg.append(T_(X(f),Ht-10,`+${f}h`,"mid",10,ink));for(let v=0;v<=mx;v+=20)svg.append(T_(Lf-6,Y(v)+4,v,"end",10,ink));
        ks.forEach(k=>{const P=d.tracks[k].pts.filter(p=>p[3]!=null);if(P.length<2)return;svg.append(S_("path",{d:P.map((p,i)=>(i?"L":"M")+X(p[0]).toFixed(1)+","+Y(p[3]).toFixed(1)).join(""),fill:"none",stroke:M[k][2],"stroke-width":k==="OFCL"?3.5:1.8,"stroke-dasharray":M[k][3]==="statistical"?"3 3":null}))});
        svg.append(T_(Lf,Tp+10,"knots","start",10,ink));chart.replaceChildren(svg)}
      inten()},0);
    return wrap}
};

// ---- Model accuracy scorecard (accuracy.html). scripts/verify.py scores every model's airport forecasts against the
// stations' own readings each day and writes verif/score.json to the map storage; this page only displays it.
window.accuracyPage=async function(){
  const met=typeof UNITS==="function"&&UNITS()==="metric";
  const KIND={t:{name:"Temperature",unit:met?"°C":"°F",k:met?5/9:1,dec:1,hi:7,what:"How many degrees the forecast temperature was off, on average, hour by hour."},
    w:{name:"Wind",unit:met?"km/h":"mph",k:met?1.609:1,dec:1,hi:9,what:"How far off the forecast wind speed was, on average, hour by hour."},
    p:{name:"Rain & snow",unit:met?"mm":"in",k:met?25.4:1,dec:met?1:2,hi:.35,what:"How far off the 24-hour rain and melted-snow total was, and how often the model was right about wet or dry."}};
  const S={win:"7",kind:"t"};
  const box=h("div",{class:"acc nounits"}),ctl=h("div",{class:"acc-ctl"}),top=h("div",{hidden:true}),cards=h("div",{hidden:true});      // top, cards: filled by scores.js
  app.append(h("div",{class:"sb nounits"},[h("div",{class:"sb-in"},[h("h1",{text:"Model accuracy"}),h("p",{text:"Which forecast has been closest? We check them against what weather stations then measured. Smaller numbers are better."}),h("p",{},[h("a",{href:"scoreboard.html",text:"See the scoreboard, with our report card and storms"})])]),top,
    h("section",{id:"grades"},[h("div",{class:"sb-in"},[h("h2",{text:"Live grades, every model"}),h("p",{text:"Every day, forecasts for about 115 US cities are graded against the airport stations’ hourly readings. Each number is the average miss."})]),h("br"),ctl,box]),cards]));
  let J=null;
  let fetched=false;try{const r=await fetch("https://maps.communicatewx.com/verif/score.json?t="+Math.floor(Date.now()/6e5));fetched=r.ok||r.status===404;if(r.ok)J=await r.json()}catch(e){}
  const mt=typeof myTown==="function"?myTown():null,close=mt&&mt.lat!=null?((J||{}).towns||[]).filter(t=>t.lat!=null).map(t=>[(t.lat-mt.lat)**2+((t.lon-mt.lon)*Math.cos(mt.lat*Math.PI/180))**2,t.id]).sort((a,b)=>a[0]-b[0])[0]:null;
  window.scoreCards({live:J,town:close&&close[0]<30?close[1]:null}).then(C=>{if(J)J.names={...J.names,...C.NM};top.replaceWith(C.sec("answer",true),C.sec("explain"));cards.replaceWith(...[C.sec("ahead",true),C.sec("lean"),C.sec("rain",true),C.sec("hard")].filter(Boolean),met?h("p",{class:"nt",text:"The cards outside the live grades use °F and inches."}):"");if(J&&J.win)draw()}).catch(e=>{console.warn("score cards:",e);top.remove();cards.remove()});
  const fmtD=d=>d?new Date(Date.UTC(+d.slice(0,4),+d.slice(4,6)-1,+d.slice(6,8),12)).toLocaleDateString([],{month:"short",day:"numeric"}):"";
  const empty=t=>box.replaceChildren(h("div",{class:"acc-card"},[h("h2",{text:"The scorecard is just getting started"}),h("p",{text:t}),
    h("p",{class:"note",text:"Scores need a finished day to compare against. One-day-ahead scores show up first; the 7-day column takes a week to fill in, because a 7-day forecast can't be checked until that day arrives."})]));
  if(!J&&!fetched){box.replaceChildren(h("div",{class:"acc-card"},[h("h2",{text:"Couldn't load the scorecard"}),h("p",{text:"The map server didn't answer. Try again in a minute."})]));return}
  if(!J||!J.win){empty("No scores have been written yet. Check back tomorrow.");return}
  try{if(typeof M!=="undefined"&&!M)M=await loadManifest()}catch(e){}
  const seg=(items,cur,pick)=>h("div",{class:"acc-seg",role:"group"},items.map(([v,t])=>h("button",{text:t,"aria-pressed":String(v===cur),onclick(){pick(v)}})));
  const tone=(v,hi)=>{const x=Math.max(0,Math.min(1,v/hi));return`hsla(${Math.round(135-135*x)},68%,45%,.24)`};
  const NEW=window.newModels?window.newModels(J):new Set(),nm=id=>(J.names[id]||id)+(NEW.has(id)?" (new)":"");
  const num=(v,K)=>(v*K.k).toFixed(K.dec);
  const order=W=>Object.keys(W.models).map(id=>{const t=W.models[id][S.kind]||{};let a=0,n=0;for(const d of["1","2","3"])if(t[d]){a+=t[d][0]*t[d][2];n+=t[d][2]}return{id,s:n?a/n:1e9,n}}).filter(x=>x.n).sort((a,b)=>a.s-b.s);
  const PAL=["#4a9bea","#e8684a","#2fb574","#a97be8","#f2a900","#2bb8b8","#e0559a","#9db0c5","#b98b4a","#7f86f0"];
  function table(W){const K=KIND[S.kind],rows=order(W),days=[...new Set(rows.flatMap(r=>Object.keys(W.models[r.id][S.kind])))].map(Number).sort((a,b)=>a-b);
    if(!rows.length)return h("p",{class:"note",text:`No ${K.name.toLowerCase()} scores for this period yet.`});
    const best={};days.forEach(d=>{best[d]=Math.min(...rows.filter(r=>!NEW.has(r.id)).map(r=>(W.models[r.id][S.kind][d]||[1e9])[0]))});
    const head=h("tr",{},[h("th",{text:"Model"}),...days.map(d=>h("th",{text:d===1?"1 day ahead":d+" days"})),S.kind==="t"?h("th",{text:"Tends to run"}):null]);
    const first=rows.findIndex(r=>!NEW.has(r.id)),body=rows.map((r,i)=>{const t=W.models[r.id][S.kind];let b=0,n=0;for(const d of["1","2","3"])if(t[d]){b+=t[d][1]*t[d][2];n+=t[d][2]}b=n?b/n:0;
      return h("tr",{},[h("th",{},[i===first?h("span",{class:"acc-top",title:"Closest over days 1 to 3",text:"★ "}):null,nm(r.id)]),
        ...days.map(d=>{const c=t[d];if(!c)return h("td",{class:"acc-na",text:"–"});
          const td=h("td",{class:c[0]===best[d]?"acc-best":"",title:`${c[2].toLocaleString()} checks`+(S.kind==="p"?`, right about wet or dry ${c[3]}% of the time`:"")},[num(c[0],K),S.kind==="p"?h("small",{text:` ${c[3]}%`}):null]);td.style.background=tone(c[0],K.hi*(S.kind==="p"?1:Math.min(1.6,.6+d*.12)));return td}),
        S.kind==="t"?h("td",{class:"acc-bias",text:Math.abs(b)<.3?"about right":`${num(Math.abs(b),K)}${K.unit} too ${b>0?"warm":"cold"}`}):null])});
    return h("div",{class:"tw",tabindex:"0"},[h("table",{class:"acc-t"},[h("thead",{},[head]),h("tbody",{},body)])])}
  function near(){const T=J.towns||[];if(!T.length)return null;const me=typeof myTown==="function"?myTown():null;
    let best=null,bd=1e9;if(me&&me.lat!=null)T.forEach(t=>{if(t.lat==null)return;const d=(t.lat-me.lat)**2+((t.lon-me.lon)*Math.cos(me.lat*Math.PI/180))**2;if(d<bd){bd=d;best=t}});
    const pick=h("select",{"aria-label":"City",onchange(){draw(T.find(t=>t.id===pick.value))}},T.slice().sort((a,b)=>(a.n||"").localeCompare(b.n||"")).map(t=>h("option",{value:t.id,text:`${t.n||t.id} (${t.st||""})`})));
    const list=h("div",{class:"acc-bars"}),K=KIND.t;
    function draw(t){if(!t)return;pick.value=t.id;const rows=Object.entries(t.m).sort((a,b)=>a[1]-b[1]),mx=Math.max(...rows.map(r=>r[1]),.1);
      const first=rows.findIndex(r=>!NEW.has(r[0]));list.replaceChildren(...rows.map(([id,v],i)=>{const bar=h("i");bar.style.width=Math.max(4,v/mx*100)+"%";bar.style.background=tone(v,K.hi);
        return h("div",{class:"acc-bar"},[h("span",{text:(i===first?"★ ":"")+nm(id)}),h("div",{},[bar]),h("b",{text:num(v,K)+K.unit})])}))}
    draw(best&&bd<30?best:T.find(t=>t.id==="KDCA")||T[0]);
    return h("div",{class:"acc-card"},[h("div",{class:"acc-h"},[h("h2",{text:"Closest for a city near you"}),pick]),h("p",{class:"note",text:"Average temperature miss 1 to 3 days ahead at that city's airport over the last 30 days. Shorter bars are better."}),list])}
  function trend(){const T=J.trend||{},ids=Object.keys(T).filter(id=>T[id].length>=3);if(!ids.length)return null;const K=KIND.t;
    const days=[...new Set(ids.flatMap(id=>T[id].map(x=>x[0])))].sort(),mx=Math.max(...ids.flatMap(id=>T[id].map(x=>x[1])))*K.k*1.1,W=innerWidth<760?420:1000,Ht=300,L=48,R=30,Tp=14,B=34;
    const X=d=>L+(days.length>1?days.indexOf(d)/(days.length-1):.5)*(W-L-R),Y=v=>Tp+(Ht-Tp-B)*(1-v*K.k/mx),svg=S_("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"acc-svg",role:"img","aria-label":"Daily temperature miss by model"});
    for(let g=0;g<=4;g++){const v=mx*g/4,y=Tp+(Ht-Tp-B)*(1-g/4);svg.append(S_("line",{x1:L,x2:W-R,y1:y,y2:y,stroke:"currentColor","stroke-opacity":.15}),T_(L-6,y+4,v.toFixed(1)+"°","end",12))}
    days.forEach((d,i)=>{if(i%Math.ceil(days.length/(W<500?4:8))===0)svg.append(T_(X(d),Ht-10,fmtD(d),"mid",W<500?14:12))});
    ids.forEach((id,i)=>svg.append(S_("path",{d:T[id].map((x,k)=>(k?"L":"M")+X(x[0]).toFixed(1)+","+Y(x[1]).toFixed(1)).join(" "),fill:"none",stroke:PAL[i%PAL.length],"stroke-width":2.4,"stroke-linejoin":"round"})));
    const key=h("div",{class:"acc-key"},ids.map((id,i)=>{const sw=h("i");sw.style.background=PAL[i%PAL.length];return h("span",{},[sw,J.names[id]||id])}));
    return h("div",{class:"acc-card"},[h("h2",{text:"Day by day"}),h("p",{class:"note",text:"Average temperature miss 1 to 3 days ahead, for each day that was checked. Lines that sit lower were closer."}),key,svg])}
  function draw(){const W=J.win[S.win]||{models:{}},K=KIND[S.kind];
    ctl.replaceChildren(seg(Object.entries(KIND).map(([k,v])=>[k,v.name]),S.kind,v=>{S.kind=v;draw()}),seg([["7","Last 7 days"],["30","Last 30 days"]],S.win,v=>{S.win=v;draw()}));
    if(!Object.keys(W.models).length){empty(J.first?`Forecasts have been collected since ${fmtD(J.first)}. The first scores appear once a full day has been checked.`:"Forecasts are being collected now. The first scores appear tomorrow.");return}
    box.replaceChildren(h("div",{class:"acc-card"},[h("h2",{text:`${K.name}: average miss (${K.unit})`}),h("p",{class:"note",text:`${K.what} ${W.days<+S.win?`Based on the ${W.days} day${W.days===1?"":"s"} checked so far (${fmtD(W.from)} to ${fmtD(W.to)}).`:`${fmtD(W.from)} to ${fmtD(W.to)}.`} ★ marks the closest model 1 to 3 days ahead; the best score in each column is bold.${NEW.size?" Models marked “new” have only a day or so of grades, so they can’t win yet.":""}`}),table(W)]),
      near(),trend(),
      h("details",{class:"acc-card acc-how"},[h("summary",{text:"How this is scored"}),
        h("p",{text:`Each finished model run's forecast is saved for ${J.airports||115} big-city airports across the US, using the same numbers the Meteograms page shows (the nearest model grid point on land). When the hour arrives, the forecast is compared with the airport station's own hourly report. "1 day ahead" means the forecast was made 1 to 24 hours before; "2 days" 25 to 48 hours, and so on.`}),
        h("p",{text:"Rain and snow compare the 24 hours ending at 7 AM Eastern (12Z), melted, for the models that forecast in 6-hour steps. The percentage is how often the model was right about wet (at least 0.01 in) or dry."}),
        h("p",{text:"A model's grid point is not the airport itself, so a small miss is built in, more in the mountains and on the coast. Short stretches can flatter or punish a model: a quiet week is easy, a big front is hard. The 30-day view is the fairer one. Short-range models (HRRR, RRFS) only forecast 2 to 3 days, and a few days of scores is too little to call a winner."}),
        h("p",{class:"note"},["Observations: ",h("a",{href:"https://mesonet.agron.iastate.edu/",rel:"noopener",target:"_blank",text:"Iowa Environmental Mesonet"})," (NWS and FAA airport stations). Updated ",new Date(J.at).toLocaleString([],{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}),"."])]))}
  draw()};
