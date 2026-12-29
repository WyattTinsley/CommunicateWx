// Our own MJO forecast on mjo.html ("Our AI" tab). scripts/blend/mjo.py writes aimodel/mjo/live.json once a day; this draws the usual
// phase diagram: past 40 days, the plain GEFS average and our corrected version, days 1 to 30.
window.mjoAI=function(){
  const NS="http://www.w3.org/2000/svg",E=(n,a={},t)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;return e};
  const box=h("div",{class:"mjai"}),PL=["over Africa and the Atlantic","over the western Indian Ocean","over the eastern Indian Ocean","over western Indonesia","over eastern Indonesia","over the western Pacific","over the central Pacific","over the Americas"];
  const ph=([a,b])=>1+Math.floor(((Math.atan2(b,a)+Math.PI)/(Math.PI/4))%8),amp=([a,b])=>Math.hypot(a,b),day=(d,i)=>new Date(Date.parse(d+"T12:00Z")+i*864e5),fmt=(d,i)=>day(d,i).toLocaleDateString("en-US",{month:"short",day:"numeric",timeZone:"UTC"});
  const say=v=>amp(v)<1?"weak":`in phase ${ph(v)}, ${PL[ph(v)-1]}`;
  box.append(h("p",{class:"note",text:"Loading our forecast…"}));
  fetch("https://maps.communicatewx.com/aimodel/mjo/live.json?t="+Math.floor(Date.now()/6e5)).then(r=>{if(!r.ok)throw 0;return r.json()}).then(D=>{
    const N=Math.min(30,D.ours.length),W=560,c=W/2,R=Math.max(2.5,Math.min(4,Math.ceil(2*Math.max(...[...D.past,...D.ours.slice(0,N),...D.gefs.slice(0,N)].map(v=>Math.max(Math.abs(v[0]),Math.abs(v[1])))) +.6)/2)),k=(c-26)/R,X=v=>c+v*k,Y=v=>c-v*k,cl=v=>Math.max(-R,Math.min(R,v));
    const svg=E("svg",{viewBox:`0 0 ${W} ${W}`,class:"mjai-svg",role:"img","aria-label":`MJO phase diagram. Now ${say(D.past.at(-1))}. In 10 days our forecast is ${say(D.ours[9])}. In 20 days ${say(D.ours[19])}.`});
    svg.append(E("rect",{x:26,y:26,width:W-52,height:W-52,class:"mj-bg"}));
    for(let i=0;i<4;i++){const a=i*Math.PI/4,q=R/Math.max(Math.abs(Math.cos(a)),Math.abs(Math.sin(a)));svg.append(E("line",{x1:X(q*Math.cos(a)),y1:Y(q*Math.sin(a)),x2:X(-q*Math.cos(a)),y2:Y(-q*Math.sin(a)),class:"mj-g"}))}
    svg.append(E("circle",{cx:c,cy:c,r:k,class:"mj-c"}),E("text",{x:c,y:Y(-1)-10,class:"mj-w"},"weak"));
    for(let i=1;i<=8;i++){const a=-Math.PI+(i-.5)*Math.PI/4;svg.append(E("text",{x:X(R*.87*Math.cos(a)),y:Y(R*.87*Math.sin(a))+7,class:"mj-n"},i))}
    [["Indian Ocean",c,W-6,0],["Western Pacific",c,17,0],["Indonesia",W-17,c,90],["Americas and Africa",17,c,-90]].forEach(([t,x,y,r])=>svg.append(E("text",{x,y,class:"mj-l",transform:r?`rotate(${r} ${x} ${y})`:""},t)));
    const line=(P,cls)=>{const g=P.filter(Boolean);svg.append(E("path",{d:g.map((p,i)=>(i?"L":"M")+X(cl(p[0])).toFixed(1)+","+Y(cl(p[1])).toFixed(1)).join(""),class:cls}))};
    const now=D.past.at(-1);line(D.past,"mj-p");line([now,...D.gefs.slice(0,N)],"mj-e");line([now,...D.ours.slice(0,N)],"mj-o");
    svg.append(E("circle",{cx:X(cl(now[0])),cy:Y(cl(now[1])),r:6,class:"mj-now"}));
    [4,9,14,19,24,29].forEach(i=>{if(i>=N)return;const p=D.ours[i];svg.append(E("circle",{cx:X(cl(p[0])),cy:Y(cl(p[1])),r:4.5,class:"mj-d"}));if(i===9||i===19){const f=X(cl(p[0]))<c;svg.append(E("text",{x:X(cl(p[0]))+(f?-10:10),y:Y(cl(p[1]))+5,class:"mj-t","text-anchor":f?"end":"start"},fmt(D.run,i)))}});
    const old=Date.now()-Date.parse(D.run+"T00:00Z")>2.5*864e5,key=(c,t)=>h("span",{},[h("i",{class:c}),t]);
    box.replaceChildren(h("div",{class:"mjai-two"},[svg,h("div",{class:"mjai-s"},[h("h2",{text:`The MJO is ${say(now)}`}),
      h("p",{text:D.ours.slice(0,20).every(v=>amp(v)<1.1)?`Our forecast keeps it weak through ${fmt(D.run,19)}, so it shouldn't push US weather much either way.`:`Our forecast for ${fmt(D.run,9)}: ${say(D.ours[9])}. For ${fmt(D.run,19)}: ${say(D.ours[19])}.`}),
      h("p",{text:"Read the diagram counterclockwise. The farther a line is from the center, the stronger the MJO. Inside the circle it's too weak to steer much weather."}),
      h("div",{class:"mjai-k"},[key("p","Last 40 days"),key("o","Our AI"),key("e","GEFS average")]),
      h("p",{class:"note",text:D.skill||""}),
      h("p",{class:"note",text:`From the ${fmt(D.run,0)} GEFS run${old?", which is older than usual because new data is late":""}. Experimental, not an official forecast. Data: NOAA.`})])]))
  }).catch(()=>box.replaceChildren(h("p",{class:"note",text:"Our MJO forecast didn't load. Try again in a few minutes, or use the model tabs here."})));
  return box};
