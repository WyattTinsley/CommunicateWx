// Tropical page: active storms (official forecast, cone, model tracks, intensity), hurricane model maps, Hurricane Hunter
// flights and the National Hurricane Center's outlook. Data: scripts/tracks.py and scripts/recon.py write data/tracks/.
// When no storm is active, a replay (site/replay/) shows the same page with real saved data from a 2026 hurricane.
window.tropicalApp=async function(){
  const NS="http://www.w3.org/2000/svg",s=(n,a={},k=[])=>{const e=document.createElementNS(NS,n);for(const q in a)if(a[q]!=null)e.setAttribute(q,a[q]);[].concat(k).forEach(c=>c!=null&&e.append(c));return e};
  const tx=(x,y,t,a={})=>s("text",{x,y,class:"tr-ax",...a},[document.createTextNode(t)]);
  const dk=()=>{const t=document.documentElement.dataset.theme;return t?t==="dark":matchMedia("(prefers-color-scheme:dark)").matches};
  const mph=k=>k==null?null:Math.round(k*1.15078/5)*5,mph1=k=>Math.round(k*1.15078);          // official winds are rounded to 5 mph
  const CATS=[[137,"Cat 5","#c2007f","5"],[113,"Cat 4","#d62a22","4"],[96,"Cat 3","#ef6320","3"],[83,"Cat 2","#f59b1e","2"],[64,"Cat 1","#eec02f","1"],[34,"Tropical storm","#2a9e3a","TS"],[0,"Under 39 mph","#3b86dd","TD"]];
  const cat=k=>CATS.find(c=>(k||0)>=c[0]);
  const cyc=c=>Date.UTC(+c.slice(0,4),+c.slice(4,6)-1,+c.slice(6,8),+c.slice(8,10));
  const day=(ms,o={})=>new Date(ms).toLocaleString([],{weekday:"short",hour:"numeric",...o}),hm=ms=>new Date(ms).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"});
  const BAS={al:"Atlantic",ep:"East Pacific",cp:"Central Pacific"},basin=id=>BAS[id.slice(0,2)]||"";
  const pill=(t,on,fn,c="")=>h("button",{class:"tr-p "+c,type:"button","aria-pressed":String(!!on),text:t,onclick:fn});
  const J=(u,min=5)=>fetch(u+(min?`?t=${Math.floor(Date.now()/(min*6e4))}`:""),min?{cache:"no-store"}:{}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
  const card=(cls,k)=>h("section",{class:"tr-card "+cls},k),note=t=>h("p",{class:"tr-note",text:t});
  const REPLAY="replay/al092026/";

  const S={tab:"storm",storms:[],id:null,rep:null,ri:0,D:null,R:null,on:null,layer:"tracks",err:false};
  const head=h("div",{class:"tr-head"}),bar=h("div",{class:"tr-rep",hidden:true}),ban=h("div",{class:"tr-ban"}),body=h("div",{class:"tr-body"}),foot=h("p",{class:"tr-foot"});
  app.replaceChildren(head,bar,ban,body,foot);document.body.classList.add("nl-trop");
  body.append(h("p",{class:"note",text:"Checking the tropics…"}));

  const [cur,idx]=await Promise.all([J("data/tropics.json").catch(()=>null),J("data/tracks/index.json").catch(()=>({storms:[]}))]);
  S.err=!cur;S.storms=((cur&&cur.activeStorms)||[]).map(x=>({id:(x.id||"").toLowerCase(),name:x.name,cls:x.classification,kt:+x.intensity||null,files:(idx.storms||[]).some(y=>y.id===(x.id||"").toLowerCase())})).filter(x=>x.id);
  const TABS=[["storm","Storm","Storm"],["maps","Model maps","Model maps"],["hunters","Hurricane Hunters","Hunters"],["outlook","7-day outlook","Outlook"]];
  const hp=decodeURIComponent(location.hash.slice(1)).split("/");
  if(hp[1]==="replay")S.wantRep=true;else S.id=(S.storms.find(x=>x.id===hp[1])||S.storms[0]||{}).id||null;
  S.tab=TABS.some(t=>t[0]===hp[0])?hp[0]:S.storms.length||S.wantRep?"storm":"outlook";
  let maps=[],clean=[];const stopAll=()=>{clean.forEach(f=>f());clean=[];maps.forEach(m=>m.remove());maps=[]};

  async function load(){        // the storm on screen: live files, or the replay's
    S.D=S.R=null;
    if(S.rep){const a=S.rep.adv[S.ri];S.D=await J(REPLAY+String(a.n).padStart(3,"0")+".json",0);if(S.rep.recon)S.R=S.rr||(S.rr=await J(REPLAY+"recon.json",0).catch(()=>null));if(S.R)S.R=upto(S.R,a.t);return}
    const st=S.storms.find(x=>x.id===S.id);if(!st)return;
    const e=(idx.storms||[]).find(x=>x.id===S.id);
    [S.D,S.R]=await Promise.all([J(`data/tracks/${S.id}.json`).catch(()=>null),e&&e.recon?J(`data/tracks/${S.id}-recon.json`).catch(()=>null):null])}
  // the replay only shows what had come in by that advisory
  function upto(R,t){const f=R.flights.filter(x=>x.t0<=t&&x.t1>t-36*60).map(x=>({...x,d:x.d.filter(r=>r[0]<=t),drops:x.drops.filter(d=>d.t<=t)})).filter(x=>x.d.length>19).map(x=>({...x,t1:x.d[x.d.length-1][0],kt:Math.max(...x.d.map(r=>r[4]||0))}));
    return{...R,at:t,flights:f.sort((a,b)=>b.t1-a.t1),fixes:R.fixes.filter(x=>x.t<=t&&x.t>t-72*60)}}
  async function startReplay(tab){try{S.rep=S.rep||await J(REPLAY+"index.json",0)}catch(e){body.replaceChildren(card("",[h("h2",{text:"The replay didn't load"}),note("Check your connection and try again.")]));return}
    if(S.ri==null||!S.started){S.ri=Math.min(2,S.rep.adv.length-1);S.started=1}S.sel=null;if(tab)S.tab=tab;await go()}
  async function endReplay(){S.rep=null;S.sel=null;if(!S.storms.length)S.tab="outlook";await go()}
  let busy=0;
  async function go(){const me=++busy;stopAll();heads();body.classList.add("tr-load");try{await load()}catch(e){}if(me!==busy)return;body.classList.remove("tr-load");draw()}
  function setTab(t){S.tab=t;stopAll();heads();draw()}
  function hash(){history.replaceState(null,"","#"+[S.tab,S.rep?"replay":S.id].filter(Boolean).join("/"))}

  function heads(){const ph=isPhone();
    head.replaceChildren(h("h1",{text:"Tropical"}),h("div",{class:"tr-tabs",role:"tablist","aria-label":"Tropical"},TABS.map(([k,l,sh])=>h("button",{role:"tab",type:"button","aria-selected":String(k===S.tab),text:ph?sh:l,onclick(){setTab(k)}}))),
      !S.rep&&S.storms.length?h("div",{class:"tr-active"},[h("span",{text:"Active storms"}),...S.storms.map(x=>pill(`${x.name} · ${basin(x.id)}`,x.id===S.id,()=>{S.id=x.id;S.sel=null;if(S.tab==="outlook")S.tab="storm";go()}))]):null);
    bar.hidden=!S.rep;if(S.rep){const A=S.rep.adv,mv=d=>{S.ri=Math.max(0,Math.min(A.length-1,S.ri+d));S.sel=null;go()};
      bar.replaceChildren(h("b",{text:"Replay"}),h("span",{text:`Hurricane Isaias, October 2026. Real saved data, not a current storm.`}),
        h("div",{class:"tr-steps"},[h("button",{class:"tr-p",type:"button","aria-label":"Earlier advisory",disabled:!S.ri,text:"‹",onclick(){mv(-1)}}),...A.map((x,i)=>pill(new Date(x.t*6e4).toLocaleString([],{weekday:"short",hour:"numeric"}),i===S.ri,()=>{S.ri=i;S.sel=null;go()})),h("button",{class:"tr-p",type:"button","aria-label":"Later advisory",disabled:S.ri===A.length-1,text:"›",onclick(){mv(1)}})]),
        h("button",{class:"tr-link",type:"button",text:"Close the replay",onclick(){endReplay()}}))}
    hash()}

  // ---- banner
  const advTime=t=>{const m=/^(\d{1,2})(\d\d) ([AP]M \w+) (\w+ \w+ \d+)/.exec(t||"");return m?`${m[1]}${m[2]==="00"?"":":"+m[2]} ${m[3]}, ${m[4].replace(/ 0/," ")}`:t||""};
  function banner(){const D=S.D,st=S.storms.find(x=>x.id===S.id);
    if(S.tab==="outlook"&&!S.rep&&!S.storms.length||!D&&!st){const q=!S.err;ban.className="tr-ban quiet";
      const mo=new Date().getMonth(),off=mo===11||mo<5;
      ban.replaceChildren(h("div",{},[h("h2",{text:q?"No storms near the U.S. right now":"Couldn't check for storms"}),h("p",{text:q?"The National Hurricane Center isn't tracking any storm in the Atlantic or the East and Central Pacific."+(off?" The Atlantic hurricane season starts June 1.":""):"The list of active storms didn't load. Check nhc.noaa.gov, then try again in a minute."})]),
        S.rep?null:h("button",{class:"tr-go",type:"button",text:"Replay a 2026 hurricane",onclick(){startReplay("storm")}}));return}
    const O=D&&D.tracks.OFCL,A=(D&&D.adv)||{},kt=O?O.pts[0][3]:st&&st.kt,c=cat(kt),pk=O?Math.max(...O.pts.map(p=>p[3]||0)):null;
    const nm=A.title||(st?`${{HU:"Hurricane",TS:"Tropical Storm",TD:"Tropical Depression"}[st.cls]||"Storm"} ${st.name}`:D.name);
    const stat=(l,v,u)=>v==null||v===""?null:h("div",{class:"tr-st"},[h("small",{text:l}),h("b",{},[String(v),u?h("i",{text:" "+u}):""])]);
    const mv=/^(\w+) (\d+)$/.exec(A.move||"");ban.className="tr-ban";
    ban.replaceChildren(h("div",{class:"tr-id"},[(()=>{const b=h("span",{class:"tr-cat",text:c[3]});b.style.background=c[2];return b})(),h("div",{},[h("h2",{text:nm}),h("p",{text:[kt>=64?"Category "+c[3]:null,A.num?"NHC advisory "+A.num.replace(/^0+/,""):null,advTime(A.time)].filter(Boolean).join(" · ")})])]),
      stat("Top winds",A.mph||mph(kt),"mph"),stat("Pressure",A.mb,"mb"),stat("Moving",mv?`${mv[1]} ${mv[2]}`:A.move,mv?"mph":""),stat("Forecast peak",pk?mph(pk):null,"mph"),
      A.warn&&A.warn.length?h("div",{class:"tr-warn"},A.warn.map(([k,ar])=>h("p",{},[h("b",{class:/Storm Surge/.test(k)?"su":/Hurricane Warning/.test(k)?"hw":/Warning/.test(k)?"tw":"wa",text:k}),": "+ar.join("; ")]))):D&&D.adv?h("div",{class:"tr-warn"},[h("p",{text:"No coastal watches or warnings in the latest advisory."})]):null)}

  // ---- maps
  const E_="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/";
  function mkMap(el,opt={}){const m=L.map(el,{zoomSnap:.25,zoomControl:!isPhone(),worldCopyJump:true,scrollWheelZoom:!isPhone(),...opt}),G=dk()?"Dark":"Light";
    m.createPane("lab").style.zIndex=450;m.getPane("lab").style.pointerEvents="none";
    m.attributionControl&&m.attributionControl.setPrefix(false);
    const T=L.tileLayer(dk()?E_+"World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}":"https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}",{maxZoom:12,maxNativeZoom:dk()?12:10,attribution:'Map © <a href="https://www.esri.com/">Esri</a>, Garmin, GEBCO, NOAA'}).addTo(m);
    T.on("tileload",e=>{const w=parseFloat(e.tile.style.width);if(w)e.tile.style.width=e.tile.style.height=w+.6+"px"});          // hides the hairline between tiles at in-between zooms
    L.tileLayer(E_+`World_${G}_Gray_Reference/MapServer/tile/{z}/{y}/{x}`,{maxZoom:12,pane:"lab"}).addTo(m);maps.push(m);return m}
  const wrapTo=(lon,ref)=>{while(lon-ref>180)lon-=360;while(lon-ref<-180)lon+=360;return lon};
  const legend=()=>h("div",{class:"tr-leg"},[...CATS].reverse().map(c=>{const d=h("i",{});d.style.background=c[2];return h("span",{},[d,c[1]])}));
  const KINDS=[["official","Official"],["hurricane","Hurricane models"],["global","Global models"],["ai","AI models"],["ens","Ensembles"],["consensus","Consensus blends"],["statistical","Intensity only"]];
  const DEF=["OFCL","HFSA","HFSB","EC","AVNO","AIFS","GDMN","ECENS"];
  const items=()=>{const D=S.D,o=D.models.map(([id,n,c,k])=>({id,n,c:id==="OFCL"&&dk()?"#ffffff":c,k:k==="ensemble"?"ens":k,T:D.tracks[id]}));D.ensm.forEach(([id,n,c])=>o.push({id,n,c,k:"ens",E:D.ens[id]}));return o};
  const has=x=>!!(x.T||x.E),peak=x=>x.T?Math.max(0,...x.T.pts.map(p=>p[3]||0)):0;

  function flightLine(m,R,w=4){for(const f of R.flights){let run=[],c0=null;const put=()=>{if(run.length>1)L.polyline(run,{color:c0,weight:w,opacity:.95,interactive:false}).addTo(m)};
      f.d.filter((r,i)=>i%2===0).forEach(r=>{const c=cat(r[4])[2],p=[r[1],r[2]];if(c!==c0){if(run.length)run.push(p);put();run=[p];c0=c}else run.push(p)});put()}
    R.fixes.slice(-8).forEach(x=>L.circleMarker([x.lat,x.lon],{radius:5,color:"#0a1b30",weight:2.5,fillColor:"#fff",fillOpacity:1}).bindTooltip(`${x.mb?x.mb+" mb, ":""}${day(x.t*6e4,{minute:"2-digit"})}`).addTo(m))}

  function stormTab(){const D=S.D;
    if(!D){const st=S.storms.find(x=>x.id===S.id);
      return[card("tr-empty",st?[h("h2",{text:"Forecast lines are on the way"}),note(`Model tracks for ${st.name} show up here a few minutes after the National Hurricane Center's first advisory. The official forecast is at nhc.noaa.gov.`)]:[h("h2",{text:"No active storm"}),note("When a storm forms, this tab shows its cone, every hurricane model's track and how strong it may get. Until then you can try it with a real hurricane from October 2026."),h("button",{class:"tr-go",type:"button",text:"Open the replay",onclick(){startReplay("storm")}})])]}
    const I=items(),on=S.on||(S.on=new Set(DEF));const mel=h("div",{class:"tr-map",role:"img","aria-label":"Map of the storm's forecast tracks"}),lyr=h("div",{class:"tr-seg"}),list=h("div",{class:"tr-list"}),chart=h("div",{class:"tr-chart"}),sum=h("p",{class:"tr-note"});
    const mapCard=card("tr-mapc",[h("div",{class:"tr-ch"},[h("h2",{text:"Where is it going?"}),lyr]),mel,legend()]);
    const side=card("tr-side",[h("div",{class:"tr-ch"},[h("h2",{text:"Models on the map"}),h("small",{text:"strongest wind"})]),list]);
    const wind=card("",[h("h2",{},["How strong will it get? ",h("small",{text:"top winds in mph"})]),chart,sum]);
    const R=S.R,hun=card("tr-hunt",[h("h2",{text:"Hurricane Hunters"})]);
    let more=!isPhone();
    setTimeout(()=>{rows();
      const O=D.tracks.OFCL,c0=O?O.pts[0]:(Object.values(D.tracks).find(t=>t.pts[0][1]!=null)||{pts:[[0,20,-60]]}).pts[0],ref=c0[2],P=p=>[p[1],wrapTo(p[2],ref)];
      const m=mkMap(mel);["ens","cone","trk","off"].forEach((n,i)=>{m.createPane(n).style.zIndex=410+i*5});const cv=L.canvas({pane:"ens"});let G=L.layerGroup().addTo(m),sat=null;
      const box=()=>{const b=[];if(D.cone)b.push(...D.cone.map(q=>[q[0],wrapTo(q[1],ref)]));["OFCL","HFSA","HFSB","EC"].forEach(k=>D.tracks[k]&&D.tracks[k].pts.filter(p=>p[1]!=null&&p[0]<=(O?O.pts[O.pts.length-1][0]:120)).forEach(p=>b.push(P(p))));return b};
      const b=box();b.length?m.fitBounds(L.latLngBounds(b).pad(.08)):m.setView([c0[1],ref],5);
      const paint=()=>{G.clearLayers();const lay=S.layer,line=lay!=="cone";
        if(sat){sat.remove();sat=null}
        if(lay==="sat"){const w=ref<-112,t=S.rep?new Date(Math.round(S.D.at/10)*6e5).toISOString().slice(0,19)+"Z":"default";
          sat=L.tileLayer(`https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/GOES-${w?"West":"East"}_ABI_GeoColor/default/${t}/GoogleMapsCompatible_Level7/{z}/{y}/{x}.png`,{maxNativeZoom:7,maxZoom:12,attribution:"Satellite: NOAA GOES via NASA GIBS"}).addTo(m)}
        if(D.cone&&on.has("OFCL"))L.polygon(D.cone.map(q=>[q[0],wrapTo(q[1],ref)]),{pane:"cone",color:dk()||lay==="sat"?"#fff":"#0a1b30",weight:1.5,fillColor:"#fff",fillOpacity:dk()||lay==="sat"?.16:.6,interactive:false}).addTo(G);
        if(line)I.forEach(x=>{if(!on.has(x.id)||x.id==="OFCL")return;
          if(x.E)x.E.m.forEach(t=>L.polyline(t.map(P),{renderer:cv,color:x.c,weight:1,opacity:.45,interactive:false}).addTo(G));
          if(x.T){const q=x.T.pts.filter(p=>p[1]!=null);if(q.length<2)return;L.polyline(q.map(P),{pane:"trk",color:x.c,weight:3.2,opacity:.95}).bindTooltip(`${x.n} · ${day(cyc(x.T.cycle))} run`+(peak(x)?` · peak ${mph1(peak(x))} mph`:""),{sticky:true}).addTo(G)}});
        const past=D.best.map(q=>[0,q[1],q[2],q[3],q[4]]).filter(q=>q[1]!=null);
        if(past.length>1){L.polyline(past.map(P),{pane:"trk",color:"#444",weight:2.5,dashArray:"3 5",interactive:false}).addTo(G);past.forEach((q,i)=>L.circleMarker(P(q),{pane:"trk",radius:3.5,color:"#222",weight:1,fillColor:cat(q[3])[2],fillOpacity:1}).bindTooltip(`${day(cyc(D.best[i][0]),{month:"short",day:"numeric"})}: ${mph(q[3])||"?"} mph`).addTo(G))}
        if(O&&on.has("OFCL")){const t0=cyc(O.cycle);L.polyline(O.pts.map(P),{pane:"off",color:dk()||lay==="sat"?"#fff":"#0a1b30",weight:4.5,interactive:false}).addTo(G);
          O.pts.forEach((p,i)=>{const c=cat(p[3]);L.circleMarker(P(p),{pane:"off",radius:i?7:12,color:i?(dk()?"#0a1b30":"#0a1b30"):"#fff",weight:i?2.5:3,fillColor:c[2],fillOpacity:1}).bindTooltip(`${day(t0+p[0]*36e5)}: ${mph(p[3])||"?"} mph, ${c[1].toLowerCase().replace("cat","category")}`,i?{}:{}).addTo(G)});
          const ic=h("b",{text:cat(O.pts[0][3])[3]});L.marker(P(O.pts[0]),{pane:"off",interactive:false,icon:L.divIcon({className:"tr-now",html:ic,iconSize:[24,24],iconAnchor:[12,12]})}).addTo(G)}
        if(lay==="hunt"&&R){const H=L.layerGroup().addTo(G);flightLine({addLayer(l){H.addLayer(l)}},R,3)}};
      const seg=()=>lyr.replaceChildren(...[["tracks","Tracks"],["cone","Cone only"],...(R&&R.flights.length?[["hunt","Hunters"]]:[]),...(/^(al|ep)/.test(D.id)?[["sat","Satellite"]]:[])].map(([k,l])=>pill(l,S.layer===k,()=>{S.layer=k;seg();paint()})));
      if(S.layer==="hunt"&&!(R&&R.flights.length))S.layer="tracks";
      function rows(){list.replaceChildren(...KINDS.flatMap(([k,l])=>{const X=I.filter(x=>x.k===k&&has(x)&&(more||DEF.includes(x.id)));return X.length?[h("h3",{text:l}),...X.map(x=>{const o=on.has(x.id),sw=h("i",{class:"tr-sw"});sw.style.background=o?x.c:"var(--ln)";
            return h("button",{class:"tr-m",type:"button",role:"switch","aria-checked":String(o),onclick(){o?on.delete(x.id):on.add(x.id);rows();paint();wchart()}},[sw,h("span",{text:x.id==="OFCL"?"NHC forecast and cone":x.n}),h("em",{text:!o?"off":x.E?"on":peak(x)?(x.id==="OFCL"?mph(peak(x)):mph1(peak(x)))+" mph":"track only"}),h("i",{class:"tr-tg","aria-hidden":"true"})])})]:[]}),
          more?null:h("button",{class:"tr-p",type:"button",text:`All ${I.filter(has).length} models`,onclick(){more=true;rows()}}),h("h3",{text:"Quick picks"}),h("div",{class:"tr-qp"},[["Hurricane models",x=>x.k==="hurricane"],["AI vs. physics",x=>["EC","AVNO","AIFS","GDMN","HFSA"].includes(x.id)],["Ensembles",x=>x.k==="ens"],["Everything",()=>true],["Start over",x=>DEF.includes(x.id)]].map(([l,f])=>pill(l,false,()=>{S.on=null;on.clear();I.forEach(x=>{if(x.id==="OFCL"||f(x))on.add(x.id)});S.on=on;rows();paint();wchart()}))))}
      const wchart=()=>{const X=I.filter(x=>x.T&&on.has(x.id)&&x.T.pts.some(p=>p[3])).sort((a,b)=>(a.id==="OFCL")-(b.id==="OFCL"));if(!X.length){chart.replaceChildren(note("Turn on a model to see its wind forecast."));sum.textContent="";return}
        windChart(chart,X,O?cyc(O.cycle):null);const hi=X.filter(x=>x.id!=="OFCL").map(x=>mph1(peak(x))).filter(Boolean);
        sum.textContent=(O?(dk()?"White":"Black")+" is the official forecast. ":"")+(hi.length>1?`The models shown peak between ${Math.min(...hi)} and ${Math.max(...hi)} mph.`:"")};
      seg();paint();wchart();
      if(R&&R.flights.length){const hm_=h("div",{class:"tr-mini"});hun.append(hm_);const mm=mkMap(hm_,{zoomControl:false,dragging:false,scrollWheelZoom:false,doubleClickZoom:false,touchZoom:false,keyboard:false,attributionControl:false});
        const fx=R.fixes[R.fixes.length-1],pt=R.flights.flatMap(f=>f.d.filter((_,i)=>i%6===0).map(r=>[r[1],r[2]]));fx?mm.setView([fx.lat,fx.lon],6.5):mm.fitBounds(pt);flightLine(mm,{...R,flights:R.flights.slice(0,4)},3.5);
        const pr=fx&&R.fixes.filter(x=>x.mb&&x.t<fx.t-6*60&&x.t>fx.t-20*60).pop();
        hun.append(h("p",{},fx?[h("b",{text:(fx.mb||"?")+" mb"}),` in the center at ${day(fx.t*6e4,{minute:"2-digit"})}`+(pr&&pr.mb!==fx.mb?`, ${fx.mb<pr.mb?"down":"up"} from ${pr.mb} mb at ${day(pr.t*6e4)}`:"")+"."+(fx.eye?` Eye: ${eye(fx)}.`:"")]:["No center fix yet."]),h("button",{class:"tr-link",type:"button",text:"See the flights",onclick(){setTab("hunters");scrollTo({top:0})}}))}
      else hun.append(note("No Hurricane Hunter flights into this storm in the last day and a half. Planes usually fly when a storm could threaten land."));
    });
    return[h("div",{class:"tr-g"},[mapCard,side]),h("div",{class:"tr-g"},[wind,hun])]}
  const eye=f=>`${(f.eye||"").toLowerCase()}${f.mi?`, about ${f.mi} miles wide`:""}`;

  // ---- charts (plain SVG)
  function windChart(el,X,off0){const W=Math.max(340,Math.min(1100,el.clientWidth||900)),H=isPhone()?260:340,l=38,r=10,t=8,b=26,t0=Math.min(...X.map(x=>cyc(x.T.cycle))),t1=Math.min(t0+132*36e5,Math.max(...X.map(x=>cyc(x.T.cycle)+x.T.pts.filter(p=>p[3]).slice(-1)[0][0]*36e5))),
      top=Math.max(90,Math.ceil((Math.max(...X.map(x=>mph1(peak(x))))+8)/10)*10),x=v=>l+(v-t0)/(t1-t0)*(W-l-r),y=v=>H-b-v/top*(H-t-b);
    const g=s("svg",{viewBox:`0 0 ${W} ${H}`,class:"tr-svg",role:"img","aria-label":"Forecast top winds by model"}),B=[[39,74,"#2a9e3a","Tropical storm"],[74,96,"#eec02f","Cat 1"],[96,111,"#f59b1e","Cat 2"],[111,130,"#ef6320","Cat 3"],[130,157,"#d62a22","Cat 4"],[157,300,"#c2007f","Cat 5"]];
    B.forEach(([a,z,c,n])=>{if(a>=top)return;const e=Math.min(z,top);g.append(s("rect",{x:l,y:y(e),width:W-l-r,height:y(a)-y(e),fill:c,opacity:.15}));if(y(a)-y(e)>11)g.append(tx(W-r-5,y(a)-4,n,{"text-anchor":"end"}))});
    for(let v=0;v<=top;v+=top>120?40:20)g.append(tx(l-6,y(v)+4,String(v),{"text-anchor":"end"}));
    timeAxis(g,x,t0,t1,H-b,t,W);
    X.forEach(q=>{const p=q.T.pts.filter(p=>p[3]).map(p=>[x(cyc(q.T.cycle)+p[0]*36e5),y(mph1(p[3]))]).filter(p=>p[0]<=W-r+1);g.append(s("polyline",{points:p.map(a=>a.map(n=>n.toFixed(1)).join()).join(" "),fill:"none",stroke:q.c,"stroke-width":q.id==="OFCL"?4:2.2,"stroke-linejoin":"round"}));
      if(q.id==="OFCL")p.forEach(a=>g.append(s("circle",{cx:a[0],cy:a[1],r:4.5,fill:dk()?"#0a1b30":"#fff",stroke:q.c,"stroke-width":2.5})))});
    const tip=h("div",{class:"tr-tip",hidden:true}),ln=s("line",{y1:t,y2:H-b,stroke:"var(--mute)","stroke-dasharray":"3 3",visibility:"hidden"});g.append(ln);
    hover(el,g,W,px=>{const tt=t0+(px-l)/(W-l-r)*(t1-t0);if(tt<t0||tt>t1){tip.hidden=true;ln.setAttribute("visibility","hidden");return null}ln.setAttribute("x1",px);ln.setAttribute("x2",px);ln.setAttribute("visibility","visible");
      const v=X.map(q=>{const P=q.T.pts.filter(p=>p[3]),h0=(tt-cyc(q.T.cycle))/36e5,i=P.findIndex(p=>p[0]>=h0);if(i<0||h0<P[0][0])return null;const a=P[Math.max(0,i-1)],c=P[i],w=c[0]===a[0]?0:(h0-a[0])/(c[0]-a[0]);return[q,mph1(a[3]+(c[3]-a[3])*w)]}).filter(Boolean).sort((a,b)=>b[1]-a[1]).slice(0,10);
      return[h("b",{text:day(tt)}),...v.map(([q,n])=>{const d=h("i",{});d.style.background=q.c;return h("span",{},[d,`${q.id==="OFCL"?"NHC":q.n}: ${n} mph`])})]},tip);
    el.replaceChildren(g,tip)}
  function timeAxis(g,x,t0,t1,yb,yt,W){const hrs=(t1-t0)/36e5,st=hrs>60?24:hrs>24?12:hrs>12?3:hrs>4?1:.5,d=new Date(t0);d.setMinutes(0,0,0);let last=-99;
    for(let k=0;k<400;k++){const v=d.getTime()+k*Math.min(st,1)*36e5;if(v>t1)break;const q=new Date(v);if(v<t0||(st>=1?(q.getHours()%Math.min(st,24)||q.getMinutes()):q.getMinutes()%30))continue;const X=x(v);g.append(s("line",{x1:X,x2:X,y1:yt,y2:yb,stroke:"var(--ln)"}));
      const lab=st>=24?q.toLocaleDateString([],{weekday:"short"})+" "+q.getDate():st>=12?day(v):st<1&&q.getMinutes()?hm(v):q.toLocaleTimeString([],{hour:"numeric"}),need=lab.length*6.5+12;if(X-last>need&&X<W-need/3&&X>need/4){g.append(tx(X,yb+17,lab,{"text-anchor":"middle"}));last=X}}}
  function hover(el,g,W,fn,tip){const mv=e=>{const r=g.getBoundingClientRect(),k=fn((e.clientX-r.left)*W/r.width);if(!k)return;tip.replaceChildren(...k);tip.hidden=false;const w=tip.offsetWidth;tip.style.left=Math.max(4,Math.min(r.width-w-4,e.clientX-r.left+(e.clientX-r.left>r.width*.55?-w-14:14)))+"px"};
    g.addEventListener("pointermove",mv);g.addEventListener("pointerdown",mv);g.addEventListener("pointerleave",()=>{tip.hidden=true})}

  // ---- wind barbs: points the way the wind comes from; half barb 5, barb 10, flag 50 (knots)
  function barb(dir,kt,c,L_=26){const g=s("g",{transform:`rotate(${dir})`,stroke:c,fill:c,"stroke-width":1.7,"stroke-linecap":"round"});g.append(s("line",{x1:0,y1:0,x2:0,y2:-L_}));let v=Math.round(kt/5)*5,y=-L_;
    while(v>=50){g.append(s("path",{d:`M0 ${y}L${L_*.42} ${y+1}L0 ${y+5}Z`}));y+=6.5;v-=50}while(v>=10){g.append(s("line",{x1:0,y1:y,x2:L_*.42,y2:y-3}));y+=3.8;v-=10}if(v>=5){if(y===-L_)y+=3.8;g.append(s("line",{x1:0,y1:y,x2:L_*.22,y2:y-1.6}))}return g}
  const barbIcon=(d,k,c,z)=>{const v=s("svg",{width:64,height:64,viewBox:"-32 -32 64 64"},[barb(d,k,dk()?"#0b121a":"#fff",z),barb(d,k,c,z)]);v.firstChild.setAttribute("stroke-width",4.5);return L.divIcon({className:"tr-barb",html:v,iconSize:[64,64]})};

  function huntTab(){const R=S.R;
    if(!R||!R.flights.length)return[card("tr-empty",[h("h2",{text:"No flights right now"}),note(S.id||S.rep?"No Hurricane Hunter plane has sent data from this storm in the last day and a half. Planes usually fly when a storm could threaten land.":"When Air Force and NOAA planes fly into a storm, their wind, pressure and dropsonde reports show up here within minutes of each site update. You can see a real set from October 2026 in the replay."),S.rep?null:h("button",{class:"tr-go",type:"button",text:"Open the replay",onclick(){startReplay("hunters")}})])];
    const F=R.flights,q=S.sel||(S.sel={f:Math.max(0,F.findIndex(f=>R.fixes.some(x=>x.ms===f.ms&&x.ac===f.ac)&&f.t1>R.at-12*60)),z:"pass",b:"barbs",t:"wind",off:new Set(),drop:null});
    const f=F[q.f]||F[0],fx=R.fixes.filter(x=>x.ms===f.ms&&x.ac===f.ac&&x.t<=f.t1),last=fx[fx.length-1];if(!last&&q.z==="pass")q.z="ten";
    const re=()=>{const y=scrollY;stopAll();draw();scrollTo(0,y)};
    const fl=h("div",{class:"tr-fl"},[h("span",{text:"Flight"}),...F.map((x,i)=>pill(`${x.ac} · ${day(x.t0*6e4)}`,x===f,()=>{S.sel={...q,f:i,drop:null,z:"pass"};re()}))]);
    const a=h("div",{class:"tr-map sm",role:"img","aria-label":"Wind reports near the storm's center"}),b=h("div",{class:"tr-map sm",role:"img","aria-label":"Wind reports along the whole flight"}),capA=h("p",{class:"tr-note"});
    const top=h("div",{class:"tr-g2"},[
      card("",[h("div",{class:"tr-ch"},[h("h2",{text:"Close-up of the center"}),h("div",{class:"tr-seg"},[last?pill("Last center pass",q.z==="pass",()=>{q.z="pass";re()}):null,pill("Last 10 minutes",q.z==="ten",()=>{q.z="ten";re()})].filter(Boolean))]),a,capA]),
      card("",[h("div",{class:"tr-ch"},[h("h2",{text:"Whole flight"}),h("div",{class:"tr-seg"},[pill("Wind barbs",q.b==="barbs",()=>{q.b="barbs";re()}),pill("Path only",q.b==="path",()=>{q.b="path";re()})])]),b,note("Each barb is a real wind report from the plane. Circles mark where it found the center.")])]);
    setTimeout(()=>{
      const near=q.z==="pass"&&last?f.d.filter(r=>Math.abs(r[0]-last.t)<=12):f.d.filter(r=>r[0]>f.t1-10),pts=near.length>2?near:f.d.slice(-20);
      const mk=(el,rows,min,all)=>{const m=mkMap(el);m.createPane("fx").style.zIndex=640;const w=rows.filter(r=>r[3]!=null&&r[4]!=null),P=r=>[r[1],r[2]],c=fx.length?fx[Math.floor(fx.length/2)]:null;
        let zone=all&&c?rows.filter(r=>Math.hypot(r[1]-c.lat,(r[2]-c.lon)*Math.cos(c.lat/57.3))<2.6):rows;if(zone.length<30)zone=rows;m.fitBounds(L.latLngBounds(zone.map(P)).pad(.08));      // the storm fills the map; the trip from the airport is there when you zoom out
        const G=L.layerGroup().addTo(m),dr=()=>{G.clearLayers();if(all&&q.b==="path"){flightLine({addLayer(l){G.addLayer(l)}},{flights:[f],fixes:[]},4)}else{let lp=null;w.forEach(r=>{const p=m.latLngToLayerPoint(P(r));if(lp&&p.distanceTo(lp)<min)return;lp=p;L.marker(P(r),{icon:barbIcon(r[3],r[4],cat(r[4])[2],all?20:26)}).bindTooltip(`${hm(r[0]*6e4)}: ${mph1(r[4])} mph at flight level`+(r[5]?`, ${Math.round(r[5])} mb`:"")).addTo(G)})}
          (all?fx:last&&q.z==="pass"?[last]:[]).forEach(x=>L.circleMarker([x.lat,x.lon],{pane:"fx",radius:6,color:"#0a1b30",weight:3,fillColor:"#fff",fillOpacity:1}).bindTooltip(`${x.mb||"?"} mb at ${hm(x.t*6e4)}`,{permanent:!all,direction:"top",offset:[0,-8],className:"tr-fix"}).addTo(G))};
        dr();m.on("zoomend",dr)};
      mk(a,pts,20,false);mk(b,f.d,17,true);
      capA.textContent=q.z==="pass"&&last?`${f.ac} crossing the center at ${hm(last.t*6e4)}. The wind flips direction from one side of the eye to the other.`:`The last reports from ${f.ac}, up to ${hm(f.t1*6e4)}.`});
    const nd=f.drops.length,T2=[["wind","Wind and pressure"],["temp","Temperature and dew point"],...(nd?[["drop",`Dropsondes (${nd})`]]:[]),...(last?[["fix","Latest center fix"]]:[]),["list",`Flights (${F.length})`]];if(!T2.some(t=>t[0]===q.t))q.t="wind";
    const pane=h("div",{class:"tr-pane",role:"tabpanel"}),tabs=h("div",{class:"tr-tabs sub",role:"tablist","aria-label":"Flight details"});
    const show=()=>{tabs.replaceChildren(...T2.map(([k,l])=>h("button",{role:"tab",type:"button","aria-selected":String(k===q.t),text:l,onclick(){q.t=k;show()}})));if(isPhone()){const b=tabs.querySelector("[aria-selected=true]");tabs.scrollLeft=b.offsetLeft-tabs.offsetLeft-40}({wind:pWind,temp:pTemp,drop:pDrop,fix:pFix,list:pList})[q.t]()};
    const flight=(series,ax,txt)=>{const box=h("div",{class:"tr-chart"}),key=h("div",{class:"tr-key"},series.map(v=>{const d=h("i",{});d.style.background=v.c;return h("button",{type:"button","aria-pressed":String(!q.off.has(v.k)),title:"Show or hide this line",onclick(){q.off.has(v.k)?q.off.delete(v.k):q.off.add(v.k);show()}},[d,v.n])}));
      pane.replaceChildren(h("div",{class:"tr-ch"},[h("h2",{text:txt[0]}),key]),box,note(txt[1]));
      const W=Math.max(340,Math.min(1500,box.clientWidth||1000)),H=isPhone()?240:300,l=40,r=ax[1]?46:12,t=18,bt=26,t0=f.t0*6e4,t1=f.t1*6e4,x=v=>l+(v-t0)/(t1-t0)*(W-l-r),Y=(A,v)=>H-bt-(v-A[0])/(A[1]-A[0])*(H-t-bt);
      const g=s("svg",{viewBox:`0 0 ${W} ${H}`,class:"tr-svg",role:"img","aria-label":txt[0]});timeAxis(g,x,t0,t1,H-bt,t,W);
      ax.forEach((A,i)=>{if(!A)return;for(let v=Math.ceil(A[0]/A[2])*A[2];v<=A[1];v+=A[2]){if(!i)g.append(s("line",{x1:l,x2:W-r,y1:Y(A,v),y2:Y(A,v),stroke:"var(--ln)"}));g.append(tx(i?W-r+6:l-6,Y(A,v)+4,String(v),{"text-anchor":i?"start":"end"}))}g.append(tx(i?W-4:4,11,A[3],{"text-anchor":i?"end":"start"}))});
      fx.forEach(v=>{const X=x(v.t*6e4);if(X<l||X>W-r)return;g.append(s("line",{x1:X,x2:X,y1:t,y2:H-bt,stroke:"var(--mute)","stroke-dasharray":"4 4"}),tx(X+4,t+10,"center"))});
      const on=series.filter(v=>!q.off.has(v.k));on.forEach(v=>{let d="",pen=false,lt=0;f.d.forEach(R_=>{const n=v.f(R_);if(n==null){pen=false;return}if(R_[0]-lt>4)pen=false;lt=R_[0];d+=(pen?"L":"M")+x(R_[0]*6e4).toFixed(1)+" "+Y(v.a,n).toFixed(1);pen=true});g.append(s("path",{d,fill:"none",stroke:v.c,"stroke-width":2,"stroke-linejoin":"round"}))});
      const tip=h("div",{class:"tr-tip",hidden:true});hover(box,g,W,px=>{const tt=(t0+(px-l)/(W-l-r)*(t1-t0))/6e4;if(tt<f.t0||tt>f.t1)return null;let k=f.d[0];for(const z of f.d)if(Math.abs(z[0]-tt)<Math.abs(k[0]-tt))k=z;return[h("b",{text:hm(k[0]*6e4)}),...on.map(v=>{const n=v.f(k),d=h("i",{});d.style.background=v.c;return h("span",{},[d,`${v.n}: ${n==null?"no report":(Math.round(n*10)/10)+v.u}`])})]},tip);box.append(g,tip)};
    const rng=(k,m,p)=>{const v=f.d.map(k).filter(n=>n!=null);return v.length?[Math.floor((Math.min(...v)-p)/m)*m,Math.ceil((Math.max(...v)+p)/m)*m]:null};
    function pWind(){const P=rng(r=>r[5],10,1),wt=Math.max(40,Math.ceil((mph1(f.kt)+5)/20)*20),A=[0,wt,20,"mph"],B=P&&[P[0],P[1],P[1]-P[0]>60?20:10,"mb"],sf=f.d.some(r=>r[8]!=null);
      flight([{k:"w",n:"Wind at flight level",c:dk()?"#5aa3ee":"#1f66b3",a:A,f:r=>r[4]==null?null:mph1(r[4]),u:" mph"},sf?{k:"s",n:"Wind at the surface, estimated",c:"#e08a00",a:A,f:r=>r[8]==null?null:mph1(r[8]),u:" mph"}:null,B?{k:"p",n:"Pressure at the surface, estimated",c:"#d62a22",a:B,f:r=>r[5],u:" mb"}:null].filter(Boolean),[A,B],["Wind and pressure along the flight","Wind peaks in the eyewall, then drops almost to calm in the center, where pressure is lowest. The estimate from the plane can run several millibars off a dropsonde."+(sf?"":" This plane's public reports have no surface wind.")])}
    function pTemp(){const v=rng(r=>r[7]==null?r[6]:Math.min(r[6],r[7]),10,0),w=rng(r=>r[6],10,0);if(!v){pane.replaceChildren(note("No temperature reports from this flight."));return}const A=[v[0],w[1],10,"°C"];
      flight([{k:"t",n:"Temperature",c:"#d62a22",a:A,f:r=>r[6],u:" °C"},{k:"d",n:"Dew point",c:"#1b8a45",a:A,f:r=>r[7],u:" °C"}],[A,null],["Temperature and dew point at flight level","A hurricane's center is warmer and drier than the air around it, so the lines spread apart there."])}
    function pDrop(){const L0=f.drops.map((d,i)=>({...d,i})).reverse(),nm=d=>`${hm(d.t*6e4)}${d.at?" "+d.at.toLowerCase():""}`;
      if(!q.drop){const c=L0.find(d=>/center|eye$/i.test(d.at||"")),e=L0.find(d=>/eyewall/i.test(d.at||""));q.drop=[c,e].filter(Boolean).map(d=>d.i);if(!q.drop.length)q.drop=[L0[0].i]}
      const all=q.allD||L0.length<=8;
      pane.replaceChildren(h("h2",{text:"Dropsondes"}),h("div",{class:"tr-seg wrap"},[...(all?L0:L0.filter((d,k)=>k<5||q.drop.includes(d.i))).map(d=>pill(nm(d),q.drop.includes(d.i),()=>{q.drop=q.drop.includes(d.i)?(q.drop.length>1?q.drop.filter(i=>i!==d.i):q.drop):[...q.drop,d.i].slice(-2);pDrop()})),all?null:pill(`All ${L0.length}`,false,()=>{q.allD=1;pDrop()})].filter(Boolean)),
        h("div",{class:"tr-g2"},q.drop.map(i=>{const d=f.drops[i],w0=d.wn[0],mx=d.wn.length?Math.max(...d.wn.map(w=>w[2])):null,row=(k,v)=>v==null?null:h("tr",{},[h("th",{text:k}),h("td",{text:v})]);
          return h("div",{class:"tr-snd"},[h("h3",{text:`${d.at||"Dropsonde"}, ${hm(d.t*6e4)}`}),skewt(d),h("table",{},[row("Surface pressure",d.sfc?d.lv[0][0]+" mb":null),row("Wind near the surface",d.sfc&&w0?mph1(w0[2])+" mph":null),row("Strongest wind on the way down",mx!=null?mph1(mx)+" mph":null),row("Surface temperature",d.sfc?Math.round(d.lv[0][1]*1.8+32)+"°F":null),row("Dropped at",`${Math.abs(d.lat).toFixed(1)}°${d.lat<0?"S":"N"}, ${Math.abs(d.lon).toFixed(1)}°${d.lon<0?"W":"E"}`)].filter(Boolean))])})),
        note("A dropsonde is a sensor dropped from the plane. Red is temperature, green is dew point, and the barbs show the wind at each height."))}
    function pFix(){const box=(l,v)=>v?h("div",{class:"tr-bx"},[h("small",{text:l}),h("b",{text:v})]):null;
      pane.replaceChildren(h("h2",{text:`Latest center fix, ${day(last.t*6e4,{minute:"2-digit"})}`}),h("div",{class:"tr-bxs"},[box("Pressure",last.mb?last.mb+" mb"+(last.ex?" (estimated)":""):null),box("Eye",last.eye?last.eye+(last.mi?`, ${last.mi} mi wide`:""):"None reported"),box("Peak wind aloft",last.kt?mph1(last.kt)+" mph":null),box("Center",`${Math.abs(last.lat).toFixed(1)} ${last.lat<0?"S":"N"}, ${Math.abs(last.lon).toFixed(1)} ${last.lon<0?"W":"E"}`)].filter(Boolean)),note("Wind at flight level is usually stronger than at the surface."),
        h("details",{class:"tr-raw"},[h("summary",{text:"Original message"}),h("pre",{text:last.raw})]),fx.length>1?h("div",{},[h("h3",{text:"Center fixes on this flight"}),h("table",{class:"tr-tb"},[h("tr",{},["Time","Pressure","Eye","Peak wind aloft"].map(c=>h("th",{text:c}))),...[...fx].reverse().map(x=>h("tr",{},[hm(x.t*6e4),x.mb?x.mb+" mb":"none",x.eye?eye(x):"none reported",x.kt?mph1(x.kt)+" mph":"not reported"].map(c=>h("td",{text:c}))))])]):null)}
    function pList(){pane.replaceChildren(h("h2",{text:"Flights in the last day and a half"}),h("div",{class:"tr-scroll"},[h("table",{class:"tr-tb"},[h("tr",{},["Plane","Type","First report","Last report","Dropsondes","Strongest wind aloft"].map(c=>h("th",{text:c}))),...F.map((x,i)=>h("tr",{},[h("td",{},[h("button",{class:"tr-link",type:"button",text:x.ac,onclick(){S.sel={...q,f:i,drop:null,z:"pass",t:"wind"};re();scrollTo({top:0})}})]),...[x.type,day(x.t0*6e4),x.t1>R.at-25?"In the air":day(x.t1*6e4),String(x.drops.length),x.kt?mph1(x.kt)+" mph":"not reported"].map(c=>h("td",{text:c}))]))])]),note("Pick a plane to open its flight."))}
    setTimeout(show);
    return[fl,top,legend(),card("tr-det",[tabs,pane])]}
  // small skew-T for one dropsonde
  function skewt(d){const W=420,H=380,l=44,r=46,t=10,b=34,pt=Math.min(700,...d.lv.map(v=>v[0]))-25,pb=1030,y=p=>t+(Math.log(p)-Math.log(pt))/(Math.log(pb)-Math.log(pt))*(H-t-b),t0=Math.min(5,...d.lv.map(v=>v[2]))-2,sk=.09,x=(T,p)=>l+(T-t0+(y(pb)-y(p))*sk)/(46-t0)*(W-l-r);
    const g=s("svg",{viewBox:`0 0 ${W} ${H}`,class:"tr-svg",role:"img","aria-label":"Temperature and dew point by height"}),id="c"+Math.random().toString(36).slice(2);g.append(s("clipPath",{id},[s("rect",{x:l,y:t,width:W-l-r,height:H-t-b})]));const G=s("g",{"clip-path":`url(#${id})`});g.append(G);
    for(let T=-80;T<60;T+=10){G.append(s("line",{x1:x(T,pb),y1:y(pb),x2:x(T,pt),y2:y(pt),stroke:"var(--ln)"}));const X=x(T,pb);if(X>=l&&X<=W-r)g.append(tx(X,H-b+16,String(T),{"text-anchor":"middle"}))}
    [1000,925,850,700,500,400,300,200].filter(p=>p>pt).forEach(p=>{G.append(s("line",{x1:l,x2:W-r,y1:y(p),y2:y(p),stroke:"var(--ln)"}));g.append(tx(l-6,y(p)+4,String(p),{"text-anchor":"end"}))});
    g.append(tx((l+W-r)/2,H-2,"Temperature, °C",{"text-anchor":"middle"}));
    [[2,"#1b8a45"],[1,"#d62a22"]].forEach(([i,c])=>G.append(s("polyline",{points:d.lv.map(v=>x(v[i],v[0]).toFixed(1)+","+y(v[0]).toFixed(1)).join(" "),fill:"none",stroke:c,"stroke-width":3,"stroke-linejoin":"round"})));
    let ly=1e9;d.wn.filter(w=>w[0]>pt).forEach(w=>{const Y=y(w[0]);if(ly-Y<24)return;ly=Y;const q=barb(w[1],w[2],cat(w[2])[2],20),k=s("g",{transform:`translate(${W-20} ${Y})`},[q]);g.append(k)});return g}

  // ---- the model maps of live storms: the site's interactive map (imap.js), with this page's own lists of models, maps and places
  let LIVE_=null;const PLACES_=[["Atlantic and Gulf",[-100,-50,10,45]],["Gulf",[-98,-80,17.5,31]],["Caribbean",[-90,-58,9,25]],["Southeast coast",[-91,-68,23,38]],["United States",[-125,-66,23,50]],["Whole Atlantic",[-100,-8,3,52],1],["Eastern Pacific and Hawaii",[-165,-92,3,33],1]];
  function liveMaps(E,TC,want){const V=S.lv||(S.lv={m:null,r:null,p:"tcwind"}),host=h("div",{class:"tr-live"},[note("Loading the map…")]),mod=h("div",{class:"tr-seg wrap"}),reg=h("select",{"aria-label":"Place"}),prod=h("div",{class:"tr-prod"}),info=card("tr-info",[]),full=h("a",{class:"tr-p",text:"Open in Models"}),runl=h("span",{class:"tr-run"});
    const cur=()=>E.find(m=>m.id===V.m),has=(m,p)=>m.params.some(x=>x.id===p),tcs=m=>TC(m),places=m=>PLACES_.filter(x=>!x[2]||hasIn(m.id,"nh"));let map=null;
    const opt=(where,when)=>{const m=cur(),t=tcs(m).find(r=>r.id===V.r),b=places(m).find(x=>x[0]===V.r);return{model:m.id,map:V.p,...(when?{when:Date.now()}:{}),...(where?(t?{storm:t.id}:{box:b[1],place:"conus"}):{})}};
    const ui=()=>{const m=cur();mod.replaceChildren(...E.map(x=>pill(GM.find(g=>g[0]===x.id)[1],x===m,()=>{const a=V.r;pick(x);ui();if(map)map.start(opt(a!==V.r))})));
      const T=tcs(m);reg.replaceChildren(...(T.length?T.map(r=>[r.id,"Follow "+r.label]):places(m).map(x=>[x[0],x[0]])).map(([v,t])=>h("option",{value:v,text:t,selected:v===V.r})));
      prod.replaceChildren(...PG.flatMap(([g,L_])=>{const X=L_.filter(([id])=>has(m,id));return X.length?[h("h3",{text:g}),...X.map(([id,n])=>h("button",{type:"button","aria-pressed":String(id===V.p),text:n,onclick(){V.p=id;ui();if(map)map.start(opt(false))}}))]:[]}));
      full.href=`models.html#interactive/${m.id}/${V.p}`;runl.textContent=`${m.name.replace(" Hurricane","")} · ${day(Date.parse(m.run+"Z"),{month:"short",day:"numeric"})} run`};
    const pick=m=>{V.m=m.id;const T=tcs(m);if(T.length)V.r=(T.find(r=>r.id===V.r)||T.find(r=>r.id===want)||T[0]).id;else if(!places(m).some(x=>x[0]===V.r))V.r=PLACES_[0][0];if(!has(m,V.p))V.p=PG.flatMap(g=>g[1]).map(q=>q[0]).find(id=>has(m,id))};
    reg.onchange=()=>{V.r=reg.value;if(map)map.start(opt(true))};
    pick(cur()||E.find(m=>m.id==="hafs"&&(!want||tcs(m).some(r=>r.id===want)))||E.find(m=>!/^hafs/.test(m.id))||E[0]);ui();info.hidden=true;
    // the strongest wind and lowest pressure the model has for the storm picked on this page, at the hour on the map
    const told=(id,p,f,tag)=>{const k={hafs:"HFSA",hafsb:"HFSB",gfs:"AVNO",ifs:"EC",gdps:"CMC",aifs:"AIFS"}[id],T=S.D&&S.D.tracks[k],t=f==null||!tag?0:Date.UTC(+tag.slice(0,4),+tag.slice(4,6)-1,+tag.slice(6,8),+tag.slice(8))+f*36e5,w=T&&T.pts.find(q=>cyc(T.cycle)+q[0]*36e5===t);
      info.hidden=!w||!w[3];if(!info.hidden)info.replaceChildren(h("h2",{text:"This hour"}),h("p",{class:"tr-big",text:mph1(w[3])+" mph"}),...(w[4]?[h("p",{class:"tr-big",text:w[4]+" mb"})]:[]),note(`${(GM.find(g=>g[0]===id)||[0,id])[1]}'s strongest wind and lowest pressure at this time.`))};
    (async()=>{try{await imLoad();if(LIVE_){host.replaceChildren(LIVE_.el);LIVE_.told=told;map=LIVE_.map;map.start(opt(true,true))}else{const el=h("div");host.replaceChildren(el);LIVE_={el,told};LIVE_.map=map=await window.openInteractive(el,{...opt(true,true),embed:(...a)=>LIVE_.told(...a)},()=>true,()=>"about.html")}clean.push(()=>map.stop())}
      catch(e){console.warn("tropical map:",e.message);LIVE_=null;host.replaceChildren(note("The map didn't load in this browser. Try the Models page."))}})();
    return[h("div",{class:"tr-mbar"},[mod,h("div",{class:"tr-seg wrap"},[runl,reg,full])]),h("div",{class:"tr-gm tr-gm2"},[h("div",{},[card("tr-pc",[prod]),info]),host])]}
  // ---- hurricane model maps: the storm-following HAFS maps, and the big global models over the U.S.
  const GM=[["hafs","HAFS-A"],["hafsb","HAFS-B"],["gfs","GFS"],["ifs","Euro"],["gdps","Canadian"],["aifs","Euro AI"]];
  const PG=[["Storm",[["tcwind","Wind and pressure"],["gust","Wind gusts"],["wind10","Wind speed"],["refc","Simulated radar"],["qpf_tot","Total rain"],["mslp","Sea level pressure"],["pwat","Moisture (PWAT)"]]],["Steering",[["vort500","500 mb height and spin"],["z500","500 mb height"],["jet250","Jet stream (250 mb)"],["vort850","850 mb height and spin"]]]];
  let MAN=null;const IX=new Map();
  const tcOf=id=>id?"tc"+id.slice(2,4)+({al:"l",ep:"e",cp:"c"})[id.slice(0,2)]:null;
  function mapsTab(){const root=h("div",{},[h("p",{class:"note",text:"Loading the model maps…"})]);
    (async()=>{await null;let E=[];const RM=S.rep&&S.rep.maps;
      if(RM)E=[{id:"hafs",name:"HAFS-A",res:"2 km",run:RM.run,init:RM.init,rep:1,regions:[{id:"tc",label:"Isaias (09L), Atlantic"}],params:RM.params.map(([id,label])=>({id,label,regions:{tc:id==="qpf_tot"?RM.hours.filter(f=>f):RM.hours}}))}];
      else if(!S.rep){try{MAN=MAN||await loadManifest()}catch(e){}E=GM.map(([id])=>((MAN&&MAN.models)||[]).find(m=>m.id===id&&m.hp)).filter(Boolean)}
      if(!root.isConnected&&!body.contains(root))return;
      if(!E.length){root.replaceChildren(card("tr-empty",[h("h2",{text:"No maps to show"}),note("The model maps didn't load. Try again in a minute, or open the Models page.")]));return}
      const TC=m=>m.regions.filter(r=>/^tc/.test(r.id)&&m.params.some(p=>(p.regions[r.id]||[]).length)),want=tcOf(S.rep?null:S.id);
      E=E.filter(m=>m.id==="hafs"||m.id==="hafsb"?TC(m).length:true);
      if(!S.rep){M=MAN;const H_=E.find(m=>m.id==="hafs");root.replaceChildren(...(H_&&!S.storms.length?[note(`Storms elsewhere in the world: HAFS-A, NOAA's hurricane model, is following ${TC(H_).map(r=>r.label.replace(/ \(\w+\)/,"")).join("; ")}.`)]:[]),...liveMaps(E,TC,want));return}
      // the replay's maps are finished pictures of a past storm's run
      const V=S.v&&S.v.rep===!!S.rep?S.v:(S.v={rep:!!S.rep,m:null,r:null,p:"tcwind",f:24});let playing=0;const cache=new Map();
      const cv=h("img",{class:"tr-mapimg",alt:"Model map"}),lab=h("b",{class:"tr-when"}),sl=h("input",{type:"range",min:0,max:0,step:1,"aria-label":"Forecast hour"}),play=h("button",{class:"tr-go sm",type:"button",text:"Play"}),miss=h("p",{class:"tr-miss",hidden:true,text:"This map didn't load. Try another hour."});
      const mod=h("div",{class:"tr-seg wrap"}),reg=h("select",{"aria-label":"Area"}),prod=h("div",{class:"tr-prod"}),hrs=h("div",{class:"tr-hrs"}),info=h("div",{}),full=h("a",{class:"tr-p",text:"Open in Models"});
      const cur=()=>E.find(m=>m.id===V.m),P=()=>cur().params.find(p=>p.id===V.p),HH=()=>(P()&&P().regions[V.r])||[];
      const src=(m,k)=>m.alt&&m.src&&m.src[k]?m.alt:m;
      const okR=m=>m.regions.filter(r=>(/^tc/.test(r.id)||["na","conus","nh","seast","east","central","neast","s_hi"].includes(r.id))&&m.params.some(p=>(p.regions[r.id]||[]).length));
      const pick=(m,r)=>{V.m=m.id;const R_=okR(m);V.r=(R_.find(x=>x.id===r)||R_.find(x=>x.id===want)||R_[0]||{}).id;if(!HH().length)V.p=(PG.flatMap(g=>g[1]).map(q=>q[0]).find(id=>m.params.some(p=>p.id===id&&(p.regions[V.r]||[]).length)));};
      async function blob(f){const m=cur();if(m.rep)return`${REPLAY}maps/${V.p}-${String(f).padStart(3,"0")}.webp`;const k=V.r+"/"+V.p,e=src(m,k),u=`${e.base}/h/${e.id}/${e.tag}/`;if(!IX.has(u+e.v)){const q=fetch(`${u}index.json?v=${encodeURIComponent(e.v)}`).then(r=>{if(!r.ok)throw 0;return r.json()});IX.set(u+e.v,q);q.catch(()=>IX.delete(u+e.v))}
        const X=await IX.get(u+e.v),i=X.keys.indexOf(k),q=X.h[String(f)];if(i<0||!q||!q[1][i])throw 0;let o=0;for(let j=0;j<i;j++)o+=q[1][j];const n=q[1][i],r=await fetch(u+q[0]+".pk",{headers:{Range:`bytes=${o}-${o+n-1}`}});if(!r.ok)throw 0;const b=await r.arrayBuffer();return URL.createObjectURL(new Blob([r.status===206?b:b.slice(o,o+n)],{type:"image/webp"}))}
      const get=f=>{const k=[V.m,V.r,V.p,f].join("|");if(!cache.has(k)){const q=blob(f).then(u=>new Promise((ok,no)=>{const im=new Image();im.onload=()=>ok(u);im.onerror=no;im.src=u}));cache.set(k,q);q.catch(()=>cache.delete(k))}return cache.get(k)};
      clean.push(()=>{clearInterval(playing);cache.forEach(q=>q.then(u=>u.startsWith("blob:")&&URL.revokeObjectURL(u)).catch(()=>{}))});
      let tok=0;const show=async()=>{const me=++tok,H=HH(),f=V.f,m=cur(),t=Date.parse(m.run+"Z")+f*36e5;sl.value=H.indexOf(f);lab.textContent=`${day(t,{weekday:isPhone()?"short":"long"})}, hour ${f}`;hrs.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(+b.dataset.f===f)));
        try{const u=await get(f);if(me!==tok)return;cv.src=u;miss.hidden=true;[1,2,3].forEach(d=>{const g=H[H.indexOf(f)+d];if(g!=null)get(g).catch(()=>{})})}catch(e){if(me===tok)miss.hidden=false}
        const k={hafs:"HFSA",hafsb:"HFSB",gfs:"AVNO",ifs:"EC",gdps:"CMC",aifs:"AIFS"}[V.m],T=S.D&&S.D.tracks[k],w=T&&T.pts.find(p=>cyc(T.cycle)+p[0]*36e5===t);
        info.replaceChildren(...(w&&w[3]?[h("h2",{text:"This hour"}),h("p",{class:"tr-big",text:mph1(w[3])+" mph"}),w[4]?h("p",{class:"tr-big",text:w[4]+" mb"}):null,note(`${GM.find(g=>g[0]===V.m)[1]}'s strongest wind and lowest pressure at this time.`)].filter(Boolean):[]));info.hidden=!w||!w[3]};
      const stop=()=>{clearInterval(playing);playing=0;play.textContent="Play"},ui=()=>{const m=cur(),H=HH();if(!H.includes(V.f))V.f=H.reduce((a,b)=>Math.abs(b-V.f)<Math.abs(a-V.f)?b:a,H[0]);
        mod.replaceChildren(...E.map(x=>pill(GM.find(g=>g[0]===x.id)[1],x===m,()=>{stop();pick(x,V.r);ui()})));
        const R_=okR(m);reg.replaceChildren(...R_.map(r=>h("option",{value:r.id,text:/^tc/.test(r.id)?"Follow "+r.label:r.label,selected:r.id===V.r})));
        prod.replaceChildren(...PG.flatMap(([g,L_])=>{const X=L_.filter(([id])=>m.params.some(p=>p.id===id&&(p.regions[V.r]||[]).length));return X.length?[h("h3",{text:g}),...X.map(([id,n])=>h("button",{type:"button","aria-pressed":String(id===V.p),text:n,onclick(){stop();V.p=id;ui()}}))]:[]}));
        hrs.replaceChildren(...H.map(f=>h("button",{type:"button","data-f":f,"aria-pressed":"false",text:String(f),onclick(){stop();V.f=f;show()}})));sl.max=H.length-1;full.hidden=!!m.rep;full.href=`models.html#${m.id}/${V.r}/${V.p}`;runl.textContent=`${m.name.replace(" Hurricane","")} · ${day(Date.parse(m.run+"Z"),{month:"short",day:"numeric"})} run`;show()};
      reg.onchange=()=>{stop();pick(cur(),reg.value);ui()};sl.oninput=()=>{stop();V.f=HH()[+sl.value];show()};
      play.onclick=()=>{if(playing)return stop();play.textContent="Pause";let wait=false;playing=setInterval(async()=>{if(wait)return;const H=HH(),n=H[(H.indexOf(V.f)+1)%H.length];wait=true;try{await get(n)}catch(e){}wait=false;if(!playing)return;V.f=n;show()},450)};
      const runl=h("span",{class:"tr-run"});
      if(!E.some(m=>m.id===V.m))pick(E.find(m=>m.id==="hafs"&&(!want||TC(m).some(r=>r.id===want)))||E.find(m=>m.id!=="hafs"&&m.id!=="hafsb")||E[0]);else pick(cur(),V.r);
      const hafs=E.find(m=>m.id==="hafs"&&!m.rep);
      root.replaceChildren(h("div",{class:"tr-mbar"},[mod,h("div",{class:"tr-seg wrap"},[runl,reg,full])]),
        S.rep?note("The replay keeps one HAFS-A run, from Thursday morning. Live storms get every run."):null,
        hafs&&!S.storms.length?note(`Storms elsewhere in the world: HAFS-A, NOAA's hurricane model, is following ${TC(hafs).map(r=>r.label.replace(/ \(\w+\)/,"")).join("; ")}.`):null,
        h("div",{class:"tr-gm"},[card("tr-pc",[prod]),card("tr-mv",[h("div",{class:"tr-vb"},[play,lab,sl]),h("div",{class:"tr-imgb"},[cv,miss])]),h("div",{class:"tr-rc"},[card("",[h("h2",{text:"Hour"}),hrs]),(()=>{const c=card("tr-info",[info]);new MutationObserver(()=>{c.hidden=info.hidden}).observe(info,{attributes:true,attributeFilter:["hidden"]});c.hidden=true;info.hidden=true;return c})()])]));ui()})();
    return[root]}

  // ---- outlook
  function outTab(){const B=[["Atlantic","two_atl_7d0.png"],["East Pacific","two_pac_7d0.png"],["Central Pacific","two_cpac_7d0.png"]];let k=S.ob||0;const mo=new Date().getMonth(),d=new Date().getDate(),off=mo===11||mo<4||(mo===4&&d<15);
    const img=h("img",{alt:"National Hurricane Center 7-day tropical weather outlook",onload(){box.classList.remove("bad")},onerror(){box.classList.add("bad")}}),box=h("a",{class:"tr-out",href:"https://www.nhc.noaa.gov/gtwo.php?fdays=7",target:"_blank",rel:"noopener"},[img]),seg=h("div",{class:"tr-seg"});
    const sh=()=>{S.ob=k;seg.replaceChildren(...B.map(([n],i)=>pill(n,i===k,()=>{k=i;sh()})));img.src="https://www.nhc.noaa.gov/xgtwo/"+B[k][1]+"?t="+Math.floor(Date.now()/9e5)};sh();
    const out=card("",[h("div",{class:"tr-ch"},[h("h2",{text:off?"Last outlook of the season":"Where storms could form in the next 7 days"}),seg]),box,note(off?"The hurricane center stops its regular outlooks for the winter, so this is its last map. The date is on the map. Daily outlooks start again May 15.":"From the National Hurricane Center, updated every six hours. The date is on the map.")]);
    return[h("div",{class:"tr-g"+(S.rep?" one":"")},[out,S.rep?null:card("tr-try",[h("h2",{text:"Replay: Hurricane Isaias"}),h("img",{src:REPLAY+"card.webp",alt:"Model tracks and the forecast cone for Hurricane Isaias, October 8, 2026",loading:"lazy",width:640,height:640}),h("p",{text:"Step through the forecasts, the hurricane model maps and the plane data as they came in, October 2026."}),h("button",{class:"tr-go",type:"button",text:"Open the replay",onclick(){startReplay("storm");scrollTo({top:0})}})])].filter(Boolean))]}

  function draw(){banner();ban.hidden=S.tab!=="storm"&&S.tab!=="outlook"||(S.tab==="outlook"&&(S.storms.length>0||!!S.rep));
    if(S.tab==="storm"&&!S.D&&!S.id)ban.hidden=false;
    body.replaceChildren(...({storm:stormTab,maps:mapsTab,hunters:huntTab,outlook:outTab})[S.tab]());
    const at=S.rep?null:idx.at?Date.parse(idx.at):null;
    foot.textContent="Sources: National Hurricane Center (forecast, cone, aircraft reports), NOAA HAFS and GFS, ECMWF open data, Environment Canada."+(at&&S.D?` Updated ${day(at,{minute:"2-digit"})}.`:"")+" This page is a guide, not a warning. Always follow the National Hurricane Center and your local officials."}

  let W0=innerWidth,rz=0;addEventListener("resize",()=>{if(Math.abs(innerWidth-W0)<40)return;W0=innerWidth;clearTimeout(rz);rz=setTimeout(()=>{stopAll();heads();draw()},250)});
  new MutationObserver(()=>{stopAll();draw()}).observe(document.documentElement,{attributes:true,attributeFilter:["data-theme"]});
  setInterval(async()=>{if(document.hidden||S.rep||!S.id)return;const e=await J("data/tracks/index.json").catch(()=>null);if(e&&e.at&&e.at!==idx.at){Object.assign(idx,e);if(S.tab==="storm"||S.tab==="hunters")go()}},3e5);
  if(S.wantRep)startReplay();else go()};
