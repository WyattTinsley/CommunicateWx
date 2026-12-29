// communicatewx.com/plan.html: when to post on each site. The times are picked by hand (PLAN); the charts next to them come from the newest counts.
{
const{DAY,$,n,short,day,east,hourET,hr,chosen,bars,hist,gained,per,start}=SOCIAL;
// [main hour, second hour], Sunday to Saturday, Eastern time
const PLAN={fb:Array(7).fill([21,13]),yt:[[19,8],[20,15],[20,15],[19,15],[19,15],[16,19],[19,8]],tt:Array(7).fill([22,13])};
const WHY={fb:["Post at 9 PM, second video at 1 PM","Buffer's study says 9 AM on weekdays. Compare that with your own morning videos below.","Best so far: one big storm, city by city"],
  yt:["Post at 7 or 8 PM, Fridays at 4 PM","Buffer's study of 1.8 million videos puts Shorts at 7 to 9 PM most days, and Friday at 4 PM first.","Best so far: \"which city or state gets it\" Shorts"],
  tt:["Post at 10 PM, second video at 1 PM","Buffer's study of 7 million posts has 10 PM on its list for Tuesday to Friday, and 1 PM for Sunday, Monday and Thursday.","Best so far: city by city in one region. Post from your phone."]};
const DAYS=["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"],PARTS=[["Morning, 5 to 11 AM",5,11],["Afternoon, 11 AM to 5 PM",11,17],["Evening, 5 to 9 PM",17,21],["Night, 9 PM to 5 AM",21,29]];
const COUNTED=1798403100;                                // Dec 27 2026, 3:25 PM ET: counts every 10 minutes since then

function byHour(k,now){                                  // the average gain in each hour of the day, over the last 14 days
  const from=Math.max(COUNTED,now-14*DAY),a=(k==="yt"?hist(k):gained(k)).filter(p=>p[0]>=from),sum=Array(24).fill(0),c=Array(24).fill(0);
  if(a.length>2)for(const[t,v]of per(a,from,3600)){const h=hourET(t+1800);sum[h]+=v;c[h]++}
  return{from,days:(now-from)/DAY,H:sum.map((v,i)=>c[i]?v/c[i]:0)};
}
function busiest(H){let b=0,m=-1;for(let h=0;h<24;h++){const s=H[h]+H[(h+1)%24]+H[(h+2)%24];if(s>m){m=s;b=h}}return b}      // first of the best 3 hours in a row

start(D=>{
  const now=Date.now()/1e3,many=+$("many").value,S=chosen("site"),today=DAYS.indexOf(east(now,{weekday:"long"})),mins=hourET(now)*60+ +east(now,{minute:"numeric"});
  const head=(k,name)=>`<h2><i class="dot" style="background:var(--${k})"></i>${name}</h2>`;
  $("next").innerHTML=S.map(([k,name])=>{
    for(let d=0;d<8;d++)for(const h of PLAN[k][(today+d)%7].slice(0,many).sort((a,b)=>a-b)){const m=d*1440+h*60-mins;if(m<=0)continue;
      return`<article class="card site next">${head(k,name)}<b class="big">${hr(h)}</b><p>${d===0?"Today":d===1?"Tomorrow":DAYS[(today+d)%7]}, in ${m<90?m+" min":Math.round(m/60)+" hours"}. ${PLAN[k][(today+d)%7][0]===h?"Main video":"Second video"}.</p></article>`}}).join("");
  $("whead").innerHTML=`<tr><th scope="col">Day</th>${S.map(s=>`<th scope="col">${s[1]}</th>`).join("")}</tr>`;
  $("week").innerHTML=[1,2,3,4,5,6,0].map(d=>`<tr${d===today?' class="now"':""}><td>${DAYS[d].slice(0,3)}</td>${S.map(([k])=>`<td><b>${hr(PLAN[k][d][0])}</b>${many>1?`<span>${hr(PLAN[k][d][1])}</span>`:""}</td>`).join("")}</tr>`).join("");
  const B={};
  $("why").innerHTML=S.map(([k,name])=>{
    const[when,study,what]=WHY[k],b=B[k]=byHour(k,D.at),v=D.vids.filter(q=>q.s===k&&!q.u.includes("watch?v=")),top=[...v].sort((p,q)=>q.v-p.v)[0],h0=busiest(b.H),lead=(h0-PLAN[k][today][0]+24)%24;
    const time=t=>east(t,{hour:"numeric",minute:"2-digit"}),pts=[`Your busiest hours are ${hr(h0)} to ${hr((h0+3)%24)}.`+(b.days>=3&&lead>5&&lead<22?` That's far from the main time here, so try a video around ${hr((h0+23)%24)}.`:"")];
    if(top)pts.push(`Your biggest recent video (${short(top.v)}) went up at ${time(top.at)} on a ${east(top.at,{weekday:"long"})}.`);
    return`<article class="card site why">${head(k,name)}<b class="do">${when}</b><h3>${k==="yt"?"New subscribers":"New views"} by hour, ${day(b.from)} to ${day(D.at)}</h3><div class="plot" data-k="${k}"></div><ul>${[...pts,study].map(p=>`<li>${p}</li>`).join("")}</ul>
<h3>Your ${v.length} newest ${k==="yt"?"Shorts":"videos"} by time posted</h3><table class="slots"><thead><tr><th scope="col">Posted</th><th scope="col">Videos</th><th scope="col">Typical views</th></tr></thead><tbody>${PARTS.map(([l,a,z])=>{
      const m=v.filter(q=>{const h=hourET(q.at);return h>=a&&h<z||h+24<z}).map(q=>q.v).sort((x,y)=>x-y),i=m.length>>1;return`<tr><td>${l}</td><td>${m.length}</td><td>${m.length?short(m.length%2?m[i]:(m[i-1]+m[i])/2):"–"}</td></tr>`}).join("")}</tbody></table><span class="tag">${what}</span></article>`}).join("");
  for(const box of document.querySelectorAll(".plot")){const k=box.dataset.k,H=B[k].H,marks=new Set(PLAN[k].flatMap(d=>d.slice(0,many)));
    bars(box,k,Array.from({length:24},(_,i)=>{const h=(i+5)%24;return[`<b>${n(H[h])}</b> ${k==="yt"?"new subscribers":"new views"}<br>${hr(h)} to ${hr((h+1)%24)}${marks.has(h)?", post here":""}`,H[h],i%6===1?hr(h):"",marks.has(h)]}),130,"New numbers for each hour of the day")}
});
}
