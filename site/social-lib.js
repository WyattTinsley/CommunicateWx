// Shared by communicatewx.com/stats.html, growth.html and plan.html: loading the numbers server/social.py writes, and small charts.
const SOCIAL=(()=>{
const BASE="https://maps.communicatewx.com/social/",EVERY=60e3,DAY=86400,ET="America/New_York",$=i=>document.getElementById(i);
const esc=s=>String(s).replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`),n=x=>x==null?"–":Math.round(x).toLocaleString("en-US");
const short=x=>x==null?"–":x<1e4?n(x):new Intl.NumberFormat("en-US",{notation:"compact",maximumFractionDigits:1}).format(x);
const total=x=>x==null?"–":x<1e6?n(x):(x/1e6).toFixed(2)+"M";      // the big numbers: every digit like the followers, and 2.35M from a million
const near=x=>{const m=x<1000?10:x<1e4?100:x<1e5?1000:x<1e6?1e4:1e5;return x<1e6?n(Math.round(x/m)*m):short(Math.round(x/m)*m)};     // a guess isn't good to the last digit
const day=t=>new Date(t*1e3).toLocaleDateString("en-US",{month:"short",day:"numeric"}),clock=t=>new Date(t*1e3).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}),full=t=>`${day(t)}, ${clock(t)}`;
const east=(t,o)=>new Date(t*1e3).toLocaleString("en-US",{timeZone:ET,...o}),hourET=t=>+east(t,{hour:"numeric",hourCycle:"h23"}),hr=h=>`${h%12||12} ${h<12?"AM":"PM"}`;
const SITES=[["fb","Facebook","followers"],["yt","YouTube","subscribers"],["tt","TikTok","followers"]];
const rounded=(k,x)=>k==="yt"&&x>=1000;                              // YouTube cuts its public count to three digits from 1,000 up (1,005 shows as 1,000)
const chosen=id=>SITES.filter(s=>!$(id).value||s[0]===$(id).value);

/* ---------- drawing */
function svg(box,H,draw,label=""){box.style.height=H+"px";const W=box.clientWidth||300;box.innerHTML=`<svg role="img" aria-label="${esc(label)}">${draw(W)}</svg><div class="tip" hidden></div>`}
function tips(box,at){const tip=box.querySelector(".tip"),W=box.clientWidth;box.onpointermove=box.onpointerdown=e=>{const r=at(e.clientX-box.getBoundingClientRect().left);if(!r)return;tip.hidden=false;tip.innerHTML=r[1];tip.style.left=Math.max(0,Math.min(W-tip.offsetWidth,r[0]-tip.offsetWidth/2))+"px"};box.onpointerleave=()=>tip.hidden=true}
function scale(lo,hi){const raw=(hi-lo||1)/3,mag=10**Math.floor(Math.log10(raw)),st=Math.max(1,[1,2,5,10].map(m=>m*mag).find(s=>s>=raw));lo=Math.floor(lo/st)*st;hi=Math.ceil(hi/st)*st;const t=[];for(let v=lo;v<=hi+st/2;v+=st)t.push(v);return{lo,hi,t}}
const grid=(s,L,W,y)=>s.t.map(v=>`<line x1="${L}" x2="${W-4}" y1="${y(v)}" y2="${y(v)}" stroke="#2a4262"/><text x="${L-8}" y="${y(v)+4}" text-anchor="end">${short(v)}</text>`).join("");
const left=s=>Math.max(...s.t.map(v=>short(v).length))*7+12;

function lines(box,k,a,label){
  if(a.length<2){box.innerHTML='<div class="wait">Fills in as counts come in.</div>';return}
  let W,L,s,x,y;const t0=a[0][0],t1=a[a.length-1][0],H=150,vs=a.map(p=>p[1]);
  svg(box,H,w=>{W=w;s=scale(Math.min(...vs),Math.max(...vs));L=left(s);x=t=>L+(t-t0)/(t1-t0)*(W-L-8);y=v=>10+(s.hi-v)/(s.hi-s.lo)*(H-32);const e=a[a.length-1],q=t1-t0<1.5*DAY?clock:day;
  return grid(s,L,W,y)+`<text x="${L}" y="${H-3}">${q(t0)}</text><text x="${W-6}" y="${H-3}" text-anchor="end">${q(t1)}</text><polyline points="${a.map(p=>x(p[0]).toFixed(1)+","+y(p[1]).toFixed(1)).join(" ")}" fill="none" stroke="var(--${k})" stroke-width="2" stroke-linejoin="round"/><circle cx="${x(e[0])}" cy="${y(e[1])}" r="4.5" fill="var(--${k})" stroke="#12263f" stroke-width="2"/>`},`${n(a[0][1])} ${label} on ${full(t0)}, ${n(a[a.length-1][1])} on ${full(t1)}`);
  tips(box,px=>{const p=a.reduce((m,q)=>Math.abs(x(q[0])-px)<Math.abs(x(m[0])-px)?q:m);return[x(p[0]),`<b>${n(p[1])}</b> ${label}<br>${day(p[0])}, ${clock(p[0])}`]});
}
/* bars: [[label for the pointer, value, label under the bar or "", marked], ...] */
function bars(box,k,b,H=150,label=""){
  let W,L,s,w;const top=b.some(q=>q[3])?24:10;
  svg(box,H,W_=>{W=W_;s=scale(0,Math.max(1,...b.map(q=>q[1])));L=left(s);w=(W-L-4)/b.length;const y=v=>top+(s.hi-v)/s.hi*(H-top-22);
  return grid(s,L,W,y)+b.map((q,i)=>{const X=L+i*w,h=y(0)-y(q[1]),r=Math.min(4,h,w/2-1);return(h>0?`<path d="M${X+1} ${y(0)}v${-(h-r)}q0 ${-r} ${r} ${-r}h${w-2-2*r}q${r} 0 ${r} ${r}v${h-r}z" fill="var(--${k})"/>`:"")+(q[2]?`<text x="${X+w/2}" y="${H-4}" text-anchor="middle">${q[2]}</text>`:"")+(q[3]?`<path d="M${X+w/2-6} 6h12l-6 9z" fill="#f2a900"/>`:"")}).join("")},label);
  tips(box,px=>{const i=Math.floor((px-L)/w);return b[i]&&[L+(i+.5)*w,b[i][0]]});
}


/* ---------- numbers. A history is [[time, value], ...], oldest first */
let D=null,P={},A={},pastAt=0,nextAt=0,busy=false,failed=false,paint=()=>{};
function hist(k,i=1){                                   // i: 1 followers, 2 views, 3 likes
  const a=(P[k]||[]).filter(p=>p[i]!=null).map(p=>[p[0],p[i]]),s=D.sites[k],v=s&&s[["","f","v","l"][i]];
  if(v!=null&&(!a.length||s.at>a[a.length-1][0]))a.push([s.at,v]);return a}
// Views gained since counting began. Facebook and TikTok only show their newest 10 videos, so their sum drops when an old one falls off: drops count as 0
function gained(k){let g=0;return hist(k,2).map((p,i,a)=>[p[0],g+=i?Math.max(0,p[1]-a[i-1][1]):0])}
function count(a,t){let i=a.findIndex(p=>p[0]>=t);if(i<0)return a[a.length-1][1];if(!i)return a[0][1];const p=a[i-1],q=a[i];return p[1]+(q[1]-p[1])*(t-p[0])/(q[0]-p[0])}      // the value at a time, straight between two counts
function per(a,from,step){const out=[],end=a[a.length-1][0];from=Math.max(from,a[0][0]);for(let t=end;t-step>=from-60;t-=step)out.unshift([t-step,Math.max(0,count(a,t)-count(a,t-step))]);return out}      // [[start, gain], ...] for each step

const get=async f=>{const c=new AbortController(),t=setTimeout(()=>c.abort(),20e3);try{const r=await fetch(BASE+f,{cache:"no-store",signal:c.signal});if(!r.ok)throw Error(r.status);return await r.json()}finally{clearTimeout(t)}};
async function load(){
  if(busy)return;busy=true;
  try{D=await get("now.json");if(document.getElementById("app"))[A.clicks,A.store]=await Promise.all(["clicks.json","app.json"].map((f,i)=>get(f).catch(()=>[A.clicks,A.store][i])));if(Date.now()-pastAt>6e5){P=await get("past.json");pastAt=Date.now()}failed=false}catch(e){failed=true}
  busy=false;nextAt=Date.now()+EVERY;
  const stale=D&&Date.now()/1e3-D.at>600,note=$("note");note.hidden=!failed&&!stale;
  note.textContent=failed?D?"Couldn't get new numbers just now, so these are the last ones. Trying again every minute.":"The numbers can't be reached right now. Trying again every minute.":stale?`No new numbers since ${full(D.at)}. The server that reads them may be down.`:"";
  redraw();tick();
}
const redraw=()=>{if(D&&pastAt)paint(D,A)};
const tick=()=>{$("when").textContent=(D?`Updated ${clock(D.at)}, `:"")+(busy?"checking now":`next check in ${Math.max(0,Math.ceil((nextAt-Date.now())/1e3))} s`)};
function start(f){                                       // f(D,A) draws the page: after each check, a drop-down change or a new window size
  paint=f;for(const s of document.querySelectorAll("select"))s.addEventListener("change",redraw);
  addEventListener("resize",redraw);setInterval(()=>{if(document.hidden)return;if(Date.now()>=nextAt)load();tick()},1e3);
  document.addEventListener("visibilitychange",()=>{if(!document.hidden&&Date.now()>=nextAt)load()});load();
}
return{DAY,$,esc,n,short,total,near,day,clock,full,east,hourET,hr,SITES,rounded,chosen,svg,tips,scale,grid,left,lines,bars,hist,gained,count,per,start,redraw};
})();
