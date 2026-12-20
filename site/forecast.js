/* My Forecast: a plain-English 7-day forecast for one town, built from every model and ensemble on the site.
   Deterministic models give the most likely numbers; the ensembles (about 150 runs in all) give the chance,
   the range and the confidence; the last two ensemble runs give the trend. */
async function forecastPage(){
  const DET=(M.models||[]).filter(m=>m.meteo&&m.meteo.length),ENS=(M.models||[]).filter(m=>m.ensmeteo&&m.base);
  // runs: last valid time of a meteogram file, the newest run's tag, the older complete run (if the newest is still coming in)
  const covEnd=X=>Date.parse(X.run+"Z")+Math.max(...X.hours)*3600e3;
  const prevRun=m=>m.nh!=null&&m.all_n&&m.nh<m.all_n?(m.mruns||[]).find(t=>t<(m.tag||"")):null;
  const runBase=(m,t)=>/\d{10}\/?$/.test(m.mbase||"")?m.mbase.replace(/\d{10}\/?$/,t):`${m.base}/meteo/${m.id}/${t}`;
  let wantPlans=/plans/.test(location.hash);   // Home's "Best days for outdoor plans" link
  const TOWN=document.body.dataset.town,TAP=document.body.dataset.ap;   // town landing pages (forecast-richmond-va.html): their own airport and heading
  if(TOWN)app.append(h("h1",{text:`${TOWN} Weather Forecast`}),glossify(h("p",{class:"lede",text:`The next 7 days for ${TOWN} from every major weather model: chance of rain or snow, how much, temperatures hour by hour, and how confident the models are. Updated every few hours, free and without ads.`})));
  else app.append(h("h1",{text:"My Forecast"}),glossify(h("p",{class:"lede",text:"A plain-English week for your town, built from every model on the site. The ensembles tell us the chance and the range, and how confident to be in each day."})));
  if(!DET.length){app.append(h("p",{class:"note",text:"No model point data in this build yet."}));return}
  const all=DET[0].meteo.flatMap(s=>s.airports.map(a=>({...a,st:s.st,sn:s.name})));
  let ap=(()=>{try{return new URLSearchParams(location.hash.slice(1)).get("ap")||TAP||localStorage.getItem("meteoAirport")}catch(e){return null}})()||"KLFI";if(!all.some(a=>a.id===ap))ap=all[0].id;
  const box=h("div",{class:"fcast"});
  const loadState=st=>fetch(`${DET[0].mbase||"data/meteo/"+DET[0].id}/${st}.json?t=${encodeURIComponent(DET[0].v||"")}`).then(r=>r.json()).then(X=>X.airports);
  const TP=townPicker(all,ap,id=>{ap=id;run()},loadState,true);
  app.append(TP.el,box);
  {const pv=TP.el.querySelector(".privacy");if(pv)pv.textContent="🔒 What you type never leaves your device. Only the town you pick is remembered, on this device."}
  const eurl=(m,tag,p)=>`${m.base}/ens/${m.id}/${tag}/${p}?v=${encodeURIComponent(tag===m.ensmeteo.tag?(m.v||tag):tag)}`;
  const J=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
  const eidx={};const ensIndex=m=>eidx[m.id]||(eidx[m.id]=J(eurl(m,m.ensmeteo.tag,"index.json")).catch(()=>null));
  // "All 48 hours" is its own page view: forecast.html#ap=XXXX&go=hourly (Home's "Hour by hour" link opens it too)
  const wantHourly=()=>{try{return new URLSearchParams(location.hash.slice(1)).get("go")==="hourly"}catch(e){return false}};
  let LAST=null,hvPushed=false;
  const openHourly=()=>{hvPushed=true;location.hash="ap="+ap+"&go=hourly"};
  function route(){const pg=app.querySelector(".hvpage");
    if(wantHourly()&&LAST&&LAST.rows){pg?.remove();app.append(hourlyPage(LAST.rows,LAST.a,LAST.tz));app.classList.add("hv-on");scrollTo(0,0);return}
    if(pg){pg.remove();app.classList.remove("hv-on");document.getElementById("hourly")?.scrollIntoView({block:"start"})}}
  addEventListener("hashchange",route);
  async function run(){
    try{if(!TOWN||ap!==TAP)localStorage.setItem("meteoAirport",ap)}catch(e){}if(!TOWN||ap!==TAP)history.replaceState(null,"","#ap="+ap+(wantHourly()?"&go=hourly":""));
    const a0=all.find(x=>x.id===ap),a=TOWN&&ap===TAP?a0:withPlace(a0);box.replaceChildren(h("p",{class:"note",text:"Gathering every model for "+a.n+"…"}));
    // deterministic models
    const dets=(await Promise.all(DET.map(async m=>{
      const cur=await J(`${m.mbase||"data/meteo/"+m.id}/${a.st}.json?t=${encodeURIComponent(m.v||"")}`).then(D=>({m,D,A:D.airports[ap]})).catch(()=>null);
      // a run still coming in (Models page "102 of 384 hours") doesn't reach the end of the week yet: use the last complete run
      const pv=prevRun(m);if(!pv||(cur&&cur.A&&covEnd(cur.D)>=Date.now()+7*864e5))return cur;
      const old=await J(`${runBase(m,pv)}/${a.st}.json`).then(D=>({m,D,A:D.airports[ap],older:pv,newer:m.tag})).catch(()=>null);
      return old&&old.A&&(!cur||!cur.A||covEnd(old.D)>covEnd(cur.D))?old:cur}))).filter(x=>x&&x.A);
    if(!dets.length){box.replaceChildren(h("p",{class:"note",text:"No model data for this town yet."}));return}
    const A0=dets[0].A,tz=A0.tz,lat=a.place?a.lat:A0.lat,lon=a.place?a.lon:A0.lon;
    // ensembles: nearest airport in each ensemble's list (ensembles cover the bigger airports)
    const ens=[];
    await Promise.all(ENS.map(async m=>{const X=await ensIndex(m);if(!X)return;let best=null,bd=1e9,bst=null;
      X.states.forEach(s=>s.airports.forEach(e=>{const d=(e.lat-lat)**2+((e.lon-lon)*Math.cos(lat*Math.PI/180))**2;if(d<bd){bd=d;best=e;bst=s.st}}));
      if(!best||bd>1.2)return;                                                       // farther than about 70 miles: skip
      const E=m.ensmeteo,[q,s,t]=await Promise.all(["apcp","snow","t2m"].map(v=>J(eurl(m,E.tag,`${bst}/${v}.json`)).catch(()=>null)));
      let prev=null;const pt=(E.runs||[])[1];if(pt){const [P0,P1]=await Promise.all([J(eurl(m,E.tag,`${bst}/mean.json`)).catch(()=>null),J(eurl(m,pt,`${bst}/mean.json`)).catch(()=>null)]);if(P0&&P1&&P0.ap[best.id]&&P1.ap[best.id])prev={cur:P0,old:P1,id:best.id,tag:E.tag,pt}}
      ens.push({m,q,s,t,id:best.id,name:best.n,prev,miles:Math.sqrt(bd)*69})}));
    ens.sort((x,y)=>ENS.indexOf(x.m)-ENS.indexOf(y.m));
    // hour-by-hour short-range models (HRRR, RRFS): CONUS airports only
    const HM=(M.models||[]).filter(m=>m.hourly&&m.hourly.length);
    const hrly=(await Promise.all(HM.map(m=>J(`${m.mbase||"data/meteo/"+m.id}/${a.st}.json?t=${encodeURIComponent(m.v||"")}`).then(X=>({m,X,A:X.airports[ap]})).catch(()=>null)))).filter(x=>x&&x.A);
    box.replaceChildren(...build(a,dets,ens,tz,hrly));glossify(box);
    LAST={rows:box.querySelector("#hourly")?._rows,a,tz};route();
    if(wantPlans){wantPlans=false;setTimeout(()=>box.querySelector("#plans")?.scrollIntoView({block:"start"}),60)}}
  // local day key and label
  const dayKey=(ms,tz)=>new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(ms));
  const dayLab=(ms,tz)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"long",month:"short",day:"numeric"}).format(new Date(ms));
  const pct=(a,q)=>{const s=a.filter(x=>x!=null&&isFinite(x)).sort((x,y)=>x-y);if(!s.length)return null;const i=(s.length-1)*q,lo=Math.floor(i);return s[lo]+(s[Math.min(lo+1,s.length-1)]-s[lo])*(i-lo)};
  const med=a=>pct(a,.5);
  const r2=v=>v==null?"–":v<.005?"0":v.toFixed(2),r1=v=>v==null?"–":v<.05?"0":v<10?v.toFixed(1):Math.round(v)+"";
  // ---- Hourly forecast, Weather Channel style: the next 48 hours from the freshest model that covers each hour
  // (newest HRRR, then RRFS, then the global models), with the chance of precipitation from the ensembles,
  // blended with the short-range models for the first 18 hours.
  function hourlyBox(dets,ens,tz,hrly){
    const now=Date.now(),H0=Math.ceil(now/36e5)*36e5,N=48;
    const series=src=>{const X=src.X||src.D,A=src.A,r0=Date.parse(X.run+"Z");return{name:src.m.name,init:src.m.init,r0,hrs:X.hours.map(f=>r0+f*36e5),v:A.v,step:X.hours.length>1?Math.min(...X.hours.slice(1).map((f,i)=>f-X.hours[i])):6}};
    const srcs=[...hrly.slice().sort((x,y)=>(x.m.id==="hrrr"?0:1)-(y.m.id==="hrrr"?0:1)||Date.parse(y.X.run)-Date.parse(x.X.run)).map(series),...dets.map(d=>series({m:d.m,X:d.D,A:d.A}))];
    // a value at time t: exact hour, or straight-line between the two nearest hours of that model (no more than 6 h apart)
    const at=(s,k,t)=>{const a=s.v[k];if(!a)return null;const i=s.hrs.findIndex(x=>x>=t);if(i<0)return null;if(s.hrs[i]===t)return a[i];if(i===0)return null;
      const t0=s.hrs[i-1],t1=s.hrs[i];if(t1-t0>6*36e5||a[i-1]==null||a[i]==null)return null;return a[i-1]+(a[i]-a[i-1])*(t-t0)/(t1-t0)};
    const covers=(s,t)=>s.hrs.length&&t>=s.hrs[0]&&t<=s.hrs[s.hrs.length-1];
    // precipitation in the hour ending at t (in): 1 h value where the model has it, else its 3/6 h bucket spread evenly
    const precip=(s,t)=>{const i=s.hrs.findIndex(x=>x>=t);if(i<0)return null;
      if(s.v.p1&&s.hrs[i]===t&&s.v.p1[i]!=null&&(i===0||s.hrs[i]-s.hrs[i-1]<=36e5))return s.v.p1[i];
      const b=s.v.apcp||s.v.p1;if(!b||b[i]==null||i===0)return null;return b[i]/Math.max(1,(s.hrs[i]-s.hrs[i-1])/36e5)};
    // ensembles: share of members with 0.01"+ in the 6 h bucket containing the hour
    const ensChance=t=>{const v=[];ens.forEach(e=>{if(!e.q||!e.q.ap[e.id])return;const tg=e.m.ensmeteo.tag,r0=Date.UTC(+tg.slice(0,4),+tg.slice(4,6)-1,+tg.slice(6,8),+tg.slice(8,10));
      const i=e.q.hours.findIndex(f=>r0+f*36e5>=t);if(i<=0)return;const rows=e.q.ap[e.id].map(r=>r[i]).filter(x=>x!=null);if(rows.length)v.push(rows.filter(x=>x/e.q.scale>=.01).length/rows.length)});
      return v.length?v.reduce((a,b)=>a+b,0)/v.length:null};
    const shortWet=t=>{const ss=srcs.filter(s=>s.step<=1&&covers(s,t));if(!ss.length)return null;
      return ss.filter(s=>[t-36e5,t,t+36e5].some(x=>(precip(s,x)||0)>=.005)).length/ss.length};
    const tyName=["rain","snow","sleet","freezing rain"],tyIcon=["🌧️","🌨️","🧊","🧊"];
    const local=(t,o)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,...o}).format(new Date(t));
    const A0=(dets[0]||{}).A||{},isDay=t=>A0.lat!=null?sunUp(A0.lat,A0.lon,+t):(()=>{const hr=+local(t,{hour:"numeric",hour12:false})%24;return hr>=7&&hr<17})();
    const dir=d=>d==null?"":["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"][Math.round(d/22.5)%16];
    const rows=[];
    for(let k=0;k<N;k++){const t=H0+k*36e5,s=srcs.find(x=>covers(x,t)&&at(x,"t2m",t)!=null);if(!s)continue;
      const T=at(s,"t2m",t),Td=at(s,"d2m",t),W=at(s,"wind",t),G=at(s,"gust",t),C=at(s,"tcc",t),P=precip(s,t),wd=(()=>{const i=s.hrs.findIndex(x=>x>=t);return s.v.wdir&&i>=0?s.v.wdir[i]:null})();
      const ty=(()=>{if(!s.v.ty)return T!=null&&T<=33?1:0;const i=s.hrs.findIndex(x=>x>=t);const v=i>=0?s.v.ty[i]:null;return v==null?(T!=null&&T<=33?1:0):v})();
      const ec=ensChance(t),sw=k<18?shortWet(t):null;let ch=ec!=null&&sw!=null?(ec+sw)/2:ec!=null?ec:sw!=null?sw:((P||0)>=.01?.7:0);
      if((P||0)>=.02)ch=Math.max(ch,.6);ch=Math.round(ch*20)*5;
      const RH=T!=null&&Td!=null?Math.round(100*Math.exp(17.625*((Td-32)/1.8)/(243.04+(Td-32)/1.8))/Math.exp(17.625*((T-32)/1.8)/(243.04+(T-32)/1.8))):null;
      const feels=T==null?null:T<=50&&W>3?35.74+.6215*T-35.75*W**.16+.4275*T*W**.16:T>=80&&RH!=null?(-42.379+2.04901523*T+10.14333127*RH-.22475541*T*RH-.00683783*T*T-.05481717*RH*RH+.00122874*T*T*RH+.00085282*T*RH*RH-.00000199*T*T*RH*RH):T;
      const wet=(P||0)>=.01&&ch>=40,day=isDay(t);
      const cond=wet?`${P>=.3?"Heavy":P<.1?"Light":""} ${tyName[ty]||"rain"}`.trim():C==null?"—":C<15?(day?"Sunny":"Clear"):C<40?(day?"Mostly sunny":"Mostly clear"):C<70?"Partly cloudy":C<90?"Mostly cloudy":"Cloudy";
      const icon=wet?(tyIcon[ty]||"🌧️"):C==null?"":C<15?(day?"☀️":"🌙"):C<40?(day?"🌤️":"🌙"):C<70?"⛅":C<90?"🌥️":"☁️";
      rows.push({t,T,Td,W,G,C,P,wd,ch,RH,feels,cond:cond[0].toUpperCase()+cond.slice(1),icon,src:`${s.name} ${s.init||""}`.trim()})}
    if(rows.length<6)return null;
    const ts=rows.map(r=>r.T);
    const ns="http://www.w3.org/2000/svg",el=(n,a,txt)=>{const e=document.createElementNS(ns,n);for(const k in a)e.setAttribute(k,a[k]);if(txt!=null)e.textContent=txt;return e};
    // New look: the bigger graph from the Final mockup (shaded temperature line, bubbles every 6 hours, rounded chance bars, day lines)
    let graph;{
      const W2=1000,H2=230,L2=40,R2=16,T2=30,B2=28,pw2=W2-L2-R2,ph2=H2-T2-B2,n=rows.length,X2=i=>L2+pw2*(i+.5)/n,bw=Math.max(4,pw2/n*.62);
      let lo2=Math.floor((Math.min(...ts)-3)/10)*10,hi2=Math.ceil((Math.max(...ts)+3)/10)*10;if(hi2-lo2<20)hi2=lo2+20;
      const Y2=v=>T2+(hi2-v)/(hi2-lo2)*ph2*.78,base=T2+ph2;
      const g=el("svg",{viewBox:`0 0 ${W2} ${H2}`,class:"hr-graph nl-hrsvg",role:"img","aria-label":"Temperature and chance of precipitation for the next 48 hours"});
      for(let v=lo2;v<=hi2;v+=10){g.append(el("line",{x1:L2,x2:W2-R2,y1:Y2(v),y2:Y2(v),stroke:"currentColor",opacity:.08}));g.append(el("text",{x:L2-8,y:Y2(v)+4,"text-anchor":"end","font-size":11,fill:"currentColor",opacity:.55},v+"°"))}
      rows.forEach((r,i)=>{const hr=+local(r.t,{hour:"numeric",hourCycle:"h23"});
        if(i>0&&hr===0){g.append(el("line",{x1:X2(i)-pw2/n/2,x2:X2(i)-pw2/n/2,y1:T2-10,y2:base,stroke:"currentColor",opacity:.35,"stroke-dasharray":"3 4"}));
          g.append(el("text",{x:X2(i)-pw2/n/2+6,y:T2-14,"font-size":12,"font-weight":700,fill:"currentColor",opacity:.75},local(r.t,{weekday:"long"})))}
        const bh=Math.max(4,ph2*.42*r.ch/100);g.append(el("rect",{x:X2(i)-bw/2,y:base-bh,width:bw,height:bh,rx:Math.min(4,bw/2),fill:"#6f9fd8",opacity:r.ch>=30?.85:.3}));
        if(r.ch>=50&&(i===0||rows[i-1].ch<r.ch||i%2===0))g.append(el("text",{x:X2(i),y:base-bh-5,"text-anchor":"middle","font-size":10,"font-weight":700,fill:"currentColor",opacity:.8},r.ch+"%"));
        if(i%6===0)g.append(el("text",{x:X2(i),y:H2-8,"text-anchor":"middle","font-size":12,fill:"currentColor",opacity:.6},local(r.t,{hour:"numeric"}).replace(" ","").toLowerCase()))});
      const line=rows.map((r,i)=>(i?"L":"M")+X2(i).toFixed(1)+","+Y2(r.T).toFixed(1)).join(" ");
      g.append(el("path",{d:line+` L${X2(n-1).toFixed(1)},${base} L${X2(0).toFixed(1)},${base} Z`,fill:"#e0572f",opacity:.1}));
      g.append(el("path",{d:line,fill:"none",stroke:"#d9662e","stroke-width":3,"stroke-linejoin":"round"}));
      rows.forEach((r,i)=>{if(i%6!==0&&i!==n-1)return;if(i===n-1&&(n-1)%6<3)return;
        g.append(el("circle",{cx:X2(i),cy:Y2(r.T),r:13,fill:"var(--pn)",stroke:"#d9662e","stroke-width":2}));
        g.append(el("text",{x:X2(i),y:Y2(r.T)+4,"text-anchor":"middle","font-size":11,"font-weight":700,fill:"#c4531f"},Math.round(r.T)+"°"))});
      graph=h("div",{class:"nl-hrwrap"},[h("div",{class:"nl-hrleg"},[h("span",{class:"nl-lt"},["Temperature"]),h("span",{class:"nl-lb"},["Chance of rain or snow"]),h("span",{class:"nl-l48",text:`Next ${n} hours`})]),h("div",{class:"nl-hrbox"},[g])])}
    // the list, grouped by day; tap a row for the details
    const list=h("div",{class:"hr-list"});let lastDay="";
    rows.forEach((r,i)=>{const dk=local(r.t,{weekday:"long",month:"short",day:"numeric"});
      if(dk!==lastDay){list.append(h("div",{class:"hr-day"+(i>=12?" hr-more":""),text:dk}));lastDay=dk}
      const det=h("div",{class:"hr-det",hidden:true},[
        h("span",{text:`Humidity ${r.RH??"–"}%`}),h("span",{text:`Dew point ${r.Td==null?"–":Math.round(r.Td)}°`}),h("span",{text:`Clouds ${r.C==null?"–":Math.round(r.C)}%`}),
        h("span",{text:`Precip ${r.P==null?"–":r.P<.005?"0":r.P.toFixed(2)} in`}),h("span",{text:`Gusts ${r.G==null?"–":Math.round(r.G)} mph`}),h("span",{class:"hr-src",text:`From ${r.src}`})]);
      const row=h("button",{class:"hr-row"+(i>=12?" hr-more":""),"aria-expanded":"false",onclick(){det.hidden=!det.hidden;row.setAttribute("aria-expanded",String(!det.hidden))}},[
        h("span",{class:"hr-time",text:local(r.t,{hour:"numeric"})}),
        h("span",{class:"hr-ic",text:r.icon}),h("span",{class:"hr-cond",text:r.cond}),
        h("span",{class:"hr-t",text:Math.round(r.T)+"°"}),
        h("span",{class:"hr-feel",text:r.feels!=null&&Math.abs(r.feels-r.T)>=2?`Feels ${Math.round(r.feels)}°`:""}),
        h("span",{class:"hr-ch"+(r.ch>=50?" hi":""),text:"💧 "+(r.ch<5?"<5":r.ch)+"%"}),
        h("span",{class:"hr-w",text:r.W==null?"":r.W<1?"Calm":`${dir(r.wd)} ${Math.round(r.W)} mph`})]);
      list.append(row,det);if(i>=12)det.classList.add("hr-more")});
    const sec=h("section",{class:"wk hourly",id:"hourly"},[h("h2",{text:"Hourly"}),h("p",{class:"note",text:"Hour by hour from the newest model that covers each hour. The chance of precipitation comes from about 150 ensemble runs (and the HRRR and RRFS for the first 18 hours). Tap an hour for more."}),graph,list]);
    sec._rows=rows;
    sec.append(h("button",{class:"hv-open",text:`All ${rows.length} hours →`,onclick:openHourly}));graph.addEventListener("click",openHourly);
    return sec}
  // ---- All 48 hours page (Final phone mockup): back button, graph card, day buttons, one card per hour (tap for details)
  function hourlyPage(rows,a,tz){
    const local=(t,o)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,...o}).format(new Date(t));
    const dir=d=>d==null?"":["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"][Math.round(d/22.5)%16];
    const ns="http://www.w3.org/2000/svg",el=(n,at,txt)=>{const e=document.createElementNS(ns,n);for(const k in at)e.setAttribute(k,at[k]);if(txt!=null)e.textContent=txt;return e};
    // graph: temperature line over chance bars, dashed line at each midnight, coldest and warmest hour circled
    const n=rows.length,x0=16,x1=326,X=i=>x0+i*(x1-x0)/Math.max(1,n-1),ts=rows.map(r=>r.T),lo=Math.min(...ts)-3,hi=Math.max(...ts)+3,Y=t=>118-(t-lo)/Math.max(1,hi-lo)*86,B=122;
    const g=el("svg",{viewBox:"0 0 342 150",role:"img","aria-label":`Temperature and chance of rain or snow, next ${n} hours`});
    g.append(el("rect",{width:342,height:150,rx:14,fill:"var(--bg)"}));
    rows.forEach((r,i)=>{if(i>0&&+local(r.t,{hour:"numeric",hourCycle:"h23"})===0){g.append(el("line",{x1:X(i),x2:X(i),y1:12,y2:B,stroke:"#b7c6d4","stroke-dasharray":"3 3"}));g.append(el("text",{x:X(i)+4,y:22,"font-size":10.5,"font-weight":700,fill:"currentColor",opacity:.8},local(r.t,{weekday:"short"})))}
      const p=r.ch;g.append(el("rect",{x:X(i)-2.5,y:B-p*.6,width:5,height:Math.max(1.5,p*.6),rx:2,fill:"#6fa8e6","fill-opacity":p>=30?.9:.45}))});
    g.append(el("path",{d:rows.map((r,i)=>(i?"L":"M")+X(i).toFixed(1)+","+Y(r.T).toFixed(1)).join(" "),fill:"none",stroke:"#e0662b","stroke-width":2.6,"stroke-linejoin":"round","stroke-linecap":"round"}));
    const mi=ts.indexOf(Math.min(...ts)),ma=ts.lastIndexOf(Math.max(...ts));
    [[mi,"#2d7fd3"],[ma,"#e0662b"]].forEach(([i,c])=>{g.append(el("circle",{cx:X(i),cy:Y(ts[i]),r:11,fill:"var(--pn)",stroke:c,"stroke-width":1.6}));g.append(el("text",{x:X(i),y:Y(ts[i])+3.5,"font-size":9.5,"font-weight":700,"text-anchor":"middle",fill:c},Math.round(ts[i])+"°"))});
    [0,12,24,36,n-1].filter((i,k,A)=>i<n&&A.indexOf(i)===k).forEach(i=>g.append(el("text",{x:X(i),y:140,"font-size":10,fill:"currentColor",opacity:.65,"text-anchor":"middle"},local(rows[i].t,{hour:"numeric"}).replace(" ","").replace("AM","a").replace("PM","p"))));
    // hour cards, with a small label where each day starts
    const list=h("div",{class:"hv-list"}),dayEls=[];let last="";
    rows.forEach((r,i)=>{const dk=local(r.t,{weekday:"long"});
      if(dk!==last){last=dk;const d=h("div",{class:"hv-day",text:local(r.t,{weekday:"long",month:"short",day:"numeric"})});dayEls.push([dk,d]);list.append(d)}
      const w=r.W==null?"":r.W<1?"Calm":`${dir(r.wd)} ${Math.round(r.W)} mph`,pc=r.ch<5?"<5%":r.ch+"%";
      const row=h("button",{class:"hv-row",type:"button","aria-expanded":i===0?"true":"false",onclick(){row.setAttribute("aria-expanded",row.getAttribute("aria-expanded")==="true"?"false":"true")}},[
        h("div",{class:"hv-top"},[h("b",{text:local(r.t,{hour:"numeric"})}),h("span",{class:"hv-ic","aria-hidden":"true",text:r.icon}),h("span",{class:"hv-sky",text:[r.cond,w].filter(Boolean).join(" · ")}),
          h("span",{class:"hv-t",text:Math.round(r.T)+"°"}),h("span",{class:"hv-p"+(r.ch>=50?" hi":""),text:pc})]),
        h("div",{class:"hv-det"},[["Feels",r.feels==null?"–":Math.round(r.feels)+"°"],["Gusts",r.G==null?"–":Math.round(r.G)+" mph"],["Clouds",r.C==null?"–":Math.round(r.C)+"%"],
          ["Dew pt",r.Td==null?"–":Math.round(r.Td)+"°"],["Humid",r.RH==null?"–":r.RH+"%"],["Precip",r.P==null?"–":(r.P<.005?"0":r.P.toFixed(2))+" in"]].map(([k,v])=>h("span",{},[k+" ",h("b",{text:v})]))),
        h("span",{class:"hv-src",text:`From the ${r.src} · tap again to close`})]);
      list.append(row)});
    const days=h("div",{class:"hv-days",role:"group","aria-label":"Jump to a day"});
    const pick=k=>days.querySelectorAll("button").forEach((b,j)=>b.setAttribute("aria-pressed",String(j===k)));
    dayEls.forEach(([dk,d],k)=>days.append(h("button",{type:"button","aria-pressed":String(k===0),text:k===0?"Today":dk,onclick(){pick(k);d.scrollIntoView({behavior:"smooth",block:"start"})}})));
    const back=h("button",{class:"hv-back",type:"button","aria-label":"Back to My Forecast",onclick(){if(hvPushed){hvPushed=false;history.back()}else location.hash="ap="+ap}});
    back.innerHTML='<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>';
    return h("div",{class:"hvpage"},[
      h("div",{class:"hv-head"},[back,h("div",{},[h("b",{text:`Next ${n} hours`}),h("small",{text:a.n})])]),
      h("section",{class:"hv-graph"},[h("div",{class:"hv-leg"},[h("span",{},[h("i"),"Temperature"]),h("span",{},[h("i",{class:"b"}),"Rain/snow chance"])]),g]),
      days,list,
      h("p",{class:"hv-hint",text:"Tap an hour for gusts, clouds, dew point, humidity and amount. Swipe the day buttons to jump ahead."})])}
  // ---- Best days for outdoor plans: a quick Great / OK / Poor grid from the same daily numbers as the day cards
  // (median high, chance of rain or snow, average cloud, typical peak wind). Simple rules, explained under the grid.
  function outdoorBox(days){
    if(days.length<3)return null;
    const G=2,OK=1,P=0,word=["Poor","OK","Great"];
    const wind=x=>x.w==null?0:x.w;
    const acts=[
      ["Running",x=>x.icy||x.chance>=.6||x.hi<20||x.hi>92||wind(x)>=25?P:x.hi>=40&&x.hi<=75&&x.chance<.25&&wind(x)<15&&!x.snowy?G:OK],
      ["Yard work",x=>x.snowy||x.icy||x.chance>=.5||x.hi<35||x.hi>92||wind(x)>=25?P:x.hi>=50&&x.hi<=85&&x.chance<.2&&wind(x)<15?G:OK],
      ["Outdoor event",x=>x.snowy||x.icy||x.chance>=.4||x.hi<40||x.hi>92||wind(x)>=22?P:x.hi>=58&&x.hi<=85&&x.chance<.15&&wind(x)<12?G:OK],
      ["Stargazing",x=>x.cl==null?null:x.cl>65||x.chance>=.5?P:x.cl<25&&x.chance<.2?G:OK]];
    const tb=h("table",{class:"odp"},[h("thead",{},h("tr",{},[h("th",{scope:"col"},[h("span",{class:"odsr",text:"Activity"})]),...days.map(d=>h("th",{scope:"col",text:d.sh}))])),
      h("tbody",{},acts.map(([n,f])=>h("tr",{},[h("th",{scope:"row",text:n}),...days.map(d=>{const r=f(d);return r==null?h("td",{class:"odn",text:"–"}):h("td",{class:"od"+r,title:`${n}, ${d.label}: ${word[r]}`,text:word[r]})})])))]);
    return h("section",{class:"wk fc-plans",id:"plans"},[h("h3",{text:"Best days for outdoor plans"}),h("div",{class:"odwrap"},tb),
      h("p",{class:"note",text:"A quick guide from the same numbers as the day cards: the high, the chance of rain or snow, wind and clouds. Great means mild, dry and fairly calm. Stargazing uses the day's average cloud cover."})])}
  function build(a,dets,ens,tz,hrly){
    const now=Date.now(),days=[];for(let k=0;k<8;k++){const ms=now+k*864e5;days.push({key:dayKey(ms,tz),ms,label:k===0?"Today":k===1?"Tomorrow":dayLab(ms,tz).split(",")[0],full:dayLab(ms,tz)})}
    const D=Object.fromEntries(days.map(d=>[d.key,{...d,det:[],eq:[],es:[],et:[]}]));
    // deterministic: highs/lows, precipitation, snow, cloud for each local day
    dets.forEach(({m,D:X,A})=>{const V=A.v,r0=Date.parse(X.run+"Z"),per={},endK=dayKey(covEnd(X),tz);
      X.hours.forEach((f,i)=>{const ms=r0+f*3600e3;if(ms<=now)return;                 // only what is still ahead: today's card starts now, not at the model run
        const kt=dayKey(ms,tz),kp=dayKey(ms-3*3600e3,tz),o=per[kt]||(per[kt]={hi:[],lo:[],q:0,s:0,z:0,c:[],w:[],n:0}),p=per[kp]||(per[kp]={hi:[],lo:[],q:0,s:0,z:0,c:[],w:[],n:0});
        const whole=dayKey(ms-6*3600e3+1,tz)===kt&&ms-6*3600e3>=now;                    // 6 h max/min only when the whole window is in this day and still ahead
        if(V.t2m&&V.t2m[i]!=null){const hr=+new Intl.DateTimeFormat("en-US",{timeZone:tz,hour:"numeric",hourCycle:"h23"}).format(new Date(ms));
          if(hr>=9&&hr<=18)o.hi.push(whole&&V.tmax&&V.tmax[i]!=null?Math.max(V.tmax[i],V.t2m[i]):V.t2m[i]);else o.hi.push(V.t2m[i]);
          // the low belongs to the night that follows the day: 6 pm → 9 am next morning
          if(hr>=18||hr<=9){const nk=hr<=9?dayKey(ms-12*36e5,tz):kt,n=per[nk]||(per[nk]={hi:[],lo:[],q:0,s:0,z:0,c:[],w:[],n:0});n.lo.push(V.tmin&&V.tmin[i]!=null&&hr<=9?Math.min(V.tmin[i],V.t2m[i]):V.t2m[i])}}
        if(V.tcc&&V.tcc[i]!=null)o.c.push(V.tcc[i]);
        if(V.wind&&V.wind[i]!=null)o.w.push(V.wind[i]);
        if(f>0&&V.apcp&&V.apcp[i]!=null){const g=i>0?(f-X.hours[i-1])/6:1;p.q+=V.apcp[i]*g;p.n++;if(V.sn6&&V.sn6[i]!=null)p.s+=V.sn6[i]*g}
        if(f>0&&V.zr&&V.zr[i]!=null&&i>0&&V.zr[i-1]!=null)p.z+=Math.max(0,V.zr[i]-V.zr[i-1])});
      Object.entries(per).forEach(([k,o])=>{if(D[k]&&o.hi.length>=2)D[k].det.push({m:m.name,hi:Math.max(...o.hi),lo:o.lo.length?Math.min(...o.lo):null,q:o.q,s:V.sn6?o.s:null,z:o.z,c:o.c.length?o.c.reduce((x,y)=>x+y,0)/o.c.length:null,w:o.w.length?Math.max(...o.w):null,full:o.n>=3&&endK>k})})});
    // ensembles: per member daily totals and highs
    ens.forEach(e=>{const run0=(()=>{const t=e.m.ensmeteo.tag;return Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10))})();
      const acc=(X,mul)=>{if(!X||!X.ap[e.id])return null;const out={};X.ap[e.id].forEach((row,mi)=>{row.forEach((v,i)=>{const f=X.hours[i];if(!f||v==null||run0+f*3600e3<=now)return;const k=dayKey(run0+(f-3)*3600e3,tz);if(!D[k])return;((out[k]=out[k]||{})[mi]=((out[k]||{})[mi]||0)+v/X.scale)})});return out};
      const q=acc(e.q),s=acc(e.s);
      if(q)Object.entries(q).forEach(([k,o])=>D[k].eq.push(...Object.values(o)));if(s)Object.entries(s).forEach(([k,o])=>D[k].es.push(...Object.values(o)));
      if(e.t&&e.t.ap[e.id]){const per={};e.t.ap[e.id].forEach((row,mi)=>row.forEach((v,i)=>{if(v==null||run0+e.t.hours[i]*3600e3<=now)return;const k=dayKey(run0+e.t.hours[i]*3600e3,tz);if(!D[k])return;const o=per[k]||(per[k]={});o[mi]=Math.max(o[mi]??-999,v/e.t.scale)}));
        Object.entries(per).forEach(([k,o])=>D[k].et.push(...Object.values(o)))}});
    // turn each day into words
    const outdoor=[];
    const cards=days.map((d,di)=>{const x=D[d.key],dd=x.det.filter(z=>z.full||di===0);if(!dd.length)return null;
      const hi=med(dd.map(z=>z.hi)),lo=med(dd.map(z=>z.lo).filter(v=>v!=null)),hiR=[Math.min(...dd.map(z=>z.hi)),Math.max(...dd.map(z=>z.hi))];
      const q=med(dd.map(z=>z.q)),sv=dd.filter(z=>z.s!=null),sn=sv.length?med(sv.map(z=>z.s)):null,zr=med(dd.map(z=>z.z||0)),cl=med(dd.map(z=>z.c).filter(v=>v!=null));
      const ne=x.eq.length,chance=ne?x.eq.filter(v=>v>=.01).length/ne:(dd.filter(z=>z.q>=.01).length/dd.length),
        q10=ne?pct(x.eq,.1):Math.min(...dd.map(z=>z.q)),q90=ne?pct(x.eq,.9):Math.max(...dd.map(z=>z.q)),q50=ne?pct(x.eq,.5):q;
      const ns=x.es.length;
      const s1=ns?x.es.filter(v=>v>=1).length/ns:(sv.length?sv.filter(z=>z.s>=1).length/sv.length:0),s10=ns?pct(x.es,.1):null,s50=ns?pct(x.es,.5):sn,s90=ns?pct(x.es,.9):(sv.length?Math.max(...sv.map(z=>z.s)):null);
      const tSpread=x.et.length?pct(x.et,.9)-pct(x.et,.1):(hiR[1]-hiR[0]);
      // what kind of day
      const snowy=(s50!=null&&s50>=.5)||(sn!=null&&sn>=.5)||s1>=.3,icy=zr>=.05,wet=chance>=.3&&(q50>=.01||q>=.01);
      let icon="☀️",kind="Mostly sunny";if(cl!=null&&cl>70)[icon,kind]=["☁️","Cloudy"];else if(cl!=null&&cl>35)[icon,kind]=["⛅","Partly cloudy"];
      if(wet){if(icy)[icon,kind]=["🧊","Ice possible"];else if(snowy&&q>0&&sn!=null&&sn/10>=q*.6)[icon,kind]=["❄️","Snow"];else if(snowy)[icon,kind]=["🌨️","Rain and snow"];else[icon,kind]=[chance>=.7?"🌧️":"🌦️",chance>=.7?"Rain":"Showers possible"]}
      // confidence
      let sc=0;sc+=tSpread>12?2:tSpread>6?1:0;sc+=chance>.3&&chance<.7?2:chance>.15&&chance<.85?1:0;if(q90-q10>1)sc+=1;if(s90!=null&&s10!=null&&s90-s10>4)sc+=1;if(di>=5)sc=Math.max(sc,2);
      const conf=sc<=1?"High":sc<=2?"Medium":"Low";
      const wv=dd.map(z=>z.w).filter(v=>v!=null);outdoor.push({label:d.label,sh:di===0?"Today":new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short"}).format(new Date(d.ms)),hi,chance,cl,w:wv.length?med(wv):null,snowy:snowy&&wet,icy:icy&&wet});
      // sentences
      const lines=[];
      if(wet){lines.push(q50<.1&&q90<.25?`${Math.round(chance*100)}% chance of precipitation, but only light amounts: under a tenth of an inch most likely.`:`${Math.round(chance*100)}% chance of precipitation. Most likely about ${r2(q50)} in${q90>q10+.05?`, with a reasonable range of ${r2(q10)} to ${r2(q90)} in`:""}.`)}
      else lines.push(chance>=.1?`Only a ${Math.round(chance*100)}% chance of precipitation.`:"Dry.");
      if(snowy||s1>=.1)lines.push(`Snow: ${s50!=null?`most likely ${r1(s50)} in`:""}${s90!=null&&s90>(s50||0)+.5?`, could be as much as ${r1(s90)} in`:""}. ${Math.round(s1*100)}% of ensemble runs show at least an inch.`);
      if(icy)lines.push(`Freezing rain: the models show about ${r2(zr)} in of ice. Even a tenth of an inch makes roads and sidewalks dangerous.`);
      // what could change
      const why=[];
      if((s1>.15&&s1<.7)||(snowy&&hi<=36&&hi>=30))why.push("Temperatures are close to freezing, so a small shift could mean rain instead of snow or the other way round.");
      if(chance>.3&&chance<.7)why.push("The ensemble runs are split on whether precipitation reaches you; watch the next few runs.");
      if(dd.length>1&&Math.max(...dd.map(z=>z.q))-Math.min(...dd.map(z=>z.q))>.5){const s=dd.slice().sort((a,b)=>a.q-b.q),lo_=s[0],hi_=s[s.length-1];
        // same storm, different day? compare each model's total over this day and the day next to it
        const two=(nm,k2)=>{const y=k2&&D[k2]&&D[k2].det.find(z=>z.m===nm);return y?y.q:null};
        const nb=[days[di-1],days[di+1]].filter(Boolean).find(n=>{const a2=two(lo_.m,n.key),b2=two(hi_.m,n.key);if(a2==null||b2==null)return false;const A=lo_.q+a2,B=hi_.q+b2;return a2>b2&&Math.abs(A-B)<=.3*Math.max(A,B)});
        why.push(nb?`The models disagree on timing more than amounts: ${hi_.m} brings the heaviest rain ${d.label==="Today"?"today":"on "+d.label}, ${lo_.m} ${nb.label==="Today"?"today":nb.label==="Tomorrow"?"tomorrow":"on "+nb.label}. Over the two days they're close.`
          :`The models disagree on amounts: ${lo_.m} has ${r2(lo_.q)} in, ${hi_.m} ${r2(hi_.q)} in.`)}
      if(tSpread>12)why.push(`The ensemble highs range by ${Math.round(tSpread)}°F, so the temperature forecast could still move a lot.`);
      if(!why.length&&di>=5)why.push("This far out, trust the general idea more than the exact numbers.");
      return h("article",{class:"dcard"},[h("div",{class:"dtop"},[h("div",{},[h("h3",{text:d.label}),h("div",{class:"dsub",text:d.full})]),h("span",{class:"conf c"+conf[0],title:"How much the models and ensemble runs agree",text:conf+" confidence"})]),
        h("div",{class:"dmain"},[h("span",{class:"dico","aria-hidden":"true",text:icon}),h("div",{},[h("div",{class:"dkind",text:kind}),h("div",{class:"dtemp",title:`High ${Math.round(hi)}°, then ${lo==null?"":Math.round(lo)+"° "}low ${di===0?"tonight":d.label.replace(/^Tomorrow$/,"tomorrow")+" night"}`},[h("b",{class:"hi",text:Math.round(hi)+"°"}),h("span",{text:" / "}),h("b",{class:"lo",text:lo==null?"–":Math.round(lo)+"°"}),h("small",{class:"dlo",text:di===0?" low tonight":" low "+(di===1?"tomorrow":d.label)+" night"})])])]),
        ...lines.map(t=>h("p",{text:t})),why.length?h("p",{class:"why"},[h("b",{text:"What could change: "}),why.join(" ")]):null])}).filter(Boolean);
    // week headline + trend from the last two ensemble runs
    // models that reach the end of the week; a shorter run (still coming in, or a model that stops sooner) is left out of the week totals
    const wkEnd=now+7*864e5,whole=dets.filter(d=>covEnd(d.D)>=wkEnd-6*36e5).map(d=>d.m.name),endTxt=X=>new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short",hour:"numeric"}).format(new Date(covEnd(X)));
    const wk=days.map(d=>D[d.key]),wsum=(nm,f)=>wk.reduce((s,x)=>{const z=x.det.find(z=>z.m===nm);return s+(z?f(z):0)},0);
    const wq=med(whole.map(nm=>wsum(nm,z=>z.q))),ws=med(whole.map(nm=>wsum(nm,z=>z.s||0)));
    const trend=[];ens.filter(e=>e.prev).slice(0,3).forEach(e=>{const {cur,old,id}=e.prev,t0=Date.now(),r00=Date.UTC(+e.prev.tag.slice(0,4),+e.prev.tag.slice(4,6)-1,+e.prev.tag.slice(6,8),+e.prev.tag.slice(8,10)),
        t1=Math.min(t0+7*864e5,r00+Math.max(...cur.hours)*3600e3),nd=Math.round((t1-t0)/864e5),span=nd>=7?"week":`${nd}-day`;if(nd<1)return;
      const tot=(X,tag,v)=>{const r0=Date.UTC(+tag.slice(0,4),+tag.slice(4,6)-1,+tag.slice(6,8),+tag.slice(8,10));const a=X.ap[id][v];if(!a)return null;let s=0;X.hours.forEach((f,i)=>{const ms=r0+f*3600e3;if(ms>t0&&ms<=t1&&a[i]!=null)s+=a[i]});return s};
      const avgT=(X,tag)=>{const r0=Date.UTC(+tag.slice(0,4),+tag.slice(4,6)-1,+tag.slice(6,8),+tag.slice(8,10)),a=X.ap[id].t2m;let s=0,n=0;X.hours.forEach((f,i)=>{const ms=r0+f*3600e3;if(ms>t0&&ms<=t1&&a&&a[i]!=null){s+=a[i];n++}});return n?s/n:null};
      const q1=tot(cur,e.prev.tag,"apcp"),q0=tot(old,e.prev.pt,"apcp"),s1=tot(cur,e.prev.tag,"snow"),s0=tot(old,e.prev.pt,"snow"),t1v=avgT(cur,e.prev.tag),t0v=avgT(old,e.prev.pt);
      const arrow=(a,b,thr,up,dn)=>a==null||b==null?"":a-b>thr?` (↑ ${up})`:b-a>thr?` (↓ ${dn})`:" (about the same)";
      trend.push(h("li",{},[h("b",{text:e.m.name+": "}),`${span} rain ${r2(q0)} to ${r2(q1)} in${arrow(q1,q0,.1,"wetter","drier")}`,s1!=null&&(s1>.2||s0>.2)?`; snow ${r1(s0)} to ${r1(s1)} in${arrow(s1,s0,.5,"snowier","less snow")}`:"",t1v!=null?`; temperatures ${t1v>t0v?"+":"−"}${Math.abs(t1v-t0v).toFixed(1)}°F on average${arrow(t1v,t0v,1.5,"warmer","colder")}`:""]))});
    const head=h("section",{class:"wk fc-head"},[h("h2",{text:`${a.n} · next 7 days`}),
      a.place?h("p",{class:"note fc-src",text:`Model numbers from the nearest airport with model data, ${a.apn} (${a.id}). Alerts are for ${a.n} itself.`}):null,
      h("p",{class:"wkline",text:`About ${r2(wq)} in of rain and melted snow is the middle of the model range for the week${ws>=.5?`, with around ${r1(ws)} in of snow`:""}.`}),
      trend.length?h("div",{},[h("h4",{text:"Trend since the previous ensemble run"}),h("ul",{class:"trend"},trend),h("p",{class:"note",text:"Each line compares the older run with the newest one. A steady trend over several runs matters more than one jump."})]):null]);
    // model agreement table
    const tbl=h("table",{class:"mtbl"},[h("thead",{},h("tr",{},["Model","Week precip (in)","Week snow (in, 10:1)","Warmest high","Coldest low"].map(t=>h("th",{text:t})))),
      h("tbody",{},dets.slice().sort((x,y)=>whole.includes(y.m.name)-whole.includes(x.m.name)).map(({m,D:X,older}) =>{const r=wk.map(x=>x.det.find(z=>z.m===m.name)).filter(Boolean);if(!r.length)return null;
        const part=!whole.includes(m.name),runT=older?` (${older.slice(8,10)}Z run)`:"";
        return h("tr",{class:part?"part":"",title:part?`${m.name} only reaches ${endTxt(X)}${m.nh<m.all_n?", its newest run is still coming in":""}, so its numbers cover less than the week and are left out of the totals above.`:older?`${m.name}'s newest run is still coming in, so this is its last complete run.`:""},
          [h("td",{},[m.name,part?h("small",{text:" through "+endTxt(X)}):runT?h("small",{text:runT}):null]),h("td",{text:r2(r.reduce((s,z)=>s+z.q,0))}),h("td",{text:r[0].s==null?"–":r1(r.reduce((s,z)=>s+(z.s||0),0))}),h("td",{text:Math.round(Math.max(...r.map(z=>z.hi)))+"°"}),h("td",{text:Math.round(Math.min(...r.map(z=>z.lo).filter(v=>v!=null)))+"°"})])}))]);
    tbl.querySelectorAll("tbody td:not(:first-child)").forEach(td=>td.replaceChildren(h("span",{text:td.textContent})));
    // the same models, day by day, as dots: one colour per model, so a split (or a timing difference) shows at a glance
    const strip=(()=>{const ns="http://www.w3.org/2000/svg",el=(n,at,txt)=>{const e=document.createElementNS(ns,n);for(const k in at)e.setAttribute(k,at[k]);if(txt!=null)e.textContent=txt;return e};
      const PAL=["#2f7fd8","#d9662e","#2fa35a","#9b6be0","#e0407c","#c7a020","#14a3b8","#6b7a8c","#a0522d","#5c6bc0"],names=dets.map(d=>d.m.name),col=nm=>PAL[names.indexOf(nm)%PAL.length];
      const DD=days.slice(0,7).map((d,di)=>({d,di,rows:D[d.key].det.filter(z=>z.full||di===0)})).filter(x=>x.rows.length);if(DD.length<3)return null;
      const ph=document.documentElement.classList.contains("phone"),W=ph?370:760,cw=(W-60)/DD.length,T0=18,TH=ph?120:130,P0=T0+TH+34,PH=90,B=P0+PH+26;
      const his=DD.flatMap(x=>x.rows.map(z=>z.hi)),tmin=Math.floor(Math.min(...his)/5)*5-2,tmax=Math.ceil(Math.max(...his)/5)*5+2,qmax=Math.max(.5,...DD.flatMap(x=>x.rows.map(z=>z.q)));
      const yT=v=>T0+TH-(v-tmin)/(tmax-tmin)*TH,yQ=v=>P0+PH-Math.min(v,qmax)/qmax*PH;
      const svg=el("svg",{viewBox:`0 0 ${W} ${B}`,class:"agstrip",role:"img","aria-label":"Each model's high and precipitation for each day"});
      svg.append(el("text",{x:0,y:12,class:"ag-lab"},"Highs (°F)"),el("text",{x:0,y:P0-8,class:"ag-lab"},"Rain + melted snow (in)"));
      [tmin+2,Math.round((tmin+tmax)/2),tmax-2].forEach(v=>{svg.append(el("line",{x1:52,x2:W,y1:yT(v),y2:yT(v),class:"ag-grid"}),el("text",{x:46,y:yT(v)+4,class:"ag-ax","text-anchor":"end"},Math.round(v)+"°"))});
      [0,qmax/2,qmax].forEach(v=>{svg.append(el("line",{x1:52,x2:W,y1:yQ(v),y2:yQ(v),class:"ag-grid"}),el("text",{x:46,y:yQ(v)+4,class:"ag-ax","text-anchor":"end"},v.toFixed(v<1?2:1)))});
      DD.forEach(({d,rows},i)=>{const cx=60+cw*(i+.5),hs=rows.map(z=>z.hi),qs=rows.map(z=>z.q);
        svg.append(el("line",{x1:cx,x2:cx,y1:yT(Math.max(...hs)),y2:yT(Math.min(...hs)),class:"ag-rng"}),el("line",{x1:cx,x2:cx,y1:yQ(Math.max(...qs)),y2:yQ(Math.min(...qs)),class:"ag-rng"}));
        rows.forEach((z,j)=>{const dx=(j-(rows.length-1)/2)*Math.min(6,(cw-20)/Math.max(1,rows.length));
          const c1=el("circle",{cx:cx+dx,cy:yT(z.hi),r:ph?4:5,fill:col(z.m)}),c2=el("circle",{cx:cx+dx,cy:yQ(z.q),r:ph?4:5,fill:col(z.m)});
          c1.append(el("title",{},`${z.m}: high ${Math.round(z.hi)}°`));c2.append(el("title",{},`${z.m}: ${r2(z.q)} in`));svg.append(c1,c2)});
        svg.append(el("text",{x:cx,y:B-6,class:"ag-day","text-anchor":"middle"},i===0?(ph?"Tdy":"Today"):new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short"}).format(new Date(d.ms))))});
      const seen=new Set(DD.flatMap(x=>x.rows.map(z=>z.m)));
      const leg=h("div",{class:"ag-leg"},names.filter(nm=>seen.has(nm)).map(nm=>h("span",{},[h("i",{class:"ag-dot",style:"background:"+col(nm)}),nm])));
      return h("div",{class:"ag-wrap"},[leg,svg,h("p",{class:"note",text:"Each dot is one model. Dots bunched together: the models agree. Spread out: the forecast is less certain. If one model's rain dot is high one day and low the next while another does the opposite, they agree on the storm and disagree on timing."})])})();
    const ensNote=ens.length?`Chances and ranges come from ${ens.map(e=>`${e.m.name} (${e.m.ensmeteo.n} runs, ${e.name}${e.miles>5?`, ${Math.round(e.miles)} mi away`:""})`).join(", ")}.`:"No ensemble data near this town yet, so chances and ranges come from the deterministic models only.";
    // Heads-up banner: snow or ice in the next three days when most ensemble runs (or most models) agree
    const alerts=[];days.slice(0,3).forEach((d,di)=>{const x=D[d.key];if(!x)return;const nm=di===0?"today":di===1?"tomorrow":d.full.split(",")[0];
      const es=x.es,n=es.length,s1=n?es.filter(v=>v>=1).length/n:0,s3=n?es.filter(v=>v>=3).length/n:0,dz=x.det.filter(z=>(z.z||0)>=.05).length,dn=x.det.length;
      if(n>=10&&s3>=.5)alerts.push({lvl:"snow3",t:`Snow likely ${nm}: ${Math.round(s3*100)}% of ensemble runs show 3 inches or more.`});
      else if(n>=10&&s1>=.5)alerts.push({lvl:"snow1",t:`Snow likely ${nm}: ${Math.round(s1*100)}% of ensemble runs show at least an inch.`});
      else if(n>=10&&s1>=.25)alerts.push({lvl:"watch",t:`Snow possible ${nm}: ${Math.round(s1*100)}% of ensemble runs show at least an inch.`});
      if(dn>=2&&dz/dn>=.5)alerts.push({lvl:"ice",t:`Ice possible ${nm}: ${dz} of ${dn} models show freezing rain that could glaze roads and trees.`})});
    const banner=alerts.length?h("div",{class:"wxalert "+(alerts.some(a=>a.lvl==="ice")?"hi":"")},[h("b",{text:alerts.some(a=>a.lvl==="ice")?"🧊 Winter weather heads-up":"❄️ Snow heads-up"}),
      h("ul",{},alerts.map(a=>h("li",{text:a.t}))),h("p",{class:"note",text:"This is a model outlook, not an official warning. Official National Weather Service alerts are shown above."})]):null;
    // official National Weather Service: what it's doing at the airport right now, and any watches or warnings for the town
    const nowB=h("div",{class:"yw-now"},[h("h3",{text:"Right now"}),h("p",{class:"al-none loadmsg",text:"Loading…"})]),alB=h("div",{class:"yw-alerts"},[h("h3",{text:"Official alerts"}),h("p",{class:"al-none loadmsg",text:"Loading…"})]);
    const apo0=(M&&M.ap?Object.values(M.ap).flatMap(s=>s.airports):[]).find(x=>x.id===ap),apo=apo0&&a.place?{...apo0,n:a.n,lat:a.lat,lon:a.lon,place:a.place}:apo0;
    if(apo&&typeof nwsObs==="function"){nwsObs(apo).then(o=>nowB.replaceChildren(h("h3",{text:"Right now"}),obsCard(o,apo.n))).catch(()=>nowB.replaceChildren(h("h3",{text:"Right now"}),obsCard(null)));
      nwsAlerts(apo.lat,apo.lon,apo).then(L=>alB.replaceChildren(h("h3",{text:"Official alerts"}),alertList(L,apo.n),typeof almBox==="function"?almBox(apo):null)).catch(()=>alB.replaceChildren(h("h3",{text:"Official alerts"}),h("p",{class:"al-none",text:"Couldn't reach the National Weather Service. Try again in a minute."})))}
    const nws=apo?h("div",{class:"fc-nwswrap"},[h("div",{class:"yw-grid fc-nws yourwx"},[nowB,alB]),typeof afdBox==="function"?afdBox(apo):null]):null;
    let hourly=null;try{hourly=hourlyBox(dets,ens,tz,hrly||[])}catch(e){console.warn("hourly forecast:",e)}
    const dg=h("div",{class:"dgrid"},cards.filter(Boolean).slice(0,7));dg.addEventListener("click",e=>{const c=e.target.closest(".dcard");if(c&&document.documentElement.classList.contains("phone"))c.classList.toggle("nl-open")});
    let plans=null;try{plans=outdoorBox(outdoor.slice(0,7))}catch(e){console.warn("outdoor plans:",e)}
    return[head,nws,hourly,banner,dg,plans,h("section",{class:"wk fc-agree"},[h("h3",{text:"Do the models agree?"}),strip,strip?h("details",{class:"ag-num"},[h("summary",{text:"Model by model numbers for the week"}),tbl]):tbl,
      dets.some(d=>!whole.includes(d.m.name))?h("p",{class:"note",text:"Greyed rows don't reach the end of the week (a run still coming in, or a model that only runs a few days), so their totals are short and they're left out of the week numbers."}):null,
      dets.some(d=>d.older)?h("p",{class:"note",text:"A run time next to a model means its newest run is still coming in, so this uses its last complete run."}):null,h("p",{class:"note",text:"Highs and lows use the model values every 6 hours (and the 6-hour max/min where a model gives them), so true extremes can be a degree or two beyond these."})]),
      h("p",{class:"note",text:ensNote+" Values are for the nearest model grid point, not a station observation."}),
      h("p",{class:"fc-links"},[h("a",{href:`meteograms.html#${dets[0].m.id}/${ap}/mmq`,text:"See the hour-by-hour meteograms →"}),"  ",h("a",{href:"learn.html#ensembles",text:"How confidence works →"}),"  ",h("a",{href:"accuracy.html",text:"Which model has been closest lately? →"})])]}
  run();
}
