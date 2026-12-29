// communicatewx.com/growth.html: where the follower counts could go. Worked out here from the counts server/social.py records.
(()=>{
const DAY=86400;

/* The projection. a = [[time, followers], ...] oldest first; only counts up to `now` are used.
   Followers come in bursts, so a straight line through today's pace would be far too high. Instead today's pace fades
   into a steady one:  gained(d) = steady*d + (pace - steady)*fade*(1 - e^(-d/fade))
     slow    steady = the quietest fifth of days, fade 0.7 days
     likely  steady = halfway (as a ratio) between the quietest days and the average day, fade 1.5 days
     fast    steady = the average day, hits included, fade 1.5 days
   Days looked at: up to the last 28. */
function count(a,t){                                     // followers at a time, straight between two counts
  let i=a.findIndex(p=>p[0]>=t);if(i<0)return a[a.length-1][1];if(!i)return a[0][1];
  const p=a[i-1],q=a[i];return p[1]+(q[1]-p[1])*(t-p[0])/(q[0]-p[0]);
}
function project(all,now){
  const a=all.filter(p=>p[0]<=now);if(a.length<2)return null;
  const end=a[a.length-1],t=end[0],days=Math.min(28,Math.floor((t-a[0][0])/DAY));if(days<3)return null;
  const g=[];for(let i=0;i<days;i++)g.push(Math.max(0,count(a,t-i*DAY)-count(a,t-(i+1)*DAY)));
  const pace=Math.min(g[0],Math.max(0,2*(end[1]-count(a,t-DAY/2)))),avg=g.reduce((x,y)=>x+y,0)/days,quiet=Math.min(avg,Math.max(.5,[...g].sort((x,y)=>x-y)[Math.floor((days-1)*.2)]));
  const run=(steady,fade)=>d=>end[1]+steady*d+Math.max(0,pace-steady)*fade*(1-Math.exp(-d/fade));
  return{at:t,now:end[1],days,pace,lo:run(quiet,.7),mid:run(Math.sqrt(quiet*avg),1.5),hi:run(avg,1.5)};
}
if(typeof document==="undefined"){module.exports={project};return}

const BASE="https://maps.communicatewx.com/social/",EVERY=60e3;
const SITES=[["fb","Facebook","followers"],["yt","YouTube","subscribers"],["tt","TikTok","followers"]];
// What a number of followers opens up, from each site's own rules (checked Dec 2026). Views are needed too where it says so.
const GOALS={fb:[[10000,""],[25000,""],[50000,""],[100000,""]],
  yt:[[1000,"Follower part of earning from ads; views are needed too"],[5000,""],[10000,""],[100000,""]],
  tt:[[1000,""],[10000,"Follower part of TikTok's Creator Rewards"],[50000,""],[100000,""]]};
const $=i=>document.getElementById(i),n=x=>Math.round(x).toLocaleString("en-US");
const near=x=>{const m=x<1000?10:x<1e4?100:x<1e5?1000:1e4;return n(Math.round(x/m)*m)};     // a guess isn't good to the last digit
const day=t=>new Date(t*1e3).toLocaleDateString("en-US",{month:"short",day:"numeric"});
const clock=t=>new Date(t*1e3).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
let D=null,P={},pastAt=0,nextAt=0,busy=false,failed=false,ahead=30;

const get=async f=>{const c=new AbortController(),t=setTimeout(()=>c.abort(),20e3);try{const r=await fetch(BASE+f,{cache:"no-store",signal:c.signal});if(!r.ok)throw Error(r.status);return await r.json()}finally{clearTimeout(t)}};
async function load(){
  if(busy)return;busy=true;
  try{D=await get("now.json");if(Date.now()-pastAt>6e5){P=await get("past.json");pastAt=Date.now()}failed=false}catch(e){failed=true}
  busy=false;nextAt=Date.now()+EVERY;draw();tick();
}
const line=k=>{const a=(P[k]||[]).map(p=>[p[0],p[1]]),s=D.sites[k];if(s&&(!a.length||s.at>a[a.length-1][0]))a.push([s.at,s.f]);return a};

function chart(box,k,name,m){
  const col=`var(--${k})`,back=Math.max(7,Math.min(ahead,28)),a=line(k).filter(p=>p[0]>=m.at-back*DAY),f=[];
  for(let i=0;i<=40;i++){const d=ahead*(i/40)**1.5;f.push([m.at+d*DAY,m.lo(d),m.mid(d),m.hi(d)])}
  const W=box.clientWidth||300,H=190,R=8,B=22,T=10,t0=a[0][0],t1=f[40][0],top=f[40][3],min=Math.min(...a.map(p=>p[1]));
  const raw=(top-min*.9)/3,mag=10**Math.floor(Math.log10(raw)),step=Math.max(1,[1,2,5,10].map(q=>q*mag).find(q=>q>=raw)),lo=Math.floor(min*.9/step)*step,hi=Math.ceil(top/step)*step;
  const ticks=[];for(let v=lo;v<=hi+step/2;v+=step)ticks.push(v);
  const L=Math.max(...ticks.map(v=>n(v).length))*7+10,x=t=>L+(t-t0)/(t1-t0)*(W-L-R),y=v=>T+(hi-v)/(hi-lo)*(H-T-B),xy=(t,v)=>`${x(t).toFixed(1)},${y(v).toFixed(1)}`,X0=x(m.at);
  box.innerHTML=`<svg role="img" aria-label="${name}: ${n(m.now)} now. In ${ahead} days likely ${near(f[40][2])}, between ${near(f[40][1])} and ${near(top)}.">${ticks.map(v=>`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="#2a4262"/><text x="${L-8}" y="${y(v)+4}" text-anchor="end">${n(v)}</text>`).join("")}
<text x="${L}" y="${H-3}">${day(t0)}</text>${X0>L+75&&X0<W-R-75?`<text x="${X0}" y="${H-3}" text-anchor="middle">Today</text>`:""}<text x="${W-R}" y="${H-3}" text-anchor="end">${day(t1)}</text>
<polygon points="${f.map(p=>xy(p[0],p[3])).join(" ")} ${[...f].reverse().map(p=>xy(p[0],p[1])).join(" ")}" fill="${col}" opacity=".25"/>
<polyline points="${f.map(p=>xy(p[0],p[2])).join(" ")}" fill="none" stroke="${col}" stroke-width="2" stroke-dasharray="5 4"/>
<polyline points="${a.map(p=>xy(p[0],p[1])).join(" ")}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round"/><circle cx="${X0}" cy="${y(m.now)}" r="4.5" fill="${col}" stroke="#12263f" stroke-width="2"/>
<g class="at" hidden><line y1="${T}" y2="${H-B}" stroke="#a9bbd0"/><circle r="4.5" fill="${col}" stroke="#fff" stroke-width="2"/></g></svg><div class="tip" hidden></div>`;
  const g=box.querySelector(".at"),tip=box.querySelector(".tip");
  box.onpointermove=box.onpointerdown=ev=>{
    const px=Math.max(L,Math.min(W-R,ev.clientX-box.getBoundingClientRect().left)),t=t0+(px-L)/(W-L-R)*(t1-t0);let X,v,w;
    if(t<=m.at){const p=a.reduce((b,q)=>Math.abs(q[0]-t)<Math.abs(b[0]-t)?q:b);X=x(p[0]);v=p[1];w=`<b>${n(v)}</b> ${day(p[0])}`}
    else{const d=(t-m.at)/DAY;X=px;v=m.mid(d);w=`<b>${near(v)}</b> likely, ${day(t)}<br>${near(m.lo(d))} to ${near(m.hi(d))}`}
    g.removeAttribute("hidden");tip.hidden=false;g.children[0].setAttribute("x1",X);g.children[0].setAttribute("x2",X);g.children[1].setAttribute("cx",X);g.children[1].setAttribute("cy",y(v));
    tip.innerHTML=w;tip.style.left=Math.max(0,Math.min(W-tip.offsetWidth,X-tip.offsetWidth/2))+"px";
  };
  box.onpointerleave=()=>{g.setAttribute("hidden","");tip.hidden=true};
}

function when(f,goal,at){                                // first day the line reaches the goal, up to 6 months out
  for(let d=0;d<=180;d+=d<14?.5:1)if(f(d)>=goal)return day(at+d*DAY);
  return"6+ months";
}
function draw(){
  const stale=D&&Date.now()/1e3-D.at>600;
  $("note").hidden=!failed&&!stale;$("note").textContent=failed?"The newest numbers can't be reached right now. Trying again every minute.":stale?`No new numbers since ${day(D.at)}, ${clock(D.at)}. The projection starts from there.`:"";
  if(!D||!pastAt)return;
  const M=SITES.map(([k])=>[k,project(line(k),D.at)]).filter(q=>q[1]),sum=(w,d)=>M.reduce((t,q)=>t+q[1][w](d),0);
  $("head").textContent=`In ${ahead} days`;
  if(!M.length){$("says").textContent="A projection needs at least 3 days of counts.";return}
  for(const w of["lo","mid","hi"])$(w).textContent=near(sum(w,ahead));
  $("says").textContent=`Followers on all accounts together, from ${n(sum("mid",0))} now.`+(ahead===90?` 90 days is a rough guess: it's based on ${Math.min(...M.map(q=>q[1].days))} days of counts.`:"");
  $("sites").innerHTML=M.map(([k,m])=>{const s=SITES.find(q=>q[0]===k);return`<article class="card site"><h2><i class="dot" style="background:var(--${k})"></i>${s[1]}</h2>
<b class="big">${near(m.mid(ahead))}</b><span class="lab">${s[2]} by ${day(m.at+ahead*DAY)}, likely</span><div class="range">Between ${near(m.lo(ahead))} and ${near(m.hi(ahead))}</div>
<div class="plot tall" data-k="${k}"></div><div class="foot"><span>Now ${n(m.now)}</span><span>Pace now: about ${near(m.pace)} a day</span></div></article>`}).join("");
  charts();
  $("goals").innerHTML=M.flatMap(([k,m])=>GOALS[k].filter(g=>g[0]>m.now).slice(0,2).map(([v,why])=>`<tr><td>${n(v)} on ${SITES.find(q=>q[0]===k)[1]}${why?`<small>${why}</small>`:""}</td><td>${when(m.hi,v,m.at)}</td><td>${when(m.mid,v,m.at)}</td><td>${when(m.lo,v,m.at)}</td></tr>`)).join("");
  // The same projection run on only the counts it would have had back then, next to what really happened
  $("check").innerHTML=[1,7,30].flatMap(b=>M.map(([k,m])=>{const old=project(line(k),m.at-b*DAY);if(!old||m.at-b*DAY-old.at>DAY/4)return"";
    const said=old.mid((m.at-old.at)/DAY),off=(said-m.now)/m.now*100;
    return`<tr><td>${SITES.find(q=>q[0]===k)[1]}<small>From ${b===1?"a day":b+" days"} ago</small></td><td>${near(said)}</td><td>${n(m.now)}</td><td>${Math.abs(off)<.5?"0%":`${Math.round(Math.abs(off))}% ${off<0?"low":"high"}`}</td></tr>`})).join("")||'<tr><td colspan="4">Fills in as days pass.</td></tr>';
}
const charts=()=>D&&pastAt&&document.querySelectorAll(".plot").forEach(b=>{const s=SITES.find(q=>q[0]===b.dataset.k),m=project(line(s[0]),D.at);if(m)chart(b,s[0],`${s[1]} ${s[2]}`,m)});
const tick=()=>{$("when").textContent=(D?`Updated ${clock(D.at)}, `:"")+(busy?"checking now":`next check in ${Math.max(0,Math.ceil((nextAt-Date.now())/1e3))} s`)};
$("span").addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;for(const o of $("span").children)o.setAttribute("aria-pressed",o===b);ahead=+b.dataset.d;draw()});
addEventListener("resize",charts);
setInterval(()=>{if(document.hidden)return;if(Date.now()>=nextAt)load();tick()},1e3);
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&Date.now()>=nextAt)load()});
load();
})();
