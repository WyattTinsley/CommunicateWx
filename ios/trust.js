
// ---- Say what the models say, and how ours did (Wyatt, Jan 1 2027: "send all of those updates to the test flight"). prepare.py adds this file last, and only to the copy with the CW One tab.
// Every number comes from the forecasts the server saves each evening before anyone knows the answer (scripts/proof.py): verif/lock/{first day}.json, 114 towns, 7 days. The file named for a date appears between 00 and 05 UTC that date and never changes.
{
const NM={cwxai:["Ours","our model"],cwxhr:["Ours, short range"],nws:["Weather Service"],ifs:["Euro","the Euro"],aifs:["Euro AI"],gfs:["GFS","the GFS"],gdps:["Canadian"],hrrr:["HRRR"],ukmo:["UK Met"],aigfs:["AI GFS"]},OURS=k=>k.startsWith("cwx"),MI=40;
const LK={},uday=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10);
async function lockLoad(k){const o=LK[k];if(o&&(o.busy||o.d||Date.now()-o.at<6e5))return;LK[k]={busy:1,at:Date.now()};let d=null;try{d=await J(`${MAPS}/verif/lock/${k}.json`)}catch(e){console.warn("saved forecasts:",k,e.message)}
  LK[k]={d,at:Date.now()};if(!d&&k===uday(0))return lockLoad(uday(1));if(d&&!busy()&&(S.tab==="today"||["sure","score"].includes(S.sub)))draw(1)}
// the nearest of the 114 towns, with the days that aren't over yet
const townIn=(d,c,far=MI)=>{let b=null;for(const[i,[n,st,la,lo]]of Object.entries(d.towns)){const m=km(c,{la,lo})/1.609;if(m<=far&&(!b||m<b.m))b={i,n,st,m}}return b};
const now7=c=>{const d=(LK[uday(0)]||{}).d||(LK[uday(1)]||{}).d,w=d&&townIn(d,c);if(!w)return null;const t0=dkey(Date.now(),c.tz),I=d.days.map((_,i)=>i).filter(i=>d.days[i]>=t0);return I.length?{...w,d,I,v:(m,q,i)=>{const f=(d.models[m]||{f:{}}).f[w.i];return f&&f[q]?f[q][i]??null:null}}:null};
const wday=(k,o="long")=>new Date(k+"T12:00:00Z").toLocaleDateString("en-US",{weekday:o,timeZone:"UTC"}),and=L=>L.length<2?L.join(""):L.slice(0,-1).join(", ")+" and "+L.at(-1),cap=s=>s[0].toUpperCase()+s.slice(1);
const amt=(v,q)=>q==="hi"?T(v):q==="sn"?S.c?`${(v*2.54).toFixed(1)}\u00a0cm`:`${v.toFixed(1)}\u00a0in`:S.c?`${(v*25.4).toFixed(v*25.4<1&&v?1:0)}\u00a0mm`:`${v.toFixed(v&&v<.995?2:0)}\u00a0in`;
const when2=(x,c)=>{const t=dkey(Date.now(),c.tz);return and(x.I.slice(0,2).map(i=>x.d.days[i]===t?"today":wday(x.d.days[i])))};
const sum2=(x,m,q)=>{const L=x.I.slice(0,2).map(i=>x.v(m,q,i));return L.some(v=>v==null)?null:L.reduce((a,b)=>a+b,0)};

// ---- the sentence under the temperature: when it gets wet, and when it dries out. From the Weather Service's own 12-hour periods.
const kindOf=s=>/thunder/i.test(s)?"thunderstorms":/freezing/i.test(s)?"freezing rain":/sleet|ice pellets/i.test(s)?"sleet":/wintry/i.test(s)?"a wintry mix":/snow|flurr/i.test(s)?/rain|drizzle/i.test(s)?"rain and snow":/shower/i.test(s)?"snow showers":"snow":/shower/i.test(s)?"showers":/drizzle/i.test(s)?"drizzle":/rain/i.test(s)?"rain":"rain or snow";
// "Rain Showers then Slight Chance Snow" is rain: a slight chance only counts when there's nothing else
const WET=/thunder|freezing r|freezing d|sleet|ice pellets|wintry|snow|flurr|shower|drizzle|rain/i,wetPart=s=>{const L=s.split(/ then /i).filter(x=>WET.test(x)&&!/blowing snow/i.test(x)),M=L.filter(x=>!/slight chance/i.test(x));return(M.length?M:L).join(" and ")};
const MANY=/^(thunderstorms|showers|snow showers)$/;
function answer(c){const D=c.d.slice(0,14),t0=dkey(Date.now(),c.tz),P=D.map(p=>p[3]||0);if(D.length<3)return null;
  const name=i=>{const p=D[i],k=dkey(p[6],c.tz);if(/^overnight/i.test(p[0]))return"overnight";const n=Math.round((Date.parse(k)-Date.parse(t0))/864e5);return n<=0?p[1]?/^this/i.test(p[0])?p[0].toLowerCase():"today":"tonight":(n>=7?"next ":"")+wday(k)+(p[1]?"":" night")};
  const dry=(a,b)=>Math.max(0,...P.slice(a,b))<15?"dry":"mostly dry",end=D.length-1,R=[];P.forEach((v,i)=>{if(v<30)return;const l=R.at(-1);if(l&&l.b===i-1)l.b=i;else R.push({a:i,b:i})});
  if(!R.length)return cap(`${dry(0)} through ${name(end)}.`);
  const r=R[0],g=P.findIndex((v,i)=>i>=r.a&&i<=r.b&&v>=50),a=g<0?r.a:g;let b=g<0?r.b:g;if(g>=0)while(b<r.b&&P[b+1]>=50)b++;const top=Math.max(...P.slice(a,b+1)),pk=P.indexOf(top,a);
  const by=[...D.keys()].slice(r.a,r.b+1).sort((x,y)=>(y>=a&&y<=b)-(x>=a&&x<=b)||P[y]-P[x]),txt=wetPart(D[by.find(i=>wetPart(D[i][4]))??pk][4]);   // the wettest period that names it
  let w=kindOf(txt);if(w==="rain"&&/light rain/i.test(txt)||w==="snow"&&/light snow/i.test(txt))w="light "+w;
  const say=x=>top<50?`a ${top}% chance of ${w}${x}`:top<70?`${w}${MANY.test(w)?" are":""} likely${x}`:w+x,span=a===b?name(a):b===a+1&&name(b)===name(a)+" night"?`${name(a)} and ${name(b)}`:b===a+1&&name(a)==="today"?"today and tonight":`from ${name(a)} through ${name(b)}`;
  const tail=r.b>b?`, with more possible through ${name(r.b)}`:b===end?"":R[1]?`, then ${dry(b+1,R[1].a)} until ${name(R[1].a)}`:`, then ${dry(b+1)} through ${name(end)}`;
  return r.a>=3&&a===r.a?cap(`${dry(0,a)} until ${name(a)}, then ${say(a===b?"":` through ${name(b)}`)}.`):cap(say(" "+span))+tail+"."}
// how much snow, when both the Weather Service and our model have a number saved at the same time for a place close by
const snowSay=(x,c)=>{if(!x||x.m>15)return"";const a=sum2(x,"nws","sn"),b=sum2(x,"cwxai","sn");if(a==null||b==null||Math.max(a,b)<1)return"";const f=v=>S.c?`${Math.round(v*2.54)} cm`:v<.75?"under an inch":Math.round(v)===1?"1 inch":`${Math.round(v)} inches`,p=f(a),q=f(b);return` ${cap(when2(x,c))}: ${p===q?`the Weather Service and our model both say about ${p}`:`about ${p} from the Weather Service, ${q} from our model`}.`};

// ---- do the models agree on the next two days? [1 or 0, the line]
const SET=["cwxai","ifs","aifs","gfs","gdps"];
function agree(x,c){const h=HOW[c.id],lv=h&&h.days?h.days[0].lv:null;if(!x)return lv==null?null:[lv?0:1,SURE[lv][2]];
  const sn=SET.map(m=>sum2(x,m,"sn")).filter(v=>v!=null),n=sn.filter(v=>v>=.5).length;
  if(sn.length>2&&n){const lo=Math.min(...sn),hi=Math.max(...sn);if(n<sn.length)return[0,`${n} of ${sn.length} models have snow ${when2(x,c)}`];return hi<=lo*1.5+.5?[1,"The models agree on the snow"]:[0,"The models agree on snow, not how much"]}
  const t0=dkey(Date.now(),c.tz);for(const i of x.I.slice(0,2)){const k=x.d.days[i],on=k===t0?"today":wday(k),pr=SET.map(m=>x.v(m,"pr",i)).filter(v=>v!=null),hi=SET.map(m=>x.v(m,"hi",i)).filter(v=>v!=null),w=pr.filter(v=>v>=.05).length;
    if(pr.length>2&&w&&w<pr.length&&Math.max(...pr)-Math.min(...pr)>.15)return[0,`${w} of ${pr.length} models have rain ${on}`];
    if(hi.length>2&&Math.max(...hi)-Math.min(...hi)>9)return[0,`The models are far apart on ${on==="today"?"today's":on+"'s"} high`]}
  if(lv===2)return[0,SURE[2][2]];
  const three=["cwxai","ifs","gfs"].filter(m=>x.v(m,"hi",x.I[0])!=null),apart=Math.max(...x.I.slice(0,2).map(i=>{const V=three.map(m=>x.v(m,"hi",i)).filter(v=>v!=null);return Math.max(...V)-Math.min(...V)}));
  return three.length<3||apart>5?[1,"The models mostly agree"]:[1,"Our model, the Euro and the GFS agree"]}
{const f=PG.today;today=()=>{lockLoad(uday(0));const c=city(),h=f();if(!c||!ok(c))return h;const x=now7(c),s=answer(c),g=agree(x,c),snow=s&&/snow/.test(s)?snowSay(x,c):"";
  return h.replace(/<p class="say">.*?<\/p>/s,m=>(s?`<p class="say">${esc(s+snow)}</p>`:m)+(g?`<button class="agl${g[0]?"":" m"}" data-sub="sure"><i></i>${esc(g[1])}</button>`:""))};PG.today=today}

// ---- the card on Today: the same dots, with the models' own numbers under them
const pick=x=>x.I.slice(0,2).some(i=>SET.some(m=>x.v(m,"sn",i)>=.3))?"sn":x.I.slice(0,2).some(i=>SET.some(m=>x.v(m,"pr",i)>=.05))?"pr":"hi";
{const f=B.sure;B.sure=c=>{const h=f(c);if(!h)return"";const x=now7(c),q=x&&pick(x),L=x?["cwxai","ifs","gfs"].map(m=>[NM[m][0],q==="hi"?x.v(m,"hi",x.I[0]):sum2(x,m,q)]).filter(r=>r[1]!=null):[];
  return h.replace("How sure is the forecast?","Do the models agree?").replace(/<\/button>$/,`${L.length>1?`<p class="xl">${q==="hi"?`High ${x.d.days[x.I[0]]===dkey(Date.now(),c.tz)?"today":wday(x.d.days[x.I[0]])}`:`${q==="sn"?"Snow":"Rain"} ${when2(x,c)}`}: ${L.map(([n,v])=>`${n} <b>${amt(v,q)}</b>`).join(", ")}</p>`:""}</button>`)}}

// ---- its screen: every model's number, one day at a time
const MS={q:"",d:"",id:""};
function models(c){const x=now7(c);if(!x)return"";if(MS.id!==c.id||!x.I.some(i=>x.d.days[i]===MS.d)){MS.id=c.id;MS.q=pick(x);const w=x.I.slice(0,2).find(i=>SET.some(m=>x.v(m,MS.q,i)>=(MS.q==="pr"?.05:.3)));MS.d=x.d.days[w??x.I[0]]}
  const q=MS.q,i=x.d.days.indexOf(MS.d),A=Object.keys(NM).map(k=>[k,x.v(k,q,i)]),R=A.filter(r=>r[1]!=null).sort((a,b)=>b[1]-a[1]),no=A.filter(r=>r[1]==null).map(r=>NM[r[0]][0]),V=R.map(r=>r[1]),lo=q==="hi"?Math.min(...V)-1:0,hi=q==="hi"?Math.max(...V)+1:Math.max(...V,q==="sn"?1:.1),z=c.tz,t=Date.parse(x.d.locked);
  return`<section class="card" id="ms"><h2>What each model says</h2><div class="chx" role="group" aria-label="What to show">${[["hi","High"],["pr","Rain"],["sn","Snow"]].map(([k,n])=>`<button data-mq="${k}" aria-pressed="${q===k}">${n}</button>`).join("")}</div><div class="chx d" role="group" aria-label="Day">${x.I.map(j=>x.d.days[j]).map(k=>`<button data-md="${k}" aria-pressed="${MS.d===k}" aria-label="${wday(k)}">${wday(k,"short")}</button>`).join("")}</div>
  ${R.map(([k,v])=>`<div class="mr${OURS(k)?" us":""}"><span>${NM[k][0]}</span><span class="ln" aria-hidden="true"><i style="left:${((v-lo)/(hi-lo)*100).toFixed(1)}%"></i></span><b>${amt(v,q)}</b></div>`).join("")}<p class="mu" style="margin:10px 0 0">${no.length?`No number for ${wday(MS.d)}: ${no.join(", ")}. `:""}${q==="pr"?"Rain includes melted snow. ":""}For ${esc(x.n)}${x.m>=3?`, ${S.c?Math.round(x.m*1.609)+" km":Math.round(x.m)+" miles"} away`:""}. Saved ${day(t,z)} ${tm(t,z)} from the newest runs then, once a day.</p></section>`}
{const f=PG.sure;PG.sure=()=>{lockLoad(uday(0));const c=city(),h=f();if(!c||!ok(c))return h;const m=models(c);return m?h.replace("</section>",()=>"</section>"+m):h}}

// ---- the report card: our own model's high for the same day at the same station, next to the Weather Service's
const graded=c=>{const x=gradeOf&&gradeOf(c);if(!x)return null;const r=x.H.at(-1);lockLoad(r.k);const d=(LK[r.k]||{}).d,w=d&&d.days[0]===r.k&&townIn(d,x.at,6);if(!w)return null;const L=Object.keys(NM).map(k=>[k,((d.models[k]||{f:{}}).f[w.i]||{hi:[]}).hi[0]]).filter(v=>v[1]!=null);return L.length?{r,L}:null};
const sh=f=>S.c?Math.round((f-32)*5/9):Math.round(f);
{const f=B.score;B.score=c=>{const h=f(c),g=h&&graded(c),o=g&&g.L.find(v=>v[0]==="cwxai");if(!o)return h;const d=sh(o[1])-sh(g.r.a);return h.replace(/<\/button>$/,`<p class="xl"><b>Our model said ${T(o[1])}.</b> <span class="mu">${d?`${Math.abs(d)}° too ${d>0?"warm":"cold"}.`:"Right on."}</span></p></button>`)}}
{const f=PG.score;PG.score=()=>{const h=f(),c=city(),i=h.indexOf('class="vs"');if(i<0)return h;const g=graded(c);if(!g)return h;const e=h.indexOf("</section>",i)+10,L=g.L.map(([k,v])=>[k,v,Math.abs(v-g.r.a)]).sort((a,b)=>a[2]-b[2]),y=dkey(Date.now()-864e5,c.tz)===g.r.k;
  return h.slice(0,e)+`<section class="card" id="cl"><h2>Who was closest ${y?"yesterday":wday(g.r.k)}?</h2><p class="mu" style="margin:0 0 6px">It hit ${T(g.r.a)}. These were saved the evening before.</p>${L.map(([k,v,d])=>`<div class="mr w${OURS(k)?" us":""}"><span>${NM[k][0]}</span><span>said ${T(v)}</span><b>${d<.5?"Right on":`off ${(S.c?d*5/9:d).toFixed(1)}°`}</b></div>`).join("")}<p class="mu" style="margin:10px 0 0">One day isn't enough to pick a winner. Our own scores started December 30, 2026.</p></section>`+h.slice(e)}}

// ---- Tools: five of them wait behind one line
let all=0;
{const f=PG.tools;PG.tools=()=>{let h=f();const L=[];for(const k of["compare","guess","kit","vis","sun"])h=h.replace(new RegExp(`<button class="row" data-sub="${k}">.*?</button>`,"s"),m=>(L.push(m),""));return L.length?h.replace("</section>",()=>`</section><section class="card" style="padding:4px 16px"><button class="row" data-less="1" aria-expanded="${!!all}"><i class="ti" style="font-style:normal">${ic("addsq")}</i><span><b>More tools</b><small>Compare, guess the high, storm kit, visibility, sunrise</small></span><b class="lk">${all?"Hide":"Show"}</b></button>${all?L.join(""):""}</section>`):h}}

// ---- Coffee moved from the bottom bar into More (canada.js says when Apple allows it)
{const i=TABS.findIndex(t=>t[0]==="coffee"),p=PLACES2.find(p=>p[2]==="coffee")||tipFind;tipInMore=1;if(i>=0)TABS.splice(i,1);if(p){p[2]="";p[3]="coffee"}if(S.tab==="coffee"){S.tab="more";S.sub="coffee"}
  const f=PG.coffee,g=PG.more;PG.coffee=()=>f().replace('<header class="hd">',`$&<button class="rb" data-back="more" aria-label="Back">${ic("back")}</button>`);
  PG.more=()=>usStore?g().replace("</section>",()=>`</section><section class="card" style="padding:4px 16px">${item("coffee","cup","y","Buy me a coffee","Help keep the app free")}</section>`):g()}

document.addEventListener("click",e=>{const b=e.target.closest&&e.target.closest("[data-mq],[data-md],[data-less]"),t=b&&b.dataset;if(!b)return;if(t.mq)MS.q=t.mq;else if(t.md)MS.d=t.md;else all=!all;draw(1)});
}
