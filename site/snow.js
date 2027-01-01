/* The Snow pages: Is your state getting snow (snow.html, plus one page per state made by scripts/build.py),
   Who got the most snow (snow-totals.html) and This winter's snow race (snow-race.html).
   Numbers: x/snow.json on the map storage, written every hour by scripts/snowdata.py. State shapes: us.json. */
(function(){
const NM={AL:"Alabama",AZ:"Arizona",AR:"Arkansas",CA:"California",CO:"Colorado",CT:"Connecticut",DE:"Delaware",DC:"Washington, DC",FL:"Florida",GA:"Georgia",ID:"Idaho",IL:"Illinois",IN:"Indiana",IA:"Iowa",KS:"Kansas",KY:"Kentucky",LA:"Louisiana",ME:"Maine",MD:"Maryland",MA:"Massachusetts",MI:"Michigan",MN:"Minnesota",MS:"Mississippi",MO:"Missouri",MT:"Montana",NE:"Nebraska",NV:"Nevada",NH:"New Hampshire",NJ:"New Jersey",NM:"New Mexico",NY:"New York",NC:"North Carolina",ND:"North Dakota",OH:"Ohio",OK:"Oklahoma",OR:"Oregon",PA:"Pennsylvania",RI:"Rhode Island",SC:"South Carolina",SD:"South Dakota",TN:"Tennessee",TX:"Texas",UT:"Utah",VT:"Vermont",VA:"Virginia",WA:"Washington",WV:"West Virginia",WI:"Wisconsin",WY:"Wyoming",AK:"Alaska",HI:"Hawaii"};
const slug=s=>s==="DC"?"washington-dc":NM[s].toLowerCase().replace(/ /g,"-"),stUrl=s=>`snow-${slug(s)}.html`;
const CH=[[80,"#0b4fa8","#fff","80% or more"],[50,"#2f7fd8","#fff","50 to 79%"],[20,"#8dbdee","#0e1b2a","20 to 49%"],[1,"#d5e6f7","#0e1b2a","1 to 19%"],[0,"#eef1f4","#4d5f70","0%"]],chOf=v=>CH.find(x=>v>=x[0]);
const SZ=[[12,"#6b2fa8","12 in or more"],[6,"#1f5fc0","6 to 12 in"],[3,"#4f9be8","3 to 6 in"],[0,"#a9cdf3","Under 3 in"]],szOf=v=>SZ.find(x=>v>=x[0]);
const inch=v=>v<.1?"0 in":(v<10?String(+v.toFixed(1)):String(Math.round(v)))+" in",inch1=v=>String(+v.toFixed(1))+" in";
const day=(t,o={weekday:"long",month:"long",day:"numeric"})=>new Date(t*1000).toLocaleDateString("en-US",o),part=t=>{const H=new Date(t*1000).getHours();return H<5?"overnight":H<12?"morning":H<17?"afternoon":H<21?"evening":"night"};
const ago=t=>{const m=Math.round((Date.now()/1000-t)/60);return m<2?"just now":m<90?`${m} minutes ago`:`${Math.round(m/60)} hours ago`};
const NS="http://www.w3.org/2000/svg",el=(n,a={},t)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;return e};
// small eastern states get their number beside the map, with a thin line to the state
const OUT={NH:[852,44],VT:[762,58],MA:[968,178],RI:[968,202],CT:[968,226],NJ:[904,268],DE:[904,292],MD:[904,316],DC:[904,340]};
let US,X,TOWNS=null;const phone=()=>document.documentElement.classList.contains("phone"),VW=()=>US.w+(D.view==="chance"&&!phone()?44:0);
const getJ=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
const n0=Math.PI/180,A1=(Math.sin(29.5*n0)+Math.sin(45.5*n0))/2,AC=Math.cos(29.5*n0)**2+2*A1*Math.sin(29.5*n0),R0=Math.sqrt(AC-2*A1*Math.sin(37.5*n0))/A1;
const xy=(la,lo)=>{const R=Math.sqrt(AC-2*A1*Math.sin(la*n0))/A1,t=A1*(lo+96)*n0;return[R*Math.sin(t)*US.k+US.x,-(R0-R*Math.cos(t))*US.k+US.y]};     // the same projection us.json was made with
const town=(id,name)=>{const t=TOWNS&&TOWNS[id];return t?t[1]:String(name).replace(/ (International|Regional|Municipal|Memorial|County|Executive|National)?( Airport| Airpark| Field)?( \/.*)?$/i,"").replace(/ (Regional|Municipal|International)$/i,"")};
const tabs=v=>h("nav",{class:"sn-tabs","aria-label":"Snow pages"},[["chance","snow.html","Is your state getting snow?"],["totals","snow-totals.html","Who got the most?"],["race","snow-race.html","This winter's snow race"]].map(([k,u,t])=>h("a",{href:u,text:t,"aria-current":k===v?"page":false})));
const legend=(L)=>h("div",{class:"n2-lg"},L.map(([c,t])=>{const i=h("i");i.style.background=c;return h("span",{},[i,t])}));
const base=(lab,fill)=>{const g=el("svg",{viewBox:`0 0 ${VW()} ${US.h}`,class:"sn-map",role:"img","aria-label":lab});for(const s in US.st)g.append(el("path",{d:US.st[s][0],"data-s":s,fill:fill(s)}));return g};
function shareBtn(label,o){const b=h("button",{class:"fsb",type:"button",text:label,async onclick(){b.disabled=true;try{const c=await picture(o()),bl=await new Promise(r=>c.toBlob(r,"image/png")),f=new File([bl],o().file+".png",{type:"image/png"});
    if(matchMedia("(pointer:coarse)").matches&&navigator.canShare&&navigator.canShare({files:[f]})){try{await navigator.share({files:[f],url:o().url});b.disabled=false;return}catch(e){if(e&&e.name==="AbortError"){b.disabled=false;return}}}
    const a=h("a",{href:URL.createObjectURL(bl),download:f.name});document.body.append(a);a.click();a.remove();b.textContent="Picture saved";setTimeout(()=>{b.textContent=label},3000)}catch(e){b.textContent="Couldn't make the picture"}b.disabled=false}});return b}
// A square picture for posts: the title, one big number and the map
async function picture(o){const W=1080,cv=document.createElement("canvas");cv.width=cv.height=W;const c=cv.getContext("2d");try{await document.fonts.load('700 60px "Barlow Condensed"')}catch(e){}
  const tx=(t,x,y,s,col,al="left",max=950)=>{let z=s;do{c.font=`700 ${z}px "Barlow Condensed",Barlow,sans-serif`;z-=2}while(c.measureText(t).width>max&&z>20);c.textAlign=al;c.fillStyle=col;c.fillText(t,x,y)};
  c.fillStyle="#0a1b30";c.fillRect(0,0,W,W);c.save();c.translate(56,44);c.scale(1.5,1.5);c.strokeStyle="#fff";for(const[f,d,w]of LOGO){const q=new Path2D(d);c.fillStyle=f;c.fill(q);if(w){c.lineWidth=w;c.stroke(q)}}c.restore();
  tx(day(Date.now()/1000,{month:"short",day:"numeric"}),W-60,92,34,"#cfdbe8","right");tx(o.title,60,200,68,"#fff");tx(o.big,60,300,92,"#f2a900");tx(o.sub,60,356,38,"#cfdbe8");
  const s=960/US.w,y0=392;c.save();c.translate(60,y0);c.scale(s,s);for(const k in US.st){const q=new Path2D(US.st[k][0]);c.fillStyle=o.fill(k);c.fill(q);c.strokeStyle="#0a1b30";c.lineWidth=1.4;c.stroke(q)}
  if(o.on){c.strokeStyle="#f2a900";c.lineWidth=5;c.lineJoin="round";c.stroke(new Path2D(US.st[o.on][0]))}
  (o.dots||[]).forEach(([x,y,r,f])=>{c.beginPath();c.arc(x,y,r*1.25,0,7);c.fillStyle=f;c.fill()});c.restore();
  tx(o.foot,60,W-40,32,"#cfdbe8","left",560);tx("communicatewx.com",W-60,W-40,50,"#f2b230","right");return cv}
const wait=t=>h("p",{class:"note loadmsg",text:t||"Loading…"});
const stale=o=>Date.now()/1000-o.at>4*3600?h("p",{class:"note sn-late",text:`These numbers were last updated ${ago(o.at)}. Newer ones are late.`}):null;
const row=(t,s,v,u)=>h(u?"a":"div",u?{class:"sn-row",href:u}:{class:"sn-row"},[h("span",{},[t,h("small",{text:s})]),h("b",{text:v})]);

// ---------------------------------------------------------------- Is your state getting snow?
function chance(){const S=X.states,ST=D.st,me=myTown(),all=Object.keys(S.st).filter(s=>US.st[s]),top=s=>S.st[s][0];let on=ST||(me&&S.st[me.st]?me.st:all.reduce((a,b)=>Math.abs(top(b)[2]-55)<Math.abs(top(a)[2]-55)?b:a));
  const end=day(S.to),side=h("div",{class:"sn-side"}),pick=h("section",{class:"wk sn-pick"}),svg=base("Chance of an inch of snow in each state in the next 7 days",s=>S.st[s]?chOf(top(s)[2])[1]:"#eef1f4");
  const mark=el("path",{class:"sn-on",fill:"none",d:""});
  for(const s in US.st){if(!S.st[s])continue;const v=top(s)[2],o=OUT[s],[,cx,cy]=US.st[s];if(o)svg.append(el("line",{x1:cx,y1:cy,x2:o[0]-(o[0]>860?22:-4),y2:o[1]+(o[1]<70?6:-4),class:"sn-lead"}));svg.append(el("text",{x:o?o[0]:cx,y:o?o[1]:cy+(phone()?9:5),class:o?"sn-out":"sn-num",fill:o?"":chOf(v)[2],"data-s":s},(o?s+" ":"")+v+"%"))}
  svg.append(mark);svg.addEventListener("click",e=>{const s=e.target.getAttribute&&e.target.getAttribute("data-s");if(s&&S.st[s]){on=s;draw()}});
  const sel=h("select",{"aria-label":"State",onchange(){on=sel.value;draw()}},all.slice().sort((a,b)=>NM[a]<NM[b]?-1:1).map(s=>h("option",{value:s,text:NM[s]})));
  function draw(){const L=S.st[on],b=L[0];sel.value=on;mark.setAttribute("d",US.st[on][0]);
    const near=me&&me.id&&me.st===on&&L.find(r=>r[0]===me.id);
    pick.replaceChildren(...[h("p",{class:"ptl-sub",text:"You picked"}),h("p",{class:"sn-big",text:`${NM[on]}: ${b[2]}%`}),h("p",{class:"ptl-sub",text:b[2]?`Best odds: ${town(b[0],b[1])}${b[6]?`, most likely ${day(b[6],{weekday:"long"})} ${part(b[6])}`:""}`:"No model run has an inch of snow in any town here."}),
      ...(b[2]?[h("div",{class:"sn-two"},[["Most likely there",inch(b[4])],["High end",inch(b[5])]].map(([k,v])=>h("div",{},[h("span",{text:k}),h("b",{text:v})]))) ]:[]),
      near&&near!==b?h("p",{class:"sn-me",text:`${town(near[0],near[1])}: ${near[2]}% chance of an inch`}):null,
      h("div",{class:"sn-btns"},[shareBtn("Share my state",()=>({title:`Is ${NM[on]} getting snow?`,big:`${top(on)[2]}% chance`,sub:`of an inch or more at ${town(top(on)[0],top(on)[1])} by ${day(S.to,{weekday:"long",month:"short",day:"numeric"})}`,fill:s=>S.st[s]?chOf(top(s)[2])[1]:"#eef1f4",on,foot:"What about your state?",file:"snow-"+slug(on),url:`https://communicatewx.com/${stUrl(on)}`})),on===ST?null:h("a",{class:"sn-link",href:stUrl(on),text:`Every town in ${NM[on]} →`})].filter(Boolean))].filter(Boolean));}
  draw();
  const mid=all.filter(s=>top(s)[2]>=15&&top(s)[2]<=85).sort((a,b)=>Math.abs(top(a)[2]-50)-Math.abs(top(b)[2]-50)).slice(0,5),sure=all.filter(s=>top(s)[2]>=80).length;
  side.append(pick,...(ST?[]:[h("section",{class:"wk"},[h("h3",{text:"Closest calls"}),h("p",{class:"ptl-sub",text:mid.length?"States that could go either way":"No toss-ups this week."}),...mid.map(s=>row(NM[s],`Best odds: ${town(top(s)[0],top(s)[1])}`,top(s)[2]+"%",stUrl(s)))])]));
  const say=b=>b[2]>=80?"Yes, very likely.":b[2]>=50?"Probably.":b[2]>=20?"Maybe.":b[2]>=1?"Probably not.":"No.";
  const head=ST?[h("h1",{text:`Is it going to snow in ${NM[ST]}?`}),h("p",{class:"lede sn-say"},[h("b",{text:say(top(ST))+" "}),top(ST)[2]<1?`No town has more than a slim chance of 1 inch or more by ${end}.`:`${town(top(ST)[0],top(ST)[1])} has the best odds in the state: a ${top(ST)[2]}% chance of 1 inch or more by ${end}.`])]
    :[h("h1",{text:"Is your state getting snow?"}),h("p",{class:"lede",text:`The chance of 1 inch or more by ${end}, at the town with the best odds in each state. ${sure?`${sure} states are at 80% or more.`:""}`})];
  const list=ST?h("section",{class:"wk sn-towns"},[h("h3",{text:`Every town in ${NM[ST]}`}),h("p",{class:"ptl-sub",text:"Chance of snow in the next 7 days, best odds first. Tap a town for its full forecast."}),h("div",{class:"sn-tw"},h("table",{},[h("thead",{},h("tr",{},["Town","1 inch or more","3 inches or more","Most likely","High end"].map(t=>h("th",{scope:"col",text:t})))),
      h("tbody",{},S.st[ST].map(r=>{const t=TOWNS&&TOWNS[r[0]];return h("tr",{},[h("th",{scope:"row"},h("a",{href:t?`forecast-${t[0]}.html`:`forecast.html#ap=${r[0]}`,text:S.st[ST].some(q=>q!==r&&town(q[0],q[1])===town(r[0],r[1]))?String(r[1]).replace(/ Airport$/,""):town(r[0],r[1])})),h("td",{text:r[2]+"%"}),h("td",{text:r[3]+"%"}),h("td",{text:inch(r[4])}),h("td",{text:inch(r[5])})])}))]))]):null;
  const runs=Object.entries(S.runs).map(([k,t])=>`${{aifsens:"Euro AI",eps:"Euro",geps:"Canadian",aigefs:"AI GFS"}[k]||k} (${t.slice(8)}Z)`).join(", ");
  app.replaceChildren(tabs("chance"),...head,stale(S)||"",h("div",{class:"sn-g"},[h("section",{class:"wk sn-mapbox"},[svg,h("div",{class:"sn-foot"},[legend(CH.map(x=>[x[1],x[3]])),h("label",{class:"sn-sel"},["State ",sel])])]),side]),list||"",
    h("section",{class:"wk sn-how"},[h("h3",{text:"Where the numbers come from"}),h("p",{text:`About ${S.n} model runs from the ensembles: ${runs}. A state's number is the share of those runs with at least an inch of snow (10 to 1) at its snowiest town, out of the bigger airport towns on this site. High ground between towns can do better. Most likely is the middle run, and high end is what 1 run in 10 beats.`}),h("p",{class:"note",text:`Updated ${ago(S.at)}. Alaska and Hawaii aren't in these numbers yet. This is a model outlook, not an official forecast.`}),
      ST?h("p",{class:"sn-all"},all.sort((a,b)=>NM[a]<NM[b]?-1:1).map(s=>s===ST?h("b",{text:NM[s]}):h("a",{href:stUrl(s),text:NM[s]}))):null].filter(Boolean)))}

// ---------------------------------------------------------------- Who got the most snow?
function totals(){const R=X.reports,L=R.r.filter(r=>US.st[r[4]]),ak=R.r.find(r=>r[4]==="AK"),d=t=>day(t,{month:"short",day:"numeric"}),head=[tabs("totals"),h("h1",{text:"Who got the most snow?"})];
  if(!L.length){app.replaceChildren(...head,h("p",{class:"lede",text:`No snow reports in the lower 48 in the last 48 hours.${ak?` Alaska's biggest was ${inch1(ak[0])} at ${ak[3]}.`:""}`}),h("p",{class:"note",text:`Checked ${ago(R.at)}. This page fills in when the next storm hits.`}));return}
  const svg=base("Snow reports from the last 48 hours",()=>"var(--sn-land)"),pts=L.slice().reverse().map(r=>{const[x,y]=xy(r[1],r[2]);return[x,y,r[0]>=12?6:r[0]>=6?5:r[0]>=3?4:3,szOf(r[0])[1],r]});
  const tip=h("p",{class:"sn-tip",role:"status",text:"Tap a dot for the report."}),say=r=>{tip.textContent=`${inch1(r[0])}, ${r[3]}, ${NM[r[4]]}. ${r[6]?r[6]+", ":""}${new Date(r[5]*1000).toLocaleString("en-US",{weekday:"short",hour:"numeric"})}.`};
  pts.forEach(([x,y,r,f])=>svg.append(el("circle",{cx:x.toFixed(1),cy:y.toFixed(1),r,fill:f,class:"sn-dot"})));
  svg.addEventListener("click",e=>{const b=svg.getBoundingClientRect(),k=VW()/b.width,x=(e.clientX-b.left)*k,y=(e.clientY-b.top)*k;let best=null,bd=(k*18)**2;for(const p of pts){const q=(p[0]-x)**2+(p[1]-y)**2-p[4][0]*.5;if(q<bd){bd=q;best=p}}if(best){say(best[4]);ring.setAttribute("cx",best[0]);ring.setAttribute("cy",best[1]);ring.setAttribute("r",best[2]+4)}});
  const ring=el("circle",{class:"sn-ring",r:0});
  // name the biggest few, far enough apart to read
  const got=[];for(const r of L){const[x,y]=xy(r[1],r[2]);if(got.length>=(phone()?3:4))break;if(got.every(g=>Math.hypot(g.x-x,(g.y-y)*2)>(phone()?260:150))&&r[0]>=3)got.push({x,y,r})}
  const nm=r=>r[3].replace(/^.* of /,"");
  got.forEach(({x,y,r})=>{const t=`${nm(r)}, ${r[4]} ${inch1(r[0]).replace(" in",'"')}`,z=phone()?1.6:1,w=(t.length*8.2+18)*z,l=x+w+14>US.w?x-w-12:x+12;svg.append(el("rect",{x:l,y:y-12*z,width:w,height:24*z,rx:12*z,class:"sn-lab"}),el("text",{x:l+w/2,y:y+5*z,class:"sn-labt"},t))});svg.append(ring);
  const by={};L.forEach(r=>{by[r[4]]=by[r[4]]||r});const S=Object.values(by).slice(0,8),m=L[0];
  const big=h("section",{class:"wk sn-pick"},[h("p",{class:"ptl-sub",text:"Biggest total in the lower 48"}),h("p",{class:"sn-big",text:inch1(m[0]).replace(" in"," inches")}),h("p",{class:"ptl-sub",text:`${m[3][0].toUpperCase()+m[3].slice(1)}, ${NM[m[4]]}`}),h("div",{class:"sn-btns"},[shareBtn("Share this map",()=>({title:"Who got the most snow?",big:`${inch1(m[0]).replace(" in"," inches")}`,sub:`${m[3]}, ${NM[m[4]]} · ${d(R.from)} to ${d(R.at)}`,fill:()=>"#dfe7ef",dots:pts.map(p=>[p[0],p[1],p[2],p[3]]),foot:"Every report, updated hourly",file:"snow-totals",url:"https://communicatewx.com/snow-totals.html"}))])]);
  app.replaceChildren(...head,h("p",{class:"lede",text:`${d(R.from)} to ${d(R.at)} · ${L.length.toLocaleString("en-US")} snow reports from the last 48 hours`}),stale(R)||"",
    h("div",{class:"sn-g"},[h("section",{class:"wk sn-mapbox"},[svg,tip,legend(SZ.map(x=>[x[1],x[2]]))]),h("div",{class:"sn-side"},[big,h("section",{class:"wk"},[h("h3",{text:"Top total by state"}),...S.map(r=>row(NM[r[4]],r[3],inch1(r[0])))])])]),
    h("p",{class:"note",text:`Reports from trained spotters, weather observers and the public, collected by the National Weather Service. Some cover a whole storm and some only part of it, and more can still come in.${ak?` Alaska's top report was ${inch1(ak[0])} at ${ak[3]}.`:""} Updated ${ago(R.at)}.`}))}

// ---------------------------------------------------------------- This winter's snow race
const NAMEFIX=(s,st)=>s.replace(/ Nws$/i,"").replace(new RegExp(` ${st}$`,"i"),"").replace(/ (Municipal|Intl|International|Regional|Airport|Area|Arpt|Ap)\b.*$/i,"").replace(/^Interntnl/,"International").replace(/^St /,"St. ").replace(/ County$/i,"");
function race(){const R=X.race,me=myTown(),nice=r=>`${NAMEFIX(r[1],r[2])}, ${r[2]}`,L48=R.r.filter(r=>r[2]!=="AK"&&r[2]!=="HI"&&r[2]!=="PR"&&!(/ Nws$/i.test(r[1])&&R.r.some(q=>q!==r&&nice(q)===nice(r)))),dayT=Date.parse(R.day+"T12:00:00")/1000,dt=day(dayT,{month:"long",day:"numeric"});
  const elig=L48.filter(r=>r[6]>=5),ahead=elig.filter(r=>r[5]>r[6]);let mode="most",st="";
  const near=me?L48.map(r=>[Math.hypot((r[3]-me.lat)*69,(r[4]-me.lon)*69*Math.cos(me.lat*Math.PI/180)),r]).sort((a,b)=>a[0]-b[0])[0]:null,mine=near&&near[0]<50?near[1]:null;
  const gap=r=>{const g=Math.abs(r[5]-r[6]);return g<.1?"right at normal":`${+g.toFixed(1)} inches ${r[5]>r[6]?"ahead of":"behind"} a normal winter`};
  const bars=h("div",{class:"sn-bars"}),seg=h("div",{class:"trseg",role:"group","aria-label":"Order"},[["most","Most snow"],["ahead","Most ahead"],["behind","Most behind"]].map(([k,t])=>h("button",{type:"button","data-k":k,text:t,onclick(){mode=k;draw()}}))),
    sel=h("select",{"aria-label":"State",onchange(){st=sel.value;draw()}},[h("option",{value:"",text:"All states"}),...[...new Set(R.r.map(r=>r[2]))].filter(s=>NM[s]).sort((a,b)=>NM[a]<NM[b]?-1:1).map(s=>h("option",{value:s,text:NM[s]}))]);
  function draw(){seg.childNodes.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.k===mode)));
    let P=(st?R.r.filter(r=>r[2]===st):L48).filter(r=>r[5]>0||r[6]>0);P=mode==="most"?P.sort((a,b)=>b[5]-a[5]):mode==="ahead"?P.filter(r=>r[5]>r[6]).sort((a,b)=>(b[5]-b[6])-(a[5]-a[6])):P.filter(r=>r[5]<r[6]).sort((a,b)=>(a[5]-a[6])-(b[5]-b[6]));P=P.slice(0,20);
    if(!P.length){bars.replaceChildren(h("p",{class:"note",text:mode==="ahead"?"Nobody here is ahead of normal.":mode==="behind"?"Nobody here is behind normal.":"No snow here yet this season."}));return}
    const mx=Math.max(...P.map(r=>Math.max(r[5],r[6])),1);
    bars.replaceChildren(...P.map(r=>{const f=h("i",{class:r[5]>=r[6]?"a":"b"}),n=h("u"),v=h("em",{text:inch1(r[5])}),w=r[5]/mx*100;f.style.width=w+"%";n.style.left=r[6]/mx*100+"%";v.style.left=`calc(${r[6]/mx*100>w-3&&r[6]/mx*100-w<(phone()?34:16)?Math.max(w,r[6]/mx*100):w}% + 8px)`;return h("div",{class:"sn-bar",title:`${nice(r)}: ${inch1(r[5])}, normal ${inch1(r[6])}`},[h("span",{text:nice(r)}),h("div",{},[f,n,v])])}))}
  draw();
  const top=L48[0],card=mine||top,pc=card[6]>0?Math.round(card[5]/card[6]*100):null;
  const c1=h("section",{class:"wk sn-pick"},[h("p",{class:"ptl-sub",text:mine?"Closest to your town":"In the lead"}),h("p",{class:"sn-big",text:`${nice(card)}: ${inch1(card[5])}`}),h("p",{class:"ptl-sub",text:gap(card)[0].toUpperCase()+gap(card).slice(1)}),h("div",{class:"sn-two"},[["Normal by now",inch1(card[6])],["Share of normal",pc==null?"–":pc<1?"Under 1%":pc+"%"]].map(([k,v])=>h("div",{},[h("span",{text:k}),h("b",{text:v})]))),
    h("div",{class:"sn-btns"},[shareBtn(mine?"Share my town's winter":"Share the leader",()=>({title:`${nice(card)} this winter`,big:inch1(card[5]).replace(" in"," inches"),sub:gap(card)[0].toUpperCase()+gap(card).slice(1),fill:()=>"#23425f",on:US.st[card[2]]?card[2]:null,dots:L48.filter(r=>r[6]>0).map(r=>{const[x,y]=xy(r[3],r[4]);return[x,y,6,r[5]>=r[6]?"#4f9be8":"#e9b24a"]}),foot:"Blue: ahead of normal. Gold: behind.",file:"snow-race",url:"https://communicatewx.com/snow-race.html"}))])]);
  app.replaceChildren(tabs("race"),h("h1",{text:"This winter's snow race"}),h("p",{class:"lede",text:`Snow since July 1 compared with a normal winter by ${dt}.`}),stale(R)||"",
    h("div",{class:"sn-g"},[h("section",{class:"wk"},[h("div",{class:"sn-ctl"},[seg,sel]),h("div",{class:"n2-lg sn-rl"},[["a","Ahead of normal"],["b","Behind normal"],["n","Normal by now"]].map(([k,t])=>h("span",{},[h("i",{class:"sn-"+k}),t]))),bars]),
      h("div",{class:"sn-side"},[c1,h("section",{class:"wk"},[h("h3",{text:`${ahead.length===0?"Nobody is":`Only ${ahead.length} of ${elig.length} are`} ahead`.replace(/^Only (\d+) of (\d+) are/,(m,a,b)=>+a/+b<.4?m:`${a} of ${b} are`)}),h("p",{class:"ptl-sub",text:"Counting lower 48 towns that normally have at least 5 inches by now."}),...ahead.sort((a,b)=>(b[5]-b[6])-(a[5]-a[6])).slice(0,6).map(r=>row(nice(r),`Normal ${inch1(r[6])}`,inch1(r[5])))])])]),
    h("p",{class:"note",text:`From the National Weather Service's daily climate reports, about ${R.r.length} places that measure snow and have a normal. Updated ${ago(R.at)}.`}))}

window.snowPage=async function(){const v=D.view||"chance";app.replaceChildren(tabs(v),h("h1",{text:D.title}),wait());
  try{const t=Math.floor(Date.now()/3e5);[US,X,TOWNS]=await Promise.all([getJ("us.json"),getJ("https://maps.communicatewx.com/x/snow.json?t="+t),getJ("data/towns.json").then(L=>Object.fromEntries(L.map(x=>[x[3],x]))).catch(()=>null)]);
    const k={chance:"states",totals:"reports",race:"race"}[v];if(!X[k])throw new Error("no "+k);await loadManifest().then(m=>{M=m}).catch(()=>{});({chance,totals,race})[v]();const nv=app.querySelector(".sn-tabs"),on=nv.querySelector("[aria-current]");nv.scrollLeft=on.offsetLeft-nv.offsetLeft-20}
  catch(e){console.warn("snow page:",e);app.replaceChildren(tabs(v),h("h1",{text:D.title}),h("p",{class:"note",text:"These numbers aren't available right now. They update every hour, so please try again soon."}))}};
})();
