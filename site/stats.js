// communicatewx.com/stats.html: the social accounts' public numbers. server/social.py writes them; social-lib.js loads them every minute.
{
const{DAY,$,esc,n,short,day,clock,full,hr,SITES,chosen,lines,bars,hist,gained,count,per,start}=SOCIAL;
const LINKS={fb:["https://www.facebook.com/CommunicateWeather","https://www.facebook.com/professional_dashboard/"],yt:["https://www.youtube.com/@CommunicateWeather","https://studio.youtube.com/"],tt:["https://www.tiktok.com/@communicatewx","https://www.tiktok.com/tiktokstudio/analytics"]};
const ago=s=>s<5400?`${Math.round(s/60)} min ago`:s<129600?`${Math.round(s/3600)} h ago`:`${Math.round(s/DAY)} days ago`;

start(D=>{
  const S=D.sites,sum=f=>SITES.reduce((t,[k])=>S[k]&&S[k][f]!=null?t+S[k][f]:t,0),known=D.vids.filter(v=>v.d!=null);
  $("all").textContent=n(sum("f"));$("views").textContent=short(sum("v"));$("day").textContent=known.length?short(known.reduce((t,v)=>t+v.d,0)):"–";
  const show=$("metric").value,days=+$("time").value,from=D.at-days*DAY,jobs=[];
  $("time").disabled=show==="pv";
  $("sites").innerHTML=chosen("site").map(([k,name,who])=>{
    const s=S[k];let big="–",lab="",none="",draw=null;
    if(!s)none="Not read yet.";else{
      const F=hist(k),V=hist(k,2),newest=k==="yt"?"all videos":"newest 10 videos";
      const cut=a=>{const b=a.filter(p=>p[0]>=from);return b.length&&a[0][0]<from?[[from,count(a,from)],...b]:b};
      const gain=a=>{const t=Math.max(from,a[0][0]);return[a[a.length-1][1]-count(a,t),D.at-t<days*DAY*.95?`since ${day(t)}`:days===1?"in 24 hours":`in ${days} days`]};
      const signed=x=>`${x<0?"−":"+"}${n(Math.abs(x))}`;
      // One bar an hour for 24 hours, one a day for longer, or one an hour until there are two days of counts
      const steps=(a,w)=>{const hours=days===1||a[a.length-1][0]-a[0][0]<2*DAY,step=hours?3600:DAY,b=per(a,from,step),every=Math.ceil(b.length/4);
        return b.map((q,i)=>[`<b>${n(q[1])}</b> ${w}<br>${hours?`${day(q[0])}, ${clock(q[0])} to ${clock(q[0]+step)}`:day(q[0]+step/2)}`,q[1],i%every===every>>1?hours?hr(new Date((q[0]+1800)*1e3).getHours()):day(q[0]+step/2):""])};
      if(show==="f"){const[g,w]=gain(F);big=n(s.f);lab=`${who}, <span class="${g>0?"up":""}">${signed(g)}</span> ${w}`;draw=b=>lines(b,k,cut(F),who)}
      if(show==="nf"){const[g,w]=gain(F);big=signed(g);lab=`new ${who} ${w}`;draw=b=>bars(b,k,steps(F,`new ${who}`),150,`${name}: ${signed(g)} ${who} ${w}`)}
      if(show==="v"){big=short(s.v);lab=`views, ${newest}`;draw=b=>lines(b,k,cut(V),"views")}
      if(show==="nv"&&V.length){const[g,w]=gain(gained(k));big="+"+short(g);lab=`new views ${w}, ${newest}`;
        if(k==="yt"&&days===1)none="YouTube only updates its channel total about twice a day, so there's no hourly chart.";else draw=b=>bars(b,k,steps(gained(k),"new views"),150,`${name}: ${short(g)} new views ${w}`)}
      if(show==="pv"){const a=D.vids.filter(v=>v.s===k&&!v.u.includes("watch?v=")).slice(0,10),r=[...a].reverse();lab=`views per video, newest ${a.length}${k==="yt"?" Shorts":""}`;
        if(a.length){big=short(a.reduce((t,v)=>t+v.v,0)/a.length);draw=b=>bars(b,k,r.map((v,i)=>[`<b>${n(v.v)}</b> views, ${day(v.at)}<br>${esc(v.t.length>34?v.t.slice(0,34)+"…":v.t)}`,v.v,i===0?"Oldest":i===r.length-1?"Newest":""]),150,`${name}: views of the newest ${a.length} videos`)}}
      if(show==="l"){lab="likes";if(s.l==null)none=`${name} doesn't show total likes on its public page.`;else{const a=hist(k,3);big=n(s.l);draw=b=>lines(b,k,cut(a),"likes")}}
    }
    if(draw)jobs.push([k,draw]);
    const late=s&&D.at-s.at>600;
    return`<article class="card site"><h2><i class="dot" style="background:var(--${k})"></i>${name}</h2><b class="big">${big}</b><span class="lab">${lab}</span>${draw?`<div class="plot" data-k="${k}"></div>`:`<div class="none">${none}</div>`}
<div class="foot"><span class="${late?"old":""}">${s?late?`Last read ${ago(D.at-s.at)}`:`Read ${clock(s.at)}`:""}</span><span><a href="${LINKS[k][0]}" target="_blank" rel="noopener">Profile</a> · <a href="${LINKS[k][1]}" target="_blank" rel="noopener">Full analytics</a></span></div></article>`}).join("");
  for(const[k,d]of jobs)d(document.querySelector(`.plot[data-k="${k}"]`));
  const sort=$("sort").value,only=$("site").value;
  $("vids").innerHTML=D.vids.filter(v=>!only||v.s===only).sort((p,q)=>(q[sort]??-1)-(p[sort]??-1)).map(v=>`<tr><td><a href="${esc(v.u)}" target="_blank" rel="noopener">${esc(v.t||"Untitled video")}</a><small><i class="dot" style="background:var(--${v.s})"></i>${SITES.find(q=>q[0]===v.s)[1]}, ${full(v.at)}</small></td><td>${n(v.v)}</td><td class="${v.d>0?"up":""}">${v.d==null?"–":(v.d>0?"+":"")+n(v.d)}</td></tr>`).join("")||'<tr><td colspan="3">No videos read yet.</td></tr>';
});
}
