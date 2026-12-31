// Locked forecasts on the scoreboard page: the weekly report card, called storms and the list of locks.
// All of it comes from verif/proof.json (scripts/proof.py). The rules are on grading.html.
window.proofParts=async function({J,V,p,nt,h2,pills,bars,redraw,NM,ME}){
  const card=h("div",{class:"sb-card"}),say=h("div",{class:"sb-say"}),storms=h("section",{class:"sb-sec",id:"storms"}),locks=h("section",{class:"sb-sec",id:"locks"});
  const week=h("section",{class:"sb-two",id:"report-card"},[say,card]),out={week,storms,locks};
  const et=(z,o)=>new Date(z).toLocaleString("en-US",{timeZone:"America/New_York",...o}),at=z=>et(z,{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"})+" ET",day=(d,o={month:"long",day:"numeric"})=>new Date(d+"T12:00:00Z").toLocaleDateString("en-US",{...o,timeZone:"UTC"});
  const list=a=>a.length<2?a.join(""):a.slice(0,-1).join(", ")+" and "+a.at(-1),nm=m=>NM[m]||m,the=m=>ME.has(m)?nm(m):"the "+nm(m),cap=s=>s[0].toUpperCase()+s.slice(1);
  const C={hi:["Highs","high",v=>v.toFixed(1)+"°"],lo:["Lows","low",v=>v.toFixed(1)+"°"],pr:["Rain","rain total",v=>v.toFixed(2)+"″"],sn:["Snow","snowfall",v=>v.toFixed(1)+"″"]};
  const ST2=Object.fromEntries("AL Alabama|AZ Arizona|AR Arkansas|CA California|CO Colorado|CT Connecticut|DC Washington DC|DE Delaware|FL Florida|GA Georgia|IA Iowa|ID Idaho|IL Illinois|IN Indiana|KS Kansas|KY Kentucky|LA Louisiana|MA Massachusetts|MD Maryland|ME Maine|MI Michigan|MN Minnesota|MO Missouri|MS Mississippi|MT Montana|NC North Carolina|ND North Dakota|NE Nebraska|NH New Hampshire|NJ New Jersey|NM New Mexico|NV Nevada|NY New York|OH Ohio|OK Oklahoma|OR Oregon|PA Pennsylvania|RI Rhode Island|SC South Carolina|SD South Dakota|TN Tennessee|TX Texas|UT Utah|VA Virginia|VT Vermont|WA Washington|WI Wisconsin|WV West Virginia|WY Wyoming".split("|").map(x=>[x.slice(0,2),x.slice(3)]));
  const link=(href,text)=>h("a",{href,text}),rules=()=>h("p",{class:"nt"},[link("grading.html","The full rules, and how to check a time stamp yourself")]);
  let D=null;try{D=await J(V+"proof.json?t="+Math.floor(Date.now()/6e5))}catch(e){}
  const none=(t,b)=>{say.replaceChildren(h2("The weekly report card"),p("Every evening each model’s forecast for 114 towns is locked with a time stamp from an outside service. After the weather happens, we grade them all the same way and post who was closest, including the weeks we lose."),rules());card.replaceChildren(h("h3",{text:t}),p(b))};
  if(!D||!D.locks||!D.locks.length){none(D===null?"No report card yet":"The first lock is tonight","Forecasts are locked in the evening, Eastern time. The first grades come in the second morning after that.");storms.remove();locks.remove();return out}

  // ---- the week
  const W=D.weeks.filter(w=>w.graded.length),A={w:0,lead:"1",k:"all"};
  if(!W.length)none("The first forecasts are locked",`They were sealed ${at(D.locks.at(-1).at)}, before the weather happened. Grades come in once the day is over and the official reports are out.`);
  else{
    const lead=n=>n==="1"?"Next day":n+" days ahead";
    const draw=()=>{const w=W[A.w],L=["1","3","5"].filter(n=>w.r[n]);if(!L.includes(A.lead))A.lead=L[0];const R=w.r[A.lead]||{},mine=(r,m="cwxai")=>r.m.findIndex(x=>x[0]===m);
      const line=k=>{const r=R[k];if(!r)return h("li",{},[h("span",{text:C[k][0]}),h("span",{class:"pf-w"},[h("b",{text:"Nothing to grade"})]),h("span")]);const i=mine(r),nx=(r.win||[]).includes("cwxai")&&r.m.find(x=>!r.win.includes(x[0])),us=nx?`Next closest: ${nm(nx[0])}, ${C[k][2](nx[1])}`:i<0?"":`CommunicateWeather One: ${C[k][2](r.m[i][1])}, ${["1st","2nd","3rd"][i]||i+1+"th"} of ${r.m.length}`;
        return h("li",{class:(r.win||[]).some(m=>ME.has(m))?"me":false},[h("span",{text:C[k][0]}),h("span",{class:"pf-w"},[h("b",{text:!r.win?"Too few to call":(r.win.length>3?r.win.length+"-way tie":list(r.win.map(nm)))}),us?h("small",{text:us}):null].filter(Boolean)),h("span",{class:"pf-n",text:r.win?C[k][2](r.m[0][1]):""})])};
      const one=()=>{const r=R[A.k];if(!r)return[p("Nothing to grade here this week.")];return[h("h3",{text:`Average miss on the ${C[A.k][1]}. Shorter is better.`}),bars(r.m.map(([m,v])=>[nm(m),v,C[A.k][2](v),ME.has(m)?"me":""]),Math.max(...r.m.map(x=>x[1]))*1.05||1),nt(`${r.n.toLocaleString()} forecasts each, on the same towns and days.${A.k==="sn"?" Towns where an inch or more fell or was forecast.":A.k==="pr"?" Towns where a tenth of an inch or more fell or was forecast. Snow counts melted.":""}`)]};
      redraw(card,()=>[pills(L.map(n=>[n,lead(n)]),A.lead,v=>{A.lead=v;draw()},"How far ahead"),pills([["all","Winners"],...Object.keys(C).map(k=>[k,C[k][0]])],A.k,v=>{A.k=v;draw()},"What to see"),
        ...(A.k==="all"?[h("ol",{class:"pf-list"},Object.keys(C).map(line)),nt("The number is the winner’s average miss. Models that don’t reach this far ahead aren’t listed.")]:one())]);
      const g=w.graded.length,won=Object.keys(C).filter(k=>(((w.r["1"]||{})[k]||{}).win||[]).includes("cwxai")).map(k=>C[k][0].toLowerCase());
      redraw(say,()=>[h2(w.done?`Report card: ${day(w.from)} to ${day(w.to)}`:`This week so far: ${g} day${g>1?"s":""} graded`),
        p(w.done?(won.length?`CommunicateWeather One was closest a day ahead on ${list(won)}.`:"CommunicateWeather One didn’t win any category a day ahead this week."):`The week runs ${day(w.from)} to ${day(w.to)}. The winners are final the Monday after.`),
        W.length>1?h("select",{"aria-label":"Week",onchange(e){A.w=+e.target.value;draw()}},W.map((x,i)=>h("option",{value:i,text:`Week of ${day(x.from)}`,selected:i===A.w}))):null,
        w.card?h("a",{class:"sb-btn q",href:V+w.card,text:"Get this week’s picture"}):null,nt("Every forecast was locked before midnight and checked against the National Weather Service’s official daily reports."),rules()].filter(Boolean))};
    draw();
  }

  // ---- called storms
  const ST=D.storms||[],col=["cwxai","gfs","ifs","nws"];
  const storm=s=>{const u=v=>v==null?"–":s.kind==="sn"?v.toFixed(1):v.toFixed(2),T=s.towns.slice(0,12),what=s.kind==="sn"?"Snow":"Heavy rain",span=`${day(s.days[0])} to ${day(s.days.at(-1))}`,win=s.done&&s.ahead&&s.ahead[0];
    return h("div",{class:"sb-card"},[h("h3",{text:`${what}: ${list(s.states.slice(0,4).map(x=>ST2[x]||x))}`}),p(`${s.done?"Called":"Called and locked"} ${at(s.at)}. Totals for ${span}, in inches.`+(win?` ${cap(the(win[0]))} was closest, off by ${u(win[1])}″ a town on average.`:s.done?" Too few towns sent a report to grade it.":" Graded when it’s over.")),
      h("div",{class:"pf-scroll",tabindex:"0",role:"region","aria-label":"Forecast totals by town"},[h("table",{},[h("thead",{},[h("tr",{},["Town",...(s.done?["What fell"]:[]),...col.map(m=>m==="cwxai"?"CW One":m==="nws"?"NWS":nm(m))].map(t=>h("th",{scope:"col",text:t})))]),
        h("tbody",{},T.map(t=>h("tr",{},[h("th",{scope:"row"},[t[1],h("i",{text:", "+t[2]})]),...(s.done?[h("td",{class:"ob",text:u(t[3])})]:[]),...col.map(m=>h("td",{class:m==="cwxai"?"me":false,text:u(t[4][m])}))])))])]),
      s.done&&s.ahead.length?h("div",{},[h("h4",{text:"Average miss, 3 days called at once"}),bars(s.ahead.map(([m,v])=>[nm(m),v,u(v)+"″",ME.has(m)?"me":""]),Math.max(...s.ahead.map(x=>x[1]))*1.05||1)]):null,
      s.done&&s.night&&s.night.length?h("div",{},[h("h4",{text:"Average miss, each day’s forecast from the evening before"}),bars(s.night.map(([m,v])=>[nm(m),v,u(v)+"″",ME.has(m)?"me":""]),Math.max(...s.night.map(x=>x[1]))*1.05||1)]):null,
      s.towns.length>T.length?nt(`${T.length} of ${s.towns.length} towns shown. All of them are in the locked file.`):null].filter(Boolean))};
  storms.append(h("div",{class:"sb-in"},[h2("Storms we called ahead of time"),p("When two forecasts show 4 inches of snow, or an inch and a half of rain, at three towns near each other in the next two days, the storm is called automatically. We don’t pick which ones count.")]),
    ...(ST.length?ST.slice(0,4).map(storm):[h("div",{class:"sb-card"},[h("h3",{text:"No storm meets the rule right now"}),p("The next one shows up here by itself, with every town’s numbers locked before it starts.")])]));

  // ---- the locks
  locks.append(h("div",{class:"sb-in"},[h2("The locked forecasts"),p("Each file has every model’s forecast for the next seven days. Outside services signed the time, so it can’t be changed later without anyone noticing.")]),
    h("div",{class:"sb-card"},[h("ul",{class:"pf-locks"},D.locks.slice(0,7).map(x=>h("li",{},[h("div",{},[h("b",{text:"For "+day(x.day,{weekday:"long",month:"long",day:"numeric"})+" on"}),h("small",{text:x.stamps.length?`Stamped ${at(x.stamps[0].at)} by ${list(x.stamps.map(s=>s.by))}`+(x.ok?"":". Too late, so it isn’t graded"):"Waiting for its time stamp"}),h("code",{text:x.sha256.slice(0,16)+"…",title:x.sha256})]),
      h("span",{},[h("a",{href:V.replace("verif/","")+x.file,text:"Forecasts"}),...x.stamps.map(s=>h("a",{href:V.replace("verif/","")+s.file,text:s.by+" stamp"}))])]))),
      D.graded.length?h("p",{},["Graded numbers, one spreadsheet a day: ",...D.graded.slice(0,7).flatMap((d,i)=>[i?", ":"",h("a",{href:`${V}graded/${d}.csv`,text:day(d,{month:"short",day:"numeric"})})])]):null,rules()].filter(Boolean)));
  return out;
};
