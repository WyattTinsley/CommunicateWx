// CommunicateWx tools that need no files of our own: Soundings & Cross Sections (any point, any model, from
// Open-Meteo's free model API), Observations (IEM station data + NOHRSC observed snowfall) and Race Weather.
const OM="https://api.open-meteo.com/v1/forecast";
const OM_MODELS=[["gfs_seamless","GFS",16],["ecmwf_ifs025","ECMWF IFS (Euro)",15],["ecmwf_aifs025_single","ECMWF AIFS (Euro AI)",15],["gem_seamless","CMC GDPS / RGEM",10],
  ["icon_seamless","ICON (German)",7],["ncep_hrrr_conus","HRRR",2]];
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
const fmtT=(iso,tz)=>new Date(iso).toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric",...(tz?{timeZone:tz}:{})});
const omCredit=()=>h("p",{class:"note"},["Model data from ",h("a",{href:"https://open-meteo.com/",target:"_blank",rel:"noopener",text:"Open-Meteo.com"})," (CC BY 4.0), which serves the raw NOAA, ECMWF, DWD and Environment Canada model output."]);

// ------------------------------------------------------------------ Soundings & Cross Sections
window.soundingPage=function(){
  const st=(()=>{try{return JSON.parse(localStorage.getItem("cwx.snd")||"{}")}catch(e){return{}}})();
  const S={mode:st.mode||"snd",model:st.model||"gfs_seamless",pt:st.pt||[37.08,-76.36],a:st.a||null,b:st.b||null,i:0,data:null,xs:null};
  const save=()=>{try{localStorage.setItem("cwx.snd",JSON.stringify({mode:S.mode,model:S.model,pt:S.pt,a:S.a,b:S.b}))}catch(e){}};
  const mapEl=h("div",{class:"tl-map"}),out=h("div",{class:"tl-out"}),msg=h("p",{class:"tl-msg"});
  const msel=h("select",{"aria-label":"Model"},OM_MODELS.map(([k,n])=>h("option",{value:k,text:n,selected:k===S.model})));
  const modeB=[["snd","Sounding (Skew-T)"],["xs","Cross section"]].map(([k,t])=>h("button",{text:t,"aria-pressed":String(S.mode===k),onclick(){S.mode=k;modeB.forEach(b=>b.setAttribute("aria-pressed",String(b===this)));save();draw();load()}}));
  const sl=h("input",{type:"range",min:0,max:0,value:0,"aria-label":"Forecast hour"}),when=h("b",{class:"tl-when"});
  const prev=h("button",{class:"btn2",text:"◀","aria-label":"Earlier hour",onclick(){step(-1)}}),next=h("button",{class:"btn2",text:"▶","aria-label":"Later hour",onclick(){step(1)}});
  app.append(h("h1",{text:"Soundings & Cross Sections"}),
    h("p",{class:"lede tl-lede",text:"Pick a model, then tap the map. Sounding: a Skew-T for that exact spot. Cross section: tap a start and an end point to slice through the atmosphere between them."}),
    h("div",{class:"tl-bar"},[h("div",{class:"seg"},modeB),h("label",{class:"selb"},[h("span",{text:"Model"}),msel])]),
    h("div",{class:"tl-grid"},[mapEl,h("div",{},[h("div",{class:"tl-time"},[prev,sl,next,when]),msg,out])]),omCredit());
  const map=L.map(mapEl,{zoomSnap:.5,worldCopyJump:true}).setView(S.pt,5);baseMap(map);fixSize(map,mapEl);
  let mk=[],line=null;
  function draw(){mk.forEach(m=>map.removeLayer(m));mk=[];if(line){map.removeLayer(line);line=null}
    const dot=(ll,lab)=>{const m=L.circleMarker(ll,{radius:7,color:"#fff",weight:2,fillColor:"#f2a900",fillOpacity:1}).addTo(map);if(lab)m.bindTooltip(lab,{permanent:true,direction:"top",offset:[0,-8]});mk.push(m)};
    if(S.mode==="snd")dot(S.pt);
    else{if(S.a)dot(S.a,"A");if(S.b)dot(S.b,"B");if(S.a&&S.b)line=L.polyline([S.a,S.b],{color:"#f2a900",weight:3,dashArray:"6 5"}).addTo(map)}}
  map.on("click",e=>{const ll=[+e.latlng.lat.toFixed(3),+e.latlng.lng.toFixed(3)];
    if(S.mode==="snd")S.pt=ll;else if(!S.a||S.b){S.a=ll;S.b=null}else S.b=ll;save();draw();load()});
  msel.onchange=()=>{S.model=msel.value;save();load()};
  sl.oninput=()=>{S.i=+sl.value;render()};
  function step(d){S.i=Math.max(0,Math.min(+sl.max,S.i+d));sl.value=S.i;render()}
  let gen=0;
  async function load(){const g=++gen,days=(OM_MODELS.find(m=>m[0]===S.model)||[])[2]||7;
    if(S.mode==="xs"&&!(S.a&&S.b)){out.replaceChildren();msg.textContent=S.a?"Now tap the end point (B).":"Tap the start point (A) on the map.";return}
    msg.textContent="Loading…";
    try{
      if(S.mode==="snd"){
        const v=["temperature","dew_point","wind_speed","wind_direction","geopotential_height"].flatMap(k=>SND_P.map(p=>`${k}_${p}hPa`));
        const u=`${OM}?latitude=${S.pt[0]}&longitude=${S.pt[1]}&hourly=${v.join(",")},surface_pressure,temperature_2m,dew_point_2m,wind_speed_10m,wind_direction_10m&models=${S.model}&wind_speed_unit=kn&timezone=auto&forecast_days=${Math.min(16,days)}`;
        const j=await fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});if(g!==gen)return;
        const H=j.hourly,ok=H.time.map((t,i)=>H[`temperature_850hPa`][i]!=null);const idx=H.time.map((t,i)=>i).filter(i=>ok[i]&&(H.time.length<200||i%1===0));
        S.data={j,idx};
      }else{
        const n=28,pts=Array.from({length:n},(_,k)=>[S.a[0]+(S.b[0]-S.a[0])*k/(n-1),S.a[1]+(S.b[1]-S.a[1])*k/(n-1)]);
        const P=[1000,950,925,900,850,800,750,700,650,600,550,500,450,400,350,300,250,200];
        const v=["temperature","relative_humidity","wind_speed","wind_direction"].flatMap(k=>P.map(p=>`${k}_${p}hPa`));
        const u=`${OM}?latitude=${pts.map(p=>p[0].toFixed(3)).join(",")}&longitude=${pts.map(p=>p[1].toFixed(3)).join(",")}&hourly=${v.join(",")},surface_pressure&models=${S.model}&wind_speed_unit=kn&timezone=GMT&forecast_days=${Math.min(10,days)}`;
        const j=await fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});if(g!==gen)return;
        const L_=Array.isArray(j)?j:[j],H0=L_[0].hourly,idx=H0.time.map((t,i)=>i).filter(i=>H0[`temperature_850hPa`][i]!=null);
        S.data={L:L_,P,pts,idx};
      }
      const now=Date.now(),I=S.data.idx,T0=S.mode==="snd"?S.data.j.hourly.time:S.data.L[0].hourly.time;
      const k=I.findIndex(i=>Date.parse(T0[i]+(S.mode==="snd"?"":"Z"))>=now-36e5);
      sl.max=Math.max(0,I.length-1);S.i=Math.max(0,k);sl.value=S.i;msg.textContent="";render()}
    catch(e){if(g===gen){msg.textContent="Couldn't load that model here ("+(e.message||e)+"). Some models only cover North America or part of it; try another model or spot.";out.replaceChildren()}}}
  function render(){if(!S.data)return;
    if(S.mode==="snd"){const{j,idx}=S.data,i=idx[S.i],H=j.hourly;when.textContent=fmtT(H.time[i]+":00"+(j.utc_offset_seconds!=null?off(j.utc_offset_seconds):""),j.timezone);
      out.replaceChildren(...skewT(H,i,j))}
    else{const{L:Ls,idx}=S.data,i=idx[S.i];when.textContent=fmtT(Ls[0].hourly.time[i]+":00Z");out.replaceChildren(...xsect(i))}}
  const off=s=>{const a=Math.abs(s)/60,hh=String(Math.floor(a/60)).padStart(2,"0"),mm=String(a%60).padStart(2,"0");return(s<0?"-":"+")+hh+":"+mm};
  // ---- Skew-T log-P
  function skewT(H,i,j){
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
    const mn=OM_MODELS.find(m=>m[0]===S.model)[1];
    return[h("div",{class:"snd-wrap"},[svg,h("div",{class:"snd-side"},[h("h3",{text:"What it shows"}),h("ul",{class:"snd-say"},notes.map(t=>h("li",{text:t}))),
      h("p",{class:"note",text:`${mn} at ${S.pt[0].toFixed(2)}°, ${S.pt[1].toFixed(2)}° (model ground ${j.elevation!=null?Math.round(j.elevation*3.281).toLocaleString()+" ft":"?"}). Red: temperature, green: dew point, barbs: wind (kt). Where the lines touch, the air is saturated.`})])])]}
  // ---- Cross section: moisture shading, temperature lines (0 °C in bold blue), wind barbs
  function xsect(i){const{L:Ls,P,pts}=S.data,n=Ls.length;
    const W=1000,Ht=560,Lf=56,Rt=W-20,T0=20,B0=Ht-54,y=p=>T0+(Math.log(p)-Math.log(200))/(Math.log(1000)-Math.log(200))*(B0-T0),X=k=>Lf+k/(n-1)*(Rt-Lf);
    const dk=dark(),ink=dk?"#dde3ea":"#1b2430",gr=dk?"#3a4654":"#d5dbe2";
    const svg=S_("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart xsvg",role:"img","aria-label":"Cross section"});
    const v=(k,c,p)=>Ls[c].hourly[`${k}_${p}hPa`][i];
    // relative humidity shading
    for(let c=0;c<n;c++)for(let q=0;q<P.length;q++){const rh=v("relative_humidity",c,P[q]);if(rh==null||rh<70)continue;
      const x0=c?(X(c-1)+X(c))/2:X(0),x1=c<n-1?(X(c)+X(c+1))/2:X(n-1),pa=q?Math.sqrt(P[q]*P[q-1]):1000,pb=q<P.length-1?Math.sqrt(P[q]*P[q+1]):200;
      svg.append(S_("rect",{x:x0,y:y(pa),width:x1-x0+.5,height:y(pb)-y(pa)+.5,fill:rh>=90?"#3fae49":rh>=80?"#7cce6a":"#b5e6a3","fill-opacity":dk?.55:.7}))}
    // temperature lines (marching squares on the grid of columns x levels)
    const G=P.map(p=>Ls.map((_,c)=>v("temperature",c,p))),seg=lev=>{let d="";for(let q=0;q<P.length-1;q++)for(let c=0;c<n-1;c++){
        const a=G[q][c],b=G[q][c+1],e=G[q+1][c+1],f=G[q+1][c];if([a,b,e,f].some(z=>z==null))continue;
        const cr=[];const ed=(v1,v2,p1,p2)=>{if((v1-lev)*(v2-lev)<0){const t=(lev-v1)/(v2-v1);cr.push([p1[0]+(p2[0]-p1[0])*t,p1[1]+(p2[1]-p1[1])*t])}};
        const A=[X(c),y(P[q])],B=[X(c+1),y(P[q])],E=[X(c+1),y(P[q+1])],F=[X(c),y(P[q+1])];ed(a,b,A,B);ed(b,e,B,E);ed(e,f,E,F);ed(f,a,F,A);
        for(let k=0;k+1<cr.length;k+=2)d+=`M${cr[k][0].toFixed(1)},${cr[k][1].toFixed(1)}L${cr[k+1][0].toFixed(1)},${cr[k+1][1].toFixed(1)}`}return d};
    for(let t=-60;t<=40;t+=5){const d=seg(t);if(!d)continue;svg.append(S_("path",{d,fill:"none",stroke:t===0?"#2563eb":t<0?(dk?"#7aa7e8":"#5b7fbf"):(dk?"#e88a7a":"#c0563f"),"stroke-width":t===0?3:1,"stroke-dasharray":t===0?null:"4 3"}))}
    // ground
    const gp=Ls.map(l=>l.hourly.surface_pressure[i]);let gd=`M${X(0)},${B0}`;gp.forEach((p,c)=>{gd+=`L${X(c)},${y(Math.min(1000,Math.max(200,p||1000)))}`});gd+=`L${X(n-1)},${B0}Z`;
    svg.append(S_("path",{d:gd,fill:dk?"#3b3226":"#8a7a62"}));
    [1000,925,850,700,500,400,300,250,200].forEach(p=>{svg.append(S_("line",{x1:Lf,x2:Rt,y1:y(p),y2:y(p),stroke:gr,"stroke-opacity":.6}),T_(Lf-6,y(p)+4,p,"end",11,ink))});
    for(let c=0;c<n;c+=3)[850,700,500,300].forEach(p=>{const ws=v("wind_speed",c,p),wd=v("wind_direction",c,p);if(ws==null)return;const g2=S_("g",{transform:`translate(${X(c)},${y(p)})`});
      const dir=wd*Math.PI/180,len=22,ux=Math.sin(dir),uy=-Math.cos(dir),px=-uy,py=ux;g2.append(S_("line",{x1:0,y1:0,x2:ux*len,y2:uy*len,stroke:ink,"stroke-width":1.2}));
      let s=Math.round(ws/5)*5,pos=len;while(s>=50){g2.append(S_("path",{d:`M${ux*pos},${uy*pos} L${ux*pos+px*9},${uy*pos+py*9} L${ux*(pos-6)},${uy*(pos-6)} Z`,fill:ink}));pos-=7;s-=50}
      while(s>=10){g2.append(S_("line",{x1:ux*pos,y1:uy*pos,x2:ux*pos+px*9,y2:uy*pos+py*9,stroke:ink,"stroke-width":1.2}));pos-=4;s-=10}if(s>=5)g2.append(S_("line",{x1:ux*pos,y1:uy*pos,x2:ux*pos+px*5,y2:uy*pos+py*5,stroke:ink,"stroke-width":1.2}));svg.append(g2)});
    svg.append(S_("rect",{x:Lf,y:T0,width:Rt-Lf,height:B0-T0,fill:"none",stroke:ink}));
    const km=(()=>{const r=Math.PI/180,a=S.a,b=S.b,d=2*6371*Math.asin(Math.sqrt(Math.sin((b[0]-a[0])*r/2)**2+Math.cos(a[0]*r)*Math.cos(b[0]*r)*Math.sin((b[1]-a[1])*r/2)**2));return d})();
    [0,.25,.5,.75,1].forEach(f=>svg.append(T_(Lf+f*(Rt-Lf),B0+18,`${Math.round(km*f*.6214)} mi`,"mid",11,ink)));
    svg.append(T_(Lf,B0+40,"A","start",13,ink,{"font-weight":700}),T_(Rt,B0+40,"B","end",13,ink,{"font-weight":700}),T_(W/2,B0+40,"Pressure (mb) up the side; distance from A to B along the bottom","mid",11,ink));
    const mn=OM_MODELS.find(m=>m[0]===S.model)[1];
    return[svg,h("p",{class:"note",text:`${mn}. Green shading: relative humidity 70% / 80% / 90%+ (cloud and precipitation). Lines: temperature every 5 °C, red above freezing, blue below, the thick blue line is 0 °C. Where the 0 °C line dips to the ground is the rain/snow line; a red loop above blue air near the ground means sleet or freezing rain. Brown: the ground.`})]}
  draw();load()};

// ------------------------------------------------------------------ Observations (IEM station data, NOHRSC snowfall)
const OBS_VARS=[["tmpf","Temperature","°F"],["dwpf","Dew point","°F"],["feel","Feels like","°F"],["wind","Wind & gusts","kt"],["max_tmpf","Today's high","°F"],["min_tmpf","Today's low","°F"],
  ["pday","Today's precipitation","in"],["snow","Today's snowfall (reports)","in"],["max_gust","Today's peak gust","kt"],["mslp","Sea level pressure","mb"],["vsby","Visibility","mi"]];
const TCOL=[[-20,"#b9a2e8"],[0,"#6c4bc4"],[10,"#3a5fd0"],[20,"#2d8fe0"],[32,"#4fc3e8"],[40,"#59b86a"],[50,"#b6d94a"],[60,"#f2e04a"],[70,"#f5a93a"],[80,"#ee6a2a"],[90,"#d62a22"],[100,"#a0141c"]];
const tcolO=v=>{let c=TCOL[0][1];for(const [t,cc] of TCOL)if(v>=t)c=cc;return c};
window.obsPage=function(){
  const st=(()=>{try{return JSON.parse(localStorage.getItem("cwx.obs")||"{}")}catch(e){return{}}})();
  const S={tab:st.tab||"st",v:st.v||"tmpf",sn:st.sn||"24h",center:st.center||[38.5,-92],zoom:st.zoom||5};
  const save=()=>{try{const c=map.getCenter();localStorage.setItem("cwx.obs",JSON.stringify({tab:S.tab,v:S.v,sn:S.sn,center:[c.lat,c.lng],zoom:map.getZoom()}))}catch(e){}};
  const mapEl=h("div",{class:"ob-map"}),when=h("span",{class:"ob-when"}),key=h("div",{class:"ob-key"});
  const vsel=h("select",{"aria-label":"What to show"},OBS_VARS.map(([k,n])=>h("option",{value:k,text:n,selected:k===S.v})));
  const ssel=h("select",{"aria-label":"Snowfall period"},[["24h","Last 24 hours"],["48h","Last 48 hours"],["72h","Last 72 hours"],["season","Season to date"]].map(([k,n])=>h("option",{value:k,text:n,selected:k===S.sn})));
  const tabs=[["st","Station observations"],["snow","Observed snowfall"]].map(([k,t])=>h("button",{text:t,"aria-pressed":String(S.tab===k),onclick(){S.tab=k;tabs.forEach(b=>b.setAttribute("aria-pressed",String(b===this)));save();show()}}));
  const vl=h("label",{class:"selb"},[h("span",{text:"Show"}),vsel]),sl=h("label",{class:"selb"},[h("span",{text:"Period"}),ssel]);
  const snowImg=h("img",{class:"ob-snow",alt:"NOHRSC observed snowfall analysis"}),snowBox=h("div",{class:"ob-snowbox",hidden:true},[snowImg,h("p",{class:"note"},["Observed snowfall from the ",h("a",{href:"https://www.nohrsc.noaa.gov/snowfall/",target:"_blank",rel:"noopener",text:"National Gridded Snowfall Analysis (NOAA NOHRSC)"}),", built from snow reports, radar and models. Updated every 6 hours."])]);
  app.append(h("h1",{text:"Observations"}),h("p",{class:"lede tl-lede",text:"What's happening right now: the latest reading from about 2,500 airport weather stations, and how much snow actually fell."}),
    h("div",{class:"tl-bar"},[h("div",{class:"seg"},tabs),vl,sl,when]),mapEl,key,snowBox,
    h("p",{class:"note"},["Station data: NWS/FAA ASOS and AWOS stations via the ",h("a",{href:"https://mesonet.agron.iastate.edu/",target:"_blank",rel:"noopener",text:"Iowa Environmental Mesonet"}),". \"Today\" runs from local midnight at each station."]));
  const map=L.map(mapEl,{zoomSnap:.5,worldCopyJump:true}).setView(S.center,S.zoom);baseMap(map);fixSize(map,mapEl);
  map.on("moveend",()=>{save();plot()});
  const layer=L.layerGroup().addTo(map);let D=null;
  async function data(){if(D&&Date.now()-D.t<5*6e4)return D;const j=await fetch("data/obs.json?t="+Math.floor(Date.now()/3e5)).then(r=>{if(!r.ok)throw 0;return r.json()});D={...j,t:Date.now()};return D}
  function val(o){const k=S.v;if(k==="wind")return o.sknt;if(k==="mslp")return o.mslp;return o[k]}
  function txt(o){const k=S.v,v=val(o);if(v==null)return null;if(k==="wind")return(o.sknt<1?"calm":`${Math.round(o.sknt)}`+(o.gust?`G${Math.round(o.gust)}`:""));
    if(k==="pday"||k==="snow")return v<.005?(v>0?"T":"0"):v.toFixed(k==="snow"?1:2).replace(/^0/,"");if(k==="vsby")return v>=10?"10":String(+v.toFixed(1));if(k==="mslp")return String(Math.round(v));return String(Math.round(v))}
  function col(o){const k=S.v,v=val(o);if(["tmpf","dwpf","feel","max_tmpf","min_tmpf"].includes(k))return tcolO(v);
    if(k==="pday")return v>=1?"#5a3fc4":v>=.5?"#1d4fb8":v>=.1?"#2f8f5b":v>0?"#7cce6a":"#9aa4ae";if(k==="snow")return v>=6?"#7a2ab0":v>=2?"#1a46b8":v>0?"#4a90e2":"#9aa4ae";
    if(k==="wind"||k==="max_gust"){const g=k==="wind"?(o.gust||o.sknt):v;return g>=50?"#a0141c":g>=35?"#ee6a2a":g>=25?"#f2b230":g>=15?"#3a86e0":"#8aa0b3"}
    if(k==="vsby")return v<1?"#d62a22":v<3?"#f2b230":v<5?"#3a86e0":"#8aa0b3";return dark()?"#e6eef5":"#1b2430"}
  async function plot(){if(S.tab!=="st")return;let d;try{d=await data()}catch(e){when.textContent="Couldn't load the observations. Try again in a minute.";return}
    layer.clearLayers();const b=map.getBounds().pad(.05),z=map.getZoom(),minPx=z>=8?26:z>=6?30:34,taken=[];
    const list=d.st.filter(o=>b.contains([o.lat,o.lon])&&val(o)!=null).sort((a,c)=>(c.big||0)-(a.big||0));
    for(const o of list){const p=map.latLngToContainerPoint([o.lat,o.lon]);if(taken.some(q=>Math.abs(q.x-p.x)<minPx&&Math.abs(q.y-p.y)<16))continue;taken.push(p);
      const t=txt(o);if(t==null)continue;
      const html=`<span style="color:${col(o)}">${t}</span>`+(S.v==="wind"&&o.sknt>=1&&o.drct!=null?`<i style="transform:rotate(${o.drct+180}deg)">↑</i>`:"");
      L.marker([o.lat,o.lon],{icon:L.divIcon({className:"ob-pt",html,iconSize:[44,18],iconAnchor:[22,9]})}).bindTooltip(`${o.id} · ${o.name}<br>${OBS_VARS.find(x=>x[0]===S.v)[1]}: ${t} ${OBS_VARS.find(x=>x[0]===S.v)[2]}<br>${new Date(o.t).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}`).addTo(layer)}
    when.textContent=`Updated ${new Date(d.at).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}`}
  function show(){const vis=(e,on)=>{e.style.display=on?"":"none"};vis(vl,S.tab==="st");vis(sl,S.tab==="snow");vis(mapEl,S.tab==="st");vis(snowBox,S.tab==="snow");vis(key,S.tab==="st");snowBox.hidden=false;
    if(S.tab==="st"){setTimeout(()=>map.invalidateSize(),0);plot();key.textContent=S.v==="wind"?"Wind in knots: speed, G = gust; arrows point where the wind blows.":S.v==="mslp"?"Sea level pressure in millibars (mb).":"Tap a number for the station and time."}
    else snow()}
  function snow(){const now=new Date(),tries=[];for(let k=0;k<6;k++){const t=new Date(Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate(),Math.floor(now.getUTCHours()/6)*6)-k*6*36e5);
      const ym=t.toISOString().slice(0,7).replace("-",""),stamp=t.toISOString().slice(0,13).replace(/[-T]/g,"");
      tries.push(`https://www.nohrsc.noaa.gov/snowfall/data/${ym}/sfav2_CONUS_${S.sn==="season"?"2025093012_to_"+stamp:S.sn+"_"+stamp}.png`)}
    let k=0;snowImg.onerror=()=>{k++;if(k<tries.length)snowImg.src=tries[k];else snowBox.querySelector(".note").prepend(h("b",{text:"The latest snowfall map isn't available right now. "}))};
    if(S.sn==="season"){const y=now.getUTCMonth()>=9?now.getUTCFullYear():now.getUTCFullYear()-1;tries.forEach((u,i)=>tries[i]=u.replace(/\d{10}_to_/,`${y}093012_to_`))}
    snowImg.src=tries[0]}
  vsel.onchange=()=>{S.v=vsel.value;save();show()};ssel.onchange=()=>{S.sn=ssel.value;save();snow()};
  show();setInterval(()=>{if(!document.hidden&&S.tab==="st"){D=null;plot()}},5*6e4)};

// ------------------------------------------------------------------ Race Weather: NASCAR tracks
const TRACKS=[["Daytona International Speedway","Daytona Beach, FL",29.1852,-81.0705],["Talladega Superspeedway","Lincoln, AL",33.5667,-86.0654],["Atlanta Motor Speedway","Hampton, GA",33.3839,-84.3165],
  ["Charlotte Motor Speedway","Concord, NC",35.3523,-80.6828],["Bristol Motor Speedway","Bristol, TN",36.5157,-82.2570],["Martinsville Speedway","Ridgeway, VA",36.6340,-79.8514],["Richmond Raceway","Richmond, VA",37.5918,-77.4196],
  ["Darlington Raceway","Darlington, SC",34.2955,-79.9055],["Dover Motor Speedway","Dover, DE",39.1898,-75.5301],["Pocono Raceway","Long Pond, PA",41.0547,-75.5115],["Watkins Glen International","Watkins Glen, NY",42.3369,-76.9272],
  ["New Hampshire Motor Speedway","Loudon, NH",43.3631,-71.4603],["Michigan International Speedway","Brooklyn, MI",42.0664,-84.2412],["Indianapolis Motor Speedway","Speedway, IN",39.7950,-86.2347],
  ["World Wide Technology Raceway","Madison, IL",38.6512,-90.1360],["Iowa Speedway","Newton, IA",41.6770,-93.0141],["Kansas Speedway","Kansas City, KS",39.1157,-94.8311],["Texas Motor Speedway","Fort Worth, TX",33.0372,-97.2828],
  ["Circuit of the Americas","Austin, TX",30.1328,-97.6411],["Nashville Superspeedway","Lebanon, TN",36.0453,-86.4115],["Homestead-Miami Speedway","Homestead, FL",25.4517,-80.4089],["Phoenix Raceway","Avondale, AZ",33.3747,-112.3112],
  ["Las Vegas Motor Speedway","Las Vegas, NV",36.2719,-115.0103],["Sonoma Raceway","Sonoma, CA",38.1615,-122.4547],["Los Angeles Memorial Coliseum","Los Angeles, CA",34.0141,-118.2879],["Chicago Street Course","Chicago, IL",41.8758,-87.6189],
  ["North Wilkesboro Speedway","North Wilkesboro, NC",36.1440,-81.0739],["Bowman Gray Stadium","Winston-Salem, NC",36.0849,-80.2348],["Rockingham Speedway","Rockingham, NC",34.9776,-79.6101],["Autódromo Hermanos Rodríguez","Mexico City",19.4042,-99.0907]];
window.racePage=function(){
  let cur=(()=>{try{return localStorage.getItem("cwx.track")||TRACKS[0][0]}catch(e){return TRACKS[0][0]}})();
  const sel=h("select",{"aria-label":"Track"},TRACKS.map(t=>h("option",{value:t[0],text:`${t[0]} (${t[1]})`,selected:t[0]===cur})));
  const out=h("div",{class:"rc-out"});
  app.append(h("h1",{text:"Race Weather"}),h("p",{class:"lede tl-lede",text:"Will it rain at the track? The next 7 days at every NASCAR track, hour by hour, with the chance of rain from about 80 ensemble runs and what the main models say."}),
    h("div",{class:"tl-bar"},[h("label",{class:"selb"},[h("span",{text:"Track"}),sel])]),out,omCredit());
  sel.onchange=()=>{cur=sel.value;try{localStorage.setItem("cwx.track",cur)}catch(e){}go()};
  async function go(){const t=TRACKS.find(x=>x[0]===cur);out.replaceChildren(h("p",{class:"note",text:"Loading…"}));
    try{const base=`latitude=${t[2]}&longitude=${t[3]}&timezone=auto&forecast_days=7&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch`;
      const [E,Dt]=await Promise.all([fetch(`https://ensemble-api.open-meteo.com/v1/ensemble?${base}&hourly=precipitation&models=gfs025,ecmwf_ifs025`).then(r=>r.json()),
        fetch(`${OM}?${base}&hourly=temperature_2m,precipitation,wind_speed_10m,wind_gusts_10m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max&models=best_match`).then(r=>r.json())]);
      const H=Dt.hourly,keys=Object.keys(E.hourly).filter(k=>/^precipitation/.test(k));
      const pop=E.hourly.time.map((_,i)=>{let w=0,n=0;keys.forEach(k=>{const v=E.hourly[k][i];if(v!=null){n++;if(v>=.01)w++}});return n?Math.round(w/n*100):null});
      const days=Dt.daily.time.map((d,k)=>{const idx=H.time.map((t2,i)=>t2.startsWith(d)?i:-1).filter(i=>i>=0);
        const dp=idx.map(i=>pop[E.hourly.time.indexOf(H.time[i])]).filter(v=>v!=null),mx=dp.length?Math.max(...dp):null;
        const wet=idx.filter(i=>(pop[E.hourly.time.indexOf(H.time[i])]||0)>=40).map(i=>+H.time[i].slice(11,13));
        const say=mx==null?"":mx<15?"Dry":mx<35?"Small chance of a shower":mx<60?"Rain possible":"Rain likely";
        return h("article",{class:"rc-day"+(mx>=60?" wet":mx>=35?" maybe":"")},[h("h3",{text:new Date(d+"T12:00").toLocaleDateString([],{weekday:"long",month:"short",day:"numeric"})}),
          h("div",{class:"rc-t",text:`${Math.round(Dt.daily.temperature_2m_max[k])}° / ${Math.round(Dt.daily.temperature_2m_min[k])}°`}),
          h("div",{class:"rc-p",text:`${say}${mx!=null?` · ${mx}%`:""}`}),
          wet.length?h("div",{class:"rc-w",text:`Wettest hours: ${hrs(wet)}`}):null,
          h("div",{class:"rc-x",text:`Main-model rain: ${(Dt.daily.precipitation_sum[k]||0).toFixed(2)} in`})])});
      // hourly strip for the next 72 hours
      const now=Date.now(),hh=H.time.map((t2,i)=>i).filter(i=>Date.parse(H.time[i])>=now-36e5).slice(0,72);
      const W=1000,Ht=210,Lf=36,Rt=W-10,X=k=>Lf+k/(hh.length-1)*(Rt-Lf),svg=S_("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart",role:"img","aria-label":"Rain chance by hour"});
      const dk=dark(),ink=dk?"#dde3ea":"#1b2430";
      hh.forEach((i,k)=>{const p=pop[E.hourly.time.indexOf(H.time[i])]||0;svg.append(S_("rect",{x:X(k)-5,y:150-p*1.3,width:10,height:p*1.3,fill:p>=60?"#1d4fb8":p>=35?"#3a86e0":"#9cc7f2"}));
        if(H.time[i].endsWith("T00:00")||k===0)svg.append(T_(X(k),172,new Date(H.time[i]).toLocaleDateString([],{weekday:"short"}),"start",12,ink),S_("line",{x1:X(k),x2:X(k),y1:10,y2:152,stroke:ink,"stroke-opacity":.2}));
        if(+H.time[i].slice(11,13)%6===0)svg.append(T_(X(k),190,(+H.time[i].slice(11,13)%12||12)+(+H.time[i].slice(11,13)<12?"a":"p"),"mid",10,ink))});
      [0,50,100].forEach(v=>svg.append(T_(Lf-4,150-v*1.3+4,v+"%","end",10,ink)));
      out.replaceChildren(h("h2",{text:`${t[0]} · ${t[1]}`}),h("div",{class:"rc-days"},days),h("h3",{text:"Chance of rain, next 72 hours"}),svg,
        h("p",{class:"note",text:"Chance of rain = the share of 82 ensemble runs (GFS and Euro ensembles) with at least .01 in that hour. Times are local to the track."}))}
    catch(e){out.replaceChildren(h("p",{class:"note",text:"Couldn't load the forecast right now. Try again in a minute."}))}}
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
