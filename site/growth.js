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
/* One video's views from here. v = {at: posted, pts: [[time, views], ...]}; past = what the site's recent videos have reached.
   Views an hour over the last 3 hours, fading:  gained(h) = pace*fade*(1 - e^(-h/fade)), h in hours, fade = 4 / 10 / 30.
   From seven 24-hour stretches of Dec 26 to 28 2026: the next day brought 3 to 18 hours' worth of the pace, 9 in the middle.
   Five of the seven ended inside slow to fast.
   Hits often start 3 to 5 hours after posting, so before 3 hours the range is what recent videos reached (low quarter, middle, top tenth). */
function video(v,past,now){
  const a=v.pts,e=a[a.length-1],age=(now-v.at)/3600,back=Math.max(v.at,e[0]-3*3600),was=a[0][0]>back?a[0][0]-v.at<1800||back===v.at?0:a[0][1]:count(a,back),from=was===0?v.at:Math.max(back,a[0][0]);
  const pace=Math.max(0,e[1]-was)/Math.max(.5,(e[0]-from)/3600),run=c=>h=>e[1]+pace*c*(1-Math.exp(-h/c)),r={now:e[1],pace,age,young:age<3,lo:run(4),mid:run(10),hi:run(30)};
  if(r.young&&past.length>4){const s=[...past].sort((x,y)=>x-y),at=q=>s[Math.round((s.length-1)*q)],to=(f,goal)=>h=>Math.max(f(h),e[1]+(goal-e[1])*(1-Math.exp(-h/10))/(1-Math.exp(-2.4)));
    r.lo=to(r.lo,at(.25));r.mid=to(r.mid,at(.5));r.hi=to(r.hi,at(.9))}
  return r;
}
if(typeof document==="undefined"){module.exports={project,video};return}

const{$,n,near,day,clock,esc,SITES,rounded,chosen,hist,gained,svg,tips,scale,grid,left,start}=SOCIAL;
// What a number of followers opens up, from each site's own rules (checked Dec 2026). Views are needed too where it says so.
const GOALS={fb:[[10000,""],[25000,""],[50000,""],[100000,""]],
  yt:[[1000,"Follower part of earning from ads; views are needed too"],[5000,""],[10000,""],[100000,""]],
  tt:[[1000,""],[10000,"Follower part of TikTok's Creator Rewards"],[50000,""],[100000,""]]};
let ahead=30,views=false;
const line=k=>views?gained(k):hist(k);

function chart(box,k,name,m){
  const col=`var(--${k})`,back=Math.max(7,Math.min(ahead,28)),a=line(k).filter(p=>p[0]>=m.at-back*DAY),f=[],H=190;
  for(let i=0;i<=40;i++){const d=ahead*(i/40)**1.5;f.push([m.at+d*DAY,m.lo(d),m.mid(d),m.hi(d)])}
  const t0=a[0][0],t1=f[40][0];let W,L,x;
  svg(box,H,w=>{W=w;const s=scale(Math.min(...a.map(p=>p[1]))*.9,f[40][3]),y=v=>10+(s.hi-v)/(s.hi-s.lo)*(H-32);L=left(s);x=t=>L+(t-t0)/(t1-t0)*(W-L-8);const xy=(t,v)=>`${x(t).toFixed(1)},${y(v).toFixed(1)}`,X0=x(m.at);
  return`${grid(s,L,W,y)}<text x="${L}" y="${H-3}">${day(t0)}</text>${X0>L+75&&X0<W-83?`<text x="${X0}" y="${H-3}" text-anchor="middle">Today</text>`:""}<text x="${W-6}" y="${H-3}" text-anchor="end">${day(t1)}</text>
<polygon points="${f.map(p=>xy(p[0],p[3])).join(" ")} ${[...f].reverse().map(p=>xy(p[0],p[1])).join(" ")}" fill="${col}" opacity=".25"/><polyline points="${f.map(p=>xy(p[0],p[2])).join(" ")}" fill="none" stroke="${col}" stroke-width="2" stroke-dasharray="5 4"/>
<polyline points="${a.map(p=>xy(p[0],p[1])).join(" ")}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round"/><circle cx="${X0}" cy="${y(m.now)}" r="4.5" fill="${col}" stroke="#12263f" stroke-width="2"/>`},
  `${name}: in ${ahead} days likely ${near(f[40][2])}, between ${near(f[40][1])} and ${near(f[40][3])}`);
  tips(box,px=>{const t=t0+(Math.max(L,Math.min(W-8,px))-L)/(W-L-8)*(t1-t0);
    if(t<=m.at){const p=a.reduce((b,q)=>Math.abs(q[0]-t)<Math.abs(b[0]-t)?q:b);return[x(p[0]),`<b>${n(p[1])}</b> ${day(p[0])}`]}
    const d=(t-m.at)/DAY;return[x(t),`<b>${near(m.mid(d))}</b> likely, ${day(t)}<br>${near(m.lo(d))} to ${near(m.hi(d))}`]});
}

function newest(D){                                      // each site's newest video: views so far, and the next 24 hours
  const S=chosen("site"),R={},H=150;
  $("newest").innerHTML=S.map(([k,name])=>{
    const w=(D.newest||{})[k],v=w&&D.vids.find(q=>q.u===w.u),top=`<article class="card site"><h2><i class="dot" style="background:var(--${k})"></i>${name}</h2>`;
    if(!v)return top+'<b class="big">–</b><div class="none">No video read yet.</div></article>';
    const m=R[k]=video({at:v.at,pts:w.pts},D.vids.filter(q=>q.s===k&&!q.u.includes("watch?v=")&&D.at-q.at>DAY).map(q=>q.v),D.at);m.pts=w.pts[0][0]-v.at<1800?[[v.at,0],...w.pts]:w.pts;
    const hours=m.age<1?`${Math.max(1,Math.round(m.age*60))} min`:m.age<48?`${Math.round(m.age)} h`:`${Math.round(m.age/24)} days`;
    return top+`<a class="vid" href="${esc(v.u)}" target="_blank" rel="noopener">${esc(v.t||"Untitled video")}</a><b class="big">${n(m.now)}</b><span class="lab">views, ${hours} after posting</span>
<div class="range"><b>${near(m.mid(24))}</b> likely in 24 hours, ${near(m.lo(24))} to ${near(m.hi(24))}</div><div class="plot" data-v="${k}"></div>
<div class="foot"><span>${m.young?"From your past videos":`Pace: about ${near(m.pace)} an hour`}</span><span>In a week: about ${near(m.mid(168))}</span></div></article>`}).join("");
  for(const box of document.querySelectorAll("[data-v]")){
    const k=box.dataset.v,m=R[k],a=m.pts,t0=a[0][0],e=a[a.length-1],t1=e[0]+DAY,f=Array.from({length:25},(_,h)=>h);let W,L,x;
    svg(box,H,w=>{W=w;const s=scale(0,Math.max(4,m.hi(24)));L=left(s);x=t=>L+(t-t0)/(t1-t0)*(W-L-8);const y=v=>10+(s.hi-v)/s.hi*(H-32),xy=(t,v)=>`${x(t).toFixed(1)},${y(v).toFixed(1)}`,at=(h,g)=>xy(e[0]+h*3600,g(h)),X0=x(e[0]);
      return`${grid(s,L,W,y)}<text x="${L}" y="${H-3}">${day(t0)}</text>${X0>L+60&&X0<W-70?`<text x="${X0}" y="${H-3}" text-anchor="middle">Now</text>`:""}<text x="${W-6}" y="${H-3}" text-anchor="end">${day(t1)}</text>
<polygon points="${f.map(h=>at(h,m.hi)).join(" ")} ${[...f].reverse().map(h=>at(h,m.lo)).join(" ")}" fill="var(--${k})" opacity=".25"/><polyline points="${f.map(h=>at(h,m.mid)).join(" ")}" fill="none" stroke="var(--${k})" stroke-width="2" stroke-dasharray="5 4"/>
<polyline points="${a.map(p=>xy(...p)).join(" ")}" fill="none" stroke="var(--${k})" stroke-width="2" stroke-linejoin="round"/><circle cx="${X0}" cy="${y(e[1])}" r="4.5" fill="var(--${k})" stroke="#12263f" stroke-width="2"/>`},
    `Newest video: ${n(m.now)} views now, likely ${near(m.mid(24))} in 24 hours`);
    tips(box,px=>{const t=t0+(Math.max(L,Math.min(W-8,px))-L)/(W-L-8)*(t1-t0);
      if(t<=e[0]){const p=a.reduce((b,q)=>Math.abs(q[0]-t)<Math.abs(b[0]-t)?q:b);return[x(p[0]),`<b>${n(p[1])}</b> ${day(p[0])}, ${clock(p[0])}`]}
      const h=(t-e[0])/3600;return[x(t),`<b>${near(m.mid(h))}</b> likely, ${day(t)}, ${clock(t)}<br>${near(m.lo(h))} to ${near(m.hi(h))}`]});
  }
}

function when(f,goal,at){                                // first day the line reaches the goal, up to 6 months out
  for(let d=0;d<=180;d+=d<14?.5:1)if(f(d)>=goal)return day(at+d*DAY);
  return"6+ months";
}
start(D=>{
  views=$("metric").value==="v";ahead=+$("ahead").value;
  const S=chosen("site"),M=S.map(([k])=>[k,project(line(k),D.at)]).filter(q=>q[1]),base=m=>views?m.now:0,sum=(w,d)=>M.reduce((t,[,m])=>t+m[w](d)-base(m),0),plus=views?"+":"",one=S.length===1?S[0][1]:"";
  newest(D);
  $("head").textContent=`In ${ahead} days`;$("more").hidden=views;
  for(const w of["lo","mid","hi"])$(w).textContent=M.length?plus+near(sum(w,ahead)):"–";
  $("says").textContent=!M.length?"A projection needs at least 3 days of counts."+(views?" Views have been counted since December 27.":""):(views?`New views on ${one||(M.length<S.length?M.map(q=>S.find(s=>s[0]===q[0])[1]).join(" and "):"all sites together")}.`:`Followers on ${one||"all sites together"}, from ${n(sum("mid",0))} now.`)+(ahead===90?` 90 days is a rough guess: it's based on ${Math.min(...M.map(q=>q[1].days))} days of counts.`:"");
  $("sites").innerHTML=S.map(([k,name,who])=>{const m=(M.find(q=>q[0]===k)||[])[1],top=`<article class="card site"><h2><i class="dot" style="background:var(--${k})"></i>${name}</h2>`;
    if(!m)return top+'<b class="big">–</b><div class="none">Needs 3 days of counts first.</div></article>';
    return top+`<b class="big">${plus}${near(m.mid(ahead)-base(m))}</b><span class="lab">${views?"new views":who} by ${day(m.at+ahead*DAY)}, likely</span><div class="range">Between ${plus}${near(m.lo(ahead)-base(m))} and ${plus}${near(m.hi(ahead)-base(m))}</div>
<div class="plot" data-k="${k}"></div><div class="foot"><span>${views?`${n(m.now)} counted since ${day(line(k)[0][0])}`:`Now ${n(m.now)}${rounded(k,m.now)?" (rounded)":""}`}</span><span>Pace now: about ${near(m.pace)} a day</span></div></article>`}).join("");
  for(const b of document.querySelectorAll("#sites .plot")){const s=SITES.find(q=>q[0]===b.dataset.k);chart(b,s[0],`${s[1]} ${views?"views":s[2]}`,M.find(q=>q[0]===s[0])[1])}
  if(views)return;
  $("goals").innerHTML=M.flatMap(([k,m])=>GOALS[k].filter(g=>g[0]>m.now).slice(0,2).map(([v,why])=>`<tr><td>${n(v)} on ${SITES.find(q=>q[0]===k)[1]}${why?`<small>${why}</small>`:""}</td><td>${when(m.hi,v,m.at)}</td><td>${when(m.mid,v,m.at)}</td><td>${when(m.lo,v,m.at)}</td></tr>`)).join("");
  // The same projection run on only the counts it would have had back then, next to what really happened
  $("check").innerHTML=[1,7,30].flatMap(b=>M.map(([k,m])=>{const old=project(line(k),m.at-b*DAY);if(!old||m.at-b*DAY-old.at>DAY/4)return"";
    const said=old.mid((m.at-old.at)/DAY),off=(said-m.now)/m.now*100;
    return`<tr><td>${SITES.find(q=>q[0]===k)[1]}<small>From ${b===1?"a day":b+" days"} ago</small></td><td>${near(said)}</td><td>${n(m.now)}</td><td>${Math.abs(off)<.5?"0%":`${Math.round(Math.abs(off))}% ${off<0?"low":"high"}`}</td></tr>`})).join("")||'<tr><td colspan="4">Fills in as days pass.</td></tr>';
});
})();
