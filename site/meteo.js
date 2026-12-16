/* Meteograms: point forecasts for US airports, drawn in the browser from per-state JSON. */
const NS="http://www.w3.org/2000/svg";
const sv=(t,a={},k=[])=>{const e=document.createElementNS(NS,t);for(const n in a)e.setAttribute(n,a[n]);[].concat(k).forEach(c=>c!=null&&e.append(c));return e};
const CHARTS=[
  ["hilo","Daily High/Low Temp.","°F"],["temp","2 m Temperature & Dew Point","°F"],["precip","6 hr Precipitation (QPF)","in"],
  ["wind","10 m Wind & Gusts","mph"],["pres","Mean Sea Level Pressure","hPa"],["cloud","Total Cloud Cover","%"],["cape","CAPE & Precipitable Water","J/kg · mm"]];
const DAYS=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
function meteo(){
  const MM=(M.models||[]).filter(m=>m.meteo&&m.meteo.length),hp0=decodeURIComponent(location.hash.slice(1)).split("/");
  const MD=MM.find(m=>m.id===hp0[0])||MM[0];
  if(!MD){app.append(h("h1",{text:"Meteograms"}),h("p",{class:"note",text:"No airport data in the latest build yet."}));return}
  const idx=MD.meteo,all=idx.flatMap(s=>s.airports.map(a=>({...a,st:s.st})));
  const hp=decodeURIComponent(location.hash.slice(1)).split("/");
  let saved="";try{saved=localStorage.getItem("meteoAirport")||""}catch(e){}
  const S={m:MD,ap:[hp[1],saved,"KLFI"].find(x=>x&&all.some(a=>a.id===x)),ch:CHARTS.some(c=>c[0]===hp[2])?hp[2]:"hilo",q:"",open:{},data:{},d:null};
  const find=id=>all.find(a=>a.id===id);S.open[find(S.ap).st]=true;
  const left=h("aside",{class:"side prod"}),right=h("aside",{class:"side reg"}),stage=h("div",{class:"stage mstage"}),tip=h("div",{class:"mtip"});
  async function load(st){const k=S.m.id+st;if(!S.data[k])S.data[k]=fetch(`data/meteo/${S.m.id}/${st}.json?t=${encodeURIComponent(T)}`).then(r=>r.json());return S.data[k]}
  const fmtDay=(ms,tz)=>{const p=new Intl.DateTimeFormat("en-US",{timeZone:tz,weekday:"short",day:"numeric",month:"short"}).formatToParts(new Date(ms));const g=t=>p.find(x=>x.type===t).value;return[g("day")+" "+g("month"),g("weekday")]};
  const loc=(ms,tz,o)=>new Intl.DateTimeFormat("en-US",{timeZone:tz,...o}).formatToParts(new Date(ms)).reduce((a,x)=>(a[x.type]=x.value,a),{});
  function compass(b){return["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"][Math.round(b/22.5)%16]}
  async function draw(){
    const a=find(S.ap),D=await load(a.st),ap=D.airports[S.ap],hrs=D.hours,run=Date.parse(D.run+"Z"),tz=ap.tz,V=ap.v,ch=CHARTS.find(c=>c[0]===S.ch);
    const t0=run,ms=f=>run+f*3600e3,W=1000,Ht=520,L=62,R=20,Tp=14,B=54,pw=W-L-R,ph=Ht-Tp-B,fmax=Math.max(...hrs);
    const lim=S.ch==="hilo"||S.ch==="precip"?240:fmax;
    const X=f=>L+f/lim*pw;
    const svg=sv("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"mchart",role:"img","aria-label":ch[1]});
    const nice=(lo,hi,n=7)=>{const span=hi-lo||1,st0=span/n,mag=Math.pow(10,Math.floor(Math.log10(st0))),st=[1,2,2.5,5,10].map(m=>m*mag).find(s=>s>=st0);return{lo:Math.floor(lo/st)*st,hi:Math.ceil(hi/st)*st,st}};
    const vals=k=>V[k].map(x=>x);
    let sc;const ser=[];
    // build series per chart
    const pts=(k,f=true)=>hrs.map((hh,i)=>({f:hh,v:V[k][i]})).filter(p=>p.v!=null&&p.f<=lim);
    if(S.ch==="hilo"){
      const days={};
      const hasMx=V.tmax&&V.tmax.some(x=>x!=null),TX=hasMx?V.tmax:V.t2m,TN=hasMx?V.tmin:V.t2m;
      hrs.forEach((f,i)=>{if((hasMx&&f===0)||f>240||TX[i]==null||TN[i]==null)return;const key=new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(ms(f)-3*3600e3));(days[key]=days[key]||[]).push({f,hi:TX[i],lo:TN[i]})});
      const rows=Object.entries(days).filter(([k,w])=>w.length>=3).map(([k,w])=>({k,w,hi:Math.max(...w.map(x=>x.hi)),lo:Math.min(...w.map(x=>x.lo)),ms:ms(w[0].f)-3*3600e3}));
      const all2=rows.flatMap(r=>[r.hi,r.lo]);sc=nice(Math.min(0,...all2),Math.max(...all2)+4,7);
      const Y=v=>Tp+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph,bw=pw/Math.max(rows.length,1);
      grid(svg,sc,Y,L,W-R);
      rows.forEach((r,i)=>{const x=L+i*bw+bw*.12,w=bw*.76,[d,wd]=fmtDay(r.ms,tz);
        svg.append(sv("rect",{x,y:Y(r.hi),width:w,height:Y(sc.lo)-Y(r.hi),fill:"#ffe27a",stroke:"#111"}),sv("rect",{x,y:Y(r.lo),width:w,height:Y(sc.lo)-Y(r.lo),fill:"#5f90ea",stroke:"#111"}),
          txt(x+w/2,Y(r.hi)-6,Math.round(r.hi),"mid",15),txt(x+w/2,Y(r.lo)+19,Math.round(r.lo),"mid",15,"#111"),txt(x+w/2,Ht-30,d,"mid",12),txt(x+w/2,Ht-14,wd,"mid",12));
        r.x=x+w/2});
      hover(svg,rows.map(r=>({x:r.x,t:`${fmtDay(r.ms,tz).join(" ")}: high ${Math.round(r.hi)}°F, low ${Math.round(r.lo)}°F`})),L,W-R,Tp,Tp+ph);
    }else{
      const defs={temp:[["t2m","#d9382b","Temperature"],["d2m","#1a9a55","Dew point"]],precip:[["apcp","#2a78d6","6 hr precipitation"]],wind:[["wind","#1f4fd8","Wind"],["gust","#e0402a","Gust"]],pres:[["msl","#6a3fc4","MSLP"]],cloud:[["tcc","#6b7b8c","Cloud cover"]],cape:[["cape","#e08a1a","CAPE"],["pwat","#2a78d6","PWAT"]]}[S.ch];
      let cum=null;if(S.ch==="precip"){cum=[];let c=0;hrs.forEach((f,i)=>{if(f>0&&f<=240&&V.apcp[i]!=null)c+=V.apcp[i];cum.push(f<=240?c:null)})}
      const allv=defs.flatMap(([k])=>pts(k).map(p=>p.v)),lo=S.ch==="cloud"?0:S.ch==="precip"||S.ch==="cape"||S.ch==="wind"?0:Math.min(...allv),hi=S.ch==="cloud"?100:Math.max(...allv,S.ch==="precip"?.1:0);
      sc=nice(lo,hi+(hi-lo)*.05,7);if(S.ch==="cape")sc=nice(0,Math.max(...allv,100),7);
      const Y=v=>Tp+ph-(v-sc.lo)/(sc.hi-sc.lo)*ph;grid(svg,sc,Y,L,W-R);
      if(S.ch==="temp"&&sc.lo<32&&sc.hi>32)svg.append(sv("line",{x1:L,x2:W-R,y1:Y(32),y2:Y(32),stroke:"#2a78d6","stroke-dasharray":"5 4"}),txt(L+4,Y(32)-4,"32°F","start",11,"#2a78d6"));
      days(svg,hrs,ms,tz,lim,X,Tp,Tp+ph,Ht,fmtDay,loc);
      defs.forEach(([k,c,nm])=>{const P=pts(k);
        if(S.ch==="precip"){const bw=Math.max(2,pw/lim*6*.8);P.forEach(p=>{if(p.f>0)svg.append(sv("rect",{x:X(p.f)-bw,y:Y(p.v),width:bw,height:Y(0)-Y(p.v),fill:c,opacity:.85}))})}
        else if(S.ch==="wind"&&k==="gust")P.forEach(p=>svg.append(sv("circle",{cx:X(p.f),cy:Y(p.v),r:2.8,fill:c})));
        else if(S.ch==="cloud"){svg.append(sv("path",{d:"M"+X(P[0].f)+","+Y(0)+P.map(p=>" L"+X(p.f)+","+Y(p.v)).join("")+" L"+X(P[P.length-1].f)+","+Y(0)+"Z",fill:c,opacity:.45}))}
        else svg.append(sv("path",{d:P.map((p,i)=>(i?"L":"M")+X(p.f)+","+Y(p.v)).join(" "),fill:"none",stroke:c,"stroke-width":2.4}));
      });
      if(cum){const P=hrs.map((f,i)=>({f,v:cum[i]})).filter(p=>p.v!=null);const m=Math.max(...P.map(p=>p.v),.01),Y2=v=>Tp+ph-v/m*ph;
        svg.append(sv("path",{d:P.map((p,i)=>(i?"L":"M")+X(p.f)+","+Y2(p.v)).join(" "),fill:"none",stroke:"#111","stroke-width":2,"stroke-dasharray":"6 3"}),txt(W-R-4,Tp+14,"Total: "+cum.filter(v=>v!=null).pop().toFixed(2)+" in (dashed)","end",13,"#111"));}
      const lg=defs.map(([k,c,nm],i)=>[sv("rect",{x:L+10+i*150,y:Tp+8,width:14,height:4,fill:c}),txt(L+30+i*150,Tp+14,nm,"start",12)]).flat();svg.append(...lg);
      hover(svg,hrs.filter(f=>f<=lim).map(f=>{const i=hrs.indexOf(f);return{x:X(f),t:(()=>{const p=loc(ms(f),tz,{weekday:"short",month:"numeric",day:"numeric",hour:"numeric",hour12:false});return`${p.weekday} ${p.month}/${p.day} ${p.hour}:00 local (F${f}): `+defs.map(([k,,nm])=>V[k][i]==null?"":nm+" "+V[k][i]).filter(Boolean).join(", ")})()}}),L,W-R,Tp,Tp+ph);
    }
    svg.append(sv("rect",{x:L,y:Tp,width:W-L-R,height:ph,fill:"none",stroke:"#111"}));
    const ig=Date.parse(D.run+"Z"),r=new Date(ig),ut=`${String(r.getUTCHours()).padStart(2,"0")}z ${r.getUTCDate()} ${r.toLocaleString("en-US",{month:"short",timeZone:"UTC"})} ${r.getUTCFullYear()}`;
    const g=gridPt(ap,D);
    stage.replaceChildren(h("div",{class:"mhead"},[h("div",{},[h("b",{text:`${S.m.name} ${S.m.res}`})," Init "+ut+" • ",h("b",{text:`${ch[1]} (${ch[2]})`})]),h("div",{},[h("b",{text:ap.n})," • "+S.ap+` [${Math.abs(ap.lat).toFixed(4)}°${ap.lat>=0?"N":"S"}, ${Math.abs(ap.lon).toFixed(4)}°${ap.lon>=0?"E":"W"}${ap.el!=null?", "+ap.el+"ft elev":""}]`]),h("div",{text:`Grid: [${g.la.toFixed(1)}°N, ${Math.abs(g.lo).toFixed(1)}°${g.lo>=0?"E":"W"}], ${g.d.toFixed(2)}mi to the ${compass(g.b)} (${g.b.toFixed(1)}°) · times shown in ${tz.replace("_"," ")}`})]),h("div",{class:"mwrap"},[svg,tip]),h("p",{class:"note",text:S.ch==="hilo"||S.ch==="precip"?"Daily highs/lows and precipitation use the 6-hour model windows through day 10. Values are the nearest model grid point, not a station observation.":"Values are the nearest model grid point, not a station observation."}));
  }
  function gridPt(ap,D){const la=Math.round(ap.lat/.25)*.25,lo0=Math.round(((ap.lon%360+360)%360)/.25)*.25,lo=lo0>180?lo0-360:lo0,rad=Math.PI/180,dl=(lo-ap.lon)*rad,p1=ap.lat*rad,p2=la*rad;
    const a=Math.sin((p2-p1)/2)**2+Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)**2,d=2*3958.8*Math.asin(Math.sqrt(a)),y=Math.sin(dl)*Math.cos(p2),x=Math.cos(p1)*Math.sin(p2)-Math.sin(p1)*Math.cos(p2)*Math.cos(dl);return{la,lo,d,b:(Math.atan2(y,x)/rad+360)%360}}
  function txt(x,y,s,anchor="start",size=12,fill="currentColor"){const t=sv("text",{x,y,"text-anchor":anchor==="mid"?"middle":anchor,"font-size":size,fill});t.textContent=s;return t}
  function grid(svg,sc,Y,x0,x1){for(let v=sc.lo;v<=sc.hi+1e-9;v+=sc.st){const y=Y(v);svg.append(sv("line",{x1:x0,x2:x1,y1:y,y2:y,stroke:"#8a94a0","stroke-opacity":.45,"stroke-dasharray":"4 4"}),txt(x0-8,y+4,+v.toFixed(2),"end",12))}}
  function days(svg,hrs,ms,tz,lim,X,y0,y1,Ht,fmtDay,loc){let prev=null;for(let f=0;f<=lim;f++){const p=loc(ms(f),tz,{hour:"numeric",hour12:false,day:"numeric"});if(p.hour==="24"||p.hour==="00"){if(f>0)svg.append(sv("line",{x1:X(f),x2:X(f),y1:y0,y2:y1,stroke:"#8a94a0","stroke-opacity":.35}))
        const [d,wd]=fmtDay(ms(f)+3600e3,tz);if(f+12<lim)svg.append(txt(X(Math.min(f+12,lim)),Ht-30,d,"mid",11),txt(X(Math.min(f+12,lim)),Ht-14,wd,"mid",11))}}}
  function hover(svg,pts,x0,x1,y0,y1){const ln=sv("line",{y1:y0,y2:y1,stroke:"#111","stroke-width":1,visibility:"hidden"}),ov=sv("rect",{x:x0,y:y0,width:x1-x0,height:y1-y0,fill:"transparent"});svg.append(ln,ov);
    ov.addEventListener("pointermove",e=>{const r=svg.getBoundingClientRect(),sx=(e.clientX-r.left)/r.width*1000;let b=pts[0];pts.forEach(p=>{if(Math.abs(p.x-sx)<Math.abs(b.x-sx))b=p});ln.setAttribute("x1",b.x);ln.setAttribute("x2",b.x);ln.setAttribute("visibility","visible");tip.textContent=b.t;tip.style.display="block"});
    ov.addEventListener("pointerleave",()=>{ln.setAttribute("visibility","hidden");tip.style.display="none"})}
  function sides(){
    left.replaceChildren(h("h3",{text:"Parameter Selection"}),h("h4",{text:S.m.name+" · Global"}),...CHARTS.map(c=>h("button",{class:"pi",text:c[1],"aria-current":c[0]===S.ch?"true":false,onclick(){S.ch=c[0];go()}})));
    const q=h("input",{type:"search",placeholder:"Find an airport or state",value:S.q,"aria-label":"Find an airport",oninput(){S.q=q.value;list()}}),box=h("div",{class:"rlist"});
    function list(){const qq=S.q.trim().toLowerCase();box.replaceChildren(...idx.map(s=>{
        const aps=s.airports.filter(a=>!qq||s.name.toLowerCase().includes(qq)||a.n.toLowerCase().includes(qq)||a.id.toLowerCase().includes(qq));if(!aps.length)return null;const op=qq?true:!!S.open[s.st];
        return h("div",{class:"grp"},[h("button",{class:"gh",text:(op?"▾ ":"▸ ")+s.name,onclick(){S.open[s.st]=!op;list()}}),...(op?aps.map(a=>h("button",{class:"pi",text:a.n,title:a.id,"aria-current":a.id===S.ap?"true":false,onclick(){S.ap=a.id;S.open[s.st]=true;try{localStorage.setItem("meteoAirport",a.id)}catch(e){}go()}})):[])])}))}
    right.replaceChildren(h("h3",{text:"Airport Selection"}),q);list();right.append(box);
  }
  function go(){history.replaceState(null,"","#"+[S.m.id,S.ap,S.ch].join("/"));sides();draw();
    setTimeout(()=>{const c=right.querySelector('[aria-current="true"]');c&&c.scrollIntoView({block:"nearest"})},0)}
  const MT=modelTabs(MM,()=>S.m,m=>{if(m===S.m)return;S.m=m;MT.render();go()},["HRRR","RRFS"].filter(n=>!MM.some(x=>x.name.includes(n))));
  app.append(h("h1",{text:"Meteograms"}),MT.el,h("div",{class:"vwrap"},[left,stage,right]));
  go();
  window.onhashchange=()=>{const q=decodeURIComponent(location.hash.slice(1)).split("/");const m=MM.find(x=>x.id===q[0])||S.m,ap=find(q[1])?q[1]:S.ap,ch=CHARTS.some(c=>c[0]===q[2])?q[2]:S.ch;if(m!==S.m||ap!==S.ap||ch!==S.ch){S.m=m;S.ap=ap;S.ch=ch;S.open[find(ap).st]=true;MT.render();go()}};
}
