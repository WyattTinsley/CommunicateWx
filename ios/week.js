// ---- The new Daily and Weekly (Wyatt's combined mock, Dec 26 2026). prepare.py puts it after touch.js; it replaces those two views of forecast-tab.js.
// Hourly: the hours. Daily: every day on one list, and a tapped day opens in place. Weekly: the week on one chart, days that stand out, totals and next week.
{
// Normal highs, lows, rain and snow for the next two weeks (data/norm14.json) and the Climate Prediction Center's 8 to 14 day shapes (data/ol.json); scripts/build.py makes both.
const DATA="https://communicatewx.com/data/",EXTRA={norm:null,ol:null,at:0,busy:0};
async function extraLoad(){if(EXTRA.busy||Date.now()-EXTRA.at<(EXTRA.norm&&EXTRA.ol?3*H36:3e5))return;EXTRA.busy=1;
  const[n,o]=await Promise.all(["norm14.json","ol.json"].map(f=>J(DATA+f).catch(e=>{console.warn(f,e.message);return null})));if(n)EXTRA.norm=n;if(o)EXTRA.ol=o;Object.assign(EXTRA,{at:Date.now(),busy:0});NEAR={};if((n||o)&&S.tab==="forecast"&&!S.sub&&!busy())draw(1)}
// the nearest climate stations within about 50 miles: one for temperature, one for rain and snow (not every station measures those)
let NEAR={};const nearN=c=>{const k=c.la+","+c.lo;if(NEAR[k])return NEAR[k];const o={};if(!EXTRA.norm)return o;const L=EXTRA.norm.st.map(s=>[Math.hypot(s[1]-c.la,(s[2]-c.lo)*Math.cos(c.la*Math.PI/180)),s]).filter(x=>x[0]<.8).sort((a,b)=>a[0]-b[0]).map(x=>x[1]);
  o.t=L.find(s=>s[3].some(d=>d[0]!=null));o.q=L.find(s=>s[3].some(d=>d[2]!=null));o.s=L.find(s=>s[3].some(d=>d[3]!=null));return NEAR[k]=o};
const norm=(c,k)=>{const N=nearN(c),i=EXTRA.norm?EXTRA.norm.days.indexOf(k):-1,v=(s,j)=>s&&i>=0&&s[3][i]?s[3][i][j]:null;return{hi:v(N.t,0),lo:v(N.t,1),q:v(N.q,2),s:v(N.s,3)}},hasN=n=>n.hi!=null&&n.lo!=null;
const inside=(x,y,R)=>{let c=false;for(const r of R)for(let i=0,j=r.length-1;i<r.length;j=i++){const[a,b]=r[i],[d,e]=r[j];if((b>y)!==(e>y)&&x<(d-a)*(y-b)/(e-b)+a)c=!c}return c};
// a town on the coast or on a seam can sit just outside the smoothed shapes, which cover the whole country: take the nearest one within about 10 miles (same as olNear in site/outlooks.js)
const nearBy=(x,y,L)=>{const kx=Math.cos(y*Math.PI/180);let best=null,bd=.15;for(const f of L)for(const r of f.r)for(let i=1;i<r.length;i++){const ax=(r[i-1][0]-x)*kx,ay=r[i-1][1]-y,dx=(r[i][0]-x)*kx-ax,dy=r[i][1]-y-ay,t=Math.max(0,Math.min(1,-(ax*dx+ay*dy)/(dx*dx+dy*dy||1))),d=Math.hypot(ax+t*dx,ay+t*dy);if(d<bd){bd=d;best=f}}return best};
// {k: Above, Below, Normal or "" (no lean), p: lowest chance of its band}
const outlook=c=>{const O=EXTRA.ol,f=v=>{const L=O&&O["c814"+v];if(!L||!L.length)return null;const x=L.filter(q=>inside(c.lo,c.la,q.r)).sort((a,b)=>(b.p||0)-(a.p||0))[0]||nearBy(c.lo,c.la,L);return{k:x?x.k:"",p:x&&x.p||0,s:L[0].s,e:L[0].e}},t=f("t");
  return t&&Date.parse(new Date(t.e))+864e5>Date.now()?{t,p:f("p")}:null};

// ---- the days
// up to 7 days with an official forecast: {k, p: the day, n: the night after it}
const wk=c=>{const o=[];c.d.forEach((p,i)=>{if(p[1])o.push({k:dkey(p[6],c.tz),p,n:c.d[i+1]&&!c.d[i+1][1]?c.d[i+1]:null})});return o.slice(0,7)};
const tonight=c=>c.d[0]&&!c.d[0][1]?c.d[0]:null;
// the days after that, where there is only the spread of the model runs
const later=c=>{const h=HOW[c.id],L=wk(c),end=L.length?L.at(-1).k:"";return h&&h.far?h.far.filter(d=>d.k>end):[]};
const md=k=>new Date(k+"T12:00:00Z").toLocaleDateString("en-US",{month:"short",day:"numeric",timeZone:"UTC"}),wd=(k,l)=>new Date(k+"T12:00:00Z").toLocaleDateString("en-US",{weekday:l?"long":"short",timeZone:"UTC"});
const mdr=(a,b)=>`${md(a)} to ${a.slice(0,7)===b.slice(0,7)?+b.slice(8):md(b)}`,utc=t=>new Date(t).toISOString().slice(0,10);
const mean=L=>L.reduce((s,v)=>s+v,0)/L.length,per=(c,p)=>/^[A-Z][a-z]+day/.test(p[0])?p[0].replace(" Night"," night"):p[1]&&dkey(p[6],c.tz)!==dkey(Date.now(),c.tz)?wd(dkey(p[6],c.tz),1):p[0].toLowerCase();
// how sure, for one day: the app's own score, or "not sure yet" past the days it scores
const sureOf=(c,k)=>{const h=HOW[c.id];if(!h||!h.days)return null;const d=h.days.find(x=>dkey(x.p[6],c.tz)===k);if(d)return d;const f=h.far&&h.far.find(x=>x.k===k);return f?{...f,lv:2}:null};
// the hours of a day. Tonight runs to the morning, not to midnight
const hoursOf=(c,k)=>{const tn=tonight(c);return tn&&k===dkey(Date.now(),c.tz)?hours(c).filter(r=>r.t<Date.parse(tn[7])):hours(c).filter(r=>r.k===k)};
const inR=(a,b,sn)=>{const f=v=>S.c?(v*2.54).toFixed(sn||v<.4?1:0):sn&&v>=.95?String(Math.round(v)):(v+1e-6).toFixed(1),x=f(a),y=f(b),u=S.c?" cm":" in";return+y===0?b>=.01&&!sn?"trace":"0":x===y?`${x}${u}`:+x===0||sn&&a<.5&&b>=.95?`up to ${y}${u}`:`${x} to ${y}${u}`};
// rain or snow for one day: the official amount, or the middle 80% of the model runs when it isn't out that far
const dayAmt=(c,k,sn)=>{const R=hoursOf(c,k),g=grid(c),v=g&&R.length&&(R.length>12||k===dkey(Date.now(),c.tz))?fall(g[sn?"snowfallAmount":"quantitativePrecipitation"],Math.max(Date.now(),R[0].t),R.at(-1).t+H36):null;if(v!=null)return[amt(v,sn),0];
  const D=(HOW[c.id]||{}).raw,L=D&&D[k]&&D[k][sn?"s":"q"];return!L||L.length<20?["--",0]:[inR(pctl(L,.1),pctl(L,.9),sn),1]};

// ---- the week in words
const runsOf=c=>{const o=[];let a=null;for(const p of c.d){if(p[3]>=30){if(!a)o.push(a=[]);a.push(p)}else a=null}return o};   // stretches with a real chance of rain or snow
const headline=c=>{const L=wk(c),H=L.map(d=>d.p[2]),mx=Math.max(...H),mn=Math.min(...H),i=H.indexOf(mx),j=H.findIndex((v,q)=>v<=mn+1&&q>i),z=H.indexOf(mn),nh=norm(c,L[i].k).hi,mild=nh!=null&&mx<75&&mx-nh>=4,we=/Sat|Sun/.test(wd(L[i].k));
  if(mx-mn<6)return"Steady temperatures all week";const on=q=>/Sat|Sun/.test(wd(L[q].k))&&q<2?"this weekend":q?`on ${wd(L[q].k,1)}`:L[0].k===dkey(Date.now(),c.tz)?"today":"tomorrow";if(j>i)return`${mild&&we&&i<2?"A mild weekend":`Warmest ${on(i)}`}, then cooler by ${wd(L[j].k,1)}`;return`Coolest ${on(z)}, then warmer by ${wd(L[i].k,1)}`};
const wetSay=c=>{const Z=runsOf(c).slice(0,2),tx=Z.flat().map(p=>p[4]).join(" "),sn=/snow|flurr|sleet|ice|freez|wintry/i.test(tx),rn=/rain|drizzle|thunder|showers/i.test(tx.replace(/snow showers?/gi,"snow")),K=sn===rn?"Rain or snow":sn?"Snow":"Rain",R=Z.map(r=>r.length>1?`${per(c,r[0])} into ${per(c,r.at(-1))}`:per(c,r[0]));const end=Date.parse(c.d.at(-1)[7]),L=R.length?[]:hours(c).filter(r=>r.t>=end&&r.P>=30);if(L.length)return`Rain or snow is most likely late ${wd(L[0].k,1)}.`;   // the hours go a little past the last named day
  return R.length?`${K} is most likely ${R.join(", then ")}.`:`No day has more than a ${Math.max(...c.d.map(p=>p[3]))}% chance of rain or snow.`};
const average=(c,i)=>{const L=wk(c).filter(d=>i?d.n:1);if(!L.length)return null;const N=L.filter(d=>hasN(norm(c,d.k))),f=d=>i?d.n[2]:d.p[2],n=N.length?Math.round((mean(N.map(f))-mean(N.map(d=>norm(c,d.k)[i?"lo":"hi"])))*(S.c?5/9:1)):null;return{a:mean(L.map(f)),d:n}};
const normSay=d=>d==null?"this week":d===0?"right at normal":`${Math.abs(d)}° ${d>0?"above":"below"} normal`;

// ---- drawing helpers
let ANI=0;document.addEventListener("click",e=>{if(e.target.closest("[data-fv],[data-fx],[data-fg],[data-tab],[data-wk]"))ANI=Date.now()},true);
const ani=()=>Date.now()-ANI<300?" ani":"";   // only a tap plays the entrance, not a refresh
const f1=v=>v.toFixed(1),hang=(u,y)=>{u.lastChild.setAttribute("cy",f1(y));u.firstChild.setAttribute("y1",f1(y))};
// where the lines across a chart go: every 10 degrees, or every 5 in Celsius (values are always °F)
const lines=(lo,hi)=>{const[z,g]=S.c?[32,hi-lo>63?18:9]:[0,hi-lo>70?20:10],o=[];for(let v=z+Math.ceil((lo-z)/g)*g;v<hi;v+=g)o.push(v);return o};
// a smooth line through points
const curve=P=>{let d=`M${f1(P[0][0])} ${f1(P[0][1])}`;for(let i=0;i<P.length-1;i++){const a=P[i-1]||P[i],b=P[i],c=P[i+1],e=P[i+2]||c;d+=`C${f1(b[0]+(c[0]-a[0])/6)} ${f1(b[1]+(c[1]-a[1])/6)} ${f1(c[0]-(e[0]-b[0])/6)} ${f1(c[1]-(e[1]-b[1])/6)} ${f1(c[0])} ${f1(c[1])}`}return d};
// the app's temperature colors, laid along the height of a chart
const tdef=(id,y,lo,hi)=>`<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="${f1(y(lo))}" y2="${f1(y(hi===lo?hi+1:hi))}">${Array.from({length:7},(_,i)=>lo+(hi-lo)*i/6).map((t,i)=>`<stop offset="${Math.round(i/6*100)}%" stop-color="${tcol(t)}"/>`).join("")}</linearGradient>`;
// touch, hover or arrow keys read a chart: SCR[id]={n, at(share of the width)->index, go(index)}
const SCR={},scrTo=(s,i)=>{s.i=Math.max(0,Math.min(s.n-1,i));s.go(s.i)},scrub=e=>{const g=e.target.closest&&e.target.closest("[data-scr2]"),s=g&&SCR[g.id];if(!s)return;const b=g.getBoundingClientRect();scrTo(s,s.at((e.clientX-b.left)/b.width))};
document.addEventListener("pointerdown",scrub);document.addEventListener("pointermove",scrub);
document.addEventListener("keydown",e=>{const g=e.target.closest&&e.target.closest("[data-scr2]"),k={ArrowLeft:-1,ArrowRight:1}[e.key],s=g&&SCR[g.id];if(!s||!k)return;e.preventDefault();scrTo(s,s.i+k)});
const gzIn=L=>L.map(([a,b])=>`<div><span>${a}</span><b>${b}</b></div>`).join(""),gauge=(id,L,cl="")=>`<div class="gz ${cl}" id="${id}">${gzIn(L)}</div>`;   // the strip of numbers above a chart
// a number is written on a curve only when it is also the official high or low, so a chart never disagrees with the list
const official=(c,k,v,dy)=>c.d.some(p=>!!p[1]===dy&&(!k||dkey(p[6],c.tz)===k)&&p[2]===Math.round(v));

// ================ Daily
const lrow=o=>{const op=FC.x===o.k;return`<div class="mrow${op?" on":""}" data-k="${o.k}"><button data-fx="${o.k}" aria-expanded="${op}"><span class="md"><b>${o.t}</b><small>${o.s}</small></span>${o.ic}<span class="pc">${o.w==null?"--":o.w+"%"}</span><span class="mu">${o.lo==null?"--":T(o.lo)}</span><span class="rg">${o.bar}</span><b class="mh">${o.hi==null?"":T(o.hi)}</b><i class="mc2">${ic("chev",18)}</i></button>${op?o.body():""}</div>`};
const kv=L=>`<div class="mkv">${L.map(([a,b])=>`<div><span>${a}</span><b>${b}</b></div>`).join("")}</div>`;
// one day from morning to the next morning: the four parts of the day sit over their own hours on the chart
const dayParts=(c,k)=>{const nx=utc(Date.parse(k+"T12:00:00Z")+864e5),H=hours(c);return[["Morning",k,6,11],["Afternoon",k,12,17],["Evening",k,18,23],["Overnight",nx,0,5]].map(([n,d,a,b])=>({n,R:H.filter(r=>r.k===d&&r.h>=a&&r.h<=b)})).filter(p=>p.R.length>2).map(({n,R})=>({n,R,P:Math.max(...R.map(r=>r.P||0)),m:R.reduce((x,r)=>(r.P||0)>(x.P||0)?r:x,R[R.length>>1])}))};
const dayChart=(c,k)=>{const Q=dayParts(c,k),R=Q.flatMap(p=>p.R);if(R.length<4)return"";const w=330,h=132,n=R.length,sl=w/n,x=i=>(i+.5)*sl,V=R.map(r=>r.T),lo=Math.min(...V),hi=Math.max(...V),sp=Math.max(8,hi-lo),y=v=>78-(v-lo)/sp*50,b=h-2,ih=V.indexOf(hi),il=V.lastIndexOf(lo),line=curve([[0,y(V[0])],...R.map((r,i)=>[x(i),y(r.T)]),[w,y(V[n-1])]]),cols=Q.map(p=>p.R.length+"fr").join(" ");
  let s=0;const cuts=Q.slice(0,-1).map(p=>(s+=p.R.length)*sl),lab=(i,v,up)=>`<circle cx="${f1(x(i))}" cy="${f1(y(v))}" r="3.5" class="dt"/><text x="${f1(Math.max(14,Math.min(w-14,x(i))))}" y="${f1(y(v)+(up?-10:20))}" text-anchor="middle" class="dv">${T(v)}</text>`,say=i=>[["Time",hr(R[i].t,c.tz)],["Temp",T(R[i].T)],["Rain or snow",`${R[i].P??0}%`],["Wind",caW(R[i].W)]];
  SCR.dch={n,i:ih,at:p=>Math.floor(p*n),go:i=>{$("#dgz").innerHTML=gzIn(say(i));const u=$("#dcu");u.setAttribute("transform",`translate(${f1(x(i))} 0)`);hang(u,y(R[i].T))}};
  return`${gauge("dgz",say(ih))}<div class="dpt" style="grid-template-columns:${cols}">${Q.map(p=>`<div><span>${p.n}</span>${wx(kind(p.m.txt,p.m.day),30)}</div>`).join("")}</div>
  <svg id="dch" data-scr2 tabindex="0" class="mch${ani()}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Temperature from ${T(lo)} to ${T(hi)}, hour by hour, with the chance of rain or snow under it."><defs>${tdef("dgr",y,lo,hi)}</defs>${cuts.map(v=>`<line x1="${f1(v)}" x2="${f1(v)}" y1="0" y2="${b}" class="cut"/>`).join("")}
  <path d="${line}L${w} 96L0 96Z" class="ar" fill="url(#dgr)"/><path d="${line}" pathLength="1" class="ln" stroke="url(#dgr)"/>${official(c,k,hi,true)?lab(ih,hi,1):""}${hi-lo>1&&official(c,k,lo,false)?lab(il,lo,0):""}
  ${R.map((r,i)=>`<rect x="${f1(x(i)-sl*.36)}" width="${f1(sl*.72)}" y="${f1(b-Math.max(2,(r.P||0)*.3))}" height="${f1(Math.max(2,(r.P||0)*.3))}" rx="1.5" class="pb"/>`).join("")}<g id="dcu" class="cuv" transform="translate(${f1(x(ih))} 0)"><line y1="${f1(y(hi))}" y2="${b}"/><circle r="5.5" cy="${f1(y(hi))}"/></g></svg>
  <div class="dpt low" style="grid-template-columns:${cols}">${Q.map(p=>`<div><em>${p.P}%</em></div>`).join("")}</div>`};
const know=(c,k)=>{const A=answers(c,k);return A.length?`<div class="dkn">${A.map(([i,cl,a,b])=>`<div><i class="ti ${cl}">${ic(i,20)}</i><span><b>${esc(a)}</b><small>${esc(b)}</small></span></div>`).join("")}</div>`:""};
const dayBody=(c,k,P)=>{const R=hoursOf(c,k),mx=m=>Math.max(...R.map(r=>r[m]??-99)),q=dayAmt(c,k),n=dayAmt(c,k,1),h=sureOf(c,k),d7=days7(c).includes(k);
  return`<div class="mbody${ani()}"><p class="dsay">${esc(low(P[0][4]))}${P[1]&&P[1][4]!==P[0][4]?`<span>Night: ${esc(low(P[1][4]).replace(/^./,m=>m.toLowerCase()))}</span>`:""}</p>${dayChart(c,k)}${d7?know(c,k):""}
  ${kv([["Rain",q[0]],["Snow",n[0]],["Coldest feel",R.length?T(Math.min(...R.map(r=>r.F??r.T))):"--"],["Top wind",mx("W")>=0?mx("W")+" mph":"--"],["Top gust",mx("G")>=0?mx("G")+" mph":"--"],["Humidity",mx("H")>=0?`${Math.min(...R.map(r=>r.H??999))} to ${mx("H")}%`:"--"]])}${q[1]||n[1]?`<p class="mn">Rain and snow this far out are the range across the model runs.</p>`:""}
  ${h&&h.lo!=null?`<button class="msure" data-sub="sure">${dots(h.lv)}<span><b>${SURE[h.lv][0]}</b> · highs in the models ${T(h.lo)} to ${T(h.hi)}</span></button>`:""}
  <details class="dnws"><summary>National Weather Service wording${ic("chev",18)}</summary>${P.map(p=>`<p><b>${esc(p[0])}.</b> ${esc(p[5])}</p>`).join("")}</details>${d7?`<button class="btn q" data-fh="${k}">Hour by hour</button>`:""}</div>`};
const farBody=(c,d)=>{const D=((HOW[c.id]||{}).raw||{})[d.k],n=norm(c,d.k).hi;return`<div class="mbody${ani()}"><p>Half of the ${HOW[c.id].used} model runs have a high above ${T(d.mid)}, half below. The middle 80% land between ${T(d.lo)} and ${T(d.hi)}.</p>${kv([["Normal high",n==null?"--":T(n)],["Rain",D&&D.q.length?inR(pctl(D.q,.1),pctl(D.q,.9)):"--"],["Snow",D&&D.s.length?inR(pctl(D.s,.1),pctl(D.s,.9),1):"--"]])}<p class="mn">Too far out for a real forecast, so there are no hours for this day.</p></div>`};
VIEW.daily=c=>{extraLoad();const L=wk(c),tn=tonight(c),F=later(c),t0=dkey(Date.now(),c.tz),all=[...L.flatMap(d=>[d.p[2],d.n?d.n[2]:d.p[2]]),...F.flatMap(d=>[d.lo,d.hi]),...(tn?[tn[2]]:[])],mn=Math.min(...all),sp=Math.max(...all)-mn||1,at=v=>(v-mn)/sp*100;
  const bar=(a,b)=>`<i style="left:${f1(Math.min(at(a),94))}%;width:${f1(Math.max(6,at(b)-at(a)))}%;${tbar(a,b)}"></i>`,icon=p=>wx(kind(p[4],p[1]),30);
  if(FC.x==null)FC.x=tn?t0:(L[0]||{}).k;
  return`${L.length>1?`<button class="wline" data-wk="1"><span>${esc(headline(c))}</span><b>The week</b>${ic("chev",18)}</button>`:""}
  <section class="card mlist"><div class="sp"><h2>This week</h2><button class="rb ib" data-act="tcolors" aria-label="What the bar colors mean">${ic("info",20)}</button></div>
  ${tn?lrow({k:t0,t:"Tonight",s:md(t0),ic:icon(tn),w:tn[3],lo:tn[2],hi:null,bar:bar(tn[2],tn[2]+1),body:()=>dayBody(c,t0,[tn])}):""}
  ${L.filter(d=>!tn||d.k!==t0).map(d=>{const lo=d.n?d.n[2]:null,hi=d.p[2];return lrow({k:d.k,t:d.k===t0?"Today":wd(d.k),s:md(d.k),ic:icon(d.p),w:Math.max(d.p[3],d.n?d.n[3]:0),lo,hi,bar:bar(lo==null?hi:Math.min(lo,hi),Math.max(lo??hi,hi)),body:()=>dayBody(c,d.k,[d.p,d.n].filter(Boolean))})}).join("")}</section>
  ${F.length?`<section class="card mlist"><h2>Next week</h2><p class="mn">Too far out for one number. Striped bars are the range of highs in ${HOW[c.id].used} model runs.</p>${F.map(d=>lrow({k:d.k,t:wd(d.k),s:md(d.k),ic:"<span></span>",w:d.wet==null?null:Math.round(d.wet*100),lo:d.lo,hi:d.hi,bar:`<i class="far" style="left:${f1(at(d.lo))}%;width:${f1(Math.max(4,at(d.hi)-at(d.lo)))}%;--c:${tcol(d.mid)}"></i>`,body:()=>farBody(c,d)})).join("")}</section>`:""}`};

// ================ Weekly
// one chart, four lanes on the same clock: temperature, rain and snow, wind, and how sure it is
const weekOne=c=>{const H=hours(c),n=H.length;if(n<12)return'<p class="mu" style="margin:0">Loading the hours…</p>';const w=330,l=24,W2=w-l,t0=H[0].t,t1=H.at(-1).t+H36,x=t=>l+(t-t0)/(t1-t0)*W2,xm=i=>x(H[i].t+H36/2),z=c.tz,V=H.map(r=>r.T),D=[];
  for(const r of H){if(!D.length||D.at(-1).k!==r.k)D.push({k:r.k,a:r.t});D.at(-1).b=r.t+H36}
  const N=D.map(d=>({...d,n:norm(c,d.k)})).filter(d=>hasN(d.n)),nv=N.flatMap(d=>[d.n.lo,d.n.hi]),vmin=Math.min(...V),vmax=Math.max(...V),lo=Math.min(vmin,...nv)-1,hi=Math.max(vmax,...nv)+1,y=v=>146-(v-lo)/(hi-lo)*102,ih=V.indexOf(vmax),il=V.indexOf(vmin),line=curve(H.map((r,i)=>[xm(i),y(r.T)]));
  const by=234,py=p=>by-Math.max(1,(p||0)*.42),gu=r=>r.G??r.W??0,gT=Math.max(...H.map(gu)),wy=306,gy=g=>wy-g/Math.max(30,gT)*38,clamp=(v,p=14)=>Math.max(l+p,Math.min(w-p,v));
  // the top of each stretch with a real chance
  const tops=[];let cur=null;H.forEach((r,i)=>{if((r.P||0)>=30){if(!cur)tops.push(cur={i});if(r.P>H[cur.i].P)cur.i=i}else cur=null});tops.sort((a,b)=>H[b.i].P-H[a.i].P);const tp=tops.filter((a,q)=>tops.slice(0,q).every(b=>Math.abs(xm(a.i)-xm(b.i))>34)).slice(0,3);
  const nights=[];cur=null;for(const r of H){if(!r.day){if(!cur)nights.push(cur=[r.t,0]);cur[1]=r.t+H36}else cur=null}
  const step=j=>N.flatMap(d=>[[x(d.a),y(d.n[j])],[x(d.b),y(d.n[j])]]),band=[...step("lo"),...step("hi").reverse()].map(p=>p.map(f1).join()).join(" "),lows=wk(c).filter(d=>d.n).map(d=>d.n[2]),scored=D.some(d=>sureOf(c,d.k));
  const C=["#2a9d57","#e0a100","#d9483b"],say=i=>[["Time",`${day(H[i].t,z)} ${hr(H[i].t,z)}`],["Temp",T(H[i].T)],["Rain or snow",`${H[i].P??0}%`],["Gusts",caW(H[i].G)]];
  SCR.w1={n,i:ih,at:p=>Math.floor((p*w-l)/W2*n),go:i=>{$("#wgz").innerHTML=gzIn(say(i));const u=$("#wcu");u.setAttribute("transform",`translate(${f1(xm(i))} 0)`);hang(u,y(H[i].T))}};
  const marks=lines(lo,hi),end=scored?356:wy;
  return`${gauge("wgz",say(ih))}<svg id="w1" data-scr2 tabindex="0" class="mch${ani()}" viewBox="0 0 ${w} ${scored?374:310}" role="img" aria-label="The week hour by hour. Temperature runs from ${T(vmin)} to ${T(vmax)}. The highest chance of rain or snow is ${Math.max(...H.map(r=>r.P||0))}%, and the strongest gust is ${gT} mph."><defs>${tdef("wgr",y,vmin,vmax)}</defs>
  ${nights.map(([a,b])=>`<rect x="${f1(x(a))}" width="${f1(x(b)-x(a))}" y="22" height="${wy-22}" class="nt"/>`).join("")}${D.slice(1).map(d=>`<line x1="${f1(x(d.a))}" x2="${f1(x(d.a))}" y1="0" y2="${end}" class="cut"/>`).join("")}${D.map(d=>x(d.b)-x(d.a)>24?`<text x="${f1((x(d.a)+x(d.b))/2)}" y="13" text-anchor="middle" class="dn">${wd(d.k)}</text>`:"").join("")}
  ${N.length?`<polygon points="${band}" class="nb"/>`:""}${marks.map(v=>`<text x="${l-5}" y="${f1(y(v)+4)}" text-anchor="end" class="ax">${T(v)}</text><line x1="${l}" x2="${w}" y1="${f1(y(v))}" y2="${f1(y(v))}" class="gl"/>`).join("")}
  <path d="${line}L${f1(xm(n-1))} 158L${f1(xm(0))} 158Z" class="ar" fill="url(#wgr)"/><path d="${line}" pathLength="1" class="ln" stroke="url(#wgr)"/>${official(c,0,vmax,true)?`<text x="${f1(clamp(xm(ih)))}" y="${f1(y(vmax)-10)}" text-anchor="middle" class="dv">${T(vmax)}</text>`:""}${lows.length&&vmin===Math.min(...lows)?`<text x="${f1(clamp(xm(il)))}" y="${f1(y(vmin)+18)}" text-anchor="middle" class="dv">${T(vmin)}</text>`:""}
  <path d="M${f1(x(t0))} ${by}${H.map(r=>`L${f1(x(r.t))} ${f1(py(r.P))}L${f1(x(r.t+H36))} ${f1(py(r.P))}`).join("")}L${w} ${by}Z" class="pa"/>${tp.map(({i})=>`<text x="${f1(clamp(xm(i),13))}" y="${f1(py(H[i].P)-5)}" text-anchor="middle" class="dv s">${H[i].P}%</text>`).join("")}
  <path d="M${f1(xm(0))} ${wy}L${H.map((r,i)=>`${f1(xm(i))} ${f1(gy(gu(r)))}`).join("L")}L${f1(xm(n-1))} ${wy}Z" class="ga"/>
  ${scored?`${D.map(d=>{const s=sureOf(c,d.k),dw=x(d.b)-x(d.a);if(!s||dw<24)return"";const q=[16,11,6][s.lv];return`<rect x="${f1(x(d.a)+2)}" width="${f1(dw-4)}" y="${356-q}" height="${q}" rx="3" fill="${C[s.lv]}"/>`}).join("")}<text x="${l+2}" y="330" class="lt">How sure it is</text>`:""}
  <g id="wcu" class="cuv" transform="translate(${f1(xm(ih))} 0)"><line y1="${f1(y(vmax))}" y2="${end}"/><circle r="5.5" cy="${f1(y(vmax))}"/></g><text x="${l+2}" y="178" class="lt">Rain or snow</text><text x="${l+2}" y="258" class="lt">Wind gusts${gT?`, up to ${gT} mph`:""}</text></svg>
  <div class="wck">${N.length?'<span><i class="k5"></i>Normal range</span>':""}<span><i class="k6"></i>Night</span>${scored?SURE.map(([t],i)=>`<span><i style="background:${C[i]}"></i>${t}</span>`).join(""):""}</div>`};
// a week's total in the model runs, next to what is normal (nm is null with no climate station nearby)
const total=(c,sn)=>{const D=(HOW[c.id]||{}).raw,L=wk(c);if(!D||!L.length)return null;const K=Object.keys(D).filter(k=>k<=L.at(-1).k&&k>=dkey(Date.now(),c.tz)),A=K.map(k=>D[k][sn?"s":"q"]).filter(a=>a.length),n=Math.min(...A.map(a=>a.length));if(!A.length||n<20)return null;
  const R=Array.from({length:n},(_,i)=>A.reduce((s,a)=>s+(a[i]||0),0)),M1=L.map(d=>norm(c,d.k)[sn?"s":"q"]),nm=M1.every(v=>v!=null)?M1.reduce((s,v)=>s+v,0):null;return{lo:pctl(R,.1),mid:pctl(R,.5),hi:pctl(R,.9),nm}};
const totRow=(t,x,sn)=>{const m=Math.max(x.hi,x.nm||0)*1.12||1,p=v=>f1(v/m*100);return`<div class="wtot"><div class="sp"><b>${t}</b><b class="v2">${inR(x.lo,x.hi,sn)}</b></div><div class="wtb"><i style="left:${p(x.lo)}%;width:${f1(Math.max(2,(x.hi-x.lo)/m*100))}%"></i>${x.nm==null?"":`<u style="left:${p(x.nm)}%"></u>`}</div><small class="mu">Middle of the runs ${inR(x.mid,x.mid,sn)}${x.nm==null?"":` · normal week ${inR(x.nm,x.nm,sn)}`}</small></div>`};
const adds=c=>{const q=total(c),s=total(c,1);if(!q)return"";const r=q.nm>=.1?q.mid/q.nm:null,N=nearN(c).q;return`<section class="card"><h2>${r==null?"What the week adds up to":r<.6?"Likely drier than a normal week":r>1.4?"Likely wetter than a normal week":"About normal for rain and snow"}</h2>${s&&(s.hi>=.1||s.nm>=.1)?totRow("Snow",s,1):""}${totRow("Rain and melted snow",q)}<p class="wleg">${q.nm==null?"":"<u></u>"}<span>${q.nm==null?"":`Normal for the week at ${esc(N[0])}. `}The bars are the range in ${HOW[c.id].used} model runs.</span></p></section>`};
const stand=c=>{const L=wk(c),H=hours(c),hot=L.reduce((a,d)=>d.p[2]>a.p[2]?d:a),nt=L.filter(d=>d.n),cold=nt.length&&nt.reduce((a,d)=>d.n[2]<a.n[2]?d:a),g=r=>r.G??r.W??0,gu=H.reduce((a,r)=>g(r)>g(a)?r:a),t0=dkey(Date.now(),c.tz),
  best=days7(c).map(k=>({k,R:H.filter(r=>r.k===k&&r.day)})).filter(b=>b.R.length>5).map(({k,R})=>({k,P:Math.max(...R.map(r=>r.P||0)),t:Math.max(...R.map(r=>r.T)),s:Math.max(...R.map(r=>r.P||0))+Math.abs(Math.max(...R.map(r=>r.F??r.T))-68)*1.1+Math.max(...R.map(r=>r.W||0))})).sort((a,b)=>a.s-b.s)[0];
  const O=[["sun","y","Warmest day",wd(hot.k,1),T(hot.p[2]),hot.k]];if(cold)O.push(["moonI","","Coldest night",wd(cold.k,1)+" night",T(cold.n[2]),cold.k]);
  // Canada's hourly forecast is one day long: too short to call a day the windiest or the best of the week
  if(H.length>=L.length*14){O.push(["wind","b","Strongest wind",`${gu.k===t0?tonight(c)?"Tonight":"Today":wd(gu.k,1)}, ${hr(gu.t,c.tz)}`,`${g(gu)}<small> mph</small>`,gu.k]);if(best)O.push(["run","g","Best day outside",`${wd(best.k,1)}, ${best.P}% chance`,T(best.t),best.k])}
  return`<section class="card" id="stand"><h2>Days that stand out</h2><div class="st4">${O.map(([i,cl,t,s,v,k])=>`<button data-fg="${k}"><span class="sp"><i class="ti ${cl}">${ic(i,20)}</i>${ic("chev",18)}</span><b>${v}</b><strong>${t}</strong><small>${s}</small></button>`).join("")}</div></section>`};
// next week: the spread of highs in the model runs, then the official odds
const odds=(o,up,dn)=>{if(!o)return"";const f=o.k==="Above"||o.k==="Below",p=o.p<=33?36:o.p;return`<div class="wod"><div class="sp"><b>${f?`${o.k==="Above"?up:dn} than normal`:o.k==="Normal"?`Near normal, not ${up.toLowerCase()} or ${dn.toLowerCase()}`:`${up} or ${dn.toLowerCase()} than normal`}</b><b class="v2">${f?o.p<=33?"33 to 40%":o.p+"%":o.k==="Normal"?"Favored":"Even odds"}</b></div>${f?`<div class="wtb"><i style="left:0;width:${p}%"></i><u style="left:33.3%"></u></div>`:""}</div>`};
const nextOne=c=>{const F=later(c),o=outlook(c);if(F.length<3&&!o)return"";const t=o&&o.t,lean=t?t.k==="Normal"?"Next week looks near normal":!t.k?"Next week could go either way":`Next week leans ${t.p<=33?"a little ":""}${t.k==="Above"?"warmer":"colder"}`:"Next week",
  off=o?`<div class="od2">${odds(o.t,"Warmer","Colder")}${odds(o.p,"Wetter","Drier")}</div><p class="wleg"><u></u><span>Even odds are 33%. Outlook for ${mdr(utc(t.s),utc(t.e))}, Climate Prediction Center.</span></p>`:"";
  if(F.length<3)return`<section class="card"><h2>${lean}</h2>${off}</section>`;
  const w=330,l=24,sl=(w-l)/F.length,x=i=>l+(i+.5)*sl,nh=F.map(d=>norm(c,d.k).hi),nv=nh.filter(v=>v!=null),lo=Math.min(...F.map(d=>d.lo),...nv)-2,hi=Math.max(...F.map(d=>d.hi),...nv)+2,y=v=>118-(v-lo)/(hi-lo)*102,E=f=>[[l,y(f(F[0]))],...F.map((d,i)=>[x(i),y(f(d))]),[w,y(f(F.at(-1)))]],im=F.reduce((a,d,i)=>d.mid>F[a].mid?i:a,0),mid=curve(E(d=>d.mid)),g=lines(lo,hi);
  const say=i=>[["Day",`${wd(F[i].k)}, ${md(F[i].k)}`],["Range of highs",`${T(F[i].lo)} to ${T(F[i].hi)}`],["Middle",T(F[i].mid)]],fl=Math.min(...F.map(d=>d.lo)),fh=Math.max(...F.map(d=>d.hi));
  SCR.w2={n:F.length,i:im,at:p=>Math.floor((p*w-l)/sl),go:i=>{$("#ngz").innerHTML=gzIn(say(i));const u=$("#ncu");u.setAttribute("transform",`translate(${f1(x(i))} 0)`);hang(u,y(F[i].mid))}};
  return`<section class="card"><h2>${lean}</h2>${gauge("ngz",say(im),"g3")}<svg id="w2" data-scr2 tabindex="0" class="mch${ani()}" viewBox="0 0 ${w} 140" role="img" aria-label="Range of highs in the model runs for ${mdr(F[0].k,F.at(-1).k)}, from ${T(fl)} to ${T(fh)}."><defs>${tdef("ngr",y,fl,fh)}</defs>${g.map(v=>`<text x="${l-5}" y="${f1(y(v)+4)}" text-anchor="end" class="ax">${T(v)}</text><line x1="${l}" x2="${w}" y1="${f1(y(v))}" y2="${f1(y(v))}" class="gl"/>`).join("")}
  <path d="${curve(E(d=>d.hi))}L${curve(E(d=>d.lo).reverse()).slice(1)}Z" class="fan" fill="url(#ngr)"/><path d="${mid}" pathLength="1" class="ln" stroke="url(#ngr)"/>${nv.length?`<polyline points="${nh.map((v,i)=>v==null?"":[x(i),y(v)].map(f1).join()).filter(Boolean).join(" ")}" class="nl"/>`:""}${F.map((d,i)=>`<text x="${f1(x(i))}" y="136" text-anchor="middle" class="dn">${wd(d.k)}</text>`).join("")}<g id="ncu" class="cuv" transform="translate(${f1(x(im))} 0)"><line y1="${f1(y(F[im].mid))}" y2="120"/><circle r="5.5" cy="${f1(y(F[im].mid))}"/></g></svg>
  <div class="wck"><span><i class="k7"></i>Range of highs</span>${nv.length?'<span><i class="k8"></i>Normal high</span>':""}</div>${off}</section>`};
VIEW.weekly=c=>{extraLoad();const L=wk(c);if(L.length<2)return'<section class="card"><p style="margin:0">There isn\'t enough saved forecast for a week. It comes back when your phone has a signal.</p></section>';
  const a=average(c,0),b=average(c,1),box=(x,t)=>x?`<div><b>${T(x.a)}</b><span>${t}<br><em>${normSay(x.d)}</em></span></div>`:"";
  return`<section class="card whead">${hills}<div><small>${tonight(c)?"Tonight":`${wd(L[0].k)}, ${md(L[0].k)}`} to ${wd(L.at(-1).k)}, ${md(L.at(-1).k)}</small><h2>${esc(headline(c))}</h2><p>${esc(wetSay(c))}</p><div class="wn2">${box(a,"Average high")}${box(b,"Average low")}</div></div></section>
  <section class="card" id="wkone"><div class="sp"><h2>${hours(c).length<72?"The next day on one chart":"The week on one chart"}</h2><span class="mu">Slide to read it</span></div>${weekOne(c)}</section>
  ${stand(c)}${adds(c)}${nextOne(c)}<button class="btn q alld" data-fv="daily">${ic("cal",20)}See every day</button>`};

// ---- in the Forecast tab: it opens on the week. FC.x is the open day ("" when none is).
FC.v="weekly";FC.x=null;
const showRow=k=>{const e=document.querySelector(`.mrow[data-k="${k}"]`),s=$("#screen");if(e)s.scrollTop+=e.getBoundingClientRect().top-s.getBoundingClientRect().top-12};
document.addEventListener("click",e=>{const b=e.target.closest("[data-fx],[data-fh],[data-wk]");if(b){const d=b.dataset;if(d.wk){FC.v="weekly";return draw()}if(d.fh){FC.v="hourly";FC.d=d.fh;return draw()}FC.x=FC.x===d.fx?"":d.fx;draw(1);const r=document.querySelector(".mrow.on");if(r&&r.getBoundingClientRect().top<$("#screen").getBoundingClientRect().top)showRow(FC.x);return}
  const g=e.target.closest("[data-fg]");if(g&&!g.disabled){FC.x=g.dataset.fg;draw();showRow(FC.x)}});   // forecast-tab.js has already opened Daily

// ---- no town yet: after a no to the location question it asks for a town, and the country's radar can be seen without one
document.addEventListener("focusin",e=>{const h=e.target.id==="q"&&$("#screen .hero");if(h)h.classList.add("typing")});   // room for the keyboard on a small phone
const first=()=>{let no=0;try{no=localStorage.getItem("cwxapp1.asked")==="no"}catch(e){}return start().replace("Where are you?",no?"Pick a town":"$&").replace("Pick your town once. The app remembers it on this phone.",no?"Type a town or ZIP code. You only do this once.":"Share your location and your forecast opens by itself. Or type your town.")
  .replace('<p class="mu">No account',`<button class="btn q" data-act="look" style="background:var(--card)">${ic("radar",20)}Look at the US radar first</button>$&`)};
for(const k of["today","forecast"]){const f=PG[k];PG[k]=()=>city()?f():first()}
ACT.look=()=>{S.mode="radar";go({tab:"radar",sub:""})};
}
