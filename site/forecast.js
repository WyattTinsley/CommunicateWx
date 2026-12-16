/* My Forecast: a plain-English 7-day forecast for one town, built from every model and ensemble on the site.
   Deterministic models give the most likely numbers; the ensembles (about 150 runs in all) give the chance,
   the range and the confidence; the last two ensemble runs give the trend. */
async function forecastPage(){
  const DET=(M.models||[]).filter(m=>m.meteo&&m.meteo.length),ENS=(M.models||[]).filter(m=>m.ensmeteo&&m.base);
  app.append(h("h1",{text:"My Forecast"}),glossify(h("p",{class:"lede",text:"A plain-English week for your town, built from every model on the site. The ensembles tell us the chance and the range, and how confident to be in each day."})));
  if(!DET.length){app.append(h("p",{class:"note",text:"No model point data in this build yet."}));return}
  const all=DET[0].meteo.flatMap(s=>s.airports.map(a=>({...a,st:s.st,sn:s.name})));
  let ap=(()=>{try{return new URLSearchParams(location.hash.slice(1)).get("ap")||localStorage.getItem("meteoAirport")}catch(e){return null}})()||"KLFI";if(!all.some(a=>a.id===ap))ap=all[0].id;
  const box=h("div",{class:"fcast"});
  const loadState=st=>fetch(`${DET[0].mbase||"data/meteo/"+DET[0].id}/${st}.json?t=${encodeURIComponent(DET[0].v||"")}`).then(r=>r.json()).then(X=>X.airports);
  const TP=townPicker(all,ap,id=>{ap=id;run()},loadState,true);
  app.append(TP.el,box);
  const eurl=(m,tag,p)=>`${m.base}/ens/${m.id}/${tag}/${p}?v=${encodeURIComponent(tag===m.ensmeteo.tag?(m.v||tag):tag)}`;
  const J=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
  const eidx={};const ensIndex=m=>eidx[m.id]||(eidx[m.id]=J(eurl(m,m.ensmeteo.tag,"index.json")).catch(()=>null));
  async function run(){
    try{localStorage.setItem("meteoAirport",ap)}catch(e){}history.replaceState(null,"","#ap="+ap);
    const a=all.find(x=>x.id===ap);box.replaceChildren(h("p",{class:"note",text:"Gathering every model for "+a.n+"…"}));
    // deterministic models
    const dets=(await Promise.all(DET.map(m=>J(`${m.mbase||"data/meteo/"+m.id}/${a.st}.json?t=${encodeURIComponent(m.v||"")}`).then(D=>({m,D,A:D.airports[ap]})).catch(()=>null)))).filter(x=>x&&x.A);
    if(!dets.length){box.replaceChildren(h("p",{class:"note",text:"No model data for this town yet."}));return}
    const A0=dets[0].A,tz=A0.tz,lat=A0.lat,lon=A0.lon;
    // ensembles: nearest airport in each ensemble's list (ensembles cover the bigger airports)
    const ens=[];
    await Promise.all(ENS.map(async m=>{const X=await ensIndex(m);if(!X)return;let best=null,bd=1e9,bst=null;
      X.states.forEach(s=>s.airports.forEach(e=>{const d=(e.lat-lat)**2+((e.lon-lon)*Math.cos(lat*Math.PI/180))**2;if(d<bd){bd=d;best=e;bst=s.st}}));
      if(!best||bd>1.2)return;                                                       // farther than about 70 miles: skip
      const E=m.ensmeteo,[q,s,t]=await Promise.all(["apcp","snow","t2m"].map(v=>J(eurl(m,E.tag,`${bst}/${v}.json`)).catch(()=>null)));
      let prev=null;const pt=(E.runs||[])[1];if(pt){const [P0,P1]=await Promise.all([J(eurl(m,E.tag,`${bst}/mean.json`)).catch(()=>null),J(eurl(m,pt,`${bst}/mean.json`)).catch(()=>null)]);if(P0&&P1&&P0.ap[best.id]&&P1.ap[best.id])prev={cur:P0,old:P1,id:best.id,tag:E.tag,pt}}
      ens.push({m,q,s,t,id:best.id,name:best.n,prev,miles:Math.sqrt(bd)*69})}));
    box.replaceChildren(...build(a,dets,ens,tz));glossify(box)}
  // local day key and label
  const dayKey=(ms,tz)=>new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(ms));
  const dayLab=(ms,tz)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"long",month:"short",day:"numeric"}).format(new Date(ms));
  const pct=(a,q)=>{const s=a.filter(x=>x!=null&&isFinite(x)).sort((x,y)=>x-y);if(!s.length)return null;const i=(s.length-1)*q,lo=Math.floor(i);return s[lo]+(s[Math.min(lo+1,s.length-1)]-s[lo])*(i-lo)};
  const med=a=>pct(a,.5);
  const r2=v=>v==null?"–":v<.005?"0":v.toFixed(2).replace(/^0\./,"."),r1=v=>v==null?"–":v<.05?"0":v<10?v.toFixed(1):Math.round(v)+"";
  function build(a,dets,ens,tz){
    const now=Date.now(),days=[];for(let k=0;k<8;k++){const ms=now+k*864e5;days.push({key:dayKey(ms,tz),ms,label:k===0?"Today":k===1?"Tomorrow":dayLab(ms,tz).split(",")[0],full:dayLab(ms,tz)})}
    const D=Object.fromEntries(days.map(d=>[d.key,{...d,det:[],eq:[],es:[],et:[]}]));
    // deterministic: highs/lows, precipitation, snow, cloud for each local day
    dets.forEach(({m,D:X,A})=>{const V=A.v,r0=Date.parse(X.run+"Z"),per={};
      X.hours.forEach((f,i)=>{const ms=r0+f*3600e3;if(ms<=now)return;                 // only what is still ahead: today's card starts now, not at the model run
        const kt=dayKey(ms,tz),kp=dayKey(ms-3*3600e3,tz),o=per[kt]||(per[kt]={hi:[],lo:[],q:0,s:0,z:0,c:[],n:0}),p=per[kp]||(per[kp]={hi:[],lo:[],q:0,s:0,z:0,c:[],n:0});
        const whole=dayKey(ms-6*3600e3+1,tz)===kt&&ms-6*3600e3>=now;                    // 6 h max/min only when the whole window is in this day and still ahead
        if(V.t2m&&V.t2m[i]!=null){o.hi.push(whole&&V.tmax&&V.tmax[i]!=null?Math.max(V.tmax[i],V.t2m[i]):V.t2m[i]);o.lo.push(whole&&V.tmin&&V.tmin[i]!=null?Math.min(V.tmin[i],V.t2m[i]):V.t2m[i])}
        if(V.tcc&&V.tcc[i]!=null)o.c.push(V.tcc[i]);
        if(f>0&&V.apcp&&V.apcp[i]!=null){const g=i>0?(f-X.hours[i-1])/6:1;p.q+=V.apcp[i]*g;p.n++;if(V.sn6&&V.sn6[i]!=null)p.s+=V.sn6[i]*g}
        if(f>0&&V.zr&&V.zr[i]!=null&&i>0&&V.zr[i-1]!=null)p.z+=Math.max(0,V.zr[i]-V.zr[i-1])});
      Object.entries(per).forEach(([k,o])=>{if(D[k]&&o.hi.length>=2)D[k].det.push({m:m.name,hi:Math.max(...o.hi),lo:Math.min(...o.lo),q:o.q,s:V.sn6?o.s:null,z:o.z,c:o.c.length?o.c.reduce((x,y)=>x+y,0)/o.c.length:null,full:o.n>=3})})});
    // ensembles: per member daily totals and highs
    ens.forEach(e=>{const run0=(()=>{const t=e.m.ensmeteo.tag;return Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10))})();
      const acc=(X,mul)=>{if(!X||!X.ap[e.id])return null;const out={};X.ap[e.id].forEach((row,mi)=>{row.forEach((v,i)=>{const f=X.hours[i];if(!f||v==null||run0+f*3600e3<=now)return;const k=dayKey(run0+(f-3)*3600e3,tz);if(!D[k])return;((out[k]=out[k]||{})[mi]=((out[k]||{})[mi]||0)+v/X.scale)})});return out};
      const q=acc(e.q),s=acc(e.s);
      if(q)Object.entries(q).forEach(([k,o])=>D[k].eq.push(...Object.values(o)));if(s)Object.entries(s).forEach(([k,o])=>D[k].es.push(...Object.values(o)));
      if(e.t&&e.t.ap[e.id]){const per={};e.t.ap[e.id].forEach((row,mi)=>row.forEach((v,i)=>{if(v==null||run0+e.t.hours[i]*3600e3<=now)return;const k=dayKey(run0+e.t.hours[i]*3600e3,tz);if(!D[k])return;const o=per[k]||(per[k]={});o[mi]=Math.max(o[mi]??-999,v/e.t.scale)}));
        Object.entries(per).forEach(([k,o])=>D[k].et.push(...Object.values(o)))}});
    // turn each day into words
    const cards=days.map((d,di)=>{const x=D[d.key],dd=x.det.filter(z=>z.full||di===0);if(!dd.length)return null;
      const hi=med(dd.map(z=>z.hi)),lo=med(dd.map(z=>z.lo)),hiR=[Math.min(...dd.map(z=>z.hi)),Math.max(...dd.map(z=>z.hi))];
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
      if(dd.length>1&&Math.max(...dd.map(z=>z.q))-Math.min(...dd.map(z=>z.q))>.5){const s=dd.slice().sort((a,b)=>a.q-b.q);why.push(`The models disagree on amounts: ${s[0].m} has ${r2(s[0].q)} in, ${s[s.length-1].m} ${r2(s[s.length-1].q)} in.`)}
      if(tSpread>12)why.push(`The ensemble highs range by ${Math.round(tSpread)}°F, so the temperature forecast could still move a lot.`);
      if(!why.length&&di>=5)why.push("This far out, trust the general idea more than the exact numbers.");
      return h("article",{class:"dcard"},[h("div",{class:"dtop"},[h("div",{},[h("h3",{text:d.label}),h("div",{class:"dsub",text:d.full})]),h("span",{class:"conf c"+conf[0],title:"How much the models and ensemble runs agree",text:conf+" confidence"})]),
        h("div",{class:"dmain"},[h("span",{class:"dico","aria-hidden":"true",text:icon}),h("div",{},[h("div",{class:"dkind",text:kind}),h("div",{class:"dtemp"},[h("b",{class:"hi",text:Math.round(hi)+"°"}),h("span",{text:" / "}),h("b",{class:"lo",text:Math.round(lo)+"°"})])])]),
        ...lines.map(t=>h("p",{text:t})),why.length?h("p",{class:"why"},[h("b",{text:"What could change: "}),why.join(" ")]):null])}).filter(Boolean);
    // week headline + trend from the last two ensemble runs
    const wk=days.map(d=>D[d.key]),wq=med(dets.map((_,j)=>wk.reduce((s,x)=>s+(x.det[j]?x.det[j].q:0),0))),ws=med(dets.map((_,j)=>wk.reduce((s,x)=>s+(x.det[j]&&x.det[j].s!=null?x.det[j].s:0),0)));
    const trend=[];ens.filter(e=>e.prev).slice(0,2).forEach(e=>{const {cur,old,id}=e.prev,t0=Date.now(),t1=t0+7*864e5;
      const tot=(X,tag,v)=>{const r0=Date.UTC(+tag.slice(0,4),+tag.slice(4,6)-1,+tag.slice(6,8),+tag.slice(8,10));const a=X.ap[id][v];if(!a)return null;let s=0;X.hours.forEach((f,i)=>{const ms=r0+f*3600e3;if(ms>t0&&ms<=t1&&a[i]!=null)s+=a[i]});return s};
      const avgT=(X,tag)=>{const r0=Date.UTC(+tag.slice(0,4),+tag.slice(4,6)-1,+tag.slice(6,8),+tag.slice(8,10)),a=X.ap[id].t2m;let s=0,n=0;X.hours.forEach((f,i)=>{const ms=r0+f*3600e3;if(ms>t0&&ms<=t1&&a&&a[i]!=null){s+=a[i];n++}});return n?s/n:null};
      const q1=tot(cur,e.prev.tag,"apcp"),q0=tot(old,e.prev.pt,"apcp"),s1=tot(cur,e.prev.tag,"snow"),s0=tot(old,e.prev.pt,"snow"),t1v=avgT(cur,e.prev.tag),t0v=avgT(old,e.prev.pt);
      const arrow=(a,b,thr,up,dn)=>a==null||b==null?"":a-b>thr?` (↑ ${up})`:b-a>thr?` (↓ ${dn})`:" (about the same)";
      trend.push(h("li",{},[h("b",{text:e.m.name+": "}),`week rain ${r2(q0)} to ${r2(q1)} in${arrow(q1,q0,.1,"wetter","drier")}`,s1!=null&&(s1>.2||s0>.2)?`; snow ${r1(s0)} to ${r1(s1)} in${arrow(s1,s0,.5,"snowier","less snow")}`:"",t1v!=null?`; temperatures ${t1v>t0v?"+":""}${(t1v-t0v).toFixed(1)}°F on average${arrow(t1v,t0v,1.5,"warmer","colder")}`:""]))});
    const head=h("section",{class:"wk"},[h("h2",{text:`${a.n} · next 7 days`}),
      h("p",{class:"wkline",text:`About ${r2(wq)} in of rain and melted snow is the middle of the model range for the week${ws>=.5?`, with around ${r1(ws)} in of snow`:""}.`}),
      trend.length?h("div",{},[h("h4",{text:"Trend since the previous ensemble run"}),h("ul",{class:"trend"},trend),h("p",{class:"note",text:"Each line compares the older run with the newest one. A steady trend over several runs matters more than one jump."})]):null]);
    // model agreement table
    const tbl=h("table",{class:"mtbl"},[h("thead",{},h("tr",{},["Model","Week precip (in)","Week snow (in, 10:1)","Warmest high","Coldest low"].map(t=>h("th",{text:t})))),
      h("tbody",{},dets.map(({m},j)=>{const r=wk.map(x=>x.det.find(z=>z.m===m.name)).filter(Boolean);if(!r.length)return null;
        return h("tr",{},[h("td",{text:m.name}),h("td",{text:r2(r.reduce((s,z)=>s+z.q,0))}),h("td",{text:r[0].s==null?"–":r1(r.reduce((s,z)=>s+(z.s||0),0))}),h("td",{text:Math.round(Math.max(...r.map(z=>z.hi)))+"°"}),h("td",{text:Math.round(Math.min(...r.map(z=>z.lo)))+"°"})])}))]);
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
    const nowB=h("div",{class:"yw-now"},[h("h3",{text:"Right now"}),h("p",{class:"al-none",text:"Loading…"})]),alB=h("div",{class:"yw-alerts"},[h("h3",{text:"Official alerts"}),h("p",{class:"al-none",text:"Loading…"})]);
    const apo=(M&&M.ap?Object.values(M.ap).flatMap(s=>s.airports):[]).find(x=>x.id===ap);
    if(apo&&typeof nwsObs==="function"){nwsObs(apo).then(o=>nowB.replaceChildren(h("h3",{text:"Right now"}),obsCard(o,apo.n))).catch(()=>nowB.replaceChildren(h("h3",{text:"Right now"}),obsCard(null)));
      nwsAlerts(apo.lat,apo.lon).then(L=>alB.replaceChildren(h("h3",{text:"Official alerts"}),alertList(L,apo.n))).catch(()=>alB.replaceChildren(h("h3",{text:"Official alerts"}),h("p",{class:"al-none",text:"Couldn't reach the National Weather Service. Try again in a minute."})))}
    const nws=apo?h("div",{class:"fc-nwswrap"},[h("div",{class:"yw-grid fc-nws yourwx"},[nowB,alB]),typeof afdBox==="function"?afdBox(apo):null]):null;
    return[head,nws,banner,h("div",{class:"dgrid"},cards.filter(Boolean).slice(0,7)),h("section",{class:"wk"},[h("h3",{text:"Do the models agree?"}),tbl,h("p",{class:"note",text:"Highs and lows use the model values every 6 hours (and the 6-hour max/min where a model gives them), so true extremes can be a degree or two beyond these."})]),
      h("p",{class:"note",text:ensNote+" Values are for the nearest model grid point, not a station observation."}),
      h("p",{},[h("a",{href:`meteograms.html#${dets[0].m.id}/${ap}/mmq`,text:"See the hour-by-hour meteograms →"}),"  ",h("a",{href:"learn.html#ensembles",text:"How confidence works →"})])]}
  run();
}
