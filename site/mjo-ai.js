// Our own MJO forecast on mjo.html ("Our AI" tab). scripts/blend/mjo.py writes aimodel/mjo/live.json once a day. Three looks as tabs
// (Wyatt's pick, Dec 29 2026): every ensemble member as a line, one day at a time, and the share of members in each phase by day.
window.mjoAI=function(){
  const NS="http://www.w3.org/2000/svg",E=(n,a={},t)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;return e};
  const box=h("div",{class:"mjai"}),PL=["over Africa and the Atlantic","over the western Indian Ocean","over the eastern Indian Ocean","over western Indonesia","over eastern Indonesia","over the western Pacific","over the central Pacific","over the Americas"];
  const PS=["Africa, Atlantic","W. Indian Ocean","E. Indian Ocean","W. Indonesia","E. Indonesia","W. Pacific","Central Pacific","Americas"];
  const ph=([a,b])=>1+Math.floor(((Math.atan2(b,a)+Math.PI)/(Math.PI/4))%8),amp=([a,b])=>Math.hypot(a,b),fmt=(d,i)=>new Date(Date.parse(d+"T12:00Z")+i*864e5).toLocaleDateString("en-US",{month:"short",day:"numeric",timeZone:"UTC"});
  const say=v=>amp(v)<1?"weak":`in phase ${ph(v)}, ${PL[ph(v)-1]}`,brief=v=>amp(v)<1?"weak":"phase "+ph(v),DOTS=[4,9,14,19,24,29];
  box.append(h("p",{class:"note",text:"Loading our forecast…"}));
  fetch("https://maps.communicatewx.com/aimodel/mjo/live.json?t="+Math.floor(Date.now()/6e5)).then(r=>{if(!r.ok)throw 0;return r.json()}).then(D=>{
    const N=Math.min(30,D.ours.length),plain=D.plain||D.gefs||[],src=D.source||"GEFS",MB=D.members||[],MD=MB.length?Math.min(...MB.map(m=>m.length)):0,now=D.past.at(-1),W=560,c=W/2;
    const all=[...D.past,...D.ours.slice(0,N),...plain.slice(0,N),...(D.fixed||[])],R=Math.max(2.5,Math.min(4,Math.ceil(2*Math.max(MD?2.4:0,...all.map(v=>Math.max(Math.abs(v[0]),Math.abs(v[1]))+.3)))/2)),k=(c-26)/R,X=v=>c+v*k,Y=v=>c-v*k;
    const on={o:1,f:1,e:1,m:1},KEY=[["o","Our AI"],...(D.fixed?[["f",`${src}, bias corrected`]]:[]),["e",`${src} average`],...(MD?[["m",`${MB.length} members`]]:[]),["p","Last 40 days"]];on.p=1;let tab=0,day=Math.min(9,MD-1);
    const path=(P,cls)=>E("path",{d:P.filter(Boolean).map((p,i)=>(i?"L":"M")+X(p[0]).toFixed(1)+","+Y(p[1]).toFixed(1)).join(""),class:cls});
    const count=d=>{const o=Array(9).fill(0);for(const m of MB)o[amp(m[d])<1?0:ph(m[d])]++;return o},pct=n=>Math.round(n/MB.length*100);
    // an empty diagram: [svg, layer for the lines]
    function frame(label){
      const svg=E("svg",{viewBox:`0 0 ${W} ${W}`,class:"mjai-svg",role:"img","aria-label":label}),cid="mjq"+Math.random().toString(36).slice(2,7),cp=E("clipPath",{id:cid}),G=E("g",{"clip-path":`url(#${cid})`});
      cp.append(E("rect",{x:26,y:26,width:W-52,height:W-52}));svg.append(cp,E("rect",{x:26,y:26,width:W-52,height:W-52,class:"mj-bg"}));
      for(let i=0;i<4;i++){const a=i*Math.PI/4,q=R/Math.max(Math.abs(Math.cos(a)),Math.abs(Math.sin(a)));svg.append(E("line",{x1:X(q*Math.cos(a)),y1:Y(q*Math.sin(a)),x2:X(-q*Math.cos(a)),y2:Y(-q*Math.sin(a)),class:"mj-g"}))}
      svg.append(E("circle",{cx:c,cy:c,r:k,class:"mj-c"}));
      for(let i=1;i<=8;i++){const a=-Math.PI+(i-.5)*Math.PI/4;svg.append(E("text",{x:X(R*.87*Math.cos(a)),y:Y(R*.87*Math.sin(a))+7,class:"mj-n"},i))}
      [["Indian Ocean",c,W-6,0],["Western Pacific",c,17,0],["Indonesia",W-17,c,90],["Americas and Africa",17,c,-90]].forEach(([t,x,y,r])=>svg.append(E("text",{x,y,class:"mj-l",transform:r?`rotate(${r} ${x} ${y})`:""},t)));
      svg.append(G);return[svg,G]}
    // dates next to dots, moved to a free spot when dots sit close together. P: [x, y, text, class]
    function dates(svg,G,P,used){
      const hit=b=>used.some(u=>b[0]<u[0]+u[2]&&b[0]+b[2]>u[0]&&b[1]<u[1]+u[3]&&b[1]+b[3]>u[1]);used.push(...P.map(([x,y])=>[x-6,y-6,12,12]));
      for(const[x,y,t,cl]of P){G.append(E("circle",{cx:x,cy:y,r:4.5,class:cl||"mj-d"}));if(!t)continue;const w=t.length*7.3,f=x<c?-1:1;let best=null;for(const r of[12,30,50,72,96]){for(const[dx,dy]of[[f,0],[f,-.7],[f,.7],[-f,0],[-f,-.7],[-f,.7],[f*.2,-1],[f*.2,1]]){const tx=x+dx*r,ty=y+dy*r,b=[dx*f>0?(f>0?tx:tx-w):(f>0?tx-w:tx),ty-9,w,18];if(b[0]<30||b[0]+w>W-30||b[1]<30||b[1]>W-50||hit(b))continue;best=b;break}if(best)break}
        if(!best)continue;used.push(best);const ex=Math.max(best[0],Math.min(best[0]+w,x)),ey=best[1]+9;if(Math.hypot(ex-x,ey-y)>16)svg.append(E("line",{x1:x,y1:y,x2:ex,y2:ey,class:"mj-k"}));svg.append(E("text",{x:best[0]+w/2,y:ey+5,class:"mj-t","text-anchor":"middle"},t))}}
    // the forecast; upto: draw the lines only to this day
    function chart(upto=N-1,big){
      const[svg,G]=frame(`MJO phase diagram. Now ${say(now)}. In 10 days our forecast is ${say(D.ours[9])}. In 20 days ${say(D.ours[19])}.`),cut=P=>[now,...P.slice(0,upto+1)];
      if(on.p)G.append(path(D.past,"mj-p"));if(MD&&on.m&&tab<2)for(const m of MB)G.append(path(cut(m),"mj-m"+(big?" far":"")));
      if(big&&on.m)for(const m of MB)G.append(E("circle",{cx:X(m[upto][0]),cy:Y(m[upto][1]),r:5,class:"mj-md"}));
      if(on.e)G.append(path(cut(plain.slice(0,N)),"mj-e"));if(D.fixed&&on.f)G.append(path(cut(D.fixed),"mj-f"));if(on.o)G.append(path(cut(D.ours.slice(0,N)),"mj-o"));
      if(big)for(const[q,P,cls]of[["e",plain,"mj-e"],["f",D.fixed||[],"mj-f"],["o",D.ours,"mj-o"]])if(on[q]&&P[upto])G.append(E("circle",{cx:X(P[upto][0]),cy:Y(P[upto][1]),r:8.5,class:cls+" end"}));
      G.append(E("circle",{cx:X(now[0]),cy:Y(now[1]),r:6,class:"mj-now"}));
      svg.append(E("text",{x:c,y:Y(-1)-8,class:"mj-w"},"weak"));
      if(on.o&&!big)dates(svg,G,DOTS.filter(i=>i<N).map(i=>[X(D.ours[i][0]),Y(D.ours[i][1]),`${fmt(D.run,i)}, day ${i+1}`]),[[X(now[0])-8,Y(now[1])-8,16,16]]);
      return svg}
    const keys=L=>h("div",{class:"mjai-k"},L.map(([i,t])=>{const b=h("button",{type:"button",class:"mj-key","aria-pressed":String(!!on[i])},[h("i",{class:i}),t]);b.onclick=()=>{on[i]=!on[i];draw();box.querySelector(`.mj-key i.${i}`)?.parentElement.focus()};return b}));
    const old=Date.now()-Date.parse(D.run+"T00:00Z")>2.5*864e5,foot=()=>[h("p",{class:"note",text:D.skill||""}),h("p",{class:"note",text:`From the ${fmt(D.run,0)} ${src} run${old?", which is older than usual because new data is late":""}. ${D.fixed?`Bias corrected means the ${src}'s usual error has been taken out. `:""}Experimental, not an official forecast. ${D.credit||"Data: NOAA."}`})];
    const when=()=>h("div",{class:"mj-when"},DOTS.filter(i=>i<N).map(i=>h("span",{},[h("b",{text:fmt(D.run,i)}),`day ${i+1}, ${brief(D.ours[i])}`])));
    const words=D.ours.slice(0,20).every(v=>amp(v)<1.1)?`Our forecast keeps it weak through ${fmt(D.run,19)}, so it shouldn't push US weather much either way.`:`Our forecast for ${fmt(D.run,9)}: ${say(D.ours[9])}. For ${fmt(D.run,19)}: ${say(D.ours[19])}.`;
    const V=[()=>[chart(),h("div",{class:"mjai-s"},[h("h2",{text:`The MJO is ${say(now)}`}),h("p",{text:words+(MD?` On ${fmt(D.run,9)}, ${count(9)[0]} of the ${MB.length} members keep it weak.`:"")}),when(),h("p",{text:"Read the diagram counterclockwise. The farther a line is from the center, the stronger the MJO. Inside the circle it's too weak to steer much weather."}),keys(KEY),...foot()])],
      ()=>{const o=count(day).map((n,i)=>[n,i]).filter(x=>x[0]).sort((a,b)=>b[0]-a[0]),r=h("input",{type:"range",min:"0",max:String(MD-1),value:String(day),"aria-label":"Day","aria-valuetext":fmt(D.run,day)});r.oninput=()=>{day=+r.value;draw();box.querySelector("input[type=range]").focus()};
        return[chart(day,true),h("div",{class:"mjai-s"},[h("h2",{text:`Where the members are on ${fmt(D.run,day)} (day ${day+1})`}),r,h("div",{class:"mj-bars"},o.map(([n,i])=>h("div",{},[h("span",{text:i?`Phase ${i}, ${PS[i-1]}`:"Weak"}),h("span",{class:"tr"},[h("b",{style:`width:${pct(n)}%`,class:i?"":"mj-wk"})]),h("strong",{text:pct(n)+"%"})]))),h("p",{text:`Our AI: ${brief(D.ours[day])}. ${D.fixed?`Bias corrected ${src}: ${brief(D.fixed[day])}. `:""}Plain ${src} average: ${brief(plain[day])}.`}),keys(KEY),...foot()])]},
      ()=>{const A=Array.from({length:MD},(_,d)=>count(d)),cell=(t,cl,st)=>h("span",{class:cl||"",...(st?{style:st}:{}),text:t});
        return[chart(),h("div",{class:"mjai-s"},[h("h2",{text:"Share of members in each phase"}),h("div",{class:"mj-heat",style:`--n:${MD};--m:${Math.floor(MD/2)}`},[cell("Date","l"),...A.map((_,d)=>cell(fmt(D.run,d).split(" ")[1],"h"+(d%2?"":" x"))),...[0,1,2,3,4,5,6,7,8].flatMap(p=>[cell(p?"Phase "+p:"Weak","l"),...A.map((o,d)=>{const s=o[p]/MB.length;return cell(o[p]?String(pct(o[p])):"",(d%2?"":"x")+(s>.7?" hi":""),`--s:${o[p]?Math.round(18+s*82):0}%`)})])]),h("p",{text:`Percent of the ${MB.length} members, ${fmt(D.run,0)} to ${fmt(D.run,MD-1)}. Bright boxes are where most of them agree.`}),when(),keys(KEY.filter(x=>x[0]!=="m")),...foot()])]}];
    // past forecasts next to where the MJO really went (track.json)
    let T=null,at=0;const iso=(d,i)=>new Date(Date.parse(d+"T12:00Z")+i*864e5).toISOString().slice(0,10),far=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
    const old2=()=>{
      if(!T){T={};fetch("https://maps.communicatewx.com/aimodel/mjo/track.json?t="+Math.floor(Date.now()/6e5)).then(r=>{if(!r.ok)throw 0;return r.json()}).then(x=>{x.runs=x.runs.filter(r=>x.real[iso(r.run,4)]);T=x;const f=x.runs.findIndex(r=>!r.test);at=f>=0?x.runs.length-1:Math.max(0,x.runs.findLastIndex(r=>x.real[iso(r.run,19)]));if(tab===3)draw()}).catch(()=>{T={bad:1};if(tab===3)draw()})}
      if(!T.runs?.length)return[h("p",{class:"note",text:T.bad?"The record didn't load. Try again in a few minutes.":T.runs?"The first forecast can be checked after 5 days.":"Loading the record…"})];
      const r=T.runs[at],L=[];for(let i=0;i<r.ours.length&&T.real[iso(r.run,i)];i++)L.push(T.real[iso(r.run,i)]);const from=T.real[iso(r.run,-1)]||L[0],[svg,G]=frame(`Our ${fmt(r.run,0)} MJO forecast and where the MJO went in the ${L.length} days after.`);
      if(on.o)G.append(path([from,...r.ours],"mj-o rest"),path([from,...r.ours.slice(0,L.length)],"mj-o"));if(on.e)G.append(path([from,...r.plain],"mj-e"));G.append(path([from,...L],"mj-r"));
      const Q=DOTS.filter(i=>i<L.length);if(on.o)for(const i of Q)G.append(E("line",{x1:X(r.ours[i][0]),y1:Y(r.ours[i][1]),x2:X(L[i][0]),y2:Y(L[i][1]),class:"mj-gap"}));
      dates(svg,G,[...Q.map(i=>[X(L[i][0]),Y(L[i][1]),fmt(r.run,i),"mj-now"]),...(on.o?Q.map(i=>[X(r.ours[i][0]),Y(r.ours[i][1]),""]):[])],[]);G.append(E("circle",{cx:X(from[0]),cy:Y(from[1]),r:6,class:"mj-now"}));
      const s=h("input",{type:"range",min:"0",max:String(T.runs.length-1),value:String(at),"aria-label":"Forecast from","aria-valuetext":fmt(r.run,0)});s.oninput=()=>{at=+s.value;draw();box.querySelector("input[type=range]").focus()};
      const tab2=(k,t,note)=>T.scores[k]?[h("h3",{text:t}),h("table",{class:"mj-tb"},[h("thead",{},h("tr",{},["","Our AI","Euro average","No change"].map(x=>h("th",{scope:"col",text:x})))),h("tbody",{},T.scores[k].map(v=>{const b=Math.min(...[v.ours,v.euro,v.same].filter(x=>x!=null));return h("tr",{},[h("th",{scope:"row",text:`Day ${v.day}`}),...[v.ours,v.euro,v.same].map(x=>h("td",{class:x===b?"best":"",text:x==null?"none":x.toFixed(2)}))])}))]),h("p",{class:"note",text:note(Math.max(...T.scores[k].map(v=>v.n)))})]:[];
      return[svg,h("div",{class:"mjai-s"},[h("h2",{text:`Our ${fmt(r.run,0)} forecast and what happened`}),s,h("div",{class:"mj-when"},Q.map(i=>h("span",{},[h("b",{text:fmt(r.run,i)}),h("span",{text:`We said ${brief(r.ours[i])}. It was ${brief(L[i])}.`})]))),h("div",{class:"mjai-k"},[["o","Our AI"],["r","What happened"],["e","Euro average"]].map(([i,t])=>{const b=h("button",{type:"button",class:"mj-key","aria-pressed":String(i==="r"||!!on[i])},[h("i",{class:i}),t]);if(i==="r")b.disabled=true;else b.onclick=()=>{on[i]=!on[i];draw()};return b})),
        ...(r.test?[h("p",{class:"note",text:"This one is a test: made afterwards, with only the data that was out that day and with training that ended in September 2026."})]:[]),
        ...tab2("live","Average miss, live forecasts",n=>`${n} forecasts graded so far, each saved the day it was made and never changed.`),...tab2("test","Average miss, test forecasts",n=>`${n} days in November and December 2026, made afterwards. Each one overlaps the next, so this is a small test.`),
        h("p",{class:"note",text:"The miss is the distance on the chart between the forecast and what happened. The circle is 1 from the center to its edge. No change means the MJO stays where it was. The Euro ends at day 15."}),h("p",{class:"note",text:D.credit||""})])]};
    V.push(old2);
    const tabs=MD?h("div",{class:"mj-tabs",role:"tablist"},["Every member","Pick a day","Odds by day","Track record"].map((t,i)=>{const b=h("button",{type:"button",role:"tab",text:t});b.onclick=()=>{tab=i;draw()};return b})):null,card=h("div",{class:"mjai-two"});
    function draw(){card.replaceChildren(...V[tab]());if(tabs)[...tabs.children].forEach((b,i)=>b.setAttribute("aria-selected",String(i===tab)))}
    draw();box.replaceChildren(...(tabs?[tabs]:[]),card)
  }).catch(e=>{console.error("mjo",e);box.replaceChildren(h("p",{class:"note",text:"Our MJO forecast didn't load. Try again in a few minutes, or use the model tabs here."}))});
  return box};
