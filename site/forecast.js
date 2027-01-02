/* My Forecast: a plain-English 7-day forecast for one town, built from every model and ensemble on the site.
   Deterministic models give the most likely numbers; the ensembles (about 150 runs in all) give the chance,
   the range and the confidence; the last two ensemble runs give the trend. */
async function forecastPage(){
  const DET=(M.models||[]).filter(m=>m.meteo&&m.meteo.length),ENS=(M.models||[]).filter(m=>m.ensmeteo&&m.base);
  const covEnd=FC.covEnd;
  const wantPlans=/plans/.test(location.hash);
  const TOWN=document.body.dataset.town,TAP=document.body.dataset.ap;   // town landing pages (forecast-richmond-va.html): their own airport and heading
  if(TOWN)app.append(h("h1",{text:`${TOWN} Weather Forecast`}),glossify(h("p",{class:"lede",text:`The next 7 days for ${TOWN} from every major weather model: chance of rain or snow, how much, temperatures hour by hour, and how confident the models are. Updated every few hours, free and without ads.`})));
  const top=h("div",{class:"fc-top"});
  if(!TOWN)app.append(top,glossify(h("p",{class:"lede fc-lede",text:"A plain-English week for your town, built from every model on the site. The ensembles tell us the chance and the range, and how confident to be in each day."})));
  if(!DET.length){app.append(h("p",{class:"note",text:"No model point data in this build yet."}));return}
  const all=DET[0].meteo.flatMap(s=>s.airports.map(a=>({...a,st:s.st,sn:s.name})));
  let ap=(()=>{try{return new URLSearchParams(location.hash.slice(1)).get("ap")||TAP||savedAp()}catch(e){return""}})();if(!all.some(a=>a.id===ap))ap=all.some(a=>a.id===TAP)?TAP:"";
  const box=h("div",{class:"fcast"});
  const loadState=st=>fetch(`${DET[0].mbase||"data/meteo/"+DET[0].id}/${st}.json?t=${encodeURIComponent(DET[0].v||"")}`).then(r=>r.json()).then(X=>X.airports);
  // The town picker is one line ("Hampton, VA · Change town") once a town is known, and open when there isn't one yet
  const pickAt=o=>{TP.el.hidden=!o;chg.textContent=o?"Close":"Change town";chg.setAttribute("aria-expanded",String(o));if(o)TP.el.querySelector("input")?.focus({preventScroll:true})};
  const TP=townPicker(all,ap,id=>{ap=id;pickAt(false);run()},loadState,true,p=>{ap="";history.replaceState(null,"",location.pathname);pickAt(false);none(p)});
  const chg=h("button",{class:"nl-chg",type:"button","aria-expanded":"false",onclick(){pickAt(TP.el.hidden)}}),tline=h("b"),
    shb=h("button",{class:"fsb fc-share",type:"button",text:"Share forecast",hidden:true,onclick(){if(!shp.hidden){shp.hidden=true;return}if(CARD)sharePanel(shp,CARD.o,CARD.a,CARD.tz,CARD.name)}}),shp=h("section",{class:"wk fshare",hidden:true}),town=h("div",{class:"fc-town"},[tline,chg,shb]);
  let CARD=null;   // what the share pictures show for the town on screen
  const mp=h("div",{class:"myp-wrap"});
  top.append(...(TOWN?[]:[h("h1",{text:"My Forecast"}),mp]),town);top.classList.toggle("has",!!ap||!!noPlace());app.append(...(TOWN?[top]:[]),TP.el,shp,box);if(!TOWN)myPlaces(mp,p=>{location.replace("forecast.html"+(p.ap?"#ap="+p.ap:""));location.reload()});
  {const pv=TP.el.querySelector(".privacy");if(pv)pv.textContent="What you type never leaves your device. Only the town you pick is remembered, on this device."}
  // a town with no model point nearby: say so, and still show the weather service's own reports for it
  function none(p){const a={id:"",n:`${p.n}, ${p.st}`,st:p.st,lat:p.lat,lon:p.lon,place:p};CARD=null;shb.hidden=shp.hidden=true;town.hidden=false;tline.textContent=a.n;box.replaceChildren(noModelNote(p),officialBox(a))}
  function officialBox(apo){
    const nowB=h("div",{class:"yw-now"},[h("h3",{text:"Right now"}),h("p",{class:"al-none loadmsg",text:"Loading…"})]),alB=h("div",{class:"yw-alerts"},[h("h3",{text:"Official alerts"}),h("p",{class:"al-none loadmsg",text:"Loading…"})]);
    nwsObs(apo).then(o=>nowB.replaceChildren(h("h3",{text:"Right now"}),obsCard(o,apo.n,apo))).catch(()=>nowB.replaceChildren(h("h3",{text:"Right now"}),obsCard(null)));
    nwsAlerts(apo.lat,apo.lon,apo).then(L=>alB.replaceChildren(h("h3",{text:"Official alerts"}),alertList(L,apo.n,apo.tz),typeof almBox==="function"?almBox(apo):null)).catch(()=>alB.replaceChildren(h("h3",{text:"Official alerts"}),h("p",{class:"al-none",text:"Couldn't reach the National Weather Service. Try again in a minute."})));
    return h("div",{class:"yw-grid fc-nws yourwx"},[nowB,alB])}
  const eurl=(m,tag,p)=>`${m.base}/ens/${m.id}/${tag}/${p}?v=${encodeURIComponent(tag===m.ensmeteo.tag?(m.v||tag):tag)}`;
  const J=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
  const eidx={};const ensIndex=m=>eidx[m.id]||(eidx[m.id]=J(eurl(m,m.ensmeteo.tag,"index.json")).catch(()=>null));
  // "All 48 hours" is its own page view: forecast.html#ap=XXXX&go=hourly (Home's "Hour by hour" link opens it too)
  const wantHourly=()=>{try{return new URLSearchParams(location.hash.slice(1)).get("go")==="hourly"}catch(e){return false}};
  let LAST=null,hvPushed=false;
  const openHourly=()=>{hvPushed=true;location.hash="ap="+ap+"&go=hourly"};
  function route(){const pg=app.querySelector(".hvpage");
    if(wantHourly()&&LAST&&LAST.rows){pg?.remove();app.append(hourlyPage(LAST.rows,LAST.a,LAST.tz));app.classList.add("hv-on");scrollTo(0,0);return}
    if(pg){pg.remove();app.classList.remove("hv-on");pickTab("hourly");scrollTo(0,0)}}
  addEventListener("hashchange",route);
  async function run(){
    if(!ap)return;try{if(!TOWN||ap!==TAP)localStorage.setItem("meteoAirport",ap)}catch(e){}if(!TOWN||ap!==TAP)history.replaceState(null,"",wantHourly()?"#ap="+ap+"&go=hourly":hashOf());
    const a0=all.find(x=>x.id===ap),a=TOWN&&ap===TAP?a0:withPlace(a0);town.hidden=false;CARD=null;shb.hidden=shp.hidden=true;tline.textContent=a.n;box.replaceChildren(h("p",{class:"note",text:"Gathering every model for "+a.n+"…"}));
    const mine=ap,{dets,hrly}=await FC.load(a);if(mine!==ap)return;
    if(!dets.length){box.replaceChildren(h("p",{class:"note",text:"The model forecast for this town isn't loading right now. Try again in a few minutes."}),officialBox(a));return}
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
    if(mine!==ap)return;
    box.replaceChildren(...tabbedBox(build(a,dets,ens,tz,hrly)));glossify(box);if(typeof next18==="function"){next18(ap,dets.one?(F=>t=>F.val("t2m",t))(FC.hours(dets,hrly)):null);whatChanged(ap)}shb.hidden=!CARD;
    LAST={rows:box.querySelector("#hourly")?._rows,a,tz};route()}
  // Five tabs instead of one long page. The open tab is in the address (#ap=KDTW&tab=week), so a link or a reload comes back to it.
  // Older links still work: #plans opens Plans, &go=hourly is the full hourly list.
  const TABS=[["today","Today"],["hourly","Hourly"],["week","7 days"],["plans","Plans"],["models","Models"]];
  let tab=wantPlans?"plans":(()=>{const q=new URLSearchParams(location.hash.slice(1)).get("tab");return TABS.some(t=>t[0]===q)?q:"today"})();
  const hashOf=()=>"#ap="+ap+(tab==="today"?"":"&tab="+tab);
  function tabbedBox(P){
    const bar=h("div",{class:"ftabs",role:"tablist","aria-label":"Parts of the forecast"}),T=TABS.filter(([k])=>P[k].some(Boolean));if(!T.some(t=>t[0]===tab))tab="today";
    const panes=T.map(([k])=>h("div",{class:"fpane fp-"+k,role:"tabpanel",id:"fp-"+k,"aria-labelledby":"ft-"+k},P[k].filter(Boolean)));
    const btns=T.map(([k,t])=>h("button",{type:"button",role:"tab",id:"ft-"+k,"aria-controls":"fp-"+k,text:t,onclick(){pickTab(k)}}));
    const show=()=>T.forEach(([k],i)=>{const on=k===tab;btns[i].setAttribute("aria-selected",String(on));btns[i].tabIndex=on?0:-1;panes[i].hidden=!on});
    pickTab=k=>{if(!T.some(t=>t[0]===k))return;tab=k;show();if(!(TOWN&&ap===TAP))history.replaceState(null,"",hashOf());if(bar.getBoundingClientRect().top<0)bar.scrollIntoView({block:"start"})};
    bar.addEventListener("keydown",e=>{const d=e.key==="ArrowRight"?1:e.key==="ArrowLeft"?-1:0;if(!d)return;const i=(T.findIndex(t=>t[0]===tab)+d+T.length)%T.length;pickTab(T[i][0]);btns[i].focus()});
    bar.append(...btns);show();return[bar,...panes]}
  let pickTab=()=>{};
  // local day key and label
  const dayKey=FC.dayKey;
  const pct=FC.pct,med=FC.med;
  const r2=v=>v==null?"–":v<.005?"0":v.toFixed(2),r1=v=>v==null?"–":v<.05?"0":v<10?v.toFixed(1):Math.round(v)+"";
  // ---- Hourly forecast, Weather Channel style: the next 48 hours from the freshest model that covers each hour
  // (newest HRRR, then RRFS, then the global models), with the chance of precipitation from the ensembles,
  // blended with the short-range models for the first 18 hours.
  function hourlyBox(dets,ens,tz,hrly){
    const now=Date.now(),H0=Math.ceil(now/36e5)*36e5,N=48;
    const F=FC.hours(dets,hrly),fine=F.fine,covers=(s,t)=>s.hrs.length&&t>=s.hrs[0]&&t<=s.hrs[s.hrs.length-1];
    // precipitation in the hour ending at t (in): 1 h value where the model has it, else its 3/6 h bucket spread evenly
    const precip=(s,t)=>{const i=s.hrs.findIndex(x=>x>=t);if(i<0)return null;
      if(s.v.p1&&s.hrs[i]===t&&s.v.p1[i]!=null&&(i===0||s.hrs[i]-s.hrs[i-1]<=36e5))return s.v.p1[i];
      const Q=s.v.p1&&s.v.qpft;if(Q&&i>0&&Q[i]!=null&&Q[i-1]!=null)return Math.max(0,Q[i]-Q[i-1])/((s.hrs[i]-s.hrs[i-1])/36e5);   // a 3-hour step: the running total's share
      const b=s.v.apcp||s.v.p1;if(!b||b[i]==null||i===0)return null;return b[i]/Math.max(1,(s.hrs[i]-s.hrs[i-1])/36e5)};
    // ensembles: share of members with 0.02"+ in (less is usually model drizzle that never falls) the 6 h bucket containing the hour
    const ensChance=t=>{const v=[];ens.forEach(e=>{if(!e.q||!e.q.ap[e.id])return;const tg=e.m.ensmeteo.tag,r0=Date.UTC(+tg.slice(0,4),+tg.slice(4,6)-1,+tg.slice(6,8),+tg.slice(8,10));
      const i=e.q.hours.findIndex(f=>r0+f*36e5>=t);if(i<=0)return;const rows=e.q.ap[e.id].map(r=>r[i]).filter(x=>x!=null);if(rows.length)v.push(rows.filter(x=>x/e.q.scale>=.02).length/rows.length)});
      return v.length?v.reduce((a,b)=>a+b,0)/v.length:null};
    const shortWet=t=>{const ss=fine.filter(s=>covers(s,t));if(!ss.length)return null;
      return ss.filter(s=>[t-36e5,t,t+36e5].some(x=>(precip(s,x)||0)>=.005)).length/ss.length};
    const tyName=["rain","snow","sleet","freezing rain"],tyIcon=["🌧️","🌨️","🧊","🧊"];
    const local=(t,o)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,...o}).format(new Date(t));
    const A0=(dets[0]||{}).A||{},isDay=t=>A0.lat!=null?sunUp(A0.lat,A0.lon,+t):(()=>{const hr=+local(t,{hour:"numeric",hour12:false})%24;return hr>=7&&hr<17})();
    const dir=d=>d==null?"":["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"][Math.round(d/22.5)%16];
    const rows=[];
    for(let k=0;k<N;k++){const t=H0+k*36e5,s=F.src(t),V=v=>F.val(v,t);
      // past the hourly models' reach, every number is the middle of all the global models (the same ones the day cards use)
      const T=V("t2m");if(T==null)continue;
      const Td=V("d2m"),W=V("wind"),G=V("gust"),C=V("tcc"),P=s?precip(s,t):med(F.glob.map(g=>precip(g,t))),ws=s||F.glob[0],wd=(()=>{const i=ws.hrs.findIndex(x=>x>=t);return ws.v.wdir&&i>=0?ws.v.wdir[i]:null})();
      const ty=(()=>{if(!s||!s.v.ty)return T!=null&&T<=33?1:0;const i=s.hrs.findIndex(x=>x>=t);const v=i>=0?s.v.ty[i]:null;return v==null?(T!=null&&T<=33?1:0):v})();
      const ec=ensChance(t),sw=k<18?shortWet(t):null;let ch=ec!=null&&sw!=null?(ec+sw)/2:ec!=null?ec:sw!=null?sw:((P||0)>=.01?.7:0);
      if((P||0)>=.02)ch=Math.max(ch,.6);ch=Math.round(ch*20)*5;
      const RH=T!=null&&Td!=null?Math.round(100*Math.exp(17.625*((Td-32)/1.8)/(243.04+(Td-32)/1.8))/Math.exp(17.625*((T-32)/1.8)/(243.04+(T-32)/1.8))):null;
      const feels=T==null?null:T<=50&&W>3?35.74+.6215*T-35.75*W**.16+.4275*T*W**.16:T>=80&&RH!=null?(-42.379+2.04901523*T+10.14333127*RH-.22475541*T*RH-.00683783*T*T-.05481717*RH*RH+.00122874*T*T*RH+.00085282*T*RH*RH-.00000199*T*T*RH*RH):T;
      const sure=(P||0)>=.01&&ch>=40,wet=sure||ch>=50,day=isDay(t);   // the words follow the chance and the amount together: never "Clear" next to 100%
      const cond=wet?`${P>=.3?"Heavy":(P||0)<.1?"Light":""} ${tyName[ty]||"rain"}${!sure&&ch<70?" possible":""}`.trim():C==null?"—":C<15?(day?"Sunny":"Clear"):C<40?(day?"Mostly sunny":"Mostly clear"):C<70?"Partly cloudy":C<90?"Mostly cloudy":"Cloudy";
      const icon=wet?(tyIcon[ty]||"🌧️"):C==null?"":C<15?(day?"☀️":"🌙"):C<40?(day?"🌤️":"🌙"):C<70?"⛅":C<90?"🌥️":"☁️";
      rows.push({t,T,Td,W,G,C,P,wd,ch,RH,feels,cond:cond[0].toUpperCase()+cond.slice(1),icon,src:s?`${s.name} ${s.init||""}`.trim():`the middle of ${F.glob.length} models`})}
    if(rows.length<6)return null;
    const ts=rows.map(r=>r.T);
    const ns="http://www.w3.org/2000/svg",el=(n,a,txt)=>{const e=document.createElementNS(ns,n);for(const k in a)e.setAttribute(k,a[k]);if(txt!=null)e.textContent=txt;return e};
    // New look: the bigger graph from the Final mockup (shaded temperature line, bubbles every 6 hours, rounded chance bars, day lines)
    let graph;{
      const ph=isPhone(),side=!ph&&innerWidth>=1100,W2=ph?344:side?700:1000,H2=ph?210:side?440:230,L2=ph?28:40,R2=ph?14:16,T2=30,B2=28,pw2=W2-L2-R2,ph2=H2-T2-B2,n=rows.length,X2=i=>L2+pw2*(i+.5)/n,bw=Math.max(4,pw2/n*.62);
      let lo2=Math.floor((Math.min(...ts)-3)/10)*10,hi2=Math.ceil((Math.max(...ts)+3)/10)*10;if(hi2-lo2<20)hi2=lo2+20;
      const Y2=v=>T2+(hi2-v)/(hi2-lo2)*ph2*.78,base=T2+ph2;
      const g=el("svg",{viewBox:`0 0 ${W2} ${H2}`,class:"hr-graph nl-hrsvg",role:"img","aria-label":"Temperature and chance of precipitation for the next 48 hours"});
      for(let v=lo2;v<=hi2;v+=10){g.append(el("line",{x1:L2,x2:W2-R2,y1:Y2(v),y2:Y2(v),stroke:"currentColor",opacity:.08}));g.append(el("text",{x:L2-8,y:Y2(v)+4,"text-anchor":"end","font-size":11,fill:"currentColor",opacity:.55},v+"°"))}
      rows.forEach((r,i)=>{const hr=+local(r.t,{hour:"numeric",hourCycle:"h23"});
        if(i>0&&hr===0){g.append(el("line",{x1:X2(i)-pw2/n/2,x2:X2(i)-pw2/n/2,y1:T2-10,y2:base,stroke:"currentColor",opacity:.35,"stroke-dasharray":"3 4"}));
          g.append(el("text",{x:X2(i)-pw2/n/2+6,y:T2-14,"font-size":12,"font-weight":700,fill:"currentColor",opacity:.75},local(r.t,{weekday:"long"})))}
        const bh=Math.max(4,ph2*.42*r.ch/100);g.append(el("rect",{x:X2(i)-bw/2,y:base-bh,width:bw,height:bh,rx:Math.min(4,bw/2),fill:"#6f9fd8",opacity:r.ch>=30?.85:.3}));
        if(r.ch>=50&&(ph?i%6===(rows[0].ch>=50?0:3):i===0||rows[i-1].ch<r.ch||i%2===0))g.append(el("text",{x:X2(i),y:base-bh-5,"text-anchor":"middle","font-size":10,"font-weight":700,fill:"currentColor",opacity:.8},r.ch+"%"));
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
        h("span",{class:"hr-ic"},[wxi(r.icon)]),h("span",{class:"hr-cond",text:r.cond}),
        h("span",{class:"hr-t",text:Math.round(r.T)+"°"}),
        h("span",{class:"hr-feel",text:r.feels!=null&&Math.abs(r.feels-r.T)>=2?`Feels ${Math.round(r.feels)}°`:""}),
        h("span",{class:"hr-ch"+(r.ch>=50?" hi":""),text:(r.ch<5?"<5":r.ch)+"%"}),
        h("span",{class:"hr-w",text:r.W==null?"":r.W<1?"Calm":`${dir(r.wd)} ${Math.round(r.W)} mph`})]);
      list.append(row,det);if(i>=12)det.classList.add("hr-more")});
    const sec=h("section",{class:"wk hourly",id:"hourly"},[h("h2",{text:"Hourly"}),h("p",{class:"note",text:"Hour by hour from the newest model that covers each hour. Temperatures follow the highs and lows of CommunicateWeather One where it covers the day. The chance of precipitation comes from about 150 ensemble runs (and the HRRR and RRFS for the first 18 hours). Tap an hour for more."}),h("div",{class:"hr-two"},[graph,h("div",{},[list,h("button",{class:"hv-open",text:`All ${rows.length} hours →`,onclick:openHourly})])])]);
    sec._rows=rows;graph.addEventListener("click",openHourly);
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
        h("div",{class:"hv-top"},[h("b",{text:local(r.t,{hour:"numeric"})}),h("span",{class:"hv-ic","aria-hidden":"true"},[wxi(r.icon)]),h("span",{class:"hv-sky",text:[r.cond,w].filter(Boolean).join(" · ")}),
          h("span",{class:"hv-t",text:Math.round(r.T)+"°"}),h("span",{class:"hv-p"+(r.ch>=50?" hi":""),text:pc})]),
        h("div",{class:"hv-det"},[["Feels",r.feels==null?"–":Math.round(r.feels)+"°"],["Gusts",r.G==null?"–":Math.round(r.G)+" mph"],["Clouds",r.C==null?"–":Math.round(r.C)+"%"],
          ["Dew pt",r.Td==null?"–":Math.round(r.Td)+"°"],["Humid",r.RH==null?"–":r.RH+"%"],["Precip",r.P==null?"–":(r.P<.005?"0":r.P.toFixed(2))+" in"]].map(([k,v])=>h("span",{},[k+" ",h("b",{text:v})]))),
        h("span",{class:"hv-src",text:`From ${/^the /.test(r.src)?"":"the "}${r.src} · tap again to close`})]);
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
    // the daily numbers are the shared ones (FC in app.js), so Home and this page can't disagree
    const now=Date.now(),days=FC.days(dets,hrly,tz),D=Object.fromEntries(days.map(d=>[d.key,d]));
    // ensembles: per member daily totals and highs
    ens.forEach(e=>{const run0=(()=>{const t=e.m.ensmeteo.tag;return Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10))})();
      const acc=(X,mul)=>{if(!X||!X.ap[e.id])return null;const out={};X.ap[e.id].forEach((row,mi)=>{row.forEach((v,i)=>{const f=X.hours[i];if(!f||v==null||run0+f*3600e3<=now)return;const k=dayKey(run0+(f-3)*3600e3,tz);if(!D[k])return;((out[k]=out[k]||{})[mi]=((out[k]||{})[mi]||0)+v/X.scale)})});return out};
      const q=acc(e.q),s=acc(e.s);
      if(q)Object.entries(q).forEach(([k,o])=>D[k].eq.push(...Object.values(o)));if(s)Object.entries(s).forEach(([k,o])=>D[k].es.push(...Object.values(o)));
      if(e.t&&e.t.ap[e.id]){const per={};e.t.ap[e.id].forEach((row,mi)=>row.forEach((v,i)=>{if(v==null||run0+e.t.hours[i]*3600e3<=now)return;const k=dayKey(run0+e.t.hours[i]*3600e3,tz);if(!D[k])return;const o=per[k]||(per[k]={});o[mi]=Math.max(o[mi]??-999,v/e.t.scale)}));
        Object.entries(per).forEach(([k,o])=>D[k].et.push(...Object.values(o)))}});
    // the snow the week sentence talks about is the ensemble middle, the same number the day cards show
    days.forEach(d=>{if(d.es.length>=20)d.snE=pct(d.es,.5)});
    // turn each day into words
    const outdoor=[];
    const LOS=days.slice(0,7).map(d=>d.lo).filter(v=>v!=null),HIS=days.slice(0,7).map(d=>d.hi).filter(v=>v!=null),wkLo=Math.min(...LOS,...HIS),wkHi=Math.max(...HIS),at=v=>(v-wkLo)/Math.max(1,wkHi-wkLo)*100,
      warm=v=>[[20,"#9db4ff"],[32,"#8fd0ff"],[45,"#8fe3dc"],[55,"#b9e59a"],[65,"#ffe27a"],[75,"#ffc061"],[90,"#ff8f6b"]].reduce((a,c)=>Math.abs(c[0]-v)<Math.abs(a[0]-v)?c:a)[1],
      bar=(lo,hi)=>{const a=lo==null?hi:Math.min(lo,hi),b=lo==null?hi:Math.max(lo,hi);return h("div",{class:"dbar","aria-hidden":"true"},[h("i",{style:`--l:${at(a)}%;--w:${at(b)-at(a)}%;background:linear-gradient(90deg,${warm(a)},${warm((a+b)/2)},${warm(b)})`},[lo==null?null:h("span",{text:Math.round(a)+"°"}),h("span",{text:Math.round(b)+"°"})])])};   // the week's range, for the bar on each day
    const cards=days.map((d,di)=>{const x=d,dd=d.use;if(!dd.length)return null;
      const hi=d.hi,lo=d.lo,hiR=[Math.min(...dd.map(z=>z.hi)),Math.max(...dd.map(z=>z.hi))];
      const q=d.q,sv=dd.filter(z=>z.s!=null),sn=d.sn,zr=med(dd.map(z=>z.z||0)),cl=med(dd.map(z=>z.c).filter(v=>v!=null));
      const ne=x.eq.length,chance=ne?x.eq.filter(v=>v>=FC.WET).length/ne:(dd.filter(z=>z.q>=FC.WET).length/dd.length),
        q10=ne?pct(x.eq,.1):Math.min(...dd.map(z=>z.q)),q90=ne?pct(x.eq,.9):Math.max(...dd.map(z=>z.q)),q50=ne?pct(x.eq,.5):q;
      const ns=x.es.length;
      const s1=ns?x.es.filter(v=>v>=1).length/ns:(sv.length?sv.filter(z=>z.s>=1).length/sv.length:0),s10=ns?pct(x.es,.1):null,s50=ns?pct(x.es,.5):sn,s90=ns?pct(x.es,.9):(sv.length?Math.max(...sv.map(z=>z.s)):null);
      const tSpread=x.et.length?pct(x.et,.9)-pct(x.et,.1):(hiR[1]-hiR[0]);
      // what kind of day
      const cold=hi<=34,snowy=(s50!=null&&s50>=.5)||(sn!=null&&sn>=.5)||s1>=.3,icy=zr>=.05,wet=chance>=.3;                 // icon and words come from the same chance and amount
      let icon="☀️",kind="Mostly sunny";if(cl!=null&&cl>70)[icon,kind]=["☁️","Cloudy"];else if(cl!=null&&cl>35)[icon,kind]=["⛅","Partly cloudy"];
      if(wet){if(icy)[icon,kind]=["🧊","Ice possible"];else if(snowy&&q>0&&sn!=null&&sn/10>=q*.6)[icon,kind]=["❄️",chance>=.7?"Snow":"Snow possible"];else if(snowy)[icon,kind]=["🌨️",chance>=.7?"Rain and snow":"Rain or snow possible"];else if(cold)[icon,kind]=["🌨️",chance>=.7?"Light snow":"Light snow possible"];else[icon,kind]=chance>=.7?["🌧️",Math.max(q,q50)>=.1?"Rain":"Light rain"]:["🌦️","Showers possible"]}
      d.view={kind,wet,snowy,icy,chance,q50,q90,s50,s90,s1,zr};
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
        h("div",{class:"dmain"},[h("span",{class:"dico","aria-hidden":"true"},[wxi(icon)]),h("div",{},[h("div",{class:"dkind",text:kind}),h("div",{class:"dtemp",title:`High ${Math.round(hi)}°, then ${lo==null?"":Math.round(lo)+"° "}low ${di===0?"tonight":d.label.replace(/^Tomorrow$/,"tomorrow")+" night"}`},[h("b",{class:"hi",text:Math.round(hi)+"°"}),h("span",{text:" / "}),h("b",{class:"lo",text:lo==null?"–":Math.round(lo)+"°"}),h("small",{class:"dlo",text:di===0?" low tonight":" low "+(di===1?"tomorrow":d.label)+" night"})])]),
          h("span",{class:"drain",text:chance>=.1?Math.round(chance*100)+"%":"Dry",title:"Chance of rain or snow"}),bar(lo,hi),
          h("button",{class:"dmore",type:"button","aria-expanded":"false","aria-label":"Details for "+d.label,text:"▾"})]),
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
    const say=FC.sentence(days,tz);
    const head=h("section",{class:"wk fc-head"},[h("h2",{text:"The next 7 days"}),
      h("p",{class:"wkline",text:say||`About ${r2(wq)} in of rain and melted snow this week${ws>=.5?`, with around ${r1(ws)} in of snow`:""}.`}),
      a.place?h("p",{class:"note fc-src",text:`Model numbers from the nearest airport with model data, ${a.apn} (${a.id}). Alerts are for ${a.n} itself.`}):null]);
    const trendEl=trend.length?h("section",{class:"wk fc-trend"},[h("h3",{text:"Trend since the previous ensemble run"}),h("ul",{class:"trend"},trend),h("p",{class:"note",text:"Each line compares the older run with the newest one. A steady trend over several runs matters more than one jump."})]):null;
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
    const banner=alerts.length?h("div",{class:"wxalert "+(alerts.some(a=>a.lvl==="ice")?"hi":"")},[h("b",{text:alerts.some(a=>a.lvl==="ice")?"Ice possible this week":"Snow possible this week"}),
      h("ul",{},alerts.map(a=>h("li",{text:a.t}))),h("p",{class:"note",text:"This is a model outlook, not an official warning. Official National Weather Service alerts are shown above."})]):null;
    // official National Weather Service: what it's doing at the airport right now, and any watches or warnings for the town
    const apo0=(M&&M.ap?Object.values(M.ap).flatMap(s=>s.airports):[]).find(x=>x.id===ap),apo=apo0&&{...apo0,tz,...(a.place?{n:a.n,lat:a.lat,lon:a.lon,place:a.place}:{})};
    const nws=apo?officialBox({...apo,tz}):null,afd=apo&&typeof afdBox==="function"?h("div",{class:"fc-nwswrap"},[afdBox({...apo,tz})]):null;
    let hourly=null;try{hourly=hourlyBox(dets,ens,tz,hrly||[])}catch(e){console.warn("hourly forecast:",e)}
    const dg=h("div",{class:"dgrid"},cards.filter(Boolean).slice(0,7));dg.addEventListener("click",e=>{const c=e.target.closest(".dcard");if(!c||e.target.closest("p"))return;const o=c.classList.toggle("nl-open");c.querySelector(".dmore").setAttribute("aria-expanded",String(o))});
    let plans=null;try{plans=outdoorBox(outdoor.slice(0,7))}catch(e){console.warn("outdoor plans:",e)}
    let story=null,tlb=null,sdb=null;const safe=(n,f)=>{try{return f()}catch(e){console.warn(n,e);return null}};
    story=safe("timeline:",()=>precipStory(dets,hrly||[]));if(story&&story.dry)story.but=days.find(d=>d.view&&d.view.chance>=.4&&d.ms<story.until);tlb=story&&safe("timeline:",()=>timelineBox(story,a,tz));
    const slug=a.n.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,""),co=safe("share card:",()=>cardFacts(a,days,story,tz));CARD=co&&{o:co,a,tz,name:"forecast-"+slug};
    const od=safe("snow day:",()=>snowDayOdds(a,ens,dets,hrly||[],tz));
    if(od)sdb=snowDayBox(od,a,()=>sharePanel(shp,{town:a.n,date:od.day.replace(/^(\w{3})\w*, (\w{3})\w*/,"$1, $2"),head:"Snow day chance",big:od.any+"%",sub:["delay or closing",`${od.closed}% closed`,`${od.delay}% delay`],lines:[od.word+".",...od.why.slice(0,2),"Just for fun. Your school makes the call."],foot:"What's your snow day chance?"},a,tz,"snow-day-"+slug));
    // two cards that fetch their own data and stay hidden when there is nothing to say
    const n2b=h("section",{class:"wk ptl n2",id:"next2",hidden:true}),wrb=h("section",{class:"wk ptl wr",id:"why",hidden:true});
    next2(n2b,a,apo,dets,hrly||[],tz).then(()=>glossify(n2b)).catch(e=>console.warn("next 2 hours:",e));whyRain(wrb,a,dets,tz).catch(e=>console.warn("why rain:",e));
    const go=(href,t,d)=>h("a",{class:"wk fgo",href},[h("b",{text:t}),h("span",{text:d})]),fold=(t,d,kids)=>h("details",{class:"fc-more"},[h("summary",{},[h("b",{text:t}),h("span",{text:d})]),...kids]);
    if(nws)nws.append(n2b);
    return{
      today:[nws,banner,h("div",{id:"next18",hidden:true}),nws?null:n2b,tlb,wrb,sdb],
      hourly:[hourly],
      week:[head,dg],
      plans:[plans],
      models:[h("div",{id:"changed",hidden:true}),fold("Do the models agree?","Every model's high, low and rain side by side",[h("section",{class:"wk fc-agree"},[strip,strip?h("details",{class:"ag-num"},[h("summary",{text:"Model by model numbers for the week"}),tbl]):tbl,
        dets.some(d=>!whole.includes(d.m.name))?h("p",{class:"note",text:"Greyed rows don't reach the end of the week (a run still coming in, or a model that only runs a few days), so their totals are short and they're left out of the week numbers."}):null,
        dets.some(d=>d.older)?h("p",{class:"note",text:"A run time next to a model means its newest run is still coming in, so this uses its last complete run."}):null,h("p",{class:"note",text:"The 7 days take highs and lows from CommunicateWeather One while its trained days reach (today and tomorrow), then from the middle of the models less their usual miss here. The rows here use each model's own 6-hour values, so true extremes can be a degree or two beyond these."}),
        h("p",{class:"note",text:ensNote+" Values are for the nearest model grid point, not a station observation."})])]),
        trendEl?fold("Trend since the previous ensemble run","Older run against newest, in numbers",[trendEl]):null,afd,
        h("div",{class:"fgos"},[go(`meteograms.html#${dets[0].m.id}/${ap}/mmq`,"Meteograms for "+a.n,"Hour by hour from any model"),go("accuracy.html","Which model has been right?","Every model scored against real airport readings"),go("learn.html#ensembles","How confidence works","What the ensembles are and why they matter")])]}}
  addEventListener("hashchange",()=>{if(/change/.test(location.hash))pickAt(true)});
  const p0=noPlace(),ask=/change/.test(location.hash);
  if(!ap){if(p0&&!TOWN){pickAt(ask);none(p0)}else{town.hidden=true;box.replaceChildren(h("p",{class:"note",text:"Pick your town above to see its week."}))}return}
  pickAt(ask);run();
}
// ---------------------------------------------------------------- Rain, snow and ice timeline
const PT=[["Rain","#3cbf3c","#06240a"],["Snow","#2467c9","#fff"],["Sleet","#8a4fc4","#fff"],["Freezing rain","#d8438f","#fff"]];
const PTD=["#3cbf3c","#4a93ec","#a673dc","#ec6aad"];   // the same types on the dark picture cards
const inTxt=v=>v<.05?"0":v<10?v.toFixed(1):String(Math.round(v)),waterTxt=v=>v<.005?"0":v.toFixed(2);
// The next spell of rain, snow or ice, hour by hour, from one hourly model (never two spliced together).
// A model whose hours stop in the middle of the spell gives way to one that sees the end of it.
function precipStory(dets,hrly){
  const now=Date.now(),read=s=>{const V=s.v;if(!V.p1)return null;let ty=0;const hrs=[];
    // the HRRR goes to 3-hour steps after hour 18: p1 is only the last hour of the step there, so the rain comes from the running total, shared out evenly like snow and ice
    s.hrs.forEach((t,i)=>{const g=i>0?Math.round((t-s.hrs[i-1])/36e5):1;if(t<=now||g>3)return;const Q=V.qpft,p=g>1?Q&&Q[i]!=null&&Q[i-1]!=null?Math.max(0,Q[i]-Q[i-1])/g:null:V.p1[i];if(p==null)return;const T=V.t2m?V.t2m[i]:null;
      const k=V.ty&&V.ty[i]!=null?V.ty[i]:null;ty=k??(p>=.005&&hrs.length&&hrs[hrs.length-1].p>=.005?ty:T!=null&&T<=33?1:0);
      const step=(k,a=V[k])=>a&&a[i]!=null&&i>0&&a[i-1]!=null?Math.max(0,a[i]-a[i-1])/g:0;
      for(let n=g-1;n>=0;n--)if(t-n*36e5>now)hrs.push({t:t-n*36e5,p,ty,s:step("snow"),z:step("zr"),T})});
    // spells: wet hours no more than 3 dry hours apart; the first one worth talking about
    if(!hrs.length)return null;const last=hrs[hrs.length-1].t;let ev=null;for(let i=0;i<hrs.length&&!(ev&&ev.done);i++){if(hrs[i].p<.005)continue;let j=i;for(let k=i+1;k<hrs.length&&k-j<=3;k++)if(hrs[k].p>=.005)j=k;
      const H=hrs.slice(i,j+1),q=H.reduce((a,x)=>a+x.p,0),sn=H.reduce((a,x)=>a+x.s,0),z=H.reduce((a,x)=>a+x.z,0);
      if(q>=.03||sn>=.2||z>=.01)ev={done:true,s,H,q,sn,z,t0:H[0].t-36e5,t1:H[H.length-1].t,cut:last-H[H.length-1].t<2*36e5};i=j}
    return{s,hrs,ev,last}};
  const R=FC.hours(dets,hrly).fine.map(read).filter(r=>r&&r.hrs.length>=6);if(!R.length)return null;
  const pick=R.find(r=>r.ev&&!r.ev.cut)||R.filter(r=>r.ev).sort((a,b)=>b.last-a.last)[0];
  if(!pick)return{dry:true,trace:R.some(r=>r.hrs.some(x=>x.p>=.005)),until:Math.max(...R.map(r=>r.last)),src:R.reduce((a,b)=>b.last>a.last?b:a).s};
  const seg=(H)=>{const L=[];H.forEach(x=>{const k=x.p>=.005?x.ty:-1,l=L[L.length-1];if(l&&l.k===k)l.b=x.t;else L.push({k,a:x.t-36e5,b:x.t})});return L};
  // the changes worth saying out loud: skip dry gaps, and one-hour flickers when the spell is long
  const talk=ev=>{let L=seg(ev.H).filter(x=>x.k>=0);if(ev.H.length>6&&L.length>2)L=L.filter((x,i)=>x.b-x.a>36e5||i===0);const o=[];L.forEach(x=>{const l=o[o.length-1];if(l&&l.k===x.k)l.b=x.b;else o.push({...x})});return o};
  const ev=pick.ev,other=R.find(r=>r.s.name!==pick.s.name&&r.last>=Math.min(ev.t1,ev.t0+6*36e5)&&r.hrs[0].t<=ev.t0+2*36e5);
  return{...ev,src:pick.s,hrs:pick.hrs,seg,talk:talk(ev),other:other?{src:other.s,ev:other.ev,talk:other.ev?talk(other.ev):[]}:null}}
function storyWords(S,tz){
  const now=Date.now(),day=t=>FC.dayKey(t,tz),clock=t=>new Intl.DateTimeFormat("en-US",{timeZone:tz,hour:"numeric"}).format(new Date(t));
  // the weekday is only said when the hour alone could be misread (more than 14 hours away)
  const at=t=>clock(t)+(t-now>14*36e5&&day(t)!==day(now)?" "+new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"long"}).format(new Date(t)):"");
  if(S.dry)return{at,clock,say:S.but?`The newest hourly model ${S.trace?"shows no more than a trace":"stays dry"} through ${at(S.until)}, but the full set of model runs puts the chance of ${S.but.view.snowy||/snow/i.test(S.but.view.kind)?"snow":"rain"} ${S.but.i===0?"today":S.but.i===1?"tomorrow":"on "+S.but.label} at ${Math.round(S.but.view.chance*100)}%.`:`${S.trace?"No more than a trace of rain or snow":"No rain, snow or ice"} through ${at(S.until)}.`};
  const L=S.talk,nm=k=>PT[k][0].toLowerCase(),on=S.t0<=now+36e5,cap=t=>t[0].toUpperCase()+t.slice(1),end=S.cut?"":at(S.t1),after=`is still falling at ${at(S.t1)}, as far as this model goes`;
  if(L.length===1)return{at,clock,say:cap(on?`${nm(L[0].k)} ${S.cut?after:"ends by "+end}.`:`${nm(L[0].k)} from ${at(S.t0)}${S.cut?", and it "+after:" to "+end}.`)};
  const mid=L.slice(1,4).map((x,i)=>`${i===0?"changes":"then"} to ${nm(x.k)} around ${at(x.a)}`).join(", ");
  return{at,clock,say:cap(`${nm(L[0].k)}${on?"":" starts around "+at(S.t0)+","} ${mid}${S.cut?`${L.length>2?",":""} and ${after}`:`${L.length>2?",":""} and ends by ${end}`}.`)}}
// what part of the clock the bar covers: the spell with a little dry time around it
function storySpan(S){const now=Math.floor(Date.now()/36e5)*36e5,f=S.hrs[0].t-36e5,a=S.t0-now<=6*36e5?Math.max(f,now):S.t0-2*36e5,len=S.t1-a;
  const b=Math.min(S.hrs[S.hrs.length-1].t,Math.max(S.t1+(S.cut?0:Math.max(2*36e5,len*.2)),a+8*36e5));return{a,b:a+Math.ceil((b-a)/36e5)*36e5>S.hrs[S.hrs.length-1].t?S.hrs[S.hrs.length-1].t:a+Math.ceil((b-a)/36e5)*36e5}}
const storyTicks=(S,a,b)=>{const n=(b-a)/36e5,st=n<=10?2:n<=16?3:n<=30?6:12,m=[a];for(let t=a+st*36e5;t<=b-st*18e5;t+=st*36e5)m.push(t);m.push(b);return m};
function timelineBox(S,a,tz){
  if(!S)return null;const W=storyWords(S,tz),date=new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"long",month:"long",day:"numeric"}).format(new Date(S.dry?Date.now():S.t0));
  const head=[h("h3",{text:"Rain, snow and ice timeline"}),h("p",{class:"ptl-sub",text:`${a.n} · ${S.dry?"next "+Math.round((S.until-Date.now())/36e5)+" hours":date}`})];
  if(S.dry)return h("section",{class:"wk ptl ptl-none"},[...head,h("p",{class:"ptl-say",text:W.say})]);
  const{a:t0,b:t1}=storySpan(S),pos=t=>(t-t0)/(t1-t0)*100,segs=S.seg(S.hrs.filter(x=>x.t>t0&&x.t<=t1));
  const bar=h("div",{class:"ptl-bar",role:"img","aria-label":W.say},segs.map(x=>{const w=pos(x.b)-pos(x.a),n=x.k<0?"Dry":PT[x.k][0];
    return h("div",{class:x.k<0?"dry":"",style:`flex:${(x.b-x.a)/36e5} 1 0;`+(x.k<0?"":`background:${PT[x.k][1]};color:${PT[x.k][2]}`),title:`${n}, ${W.clock(x.a)} to ${W.clock(x.b)}`},w>=(n.length>6?26:13)?[h("span",{text:n})]:[])}));
  const M=storyTicks(S,t0,t1),tk=h("div",{class:"ptl-tk"},M.map((t,i)=>{const e=h("span",{text:i===0&&t<=Date.now()?"Now":W.clock(t)});e.style.left=pos(t)+"%";return e}));
  // four facts
  const snow=S.sn>=.1,L=S.talk,ch=L.slice(1).find(x=>x.k===1)||L[1],mx=S.H.reduce((x,y)=>y.p>x.p?y:x),facts=[];
  if(ch)facts.push([`Changes to ${PT[ch.k][0].toLowerCase()}`,W.at(ch.a)]);else facts.push(S.t0<=Date.now()+36e5?["Going on now",PT[L[0].k][0]]:["Starts",W.at(S.t0)]);
  facts.push(["Heaviest",W.clock(mx.t-36e5).replace(/ (AM|PM)$/,(m,x)=>W.clock(mx.t).endsWith(x)?"":m)+" to "+W.clock(mx.t)]);
  const six=S.hrs.find(x=>x.t>S.t0&&x.t<S.t1&&FC.hourOf(x.t,tz)===6),by6=six?S.H.filter(x=>x.t<=six.t).reduce((n,x)=>n+x.s,0):0;
  if(snow&&six&&by6>=.1)facts.push([`Snow by ${W.at(six.t)}`,inTxt(by6)+" in"]);else facts.push([S.cut?"Lasts at least":"Lasts",Math.round((S.t1-S.t0)/36e5)+" hours"]);
  facts.push([S.cut?"Total so far":"Total by the end",snow?inTxt(S.sn)+" in of snow":waterTxt(S.q)+" in"]);
  if(S.z>=.01)facts.push(["Ice on trees and roads",waterTxt(S.z)+" in"]);
  // how sure: the other hourly model beside it
  const run=s=>s.init?`${s.name} (${s.init.split(" ")[0]} run)`:s.name,o=S.other;let sure="";
  if(o){if(!o.ev)sure=`The ${run(o.src)} stays dry here, so this could miss.`;
    else{const c2=ch&&o.talk.slice(1).find(x=>x.k===ch.k),d=ch&&c2?Math.round((c2.a-ch.a)/36e5):Math.round((o.ev.t0-S.t0)/36e5),what=ch&&c2?"changes over":"starts",amt=snow&&o.ev.sn<.1?"no snow":snow||o.ev.sn>=.1?`${inTxt(o.ev.sn)} in of snow`:`${waterTxt(o.ev.q)} in`;
      sure=ch&&!c2?`The ${run(o.src)} has no change to ${PT[ch.k][0].toLowerCase()} here and shows ${amt}.`:`The ${run(o.src)} ${what} ${d===0?"at the same time":`${Math.abs(d)} hour${Math.abs(d)>1?"s":""} ${d>0?"later":"earlier"}`} and shows ${amt}.`}}
  else sure="Only one hourly model reaches this far, so the times can still move.";
  return h("section",{class:"wk ptl",id:"timeline"},[...head,h("p",{class:"ptl-say",text:W.say}),bar,tk,
    h("div",{class:"ptl-f"},facts.map(([k,v])=>h("div",{},[h("b",{text:v}),h("span",{text:k})]))),
    h("p",{class:"note",text:`How sure: ${sure} The timeline is the ${run(S.src)}, hour by hour. The 7 days tab uses about 150 ensemble runs, so their amounts can differ.`})])}
// ---------------------------------------------------------------- Snow day chance (just for fun)
// Inches of overnight snow that usually close schools, by state: our own rough guide (the South closes for a dusting, the snow belt doesn't).
const SD_IN={AL:.5,AR:1,AZ:2,CA:3,CO:7,CT:5,DC:2.5,DE:2.5,FL:.3,GA:.6,IA:5,ID:6,IL:5,IN:4,KS:3,KY:2.5,LA:.4,MA:6,MD:2.5,ME:8,MI:6,MN:8,MO:3,MS:.5,MT:9,NC:1.2,ND:9,NE:5,NH:7,NJ:4,NM:3,NV:4,NY:6,OH:4,OK:2,OR:2.5,PA:4,RI:5,SC:.7,SD:7,TN:1.2,TX:.7,UT:7,VA:2,VT:8,WA:2.5,WI:7,WV:4,WY:9,AK:12};
// Weekends, the common holidays, the days around Thanksgiving, winter break and summer. key = "YYYY-MM-DD"
function schoolDay(key){const[y,m,d]=key.split("-").map(Number),wd=new Date(Date.UTC(y,m-1,d)).getUTCDay(),nth=Math.ceil(d/7);
  if(wd===0||wd===6)return false;if(m===12&&d>=23||m===1&&d<=2)return false;if(m===6&&d>=10||m===7||m===8&&d<=20)return false;
  if(wd===1&&(m===1||m===2)&&nth===3)return false;                                             // MLK Day, Presidents' Day
  if(m===9&&wd===1&&nth===1||m===5&&wd===1&&d>=25)return false;                               // Labor Day, Memorial Day
  if(m===11){const th=1+(4-new Date(Date.UTC(y,10,1)).getUTCDay()+7)%7+21;if(d>=th-1&&d<=th+1)return false}
  return true}
function snowDayOdds(a,ens,dets,hrly,tz){
  const now=Date.now(),need=SD_IN[a.st];if(!need)return null;
  // the next school morning, if it's within three days (so Friday evening shows Monday)
  let t6=null,key="";const early=FC.hourOf(now,tz)<9;for(let t=Math.floor(now/36e5)*36e5-9*36e5,n=0;n<96&&t6==null;n++,t+=36e5){const k=FC.dayKey(t,tz);if(FC.hourOf(t,tz)===6&&(t>now||early&&k===FC.dayKey(now,tz))&&schoolDay(k)){t6=t;key=k}}
  if(t6==null)return null;
  const A=t6-12*36e5,B=t6+4*36e5,mem=[];                                                        // 6 PM the evening before to 10 AM
  ens.forEach(e=>{const X=e.s;if(!X||!X.ap[e.id])return;const g=e.m.ensmeteo.tag,r0=Date.UTC(+g.slice(0,4),+g.slice(4,6)-1,+g.slice(6,8),+g.slice(8,10));if(r0+Math.max(...X.hours)*36e5<B)return;
    X.ap[e.id].forEach(row=>{let s=0,n=0;row.forEach((v,i)=>{if(v==null)return;const b=r0+X.hours[i]*36e5,w=i>0?Math.min(6,X.hours[i]-X.hours[i-1]):6,ov=(Math.min(b,B)-Math.max(b-w*36e5,A))/(w*36e5);if(ov>0){s+=v/X.scale*ov;n++}});if(n)mem.push(s)})});
  if(mem.length<20)return null;
  const F=FC.hours(dets,hrly),s=F.src(t6),T=F.val("t2m",t6+36e5)??F.val("t2m",t6),W=F.val("wind",t6),i6=s&&s.v.p1?s.hrs.findIndex(x=>x>=t6):-1,still=i6>=0?s.v.p1[i6]>=.005&&s.v.ty&&s.v.ty[i6]===1:null;
  const zr=(()=>{const g=x=>{const p=x.v.zr&&F.at(x,"zr",Math.max(A,x.hrs[0])),q=x.v.zr&&F.at(x,"zr",B);return p==null||q==null||p===undefined||q===undefined?null:Math.max(0,q-p)};const v=F.fine.concat(F.glob).map(g).filter(x=>x!=null);return v.length?FC.med(v):0})();
  const chill=T!=null&&W>3&&T<=50?35.74+.6215*T-35.75*W**.16+.4275*T*W**.16:T;
  const eff=x=>x*(still?1.2:1)*(T!=null&&T>=35?.55:1)+zr*need*6+(chill!=null&&chill<=-25?need*.8:0);
  const curve=(x,c)=>x<.1?0:Math.min(1,x/(.35*c))/(1+Math.exp(-(x-c)/(.14*c+.1))),mean=v=>v.reduce((p,q)=>p+q,0)/v.length;
  const E=mem.map(eff),closed=Math.round(100*mean(E.map(x=>curve(x,need)))),any=Math.max(closed,Math.min(97,Math.round(100*mean(E.map(x=>curve(x,need*.55))))));
  const med=FC.med(mem);if(any<5&&med<.5)return null;
  const why=[med>=.1?`${inTxt(med)} in of snow overnight, most likely`:"Most runs have no snow overnight"];if(zr>=.02)why.push(`${waterTxt(zr)} in of ice`);
  if(still!=null&&med>=.1)why.push(still?"Still snowing at 6 AM":"Snow done by 6 AM");if(T!=null)why.push(`${Math.round(T)}° at bus time`);if(chill!=null&&chill<=-25)why.push(`Feels like ${Math.round(chill)}°`);
  why.push(need<=1?`A dusting is a big deal in ${a.st}`:`It usually takes about ${Math.round(need)} in to close schools in ${a.st}`);
  const day=new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"long",month:"long",day:"numeric"}).format(new Date(t6));
  if(globalThis.SDBG)console.warn("sd",need,med,FC.pct(mem,.9),zr,T,still,chill);return{any,closed:Math.min(closed,any),delay:any-Math.min(closed,any),why,day,word:any<15?"Set your alarm":any<40?"Don't count on it":any<60?"Could go either way":any<80?"Looking good":"Get the sled ready"}}
function snowDayBox(o,a,share){
  if(!o)return null;const ns="http://www.w3.org/2000/svg",el=(n,at,t)=>{const e=document.createElementNS(ns,n);for(const k in at)e.setAttribute(k,at[k]);if(t!=null)e.textContent=t;return e};
  const g=el("svg",{viewBox:"0 0 150 150",width:150,height:150,role:"img","aria-label":`${o.any}% chance of a delay or closing`}),C=2*Math.PI*62;
  g.append(el("circle",{cx:75,cy:75,r:62,fill:"none",stroke:"#1c3a58","stroke-width":15}),el("circle",{cx:75,cy:75,r:62,fill:"none",stroke:"#f2a900","stroke-width":15,"stroke-linecap":"round","stroke-dasharray":`${(C*o.any/100).toFixed(1)} ${C.toFixed(1)}`,transform:"rotate(-90 75 75)"}),
    el("text",{x:75,y:80,"text-anchor":"middle","font-size":40,"font-weight":700,"font-family":"Barlow Condensed",fill:"#fff"},o.any+"%"),el("text",{x:75,y:99,"text-anchor":"middle","font-size":12.5,fill:"#b9c8d8"},"delay or closing"));
  return h("section",{class:"wk sday",id:"snowday"},[g,h("div",{},[h("h3",{text:"Snow day chance"}),h("p",{class:"ptl-sub",text:`${a.n} · ${o.day}`}),h("p",{class:"ptl-say",text:o.word}),
    h("p",{class:"sday-b",text:`${o.delay}% delay · ${o.closed}% closed · ${100-o.any}% normal day`}),h("div",{class:"sday-w"},o.why.map(t=>h("span",{text:t}))),
    h("p",{class:"note",text:"Just for fun. Your school makes the call. Hidden on weekends, holidays and summer break."}),h("button",{class:"fsb",type:"button",text:"Share my snow day chance",onclick:share})])])}
// ---------------------------------------------------------------- Shareable forecast pictures: square (1080 x 1080) and tall (1080 x 1920)
// What the picture says: the first snow, ice or rain in the next three days, or the weather today when it's dry
function cardFacts(a,days,story,tz){
  const V=days.filter(d=>d.view),nm=d=>d.i===0?"today":d.i===1?"tomorrow":"on "+d.label,date=new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short",month:"short",day:"numeric"}).format(new Date());if(!V.length)return null;
  const p=x=>Math.round(x*100)+"%",near=V.filter(d=>d.i<3),d=near.find(d=>d.view.wet&&(d.view.icy||d.view.snowy&&d.view.s50>=.5||d.view.q50>=.1)),x=d&&d.view,o={town:a.n,date,days:V.slice(0,5).map(d=>({n:d.i===0?"Today":new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short"}).format(new Date(d.ms)),t:`${Math.round(d.hi)}°${d.lo==null?"":" / "+Math.round(d.lo)+"°"}`,k:d.view.kind,c:/ice/i.test(d.view.kind)?"#f29ac6":/snow/i.test(d.view.kind)?"#9cc8f7":/rain|shower/i.test(d.view.kind)?"#9fd4a8":"#ffd98a"}))};
  const inch=v=>v<1?"<1\"":Math.round(v)+'"';
  if(!d){const t=V[0];Object.assign(o,{head:t.view.kind+" "+nm(t),big:Math.round(t.hi)+"°",sub:["high "+nm(t),t.lo==null?"":`low ${Math.round(t.lo)}° ${t.i===0?"tonight":"at night"}`,`${p(t.view.chance)} chance of rain or snow`]})}
  else if(x.snowy&&x.s50>=.5&&!x.icy)Object.assign(o,{head:"Snow "+nm(d),big:inch(x.s50),sub:["most likely",x.s90!=null&&x.s90>x.s50+.5?`up to ${inch(x.s90)} possible`:"",`${p(x.s1)} of model runs show 1" or more`],map:"snow_tot"});
  else if(x.icy)Object.assign(o,{head:"Ice possible "+nm(d),big:waterTxt(x.zr)+'"',sub:["of ice on trees and roads","in the typical model",`${p(x.chance)} chance of rain or snow`],map:"frzr_tot"});
  else Object.assign(o,{head:(x.kind.replace(/ possible$/,"")||"Rain")+" "+nm(d),big:waterTxt(x.q50)+'"',sub:["most likely",x.q90>x.q50+.05?`up to ${waterTxt(x.q90)}" possible`:"",`${p(x.chance)} chance of rain or snow`],map:"qpf_tot"});
  if(d&&story&&!story.dry&&FC.dayKey(story.t0,tz)<=d.key&&FC.dayKey(story.t1,tz)>=d.key)o.story=story;
  o.to=d?d.ms+24*36e5:0;return o}
async function drawCard(o,tall,tz,map){
  const W=1080,H=tall?1920:1080,cv=document.createElement("canvas");cv.width=W;cv.height=H;const c=cv.getContext("2d"),X=tall?70:64;
  try{await Promise.all([document.fonts.load('700 60px "Barlow Condensed"'),document.fonts.load('600 40px "Barlow Condensed"')])}catch(e){}
  const font=(s,w=700)=>{c.font=`${w} ${s}px "Barlow Condensed",Barlow,system-ui,sans-serif`},txt=(t,x,y,s,col,w=700,al="left",max=0)=>{let z=s;font(z,w);while(max&&c.measureText(t).width>max&&z>18)font(z-=2,w);c.textAlign=al;c.fillStyle=col;c.fillText(t,x,y);return z};
  const rr=(x,y,w,ht,r,f)=>{c.beginPath();c.roundRect?c.roundRect(x,y,w,ht,r):c.rect(x,y,w,ht);c.fillStyle=f;c.fill()};
  c.fillStyle="#0a1b30";c.fillRect(0,0,W,H);c.textBaseline="alphabetic";
  const ls=tall?1.95:1.5;c.save();c.translate(X-6,tall?86:50);c.scale(ls,ls);c.strokeStyle="#fff";for(const[f,d,w]of LOGO){const q=new Path2D(d);c.fillStyle=f;c.fill(q);if(w){c.lineWidth=w;c.stroke(q)}}c.restore();
  txt(o.date,W-X,tall?142:96,34,"#cfdbe8",600,"right");
  let y=tall?300:236;txt(o.town.replace(/ (International|Regional|Municipal|Memorial|County|Executive)?( Airport)( \/.*)?$/,"").replace(/ \/.*/,""),X,y,100,"#fff",700,"left",W-2*X);y+=74;txt(o.head,X,y,62,"#f2a900",700,"left",W-2*X);
  // the big number with three short lines beside it
  y+=tall?276:280;const z=txt(o.big,X-6,y,tall?310:300,"#fff",700,"left",560),bw=(font(z),c.measureText(o.big).width),sub=o.sub.filter(Boolean),lh=58;
  sub.forEach((t,i)=>txt(t,X+bw+30,y-8-(sub.length-1-i)*lh,46,"#cfdbe8",600,"left",W-X-(X+bw+30)));
  y+=tall?60:84;
  const tiles=(L,ht)=>{const g=18,w=(W-2*X-g*(L.length-1))/L.length;L.forEach((d,i)=>{const x=X+i*(w+g);rr(x,y,w,ht,26,"#12304c");txt(d.n,x+w/2,y+ht*.27,36,"#cfdbe8",700,"center");txt(d.t,x+w/2,y+ht*.62,54,"#fff",700,"center",w-24);txt(d.k,x+w/2,y+ht*.87,30,d.c,600,"center",w-20)});y+=ht};
  // no map to show (dry week, or the maps didn't load): the week as a list
  const L5=L=>{const ht=Math.min(150,(H-190-y)/L.length-16);L.forEach(d=>{rr(X,y,W-2*X,ht,26,"#12304c");const m=y+ht/2+17;txt(d.n,X+34,m,50,"#fff");txt(d.k,X+200,m-2,42,d.c,600,"left",420);txt(d.t,W-X-34,m,54,"#fff",700,"right");y+=ht+16})};
  if(o.story){const S=o.story,{a:t0,b:t1}=storySpan(S),k=(W-2*X)/(t1-t0),bh=tall?96:120;c.save();c.beginPath();c.roundRect?c.roundRect(X,y,W-2*X,bh,20):c.rect(X,y,W-2*X,bh);c.clip();
    S.seg(S.hrs.filter(q=>q.t>t0&&q.t<=t1)).forEach(q=>{const x=X+(q.a-t0)*k,w=(q.b-q.a)*k;c.fillStyle=q.k<0?"#23425f":PTD[q.k];c.fillRect(x+1.5,y,w-3,bh);const n=q.k<0?"Dry":PT[q.k][0];font(42);if(c.measureText(n).width+30<w)txt(n,x+18,y+bh/2+15,42,q.k<0?"#fff":"#06182e")});c.restore();
    const cl=storyWords(S,tz).clock,M=storyTicks(S,t0,t1);M.forEach((t,i)=>txt(cl(t),X+(t-t0)*k,y+bh+48,36,"#cfdbe8",600,i===0?"left":i===M.length-1?"right":"center"));y+=bh+(tall?84:60)}
  else if(!tall&&o.days)tiles(o.days.slice(0,4),190);
  if(o.lines)o.lines.forEach((t,i)=>txt(t,X,y+44+i*58,42,"#cfdbe8",600,"left",W-2*X));
  if(tall&&o.days&&!map){L5(o.days)}
  else if(tall&&o.days){tiles(o.days.slice(o.story?1:0,o.story?4:3),200);y+=28}
  if(tall&&map){const mw=W-2*X,mh=H-150-y,s=Math.min(mw/map.width,mh/map.height),dw=map.width*s,dh=map.height*s;c.save();c.imageSmoothingQuality="high";c.beginPath();const mx=(W-dw)/2,my=y+(mh-dh)/2;c.roundRect?c.roundRect(mx,my,dw,dh,22):c.rect(mx,my,dw,dh);c.clip();c.drawImage(map,mx,my,dw,dh);c.restore()}
  txt(o.foot||"Get yours free",X,H-(tall?66:46),tall?38:32,"#cfdbe8",600);txt("communicatewx.com",W-X,H-(tall?66:46),tall?66:54,"#f2b230",700,"right");
  return cv}
// the newest total map around the town, for the day on the card, drawn by the interactive map off to the side; none is fine
let cardIm=null;
async function cardMap(a,o){if(!o.map)return null;let box=null;try{const pid=o.map,m=["gfs","ifs"].map(id=>(M.models||[]).find(x=>x.id===id&&x.hp&&x.params.some(p=>p.id===pid))).find(Boolean);if(!m)return null;
    box=h("div",{class:"fc-draw","aria-hidden":"true"});document.body.append(box);await imLoad();const far=/^(AK|HI)$/.test(a.st),opt={model:m.id,map:pid,when:o.to,place:"s_"+a.st.toLowerCase(),...(far?{area:"ak"}:{}),embed:()=>{},fresh:1};
    if(cardIm){document.body.append(cardIm.host);cardIm.map.start(opt)}else cardIm={host:box,map:await window.openInteractive(box,opt,()=>true,()=>"")};
    const u=await cardIm.map.shot();if(!u||cardIm.map.area()!==(far?"ak":""))return null;const im=new Image();im.src=u;await im.decode();return im}catch(e){console.warn("card map:",e.message)}finally{if(cardIm){cardIm.map.stop();cardIm.host.remove()}else if(box)box.remove()}return null}
// The panel under the town name: both pictures, each with one button (share sheet on phones, download elsewhere)
async function sharePanel(box,o,a,tz,name){
  box.hidden=false;box.replaceChildren(h("p",{class:"note",text:"Making your pictures…"}));
  try{const map=await cardMap(a,o),[sq,ta]=[await drawCard(o,false,tz,null),await drawCard(o,true,tz,map)],msg=h("p",{class:"note",role:"status"}),touch=matchMedia("(pointer:coarse)").matches&&navigator.canShare;
    const give=(cv,n)=>cv.toBlob(async b=>{if(!b){msg.textContent="Couldn't make the picture.";return}const f=new File([b],n,{type:"image/png"});
      if(touch&&navigator.canShare({files:[f]})){try{await navigator.share({files:[f]});return}catch(e){if(e&&e.name==="AbortError")return}}
      const l=h("a",{href:URL.createObjectURL(b),download:n});document.body.append(l);l.click();l.remove();setTimeout(()=>URL.revokeObjectURL(l.href),4000);msg.textContent="Saved. Look in your downloads."},"image/png");
    const one=(cv,t,n)=>{cv.setAttribute("role","img");cv.setAttribute("aria-label",`${o.town}: ${o.head}, ${o.big}`);return h("figure",{},[cv,h("button",{class:"fsb",type:"button",text:(touch?"Share ":"Save ")+t,onclick(){give(cv,n)}})])};
    box.replaceChildren(h("div",{class:"fshare-h"},[h("h3",{text:"Share this forecast"}),h("button",{class:"fsb fshare-x",type:"button",text:"Close",onclick(){box.hidden=true}})]),h("div",{class:"fshare-r"},[one(sq,"square",name+"-post.png"),one(ta,"tall (stories)",name+"-story.png")]),msg);
    box.scrollIntoView({block:"nearest",behavior:"smooth"})}
  catch(e){console.warn("share picture:",e);box.replaceChildren(h("p",{class:"note",text:"Couldn't make the picture. Try again in a minute."}))}}
// ---------------------------------------------------------------- Next 2 hours: the radar moved ahead for the first hour, the newest hourly model after it
const N0Q_PAL="85718f85728f86738d87758b87768b887789897987897a878a7b858b7d848b7e848c7f828d81808d82808e837e8f847c8f857c90877b918879918979928b77938d759691539894579b975b9d9a60a09d64a3a068a5a36da8a671aaa976adac7ab0af7eb2b283b7b88cbabb90bdbe94bfc199c2c49dc4c7a2c7caa6cacdaaccd0afd2d4b4cfd2b4c9ccb4c6c9b4c3c7b4c0c4b4bdc1b4b9beb4b6bbb4b3b9b4b0b6b4adb3b4aab0b4a4abb4a0a8b49da5b49aa2b497a0b4949db4919ab4949bb59098b48c95b38892b2808cb07c89af7886ae7483ac7080ab6c7daa6779a96376a85f73a75b70a6576da44f67a24b64a14761a0435e9f415b9e4361a24568a6486faa4a76ae4d7db24f84b6518bbb5699c3599fc75ba6cb5eadcf60b4d462bbd865c2dc67c9e06ad0e46fd6e868d6d759d6b352d6a24bd69043d67e3cd66d35d65b11d51811d11710cd1710c81610";
// Four radar pictures (now, 10, 20 and 30 minutes ago) around the town, as dBZ on a 256 x 256 grid of about half a mile
async function radarAround(lat,lon){
  const RT="https://iem.weather.im/",Z=7,N=2**Z,x=(lon+180)/360*N*256,y=(1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*N*256,x0=Math.floor(x)-128,y0=Math.floor(y)-128;
  const meta=await fetch(`${RT}data/gis/images/4326/USCOMP/n0q_0.json?t=${Math.floor(Date.now()/6e4)}`).then(r=>r.json()),valid=Date.parse(meta.meta.valid);
  if(!(Date.now()-valid<25*6e4))throw new Error("radar is late");
  const pal=new Map();for(let i=0;i*6<N0Q_PAL.length;i++)pal.set(parseInt(N0Q_PAL.substr(i*6,6),16),-32+i*.5);const top=-32+N0Q_PAL.length/12;
  const frames=await Promise.all([0,10,20,30].map(async m=>{const cv=document.createElement("canvas");cv.width=cv.height=256;const c=cv.getContext("2d",{willReadFrequently:true}),job=[];
    for(let i=Math.floor(x0/256);i<=Math.floor((x0+255)/256);i++)for(let j=Math.floor(y0/256);j<=Math.floor((y0+255)/256);j++)
      job.push(fetch(`${RT}cache/tile.py/1.0.0/nexrad-n0q-900913${m?`-m${m}m`:""}/${Z}/${i}/${j}.png?t=${Math.floor(Date.now()/3e5)}`).then(r=>{if(!r.ok)throw new Error(r.status);return r.blob()}).then(b=>createImageBitmap(b)).then(im=>c.drawImage(im,i*256-x0,j*256-y0)));
    await Promise.all(job);const d=c.getImageData(0,0,256,256).data,o=new Float32Array(65536);
    for(let k=0;k<65536;k++){if(d[k*4+3]<128){o[k]=-32;continue}const v=pal.get(d[k*4]<<16|d[k*4+1]<<8|d[k*4+2]);o[k]=v??top}       // past the end of the table is hail-size echo
    return o}));
  return{valid,frames,mpp:40075/(N*256)*Math.cos(lat*Math.PI/180)}}
// How the rain or snow moved in the last 20 to 30 minutes: the shift that lines the older picture up best with the newest one
function radarMotion(F,mpp){
  const half=(f)=>{const o=new Uint8Array(16384);for(let j=0;j<128;j++)for(let i=0;i<128;i++){const k=j*512+i*2,v=Math.max(f[k],f[k+1],f[k+256],f[k+257]);o[j*128+i]=v>=8?Math.min(5,1+Math.floor((v-8)/8)):0}return o};
  const now=half(F[0]);let best=null;
  for(const[k,min]of[[2,20],[3,30]]){const old=half(F[k]);let n=0;for(const v of old)if(v)n++;if(n<60)continue;const R=Math.min(40,Math.ceil(110*min/60/mpp/2));      // up to about 70 mph
    let b=null;const at=(dx,dy,st)=>{let s=0,a=0,c=0;for(let j=0;j<128;j+=st)for(let i=0;i<128;i+=st){const x=i-dx,y=j-dy;if(x<0||y<0||x>127||y>127)continue;const p=now[j*128+i],q=old[y*128+x];s+=p*q;a+=p*p;c+=q*q}return a&&c?s/Math.sqrt(a*c):0};
    for(let dy=-R;dy<=R;dy+=2)for(let dx=-R;dx<=R;dx+=2){const s=at(dx,dy,2);if(!b||s>b.s)b={s,dx,dy}}
    const c0=b;b=null;for(let dy=c0.dy-2;dy<=c0.dy+2;dy++)for(let dx=c0.dx-2;dx<=c0.dx+2;dx++){const s=at(dx,dy,1);if(!b||s>b.s)b={s,dx,dy}}
    if(!best||b.s>best.s)best={s:b.s,vx:b.dx*2/min,vy:b.dy*2/min}}
  return best&&best.s>=.35?best:null}
// Every 5 minutes for 2 hours: {t, v: 0 dry, 1 light, 2 steady, 3 heavy}
function nowSteps(R,V,fine,obsWet){
  const now=Date.now(),lvl=(p,sn)=>p<(sn?.003:.006)?0:p<(sn?.03:.08)?1:p<(sn?.1:.3)?2:3,out=[];
  const model=t=>{for(const s of fine){const i=s.hrs.findIndex(x=>x>=t);if(i>0&&s.hrs[i]-s.hrs[i-1]<=36e5&&s.v.p1&&s.v.p1[i]!=null)return{p:s.v.p1[i],ty:s.v.ty?s.v.ty[i]:null,T:s.v.t2m?s.v.t2m[i]:null}}return null};
  for(let k=0;k<24;k++){const t=now+(k+.5)*3e5,m=model(t),age=(t-R.valid)/6e4;let v=m?lvl(m.p,m.ty===1):0;
    if(V!==null&&k<12){const cx=128-V.vx*age,cy=128-V.vy*age,r=1.5+k*.35;let n=0,w=0,mx=-32;                      // where the air over the town will have come from, a little wider the further ahead
      for(let j=Math.floor(cy-r);j<=cy+r;j++)for(let i=Math.floor(cx-r);i<=cx+r;i++){if(i<0||j<0||i>255||j>255)continue;const z=R.frames[0][j*256+i];n++;if(z>=(m&&m.ty===1?5:12)){w++;mx=Math.max(mx,z)}}
      const sn=m&&m.ty===1;if(n)v=w/n<.4?0:sn?(mx<20?1:mx<32?2:3):mx<28?1:mx<42?2:3;else v=null}
    if(v===null)v=m?lvl(m.p,m.ty===1):0;
    if(obsWet&&k<4)v=Math.max(v,1);                                                                              // the airport says it is falling: light snow often slips under the radar beam
    out.push({t:now+k*3e5,v,ty:m&&m.ty!=null?m.ty:m&&m.T!=null&&m.T<=33?1:0})}
  for(let k=1;k<23;k++)if(out[k].v===0&&out[k-1].v&&out[k+1].v)out[k].v=1;else if(out[k].v&&!out[k-1].v&&!out[k+1].v)out[k].v=0;      // single 5-minute flips are noise
  return out}
async function next2(el,a,apo,dets,hrly,tz){
  if(!apo||["AK","HI","PR"].includes(a.st))return;const fine=FC.hours(dets,hrly).fine;if(!fine.length)return;
  const la=a.place?a.lat:apo.lat,lo=a.place?a.lon:apo.lon,[R,o]=await Promise.all([radarAround(la,lo),nwsObs(apo).catch(()=>null)]);
  const said=o&&o.station===apo.id&&Date.now()-Date.parse(o.timestamp)<70*6e4?String(o.textDescription||""):"",wetSaid=/(rain|snow|drizzle|sleet|ice pellets|storm|wintry|flurr)/i.test(said)&&!/vicinity|blowing/i.test(said);
  const echo=R.frames.some(f=>f.some(z=>z>=8)),V=echo?radarMotion(R.frames,R.mpp):{vx:0,vy:0,none:true};
  const S=nowSteps(R,V,fine,wetSaid);if(wetSaid)S.slice(0,3).forEach(x=>{if(/snow|flurr/i.test(said)&&!/rain|drizzle/i.test(said))x.ty=x.ty===0?1:x.ty;else if(/^(light |heavy )?(rain|drizzle|thunder)/i.test(said))x.ty=0});
  const clock=t=>new Intl.DateTimeFormat("en-US",{timeZone:tz,hour:"numeric",minute:"2-digit"}).format(new Date(Math.round(t/3e5)*3e5)),nm=x=>["rain","snow","sleet","freezing rain"][x.ty]||"rain",cap=s=>s[0].toUpperCase()+s.slice(1);
  const i0=S.findIndex(x=>x.v),r5=k=>k<=0?"a few":String(Math.max(5,k*5)),long=k=>k>=12&&k<14?"about an hour":k>=22?"at least 2 hours":k>=14?`about ${Math.round(k/6)/2===1.5?"an hour and a half":Math.round(k/6)/2+" hours"}`.replace("1 hours","an hour"):`about ${r5(k)} minutes`;
  let say,dry=false;
  if(i0<0){say="Dry for the next 2 hours.";dry=true}
  else{let e=i0;while(e<24&&S[e].v)e++;const c=S.findIndex((x,i)=>i>i0&&i<e&&x.ty!==S[i0].ty),k=nm(S[i0]),more=S.findIndex((x,i)=>i>e&&x.v);
    say=c>0?`${i0===0?cap(nm(S[0]))+" now":`Dry now. ${cap(nm(S[i0]))} starts in ${long(i0)}`}, changing to ${nm(S[c])} around ${clock(S[c].t)}${e>=24?"":`, then dry by about ${clock(S[e].t)}`}.`:i0===0?(e>=24?`${cap(k)} for at least the next 2 hours.`:`${cap(k)} for ${long(e)} more, then ${more>0?`a break until about ${clock(S[more].t)}`:"dry"}.`):`Dry now. ${cap(k)} starts in ${long(i0)}${e>=24?"":`, and lasts ${long(e-i0)}`}.`}
  const bar=h("div",{class:"n2-bar",role:"img","aria-label":say},S.map(x=>{const b=h("i",{title:`${clock(x.t)}: ${x.v?["","light ","steady ","heavy "][x.v]+nm(x):"dry"}`});b.style.height=[6,38,68,100][x.v]+"%";b.style.background=x.v?PT[x.ty][1]:"var(--tl-dry)";return b}));
  const tk=h("div",{class:"n2-tk"},["Now",30,60,90,120].map(m=>h("span",{text:m==="Now"?m:clock(Math.round((Date.now()+m*6e4)/3e5)*3e5)})));
  const kinds=[...new Set(S.filter(x=>x.v).map(x=>x.ty))];
  el.replaceChildren(h("h3",{text:"Next 2 hours"}),h("p",{class:"ptl-sub",text:a.n}),h("p",{class:"ptl-say",text:say}),...(dry?[]:[bar,tk,h("div",{class:"n2-lg"},[...kinds.map(k=>{const i=h("i");i.style.background=PT[k][1];return h("span",{},[i,PT[k][0]])}),h("span",{text:"Taller bars mean heavier"})])]),
    h("p",{class:"note",text:`${V?`The first hour is the ${clock(R.valid)} radar moved ahead${V.none?"":" at the speed it has been moving"}, and the second hour is the`:"The radar echoes are changing too fast to follow, so this is the"} ${fine[0].name} model.${wetSaid?` ${apo.id} is reporting ${said.toLowerCase()} now.`:""} The timeline below is the model alone, so its times can differ.`}));
  el.hidden=false}
// ---------------------------------------------------------------- Why rain, and not snow? The temperature of the air over the town, from the ground to 12,000 feet (GFS)
async function whyRain(el,a,dets,tz){
  const g=dets.find(d=>d.m.id==="gfs");if(!g||!g.A.v.apcp||!g.A.v.sn6)return;
  const G=(X=>{const r0=Date.parse(X.run+"Z"),V=g.A.v,grow=(k,i)=>V[k]&&i&&V[k][i]!=null&&V[k][i-1]!=null?V[k][i]-V[k][i-1]:0;return X.hours.map((f,i)=>({t:r0+f*36e5,dt:i?(f-X.hours[i-1]):6,q:i&&V.apcp[i]!=null?V.apcp[i]*(f-X.hours[i-1])/6:0,ty:grow("zr",i)>=.01?3:grow("ip",i)>=.02?2:(V.sn6[i]||0)/10>=.5*(V.apcp[i]||0)?1:0}))})(g.D);
  const L=await fetch("https://maps.communicatewx.com/snd/gfs/latest.json?t="+Math.floor(Date.now()/3e5)).then(r=>r.json()),J=await fetch(`${L.base}/${a.st}.json`).then(r=>r.json()),X=J.ap[a.id];if(!X)return;
  const run=Date.parse(J.run+"Z"),now=Date.now(),FT=3.28084,TOP=12000;
  // each column: [height above the ground (ft), temperature (C)], ground first
  const C=J.hours.map((f,i)=>{const[ps,t2]=X.s[i],z=X.z[i],lv=J.levels;let k=lv.findIndex(p=>p<ps);if(k<0)return null;
      const z0=k>0?z[k-1]+(z[k]-z[k-1])*Math.log(lv[k-1]/ps)/Math.log(lv[k-1]/lv[k]):z[0]-8000*Math.log(ps/lv[0]),p=[[0,t2]];
      for(;k<lv.length;k++){const y=(z[k]-z0)*FT;if(y>80&&X.t[i][k]!=null)p.push([y,X.t[i][k]]);if(y>TOP)break}return{t:run+f*36e5,p}}).filter(Boolean);
  if(C.length<3)return;const end=C[C.length-1].t,at=(p,y)=>{for(let k=1;k<p.length;k++)if(p[k][0]>=y){const[a0,b0]=p[k-1],[a1,b1]=p[k];return b0+(b1-b0)*(y-a0)/(a1-a0)}return p[p.length-1][1]};
  const col=t=>{let k=C.findIndex(c=>c.t>=t);if(k<0)k=C.length-1;if(k<1)k=1;const w=Math.max(0,Math.min(1,(t-C[k-1].t)/(C[k].t-C[k-1].t)));return y=>at(C[k-1].p,y)*(1-w)+at(C[k].p,y)*w};
  const depth=t=>{const c=col(t);if(c(0)<=0)return 0;for(let y=100;y<=TOP;y+=100)if(c(y)<=0)return y;return TOP};
  // the first wet spell in the next 5 days that is not plain snow or plain warm rain
  const W=G.filter(x=>x.t>now&&x.t<=end);let ev=null;
  for(let i=0;i<W.length&&!ev;i++){if(W[i].q<.04)continue;let j=i;for(let k=i+1;k<W.length&&W[k].t-W[j].t<=12*36e5;k++)if(W[k].q>=.04)j=k;const H=W.slice(i,j+1).filter(x=>x.q>=.04),ds=H.map(x=>depth(x.t-x.dt*18e5)),q=H.reduce((s,x)=>s+x.q,0);
    if(q>=.05&&(H.some(x=>x.ty>1)||H.some((x,n)=>x.ty===0&&ds[n]>=900)&&(H.some(x=>x.ty)||Math.min(...ds)<=3000)))ev={H,ds,t0:H[0].t-H[0].dt*36e5,t1:H[H.length-1].t};i=j}
  if(!ev)return;
  const t0=Math.max(ev.t0-6*36e5,C[0].t,now-3*36e5),t1=Math.min(Math.max(ev.t1+6*36e5,t0+24*36e5),t0+66*36e5,end),kinds=ev.H.map(x=>x.ty),ice=kinds.some(k=>k>1);
  const hr=t=>new Intl.DateTimeFormat("en-US",{timeZone:tz,hour:"numeric"}).format(new Date(t)),wd=(t,o="long")=>new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:o}).format(new Date(t)),when=t=>FC.dayKey(t,tz)===FC.dayKey(now,tz)?hr(t):`${hr(t)} ${wd(t)}`,ft=d=>d>=TOP?"over 12,000 ft":(Math.round(d/100)*100).toLocaleString("en-US")+" ft",nm=k=>PT[k][0].toLowerCase();
  const seg=[];ev.H.forEach(x=>{const l=seg[seg.length-1];if(l&&l.k===x.ty)l.b=x.t;else seg.push({k:x.ty,a:x.t-x.dt*36e5,b:x.t})});
  const wet=ev.H.map((x,i)=>({t:x.t-x.dt*18e5,d:ev.ds[i],ty:x.ty})),rain=wet.filter(x=>x.ty===0),deep=(rain.length?rain:wet).reduce((x,y)=>y.d>x.d?y:x),sn=wet.find(x=>x.ty===1);
  const say=seg.length===1?`${PT[seg[0].k][0]} from about ${when(Math.max(seg[0].a,now))}.`:`${PT[seg[0].k][0]} at first, then ${seg.slice(1,4).map(x=>`${nm(x.k)} from about ${when(x.a)}`).join(", then ")}.`;
  const why=ice&&!rain.length?"Snowflakes melt in a warm layer higher up, then freeze again near the ground, where the air is below 32°.":deep.d>0?`Snowflakes melt on the way down through air that is above 32°, up to about ${ft(deep.d)} here.${sn?sn.t<deep.t?" While that layer is shallow or missing, they reach the ground as snow.":" Once that layer gets shallow enough, they reach the ground as snow.":ice?" Where the ground is below 32°, the drops freeze again.":" It would need to be a few hundred feet deep or less for snow."}`:"The air is close to 32° from the ground up, so a degree or two decides it.";
  // picture: warm and cold air by height and time, with the 32 degree line
  const ph=document.documentElement.classList.contains("phone"),Wd=ph?700:1600,Hh=ph?420:460,cv=h("canvas",{class:"wr-cv",width:Wd,height:Hh,role:"img","aria-label":`Temperature of the air above ${a.n}, ground to 12,000 feet. ${say}`}),c=cv.getContext("2d"),im=c.createImageData(Wd,Hh),st=4,nx=Wd/st+1,ny=Hh/st+1,F=new Float32Array(nx*ny);
  for(let i=0;i<nx;i++){const f=col(t0+(t1-t0)*i/(nx-1));for(let j=0;j<ny;j++)F[j*nx+i]=f((1-j/(ny-1))*TOP)}
  const RAMP=[[-24,38,84,158],[-14,82,146,214],[-6,150,196,236],[-.01,222,238,250],[0,255,232,204],[3,252,198,132],[7,243,146,72],[14,216,72,43]],rgb=v=>{if(v<=RAMP[0][0])return RAMP[0].slice(1);for(let k=1;k<RAMP.length;k++)if(v<=RAMP[k][0]){const[p,...x]=RAMP[k-1],[q,...y]=RAMP[k],w=(v-p)/(q-p);return x.map((s,n)=>s+(y[n]-s)*w)}return RAMP[RAMP.length-1].slice(1)};
  const val=(x,y)=>{const i=Math.min(nx-2,x/st|0),j=Math.min(ny-2,y/st|0),u=x/st-i,w=y/st-j,k=j*nx+i;return(F[k]*(1-u)+F[k+1]*u)*(1-w)+(F[k+nx]*(1-u)+F[k+nx+1]*u)*w},LW=ph?2:3;
  for(let y=0;y<Hh;y++)for(let x=0;x<Wd;x++){const v=val(x,y),s=v>0;let o=rgb(Math.round(v)+(v>0&&v<.5?.01:v<=0&&v>-.5?-.01:0));if((x+LW<Wd&&val(x+LW,y)>0!==s)||(y+LW<Hh&&val(x,y+LW)>0!==s))o=[14,27,42];const k=(y*Wd+x)*4;im.data[k]=o[0];im.data[k+1]=o[1];im.data[k+2]=o[2];im.data[k+3]=255}
  c.putImageData(im,0,0);
  const pos=t=>(t-t0)/(t1-t0)*100,ax=h("div",{class:"wr-ax"},[9000,6000,3000].map(y=>{const e=h("span",{text:y.toLocaleString("en-US")+" ft"});e.style.top=(1-y/TOP)*100+"%";return e}));
  const strip=h("div",{class:"wr-st"},G.filter(x=>x.q>=.04&&x.t>t0&&x.t-x.dt*36e5<t1).map(x=>{const l=Math.max(0,pos(x.t-x.dt*36e5)),e=h("i",{title:PT[x.ty][0]});e.style.left=l+"%";e.style.width=Math.min(100,pos(x.t))-l+"%";e.style.background=PT[x.ty][1];return e}));
  const n=(t1-t0)/36e5,every=ph?(n>36?12:6):n>48?12:6,T=[];for(let t=Math.ceil(t0/36e5)*36e5;t<=t1;t+=36e5)if(FC.hourOf(t,tz)%every===0)T.push(t);
  const tk=h("div",{class:"wr-tk"},T.filter(t=>pos(t)>4&&pos(t)<96).map(t=>{const e=h("span",{text:FC.hourOf(t,tz)===0?wd(t,"short"):hr(t)});e.style.left=pos(t)+"%";return e}));
  const facts=[[ft(deep.d),`Warm air at ${when(deep.t)}`]];if(sn)facts.push([sn.d?ft(sn.d):"None",`Warm air when snow starts, ${when(sn.t)}`]);else{const lo=wet.reduce((x,y)=>y.d<x.d?y:x);if(lo!==deep&&lo.d<deep.d)facts.push([lo.d?ft(lo.d):"None",`At its shallowest, ${when(lo.t)}`])}
  facts.push([Math.round(col(deep.t)(0)*1.8+32)+"°",`At the ground, ${when(deep.t)}`]);
  const lg=[["#fcc684","Above 32°: snow melts"],["#96c4ec","Below 32°"],...[...new Set(kinds)].map(k=>[PT[k][1],PT[k][0]])].map(([b,t])=>{const i=h("i");i.style.background=b;return h("span",{},[i,t])});
  el.replaceChildren(h("h3",{text:ice&&!rain.length?"Why ice, and not snow?":"Why rain, and not snow?"}),h("p",{class:"ptl-sub",text:`${a.n} · ${wd(t0)} to ${wd(t1)}`}),h("p",{class:"ptl-say",text:say}),h("p",{class:"wr-why",text:why}),
    h("div",{class:"wr-pic"},[cv,ax]),strip,tk,h("div",{class:"n2-lg"},lg),h("div",{class:"ptl-f"},facts.map(([k,v])=>h("div",{},[h("b",{text:k}),h("span",{text:v})]))),
    h("p",{class:"note",text:`The air above ${a.apn||a.n} from the ground up to 12,000 feet, from the ${String(new Date(run).getUTCHours()).padStart(2,"0")}Z GFS. It is one model, so its times can differ from the timeline and the day cards.`}));
  el.hidden=false}
