// communicatewx.com/stats.html: the social accounts' public numbers. server/social.py writes both files; this page asks every minute.
(()=>{
const BASE="https://maps.communicatewx.com/social/",EVERY=60e3,DAY=86400;
const SITES=[["fb","Facebook","followers","newest 10 videos","https://www.facebook.com/CommunicateWeather","https://www.facebook.com/professional_dashboard/"],
  ["yt","YouTube","subscribers","all videos","https://www.youtube.com/@CommunicateWeather","https://studio.youtube.com/"],
  ["tt","TikTok","followers","newest 10 videos","https://www.tiktok.com/@communicatewx","https://www.tiktok.com/tiktokstudio/analytics"]];
const $=i=>document.getElementById(i),esc=s=>String(s).replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`),n=x=>x==null?"–":Number(x).toLocaleString("en-US");
const short=x=>x==null?"–":x<1e4?n(x):new Intl.NumberFormat("en-US",{notation:"compact",maximumFractionDigits:1}).format(x);
const clock=t=>new Date(t*1e3).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"});
const date=t=>new Date(t*1e3).toLocaleDateString("en-US",{month:"short",day:"numeric"}),full=t=>`${date(t)}, ${clock(t)}`;
const ago=s=>s<90?"1 min ago":s<5400?`${Math.round(s/60)} min ago`:s<129600?`${Math.round(s/3600)} h ago`:`${Math.round(s/DAY)} days ago`;
let D=null,P={},pastAt=0,nextAt=0,busy=false,failed=false,days=7,only="",sort="at";

const get=async f=>{const c=new AbortController(),t=setTimeout(()=>c.abort(),20e3);try{const r=await fetch(BASE+f,{cache:"no-store",signal:c.signal});if(!r.ok)throw Error(r.status);return await r.json()}finally{clearTimeout(t)}};
async function load(){
  if(busy)return;busy=true;
  try{D=await get("now.json");failed=false;
    if(Date.now()-pastAt>6e5)try{P=await get("past.json");pastAt=Date.now()}catch(e){}
  }catch(e){failed=true}
  busy=false;nextAt=Date.now()+EVERY;draw();tick();
}
const line=k=>{const a=(P[k]||[]).map(p=>[p[0],p[1]]),s=D.sites[k];if(s&&(!a.length||s.at>a[a.length-1][0]))a.push([s.at,s.f]);return a};

// Followers gained since the last count at least a day old, saying since when if that is much longer ago
function gained(k){
  const a=line(k),end=a[a.length-1];if(!end)return"";
  const old=a.filter(p=>p[0]<=end[0]-DAY).pop();if(!old)return"";
  const d=end[1]-old[1],when=end[0]-old[0]<DAY*1.15?"in 24 h":`since ${date(old[0])}`;
  return`<span class="${d>0?"up":""}">${d>0?"+":d<0?"−":""}${n(Math.abs(d))}</span> ${when}`;
}

function chart(box,k,name){
  const now=D.at,from=now-days*DAY,all=line(k);let a=all.filter(p=>p[0]>=from);
  const before=all.filter(p=>p[0]<from).pop();
  if(before&&a.length){const b=a[0],f=(from-before[0])/(b[0]-before[0]);a=[[from,before[1]+(b[1]-before[1])*f,1],...a]}   // where the line enters the chart; not a count, so the pointer skips it
  if(a.length<2){box.innerHTML='<div class="wait">The chart fills in as counts come in.</div>';return}
  const W=box.clientWidth||300,H=150,R=8,B=22,T=10,t0=a[0][0],t1=a[a.length-1][0];
  let lo=Math.min(...a.map(p=>p[1])),hi=Math.max(...a.map(p=>p[1]));if(hi-lo<4){lo=Math.max(0,lo-2);hi+=2}
  const raw=(hi-lo)/2,mag=10**Math.floor(Math.log10(raw)),step=Math.max(1,[1,2,5,10].map(m=>m*mag).find(s=>s>=raw));
  lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;
  const ticks=[];for(let v=lo;v<=hi+step/2;v+=step)ticks.push(v);
  const L=Math.max(...ticks.map(v=>n(v).length))*7+10,x=t=>L+(t-t0)/(t1-t0||1)*(W-L-R),y=v=>T+(hi-v)/(hi-lo)*(H-T-B),lab=t=>t1-t0<DAY*1.5?clock(t):date(t);
  const pts=a.map(p=>`${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`),col=`var(--${k})`,e=a[a.length-1];
  box.innerHTML=`<svg role="img" aria-label="${name} from ${n(Math.round(a[0][1]))} on ${full(t0)} to ${n(e[1])} on ${full(t1)}">${ticks.map(v=>`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="#2a4262"/><text x="${L-8}" y="${y(v)+4}" text-anchor="end">${n(v)}</text>`).join("")}
<text x="${L}" y="${H-3}">${lab(t0)}</text><text x="${W-R}" y="${H-3}" text-anchor="end">${lab(t1)}</text>
<polyline points="${pts.join(" ")}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${x(e[0])}" cy="${y(e[1])}" r="4.5" fill="${col}" stroke="#12263f" stroke-width="2"/>
<g class="at" hidden><line y1="${T}" y2="${H-B}" stroke="#a9bbd0"/><circle r="4.5" fill="${col}" stroke="#fff" stroke-width="2"/></g></svg><div class="tip" hidden></div>`;
  const g=box.querySelector(".at"),tip=box.querySelector(".tip"),real=a.filter(p=>!p[2]);
  box.onpointermove=box.onpointerdown=ev=>{
    const px=ev.clientX-box.getBoundingClientRect().left,p=real.reduce((m,q)=>Math.abs(x(q[0])-px)<Math.abs(x(m[0])-px)?q:m),X=x(p[0]);
    g.removeAttribute("hidden");tip.hidden=false;g.children[0].setAttribute("x1",X);g.children[0].setAttribute("x2",X);g.children[1].setAttribute("cx",X);g.children[1].setAttribute("cy",y(p[1]));
    tip.innerHTML=`<b>${n(p[1])}</b> ${full(p[0])}`;tip.style.left=Math.max(0,Math.min(W-tip.offsetWidth,X-tip.offsetWidth/2))+"px";
  };
  box.onpointerleave=()=>{g.setAttribute("hidden","");tip.hidden=true};
}

function draw(){
  const note=$("note"),stale=D&&Date.now()/1e3-D.at>600;
  note.hidden=!failed&&!stale;note.textContent=failed&&!D?"The numbers can't be reached right now. Trying again every minute.":failed?"Couldn't get new numbers just now, so these are the last ones. Trying again every minute.":stale?`No new numbers since ${full(D.at)}. The server that reads them may be down.`:"";
  if(!D)return;
  const S=D.sites,sum=f=>SITES.reduce((t,[k])=>S[k]&&S[k][f]!=null?t+S[k][f]:t,0),known=D.vids.filter(v=>v.d!=null);
  $("all").textContent=n(sum("f"));$("views").textContent=short(sum("v"));$("day").textContent=known.length?short(known.reduce((t,v)=>t+v.d,0)):"–";
  $("sites").innerHTML=SITES.map(([k,name,who,what,url,own])=>{const s=S[k],late=s&&D.at-s.at>600;return`<article class="card site"><h2><i class="dot" style="background:var(--${k})"></i>${name}</h2>
<b class="big">${s?n(s.f):"–"}</b><span class="lab">${who}</span><div class="gain">${gained(k)}</div>
<div class="more"><div><b>${s?short(s.v):"–"}</b><span class="lab">views, ${what}</span></div>${s&&s.l!=null?`<div><b>${short(s.l)}</b><span class="lab">likes</span></div>`:""}${s&&s.n!=null?`<div><b>${n(s.n)}</b><span class="lab">videos</span></div>`:""}</div>
<div class="plot" data-k="${k}"></div><div class="foot"><span class="${late?"old":""}">${s?late?`Last read ${ago(D.at-s.at)}`:`Read ${clock(s.at)}`:"Not read yet"}</span><span><a href="${url}" target="_blank" rel="noopener">Profile</a> · <a href="${own}" target="_blank" rel="noopener">Full analytics</a></span></div></article>`}).join("");
  charts();table();
}
const charts=()=>D&&document.querySelectorAll(".plot").forEach(b=>{const s=SITES.find(q=>q[0]===b.dataset.k);chart(b,s[0],`${s[1]} ${s[2]}`)});
function table(){
  const a=D.vids.filter(v=>!only||v.s===only).sort((p,q)=>(q[sort]??-1)-(p[sort]??-1));
  $("vids").innerHTML=a.map(v=>`<tr><td><a href="${esc(v.u)}" target="_blank" rel="noopener">${esc(v.t||"Untitled video")}</a><small><i class="dot" style="background:var(--${v.s})"></i>${SITES.find(q=>q[0]===v.s)[1]}, ${full(v.at)}</small></td><td>${n(v.v)}</td><td class="${v.d>0?"up":""}">${v.d==null?"–":(v.d>0?"+":"")+n(v.d)}</td></tr>`).join("")||'<tr><td colspan="3">No videos read yet.</td></tr>';
}
const tick=()=>{$("when").textContent=(D?`Updated ${clock(D.at)}, `:"")+(busy?"checking now":`next check in ${Math.max(0,Math.ceil((nextAt-Date.now())/1e3))} s`)};
const pick=(id,f)=>$(id).addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;for(const o of $(id).children)o.setAttribute("aria-pressed",o===b);f(b.dataset);if(D)id==="span"?charts():table()});
pick("span",d=>days=+d.d);pick("only",d=>only=d.s);pick("sort",d=>sort=d.k);
addEventListener("resize",charts);
setInterval(()=>{if(document.hidden)return;if(Date.now()>=nextAt)load();tick()},1e3);
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&Date.now()>=nextAt)load()});
load();
})();
