// The model scoreboard (scoreboard.html). Live grades come from verif/score.json (scripts/verify.py); storm reports from
// storms.json; the guess game stays on this device and is graded from the same airport readings as the models.
window.scoreboardPage=async function(){
  const V="https://maps.communicatewx.com/verif/",O="CommunicateWeather One",OS="CW One Short Range",ME=new Set(["cwxai","cwxaiens","cwxhr"]);
  const NM={cwxai:O,cwxaiens:"CW One Ensemble",cwxhr:OS,cwxnws:"Ours and the Weather Service, combined",nws:"Weather Service",hrrr:"HRRR",rrfs:"RRFS",ifs:"Euro",gdps:"Canadian",aifs:"Euro AI",gefs:"GFS ensemble",gfs:"GFS",aigfs:"GFS AI",ukmo:"UK Met Office"};
  const CITY=Object.fromEntries("KABQ Albuquerque|KALB Albany|KAMA Amarillo|KATL Atlanta|KAUS Austin|KAVL Asheville|KBDL Hartford|KBGR Bangor|KBHM Birmingham|KBIL Billings|KBIS Bismarck|KBNA Nashville|KBOI Boise|KBOS Boston|KBTV Burlington|KBUF Buffalo|KBWI Baltimore|KBZN Bozeman|KCAE Columbia|KCAR Caribou|KCHS Charleston|KCID Cedar Rapids|KCLE Cleveland|KCLT Charlotte|KCMH Columbus|KCON Concord|KCOS Colorado Springs|KCRW Charleston|KCVG Cincinnati|KCYS Cheyenne|KDCA Washington|KDEN Denver|KDFW Dallas|KDLH Duluth|KDSM Des Moines|KDTW Detroit|KELP El Paso|KERI Erie|KEUG Eugene|KFAR Fargo|KFAT Fresno|KFLG Flagstaff|KFSD Sioux Falls|KFWA Fort Wayne|KGEG Spokane|KGJT Grand Junction|KGRB Green Bay|KGRR Grand Rapids|KGSP Greenville|KGTF Great Falls|KHSV Huntsville|KIAH Houston|KICT Wichita|KIDA Idaho Falls|KILM Wilmington|KIND Indianapolis|KJAN Jackson|KJAX Jacksonville|KJFK New York|KLAS Las Vegas|KLAX Los Angeles|KLBB Lubbock|KLEX Lexington|KLFI Hampton|KLIT Little Rock|KLNK Lincoln|KMAF Midland|KMCI Kansas City|KMCO Orlando|KMDT Harrisburg|KMEM Memphis|KMFR Medford|KMIA Miami|KMKE Milwaukee|KMOB Mobile|KMSN Madison|KMSO Missoula|KMSP Minneapolis|KMSY New Orleans|KOKC Oklahoma City|KOMA Omaha|KORD Chicago|KORF Norfolk|KPDX Portland|KPHL Philadelphia|KPHX Phoenix|KPIA Peoria|KPIT Pittsburgh|KPVD Providence|KPWM Portland|KRAP Rapid City|KRDU Raleigh|KRIC Richmond|KRNO Reno|KROA Roanoke|KROC Rochester|KSAC Sacramento|KSAN San Diego|KSAT San Antonio|KSAV Savannah|KSBN South Bend|KSDF Louisville|KSEA Seattle|KSFO San Francisco|KSGF Springfield|KSHV Shreveport|KSLC Salt Lake City|KSTL St. Louis|KSYR Syracuse|KTLH Tallahassee|KTPA Tampa|KTUL Tulsa|KTUS Tucson|KTYS Knoxville".split("|").map(x=>[x.slice(0,4),x.slice(5)]));
  const J=async u=>{const r=await fetch(u);if(!r.ok)throw new Error(r.status);return r.json()};
  const p=(t,c)=>h("p",{class:c||false},t),nt=t=>p(t,"nt"),h2=t=>h("h2",{text:t}),deg=v=>v.toFixed(1)+"°",dayTxt=d=>d+(+d===1?" day ahead":" days ahead");
  const pills=(items,cur,pick,label)=>h("div",{class:"sb-pills",role:"group","aria-label":label},items.map(([v,t])=>h("button",{type:"button",text:t,"aria-pressed":String(v===cur),onclick(){pick(v)}})));
  // rows: [name, value, text, class]; the bars grow from zero
  const bars=(rows,max)=>h("ol",{class:"sb-bars"},rows.map(([n,v,t,c])=>{const i=h("i");i.style.width=Math.min(100,v/max*100)+"%";return h("li",{class:c||false},[h("span",{text:n}),h("span",{class:"sb-tr"},[i]),h("b",{text:t})])}));
  const redraw=(el,f)=>{const lab=document.activeElement&&el.contains(document.activeElement)?document.activeElement.textContent:null;el.replaceChildren(...f().filter(Boolean));if(lab)[...el.querySelectorAll("button")].find(b=>b.textContent===lab)?.focus()};

  // Test results: past runs the models never trained on (July to December 2026)
  const K={
    "Temperature":{t:"Average temperature miss. Shorter is better.",f:deg,src:"Checked against NOAA’s hourly analysis. The HRRR stops at two days.",d:{"Later today":{[O]:1.08,"Euro AI":1.68,"Euro":2.03,"HRRR":1.58,"GFS":2.20},"Tomorrow":{[O]:1.27,"Euro AI":1.75,"Euro":1.93,"HRRR":1.86,"GFS":2.16},"In 2 days":{[O]:1.36,"Euro AI":1.80,"Euro":2.17,"HRRR":2.16,"GFS":2.43},"Days 3 to 5":{[O]:1.69,"Euro AI":2.00,"Euro":2.40,"GFS":2.73},"After day 5":{[O]:3.63,"Euro AI":3.91,"Euro":4.37,"GFS":4.82}}},
    "Rain and snow areas":{hi:1,t:"How well the wet areas matched. Longer is better.",f:v=>Math.round(v)+"%",src:"Checked against NOAA’s hourly analysis. The HRRR stops at two days.",d:{"Later today":{[O]:54.1,"Euro AI":50.2,"Euro":45.9,"HRRR":44.2,"GFS":41.3},"Tomorrow":{[O]:48.2,"Euro AI":46.8,"Euro":40.8,"HRRR":37,"GFS":37.1},"In 2 days":{[O]:46.5,"Euro AI":45,"Euro":38.8,"HRRR":33.6,"GFS":35.9}}},
    "Snowfall":{t:"Average snowfall miss where an inch or more fell. Shorter is better.",f:v=>v.toFixed(1)+"″",src:"Checked against NOAA’s daily snow measurements.",d:{"Day 1":{[O]:1.30,"Euro AI":1.43,"Euro":1.47,"GFS":1.79,"HRRR":1.83},"Day 3":{[O]:1.56,"Euro AI":1.71,"Euro":1.80,"GFS":2.11}}},
    "Next 48 hours":{t:"Average temperature miss across the lower 48 states. Shorter is better.",f:deg,short:1,src:"Checked against NOAA’s hourly analysis, on days it never trained on, 2024 to 2026.",d:{"Hours 3 to 12":{[OS]:1.64,"HRRR":2.13,"Euro AI":2.14,"GFS":2.83},"Hours 15 to 24":{[OS]:2.00,"HRRR":2.69,"Euro AI":2.34,"GFS":3.31},"Hours 27 to 36":{[OS]:2.03,"HRRR":2.85,"Euro AI":2.32,"GFS":3.19},"Hours 39 to 48":{[OS]:2.30,"HRRR":3.28,"Euro AI":2.52,"GFS":3.58}}}};
  const S={kind:"Temperature",lead:"Tomorrow",day:"1",set:"t",town:null};
  const test=h("div",{class:"sb-card"}),live=h("div",{class:"sb-card"}),liveSay=h("div",{class:"sb-say"}),storms=h("div",{class:"sb-sec",style:"gap:88px"}),town=h("div",{class:"sb-card",style:"padding-top:44px;padding-bottom:44px"}),game=h("div",{class:"sb-card"});
  let means=()=>null,drawLive2=null;      // means: a number in plain words (scores.js)
  const drawTest=()=>redraw(test,()=>{const k=K[S.kind],L=Object.keys(k.d);if(!k.d[S.lead])S.lead=L[Math.min(1,L.length-1)];
    const r=Object.entries(k.d[S.lead]).sort((a,b)=>k.hi?b[1]-a[1]:a[1]-b[1]),mx=k.hi?60:Math.max(...r.map(x=>x[1]))*1.05;
    return[pills(Object.keys(K).map(x=>[x,x]),S.kind,v=>{S.kind=v;drawTest()},"What to grade"),pills(L.map(x=>[x,x]),S.lead,v=>{S.lead=v;drawTest()},"How far ahead"),h("h3",{text:k.t}),bars(r.map(([n,v])=>[n,v,k.f(v),n===O||n===OS?"me":""]),mx),nt((k.short?"Test on past runs. ":"Test on past runs, July to December 2026. ")+k.src+" The Weather Service isn’t in this test, but it’s in the one below."),k.hi?null:means(r[0][0],r[0][1],S.kind==="Snowfall"?"sn":"t")]});
  drawTest();
  // The same kind of test at 114 towns, against the official daily reports and with the Weather Service in it (numbers: test-2026.csv, rules: grading.html)
  const OF={Highs:{"1":{"Weather Service":1.935,[O]:2.38,"Euro AI":2.39,"Euro":2.871,"GFS":2.922,"HRRR":2.896},"2":{"Weather Service":2.224,[O]:2.575,"Euro AI":2.541,"Euro":3.086,"GFS":3.172}},Lows:{"1":{"Weather Service":2.086,[O]:2.358,"Euro AI":2.383,"Euro":2.776,"GFS":3.603,"HRRR":2.629},"2":{"Weather Service":2.238,[O]:2.449,"Euro AI":2.473,"Euro":2.892,"GFS":3.736}},Rain:{"1":{"Weather Service":0.226,[O]:0.257,"Euro AI":0.237,"Euro":0.261,"GFS":0.266,"HRRR":0.291},"2":{"Weather Service":0.253,[O]:0.266,"Euro AI":0.251,"Euro":0.283,"GFS":0.286}}},OK_={Highs:"high",Lows:"low",Rain:"rain total"},official=h("div",{class:"sb-card"});let ok_="Highs",ol_="1";
  const drawOfficial=()=>redraw(official,()=>{const r=Object.entries(OF[ok_][ol_]).sort((a,b)=>a[1]-b[1]),wet=ok_==="Rain";
    return[pills(Object.keys(OF).map(x=>[x,x]),ok_,v=>{ok_=v;drawOfficial()},"What to grade"),pills([["1","1 day ahead"],["2","2 days ahead"]],ol_,v=>{ol_=v;drawOfficial()},"Days ahead"),h("h3",{text:`Average miss on the ${OK_[ok_]}. Shorter is better.`}),
      bars(r.map(([n,v])=>[n,v,wet?v.toFixed(2)+"″":deg(v),n===O?"me":""]),r.at(-1)[1]*1.05),nt((wet?"Towns where a tenth of an inch or more fell or was forecast. Snow counts melted. ":"")+(ol_==="2"?"The HRRR isn’t in this one, because it doesn’t reach the end of the second day.":"The Weather Service’s forecasts came out about 11 hours after the models’ start time.")),means(r[0][0],r[0][1],wet?"pr":"t")]});
  drawOfficial();

  const week=h("div",{hidden:true}),called=h("div",{hidden:true}),locked=h("div",{hidden:true});      // filled by proof.js
  const maps=h("section",{class:"sb-two r",id:"every-map",hidden:true});
  const at={},slot=id=>at[id]=h("div",{hidden:true});      // filled by scores.js
  const main=h("div",{class:"sb nounits"},[
    h("section",{class:"sb-two"},[h("div",{class:"sb-say"},[h("h1",{text:"Our model missed the next day’s temperature by 1.3°. The GFS missed by 2.2°."}),
      p("That is a test: runs from July to December 2026 that our model never trained on. Live grades from this week are below."),h("a",{class:"sb-btn",href:"#live",text:"See this week’s live grades"})]),test]),
    h("nav",{class:"sb-jump sb-in","aria-label":"On this page"},[["explain","What the numbers mean"],["map","Town map"],["report-card","Report card"],["live","This week"],["storms","Storms"],["misses","Our worst misses"],["changes","What we changed"],["guess","Beat the forecast"]].map(([i,t])=>h("a",{href:"#"+i,text:t}))),
    slot("explain"),h("section",{class:"sb-two r",id:"official"},[official,h("div",{class:"sb-say"},[h2("At 114 towns, the Weather Service was closest"),p("We graded 180 evenings of past forecasts, July to December 2026, against the official daily reports. The Weather Service came out ahead of every model a day ahead. CommunicateWeather One beat the GFS, the Euro and the HRRR, and tied the Euro AI on highs and lows."),
      nt("Our model in this test learned only from data before July. We’ve changed it since, and the locked forecasts will show if that helped."),h("p",{class:"nt"},[h("a",{href:"grading.html#test",text:"How we ran it"})," · ",h("a",{href:"test-2026.csv",text:"Get the numbers"})])])]),
    slot("map"),slot("versus"),slot("often"),week,h("section",{class:"sb-two r",id:"live"},[live,liveSay]),maps,called,storms,slot("misses"),slot("months"),slot("changes"),town,
    h("section",{class:"sb-two",id:"guess"},[h("div",{class:"sb-say"},[h2("Think you can beat the forecast?"),p("Guess tomorrow’s high in your town. Lock it in, come back the day after, and see who was closest."),nt("Your guess stays on this device. Nothing is sent to us.")]),game]),
    h("section",{class:"sb-sec"},[h("div",{class:"sb-in"},[h2("How the grading works")]),h("ol",{class:"sb-steps"},[["Locked","Every evening each model’s newest forecast is sealed. Outside services sign the time, so nobody can say we changed it."],["Checked","Highs, lows, rain and snow are compared with the National Weather Service’s official daily reports. The live grades use hourly airport readings."],["Graded","Every model is graded the same way, on the same towns and days. Losses stay on the page."]].map(([a,b])=>h("li",{class:"sb-card"},[h("h3",{text:a}),p(b)]))),
      h("div",{class:"sb-in"},[p("The National Weather Service forecast is saved four times a day and graded the same way. We won’t call our model the best until it has 30 days of live grades."),
        h("p",{class:"nt"},[h("a",{href:"grading.html",text:"Read the full rules"})," · ",h("a",{href:"accuracy.html",text:"See the full accuracy tables"})," · ",h("a",{href:"cwone.html",text:"How CommunicateWeather One works"})])])]),locked]);
  app.append(main);
  window.scoreCards().then(C=>{["explain","map","versus","often","misses","months","changes"].forEach(id=>at[id].replaceWith(C.sec(id,["versus","misses","changes"].includes(id))));
    means=C.means;drawTest();drawOfficial();if(drawLive2)drawLive2();if(location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView()}).catch(e=>{console.warn("score cards:",e);Object.values(at).forEach(x=>x.remove());main.querySelectorAll(".sb-jump a").forEach(a=>{if(!document.getElementById(a.hash.slice(1)))a.remove()})});
  window.proofParts({J,V,p,nt,h2,pills,bars,redraw,NM,ME}).then(x=>{week.replaceWith(x.week);x.storms.childElementCount?called.replaceWith(x.storms):called.remove();x.locks.childElementCount?locked.replaceWith(x.locks):locked.remove()}).catch(e=>{console.warn("locked forecasts:",e);week.remove();called.remove();locked.remove()});

  // every kind of map, graded once a day from the maps themselves (scripts/blend/mapscore.py)
  J("https://maps.communicatewx.com/aimodel/maps/scores.json?t="+Math.floor(Date.now()/6e5)).then(M=>{
    if(!M.rows||!M.rows.length)return;
    const Q={m:M.rows.some(x=>x.m==="cwxai")?"cwxai":"cwxhr",f:null,h:null},key=x=>x.f+"|"+x.what,un=u=>/^[°%]/.test(u)?u:u==="share right"||!u?"":" "+u,card=h("div",{class:"sb-card"});
    const txt=(x,v)=>x.better==="high"?Math.round(v*100)+"%":v+un(x.unit),lead=n=>n<=48?n+" hours":n/24+" days",name=x=>x.name+(x.what==="average miss"?"":x.what==="near freezing"?": right type":", "+x.what);
    const draw=()=>{const R=M.rows.filter(x=>x.m===Q.m),F=[...new Map(R.map(x=>[key(x),name(x)]))];if(!F.some(x=>x[0]===Q.f))Q.f=F[0][0];const L=R.filter(x=>key(x)===Q.f);if(!L.some(x=>x.h===Q.h))Q.h=L[0].h;
      const x=L.find(y=>y.h===Q.h),hi=x.better==="high",r=Object.entries(x.v).sort((a,b)=>hi?b[1]-a[1]:a[1]-b[1]),both=new Set(M.rows.map(y=>y.m)).size>1;
      redraw(card,()=>[both?pills([["cwxai","16-day model"],["cwxhr","Short range"]],Q.m,v=>{Q.m=v;draw()},"Which of our models"):null,
        h("select",{"aria-label":"Kind of map",onchange(e){Q.f=e.target.value;draw()}},F.map(([v,t])=>h("option",{value:v,text:t,selected:v===Q.f||false}))),pills(L.map(y=>[y.h,lead(y.h)]),Q.h,v=>{Q.h=v;draw()},"How far ahead"),
        h("h3",{text:hi?(x.what==="near freezing"?"How often the type was right. Longer is better.":"How well the areas matched. Longer is better."):"Average miss. Shorter is better."}),bars(r.map(([n,v])=>[NM[n]||n,v,txt(x,v),ME.has(n)?"me":""]),hi?1:Math.max(...r.map(y=>y[1]))*1.05),
        nt(`${x.n} ${x.n===1?"forecast":"forecasts"} graded so far. A model is left out when it has no such map or doesn’t go that far.`)])};
    draw();maps.replaceChildren(card,h("div",{class:"sb-say"},[h2("Every kind of map, graded"),p("Once a day we grade the maps themselves, not only the towns: same runs, same hours, same measurements for every model."),
      nt("Ground maps are checked against NOAA’s analysis of measurements, snowfall against NOAA’s snowfall analysis, and precipitation type against airport reports. Upper air is checked halfway between the GFS and Euro analyses, storm maps against the HRRR’s, which helps those models a little. A few days are too few to name a winner.")]));maps.hidden=false}).catch(()=>{});
  J("storms.json").then(L=>storms.replaceChildren(...L.map(s=>h("section",{class:"sb-two"},[h("div",{class:"sb-say"},[h2("Storm report: "+s.title),...s.say.map(t=>p(t))]),h("div",{class:"sb-card"},[h("h3",{text:s.head}),bars(s.rows.map(r=>[r[0],r[2],r[3],r[4]]),s.max),nt(s.note)])])))).catch(()=>storms.remove());

  let D=null;try{D=await J(V+"score.json?t="+Math.floor(Date.now()/6e5))}catch(e){}
  const W=D&&D.win&&D.win["7"];
  if(!W||!Object.keys(W.models||{}).length){live.replaceChildren(h("h3",{text:"The live grades didn’t load"}),p("Try again in a minute."));liveSay.replaceChildren(h2("Live grades"));town.remove()}
  else{
    const fd=d=>new Date(Date.UTC(+d.slice(0,4),+d.slice(4,6)-1,+d.slice(6,8),12)).toLocaleDateString("en-US",{month:"long",day:"numeric",timeZone:"UTC"});
    const get=(set,d)=>Object.entries(W.models).filter(([,m])=>m[set]&&m[set][d]&&m[set][d][2]>=200).map(([id,m])=>[id,m[set][d][0]]).sort((a,b)=>a[1]-b[1]);
    const NEW=window.newModels(D),nm=id=>(NM[id]||id)+(NEW.has(id)?" (new)":""),newNote=r=>r.some(x=>NEW.has(x[0]))?" Models marked “new” have only a day or so of grades, so they can’t win yet.":"";
    const hasE=Object.values(W.models).some(m=>m.e&&Object.keys(m.e).length);
    const drawLive=()=>{const days=[1,2,3,4,5,6,7].map(String).filter(d=>get(S.set,d).length);if(!days.includes(S.day))S.day=days[0];const r=get(S.set,S.day);
      redraw(live,()=>[hasE?pills([["t","Whole country"],["e","Eastern US"]],S.set,v=>{S.set=v;drawLive()},"Where"):null,pills(days.map(d=>[d,d==="1"?"1 day ahead":d]),S.day,v=>{S.day=v;drawLive()},"Days ahead"),
        h("h3",{text:"Average temperature miss, "+dayTxt(S.day)}),bars(r.map(([id,v])=>[nm(id),v,deg(v),ME.has(id)?"me":""]),Math.max(7,...r.map(x=>x[1]))),
        nt((r.some(x=>x[0]==="cwxai")?"":"CommunicateWeather One’s first live grade at this range hasn’t come in yet. ")+(S.set==="e"?"Airports in the East only, so every model here is graded on the same towns.":"Our short-range model covered only the East until December 29, 2026.")+newNote(r)),r.length?means(NM[r[0][0]]||r[0][0],r[0][1]):null])};
    drawLive();drawLive2=drawLive;
    const top=[1,2,3,4,5,6,7].map(d=>get("t",String(d)).find(x=>!NEW.has(x[0]))).filter(Boolean).map(x=>x[0]),win=top[0],all=top.every(x=>x===win),n=NM[win]||win,mine=ME.has(win);
    liveSay.replaceChildren(h2(mine?"This week, our model was closest a day ahead":`This week, the ${n} is the one to beat`),p(`It has been closest ${all?`at every range from one to ${top.length} days ahead`:"one day ahead"}${NEW.size?", among those with a full week of grades":""}. These are real grades from about ${D.airports||115} airports for ${fd(W.from)} to ${fd(W.to)}.`),
      nt("Source: airport readings compared with each model’s saved forecast. One week is short, and a quiet week is easier than a stormy one."));

    const T=(D.towns||[]).filter(t=>t.m&&Object.keys(t.m).length).map(t=>({...t,n:CITY[t.id]||t.n,st:t.id==="KCVG"?"OH":t.st})).sort((a,b)=>a.n.localeCompare(b.n)),mt=typeof myTown==="function"?myTown():null;
    const near=mt&&mt.lat!=null&&T.length?T.slice().sort((a,b)=>((a.lat-mt.lat)**2+(a.lon-mt.lon)**2*.6)-((b.lat-mt.lat)**2+(b.lon-mt.lon)**2*.6))[0]:null;
    S.town=(near||T.find(t=>t.id==="KDCA")||T[0]||{}).id;
    const pick=(cb,lab)=>{const s=h("select",{"aria-label":lab,onchange(){S.town=s.value;drawTown();drawGame()}},T.map(t=>h("option",{value:t.id,text:`${t.n}, ${t.st}`,selected:t.id===S.town})));return s};
    const drawTown=()=>{const t=T.find(x=>x.id===S.town);if(!t){town.remove();return}const r=Object.entries(t.m).sort((a,b)=>a[1]-b[1]),w=(r.find(x=>!NEW.has(x[0]))||r[0])[0];
      town.replaceChildren(h2(`In ${t.n}, ${ME.has(w)?"":"the "}${(NM[w]||w).replace(/^Our/,"our")} has been closest`),p("Pick a town. The closest model changes from place to place."),h("div",{},[pick(0,"Town")]),bars(r.map(([id,v])=>[nm(id),v,deg(v),ME.has(id)?"me":""]),Math.max(7,...r.map(x=>x[1]))),nt("Average temperature miss for forecasts one to three days ahead over the last 30 days, at this airport."+newNote(r)))};

    // ---- the guess game: tomorrow's highest hourly reading, midnight to midnight in the town's own time
    const KEY="cwx-guess";let G=[];try{G=JSON.parse(localStorage.getItem(KEY)||"[]")}catch(e){}if(!Array.isArray(G))G=[];
    const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(G.slice(-30)))}catch(e){}};
    const zone=t=>({AK:"America/Anchorage",HI:"Pacific/Honolulu",AZ:"America/Phoenix"})[t.st]||(["WA","OR","CA","NV"].includes(t.st)?"America/Los_Angeles":["MT","WY","CO","UT","NM","ID"].includes(t.st)||t.id==="KELP"?"America/Denver":["ND","SD","NE","KS","OK","TX","MN","IA","MO","AR","LA","WI","IL","MS","AL"].includes(t.st)||["KBNA","KMEM"].includes(t.id)?"America/Chicago":"America/New_York");
    const loc=(ms,z)=>new Date(ms).toLocaleDateString("en-CA",{timeZone:z});
    const span=(date,z)=>{const m=Date.parse(date+"T00:00:00Z"),H=[];for(let i=-14;i<=40;i++)if(loc(m+i*36e5,z)===date)H.push(m+i*36e5);return H};
    const nice=d=>new Date(d+"T12:00:00Z").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric",timeZone:"UTC"});
    let IX=null;const FC={};
    const fcHigh=async(m,id,H)=>{try{IX=IX||await J(V+"index.json?t="+Math.floor(Date.now()/6e5));const tag=(IX[m]||[]).at(-1);if(!tag)return null;const F=FC[m]=FC[m]||await J(V+`fc/${m}/${tag}.json`),r0=Date.parse(F.run+"Z"),a=F.ap[id]&&F.ap[id].t;if(!a)return null;const at={};F.hours.forEach((x,i)=>{if(a[i]!=null)at[r0+x*36e5]=a[i]});const v=H.map(x=>at[x]).filter(x=>x!=null);return v.length>=H.length-2?Math.round(Math.max(...v)):null}catch(e){return null}};
    const grade=async g=>{const t=T.find(x=>x.id===g.id);if(!t||g.real!=null)return;const H=span(g.date,zone(t));if(Date.now()<H.at(-1)+36e5)return;const ds=[...new Set(H.map(x=>new Date(x).toISOString().slice(0,10).replaceAll("-","")))];
      try{const o=await Promise.all(ds.map(d=>J(V+`obs/${d}.json`))),v=H.map(x=>{const q=new Date(x).toISOString(),r=(o[ds.indexOf(q.slice(0,10).replaceAll("-",""))][g.id]||{})[String(+q.slice(11,13))];return r?r[0]:null}).filter(x=>x!=null);if(v.length>=20){g.real=Math.round(Math.max(...v));save()}}catch(e){}};
    let turn=0;
    async function drawGame(){const me=++turn,t=T.find(x=>x.id===S.town);if(!t)return;const z=zone(t),date=loc(Date.now()+864e5,z),H=span(date,z);
      const [nws,hr]=await Promise.all([fcHigh("nws",t.id,H),fcHigh("cwxhr",t.id,H)]),ref=nws??hr??await fcHigh("hrrr",t.id,H)??await fcHigh("rrfs",t.id,H);if(me!==turn)return;
      let cur=G.find(g=>g.id===t.id&&g.date===date);const mid=cur?cur.guess:ref!=null?ref:50,big=h("b",{text:mid+"°"});
      const sl=h("input",{type:"range",id:"sb-g",min:mid-25,max:mid+25,value:mid,disabled:!!cur,oninput(){big.textContent=sl.value+"°";btn.textContent=`Lock in ${sl.value}°`}});
      const btn=h("button",{type:"button",class:"sb-btn"+(cur?" q":""),text:cur?"Change my guess":`Lock in ${mid}°`,onclick(){if(cur)G=G.filter(g=>g!==cur);else G.push({id:t.id,n:t.n,date,guess:+sl.value,nws,hr,at:Date.now()});save();drawGame()}});
      const done=G.filter(g=>g.real!=null).slice(-3).reverse(),off=(a,b)=>Math.abs(a-b);
      game.replaceChildren(h("div",{},[pick(0,"Town for your guess")]),h("label",{for:"sb-g",style:"font-size:18px;color:var(--c2)",text:`The high on ${nice(date)}`}),
        h("div",{class:"sb-g"},[big,nws!=null?h("p",{},["Weather Service",h("br"),h("strong",{style:"color:#f4f8fc",text:nws+"°"})]):null].filter(Boolean)),sl,btn,
        h("p",{class:"nt","aria-live":"polite",text:cur?`Locked at ${cur.guess}°. Your grade is ready the morning after.`:"You can change it until midnight tonight."}),
        ...done.map(g=>h("p",{class:"nt",text:`${g.n}, ${nice(g.date)}: the high was ${g.real}°. You missed by ${off(g.guess,g.real)}°${g.nws!=null?`, the Weather Service by ${off(g.nws,g.real)}°`:""}${g.hr!=null?`, our short-range model by ${off(g.hr,g.real)}°`:""}.`})))}
    drawTown();drawGame();
    Promise.all(G.map(grade)).then(()=>{if(G.some(g=>g.real!=null))drawGame()});
  }
};
