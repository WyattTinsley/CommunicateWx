/* Meteograms: point forecasts for US airports, drawn in the browser from per-state JSON. */
const NS="http://www.w3.org/2000/svg";
const sv=(t,a={},k=[])=>{const e=document.createElementNS(NS,t);for(const n in a)e.setAttribute(n,a[n]);[].concat(k).forEach(c=>c!=null&&e.append(c));return e};
const CGROUPS=[["Summaries",[["glance","Week at a Glance",""],["hilo","Daily Maximum/Minimum Temperature","°F"],["mmq","6 hr Max/Min 2 m Temperature, QPF & Snowfall","°F · in"],["sfc","Surface Summary","°F · mph · % · in"],["winter","Winter Weather Summary","in"]]],
  ["Single Parameter",[["temp","2 m Temperature & Dew Point","°F"],["precip","6 hr Precipitation (QPF)","in"],["wind","10 m Wind & Gusts","mph"],["pres","Mean Sea Level Pressure","hPa"],["cloud","Total Cloud Cover","%"],["cape","CAPE & Precipitable Water","J/kg · in"]]],
  ["Sounding",[["snd","Sounding (Skew-T)","°C · kt"]]],
  ["Multi-run",[["dmr_t2m","2 m Temperature","°F"],["dmr_qpf6","6-Hour QPF","in"],["dmr_qpf24","24-Hour QPF","in"],["dmr_qpft","Total QPF","in"],["dmr_snow24","24-Hour Snow (10:1)","in"],["dmr_snowt","Total Snow (10:1)","in"]]]];
const CHARTS=CGROUPS.flatMap(([g,cs])=>cs.map(c=>[...c,g]));
// Cell colours (same scales as the total maps) and a temperature ramp for the table rows
const CQ_LV=[.01,.05,.1,.2,.3,.4,.5,.6,.7,.8,.9,1,1.25,1.5,1.75,2,2.5,3,4,5,6,8,10,12,15],CQ_C=["#e6e6e6","#bdbdbd","#b6eea4","#7ed67a","#4ec24e","#2a9e3a","#11802c","#86d6f2","#5aaee8","#3a86e0","#2a5ec8","#1c3c9e","#f7f06a","#f7d040","#f7b230","#f07a20","#e3321e","#c0141c","#8f0818","#e07ad6","#c44ac8","#a822b4","#cbb0f2","#e0d0fa","#f2e8ff"];
const CS_LV=SNOW_SCALE.lv,CS_C=SNOW_SCALE.c;   // the shared snowfall scale (learn.js)
const TANCH=[[-30,"#f0e8ff"],[-10,"#b9a2e8"],[0,"#6c4bc4"],[10,"#3a5fd0"],[20,"#2d8fe0"],[28,"#4fc3e8"],[32,"#9be0d0"],[40,"#59b86a"],[50,"#b6d94a"],[60,"#f2e04a"],[70,"#f5a93a"],[80,"#ee6a2a"],[90,"#d62a22"],[100,"#a0141c"],[115,"#6b0a38"]];
const hex2=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16));
function tcol(v){if(v==null)return null;const a=TANCH;if(v<=a[0][0])return a[0][1];for(let i=1;i<a.length;i++)if(v<=a[i][0]){const t=(v-a[i-1][0])/(a[i][0]-a[i-1][0]),c0=hex2(a[i-1][1]),c1=hex2(a[i][1]);return"rgb("+c0.map((x,k)=>Math.round(x+(c1[k]-x)*t)).join(",")+")"}return a[a.length-1][1]}
const bandCol=(v,lv,cs)=>{if(v==null||v<lv[0])return null;let c=cs[0];lv.forEach((t,i)=>{if(v>=t)c=cs[i]});return c};
const darkCell=c=>{if(!c)return false;const m=c.startsWith("#")?hex2(c):c.match(/\d+/g).map(Number);return(m[0]*.299+m[1]*.587+m[2]*.114)<120};
const ECH=[["Summaries",[["dhl","Daily Maximum/Minimum Temperature","°F"],["ua_500850","500 mb Height & 850 mb Temperature","dam / °C"]]],
  ["Plumes",[["qplume","Total QPF Plume","in"],["splume","Total Snow Plume (10:1)","in"],["pl_t2m","2 m Temperature Plume","°F"]]],
  ["Member View & Mean",[["mv_tmax","Daily High Temp.","°F"],["mv_tmin","Daily Low Temp.","°F"],["mv_t2m","2 m Temperature","°F"],["mv_qpf24","24-Hour QPF","in"],["mv_qpft","Total QPF","in"],
    ["mv_snow24","24-Hour Snow (10:1)","in"],["mv_snowt","Total Snow (10:1)","in"],["mv_tcc","Cloud Cover","%"],["mv_gust","6-Hour Max Gust","mph"],["mv_wind","10 m Wind Speed","mph"],["mv_cape","CAPE (most unstable)","J/kg"],
    ["mv_pwat","Precipitable Water","in"],["mv_z500","500 mb Height","dam"],["mv_t850","850 mb Temperature","°C"]]],
  ["Spread",[["spread_tx","Daily High & Low Temp.","°F"],["spread_qpf","Total QPF","in"],["spread_snow","Total Snow (10:1)","in"]]],
  ["Multi-run",[["mr_t2m","2 m Temperature","°F"],["mr_tmax","Daily High Temp.","°F"],["mr_tmin","Daily Low Temp.","°F"],["mr_qpf6","6-Hour QPF","in"],["mr_snow6","6-Hour Snow (10:1)","in"],
    ["mr_qpf24","24-Hour QPF","in"],["mr_snow24","24-Hour Snow (10:1)","in"],["mr_qpft","Total QPF","in"],["mr_snowt","Total Snow (10:1)","in"]]]];
const EFLAT=ECH.flatMap(([g,cs])=>cs.map(c=>[...c,g]));
const EVAR=c=>/gust/.test(c)?"gust":/mv_wind/.test(c)?"wind":/cape/.test(c)?"cape":/z500|ua_/.test(c)?"z500":/t850/.test(c)?"t850":/t2m|tmax|tmin|dhl|_tx/.test(c)?"t2m":/tcc/.test(c)?"tcc":/pwat/.test(c)?"pwat":/snow|splume/.test(c)?"snow":"apcp";
const isEns=m=>!!m.ensmeteo&&(m.id==="gefs"||!(m.meteo&&m.meteo.length));   // GEFS: its members (Member View & Mean) over the mean-only charts
function meteo(){
  const MM=(M.models||[]).filter(m=>(m.meteo&&m.meteo.length)||m.ensmeteo).map(m=>m.id==="gefs"&&m.ensmeteo?{...m,name:"NOAA GEFS"}:m),hp0=decodeURIComponent(location.hash.slice(1)).split("/");
  // Short-range: hour-by-hour town data from our own short-range model (scripts/blend/towns.py), the HRRR and RRFS (map server) and the NBM (data/nbm, from build.py), plus all of them on one chart
  const SRM=["cwxhr","hrrr","rrfs","nbm"].map(id=>(M.models||[]).find(m=>m.id===id)).filter(m=>m&&(m.id==="nbm"||m.hourly)).map(m=>m.id==="nbm"?{...m,name:"NBM",short:true,sr:true,mbase:"data/nbm",tag:"",mruns:null,nh:null}:{...m,short:true,sr:true});
  if(SRM.length>1)MM.push(...SRM,{id:"short3",name:`All ${{2:"two",3:"three",4:"four"}[SRM.length]} compared`,res:"",short:true,sr:true,cmp:true});else MM.push(...SRM);
  const DET=MM.find(m=>m.id==="gfs"&&!isEns(m))||MM.find(m=>!isEns(m)&&!m.sr);       // opens on the GFS, not whichever model happens to be listed first
  const MD=MM.find(m=>m.id===hp0[0])||DET||MM[0];
  if(!MD){app.append(h("h1",{text:"Meteograms"}),h("p",{class:"note",text:"No airport data in the latest build yet."}));return}
  const ixOf=st=>st.flatMap(s=>s.airports.map(a=>({...a,st:s.st})));
  let idx=DET?DET.meteo:[],all=ixOf(idx);const detIdx=idx,detAll=all,eIdx={};
  const eurl=(m,tag,p)=>`${m.base}/ens/${m.id}/${tag}/${p}?v=${encodeURIComponent(tag===m.ensmeteo.tag?(m.v||tag):tag)}`;
  async function ensIndex(m){const k=m.id+m.ensmeteo.tag;if(!eIdx[k])eIdx[k]=fetch(eurl(m,m.ensmeteo.tag,"index.json")).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});return eIdx[k]}
  const hp=decodeURIComponent(location.hash.slice(1)).split("/");
  let saved="";try{saved=localStorage.getItem("meteoAirport")||""}catch(e){}
  const S={m:MD,base:MD,run:null,ap:[hp[1],saved,"KLFI"].find(x=>x&&all.some(a=>a.id===x))||(all[0]||{}).id,ch:hp[2]||"",q:"",open:{},data:{},d:null,pos:null};
  const find=id=>all.find(a=>a.id===id);
  let nlSync=null;const left=h("aside",{class:"side prod"}),right=h("aside",{class:"side reg"}),stage=h("div",{class:"stage mstage"}),tip=h("div",{class:"mtip"});
  async function load(st,m=S.m){const k=m.id+(m.mbase||"")+st;
    const get=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
    if(!S.data[k])S.data[k]=get(`${m.mbase||"data/meteo/"+m.id}/${st}.json?t=${encodeURIComponent(m.v||T)}`)
      .catch(e=>{if(m._old&&m.base)return get(`${m.base}/meteo/${m.id}/${m._old}/${st}.json`);throw e}).catch(e=>{delete S.data[k];throw e});
    return S.data[k]}
  // ---- Run menu (like the Models page): the newest run or one of the 3 before it, and whether a newer run is still coming in
  const tagOf=m=>isEns(m)?m.ensmeteo.tag:((m.mbase||"").match(/(\d{10})\/?$/)||[])[1]||m.tag||"";
  const runsOf=m=>{const cur=tagOf(m),L=isEns(m)?(m.ensmeteo.runs||[cur]):(m.mruns||[cur]);return[...new Set([cur,...L])].filter(Boolean).sort().reverse().slice(0,4)};
  const runName=t=>{if(!t)return"";const d=new Date(Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10)));return`${t.slice(8,10)}z ${d.toLocaleDateString("en-US",{month:"short",day:"numeric",timeZone:"UTC"})}`};
  function viewOf(b,run){const cur=tagOf(b);if(!run||run===cur)return b;
    if(isEns(b))return{...b,ensmeteo:{...b.ensmeteo,tag:run},v:run,_old:run};
    return{...b,mbase:b.mbase?b.mbase.replace(/\d{10}\/?$/,run):`${b.base}/meteo/${b.id}/${run}`,v:run,_old:run}}
  // a run still coming in would show a one-day week ("41° / 41°, 0.00 in"): open on the last complete run instead
  const autoRun=b=>{if(b.src==="aimodel"||isEns(b)||b.nh==null||!b.all_n||b.nh>=b.all_n)return null;const cur=tagOf(b);return runsOf(b).find(t=>t<cur)||null};
  const startRun=b=>{S.run=autoRun(b);S.auto=!!S.run};
  function runBox(){const b=S.base,cur=tagOf(b),L=runsOf(b);
    const sel=h("select",{class:"mrun","aria-label":"Model run"},L.map(t=>h("option",{value:t,text:runName(t)+(t===cur?" run · latest":" run"),selected:t===(S.run||cur)})));
    sel.onchange=()=>{S.run=sel.value===cur?null:sel.value;S.auto=false;go()};
    const msg=[],newest=b.tag||"";
    if(newest&&cur&&newest>cur)msg.push(b.nh>=b.all_n?`The ${runName(newest)} run's maps are in. Its town data shows up here in a few minutes.`:`The ${runName(newest)} run is coming in (${b.nh||0} of ${b.all_n||"?"} hours of maps so far). Its town data shows up here when it's ready.`);
    else if(b.nh!=null&&b.all_n&&b.nh<b.all_n)msg.push(`The ${runName(cur)} run is still coming in: ${b.nh} of ${b.all_n} hours so far. Later days fill in as they arrive.`);
    if(S.run&&S.auto)msg.length=0,msg.push(`Showing the last complete run (${runName(S.run)}). The ${runName(cur)} run is still coming in, ${b.nh} of ${b.all_n} hours so far; pick it in the Run menu to see it anyway.`);
    else if(S.run)msg.push(`You're looking at an older run. Compare it with the latest to see how the forecast changed.`);
    return h("div",{class:"mrunbox"},[h("label",{class:"mrunl"},["Run ",sel]),...msg.map(t=>h("p",{class:"mrunmsg",text:t})),...(["ifs","eps"].includes(b.id)&&typeof euroNote==="function"?[euroNote()]:[])])}
  const fmtDay=(ms,tz)=>{const p=new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short",day:"numeric",month:"short"}).formatToParts(new Date(ms));const g=t=>p.find(x=>x.type===t).value;return[g("day")+" "+g("month"),g("weekday")]};
  const loc=(ms,tz,o)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,...o}).formatToParts(new Date(ms)).reduce((a,x)=>(a[x.type]=x.value,a),{});
  function compass(b){return["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"][Math.round(b/22.5)%16]}
  async function draw(){
    if(isEns(S.m))return drawEns();
    if(S.m.src==="aimodel"&&!(S.m.meteo||S.m.hourly||[]).some(s=>s.st===find(S.ap).st))return stage.replaceChildren(h("p",{class:"note",text:`${S.m.name} covers the lower 48 states. Pick an airport there, or another model for this one.`}));
    if(S.m.sr)return drawShort();
    const a=find(S.ap),D=await load(a.st),ap=D.airports[S.ap],hrs=D.hours,run=Date.parse(D.run+"Z"),tz=ap.tz,V=ap.v,ch=CHARTS.find(c=>c[0]===S.ch);
    if(S.ch==="hilo")return show(D,ap,ch,editorial(D,ap),"Highs and lows use the 6-hour model windows through day 10, from the nearest model grid point (not a station observation). Snow uses a 10:1 ratio.");
    if(S.ch==="glance")return show(D,ap,ch,glance(D,ap),"Cards show each day's high and low and how much rain or snow this model expects. The strips run left to right through the week: temperature (purple cold → green mild → yellow warm), what's falling, and the running total. Nearest model grid point, not a station observation.");
    if(["temp","precip","wind","pres","cloud","cape"].includes(S.ch))return show(D,ap,ch,edSummary(S.ch,D,ap),"Values are the nearest model grid point on land, not a station observation."+(S.ch==="precip"?" Totals count from the start of this run; snow is shown as melted water.":""));
    if(["mmq","sfc","winter"].includes(S.ch))return show(D,ap,ch,edSummary(S.ch,D,ap),S.ch==="winter"?"Snow uses a 10:1 snow-to-liquid ratio, and Kuchera adjusts the ratio for how cold the air above the ground is. Freezing rain and sleet are liquid-equivalent totals. Nearest model grid point, not a station observation.":"Values are the nearest model grid point, not a station observation. Totals count from the start of this run.");
    if(S.ch.startsWith("dmr_"))return show(D,ap,ch,...await detMulti(S.ch,a,D,ap));
    if(S.ch==="snd")return show(D,ap,ch,await sounding(a,ap),"GFS model sounding at the nearest grid point on land: temperature (red), dew point (green) and wind (barbs, knots) from the ground up. Where the two lines touch, the air is saturated (cloud). Lines slant right with height; that's normal for this kind of chart.");
    const t0=run,ms=f=>run+f*3600e3,W=1000,Ht=520,L=62,R=20,Tp=14,B=54,pw=W-L-R,ph=Ht-Tp-B,fmax=Math.max(...hrs);
    const lim=S.ch==="hilo"||S.ch==="precip"?240:fmax;
    const X=f=>L+f/lim*pw;
    const svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart",role:"img","aria-label":ch[1]});
    const nice=(lo,hi,n=7)=>{const span=hi-lo||1,st0=span/n,mag=Math.pow(10,Math.floor(Math.log10(st0))),st=[1,2,2.5,5,10].map(m=>m*mag).find(s=>s>=st0);return{lo:Math.floor(lo/st)*st,hi:Math.ceil(hi/st)*st,st}};
    const vals=k=>V[k].map(x=>x);
    let sc;const ser=[];
    // build series per chart
    const pts=(k,f=true)=>hrs.map((hh,i)=>({f:hh,v:V[k][i]})).filter(p=>p.v!=null&&p.f<=lim);
    if(S.ch==="hilo"){
      const days={};
      const hasMx=V.tmax&&V.tmax.some(x=>x!=null),TX=hasMx?V.tmax:V.t2m,TN=hasMx?V.tmin:V.t2m;
      hrs.forEach((f,i)=>{if((hasMx&&f===0)||f>240||TX[i]==null||TN[i]==null)return;const key=new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(ms(f)-3*3600e3));(days[key]=days[key]||[]).push({f,hi:TX[i],lo:TN[i]})});
      const rows=Object.entries(days).filter(([k,w])=>w.length>=3).map(([k,w])=>({k,w,hi:Math.max(...w.map(x=>x.hi)),lo:Math.min(...w.map(x=>x.lo)),ms:ms(w[0].f)-3*3600e3}));
      const all2=rows.flatMap(r=>[r.hi,r.lo]);sc=nice(Math.min(0,...all2),Math.max(...all2)+4,7);
      const Y=v=>Tp+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph,bw=pw/Math.max(rows.length,1);
      grid(svg,sc,Y,L,W-R,"F");
      rows.forEach((r,i)=>{const x=L+i*bw+bw*.12,w=bw*.76,[d,wd]=fmtDay(r.ms,tz);
        svg.append(sv("rect",{x,y:Y(r.hi),width:w,height:Y(sc.lo)-Y(r.hi),fill:"#ffe27a",stroke:"#111"}),sv("rect",{x,y:Y(r.lo),width:w,height:Y(sc.lo)-Y(r.lo),fill:"#5f90ea",stroke:"#111"}),
          txt(x+w/2,Y(r.hi)-6,Math.round(r.hi),"mid",15),txt(x+w/2,Y(r.lo)+19,Math.round(r.lo),"mid",15,"#111"),txt(x+w/2,Ht-30,d,"mid",12),txt(x+w/2,Ht-14,wd,"mid",12));
        r.x=x+w/2});
      hover(svg,rows.map(r=>({x:r.x,t:`${fmtDay(r.ms,tz).join(" ")}: high ${Math.round(r.hi)}°F, low ${Math.round(r.lo)}°F`})),L,W-R,Tp,Tp+ph);
    }else{
      const defs={temp:[["t2m","#d9382b","Temperature"],["d2m","#1a9a55","Dew point"]],precip:[["apcp","#2a78d6","6 hr precipitation"]],wind:[["wind","#1f4fd8","Wind"],["gust","#e0402a","Gust"]],pres:[["msl","#6a3fc4","MSLP"]],cloud:[["tcc","#6b7b8c","Cloud cover"]],cape:[["cape","#e08a1a","CAPE"],["pwat","#2a78d6","PWAT"]]}[S.ch];
      let cum=null;if(S.ch==="precip"){cum=[];let c=0;hrs.forEach((f,i)=>{if(f>0&&f<=240&&V.apcp[i]!=null)c+=V.apcp[i];cum.push(f<=240?c:null)})}
      const allv=defs.flatMap(([k])=>pts(k).map(p=>p.v)),lo=S.ch==="cloud"?0:S.ch==="precip"||S.ch==="cape"||S.ch==="wind"?0:Math.min(...allv),hi=S.ch==="cloud"?100:Math.max(...allv,S.ch==="precip"?.1:0);
      sc=nice(lo,hi+(hi-lo)*.05,7);if(S.ch==="cape")sc=nice(0,Math.max(...allv,100),7);
      const Y=v=>Tp+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph;grid(svg,sc,Y,L,W-R,{temp:"F",precip:"in",wind:"mph"}[S.ch]);
      if(S.ch==="temp"&&sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(32),y2:Y(32),stroke:"#2a78d6","stroke-dasharray":"5 4"}),txt(L+4,Y(32)-4,"32°F","start",11,"#2a78d6"));
      days(svg,hrs,ms,tz,lim,X,Tp,Tp+ph,Ht,fmtDay,loc);
      defs.forEach(([k,c,nm])=>{const P=pts(k);
        if(S.ch==="precip"){const bw=Math.max(2,pw/lim*6*.8);P.forEach(p=>{if(p.f>0)svg.append(sv("rect",{x:X(p.f)-bw,y:Y(p.v),width:bw,height:Y(0)-Y(p.v),fill:c,opacity:.85}))})}
        else if(S.ch==="wind"&&k==="gust")P.forEach(p=>svg.append(sv("circle",{cx:X(p.f),cy:Y(p.v),r:2.8,fill:c})));
        else if(S.ch==="cloud"){svg.append(sv("path",{d:"M"+X(P[0].f)+","+Y(0)+P.map(p=>" L"+X(p.f)+","+Y(p.v)).join("")+" L"+X(P[P.length-1].f)+","+Y(0)+"Z",fill:c,opacity:.45}))}
        else svg.append(sv("path",{d:P.map((p,i)=>(i?"L":"M")+X(p.f)+","+Y(p.v)).join(" "),fill:"none",stroke:c,"stroke-width":2.4}));
      });
      if(cum){const P=hrs.map((f,i)=>({f,v:cum[i]})).filter(p=>p.v!=null);const m=Math.max(...P.map(p=>p.v),.01),Y2=v=>Tp+ph-v/m*ph;
        svg.append(sv("path",{d:P.map((p,i)=>(i?"L":"M")+X(p.f)+","+Y2(p.v)).join(" "),fill:"none",stroke:"#111","stroke-width":2,"stroke-dasharray":"6 3"}),txt(W-R-4,Tp+14,"Total: "+cum.filter(v=>v!=null).pop().toFixed(2)+" in (dashed)","end",13,"#111"));}
      const lg=defs.map(([k,c,nm],i)=>[sv("rect",{x:L+10+i*150,y:Tp+8,width:14,height:4,fill:c}),txt(L+30+i*150,Tp+14,nm,"start",12)]).flat();svg.append(...lg);
      hover(svg,hrs.filter(f=>f<=lim).map(f=>{const i=hrs.indexOf(f);return{x:X(f),t:(()=>{const p=loc(ms(f),tz,{weekday:"short",month:"numeric",day:"numeric",hour:"numeric",hour12:false});return`${p.weekday} ${p.month}/${p.day} ${p.hour}:00 local (F${f}): `+defs.map(([k,,nm])=>V[k][i]==null?"":nm+" "+V[k][i]).filter(Boolean).join(", ")})()}}),L,W-R,Tp,Tp+ph);
    }
    svg.append(sv("rect",{x:L,y:Tp,width:W-L-R,height:ph,fill:"none",stroke:"#111"}));
    const ig=Date.parse(D.run+"Z"),r=new Date(ig),ut=`${String(r.getUTCHours()).padStart(2,"0")}z ${r.getUTCDate()} ${r.toLocaleString("en-US",{month:"short",timeZone:"UTC"})} ${r.getUTCFullYear()}`;
    const g=gridPt(ap,.25);S.pos={lat:ap.lat,lon:ap.lon};
    stage.replaceChildren(h("div",{class:"mhead"},[h("div",{},[h("b",{text:`${S.m.name} ${S.m.res}`})," Init "+ut+" • ",h("b",{text:`${ch[1]} (${ch[2]})`})]),h("div",{},[h("b",{text:ap.n})," • "+S.ap+` [${Math.abs(ap.lat).toFixed(4)}°${ap.lat>=0?"N":"S"}, ${Math.abs(ap.lon).toFixed(4)}°${ap.lon>=0?"E":"W"}${ap.el!=null?", "+ap.el+"ft elev":""}]`]),h("div",{text:`Values from the nearest model grid point on land · times shown in ${tz.replace("_"," ")}`})]),h("div",{class:"mwrap"},[svg,tip]),h("p",{class:"note",text:S.ch==="hilo"||S.ch==="precip"?"Daily highs/lows and precipitation use the 6-hour model windows through day 10. Values are the nearest model grid point, not a station observation.":"Values are the nearest model grid point, not a station observation."}));
  }

  // ---------------------------------------------------------------- Skew-T sounding (GFS, every 6 h to 5 days)
  const SND={};
  async function sounding(a,ap){
    const box=h("div",{class:"snd"});
    try{const L=SND.latest||(SND.latest=await fetch("https://maps.communicatewx.com/snd/gfs/latest.json?t="+Math.floor(Date.now()/3e5)).then(r=>r.json()));
      const J=SND[L.tag+a.st]||(SND[L.tag+a.st]=await fetch(`${L.base}/${a.st}.json`).then(r=>r.json()));
      const X=J.ap[S.ap];if(!X)throw new Error("no sounding for this airport");
      const run=Date.parse(J.run+"Z"),now=Date.now();let k=Math.max(0,J.hours.findIndex(f=>run+f*36e5>=now-3*36e5));
      const lab=h("b"),sl=h("input",{type:"range",min:0,max:J.hours.length-1,value:k,"aria-label":"Forecast hour"}),pic=h("div"),said=h("ul",{class:"snd-say"});
      const step=d=>{k=Math.max(0,Math.min(J.hours.length-1,k+d));sl.value=k;draw()};
      const draw=()=>{const f=J.hours[k];lab.textContent=`${new Date(run+f*36e5).toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric",timeZone:ap.tz})} (hour ${f})`;
        const[svg,notes]=skewT(J.levels,X,k,ap);pic.replaceChildren(svg);said.replaceChildren(...notes.map(t=>h("li",{text:t})))};
      sl.oninput=()=>{k=+sl.value;draw()};
      box.append(h("div",{class:"snd-bar"},[h("button",{class:"btn2",text:"◀","aria-label":"Earlier",onclick:()=>step(-1)}),sl,h("button",{class:"btn2",text:"▶","aria-label":"Later",onclick:()=>step(1)}),lab]),
        h("div",{class:"snd-wrap"},[pic,h("div",{class:"snd-side"},[h("h3",{text:"What it shows"}),said,h("p",{class:"note",text:`GFS ${new Date(run).toISOString().slice(11,13)}z run.`})])]));
      draw()}
    catch(e){box.append(h("p",{class:"note",text:"Soundings aren't available yet ("+e.message+"). They're made after each GFS run, about 4 hours after it starts."}))}
    return box}
  function skewT(levels,X,k,ap){
    const W=760,Ht=640,L=48,Rt=W-70,T0=34,B0=Ht-34,P0=1050,P1=100,y=p=>T0+(Math.log(p)-Math.log(P1))/(Math.log(P0)-Math.log(P1))*(B0-T0);
    const kx=7.2,x=(t,p)=>L+(t+40)*kx+(B0-y(p))*.9,svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart sndsvg",role:"img","aria-label":"Skew-T sounding"});
    const dk=isDark(),ink=dk?"#dde3ea":"#1b2430",gr=dk?"#3a4654":"#d5dbe2",clip="snd-clip";
    svg.append(sv("defs",{},[sv("clipPath",{id:clip},[sv("rect",{x:L,y:T0,width:Rt-L,height:B0-T0})])]));
    const g=sv("g",{"clip-path":`url(#${clip})`});svg.append(g);
    for(let t=-100;t<=50;t+=10)g.append(sv("line",{x1:x(t,P0),y1:y(P0),x2:x(t,P1),y2:y(P1),stroke:t===0?"#3b82f6":gr,"stroke-width":t===0?1.6:1}));
    for(let th=-30;th<=170;th+=10){let d="";for(let p=P0;p>=P1;p-=25){const t=(th+273.15)*Math.pow(p/1000,.286)-273.15;d+=(d?"L":"M")+x(t,p).toFixed(1)+","+y(p).toFixed(1)}g.append(sv("path",{d,fill:"none",stroke:dk?"#5a4a3a":"#ecd9c4","stroke-width":1}))}
    [1000,850,700,500,400,300,250,200,150,100].forEach(p=>{svg.append(sv("line",{x1:L,x2:Rt,y1:y(p),y2:y(p),stroke:gr}),txt(L-6,y(p)+4,p,"end",11,ink))});
    for(let t=-40;t<=40;t+=10)svg.append(txt(x(t,P0),B0+16,t+"°","mid",11,t===0?"#3b82f6":ink));
    const sp=X.s[k][0],lv=levels.map((p,i)=>({p,t:X.t[k][i],d:X.d[k][i],u:X.u[k][i],v:X.v[k][i],z:X.z[k][i]})).filter(o=>o.p<sp-5);
    const prof=[{p:sp,t:X.s[k][1],d:X.s[k][2],u:X.s[k][3],v:X.s[k][4],z:null},...lv];
    const line=(key,c)=>g.append(sv("path",{d:prof.map((o,i)=>(i?"L":"M")+x(o[key],o.p).toFixed(1)+","+y(o.p).toFixed(1)).join(""),fill:"none",stroke:c,"stroke-width":2.6,"stroke-linejoin":"round"}));
    line("d","#1f9d55");line("t","#d62a22");
    svg.append(sv("rect",{x:L,y:T0,width:Rt-L,height:B0-T0,fill:"none",stroke:ink}));
    // wind barbs (knots) down the right edge
    prof.filter((o,i)=>i===0||o.p%100===0||o.p===925||o.p===250).forEach(o=>{const yy=y(o.p),cx=Rt+36,sp_=Math.hypot(o.u,o.v);const gb=sv("g",{transform:`translate(${cx},${yy})`});
      if(sp_<2.5){gb.append(sv("circle",{r:4,fill:"none",stroke:ink}));svg.append(gb);return}
      const dir=Math.atan2(-o.u,-o.v),len=30,ux=Math.sin(dir),uy=-Math.cos(dir);gb.append(sv("line",{x1:0,y1:0,x2:ux*len,y2:uy*len,stroke:ink,"stroke-width":1.5}));
      let s=Math.round(sp_/5)*5,pos=len;const px=-uy,py=ux;
      while(s>=50){gb.append(sv("path",{d:`M${ux*pos},${uy*pos} L${ux*pos+px*12},${uy*pos+py*12} L${ux*(pos-7)},${uy*(pos-7)} Z`,fill:ink}));pos-=9;s-=50}
      while(s>=10){gb.append(sv("line",{x1:ux*pos,y1:uy*pos,x2:ux*pos+px*12+ux*4,y2:uy*pos+py*12+uy*4,stroke:ink,"stroke-width":1.5}));pos-=5;s-=10}
      if(s>=5)gb.append(sv("line",{x1:ux*pos,y1:uy*pos,x2:ux*pos+px*6+ux*2,y2:uy*pos+py*6+uy*2,stroke:ink,"stroke-width":1.5}));svg.append(gb)});
    // plain-English readout
    const notes=[],elev=(ap.el||0)*.3048,ft=z=>Math.round((z-elev)*3.281/100)*100,tF=c=>Math.round(c*9/5+32);
    notes.push(`At the ground: ${tF(prof[0].t)}°F, dew point ${tF(prof[0].d)}°F.`);
    const fz=lv.find((o,i)=>o.t<=0&&(i===0?prof[0].t>0:lv[i-1].t>0));
    if(prof[0].t<=0)notes.push("It's below freezing right at the ground.");else if(fz)notes.push(`Freezing level: about ${ft(fz.z).toLocaleString()} ft above the ground (${fz.p} mb).`);
    const warm=lv.filter(o=>o.p>=500&&o.t>0);if(warm.length&&(prof[0].t<=1||lv.some(o=>o.p>warm[0].p&&o.t<0))&&lv.some(o=>o.p<warm[warm.length-1].p&&o.t<0)){
      const mx=warm.reduce((a,o)=>o.t>a.t?o:a);notes.push(`Warm layer aloft: up to ${tF(mx.t)}°F near ${ft(mx.z).toLocaleString()} ft. Snow falling through it melts: sleet if it refreezes on the way down, freezing rain if it hits a frozen surface.`)}
    const wet=lv.filter(o=>o.t-o.d<=2&&o.p>=300);notes.push(wet.length?`Clouds (saturated air) around ${[...new Set(wet.map(o=>ft(o.z)))].slice(0,1)[0].toLocaleString()} ft${wet.length>2?` up to ${ft(wet[wet.length-1].z).toLocaleString()} ft`:""}.`:"The air is mostly dry: no thick cloud layers.");
    const jet=lv.reduce((a,o)=>Math.hypot(o.u,o.v)>Math.hypot(a.u,a.v)?o:a,lv[0]);if(jet)notes.push(`Strongest wind: ${Math.round(Math.hypot(jet.u,jet.v))} kt at ${jet.p} mb.`);
    return[svg,notes]}

  // ---------------------------------------------------------------- deterministic summaries and multi-run grids (WeatherBell style)
  // Daily High/Low, editorial style: a headline written from the numbers, high and low lines with the range shaded, rain and snow per day underneath.
  function editorial(D,ap){
    const hrs=D.hours,V=ap.v,run=Date.parse(D.run+"Z"),tz=ap.tz,ms=f=>run+f*3600e3,dark=document.documentElement.dataset.theme==="dark"||(!document.documentElement.dataset.theme&&matchMedia("(prefers-color-scheme:dark)").matches);
    const C=dark?{bg:"#151b23",ink:"#eee6da",mute:"#a39889",hi:"#ff8a6b",lo:"#6cb4de",band:"rgba(255,138,107,.16)",grid:"#2a323d",dot:"#151b23",rain:"#4f9fd6",snow:"#b9a8f0"}:{bg:"#fbf6ee",ink:"#2b2620",mute:"#8c8273",hi:"#c8553d",lo:"#2c6e8f",band:"#f4d9c6",grid:"#e7e1d6",dot:"#fffaf2",rain:"#2c6e8f",snow:"#8b6fd6"};
    const hasMx=V.tmax&&V.tmax.some(x=>x!=null),TX=hasMx?V.tmax:V.t2m,TN=hasMx?V.tmin:V.t2m,days={};
    hrs.forEach((f,i)=>{if((hasMx&&f===0)||f>240||TX[i]==null||TN[i]==null)return;const key=new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(ms(f)-3*3600e3));(days[key]=days[key]||[]).push(i)});
    const rows=Object.values(days).filter(w=>w.length>=3).map(w=>({hi:Math.max(...w.map(i=>TX[i])),lo:Math.min(...w.map(i=>TN[i])),ms:ms(hrs[w[0]])-3*3600e3,q:w.reduce((a,i)=>a+(V.apcp&&V.apcp[i]||0),0),sn:w.reduce((a,i)=>a+(V.sn6&&V.sn6[i]||0),0)}));
    if(!rows.length)return null;
    // Headline over the whole period: the start, the middle (days 4-7) and, when the run goes that far, the end (days 8-10)
    const avg=a=>a.reduce((x,y)=>x+y,0)/Math.max(a.length,1),A=avg(rows.slice(0,3).map(r=>r.hi)),B=rows.length>3?avg(rows.slice(3,7).map(r=>r.hi)):A,Cc=rows.length>7?avg(rows.slice(7).map(r=>r.hi)):B;
    const dn=(r,i=rows.indexOf(r))=>i===0?"today":i===1?"tomorrow":(i>=7?"next ":"")+fmtDay(r.ms,tz)[1];
    const start=A<32?"A frigid start":A<42?"A chilly start":A<60?"A mild start":A<80?"A warm start":"A hot start";
    const mid=B-A>=4?`milder by ${dn(rows[3])}`:B-A<=-4?`colder by ${dn(rows[3])}`:"";
    const late=rows.length>7&&Cc-B>=6?`warming up by ${dn(rows[7])}`:rows.length>7&&Cc-B<=-6?`turning much colder by ${dn(rows[7])}`:"";
    const sday=rows.find(r=>r.sn>=1),wday=rows.find(r=>r.q>=.25&&r.sn<1);
    const head=start+(mid?`, ${mid}`:"")+(late?`, then ${late}`:"")+(!mid&&!late?", with little change":"")+(sday?`; snow ${dn(sday).startsWith("to")?"":"on "}${dn(sday)}`:wday?`; rain ${dn(wday).startsWith("to")?"":"on "}${dn(wday)}`:"");
    const W=1000,L=52,R=110,T=30,ph=270,pw=W-L-R,n=rows.length,X=i=>L+pw*(i+.5)/n;
    const all=rows.flatMap(r=>[r.hi,r.lo]),lo=Math.floor((Math.min(...all)-4)/10)*10,hi=Math.ceil((Math.max(...all)+4)/10)*10,Y=v=>T+(hi-v)/(hi-lo)*ph;
    const qmax=Math.max(.25,...rows.map(r=>r.q)),PB=T+ph+150,PH=60,Ht=PB+34,svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart edchart",role:"img","aria-label":"Daily highs and lows"});
    svg.append(sv("rect",{x:0,y:0,width:W,height:Ht,fill:C.bg}));
    for(let v=lo;v<=hi;v+=10)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:C.grid}),txt(L-10,Y(v)+4,v+"°","end",12,C.mute));
    if(lo<32&&hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(32),y2:Y(32),stroke:C.lo,"stroke-dasharray":"2 4"}),txt(W-R+8,Y(32)+4,"32° freezing","start",12,C.lo));
    const line=k=>rows.map((r,i)=>(i?"L":"M")+X(i).toFixed(1)+","+Y(r[k]).toFixed(1)).join(" ");
    svg.append(sv("path",{d:line("hi")+" "+rows.map((r,i)=>"L"+X(n-1-i).toFixed(1)+","+Y(rows[n-1-i].lo).toFixed(1)).join(" ")+" Z",fill:C.band}),sv("path",{d:line("hi"),fill:"none",stroke:C.hi,"stroke-width":3}),sv("path",{d:line("lo"),fill:"none",stroke:C.lo,"stroke-width":3}));
    rows.forEach((r,i)=>{const [d,wd]=fmtDay(r.ms,tz);
      svg.append(sv("circle",{cx:X(i),cy:Y(r.hi),r:5,fill:C.dot,stroke:C.hi,"stroke-width":2.5}),txt(X(i),Y(r.hi)-12,Math.round(r.hi),"mid",16,C.hi),
        sv("circle",{cx:X(i),cy:Y(r.lo),r:5,fill:C.dot,stroke:C.lo,"stroke-width":2.5}),txt(X(i),Y(r.lo)+24,Math.round(r.lo),"mid",16,C.lo),
        txt(X(i),T+ph+34,wd.toUpperCase(),"mid",13,C.ink),txt(X(i),T+ph+50,d,"mid",11,C.mute));
      const sn=r.sn>=.1,bh=r.q<.005?0:Math.max(3,r.q/qmax*PH);
      if(bh)svg.append(sv("rect",{x:X(i)-14,y:PB-bh,width:28,height:bh,fill:sn?C.snow:C.rain,opacity:.9}));
      svg.append(txt(X(i),PB-bh-6,r.q<.005?"dry":sn?r.sn.toFixed(1)+"″ snow":r.q.toFixed(2)+"″","mid",11,r.q<.005?C.mute:sn?C.snow:C.rain))});
    svg.append(sv("line",{x1:L,x2:W-R,y1:PB,y2:PB,stroke:C.ink}),txt(W-R+8,PB-PH+10,"Rain or snow","start",12,C.mute),txt(W-R+8,PB-PH+26,"each day","start",12,C.mute));
    svg.querySelectorAll("text").forEach(t=>{if(/^\d+$/.test(t.textContent))t.setAttribute("font-weight","700")});
    hover(svg,rows.map((r,i)=>({x:X(i),t:`${fmtDay(r.ms,tz).reverse().join(" ")}: high ${Math.round(r.hi)}°F, low ${Math.round(r.lo)}°F, ${r.q<.005?"dry":r.q.toFixed(2)+" in"+(r.sn>=.1?` (${r.sn.toFixed(1)} in snow)`:"")}`})),L,W-R,T,PB);
    const key=h("div",{class:"edkey"},[h("span",{class:"edhi",text:"━ High"}),h("span",{class:"edlo",text:"━ Low"})]);
    return h("div",{class:"editorial"+(dark?" dark":"")},[h("div",{class:"edhead"},[h("div",{},[h("h3",{text:head}),h("p",{text:`${ap.n} · next ${n} days`})]),key]),svg])}
  // ---- Summaries in the editorial style (same family as Daily High/Low): headline from the numbers, titled panels on one time axis.
  const isDark=()=>document.documentElement.dataset.theme==="dark"||(!document.documentElement.dataset.theme&&matchMedia("(prefers-color-scheme:dark)").matches);
  const edPal=d=>d?{bg:"#151b23",ink:"#eee6da",mute:"#a39889",grid:"#2a323d",hi:"#ff8a6b",lo:"#6cb4de",dew:"#6fd0a0",rain:"#57c08a",snow:"#b9a8f0",snowk:"#e7a6ff",zr:"#ff7fb0",ip:"#c9a0ff",wind:"#6cb4de",gust:"#ff8a6b",cloud:"#8d8476",msl:"#c4a8e8",cape:"#f0b060",frz:"rgba(108,180,222,.10)",dot:"#151b23"}
    :{bg:"#fbf6ee",ink:"#2b2620",mute:"#8c8273",grid:"#e7e1d6",hi:"#c8553d",lo:"#2c6e8f",dew:"#3d8f6a",rain:"#2f8f5b",snow:"#6c5bd4",snowk:"#a046b8",zr:"#c2417a",ip:"#8e5bb5",wind:"#2c6e8f",gust:"#c8553d",cloud:"#b3a898",msl:"#7a5c99",cape:"#c27a1e",frz:"rgba(44,110,143,.07)",dot:"#fffaf2"};
  function edShell(head,sub,keys,svg,dark){const k=h("div",{class:"edkey"},keys.map(([c,t])=>h("span",{text:"━ "+t,style:"color:"+c})));
    return h("div",{class:"editorial"+(dark?" dark":"")},[h("div",{class:"edhead"},[h("div",{},[h("h3",{text:head}),h("p",{text:sub})]),k]),svg])}
  function edSummary(kind,D,ap){
    const dark=isDark(),C=edPal(dark),V=ap.v,run=Date.parse(D.run+"Z"),tz=ap.tz,ms=f=>run+f*3600e3,T=totalsOf(V,D.hours);
    const lim=kind==="mmq"?Math.min(240,Math.max(...D.hours)):Math.max(...D.hours),idx=D.hours.map((f,i)=>i).filter(i=>D.hours[i]<=lim),hrs=idx.map(i=>D.hours[i]),pick=a=>a?idx.map(i=>a[i]):null;
    const W=1000,L=58,R=92,pw=W-L-R,X=f=>L+f/lim*pw,dn=f=>fmtDay(ms(f),tz)[1],at=(a,fn)=>{let b=-1;(a||[]).forEach((v,i)=>{if(v!=null&&(b<0||fn(v,a[b])))b=i});return b};
    const last=a=>a?[...a].reverse().find(v=>v!=null)||0:0,whenS=f=>{const p=loc(ms(f),tz,{weekday:"short",hour:"numeric",hour12:true});return`${p.weekday} ${p.hour}${(p.dayPeriod||"").toLowerCase()}`};
    const t2m=pick(V.t2m),d2m=pick(V.d2m),hasMx=V.tmax&&V.tmax.some(x=>x!=null),tx=hasMx?pick(V.tmax):t2m,tn=hasMx?pick(V.tmin):t2m;
    const q=pick(T.q),sn=pick(T.sn),snk=pick(T.snk),zr=pick(T.zr),ip=pick(T.ip),q6=pick(V.apcp),s6=pick(V.sn6),wind=pick(V.wind),gust=pick(V.gust),tcc=pick(V.tcc),msl=pick(V.msl),cape=pick(V.cape),pwat=V.pwat?pick(V.pwat).map(v=>v==null?null:v/25.4):null;
    let head,keys,P,hv=null;const fin=a=>(a||[]).filter(v=>v!=null),R0=v=>Math.round(v);
    // single charts: one big panel (or two), a headline written from the numbers, the same paper look as the summaries
    if(kind==="temp"){const tI=at(t2m,(a,b)=>a>b),nI=at(t2m,(a,b)=>a<b),fz=fin(t2m).filter(v=>v<32).length;
      head=tI<0?"Temperature isn't available for this model":`${R0(t2m[nI])}° to ${R0(t2m[tI])}°: coldest ${whenS(hrs[nI])}, warmest ${whenS(hrs[tI])}`+(fz&&fz<fin(t2m).length?"; some time below freezing":fz?"; below freezing throughout":"");
      keys=[[C.hi,"Temperature"],[C.dew,"Dew point"]];hv=[[t2m,"",v=>R0(v)+"°F"],[d2m,"dew ",v=>R0(v)+"°"]];
      P=[{t:"TEMPERATURE AND DEW POINT (°F) · BLUE SHADING IS BELOW FREEZING",h:330,f32:1,frz:1,s:[{type:"fillbetween",a:t2m,b:d2m,c:C.hi},{type:"line",a:d2m,c:C.dew,w:2},{type:"line",a:t2m,c:C.hi,w:2.8,lohi:1}]}]}
    else if(kind==="precip"){const Q=last(q),S=last(sn),fw=at(q6,(a,b)=>a>b);
      head=Q<.01?"Dry through this run":`${Q.toFixed(2)} in of rain and melted snow`+(S>=.1?`, ${S.toFixed(1)}″ of it as snow`:"")+(fw>=0&&q6[fw]>=.05?`; heaviest ${whenS(hrs[fw]-3)}`:"");
      keys=[[C.rain,"Rain"],[C.snow,"Snow (melted)"]];hv=[[q6,"6-h ",v=>v.toFixed(2)+" in"],[q,"total ",v=>v.toFixed(2)+" in"]];
      P=[{t:"PRECIPITATION EVERY 6 HOURS (IN) · PURPLE PART FELL AS SNOW",h:230,zero:1,min:.1,s:[{type:"bars",a:q6,b:s6?s6.map(v=>v==null?0:v/10):null,c:C.rain,c2:C.snow}]},
         {t:"RUNNING TOTAL (IN)",h:150,zero:1,min:.1,s:[{type:"line",a:q,c:C.rain,w:2.8,end:"″ total"}]}]}
    else if(kind==="wind"){const g=at(gust&&gust[gust.length-1]!=null?gust:wind,(a,b)=>a>b),gv=g<0?null:(gust&&gust[gust.length-1]!=null?gust[g]:wind[g]),calm=fin(wind).filter(v=>v<10).length;
      head=g<0?"Wind isn't available for this model":`${gust&&gust[gust.length-1]!=null?"Gusts":gust&&gust.some(v=>v!=null)?"Sustained winds":"Winds"} peak at ${R0(gv)} mph ${whenS(hrs[g])}`+(calm>fin(wind).length*.6?"; light winds most of the time":"");
      keys=[[C.wind,"Wind"],[C.gust,"Gust"]];hv=[[wind,"wind ",v=>R0(v)+" mph"],[gust,"gust ",v=>R0(v)+" mph"]];
      P=[{t:"SUSTAINED WIND AND GUSTS (MPH) · ARROWS POINT WHERE THE WIND BLOWS",h:330,zero:1,min:15,s:[{type:"area",a:wind,c:C.wind},{type:"line",a:wind,c:C.wind,w:2.4},{type:"dots",a:gust,c:C.gust},{type:"arrows"}]}]}
    else if(kind==="pres"){const lI=at(msl,(a,b)=>a<b),hI=at(msl,(a,b)=>a>b);
      head=lI<0?"Pressure isn't available for this model":`Pressure bottoms out at ${R0(msl[lI])} hPa ${whenS(hrs[lI])}`+(msl[lI]<1000?": a strong storm passing nearby":msl[lI]<1008?": a storm system passing":"")+`, highest ${R0(msl[hI])} hPa ${whenS(hrs[hI])}`;
      keys=[[C.msl,"Sea-level pressure"]];hv=[[msl,"",v=>R0(v)+" hPa"]];
      P=[{t:"SEA-LEVEL PRESSURE (HPA) · FALLING PRESSURE USUALLY MEANS A STORM IS COMING",h:330,s:[{type:"line",a:msl,c:C.msl,w:2.8,lohi:1}]}]}
    else if(kind==="cloud"){const v=fin(tcc),avg=v.length?v.reduce((a,b)=>a+b,0)/v.length:null,cl=at(tcc,(a,b)=>a<b);
      head=avg==null?"Cloud cover isn't available for this model":(avg>75?"Mostly cloudy":avg>45?"A mix of sun and clouds":"Mostly sunny or clear")+` over the next ${Math.round(lim/24)} days`+(cl>=0&&tcc[cl]<25?`; clearest ${whenS(hrs[cl])}`:"");
      keys=[[C.cloud,"Cloud cover"]];hv=[[tcc,"cloud ",v=>R0(v)+"%"]];
      P=[{t:"CLOUD COVER (%)",h:300,lo:0,hi:100,s:[{type:"area",a:tcc,c:C.cloud},{type:"line",a:tcc,c:C.cloud,w:1.6}]}]}
    else if(kind==="cape"){const cI=at(cape,(a,b)=>a>b),pI=at(pwat,(a,b)=>a>b),cv=cI<0?0:cape[cI];
      head=cI<0?"Instability isn't available for this model":cv<100?"Stable air: thunderstorms unlikely":`Instability peaks at ${R0(cv)} J/kg ${whenS(hrs[cI])}`+(cv>=2500?": strong storms possible":cv>=1000?": thunderstorms possible":": a few storms possible");
      if(pI>=0)head+=`; moisture (PWAT) up to ${pwat[pI].toFixed(2)} in`;
      keys=[[C.cape,"CAPE"],[C.rain,"PWAT"]];hv=[[cape,"CAPE ",v=>R0(v)+" J/kg"],[pwat,"PWAT ",v=>v.toFixed(2)+" in"]];
      P=[{t:"CAPE (J/KG) · FUEL FOR THUNDERSTORMS",h:210,zero:1,min:250,s:[{type:"area",a:cape,c:C.cape},{type:"line",a:cape,c:C.cape,w:2.2}]},
         {t:"PRECIPITABLE WATER (IN) · HOW MUCH MOISTURE IS IN THE AIR",h:150,zero:1,min:.5,s:[{type:"line",a:pwat,c:C.rain,w:2.6}]}]}
    else
    if(kind==="mmq"){
      const Q=last(q),S=last(sn),fw=at(q6,(a,b)=>a>b);
      head=Q<.01?"Dry for the next 10 days":`${Q.toFixed(2)} in of rain and melted snow over 10 days`+(S>=.1?`, ${S.toFixed(1)}″ of it as snow`:"")+(fw>=0&&q6[fw]>=.1?`; wettest ${dn(hrs[fw]-3)}`:"");
      keys=[[C.hi,"Temperature"],[C.rain,"Rain"],[C.snow,"Snow"]];
      P=[{t:"TEMPERATURE · 6-HOUR HIGH AND LOW RANGE (°F)",h:190,f32:1,s:[{type:"range",a:tn,b:tx,c:C.hi},{type:"line",a:t2m,c:C.hi,w:2.4},{type:"dayhl"}]},
         {t:"PRECIPITATION EVERY 6 HOURS (IN)",h:150,zero:1,min:.1,s:[{type:"bars",a:q6,b:s6?s6.map(v=>v==null?0:v/10):null,c:C.rain,c2:C.snow}]},
         {t:"RUNNING TOTAL, RAIN AND MELTED SNOW (IN)",h:120,zero:1,min:.1,s:[{type:"line",a:q,c:C.rain,w:2.6,end:"″ total"}]}];if(sn&&sn.some(v=>v>=.1))P.push({t:"TOTAL SNOW (IN, 10:1)",h:110,zero:1,min:1,s:[{type:"line",a:sn,c:C.snow,w:2.6,end:"″ snow"}]})}
    else if(kind==="sfc"){
      const g=at(gust&&gust[gust.length-1]!=null?gust:wind,(a,b)=>a>b),gv=g<0?null:(gust&&gust[gust.length-1]!=null?gust[g]:wind[g]),pm=at(msl,(a,b)=>a<b),tmx=at(t2m,(a,b)=>a>b),tmn=at(t2m,(a,b)=>a<b);
      head=[g>=0?`${gust&&gust[gust.length-1]!=null?"Gusts":gust&&gust.some(v=>v!=null)?"Sustained winds":"Winds"} to ${Math.round(gv)} mph ${whenS(hrs[g])}`:"",tmn>=0?`temperatures ${Math.round(t2m[tmn])}° to ${Math.round(t2m[tmx])}°`:""].filter(Boolean).join("; ");
      head=head.charAt(0).toUpperCase()+head.slice(1);
      keys=[[C.hi,"Temp"],[C.dew,"Dew point"],[C.wind,"Wind"],[C.gust,"Gust"]];
      P=[{t:"TEMPERATURE AND DEW POINT (°F)",h:170,f32:1,s:[{type:"fillbetween",a:t2m,b:d2m,c:C.hi},{type:"line",a:t2m,c:C.hi,w:2.4},{type:"line",a:d2m,c:C.dew,w:2}]},
         {t:"WIND AND GUSTS (MPH) · ARROWS POINT WHERE THE WIND BLOWS",h:140,zero:1,min:10,s:[{type:"line",a:wind,c:C.wind,w:2.4},{type:"dots",a:gust,c:C.gust},{type:"arrows"}]},
         {t:"CLOUD COVER (%)",h:90,lo:0,hi:100,s:[{type:"area",a:tcc,c:C.cloud}]},
         {t:"RUNNING PRECIPITATION TOTAL (IN)",h:110,zero:1,min:.1,s:[{type:"line",a:q,c:C.rain,w:2.6,end:"″ total"}]},
         {t:"SEA-LEVEL PRESSURE (HPA)",h:100,s:[{type:"line",a:msl,c:C.msl,w:2.2,lohi:1}]}]}
    else{
      const S=last(sn),K=last(snk),sai=V.snowai?pick(V.snowai):null,A=last(sai),Z=last(zr),I=last(ip),fs=sn?sn.findIndex(v=>v!=null&&v>=.1):-1;
      const parts=[];if(A>=.1)parts.push(`${A.toFixed(1)}″ of snow`+(Math.abs(A-S)>=.3?` (${S.toFixed(1)}″ at 10:1)`:"")+(fs>=0?`, starting ${dn(hrs[fs])}`:""));else if(S>=.1)parts.push(`${S.toFixed(1)}″ of snow`+(K>=.1&&Math.abs(K-S)>=.3?` (${K.toFixed(1)}″ with Kuchera)`:"")+(fs>=0?`, starting ${dn(hrs[fs])}`:""));
      if(Z>=.01)parts.push(`${Z.toFixed(2)}″ of freezing rain`);if(I>=.01)parts.push(`${I.toFixed(2)}″ of sleet`);
      head=parts.length?parts.join("; ").replace(/^./,c=>c.toUpperCase()):sn?"No snow or ice in this run":"Winter totals aren't available for this model yet";
      keys=[[C.snow,"Snow 10:1"],[C.snowk,"Kuchera"],...(sai?[[C.hi,"AI-trained snow"]]:[]),[C.zr,"Freezing rain"],[C.ip,"Sleet"]];
      P=[{t:"TEMPERATURE (°F) · BLUE SHADING IS BELOW FREEZING",h:150,f32:1,frz:1,s:[{type:"line",a:t2m,c:C.hi,w:2.4},{type:"line",a:d2m,c:C.dew,w:1.8}]},
         {t:"SNOW EVERY 6 HOURS (IN, 10:1)",h:120,zero:1,min:.5,s:[{type:"bars",a:s6,c:C.snow}]},
         {t:"TOTAL SNOW (IN)",h:140,zero:1,min:1,s:[{type:"line",a:sn,c:C.snow,w:2.8,end:"″ 10:1"},{type:"line",a:snk,c:C.snowk,w:2.4,dash:"6 4",end:"″ Kuchera"},...(sai?[{type:"line",a:sai,c:C.hi,w:2.6,end:"″ AI snow"}]:[])]},
         {t:"ICE (IN, LIQUID)",h:110,zero:1,min:.1,s:[{type:"line",a:zr,c:C.zr,w:2.6,end:"″ ZR"},{type:"line",a:ip,c:C.ip,w:2.2,dash:"6 4",end:"″ sleet"}]}]}
    const top=34,gap=46,Ht=top+P.reduce((a,p)=>a+p.h+gap,0)-gap+14,svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart edchart",role:"img","aria-label":head});
    svg.append(sv("rect",{x:0,y:0,width:W,height:Ht,fill:C.bg}));
    // days across the top, faint midnight lines through every panel
    for(let f=0;f<=lim;f++){const p=loc(ms(f),tz,{hour:"numeric",hour12:false});if(p.hour==="00"||p.hour==="24"){if(f>0)svg.append(sv("line",{x1:X(f),x2:X(f),y1:top-6,y2:Ht-6,stroke:C.grid}));if(f+12<=lim){const[d,wd]=fmtDay(ms(f)+3600e3,tz);svg.append(txt(X(f+12),top-16,wd.toUpperCase()+" "+d.split(" ")[0],"mid",11,C.mute))}}}
    let y=top;const panels=[];
    P.forEach(p=>{const y0=y+16,ph=p.h-16;y+=p.h+gap;panels.push([y0,ph]);
      svg.append(txt(L,y0-8,p.t,"start",11,C.mute));svg.lastChild.setAttribute("letter-spacing",".06em");
      const main=p.s.filter(s=>s.a&&!s.right),vv=main.flatMap(s=>[...(s.a||[]),...(s.type==="range"||s.type==="fillbetween"?(s.b||[]):[])]).filter(v=>v!=null);
      if(!vv.length&&!p.s.some(s=>s.right&&s.a)){svg.append(txt(L+pw/2,y0+ph/2,"Not available for this model","mid",13,C.mute));return}
      let lo=p.lo!=null?p.lo:p.zero?0:Math.min(...vv),hi=p.hi!=null?p.hi:Math.max(...vv,p.min||0);if(hi-lo<1e-6){lo-=1;hi+=1}const sc=p.hi!=null?{lo,hi,st:50}:niceS(lo,hi+(hi-lo)*.12||1,3),Y=v=>y0+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph;
      if(p.frz&&sc.lo<32)svg.append(sv("rect",{x:L,y:Y(Math.min(32,sc.hi)),width:pw,height:y0+ph-Y(Math.min(32,sc.hi)),fill:C.frz}));
      for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:C.grid}),tk(txt(L-8,Y(v)+4,+v.toFixed(2),"end",11,C.mute),unitOf(p.t)));
      if(p.f32&&sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(32),y2:Y(32),stroke:C.lo,"stroke-dasharray":"2 4"}),txt(W-R+8,Y(32)+4,"32°","start",11,C.lo));
      const path=(a,Yf)=>{let d="",pen=false;a.forEach((v,i)=>{if(v==null){pen=false;return}d+=(pen?"L":"M")+X(hrs[i]).toFixed(1)+","+Yf(v).toFixed(1)+" ";pen=true});return d};
      let endY=[];
      p.s.forEach(s=>{const a=s.a;let Yf=Y;
        if(s.right){const av=(a||[]).filter(v=>v!=null);if(!av.length)return;const s2=niceS(0,Math.max(...av,1)*1.12,3);Yf=v=>y0+ph-(v-s2.lo)/(s2.hi-s2.lo)*ph}
        if(s.type==="range")a.forEach((v,i)=>{const b=s.b[i];if(v==null||b==null||hrs[i]===0)return;svg.append(sv("line",{x1:X(hrs[i]-3),x2:X(hrs[i]-3),y1:Y(v),y2:Y(b),stroke:s.c,"stroke-opacity":.28,"stroke-width":Math.max(2,pw/lim*6*.55),"stroke-linecap":"round"}))});
        else if(s.type==="fillbetween"){if(!s.b)return;let d="";const ok=hrs.map((f,i)=>a[i]!=null&&s.b[i]!=null);const ii=hrs.map((f,i)=>i).filter(i=>ok[i]);if(ii.length<2)return;d=ii.map((i,k)=>(k?"L":"M")+X(hrs[i]).toFixed(1)+","+Y(a[i]).toFixed(1)).join(" ")+" "+ii.slice().reverse().map(i=>"L"+X(hrs[i]).toFixed(1)+","+Y(s.b[i]).toFixed(1)).join(" ")+" Z";svg.append(sv("path",{d,fill:s.c,"fill-opacity":.1}))}
        else if(s.type==="area"){if(!a)return;const ii=hrs.map((f,i)=>i).filter(i=>a[i]!=null);if(!ii.length)return;svg.append(sv("path",{d:`M${X(hrs[ii[0]])},${Y(0)} `+ii.map(i=>`L${X(hrs[i]).toFixed(1)},${Y(a[i]).toFixed(1)}`).join(" ")+` L${X(hrs[ii[ii.length-1]])},${Y(0)} Z`,fill:s.c,"fill-opacity":.45}))}
        else if(s.type==="bars"){if(!a)return;const bw=Math.max(2,pw/lim*6*.72);a.forEach((v,i)=>{if(v==null||v<=0||hrs[i]===0)return;const x=X(hrs[i]-3)-bw/2,sn2=s.b?Math.min(v,s.b[i]||0):0;
          if(v-sn2>0)svg.append(sv("rect",{x,y:Y(v),width:bw,height:Y(sn2)-Y(v),fill:s.c}));if(sn2>0)svg.append(sv("rect",{x,y:Y(sn2),width:bw,height:Y(0)-Y(sn2),fill:s.c2}));
          if(v>=(kind==="winter"?.5:.1)&&bw>=7)svg.append(txt(x+bw/2,Y(v)-4,v.toFixed(kind==="winter"?1:2).replace(/^0\./,"."),"mid",10,C.mute))})}
        else if(s.type==="dots"){if(!a)return;a.forEach((v,i)=>{if(v!=null)svg.append(sv("circle",{cx:X(hrs[i]),cy:Y(v),r:2.6,fill:s.c}))})}
        else if(s.type==="arrows"){if(!V.wdir)return;const wd=pick(V.wdir),step=Math.max(1,Math.round(hrs.length/36));wd.forEach((d0,i)=>{if(i%step||d0==null)return;const r=(d0+180)*Math.PI/180,x0=X(hrs[i]),yy=y0+ph-9,l=10,dx=Math.sin(r)*l/2,dy=-Math.cos(r)*l/2;
          svg.append(sv("line",{x1:x0-dx,y1:yy-dy,x2:x0+dx,y2:yy+dy,stroke:C.mute,"stroke-width":1.4,"marker-end":"url(#edarr)"}))})}
        else if(s.type==="dayhl"){let cur=null,grp=[];const flush=()=>{if(!grp.length)return;const hiI=grp.reduce((b,i)=>tx[i]>tx[b]?i:b),loI=grp.reduce((b,i)=>tn[i]<tn[b]?i:b);
            svg.append(txt(X(hrs[hiI]-3),Y(tx[hiI])-8,Math.round(tx[hiI]),"mid",13,C.hi),txt(X(hrs[loI]-3),Y(tn[loI])+18,Math.round(tn[loI]),"mid",13,C.lo));[...svg.querySelectorAll("text")].slice(-2).forEach(t=>t.setAttribute("font-weight","700"));grp=[]};
          hrs.forEach((f,i)=>{if(f===0||tx[i]==null||tn[i]==null)return;const k=new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(ms(f)-3*3600e3));if(k!==cur){flush();cur=k}grp.push(i)});flush()}
        else if(s.type==="line"){if(!a||!a.some(v=>v!=null))return;svg.append(sv("path",{d:path(a,Yf),fill:"none",stroke:s.c,"stroke-width":s.w||2,"stroke-dasharray":s.dash||null,"stroke-linejoin":"round"}));
          if(s.lohi){const lI=at(a,(x,y)=>x<y),hI=at(a,(x,y)=>x>y);svg.append(txt(X(hrs[lI]),Y(a[lI])+16,Math.round(a[lI]),"mid",12,s.c),txt(X(hrs[hI]),Y(a[hI])-7,Math.round(a[hI]),"mid",12,s.c))}
          if(s.end){const v=last(a);let ey=Yf(v)+4;endY.forEach(o=>{if(Math.abs(o-ey)<14)ey=o+(ey>=o?14:-14)});endY.push(ey);svg.append(txt(W-R+8,ey,v.toFixed(/snow|Kuchera|10:1/.test(s.end)?1:2)+s.end,"start",12,s.c));svg.lastChild.setAttribute("font-weight","700")}}});
    });
    svg.prepend(sv("defs",{},[sv("marker",{id:"edarr",viewBox:"0 0 6 6",refX:3,refY:3,markerWidth:4,markerHeight:4,orient:"auto"},[sv("path",{d:"M0,0 L6,3 L0,6 Z",fill:C.mute})])]));
    if(hv)hover(svg,hrs.map((f,i)=>({x:X(f),t:`${when(ms(f),tz)} (F${f}): `+hv.filter(([a])=>a&&a[i]!=null&&!(f===0&&a===q6)).map(([a,p,fm])=>p+fm(a[i])).join(", ")})),L,W-R,top,Ht-14);else
    hover(svg,hrs.map((f,i)=>({x:X(f),t:`${when(ms(f),tz)} (F${f}): `+[t2m&&t2m[i]!=null?`${Math.round(t2m[i])}°F`:"",d2m&&d2m[i]!=null&&kind!=="mmq"?`dew ${Math.round(d2m[i])}°`:"",kind==="sfc"&&wind&&wind[i]!=null?`wind ${Math.round(wind[i])}${gust&&gust[i]!=null?" g"+Math.round(gust[i]):""} mph`:"",kind==="sfc"&&tcc&&tcc[i]!=null?`cloud ${Math.round(tcc[i])}%`:"",kind!=="winter"&&q6&&q6[i]!=null&&f>0?`6-h ${q6[i].toFixed(2)} in`:"",kind!=="winter"&&q&&q[i]!=null?`total ${q[i].toFixed(2)} in`:"",sn&&sn[i]!=null?`snow ${sn[i].toFixed(1)} in`:"",kind==="winter"&&snk&&snk[i]!=null?`Kuchera ${snk[i].toFixed(1)}`:"",kind==="winter"&&zr&&zr[i]!=null&&zr[i]>0?`ZR ${zr[i].toFixed(2)}`:"",kind==="sfc"&&msl&&msl[i]!=null?`${Math.round(msl[i])} hPa`:""].filter(Boolean).join(", ")})),L,W-R,top,Ht-6);
    svg.querySelectorAll("line").forEach(l=>{if(l.getAttribute("stroke")==="#111")l.setAttribute("stroke",C.mute)});
    const sub=`${ap.n} · ${kind==="mmq"?"next 10 days":"next "+Math.round(lim/24)+" days"} · ${S.m.name} run ${fmtDay(run,tz)[0]}`;
    return edShell(head,sub,keys,svg,dark)}
  function show(D,ap,ch,svg,note){
    const r=new Date(Date.parse(D.run+"Z")),ut=`${String(r.getUTCHours()).padStart(2,"0")}z ${r.getUTCDate()} ${r.toLocaleString("en-US",{month:"short",timeZone:"UTC"})} ${r.getUTCFullYear()}`,g=gridPt(ap,.25);S.pos={lat:ap.lat,lon:ap.lon};
    stage.replaceChildren(h("div",{class:"mhead"},[h("div",{},[h("b",{text:`${S.m.name} ${S.m.res}`}),S.m.cmp?" · newest runs: ":" Init "+ut+" • ",h("b",{text:`${ch[3]==="Multi-run"?"Multi-run ":""}${ch[1]}${ch[2]?" ("+ch[2]+")":""}`})]),h("div",{},[h("b",{text:ap.n})," • "+S.ap+` [${Math.abs(ap.lat).toFixed(4)}°${ap.lat>=0?"N":"S"}, ${Math.abs(ap.lon).toFixed(4)}°${ap.lon>=0?"E":"W"}${ap.el!=null?", "+ap.el+"ft elev":""}]`]),h("div",{text:`Values from the nearest model grid point on land · times shown in ${ap.tz.replace("_"," ")}`})]),...(svg?[h("div",{class:"mwrap"},[svg,tip])]:[]),h("p",{class:"note",text:note}),...ownNote());
  }
  // our own models: what they are made from, the same words as under their maps
  const ownNote=()=>{const m=S.m.cmp?SRM.find(x=>x.src==="aimodel"):S.m;if(!m||m.src!=="aimodel")return[];
    return[h("p",{class:"note"},[(m.id==="cwxai"?"Daily highs and lows use our temperatures, with the GFS's for the hours in between. Gusts and CAPE cover the first 3 days. ":m.fresh?`The hours ahead were brought up to date with the ${new Date(tagMs(m.fresh)).toLocaleString([],{weekday:"short",hour:"numeric"})} HRRR and measured temperatures. `:"")+"Temperatures include how much each airport usually differs from our map. CommunicateWeather AI is our own experimental model, not an official forecast. Made from "+(m.id==="cwxhr"?"NOAA and ECMWF":"NOAA, ECMWF, DWD and Canadian")+" open data (CC BY 4.0), modified. ",...(m.id==="cwxai"?["Late versions of a run include Google WeatherNext 3, © 2024-6 Google LLC: experimental data, not validated or approved for real world use. ",h("a",{href:"aimodel.html#google",text:"About Google's data"})]:[])])]}
  // ---- Short-range: one model hour by hour, or the HRRR, RRFS and NBM on the same time line
  const SRC=[["Hour by hour",[["sr_all","Everything",""],["sr_temp","Temperature","°F"],["sr_rain","Rain and snow","in"],["sr_wind","Wind and gusts","mph"],["sr_cloud","Cloud cover","%"]]]],SRF=SRC[0][1];
  async function drawShort(){
    const m=S.m,a=find(S.ap),list=m.cmp?SRM:[m],dark=isDark(),C=edPal(dark),MC={cwxhr:dark?"#f2a900":"#9a6a00",hrrr:dark?"#ff8a6b":"#d2452b",rrfs:dark?"#6cb4de":"#1f6fb3",nbm:dark?"#6fd0a0":"#1f8a55"};
    const got=(await Promise.all(list.map(async b=>{try{const D=await load(a.st,b),ap=D.airports[a.id];if(!ap||!ap.v.t2m||!ap.v.t2m.some(x=>x!=null))return null;const run=Date.parse(D.run+"Z"),V=ap.v,t=D.hours.map(f=>run+f*36e5);
      const from=k=>{const A=V[k];return A&&A.some(x=>x!=null)?A.map((x,i)=>x==null&&D.hours[i]===0?0:x):null};return{id:b.id,name:m.cmp&&b.id==="cwxhr"?"Our AI":b.name,run,t,V,q:from("qpft"),sn:from("snow")||from("snowai"),ap,c:MC[b.id]}}catch(e){if(!m.cmp)throw e;return null}}))).filter(Boolean);
    const ch=SRF.find(c=>c[0]===S.ch);if(!got.length){stage.replaceChildren(h("p",{class:"note",text:m.cmp?"The short-range models have no data for this airport right now.":`The ${m.name} has no data for this airport. It covers the lower 48 states${m.id==="nbm"?", Alaska and Hawaii, at airports with regular weather reports":""}.`}));return}
    const tz=(got.find(g=>g.ap.tz)||{ap:{}}).ap.tz||((await load(a.st,DET).catch(()=>null))||{airports:{}}).airports[a.id]?.tz||"America/New_York",now=Math.floor(Date.now()/36e5)*36e5;
    const t0=Math.min(now,Math.max(...got.map(g=>g.t[g.t.length-1]))-6*36e5),t1=Math.min(t0+60*36e5,Math.max(...got.map(g=>g.t[g.t.length-1])));
    // amounts start at zero now, so runs that began at different times can be compared
    const zero=(g,A)=>{if(!A)return null;let b=0;g.t.forEach((t,i)=>{if(t<=t0&&A[i]!=null)b=A[i]});return A.map((x,i)=>x==null||g.t[i]<t0?null:Math.max(0,x-b))};got.forEach(g=>{g.q=zero(g,g.q);g.sn=zero(g,g.sn)});
    const W=1000,L=58,R=70,pw=W-L-R,X=t=>L+(t-t0)/(t1-t0)*pw,one=!m.cmp,g0=got[0],P=[],want=k=>S.ch==="sr_all"||S.ch===k;
    const ser=(g,A,c,w=2.8,d)=>({t:g.t,A,c,w,d}),max=(k,lo)=>Math.max(lo,...got.flatMap(g=>(g[k]||[]).filter(x=>x!=null)));
    if(want("sr_temp"))P.push({t:one?"TEMPERATURE & DEW POINT (°F)":"TEMPERATURE (°F)",h:170,u:"F",frz:true,s:got.flatMap(g=>[ser(g,g.V.t2m,one?C.hi:g.c),...(one?[ser(g,g.V.d2m,C.dew,2)]:[])])});
    const wet=max("q",0)>=.005,white=max("sn",0)>=.1;
    if(want("sr_rain")){if(one)P.push({t:"RAIN OR MELTED SNOW EACH HOUR (in)",h:90,u:"in",zero:true,bars:g0,min:.05});P.push({t:"TOTAL FROM NOW ON (in)",h:110,u:"in",zero:true,min:.1,s:got.map(g=>ser(g,g.q,one?C.rain:g.c))});
      if(white)P.push({t:"SNOWFALL FROM NOW ON (in)",h:100,u:"sn",zero:true,min:1,s:got.map(g=>ser(g,g.sn,one?C.snow:g.c))})}
    if(want("sr_wind"))P.push({t:one?"WIND & GUSTS (mph)":"WIND GUSTS (mph)",h:120,u:"mph",zero:true,min:10,s:got.flatMap(g=>one?[ser(g,g.V.gust,C.gust,2,"5 4"),ser(g,g.V.wind,C.wind)]:[ser(g,g.V.gust,g.c)])});
    if(want("sr_cloud")&&got.some(g=>(g.V.tcc||[]).some(x=>x!=null)))P.push({t:"CLOUD COVER (%)",h:80,zero:true,top:100,s:got.map(g=>ser(g,g.V.tcc,one?C.cloud:g.c,2.4))});
    if(!P.length)return stage.replaceChildren(h("p",{class:"note",text:`The ${m.name} has no cloud cover. Try the HRRR, RRFS or NBM.`}));
    if(P.length===1||P.length===2&&S.ch==="sr_rain")P.forEach(p=>p.h*=1.6);
    let y=34;P.forEach(p=>{p.y=y;y+=p.h+54});const Ht=y+6,svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart edchart",role:"img","aria-label":`${m.name} hour by hour, ${a.n}`});svg.append(sv("rect",{x:0,y:0,width:W,height:Ht,fill:C.bg}));
    const TC=[C.rain,C.snow,C.ip,C.zr],hrs1=(t1-t0)/36e5,every=hrs1>40?6:hrs1>20?3:2;
    P.forEach(p=>{const seen=(p.s||[]).flatMap(s=>s.t.flatMap((t,i)=>t>=t0&&t<=t1&&s.A&&s.A[i]!=null?[s.A[i]]:[]));let bars=[];
      // each bar is the change in the running total over its step, per hour, colored by what falls
      if(p.bars){const g=p.bars;let k=-1;g.t.forEach((t,i)=>{if(!g.q||g.q[i]==null)return;if(k>=0){const dh=(t-g.t[k])/36e5,v=(g.q[i]-g.q[k])/dh;if(v>=.004)bars.push([g.t[k],t,v,g.V.ty&&g.V.ty[i]!=null?g.V.ty[i]:g.sn&&g.sn[i]-g.sn[k]>.05?1:0])}k=i});seen.push(...bars.map(b=>b[2]))}
      const lo=p.zero?0:Math.min(...seen),hi=p.top||Math.max(...seen,p.min||-1e9),sc=p.top?{lo:0,hi:100,st:50}:niceS(lo,hi+(hi-lo)*.04,4),Y=v=>p.y+p.h-(v-sc.lo)/(sc.hi-sc.lo)*p.h;
      svg.append(txt(L,p.y-10,p.t,"start",13,C.ink));
      for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:C.grid}),tk(txt(L-8,Y(v)+4,String(+v.toFixed(2)),"end",12,C.mute),p.u));
      if(p.frz&&sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(32),y2:Y(32),stroke:C.lo,"stroke-dasharray":"2 4"}),txt(W-R+6,Y(32)+4,"freezing","start",12,C.lo));
      bars.forEach(([b0,b1,v,ty])=>{const x=X(b0)+1,w=Math.max(1.5,X(Math.min(b1,t1))-X(b0)-2);if(b0<t1)svg.append(sv("rect",{x,y:Y(v),width:w,height:Y(0)-Y(v),fill:TC[ty]||C.rain}))});
      if(p.bars&&!bars.length)svg.append(txt(W/2,p.y+p.h/2+5,"Nothing falling","mid",14,C.mute));
      (p.s||[]).forEach(s=>{if(!s.A)return;let d="";s.t.forEach((t,i)=>{if(s.A[i]==null||t<t0||t>t1)return;d+=(d?"L":"M")+X(t).toFixed(1)+","+Y(s.A[i]).toFixed(1)});if(d)svg.append(sv("path",{d,fill:"none",stroke:s.c,"stroke-width":s.w,"stroke-linejoin":"round",...(s.d?{"stroke-dasharray":s.d}:{})}))});
      for(let t=t0;t<=t1;t+=36e5){const q=loc(t,tz,{hour:"numeric",hour12:false,weekday:"short"}),hr=+q.hour%24;if(hr===0)svg.append(sv("line",{x1:X(t),x2:X(t),y1:p.y,y2:p.y+p.h,stroke:C.mute,"stroke-opacity":.6}));
        if(hr%every===0)svg.append(txt(X(t),p.y+p.h+17,hr===0?q.weekday:hr===12?"noon":hr%12+(hr<12?"a":"p"),"mid",12,hr===0?C.ink:C.mute))}});
    // the numbers under the pointer, or under a finger
    const near=(g,A,t,gap=1.6)=>{let b=null;g.t.forEach((x,i)=>{if(A&&A[i]!=null&&Math.abs(x-t)<=gap*36e5&&(b==null||Math.abs(x-t)<Math.abs(g.t[b]-t)))b=i});return b==null?null:A[b]},say=(v,u,d=0)=>v==null?"–":v.toFixed(d)+u;
    const pts=[];for(let t=t0;t<=t1;t+=36e5)pts.push({x:X(t),t:`${when(t,tz)}  `+got.map(g=>`${one?"":g.name+": "}${say(near(g,g.V.t2m,t),"°F")}, gusts ${say(near(g,g.V.gust,t),"")}${one?(g.V.tcc||[]).some(x=>x!=null)?`, clouds ${say(near(g,g.V.tcc,t),"%")}`:"":""}, total ${say(near(g,g.q,t,3.1),"″",2)}${white?`, snow ${say(near(g,g.sn,t,3.1),"″",1)}`:""}`).join("  •  ")});
    hover(svg,pts,L,W-R,P[0].y,Ht-50,W,C.ink);
    const end=t=>loc(t,tz,{weekday:"short",hour:"numeric"}),til=g=>{const p=end(Math.min(t1,g.t[g.t.length-1]));return`${p.weekday} ${p.hour} ${p.dayPeriod||""}`.trim()},tot=g=>{const A=(g.q||[]).filter((x,i)=>x!=null&&g.t[i]<=t1);return A.length?A[A.length-1]:null};
    let head;if(one){const T=g0.V.t2m.filter((x,i)=>x!=null&&g0.t[i]>=t0&&g0.t[i]<=t1),q=tot(g0);head=`${Math.round(Math.min(...T))}° to ${Math.round(Math.max(...T))}° through ${til(g0)}, ${q==null||q<.005?"and dry":q.toFixed(2)+"″ of rain or melted snow"}`}
    else{const common=Math.min(...got.map(g=>g.t[g.t.length-1])),dif=[];for(let t=t0;t<=common;t+=36e5){const A=got.map(g=>near(g,g.V.t2m,t)).filter(x=>x!=null);if(A.length>1)dif.push([Math.max(...A)-Math.min(...A),t])}const b=dif.sort((p,q)=>q[0]-p[0])[0];
      head=!b?"The short-range models side by side":b[0]<4?"All of them agree within a few degrees":`Biggest split: ${Math.round(b[0])}° apart at ${end(b[1]).weekday} ${end(b[1]).hour} ${end(b[1]).dayPeriod||""}`}
    const zt=g=>new Date(g.run).toISOString().slice(11,13)+"z",keys=one?[[C.hi,"Temp"],[C.dew,"Dew point"],...(wet?[[C.rain,"Rain"]]:[]),...(white?[[C.snow,"Snow"]]:[]),[C.wind,"Wind"],[C.gust,"Gusts"]]:got.map(g=>[g.c,g.name]);
    show({run:new Date(g0.run).toISOString().slice(0,19)},{...a,...g0.ap,tz,n:a.n,lat:a.lat,lon:a.lon},["",m.cmp?got.map(g=>`${g.name} ${zt(g)}`).join(", "):ch[1],""],edShell(head,`${a.n} · from now, local time`,keys,svg,dark),
      (m.cmp?`The newest run of each: ${got.map(g=>`${g.name} from ${zt(g)}, to ${til(g)}`).join("; ")}.${got.length<SRM.length?" A model that's missing has no data for this airport right now.":""} `:"")+"Rain and snow count from now on. Our AI model, HRRR and RRFS numbers are the nearest model grid point; NBM numbers are the National Weather Service's blend for the airport itself, hourly for a day and every 3 hours after that.")}
  // running totals from the airport JSON (hour 0 counts as zero); falls back to adding up the 6 h amounts
  function totalsOf(V,hrs){
    const z=k=>V[k]&&V[k].some(x=>x!=null)?hrs.map((f,i)=>V[k][i]!=null?V[k][i]:(f===0?0:null)):null;
    let q=z("qpft");if(!q){let c=0;q=hrs.map((f,i)=>{if(f>0&&V.apcp&&V.apcp[i]!=null)c+=V.apcp[i]*(i>0?(f-hrs[i-1])/6:1);return c})}
    const sn=z("snow");
    const t24=a=>a&&hrs.map((f,i)=>{const k=hrs.indexOf(f-24);return k<0||a[i]==null||a[k]==null?null:Math.max(0,a[i]-a[k])});
    return{q,sn,snk:z("snowk"),zr:z("zr"),ip:z("ip"),sn6:z("sn6"),q24:t24(q),sn24:t24(sn)}}
  function summary(kind,D,ap){
    const hrs=D.hours,V=ap.v,run=Date.parse(D.run+"Z"),tz=ap.tz,ms=f=>run+f*3600e3,T=totalsOf(V,hrs),W=1000,L=70,R=56,pw=W-L-R;
    if(kind==="mmq"){
      const cols=hrs.map((f,i)=>i).filter(i=>hrs[i]>0&&hrs[i]<=240),n=cols.length,cw=pw/n,rh=24,Tp=14,hasMx=V.tmax&&V.tmax.some(x=>x!=null);
      const rowsTop=hasMx?[["TMAX",V.tmax],["TMIN",V.tmin]]:[["TEMP",V.t2m]],bp=250,y1=Tp+rowsTop.length*rh+16,y2=y1+bp+16,Ht=y2+2*rh+58,svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart",role:"img"});
      const X=k=>L+k*cw,fnt=Math.min(10,cw*.55);
      const cellRow=(y,label,vals,col,dec)=>{svg.append(txt(L-8,y+rh/2+4,label,"end",11));cols.forEach((i,k)=>{const v=vals?vals[i]:null,c=v==null?null:col(v);svg.append(sv("rect",{x:X(k)+.4,y,width:cw-.8,height:rh,fill:c||"#f4f4f4",stroke:"#fff","stroke-width":.6}));if(v!=null&&cw>=13)svg.append(txt(X(k)+cw/2,y+rh/2+3.5,dec?(v<.005?"0":v.toFixed(v>=10?0:dec)).replace(/^0\./,"."):Math.round(v),"mid",fnt,darkCell(c)?"#fff":"#111"))})};
      rowsTop.forEach(([lb,vals],r)=>cellRow(Tp+r*rh,lb,vals,tcol,0));
      // 6-hour QPF bars, split into the snow part (blue) and the rest (green)
      const q6=cols.map(i=>V.apcp?V.apcp[i]:null),s6=cols.map(i=>T.sn6&&T.sn6[i]!=null?T.sn6[i]/10:0),mx=Math.max(.1,...q6.filter(x=>x!=null)),sc=niceS(0,mx*1.1,5),Y=v=>y1+bp-(v-sc.lo)/(sc.hi-sc.lo)*bp;
      grid(svg,sc,Y,L,W-R,"in");const yl=txt(16,y1+bp/2,"6-Hour QPF (in)","mid",11);yl.setAttribute("transform",`rotate(-90 16 ${y1+bp/2})`);svg.append(yl,sv("rect",{x:L,y:y1,width:pw,height:bp,fill:"none",stroke:"#111"}));
      cols.forEach((i,k)=>{const q=q6[k];if(q==null||q<=0)return;const sn=Math.min(q,s6[k]||0),w=Math.max(2,cw*.7),x=X(k)+(cw-w)/2;
        svg.append(sv("rect",{x,y:Y(q),width:w,height:Y(q-sn)-Y(q),fill:"#3fae49"}),sv("rect",{x,y:Y(sn),width:w,height:Y(0)-Y(sn),fill:"#3f7fd6"}));if(q>=.01&&cw>=13)svg.append(txt(x+w/2,Y(q)-3,q.toFixed(2).replace(/^0\./,"."),"mid",Math.min(9,cw*.5),"#111"))});
      [["#3fae49","Rain / mix"],["#3f7fd6","Snow (liquid)"]].forEach(([c,nm],j)=>svg.append(sv("rect",{x:L+10+j*130,y:y1+8,width:14,height:8,fill:c}),txt(L+28+j*130,y1+16,nm,"start",12)));
      cellRow(y2,"Total QPF",T.q,v=>bandCol(v,CQ_LV,CQ_C),2);cellRow(y2+rh,"Total Snow",T.sn,v=>bandCol(v,CS_LV,CS_C),1);
      let lastD="";cols.forEach((i,k)=>{const p=loc(ms(hrs[i]),tz,{weekday:"short",day:"numeric",month:"numeric",hour:"numeric",hour12:false});const dk=p.month+"/"+p.day;
        if(k%Math.max(1,Math.round(18/cw))===0)svg.append(txt(X(k)+cw/2,Ht-38,(p.hour==="24"?"00":p.hour)+"","mid",9,"#555"));
        if(dk!==lastD){svg.append(sv("line",{x1:X(k),x2:X(k),y1:Tp,y2:Ht-30,stroke:"#8a94a0","stroke-opacity":.5}),txt(X(k)+2,Ht-22,dk,"start",11),txt(X(k)+2,Ht-8,p.weekday,"start",11));lastD=dk}});
      hover(svg,cols.map((i,k)=>({x:X(k)+cw/2,t:`${when(ms(hrs[i]),tz)} (F${hrs[i]}): `+[hasMx?`max ${fmt(V.tmax[i],0)}°F, min ${fmt(V.tmin[i],0)}°F`:`temp ${fmt(V.t2m[i],0)}°F`,`6-h QPF ${fmt(V.apcp&&V.apcp[i],2)} in`,`total QPF ${fmt(T.q[i],2)} in`,T.sn?`total snow ${fmt(T.sn[i],1)} in`:""].filter(Boolean).join(", ")})),L,W-R,Tp,y2+2*rh);
      return svg}
    // stacked panels on one time axis
    const fmax=Math.max(...hrs),X=f=>L+f/fmax*pw,Tp=14,gap=22;
    const P=kind==="sfc"?[
      {t:"Temp / Dew Pt (°F)",s:[["t2m","#d9382b","Temperature"],["d2m","#1a9a55","Dew point"]],f32:true,h:150},
      {t:"Wind / Gust (mph)",s:[["wind","#1f4fd8","Wind"],["gust","#e0402a","Gust",1]],zero:true,h:120,barbs:true},
      {t:"Cloud Cover (%)",s:[["tcc","#6b7b8c","Cloud cover"]],lo:0,hi:100,area:true,h:100},
      {t:"Total QPF (in)",s:[["_q","#1a9a55","Total QPF"],["_sn","#2a78d6","Total snow 10:1 (right)",0,1]],zero:true,h:130},
      {t:"MSLP (hPa)",s:[["msl","#6a3fc4","MSLP"]],h:100}]:[
      {t:"Temperature (°F)",s:[["t2m","#d9382b","Temperature"],["d2m","#1a9a55","Dew point"]],f32:true,h:140},
      {t:"6-Hour Snow (in)",s:[["_sn6","#3f7fd6","6-h snowfall (10:1)"]],zero:true,bars:true,h:130},
      {t:"Total Snow (in)",s:[["_sn","#2a78d6","10:1 ratio"],["_snk","#8a3fc4","Kuchera ratio"]],zero:true,h:150},
      {t:"Ice Totals (in)",s:[["_zr","#e0206e","Freezing rain"],["_ip","#8646d6","Sleet"]],zero:true,h:120}];
    const series={_q:T.q,_sn:T.sn,_snk:T.snk,_sn6:T.sn6,_zr:T.zr,_ip:T.ip};
    const val=k=>series[k]!==undefined?series[k]:V[k];
    const Ht=Tp+P.reduce((a,p)=>a+p.h+gap,0)+40,svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart",role:"img"});
    let y=Tp;const Ys=[];
    P.forEach(p=>{const ph=p.h,y0=y;const main=p.s.filter(s=>!s[4]),alt=p.s.filter(s=>s[4]);
      const vv=main.flatMap(([k])=>(val(k)||[]).filter(x=>x!=null));if(!vv.length){svg.append(txt(L+pw/2,y0+ph/2,`${p.t}: not available for this model`,"mid",12,"#777"),sv("rect",{x:L,y:y0,width:pw,height:ph,fill:"none",stroke:"#111"}));y+=ph+gap;return}
      let lo=p.lo!=null?p.lo:p.zero?0:Math.min(...vv),hi=p.hi!=null?p.hi:Math.max(...vv,p.zero?(/QPF|Ice/.test(p.t)?.1:1):-1e9);const sc=p.hi!=null?{lo,hi,st:(hi-lo)/4}:niceS(lo,hi+(hi-lo)*.06||1,4),Yf=v=>y0+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph;
      grid(svg,sc,Yf,L,W-R,unitOf(p.t));svg.append(txt(14,y0+ph/2,p.t,"mid",11,"currentColor"));svg.lastChild.setAttribute("transform",`rotate(-90 14 ${y0+ph/2})`);
      if(p.f32&&sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Yf(32),y2:Yf(32),stroke:"#2a78d6","stroke-dasharray":"5 4"}));
      const line=(arr,c,Y,dots)=>{let d="",pen=false;hrs.forEach((f,i)=>{const v=arr[i];if(v==null){pen=false;return}d+=(pen?"L":"M")+X(f).toFixed(1)+","+Y(v).toFixed(1)+" ";pen=true});svg.append(sv("path",{d,fill:"none",stroke:c,"stroke-width":2.2,"stroke-dasharray":dots?"2 3":null}))};
      main.forEach(([k,c,nm,dots])=>{const a=val(k);if(!a)return;
        if(p.area){let d="M"+X(hrs[0])+","+Yf(0);hrs.forEach((f,i)=>{if(a[i]!=null)d+=" L"+X(f)+","+Yf(a[i])});d+=" L"+X(hrs[hrs.length-1])+","+Yf(0)+"Z";svg.append(sv("path",{d,fill:c,opacity:.45}))}
        else if(p.bars){const bw=Math.max(2,pw/fmax*6*.75);hrs.forEach((f,i)=>{if(f>0&&a[i]!=null&&a[i]>0)svg.append(sv("rect",{x:X(f)-bw,y:Yf(a[i]),width:bw,height:Yf(0)-Yf(a[i]),fill:c}))})}
        else line(a,c,Yf,dots)});
      if(alt.length){const av=alt.flatMap(([k])=>(val(k)||[]).filter(x=>x!=null));if(av.length){const s2=niceS(0,Math.max(...av,1)*1.06,4),Y2=v=>y0+ph-(v-s2.lo)/(s2.hi-s2.lo)*ph;
        for(let v=s2.lo;v<=s2.hi+1e-9;v+=s2.st)svg.append(txt(W-R+6,Y2(v)+4,+v.toFixed(1),"start",11,alt[0][1]));alt.forEach(([k,c])=>line(val(k),c,Y2))}}
      if(p.barbs&&V.wdir){const step=Math.max(1,Math.round(hrs.length/40));hrs.forEach((f,i)=>{if(i%step||V.wdir[i]==null||V.wind[i]==null)return;const a=(V.wdir[i]+180)*Math.PI/180,x0=X(f),yy=y0+ph-10,l=9;svg.append(sv("line",{x1:x0-Math.sin(a)*l/2,y1:yy+Math.cos(a)*l/2,x2:x0+Math.sin(a)*l/2,y2:yy-Math.cos(a)*l/2,stroke:"#111","stroke-width":1.2,"marker-end":"url(#arr)"}))})}
      p.s.forEach(([k,c,nm],j)=>svg.append(sv("rect",{x:L+8+j*190,y:y0+6,width:14,height:4,fill:c}),txt(L+26+j*190,y0+12,nm,"start",11)));
      svg.append(sv("rect",{x:L,y:y0,width:pw,height:ph,fill:"none",stroke:"#111"}));Ys.push([y0,ph]);y+=ph+gap});
    svg.prepend(sv("defs",{},[sv("marker",{id:"arr",viewBox:"0 0 6 6",refX:3,refY:3,markerWidth:4,markerHeight:4,orient:"auto"},[sv("path",{d:"M0,0 L6,3 L0,6 Z",fill:"#111"})])]));
    days(svg,hrs,ms,tz,fmax,X,Tp,y-gap,Ht,fmtDay,loc);
    hover(svg,hrs.map((f,i)=>({x:X(f),t:`${when(ms(f),tz)} (F${f}): `+P.flatMap(p=>p.s.map(([k,,nm])=>{const a=val(k);return a&&a[i]!=null?`${nm} ${(+a[i]).toFixed(/QPF|Ice|Snow/.test(p.t)?2:0)}`:""})).filter(Boolean).join(", ")})),L,W-R,Tp,y-gap);
    return svg}
  const fmt=(v,d)=>v==null?"–":(+v).toFixed(d);
  // ---- Week at a Glance: day cards + temperature / falling / total strips (design option C; dark theme = night version)
  const GICON={sun:'<circle cx="12" cy="12" r="4.5"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
    cloud:'<path d="M7 18h10.5a4 4 0 0 0 .4-8 6 6 0 0 0-11.6 1.6A3.3 3.3 0 0 0 7 18z"/>',rain:'<path d="M7 14h10.5a4 4 0 0 0 .4-8 6 6 0 0 0-11.6 1.6A3.3 3.3 0 0 0 7 14z"/><path d="M8 17l-1 3M12 17l-1 3M16 17l-1 3"/>',
    snow:'<path d="M7 13h10.5a4 4 0 0 0 .4-8 6 6 0 0 0-11.6 1.6A3.3 3.3 0 0 0 7 13z"/><path d="M8 17v4M6 19h4M15 17v4M13 19h4"/>',ice:'<path d="M7 13h10.5a4 4 0 0 0 .4-8 6 6 0 0 0-11.6 1.6A3.3 3.3 0 0 0 7 13z"/><path d="M8 16l-1 2.5M12 16l-1 2.5M16 16l-1 2.5M6 21h12"/>',
    pcloud:'<circle cx="8" cy="8" r="3.2"/><path d="M8 2.5v1.3M2.5 8h1.3M4.2 4.2l.9.9M11.8 4.2l-.9.9"/><path d="M9 19h8.5a3.6 3.6 0 0 0 .3-7.2 5 5 0 0 0-9.4 1.5A2.9 2.9 0 0 0 9 19z"/>'};
  const gico=(k,c)=>{const e=document.createElement("span");e.className="gico";e.innerHTML=`<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${GICON[k]}</svg>`;return e};
  const RIB_T=[[15,[108,75,196]],[25,[58,95,208]],[32,[79,195,232]],[40,[89,184,106]],[50,[182,217,74]],[60,[242,224,74]],[75,[245,169,58]],[90,[214,42,34]]];
  const ribCol=t=>{if(t<=RIB_T[0][0])return`rgb(${RIB_T[0][1]})`;for(let i=1;i<RIB_T.length;i++)if(t<=RIB_T[i][0]){const f=(t-RIB_T[i-1][0])/(RIB_T[i][0]-RIB_T[i-1][0]),a=RIB_T[i-1][1],b=RIB_T[i][1];return`rgb(${a.map((x,k)=>Math.round(x+(b[k]-x)*f))})`}return`rgb(${RIB_T[RIB_T.length-1][1]})`};
  function glance(D,ap){
    const hrs=D.hours,V=ap.v,run=Date.parse(D.run+"Z"),tz=ap.tz,ms=f=>run+f*3600e3,T=totalsOf(V,hrs),dark=document.documentElement.dataset.theme==="dark"||(!document.documentElement.dataset.theme&&matchMedia("(prefers-color-scheme:dark)").matches);
    const dk=x=>new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(x)),first=dk(Date.now()),days=[],by={};
    const idx=hrs.map((f,i)=>i).filter(i=>hrs[i]<=192);
    // what is falling in each step
    const fall=hrs.map((f,i)=>{const q=V.apcp&&V.apcp[i];if(!f||q==null||q<.01)return"";const zr=V.zr&&i>0&&V.zr[i]!=null&&V.zr[i-1]!=null?V.zr[i]-V.zr[i-1]:0;
      if(zr>=.01)return"ice";const sn=V.sn6&&V.sn6[i]!=null?V.sn6[i]/10:(V.t2m[i]<=32?q:0);return sn>=q*.6?"snow":sn>=q*.2?"mix":"rain"});
    const now=Date.now();
    idx.forEach(i=>{const f=hrs[i],kt=dk(ms(f)),kp=dk(ms(f)-3*3600e3);if(kt<first||ms(f)<=now)return;   // today counts only the hours still ahead
      const o=by[kt]||(by[kt]={k:kt,ms:ms(f),hi:-999,lo:999,c:[],q:0,s:0,z:0,ty:{}});
      const whole=dk(ms(f)-6*3600e3+1)===kt&&ms(f)-6*3600e3>=now;          // a 6 h max/min only counts when its whole window is in this day
      const t=V.t2m[i];if(t!=null){o.hi=Math.max(o.hi,whole&&V.tmax&&V.tmax[i]!=null?Math.max(V.tmax[i],t):t);o.lo=Math.min(o.lo,whole&&V.tmin&&V.tmin[i]!=null?Math.min(V.tmin[i],t):t)}
      if(V.tcc&&V.tcc[i]!=null)o.c.push(V.tcc[i]);
      const p=by[kp];if(p&&f>0&&V.apcp&&V.apcp[i]!=null){const g=i>0?(f-hrs[i-1])/6:1;p.q+=V.apcp[i]*g;if(V.sn6&&V.sn6[i]!=null)p.s+=V.sn6[i]*g;if(fall[i])p.ty[fall[i]]=(p.ty[fall[i]]||0)+V.apcp[i]}});
    Object.values(by).sort((a,b)=>a.k.localeCompare(b.k)).slice(0,7).forEach(o=>{if(o.hi>-999)days.push(o)});
    const blue=dark?"#7fb8ff":"#2d7fd3",sunc=dark?"#f2cf63":"#e0a400",grey=dark?"#8aa0b3":"#566879";
    const cards=h("div",{class:"gcards",tabindex:"0",role:"region","aria-label":"Daily forecast cards"},days.map((o,di)=>{const cl=o.c.length?o.c.reduce((a,b)=>a+b,0)/o.c.length:50,top=Object.entries(o.ty).sort((a,b)=>b[1]-a[1])[0];
      let ic="pcloud",kind="Partly cloudy",col=grey;
      if(o.q>=.02&&top){const k=top[0];[ic,kind,col]=k==="snow"?["snow",o.s>=1?`Snow, ${fmt(o.s,1)} in`:"Light snow",blue]:k==="ice"?["ice","Ice possible","#e0206e"]:k==="mix"?["snow","Rain and snow",blue]:["rain",o.q>=.25?"Rain":"Showers",blue]}
      else if(cl<30)[ic,kind,col]=["sun","Sunny",sunc];else if(cl>70)[ic,kind,col]=["cloud","Cloudy",grey];
      const lab=di===0&&o.k===first?"Today":new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short"}).format(new Date(o.ms));
      const chip=o.q>=.01?h("div",{class:"gchip",text:`${fmt(o.q,2)} in${o.s>=.1?" · "+fmt(o.s,1)+" in snow":""}`}):h("div",{class:"gdry",text:"Dry"});
      return h("div",{class:"gcard"},[h("div",{class:"gday",text:lab}),h("div",{class:"gdate",text:new Intl.DateTimeFormat("en-US",{timeZone:tz,month:"short",day:"numeric"}).format(new Date(o.ms))}),gico(ic,col),
        h("div",{class:"gkind",text:kind}),h("div",{class:"gtemp"},[h("b",{text:Math.round(o.hi)+"°"}),h("span",{text:" / "+Math.round(o.lo)+"°"})]),chip])}));
    // strips
    const keep=new Set(days.map(o=>o.k)),ii=idx.filter(i=>keep.has(dk(ms(hrs[i])))),n=ii.length,W=1000,L=78,R=14,cw=(W-L-R)/Math.max(n,1),dry=dark?"#1c2a38":"#e8eef4",ink=dark?"#e6eef5":"#0e1b2a",sep=dark?"#0b121a":"#ffffff";
    const svg=sv("svg",{viewBox:`0 0 ${W} 250`,class:"mchart gstrip",role:"img","aria-label":"Temperature, what's falling and running total through the week"});
    const X=k=>L+k*cw;
    svg.append(txt(L-10,24,"Temp","end",13,"currentColor"),txt(L-10,82,"Falling","end",13,"currentColor"),txt(L-10,150,"Total","end",13,"currentColor"));
    ii.forEach((i,k)=>{const t=V.t2m[i];svg.append(sv("rect",{x:X(k),y:0,width:cw+.6,height:36,fill:t==null?dry:ribCol(t)}));
      svg.append(sv("rect",{x:X(k),y:60,width:cw+.6,height:28,fill:{rain:"#3fae49",snow:"#3f7fd6",mix:"#8a46d6",ice:"#e0206e","":dry}[fall[i]]}))});
    // day separators, labels and highs on the temperature strip
    let last="";ii.forEach((i,k)=>{const d=dk(ms(hrs[i]));if(d!==last){if(k)svg.append(sv("line",{x1:X(k),x2:X(k),y1:0,y2:228,stroke:sep,"stroke-width":2}));last=d;
      const o=days.find(x=>x.k===d),span=ii.filter(j=>dk(ms(hrs[j]))===d).length,cx=X(k)+span*cw/2;
      if(o&&span>=2)svg.append(txt(cx,24,Math.round(o.hi)+"°","mid",15,"#0b121a"));
      svg.append(txt(cx,240,new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short"}).format(new Date(ms(hrs[i]))),"mid",12,"currentColor"))}});
    const cum=ii.map(i=>T.q[i]),base=cum.find(v=>v!=null)||0,cv=cum.map(v=>v==null?null:v-base),mx=Math.max(.25,...cv.filter(v=>v!=null)),Yc=v=>190-v/mx*70;
    svg.append(sv("line",{x1:L,x2:W-R,y1:190,y2:190,stroke:dry}));
    let d="",pen=false;cv.forEach((v,k)=>{if(v==null){pen=false;return}d+=(pen?"L":"M")+(X(k)+cw/2).toFixed(1)+","+Yc(v).toFixed(1)+" ";pen=true});
    svg.append(sv("path",{d,fill:"none",stroke:dark?"#5aa3ee":"#1d4fb8","stroke-width":2.6}));
    const tot=cv.filter(v=>v!=null).pop()||0,sn=T.sn?(T.sn[ii[ii.length-1]]||0)-(T.sn[ii[0]]||0):0;
    svg.append(txt(W-R,Yc(tot)-8,`${fmt(tot,2)} in this week${sn>=.5?` · ${fmt(sn,1)} in snow`:""}`,"end",13,dark?"#7fb8ff":"#1d4fb8"));
    hover(svg,ii.map((i,k)=>({x:X(k)+cw/2,t:`${when(ms(hrs[i]),tz)}: ${fmt(V.t2m[i],0)}°F, ${fall[i]?fall[i]+" "+fmt(V.apcp[i],2)+" in":"dry"}, total ${fmt(cv[k],2)} in`})),L,W-R,0,200);
    const leg=h("div",{class:"gleg"},[["rain","Rain"],["snow","Snow"],["mix","Mix"],["ice","Ice"]].map(([c,t])=>h("span",{},[h("i",{class:"gk-"+c}),t])).concat([h("span",{class:"gl2",text:"Temperature strip: purple cold → green mild → yellow warm"})]));
    return h("div",{class:"glance"},[cards,leg,svg,h("p",{class:"note"},["How sure is this? ",h("a",{href:`forecast.html#ap=${S.ap}`,text:"My Forecast shows each day's confidence from the ensembles →"})])])}
  async function detMulti(kind,a,D,ap){
    const tags=(S.m.mruns||[]).slice(0,4),cur=D.run.replace(/[-:T]/g,"").slice(0,10),runs=[{t:cur,D,ap}];
    // earlier runs' town files (~400 KB each) are fetched side by side, not one after another
    const got=await Promise.all(tags.filter(t=>t!==cur&&S.m.base).map(t=>fetch(`${S.m.base}/meteo/${S.m.id}/${t}/${a.st}.json`).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(R2=>R2.airports[S.ap]?{t,D:R2,ap:R2.airports[S.ap]}:null).catch(()=>null)));
    got.forEach(x=>{if(x)runs.push(x)});
    runs.sort((x,y)=>y.t.localeCompare(x.t));const tz=ap.tz;
    const pick=r=>{const T=totalsOf(r.ap.v,r.D.hours),V=r.ap.v;return{t2m:V.t2m,qpf6:V.apcp,qpf24:T.q24,qpft:T.q,snow24:T.sn24,snowt:T.sn}[kind.slice(4)]};
    const isT=kind==="dmr_t2m",isS=/snow/.test(kind),dec=isT?0:isS?1:2,col=v=>isT?tcol(v):bandCol(v,isS?CS_LV:CQ_LV,isS?CS_C:CQ_C);
    runs.forEach(r=>{r.ms0=Date.parse(r.D.run+"Z");r.vals=pick(r)});
    const real=runs.slice(),step=(["ifs","gdps"].includes(S.m.id)?12:6)*3600e3;
    for(let k=1;k<4;k++){const ms0=real[0].ms0-k*step;if(!real.some(r=>r.ms0===ms0))runs.push({ghost:true,ms0})}   // runs not saved yet: shown as empty rows, not left out
    runs.sort((x,y)=>y.ms0-x.ms0);
    const tLast=real[0].ms0+240*3600e3,tFirst=Math.min(...real.map(r=>r.ms0))+6*3600e3,times=[];for(let t=tFirst;t<=tLast;t+=6*3600e3)times.push(t);
    const dark=isDark(),C=edPal(dark);
    const W=1000,L=96,R=14,Tp=14,pw=W-L-R,cw=pw/times.length,rh=34,Ht=Tp+runs.length*rh+60,svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart edchart",role:"img"});svg.append(sv("rect",{x:0,y:0,width:W,height:Ht,fill:C.bg}));
    const gl=[];
    runs.forEach((r,ri)=>{const y=Tp+ri*rh,d=new Date(r.ms0);svg.append(txt(L-8,y+rh/2+4,`${String(d.getUTCHours()).padStart(2,"0")}z ${d.getUTCMonth()+1}/${d.getUTCDate()}`,"end",12,r.ghost?C.mute:C.ink));
      if(r.ghost){svg.append(sv("rect",{x:L+1,y:y+2,width:pw-2,height:rh-4,rx:6,fill:"none",stroke:C.mute,"stroke-opacity":.5,"stroke-dasharray":"4 4"}));gl.push(y);return}
      times.forEach((t,k)=>{const i=r.D.hours.indexOf((t-r.ms0)/3600e3),v=i<0||!r.vals?null:r.vals[i],c=v==null?null:col(v);
        svg.append(sv("rect",{x:L+k*cw+1,y:y+2,width:cw-2,height:rh-4,rx:3,fill:i<0?"none":c||C.grid}));
        if(v!=null&&(isT||v>=(isS?.1:.01))&&cw>=14)svg.append(txt(L+k*cw+cw/2,y+rh/2+3.5,isT?Math.round(v):v.toFixed(dec).replace(/^0\./,"."),"mid",Math.min(10,cw*.5),c?(darkCell(c)?"#fff":"#111"):C.ink))})});
    let lastD="";times.forEach((t,k)=>{const p=loc(t,tz,{weekday:"short",day:"numeric",month:"numeric",hour:"numeric",hour12:false}),dk=p.month+"/"+p.day;
      if(dk!==lastD){svg.append(sv("line",{x1:L+k*cw,x2:L+k*cw,y1:Tp,y2:Ht-30,stroke:C.mute,"stroke-opacity":.35}),txt(L+k*cw+3,Ht-36,p.weekday.toUpperCase(),"start",11,C.ink),txt(L+k*cw+3,Ht-22,dk,"start",10,C.mute));lastD=dk}
      if(k%2===0)svg.append(txt(L+k*cw+cw/2,Ht-6,(p.hour==="24"?"00":p.hour),"mid",9,C.mute))});
    gl.forEach(y=>svg.append(sv("rect",{x:L+pw/2-250,y:y+8,width:500,height:rh-16,rx:4,fill:C.bg}),txt(L+pw/2,y+rh/2+4,"Not saved. New runs are kept as they finish, up to the last four.","mid",12,C.mute)));
        hover(svg,times.map((t,k)=>({x:L+k*cw+cw/2,t:`${when(t,tz)}: `+real.map(r=>{const i=r.D.hours.indexOf((t-r.ms0)/3600e3),v=i<0||!r.vals?null:r.vals[i],d=new Date(r.ms0);return`${String(d.getUTCHours()).padStart(2,"0")}z ${d.getUTCMonth()+1}/${d.getUTCDate()} ${fmt(v,dec)}`}).join(" · ")})),L,W-R,Tp,Tp+runs.length*rh);
    const vals=real.flatMap(r=>(r.vals||[]).filter(v=>v!=null)),none=!isT&&vals.length&&vals.every(v=>v<(isS?.1:.01)),nodata=!vals.length;
    if(none||nodata){const yy=Tp+real.length*rh/2;svg.append(sv("rect",{x:L+pw/2-230,y:yy-15,width:460,height:30,rx:6,fill:C.bg,stroke:C.mute}),txt(L+pw/2,yy+5,nodata?`${S.m.name} doesn't give this total yet.`:`No ${isS?"snow":"precipitation"} at ${S.ap} in ${real.length>1?"any of these runs":"this run"}.`,"mid",13,C.ink))}
    const note=real.length<2?"Only the current run is saved so far. Earlier runs appear here as they are kept (up to the last four), so you can see how the forecast trends.":`Each row is one model run (newest on top), each column a valid time, so you can see how the forecast has trended over the last ${real.length} runs. Totals count from each run's own start.`;
    const lastOf=r=>{const v=(r.vals||[]).filter((x,i)=>x!=null&&r.D.hours[i]<=240);return v.length?v[v.length-1]:null};
    const avgOf=r=>{const v=(r.vals||[]).filter((x,i)=>x!=null&&r.ms0+r.D.hours[i]*3600e3>=real[0].ms0&&r.D.hours[i]<=120);return v.length?v.reduce((p,q)=>p+q,0)/v.length:null};
    const fr=d=>{const x=new Date(d);return`${String(x.getUTCHours()).padStart(2,"0")}z`};let head;
    if(real.length<2)head=`One saved ${S.m.name} run so far: the trend fills in as new runs arrive`;
    else if(isT){const a0=avgOf(real[0]),a1=avgOf(real[1]),dd=a0!=null&&a1!=null?a0-a1:0;head=Math.abs(dd)<1?`The ${fr(real[0].ms0)} run is close to the ${fr(real[1].ms0)} run on temperatures`:`The ${fr(real[0].ms0)} run is ${Math.abs(dd).toFixed(0)}° ${dd>0?"warmer":"colder"} than the ${fr(real[1].ms0)} run over the next 5 days`}
    else if(/qpft|snowt/.test(kind)){const a0=lastOf(real[0])||0,a1=lastOf(real[1])||0,u=isS?"″":" in";head=Math.abs(a0-a1)<(isS?.5:.1)?`Runs agree: about ${a0.toFixed(dec)}${u} in total`:`The newest run is ${a0>a1?"wetter":"drier"}${isS?" (snowier)":""}: ${a0.toFixed(dec)}${u} vs ${a1.toFixed(dec)}${u} in the run before`}
    else head=`How the last ${real.length} ${S.m.name} runs compare`;
    const kc=isT?tcol(40):isS?bandCol(4,CS_LV,CS_C):bandCol(.5,CQ_LV,CQ_C);
    return[edShell(head,`${ap.n} · each row is one model run, newest on top`,[[kc,isT?"Temperature":isS?"Snow":"Rain + melted snow"]],svg,dark),note]}

  // ---------------------------------------------------------------- ensembles
  const eData={};
  async function eload(m,tag,st,v){const k=[m.id,tag,st,v].join("/");if(!eData[k])eData[k]=fetch(eurl(m,tag,`${st}/${v}.json`)).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});return eData[k]}
  const tagMs=t=>Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10));
  const isCtl=m=>m==="0"||m==="c00"||m==="000";
  const QPF_LV=[.01,.05,.1,.25,.5,.75,1,1.5,2,3,4,6],QPF_C=["#e3f7d9","#b5e6a3","#7cce6a","#3fae49","#1c8a4a","#2a78d6","#1d4fb8","#5a3fc4","#8d3fc4","#c04fc0","#e06aa8","#f2a6c8"];
  const SNW_LV=SNOW_SCALE.lv,SNW_C=SNOW_SCALE.c;
  const colorFor=(v,lv,cs)=>{let c=null;lv.forEach((t,i)=>{if(v>=t)c=cs[i]});return c};
  const quant=(a,q)=>{const s=a.filter(x=>x!=null&&isFinite(x)).sort((x,y)=>x-y);if(!s.length)return null;const i=(s.length-1)*q,lo=Math.floor(i);return s[lo]+(s[Math.min(lo+1,s.length-1)]-s[lo])*(i-lo)};
  const avg=a=>{const s=a.filter(x=>x!=null&&isFinite(x));return s.length?s.reduce((x,y)=>x+y,0)/s.length:null};
  function derived(D,A,kind){ // kind: raw | cum | t24
    const sc=D.scale,hrs=D.hours;
    return A.map(row=>{const v=row.map(x=>x==null?null:x/sc);if(kind==="raw")return v;
      // running total; a missing hour (one the model didn't publish) is skipped instead of ending the total, and stays blank itself
      const last=v.reduce((a,x,j)=>x!=null?j:a,-1),cum=[];let c=0;hrs.forEach((f,j)=>{if(f>0&&v[j]!=null)c+=v[j];cum.push(j>last||(v[j]==null&&f>0)?null:c)});
      if(kind==="cum")return cum;
      const cc=[];let lastc=0;cum.forEach((x,j)=>{if(x!=null)lastc=x;cc.push(j>last?null:lastc)});
      return hrs.map((f,j)=>{const k=hrs.indexOf(f-24);return k<0||cum[j]==null||cc[k]==null?null:Math.max(0,cum[j]-cc[k])})})}
  async function drawEns(){
    const m=S.m,E=m.ensmeteo,a=find(S.ap);if(!a)return;
    const okv=c=>!E.vars||E.vars.includes(EVAR(c[0])),ch=EFLAT.find(c=>c[0]===S.ch&&okv(c))||EFLAT.find(okv)||EFLAT[0],tz=a.tz,v=EVAR(ch[0]);
    const W=1000,L=62,R=20,Tp=14,pw=W-L-R;
    let svg,note="Each line or row is one ensemble member at the nearest model grid point (not a station observation). Snow uses a 10:1 snow-to-liquid ratio.";const own=m.id==="cwxaiens"?" Our ensemble puts NOAA's GEFS (G), the Euro ensemble (E) and the Euro AI ensemble (A) together, with each model's usual temperature miss taken out. An experimental model, not an official forecast. Made from NOAA and ECMWF open data (CC BY 4.0), modified.":"";
    const fmtRun=ms=>{const r=new Date(ms);return`${String(r.getUTCHours()).padStart(2,"0")}z ${r.getUTCMonth()+1}/${r.getUTCDate()}`};
    const run=tagMs(E.tag);
    try{
      if(ch[0].startsWith("mr_"))({svg,note}=await multiRun(m,E,a,ch,tz,v));
      else{
        const D=await eload(m,E.tag,a.st,v),A=D.ap[S.ap];if(!A)throw new Error("no data for this airport");
        const hrs=D.hours,mem=D.members,ms=f=>run+f*3600e3,fmax=Math.max(...hrs),c=ch[0];
        const ex=async k=>{if(!(E.vars||[]).includes(k))return null;try{const X=await eload(m,E.tag,a.st,k);return X.ap[S.ap]?derived(X,X.ap[S.ap],"raw"):null}catch(e){return null}};
        const daily=async kind=>dailyExt(derived(D,A,"raw"),await ex(kind==="max"?"tmax":"tmin"),hrs,ms,tz,kind);
        if(c==="qplume"||c==="splume")svg=ensPlume(derived(D,A,"cum"),hrs,mem,ms,fmax,tz,{zero:true,unit:ch[2],plume:true,dec:c==="qplume"?2:1,name:ch[1],m});
        else if(c==="pl_t2m")svg=ensPlume(derived(D,A,"raw"),hrs,mem,ms,fmax,tz,{unit:"°F",f32:true,dec:0,name:"2 m temperature",m});
        else if(c==="ua_500850"){const T8=await ex("t850");svg=upperAir(derived(D,A,"raw"),T8,hrs,mem,ms,fmax,tz,m);note="Top: 500 mb height (dam), where the jet stream steers storms: higher heights mean warmer, calmer weather, lower heights a trough. Bottom: 850 mb temperature (about 5,000 ft up). Below 0°C there usually means snow if it's precipitating. Thin lines are members, the thick line is the mean.";}
        else if(c==="dhl"){const hi=await daily("max"),lo=await daily("min");svg=dayRange(hi,lo,tz,m);note="For each day: every member's high (top) and low (bottom). Boxes cover the middle 80% of members, the line is the median. Highs and lows come from the model's 6-hourly temperatures"+((E.vars||[]).includes("tmax")?" and its highest and lowest readings between them":"")+", so the real high can run a degree or two warmer.";}
        else if(c==="spread_tx"){const hi=await daily("max"),lo=await daily("min");svg=dayRange(hi,lo,tz,m,true);note="Each day's highs (red) and lows (blue) across all members: box 25th–75th percentile, light box 10th–90th, whiskers the lowest and highest member, line the median.";}
        else if(c.startsWith("mv_")){
          let g;
          if(c==="mv_tmax"||c==="mv_tmin")g=await daily(c==="mv_tmax"?"max":"min");
          else{const kind=/qpft|snowt/.test(c)?"cum":/24/.test(c)?"t24":"raw";const ser=derived(D,A,kind),js=hrs.map((f,j)=>j).filter(j=>(kind==="t24"?hrs[j]>=24:kind==="cum"?hrs[j]>0:true)&&ser.some(r=>r[j]!=null));
            g={cols:js.map(j=>({ms:ms(hrs[j]),f:hrs[j]})),vals:ser.map(r=>js.map(j=>r[j]))}}
          svg=memberGrid(g,mem,tz,c,ch,m);note="Each row is one ensemble member"+(mem.some(isCtl)?" (control first)":"")+", each column a time; the top row is the average of all members. The chart underneath shows the mean"+(mem.some(isCtl)?", the control":"")+" and the spread. Values are the nearest model grid point on land, not a station observation."+(/snow/.test(c)?" Snow uses a 10:1 ratio.":"");}
        else if(c.startsWith("spread")){note="Each box shows how the members spread out for the total through that day: dark box 25th–75th percentile, light box 10th–90th, whiskers the lowest and highest member, line the median, dot the mean.";svg=ensBoxes(derived(D,A,"cum"),hrs,ms,tz,ch[2],v==="snow"?1:2,ch[1],m);}
        else svg=memberGrid({cols:hrs.map(f=>({ms:ms(f),f})),vals:derived(D,A,"raw")},mem,tz,c,ch,m);
      }
    }catch(e){svg=null;note="No ensemble data for this airport yet ("+e.message+"). The next build should add it."}
    const g=gridPt(a,parseFloat(m.res)||.5);
    stage.replaceChildren(h("div",{class:"mhead"},[h("div",{},[h("b",{text:`${m.name} ${m.res}`})," Init "+fmtRun(run)+" • ",h("b",{text:`${ch[3]==="Member View & Mean"?"Member View & Mean – ":ch[3]==="Multi-run"?"Multi-run ":ch[3]==="Spread"?"Spread – ":""}${ch[1]} (${ch[2]})`})]),
      h("div",{},[h("b",{text:a.n})," • "+S.ap+` [${Math.abs(a.lat).toFixed(4)}°${a.lat>=0?"N":"S"}, ${Math.abs(a.lon).toFixed(4)}°W${a.el!=null?", "+a.el+"ft elev":""}]`]),
      h("div",{text:`Nearest ${m.res} grid point on land · ${E.n} members · times shown in ${tz.replace("_"," ")}`})]),
      ...(svg?[h("div",{class:"mwrap"},[svg,tip])]:[]),h("p",{class:"note",text:note+own}));
    S.pos={lat:a.lat,lon:a.lon};
  }
  // ---- Ensemble charts in the site's own editorial style (cream or dark panel, headline written from the numbers).
  const EMAP={"#111":"ink","#333":"mute","#555":"mute","#444":"mute","#7d8792":"mute","#8a94a0":"grid","#1f4fd8":"lo","#2a78d6":"lo","#1a9a55":"rain","#e0402a":"hi","#e0802a":"hi"};
  function paint(svg,C){svg.style.color=C.ink;svg.prepend(sv("rect",{x:-2000,y:-2000,width:9000,height:9000,fill:C.bg}));
    svg.querySelectorAll("*").forEach(e=>{["stroke","fill"].forEach(a=>{const v=e.getAttribute(a);if(v&&EMAP[v])e.setAttribute(a,C[EMAP[v]])})});return svg}
  const fmtN=(v,dec)=>v==null?"–":Math.abs(v)<1&&dec>0?v.toFixed(dec).replace(/^(-?)0\./,"$1."):v.toFixed(dec);
  function wrapEd(svg,head,sub,keys){const dark=isDark(),C=edPal(dark);paint(svg,C);return edShell(head,sub,keys.map(([k,t])=>[C[k]||k,t]),svg,dark)}
  function ensPlume(series,hrs,mem,ms,fmax,tz,o){
    const svg=spaghetti(series,hrs,mem,ms,fmax,tz,o),last=hrs.length-1,fin=series.map(r=>r[last]).filter(x=>x!=null);
    let head=o.name;
    if(o.plume&&fin.length){const s=fin.slice().sort((a,b)=>a-b),q=p=>s[Math.round(p*(s.length-1))];head=`${o.name.replace(/ \(10:1\)| Plume/g,"")}: most ${o.m.name} members end with ${fmtN(q(.1),o.dec)}–${fmtN(q(.9),o.dec)} ${o.unit}, average ${fmtN(avg(fin),o.dec)}`}
    else if(o.f32){const mn=hrs.map((f,j)=>avg(series.map(r=>r[j])));const lo=Math.min(...mn.filter(x=>x!=null)),hi=Math.max(...mn.filter(x=>x!=null));head=`Average of all ${o.m.name} members runs from ${Math.round(lo)}° to ${Math.round(hi)}°`}
    return wrapEd(svg,head,`${mem.length} members · one line each · thick line is the average`,[["ink","Mean"],...(mem.some(isCtl)?[["lo","Control"]]:[]),["mute","Members"]])}
  function ensBoxes(series,hrs,ms,tz,unit,dec,name,m){const svg=boxes(series,hrs,ms,tz,unit,dec),last=hrs.length-1,fin=series.map(r=>r[last]).filter(x=>x!=null).sort((a,b)=>a-b);
    const head=fin.length?`${name}: half of the ${m.name} members end between ${fmtN(quant(fin,.25),dec)} and ${fmtN(quant(fin,.75),dec)} ${unit}`:name;
    return wrapEd(svg,head,"Running total through the end of each day",[["lo","25th–75th"],["hi","Mean"]])}
  // Daily highs or lows per member, local days. t2m every 6 h, plus the model's own max/min readings where it has them.
  function dailyExt(T,X,hrs,ms,tz,kind){
    const dk=t=>new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(t)),days={};
    hrs.forEach((f,j)=>{const k=dk(ms(f));(days[k]=days[k]||{t:[],x:[]}).t.push(j);if(X){const k2=dk(ms(f)-90*60e3);(days[k2]=days[k2]||{t:[],x:[]}).x.push(j)}});
    const today=dk(Date.now()),keys=Object.keys(days).sort().filter(k=>days[k].t.length>=4&&k>=today).slice(0,16);
    const pick=kind==="max"?Math.max:Math.min;
    const vals=T.map((r,i)=>keys.map(k=>{const v=days[k].t.map(j=>r[j]).concat(X?days[k].x.map(j=>X[i]&&X[i][j]):[]).filter(x=>x!=null);return v.length>=3?pick(...v):null}));
    return{daily:true,cols:keys.map(k=>{const [y,mo,d]=k.split("-").map(Number);const t0=Date.UTC(y,mo-1,d,17);return{ms:t0,key:k}}),vals}}
  const GUST_LV=[10,20,30,40,50,60,75],GUST_C=["#fff3b0","#ffd166","#f9a03f","#ef6f3c","#d63d4a","#a8326e","#7a2a8c"];
  const CAPE_LV=[100,250,500,1000,1500,2000,3000,4000],CAPE_C=["#dff2d0","#a8dc8e","#f3e27a","#f5b54a","#ec7a3a","#d9433f","#b3266e","#7d1f8c"];
  const PW_LV=[.25,.5,.75,1,1.25,1.5,1.75,2,2.5],PW_C=["#d9c4a0","#c8d49a","#9fcf8a","#6fc08a","#45a98f","#3c8fb0","#3a6fc4","#5a4fc4","#8a3fb8"];
  function cellStyle(c,v){
    if(v==null)return null;
    if(/tmax|tmin|t2m/.test(c))return tcol(v);
    if(/t850/.test(c))return tcol(v*1.8+32);
    if(/z500/.test(c))return tcol((v-500)*1.35-5);
    if(/snow/.test(c))return bandCol(v,SNW_LV,SNW_C);
    if(/qpf/.test(c))return bandCol(v,QPF_LV,QPF_C);
    if(/tcc/.test(c)){const g=Math.round(248-v*1.55);return`rgb(${g},${g},${Math.min(255,g+8)})`}
    if(/gust|mv_wind/.test(c))return bandCol(v,GUST_LV,GUST_C);
    if(/cape/.test(c))return bandCol(v,CAPE_LV,CAPE_C);
    if(/pwat/.test(c))return bandCol(v,PW_LV,PW_C);
    return null}
  // Member View & Mean: members down the left, one column per time (or day), the average on top, a summary chart below.
  function memberGrid(g,mem,tz,c,ch,m){
    const dark=isDark(),C=edPal(dark),unit=ch[2],dec=/qpf|pwat/.test(c)?2:/snow/.test(c)?1:0,u=/°F/.test(unit)?"F":/snow/.test(c)?"sn":/qpf|pwat/.test(c)?"in":/mph/.test(unit)?"mph":null;
    const order=mem.map((x,i)=>i).sort((a,b)=>(isCtl(mem[b])?1:0)-(isCtl(mem[a])?1:0));
    const n=mem.length,cols=g.cols,nc=cols.length;if(!nc)throw new Error("empty");
    const mean=cols.map((x,k)=>avg(g.vals.map(r=>r[k]))),ci=mem.findIndex(isCtl);
    // fit the whole grid and its chart on one screen: rows shrink with the window (numbers hide when rows get too thin to read)
    const avail=Math.max(440,innerHeight-(document.documentElement.classList.contains("phone")?170:250)),SH=avail<700?110:150,HD=40,MG=8,SG=30,B=26;
    const rh=Math.max(11,Math.min(15,Math.floor((avail-HD-MG-SG-SH-B-15)/n))),cw=g.daily?58:(dec===2?34:30),MR=15,top=HD+MR+MG,gh=n*rh,Ht=top+gh+SG+SH+B,W=Math.max(nc*cw,600);
    // left column: row labels
    const LW=58,left=sv("svg",{viewBox:`0 0 ${LW} ${Ht}`,width:LW,height:Ht,class:"mgleft"});left.append(sv("rect",{x:0,y:0,width:LW,height:Ht,fill:C.bg}));
    const lt=(y,t,b,col)=>{const e=txt(LW-8,y,t,"end",11,col||C.ink);if(b)e.setAttribute("font-weight","700");left.append(e)};
    lt(top-MG-MR/2+4,"Mean",true);
    order.forEach((i,r)=>{if(rh<10&&!isCtl(mem[i])&&r%5)return;lt(top+r*rh+rh/2+(rh<10?3:4),isCtl(mem[i])?"Control":/^[GEA]\d+$/.test(mem[i])?mem[i]:String(+String(mem[i]).replace(/\D/g,"")||mem[i]),isCtl(mem[i]),isCtl(mem[i])?C.ink:C.mute)});
    const y0=top+gh+SG,mx=Math.max(...g.vals.flat().filter(x=>x!=null)),mn=Math.min(...g.vals.flat().filter(x=>x!=null));
    const zero=!/t2m|tmax|tmin|t850|z500/.test(c),sc=niceS(zero?0:mn,Math.max(mx,zero?(dec===2?.1:1):mn+1),4),Y=v=>y0+SH-(v-sc.lo)/(sc.hi-sc.lo)*SH;
    for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st)left.append(tk(txt(LW-8,Y(v)+4,+v.toFixed(2),"end",11,C.mute),u));
    // grid
    const svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,width:W,height:Ht,class:"mgrid"});svg.append(sv("rect",{x:0,y:0,width:W,height:Ht,fill:C.bg}));
    let lastDay="";cols.forEach((cc,k)=>{const x=k*cw,p=loc(cc.ms,tz,{weekday:"short",day:"numeric",month:"numeric",hour:"numeric",hour12:true});
      if(g.daily){svg.append(txt(x+cw/2,16,p.weekday,"mid",11,C.ink),txt(x+cw/2,31,`${p.month}/${p.day}`,"mid",10,C.mute))}
      else{const dkey=p.weekday+p.day;if(dkey!==lastDay){if(x-(svg._lx??-999)>70){svg.append(txt(x+2,16,`${p.weekday} ${p.month}/${p.day}`,"start",11,C.ink));svg._lx=x}if(k)svg.append(sv("line",{x1:x,x2:x,y1:4,y2:Ht-B,stroke:C.mute,"stroke-opacity":.5}));lastDay=dkey}
        svg.append(txt(x+cw/2,31,(p.hour+(p.dayPeriod||"").charAt(0)).toLowerCase(),"mid",9.5,C.mute))}});
    const cell=(x,y,v,bold,hh=rh)=>{const col=cellStyle(c,v);if(col)svg.append(sv("rect",{x:x+.5,y:y+.5,width:cw-1,height:hh-1,fill:col,rx:hh<10?1:1.5}));
      if(v!=null&&hh>=10&&(col||v!==0||!zero)){const t=txt(x+cw/2,y+hh-3.5,fmtN(v,dec),"mid",hh>13?10:9.5,col?(darkCell(col)?"#fff":"#1d1d1d"):C.mute);if(bold)t.setAttribute("font-weight","700");if(u&&u!=="in"&&u!=="sn")tk(t,u);svg.append(t)}};
    mean.forEach((v,k)=>cell(k*cw,top-MG-MR,v,true,MR));
    order.forEach((i,r)=>{g.vals[i].forEach((v,k)=>cell(k*cw,top+r*rh,v,false))});
    svg.append(sv("rect",{x:.5,y:top-MG-MR,width:nc*cw-1,height:MR,fill:"none",stroke:C.ink,"stroke-width":1.2}));
    // summary chart: spread band, min-max, control and mean
    const X=k=>k*cw+cw/2,st=cols.map((x,k)=>{const v=g.vals.map(r=>r[k]);return{mean:mean[k],p10:quant(v,.1),p90:quant(v,.9),lo:quant(v,0),hi:quant(v,1),ctl:ci>=0?g.vals[ci][k]:null}});
    for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st)svg.append(sv("line",{x1:0,x2:nc*cw,y1:Y(v),y2:Y(v),stroke:C.grid}));
    if(/t2m|tmax|tmin/.test(c)&&sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:0,x2:nc*cw,y1:Y(32),y2:Y(32),stroke:C.lo,"stroke-dasharray":"5 4"}));
    if(/t850/.test(c)&&sc.lo<0&&sc.hi>0)svg.append(sv("line",{x1:0,x2:nc*cw,y1:Y(0),y2:Y(0),stroke:C.lo,"stroke-dasharray":"5 4"}));
    const band=(a,b,op)=>{const ok=st.map((s,k)=>[k,s[a],s[b]]).filter(x=>x[1]!=null);if(ok.length)svg.append(sv("path",{d:"M"+ok.map(([k,lo])=>X(k)+","+Y(lo)).join(" L")+" L"+ok.slice().reverse().map(([k,,hi])=>X(k)+","+Y(hi)).join(" L")+"Z",fill:C.lo,"fill-opacity":op}))};
    band("lo","hi",.10);band("p10","p90",.20);
    const line=(key,col,w)=>{let d="",pen=false;st.forEach((s,k)=>{if(s[key]==null){pen=false;return}d+=(pen?"L":"M")+X(k)+","+Y(s[key]).toFixed(1)+" ";pen=true});svg.append(sv("path",{d,fill:"none",stroke:col,"stroke-width":w,"stroke-linejoin":"round"}))};
    if(ci>=0)line("ctl",C.lo,1.6);line("mean",C.ink,2.6);
    svg.append(txt(4,y0-10,`Mean (thick), ${ci>=0?"control (blue), ":""}middle 80% (shaded) and lowest–highest member (light)`,"start",11,C.mute));
    cols.forEach((cc,k)=>{if(g.daily||k%Math.max(1,Math.round(4/(cw/30)))===0){const p=loc(cc.ms,tz,{weekday:"short",day:"numeric"});svg.append(txt(k?X(k):2,Ht-10,g.daily?p.weekday:`${p.weekday} ${p.day}`,k?"mid":"start",10,C.mute))}});
    hover(svg,st.map((s,k)=>({x:X(k),t:`${g.daily?fmtDay(cols[k].ms,tz).reverse().join(" "):when(cols[k].ms,tz)}: mean ${fmtN(s.mean,dec)}, middle 80% ${fmtN(s.p10,dec)}–${fmtN(s.p90,dec)}, lowest ${fmtN(s.lo,dec)}, highest ${fmtN(s.hi,dec)}${s.ctl!=null?", control "+fmtN(s.ctl,dec):""} ${unit}`})),0,nc*cw,0,Ht-B,W,C.ink);
    // headline from the numbers
    let head=`${ch[1]} from every ${m.name} member`;const fin=mean.filter(x=>x!=null);
    if(/tmax|tmin/.test(c)&&fin.length){const k=c==="mv_tmax"?mean.indexOf(Math.max(...fin)):mean.indexOf(Math.min(...fin)),v=g.vals.map(r=>r[k]).filter(x=>x!=null);head=`${c==="mv_tmax"?"Warmest":"Coldest"} day: ${fmtDay(cols[k].ms,tz)[1]}, members ${Math.round(Math.min(...v))}° to ${Math.round(Math.max(...v))}°, average ${Math.round(mean[k])}°`}
    else if(/qpf|snow/.test(c)){const v=g.vals.map(r=>r[nc-1]).filter(x=>x!=null).sort((a,b)=>a-b),mxv=Math.max(0,...g.vals.flat().filter(x=>x!=null));
      if(mxv<(/snow/.test(c)?.1:.01))head=`No ${m.name} member shows ${/snow/.test(c)?"snow":"measurable precipitation"} through ${fmtDay(cols[nc-1].ms,tz).reverse().join(" ")}`;
      else if(/qpft|snowt/.test(c)&&v.length)head=`${/snow/.test(c)?"Total snow":"Total precipitation"}: half the members end between ${fmtN(quant(v,.25),dec)} and ${fmtN(quant(v,.75),dec)} ${unit}${quant(v,1)>quant(v,.75)?`, wettest ${fmtN(quant(v,1),dec)}`:""}`}
    else if(/gust|cape|mv_wind/.test(c)&&fin.length){const k=mean.indexOf(Math.max(...fin));head=`${/gust|mv_wind/.test(c)?"Windiest":"Most unstable"} around ${when(cols[k].ms,tz)}: average ${Math.round(mean[k])} ${unit}, top member ${Math.round(st[k].hi)} ${unit}`}
    const scroll=h("div",{class:"mgscroll"},[svg]);
    return edShell(head,`${n} members down the left · ${g.daily?"one column per day":"every 6 hours"} · scroll sideways for later days`,[[C.ink,"Mean"],[C.lo,ci>=0?"Control / spread":"Spread"]],h("div",{class:"mgwrap"},[left,scroll]),dark)}
  // Each day's highs and lows across members (dots + middle-80% box), or as box plots (spread view)
  function dayRange(hi,lo,tz,m,spread){
    const dark=isDark(),C=edPal(dark),n=hi.cols.length;if(!n)throw new Error("empty");
    const stat=(G,k)=>{const v=G.vals.map(r=>r[k]).filter(x=>x!=null).sort((a,b)=>a-b);return{v,q0:quant(v,0),q10:quant(v,.1),q25:quant(v,.25),q50:quant(v,.5),q75:quant(v,.75),q90:quant(v,.9),q1:quant(v,1)}};
    const H=hi.cols.map((x,k)=>stat(hi,k)),L_=lo.cols.map((x,k)=>stat(lo,k));
    const all=[...H,...L_].flatMap(s=>s.v);const sc=niceS(Math.min(...all)-2,Math.max(...all)+2,7);
    const W=1000,L=50,R=16,T=20,ph=380,B=50,Ht=T+ph+B,cw=(W-L-R)/n,Y=v=>T+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph;
    const svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart edchart",role:"img"});
    for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:C.grid}),tk(txt(L-8,Y(v)+4,String(v),"end",11,C.mute),"F"));
    if(sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(32),y2:Y(32),stroke:C.lo,"stroke-dasharray":"5 4"}));
    const draw=(s,x,col)=>{if(!s.v.length)return;const w=Math.min(26,cw*.42);
      if(spread){svg.append(sv("line",{x1:x,x2:x,y1:Y(s.q0),y2:Y(s.q1),stroke:col}),sv("rect",{x:x-w/2,y:Y(s.q90),width:w,height:Math.max(1,Y(s.q10)-Y(s.q90)),fill:col,"fill-opacity":.18,rx:3}),sv("rect",{x:x-w/2,y:Y(s.q75),width:w,height:Math.max(1,Y(s.q25)-Y(s.q75)),fill:col,"fill-opacity":.55,rx:3}))}
      else{svg.append(sv("rect",{x:x-w/2,y:Y(s.q90),width:w,height:Math.max(1,Y(s.q10)-Y(s.q90)),fill:col,"fill-opacity":.16,rx:4}));const bins={};s.v.forEach(v=>{const b=Math.round(Y(v)/4.5);const c2=bins[b]=(bins[b]||0)+1,off=((c2%2?1:-1)*Math.floor(c2/2))*4.4;if(Math.abs(off)<w*.6)svg.append(sv("circle",{cx:x+off,cy:Y(v),r:2.2,fill:col,"fill-opacity":.8}))})}
      svg.append(sv("line",{x1:x-w/2-3,x2:x+w/2+3,y1:Y(s.q50),y2:Y(s.q50),stroke:C.ink,"stroke-width":2.2}),tk(txt(x,col===C.hi?Y(s.q1)-7:Y(s.q0)+15,Math.round(s.q50)+"°","mid",11,col),"F"))};
    hi.cols.forEach((cc,k)=>{const x=L+cw*k+cw/2,[d,wd]=fmtDay(cc.ms,tz);if(k)svg.append(sv("line",{x1:L+cw*k,x2:L+cw*k,y1:T,y2:T+ph,stroke:C.grid}));
      draw(H[k],x,C.hi);draw(L_[k],x,C.lo);svg.append(txt(x,T+ph+20,wd.toUpperCase(),"mid",11,C.ink),txt(x,T+ph+36,d,"mid",10,C.mute))});
    hover(svg,hi.cols.map((cc,k)=>({x:L+cw*k+cw/2,t:`${fmtDay(cc.ms,tz).reverse().join(" ")}: high ${Math.round(H[k].q10)}–${Math.round(H[k].q90)}° (median ${Math.round(H[k].q50)}°), low ${Math.round(L_[k].q10)}–${Math.round(L_[k].q90)}° (median ${Math.round(L_[k].q50)}°) for the middle 80% of members`})),L,W-R,T,T+ph,1000,C.ink);
    const kH=H.reduce((b,s,k)=>s.q50>H[b].q50?k:b,0),kL=L_.reduce((b,s,k)=>s.q50<L_[b].q50?k:b,0);
    const head=`Warmest ${fmtDay(hi.cols[kH].ms,tz)[1]} (around ${Math.round(H[kH].q50)}°), coldest ${fmtDay(lo.cols[kL].ms,tz)[1]} (around ${Math.round(L_[kL].q50)}°)`;
    return edShell(head,`${m.name} · ${hi.vals.length} members · ${spread?"box plots":"one dot per member"}`,[[C.hi,"Highs"],[C.lo,"Lows"],[C.ink,"Median"]],svg,dark)}
  // 500 mb height over 850 mb temperature, members as thin lines
  function upperAir(Z,T8,hrs,mem,ms,fmax,tz,m){
    const dark=isDark(),C=edPal(dark),W=1000,L=62,R=20,P=200,G=46,T=14,B=40,Ht=T+P+G+P+B,X=f=>L+f/fmax*(W-L-R);
    const svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart edchart",role:"img"});
    const panel=(ser,y0,col,label,u,mark)=>{const all=ser.flat().filter(x=>x!=null);if(!all.length){svg.append(txt(W/2,y0+P/2,"Not available for this model","mid",13,C.mute));return}
      const sc=niceS(Math.min(...all),Math.max(...all),5),Y=v=>y0+P-(v-sc.lo)/(sc.hi-sc.lo)*P;
      for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:C.grid}),txt(L-8,Y(v)+4,String(+v.toFixed(1)),"end",11,C.mute));
      if(mark!=null&&sc.lo<mark&&sc.hi>mark)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(mark),y2:Y(mark),stroke:C.lo,"stroke-dasharray":"5 4"}));
      const path=(r,a)=>{let d="",pen=false;r.forEach((v,j)=>{if(v==null){pen=false;return}d+=(pen?"L":"M")+X(hrs[j]).toFixed(1)+","+Y(v).toFixed(1)+" ";pen=true});svg.append(sv("path",{d,fill:"none",...a}))};
      ser.forEach(r=>path(r,{stroke:col,"stroke-width":.8,"stroke-opacity":.35}));path(hrs.map((f,j)=>avg(ser.map(r=>r[j]))),{stroke:C.ink,"stroke-width":2.6});
      svg.append(txt(L+6,y0+14,label,"start",12,C.ink),sv("rect",{x:L,y:y0,width:W-L-R,height:P,fill:"none",stroke:C.grid}))};
    panel(Z,T,C.msl,"500 mb height (dam)",null,null);panel(T8||[],T+P+G,C.hi,"850 mb temperature (°C)",null,0);
    days(svg,hrs,ms,tz,fmax,X,T,T+P+G+P,Ht,fmtDay,loc);
    const zm=hrs.map((f,j)=>avg(Z.map(r=>r[j]))).filter(x=>x!=null),dz=zm.length?zm[zm.length-1]-zm[0]:0;
    const head=`500 mb heights ${Math.abs(dz)<3?"hold steady":dz>0?"rise":"fall"} over the ${m.name} run${T8?"":" (no 850 mb temperatures from this model)"}`;
    return edShell(head,`${mem.length} members · thin lines are members, thick line the average`,[[C.msl,"500 mb height"],[C.hi,"850 mb temp"],[C.ink,"Mean"]],svg,dark)}
  function frame(Ht,ph){const svg=sv("svg",{viewBox:`0 0 1000 ${Ht}`,class:"mchart",role:"img"});return svg}
  function spaghetti(series,hrs,mem,ms,fmax,tz,o){
    const W=1000,Ht=540,L=62,R=20,Tp=14,B=54,pw=W-L-R,ph=Ht-Tp-B,X=f=>L+f/fmax*pw,svg=frame(Ht);
    const allv=series.flat().filter(x=>x!=null);if(!allv.length)throw new Error("empty");
    let lo=o.zero?0:Math.min(...allv),hi=o.max!=null?o.max:Math.max(...allv,o.zero?(o.unit==="in"?.1:1):-1e9);
    const sc=niceS(lo,hi+(hi-lo)*.04),Y=v=>Tp+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph;
    grid(svg,sc,Y,L,W-R,unitOf(o.unit,o.plume&&o.dec===1?"snow":""));days(svg,hrs,ms,tz,fmax,X,Tp,Tp+ph,Ht,fmtDay,loc);
    if(o.f32&&sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(32),y2:Y(32),stroke:"#2a78d6","stroke-dasharray":"5 4"}),txt(L+4,Y(32)-4,"32°F","start",11,"#2a78d6"));
    const path=(vals,attrs)=>{let d="",pen=false;vals.forEach((v,j)=>{if(v==null){pen=false;return}d+=(pen?"L":"M")+X(hrs[j]).toFixed(1)+","+Y(v).toFixed(1)+" ";pen=true});return sv("path",{d,fill:"none",...attrs})};
    const mean=hrs.map((f,j)=>avg(series.map(r=>r[j]))),p10=hrs.map((f,j)=>quant(series.map(r=>r[j]),.1)),p90=hrs.map((f,j)=>quant(series.map(r=>r[j]),.9));
    const band=hrs.map((f,j)=>[f,p10[j],p90[j]]).filter(x=>x[1]!=null);
    if(band.length)svg.append(sv("path",{d:"M"+band.map(([f,a])=>X(f)+","+Y(a)).join(" L")+" L"+band.slice().reverse().map(([f,,b])=>X(f)+","+Y(b)).join(" L")+"Z",fill:"#2a78d6",opacity:.12}));
    const pal=i=>`hsl(${(i*137.5)%360} 55% ${o.plume?45:55}%)`;
    series.forEach((r,i)=>{if(!isCtl(mem[i]))svg.append(path(r,{stroke:o.plume?pal(i):"#7d8792","stroke-width":o.plume?1.1:.9,opacity:o.plume?.75:.55}))});
    const ci=mem.findIndex(isCtl);if(ci>=0)svg.append(path(series[ci],{stroke:"#1f4fd8","stroke-width":2}));
    svg.append(path(mean,{stroke:"#111","stroke-width":3}));
    const lg=[["#111","Ensemble mean",3],["#1f4fd8","Control",2],[o.plume?"#c0507a":"#7d8792","Members",1],["#2a78d6","10th–90th percentile",8]].filter(x=>x[1]!=="Control"||ci>=0);
    lg.forEach(([c,n,w],i)=>svg.append(sv("rect",{x:L+10+i*170,y:Tp+6,width:16,height:Math.min(w,8),fill:c,opacity:w===8?.3:1}),txt(L+32+i*170,Tp+14,n,"start",12)));
    if(o.plume){const last=hrs.length-1,fin=series.map(r=>r[last]).filter(x=>x!=null);if(fin.length)svg.append(txt(W-R-6,Tp+34,`At hour ${hrs[last]}: mean ${avg(fin).toFixed(o.dec)}, range ${Math.min(...fin).toFixed(o.dec)}–${Math.max(...fin).toFixed(o.dec)} ${o.unit}`,"end",13,"#111"))}
    svg.append(sv("rect",{x:L,y:Tp,width:pw,height:ph,fill:"none",stroke:"#111"}));
    hover(svg,hrs.map((f,j)=>({x:X(f),t:`${when(ms(f),tz)} (F${f}): mean ${mean[j]==null?"–":mean[j].toFixed(o.dec)}, 10–90%: ${p10[j]==null?"–":p10[j].toFixed(o.dec)}–${p90[j]==null?"–":p90[j].toFixed(o.dec)}${ci>=0&&series[ci][j]!=null?", control "+series[ci][j].toFixed(o.dec):""} ${o.unit}`})),L,W-R,Tp,Tp+ph);
    return svg}
  // Member View & Mean for rain and snow: one column per day, one dot per member (not a member-by-time grid),
  // with the middle 80% as a soft bar, the median as a line, and the chance of a meaningful amount on top.
  function matrix(series,hrs,mem,ms,tz,snow,is24){
    const cols=hrs.map((f,j)=>j).filter(j=>series.some(r=>r[j]!=null)&&(is24?hrs[j]>=24:hrs[j]>0));
    const n=mem.length,rh=Math.max(7,Math.min(12,Math.floor(440/n))),W=1000,L=62,R=20,Tp=14,top=rh*n,gap=40,bot=200,Ht=Tp+top+gap+bot+54,pw=W-L-R,cw=pw/cols.length,svg=frame(Ht);
    const lv=snow?SNW_LV:QPF_LV,cs=snow?SNW_C:QPF_C,dec=snow?1:2;
    svg.append(sv("rect",{x:L,y:Tp,width:pw,height:top,fill:"#fff",stroke:"#111"}));
    mem.forEach((mm,i)=>{const y=Tp+i*rh;if(i%Math.ceil(12/rh*1.2)===0||isCtl(mm))svg.append(txt(L-6,y+rh-1,isCtl(mm)?"ctl":mm.replace(/^p|^0+(?=\d)/,""),"end",Math.min(10,rh),"#444"));
      cols.forEach((j,k)=>{const v=series[i][j];if(v==null)return;const c=colorFor(v,lv,cs);if(!c)return;const x=L+k*cw;
        svg.append(sv("rect",{x:x+.3,y:y+.3,width:cw-.6,height:rh-.6,fill:c}));if(cw>=20&&rh>=9)svg.append(txt(x+cw/2,y+rh-2,v.toFixed(v>=10?0:1),"mid",Math.min(8,rh-1),darkCell(c)?"#fff":"#111"))})});
    // summary panel: mean, control, min-max whiskers
    const y0=Tp+top+gap,stats=cols.map(j=>{const c=series.map(r=>r[j]);return{j,mean:avg(c),min:quant(c,0),max:quant(c,1),ctl:mem.findIndex(isCtl)>=0?c[mem.findIndex(isCtl)]:null}});
    const hi=Math.max(...stats.map(s=>s.max||0),snow?1:.1),sc=niceS(0,hi*1.05,5),Y=v=>y0+bot-(v-sc.lo)/(sc.hi-sc.lo)*bot,X=k=>L+k*cw+cw/2;
    grid(svg,sc,Y,L,W-R,snow?"sn":"in");svg.append(sv("rect",{x:L,y:y0,width:pw,height:bot,fill:"none",stroke:"#111"}));
    stats.forEach((s,k)=>{if(s.min!=null)svg.append(sv("line",{x1:X(k),x2:X(k),y1:Y(s.min),y2:Y(s.max),stroke:"#333","stroke-width":1}),sv("line",{x1:X(k)-2,x2:X(k)+2,y1:Y(s.max),y2:Y(s.max),stroke:"#333"}))});
    const line=(key,c,w)=>{let d="",pen=false;stats.forEach((s,k)=>{if(s[key]==null){pen=false;return}d+=(pen?"L":"M")+X(k)+","+Y(s[key])+" ";pen=true});svg.append(sv("path",{d,fill:"none",stroke:c,"stroke-width":w}));stats.forEach((s,k)=>{if(s[key]!=null)svg.append(sv("circle",{cx:X(k),cy:Y(s[key]),r:w,fill:c}))})};
    line("ctl","#1f4fd8",1.6);line("mean","#1a9a55",2);
    [["#1f4fd8","Control"],["#1a9a55","Mean"],["#333","Min–max"]].filter(x=>x[1]!=="Control"||mem.some(isCtl)).forEach(([c,nm],i)=>svg.append(sv("rect",{x:L+10+i*110,y:y0+8,width:14,height:4,fill:c}),txt(L+28+i*110,y0+14,nm,"start",12)));
    // time labels under both panels
    let lastDay="";cols.forEach((j,k)=>{const p=loc(ms(hrs[j]),tz,{weekday:"short",day:"numeric",hour:"numeric",hour12:false});if(k%Math.max(1,Math.round(24/(hrs[1]-hrs[0])/ (cw<14?1:2)))===0){svg.append(txt(X(k),Ht-30,`${p.day}-${p.hour}`,"mid",10));if(p.weekday!==lastDay){svg.append(txt(X(k),Ht-14,p.weekday,"mid",11));lastDay=p.weekday}}});
    // colour key
    lv.forEach((t,i)=>{const x=W-R-(lv.length-i)*28;svg.append(sv("rect",{x,y:y0-30,width:28,height:10,fill:cs[i]}),txt(x+14,y0-34,String(t),"mid",9))});
    hover(svg,stats.map((s,k)=>({x:X(k),t:`${when(ms(hrs[s.j]),tz)} (F${hrs[s.j]}): ${is24?"24 h":"total"} mean ${s.mean==null?"–":s.mean.toFixed(dec)}, min ${s.min==null?"–":s.min.toFixed(dec)}, max ${s.max==null?"–":s.max.toFixed(dec)}${s.ctl!=null?", control "+s.ctl.toFixed(dec):""} in`})),L,W-R,Tp,y0+bot);
    return svg}
  function boxes(series,hrs,ms,tz,unit,dec){
    const W=1000,Ht=520,L=62,R=20,Tp=14,B=54,pw=W-L-R,ph=Ht-Tp-B,svg=frame(Ht);
    const js=hrs.map((f,j)=>j).filter(j=>hrs[j]>0&&hrs[j]%24===0);
    const st=js.map(j=>{const c=series.map(r=>r[j]);return{j,q0:quant(c,0),q10:quant(c,.1),q25:quant(c,.25),q50:quant(c,.5),q75:quant(c,.75),q90:quant(c,.9),q1:quant(c,1),m:avg(c)}}).filter(s=>s.q0!=null);
    if(!st.length)throw new Error("empty");
    const sc=niceS(0,Math.max(...st.map(s=>s.q1),dec===2?.1:1)*1.05),Y=v=>Tp+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph,bw=pw/st.length,X=k=>L+k*bw+bw/2;
    grid(svg,sc,Y,L,W-R,unitOf(unit,dec===1?"snow":""));
    st.forEach((s,k)=>{const x=X(k),w=Math.min(26,bw*.55);
      svg.append(sv("line",{x1:x,x2:x,y1:Y(s.q0),y2:Y(s.q1),stroke:"#555"}),sv("line",{x1:x-w/3,x2:x+w/3,y1:Y(s.q1),y2:Y(s.q1),stroke:"#555"}),sv("line",{x1:x-w/3,x2:x+w/3,y1:Y(s.q0),y2:Y(s.q0),stroke:"#555"}),
        sv("rect",{x:x-w/2,y:Y(s.q90),width:w,height:Math.max(1,Y(s.q10)-Y(s.q90)),fill:"#9cc3f5",stroke:"#2a5bb8"}),sv("rect",{x:x-w/2,y:Y(s.q75),width:w,height:Math.max(1,Y(s.q25)-Y(s.q75)),fill:"#2a78d6",stroke:"#1d4fb8"}),
        sv("line",{x1:x-w/2,x2:x+w/2,y1:Y(s.q50),y2:Y(s.q50),stroke:"#fff","stroke-width":2}),sv("circle",{cx:x,cy:Y(s.m),r:3.2,fill:"#e0402a"}));
      const p=loc(ms(hrs[s.j]),tz,{weekday:"short",month:"numeric",day:"numeric"});if(st.length<=20||k%2===0)svg.append(txt(x,Ht-30,`${p.month}/${p.day}`,"mid",11),txt(x,Ht-14,p.weekday,"mid",11))});
    [["#2a78d6","25th–75th"],["#9cc3f5","10th–90th"],["#555","Min–max"],["#e0402a","Mean"],["#fff","Median (white line)"]].slice(0,4).forEach(([c,n],i)=>svg.append(sv("rect",{x:L+10+i*120,y:Tp+6,width:14,height:8,fill:c}),txt(L+28+i*120,Tp+14,n,"start",12)));
    svg.append(sv("rect",{x:L,y:Tp,width:pw,height:ph,fill:"none",stroke:"#111"}));
    hover(svg,st.map((s,k)=>({x:X(k),t:`Total through ${when(ms(hrs[s.j]),tz)} (F${hrs[s.j]}): median ${s.q50.toFixed(dec)}, mean ${s.m.toFixed(dec)}, 25–75% ${s.q25.toFixed(dec)}–${s.q75.toFixed(dec)}, range ${s.q0.toFixed(dec)}–${s.q1.toFixed(dec)} ${unit}`})),L,W-R,Tp,Tp+ph);
    return svg}
  async function multiRun(m,E,a,ch,tz,v){
    const tags=(E.runs||[E.tag]).slice(0,4),runs=[];
    for(const t of tags){try{const D=await eload(m,t,a.st,"mean"),P=D.ap[S.ap];if(P&&P[v])runs.push({t,ms0:tagMs(t),hrs:D.hours,v:P[v]})}catch(e){}}
    if(!runs.length)throw new Error("no runs");
    const kind=/24/.test(ch[0])?"t24":/qpft|snowt/.test(ch[0])?"cum":"raw";
    runs.forEach(r=>{const D={scale:1,hours:r.hrs};r.s=derived(D,[r.v],kind)[0]});
    if(/tmax|tmin/.test(ch[0]))runs.forEach(r=>{const d=dailyExt([r.s],null,r.hrs,f=>r.ms0+f*3600e3,tz,ch[0]==="mr_tmax"?"max":"min");r.hrs=d.cols.map(c=>(c.ms-r.ms0)/3600e3);r.s=d.vals[0]});
    const W=1000,Ht=520,L=62,R=20,Tp=14,B=54,pw=W-L-R,ph=Ht-Tp-B,svg=frame(Ht);
    const t0=runs[0].ms0,t1=Math.max(...runs.map(r=>r.ms0+Math.max(...r.hrs)*3600e3)),X=ms=>L+(ms-t0)/(t1-t0)*pw;
    const allv=runs.flatMap(r=>r.s.filter((x,j)=>x!=null&&r.ms0+r.hrs[j]*3600e3>=t0));
    const zero=v!=="t2m",sc=niceS(zero?0:Math.min(...allv),Math.max(...allv,zero?(v==="snow"?1:.1):-1e9)*1.04),Y=x=>Tp+ph-(x-sc.lo)/(sc.hi-sc.lo)*ph;
    grid(svg,sc,Y,L,W-R,v==="t2m"?"F":v==="snow"?"sn":"in");const fmax=(t1-t0)/3600e3;days(svg,[0],f=>t0+f*3600e3,tz,fmax,f=>L+f/fmax*pw,Tp,Tp+ph,Ht,fmtDay,loc);
    const cols=["#111","#1f4fd8","#e0802a","#9a7fc0"],wid=[3,2,1.8,1.6];
    runs.slice().reverse().forEach((r,ri)=>{const i=runs.length-1-ri;let d="",pen=false;r.s.forEach((x,j)=>{const t=r.ms0+r.hrs[j]*3600e3;if(x==null||t<t0){pen=false;return}d+=(pen?"L":"M")+X(t).toFixed(1)+","+Y(x).toFixed(1)+" ";pen=true});svg.append(sv("path",{d,fill:"none",stroke:cols[i],"stroke-width":wid[i]}))});
    runs.forEach((r,i)=>{const d=new Date(r.ms0);svg.append(sv("rect",{x:L+10+i*130,y:Tp+8,width:16,height:4,fill:cols[i]}),txt(L+32+i*130,Tp+14,`${String(d.getUTCHours()).padStart(2,"0")}z ${d.getUTCMonth()+1}/${d.getUTCDate()}${i===0?" (latest)":""}`,"start",12))});
    svg.append(sv("rect",{x:L,y:Tp,width:pw,height:ph,fill:"none",stroke:"#111"}));
    const dec=v==="t2m"?0:v==="snow"?1:2,r0=runs[0];
    hover(svg,r0.hrs.map((f,j)=>{const t=r0.ms0+f*3600e3;return{x:X(t),t:`${when(t,tz)}: `+runs.map(r=>{const k=r.hrs.indexOf((t-r.ms0)/3600e3);const x=k<0?null:r.s[k];const d=new Date(r.ms0);return`${String(d.getUTCHours()).padStart(2,"0")}z ${d.getUTCMonth()+1}/${d.getUTCDate()} ${x==null?"–":x.toFixed(dec)}`}).join(" · ")}}),L,W-R,Tp,Tp+ph);
    const fmtR=t=>{const d=new Date(t);return`${String(d.getUTCHours()).padStart(2,"0")}z`};
    return{svg:wrapEd(svg,`${ch[1]}: the last ${runs.length} ${m.name} runs, newest in bold`,`Average of all members from each run (${runs.map(r=>fmtR(r.ms0)).join(", ")})`,[["ink","Latest"],["lo","Previous"],["hi","2 runs ago"]]),
      note:`Ensemble mean from each of the last ${runs.length} runs, so you can see how the forecast is trending. Totals count from each run's own start time.${/tmax|tmin/.test(ch[0])?" Daily highs and lows here come from each run's average temperature every 6 hours.":""}`}}
  const niceS=(lo,hi,n=7)=>{const span=hi-lo||1,st0=span/n,mag=Math.pow(10,Math.floor(Math.log10(st0))),st=[1,2,2.5,5,10].map(m=>m*mag).find(s=>s>=st0);return{lo:Math.floor(lo/st)*st,hi:Math.ceil(hi/st)*st,st}};
  const when=(ms,tz)=>{const p=loc(ms,tz,{weekday:"short",month:"numeric",day:"numeric",hour:"numeric",hour12:false});return`${p.weekday} ${p.month}/${p.day} ${p.hour}:00`};
  function gridPt(ap,res){const la=Math.round(ap.lat/res)*res,lo0=Math.round(((ap.lon%360+360)%360)/res)*res,lo=lo0>180?lo0-360:lo0,rad=Math.PI/180,dl=(lo-ap.lon)*rad,p1=ap.lat*rad,p2=la*rad;
    const a=Math.sin((p2-p1)/2)**2+Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)**2,d=2*3958.8*Math.asin(Math.sqrt(a)),y=Math.sin(dl)*Math.cos(p2),x=Math.cos(p1)*Math.sin(p2)-Math.sin(p1)*Math.cos(p2)*Math.cos(dl);return{la,lo,d,b:(Math.atan2(y,x)/rad+360)%360}}
  function txt(x,y,s,anchor="start",size=12,fill="currentColor"){const t=sv("text",{x,y,"text-anchor":anchor==="mid"?"middle":anchor,"font-size":size,fill});t.textContent=s;return t}
  function grid(svg,sc,Y,x0,x1,u){for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st){const y=Y(v);svg.append(sv("line",{x1:x0,x2:x1,y1:y,y2:y,stroke:"#8a94a0","stroke-opacity":.45,"stroke-dasharray":"4 4"}),tk(txt(x0-8,y+4,+v.toFixed(2),"end",12),u))}}
  // unit of an axis, so the °F/°C switch can convert its numbers: from a panel title or a unit label
  function unitOf(t,key){t=String(t||"");if(/°F/.test(t))return"F";if(/mph/i.test(t))return"mph";if(/\((?:in|IN)\b|^in$|″/.test(t))return/snow|sn|kuch/i.test(t+" "+(key||""))?"sn":"in";return null}
  function tk(el,u){if(u)el.setAttribute("data-u",u);return el}
  function days(svg,hrs,ms,tz,lim,X,y0,y1,Ht,fmtDay,loc){let prev=null;for(let f=0;f<=lim;f++){const p=loc(ms(f),tz,{hour:"numeric",hour12:false,day:"numeric"});if(p.hour==="24"||p.hour==="00"){if(f>0)svg.append(sv("line",{x1:X(f),x2:X(f),y1:y0,y2:y1,stroke:"#8a94a0","stroke-opacity":.35}))
        const [d,wd]=fmtDay(ms(f)+3600e3,tz);if(f+12<lim)svg.append(txt(X(Math.min(f+12,lim)),Ht-30,d,"mid",11),txt(X(Math.min(f+12,lim)),Ht-14,wd,"mid",11))}}}
  function hover(svg,pts,x0,x1,y0,y1,vbW=1000,lc="#111"){const ln=sv("line",{y1:y0,y2:y1,stroke:lc,"stroke-width":1,visibility:"hidden"}),ov=sv("rect",{x:x0,y:y0,width:x1-x0,height:y1-y0,fill:"transparent"});svg.append(ln,ov);
    ov.addEventListener("pointermove",e=>{const r=svg.getBoundingClientRect(),sx=(e.clientX-r.left)/r.width*vbW;let b=pts[0];pts.forEach(p=>{if(Math.abs(p.x-sx)<Math.abs(b.x-sx))b=p});ln.setAttribute("x1",b.x);ln.setAttribute("x2",b.x);ln.setAttribute("visibility","visible");tip.textContent=b.t;tip.style.display="block"});
    ov.addEventListener("pointerleave",()=>{ln.setAttribute("visibility","hidden");tip.style.display="none"})}
  function sides(){
    const easy=typeof isSimple==="function"&&isSimple(),ev=isEns(S.m)&&S.m.ensmeteo.vars,keep=c=>(!ev||!EFLAT.some(x=>x[0]===c[0])||ev.includes(EVAR(c[0])))&&(!easy||S.m.sr||SIMPLE_CHARTS.includes(c[0])||c[0]===S.ch);
    // each group is a drop-down like the Models page; the one holding the chart on screen starts open
    const gop=S.gopen||(S.gopen={});
    const plist=G=>G.flatMap(([g,cs])=>{const k=cs.filter(keep);if(!k.length)return[];const op=gop[g]!==undefined?gop[g]:k.some(c=>c[0]===S.ch);
      return[h("div",{class:"grp"},[h("button",{class:"gh sec","aria-expanded":op?"true":"false",onclick(){gop[g]=!op;sides()}},[h("span",{text:g}),h("span",{class:"scount",text:String(k.length)}),h("span",{class:"chev",text:op?"▾":"▸"})]),
        ...(op?k.map(c=>h("button",{class:"pi",text:c[1],"aria-current":c[0]===S.ch?"true":false,onclick(){S.ch=c[0];go()}})):[])])]});
    const more=easy?h("p",{class:"simple-more"},["Simple view shows the most-used charts. ",h("button",{class:"linkb",text:"Show all charts (Expert view)",onclick(){setMode("expert")}})]):null;
    if(isEns(S.m))left.replaceChildren(h("h3",{text:"Parameter Selection"}),h("h4",{text:S.m.name+" · "+(S.m.ensmeteo.n||"")+" members"}),runBox(),...plist(ECH),...(more?[more]:[]));
    else if(S.m.sr)left.replaceChildren(h("h3",{text:"Parameter Selection"}),h("h4",{text:S.m.name+" · Short-range"}),...(S.m.cmp||S.m.id==="nbm"?[]:[runBox()]),...plist(SRC));
    else left.replaceChildren(h("h3",{text:"Parameter Selection"}),h("h4",{text:S.m.name+" · Global"}),runBox(),...plist(CGROUPS),...(more?[more]:[]));
    const q=h("input",{type:"search",placeholder:"Find an airport or state",value:S.q,"aria-label":"Find an airport",oninput(){S.q=q.value;list()}}),box=h("div",{class:"rlist"});
    function list(){const qq=S.q.trim().toLowerCase();box.replaceChildren(...idx.map(s=>{
        const aps=s.airports.filter(a=>!qq||s.name.toLowerCase().includes(qq)||a.n.toLowerCase().includes(qq)||a.id.toLowerCase().includes(qq));if(!aps.length)return null;const op=qq?true:!!S.open[s.st];
        return h("div",{class:"grp"},[h("button",{class:"gh",text:(op?"▾ ":"▸ ")+s.name,onclick(){S.open[s.st]=!op;list()}}),...(op?aps.map(a=>h("button",{class:"pi",text:a.n,title:a.id,"aria-current":a.id===S.ap?"true":false,onclick(){S.ap=a.id;S.open[s.st]=true;try{localStorage.setItem("meteoAirport",a.id)}catch(e){}go()}})):[])])}))}
    right.replaceChildren(h("h3",{text:"Airport Selection"}),q);list();right.append(box);
    if(nlSync)nlSync();
  }
  async function prep(){
    if(isEns(S.m)){const X=await ensIndex(S.m);idx=X.states;all=ixOf(idx);
      if(!all.some(a=>a.id===S.ap)&&all.length){const p=S.pos;let best=all.find(a=>a.id==="KLFI")||all[0];
        if(p){let bd=1e9;all.forEach(a=>{const d=(a.lat-p.lat)**2+((a.lon-p.lon)*Math.cos(p.lat*Math.PI/180))**2;if(d<bd){bd=d;best=a}})}
        S.ap=best.id}
      if(!EFLAT.some(c=>c[0]===S.ch))S.ch="qplume"}
    else{idx=detIdx;all=detAll;if(!all.some(a=>a.id===S.ap))S.ap=(all.find(a=>a.id==="KLFI")||all[0]).id;if(S.m.sr){if(!SRF.some(c=>c[0]===S.ch))S.ch="sr_all"}else if(!CHARTS.some(c=>c[0]===S.ch))S.ch="glance"}
    const a=find(S.ap);if(a)S.open[a.st]=true}
  async function go(){S.m=viewOf(S.base,S.run);
    const fail=()=>stage.replaceChildren(h("p",{class:"note",text:"Couldn't load the meteogram data right now. The map server may be busy or updating; try again in a minute."}));
    try{try{await prep()}catch(e){if(S.run){S.run=null;S.auto=false;S.m=S.base;await prep()}else throw e}}catch(e){console.warn("meteograms:",e);fail();return}history.replaceState(null,"","#"+[S.m.id,S.ap,S.ch].join("/"));sides();
    Promise.resolve(draw()).catch(e=>{if(S.run&&S.auto){S.run=null;S.auto=false;return go()}if(S.run)stage.replaceChildren(h("p",{class:"note",text:`The ${runName(S.run)} run's town data isn't available anymore. Pick another run.`}));else{console.warn("meteograms:",e);fail()}}).then(()=>{if(typeof chartHelp!=="function")return;const c=chartHelp(S.ch);if(c)stage.append(c);stage.querySelectorAll(".note").forEach(n=>glossify(n))});
    setTimeout(()=>{const c=right.querySelector('[aria-current="true"]');c&&c.scrollIntoView({block:"nearest"})},0)}
  const MT=modelTabs(MM,()=>S.base,m=>{if(m===S.base)return;S.base=m;startRun(m);MT.render();go()},[]);
  app.append(h("h1",{text:"Meteograms"}),MT.el,h("div",{class:"vwrap"},[left,stage,right]));
  {
    // Final mockup: title row with the airport and run as pills; the airport list opens under its pill
    const apBtn=h("button",{class:"nl-apbtn","aria-expanded":"false",onclick(e){e.stopPropagation();const o=!right.classList.contains("nl-open");right.classList.toggle("nl-open",o);apBtn.setAttribute("aria-expanded",String(o));if(o)setTimeout(()=>right.querySelector("input")?.focus(),30)}}),runSlot=h("div",{class:"nl-runslot"});
    const apWrap=h("div",{class:"nl-apwrap"},[apBtn,right]),h1=app.querySelector("main h1, #app>h1")||app.querySelector("h1"),row=h("div",{class:"nl-mtitle nl-meteotitle"});
    h1.before(row);row.append(h1,apWrap,MT.el,runSlot);
    document.addEventListener("pointerdown",e=>{if(!apWrap.contains(e.target)){right.classList.remove("nl-open");apBtn.setAttribute("aria-expanded","false")}});
    right.addEventListener("click",e=>{if(e.target.closest(".pi")){right.classList.remove("nl-open");apBtn.setAttribute("aria-expanded","false")}});
    nlSync=()=>{const a=find(S.ap);apBtn.textContent=a?`${a.n} (${a.id}) ▾`:"Pick an airport ▾";const rl=left.querySelector(".mrunl");runSlot.replaceChildren(...(rl?[rl]:[]))}}
  startRun(S.base);go();
  window.onhashchange=()=>{const q=decodeURIComponent(location.hash.slice(1)).split("/");const m=MM.find(x=>x.id===q[0])||S.base;if(m!==S.base||q[1]!==S.ap||q[2]!==S.ch){if(m!==S.base){S.base=m;startRun(m)}if(q[1])S.ap=q[1];if(q[2])S.ch=q[2];MT.render();go()}};
}
