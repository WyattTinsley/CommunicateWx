
const WMS="https://opengeo.ncep.noaa.gov/geoserver/conus/conus_bref_qcd/ows";
const RIDGE="https://radar.weather.gov/ridge/standard/",GOES="https://cdn.star.nesdis.noaa.gov/GOES19/ABI/";
const BANDS=[["GEOCOLOR","GeoColor (true color by day)"],["02","Visible"],["13","Infrared (clean longwave)"],["08","Water Vapor (upper level)"],["AirMass","Air Mass"],["Sandwich","Sandwich (storm tops)"]];
const SECT=[["CONUS","United States"],["ne","Northeast"],["se","Southeast"],["cgl","Central Great Lakes"],["umv","Upper Mississippi Valley"],["smv","Southern Mississippi Valley"],["sp","Southern Plains"]];
const ALERT_COL=[[/Tornado Warning/,"#ff0000"],[/Severe Thunderstorm Warning/,"#ffa500"],[/Flash Flood Warning/,"#8b0000"],[/Flood Warning/,"#00ff00"],[/Tornado Watch/,"#ffff00"],[/Severe Thunderstorm Watch/,"#db7093"],
  [/Blizzard/,"#ff4500"],[/Winter Storm Warning/,"#ff69b4"],[/Ice Storm/,"#8b008b"],[/Winter Storm Watch/,"#4682b4"],[/Winter Weather Advisory/,"#7b68ee"],[/Wind Chill|Extreme Cold|Cold Weather/,"#5f9ea0"],[/Freeze|Frost/,"#6495ed"],
  [/Heat/,"#c71585"],[/Wind/,"#d2b48c"],[/Fog/,"#708090"],[/Flood/,"#2e8b57"],[/Special Marine|Marine|Gale|Small Craft/,"#d8bfd8"],[/.*/,"#999999"]];
const acol=e=>ALERT_COL.find(([r])=>r.test(e))[1];
const reflKey=[[5,"#04e9e7"],[10,"#019ff4"],[15,"#0300f4"],[20,"#02fd02"],[25,"#01c501"],[30,"#008e00"],[35,"#fdf802"],[40,"#e5bc00"],[45,"#fd9500"],[50,"#fd0000"],[55,"#d40000"],[60,"#bc0000"],[65,"#f800fd"],[70,"#9854c6"],[75,"#fdfdfd"]];


/* RadarScope-style radar: a full-screen dark map; every NEXRAD site as a dot; tap one for that radar's own data
   (Iowa Environmental Mesonet single-site Level III tiles), loops of the last hour of scans, NWS warning polygons,
   national mosaic and HRRR future radar. */
const IEM="https://mesonet.agron.iastate.edu",TILE=IEM+"/cache/tile.py/1.0.0/",TILEC=IEM+"/c/tile.py/1.0.0/";
const GEOMET="https://geo.weather.gc.ca/geomet";
const PRODS=[["N0B","Reflectivity","refl"],["N0U","Velocity","vel"],["N0G","Velocity","vel"],["N0S","Storm-relative velocity","vel"],["N0C","Correlation (debris)","cc"],["N0X","Differential reflectivity","zdr"],["MOSAIC","National mosaic","refl"],["PTYPE","Rain / Snow / Ice","ptype"],["HRRR","Future (HRRR)","refl"]];
const WARN=[["Tornado Warning","#ff1e1e"],["Severe Thunderstorm Warning","#ffd21e"],["Flash Flood Warning","#22d36b"],["Special Marine Warning","#ff9b1e"],["Snow Squall Warning","#5fd7ff"],["Extreme Wind Warning","#ff4fd8"],["Dust Storm Warning","#d8b46b"]];
const velKey=[[-60,"#02fc02"],[-40,"#01c501"],[-26,"#008e00"],[-10,"#5a8f5a"],[0,"#6e6e6e"],[10,"#8f5a5a"],[26,"#8e0000"],[40,"#c50101"],[60,"#fc0202"]];
let _rmap=null;
function radar(){
  let tab=(location.hash.slice(1).split("/")[0])||"radar";if(!["radar","sat"].includes(tab))tab="radar";
  document.body.classList.toggle("radarpg",tab==="radar");
  const box=h("div");app.replaceChildren(box);
  const sw=h("div",{class:"rmode"},[["radar","Radar"],["sat","Satellite"]].map(([k,n])=>h("button",{text:n,"aria-pressed":String(k===tab),onclick(){location.hash=k;tab=k;radar()}})));
  if(tab==="sat"){if(_rmap){_rmap.remove();_rmap=null}box.append(h("h1",{text:"Satellite"}),sw,h("p",{class:"lede",text:"NOAA GOES-19 imagery, straight from NOAA. Updates every few minutes."}));satellite(box);return}
  scope(box,sw);
}

function scope(box,sw){
  if(_rmap){_rmap.remove();_rmap=null}
  let st={};try{st=JSON.parse(localStorage.getItem("radarScope")||"{}")}catch(e){}
  const S={site:st.site||"AKQ",prod:st.prod||"N0B",op:st.op||85,warn:st.warn!==false,n:st.n||12,speed:st.speed||1,frames:[],i:0,playing:true,sites:[],center:st.center,zoom:st.zoom};
  const save=()=>{try{const c=map.getCenter();localStorage.setItem("radarScope",JSON.stringify({site:S.site,prod:S.prod,op:S.op,warn:S.warn,n:S.n,speed:S.speed,center:[c.lat,c.lng],zoom:map.getZoom()}))}catch(e){}};
  const mapEl=h("div",{class:"rsmap"}),title=h("div",{class:"rs-site"}),when=h("div",{class:"rs-when"}),loadEl=h("span",{class:"rs-load"}),info=h("div",{class:"rs-info",hidden:true});
  const prodBar=h("div",{class:"rs-prods",role:"group","aria-label":"Radar product"});
  const play=h("button",{class:"rs-play","aria-label":"Pause loop",text:"❚❚"}),scrub=h("input",{type:"range",min:0,max:0,value:0,class:"rs-scrub","aria-label":"Scan time"});
  const ticks=h("div",{class:"rs-ticks"}),spd=h("select",{"aria-label":"Loop speed"},[[.5,"0.5×"],[1,"1×"],[2,"2×"],[3,"3×"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.speed})));
  const nsel=h("select",{"aria-label":"Loop length"},[[6,"30 min"],[12,"1 hr"],[24,"2 hr"],[36,"3 hr"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.n})));
  const op=h("input",{type:"range",min:30,max:100,value:S.op,"aria-label":"Radar opacity",class:"rs-op"});
  const wbtn=h("button",{class:"rs-tool","aria-pressed":String(S.warn),title:"NWS watches, warnings and advisories","aria-label":"Show NWS watches, warnings and advisories",text:"⚠"}),loc=h("button",{class:"rs-tool",title:"Find me and my nearest radar","aria-label":"Find me and my nearest radar",text:"◎"});
  const key=h("div",{class:"rs-key"}),wlist=h("div",{class:"rs-wlist"});
  box.append(h("div",{class:"rscope"},[mapEl,
    h("div",{class:"rs-top"},[h("div",{class:"rs-id"},[title,when,loadEl]),prodBar,sw]),
    h("div",{class:"rs-tools"},[loc,wbtn]),info,wlist,
    h("div",{class:"rs-bottom"},[play,h("div",{class:"rs-tl"},[ticks,scrub]),h("div",{class:"rs-opts"},[nsel,spd,h("label",{class:"rs-opl"},["Opacity",op])]),key])]));
  const map=_rmap=L.map(mapEl,{zoomSnap:.25,zoomControl:false,fadeAnimation:false,attributionControl:true,worldCopyJump:true,minZoom:3,maxZoom:13}).setView(S.center||[37.2,-77],S.zoom||7);
  L.control.zoom({position:"bottomright"}).addTo(map);
  // Esri's dark gray canvas: free, no key (CARTO's dark tiles started asking for one)
  const ESRI="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/";
  L.tileLayer(ESRI+"World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",{maxZoom:13,maxNativeZoom:16,attribution:'Base map © <a href="https://www.esri.com/">Esri</a>, HERE, Garmin, © OpenStreetMap contributors · Radar: NWS via <a href="https://mesonet.agron.iastate.edu/">IEM</a> · Warnings: NWS'}).addTo(map);
  map.createPane("labels");map.getPane("labels").style.zIndex=450;map.getPane("labels").style.pointerEvents="none";
  L.tileLayer(ESRI+"World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",{maxZoom:13,maxNativeZoom:16,pane:"labels"}).addTo(map);   // state lines and place names over the radar
  map.createPane("zones");map.getPane("zones").style.zIndex=455;
  map.createPane("warn");map.getPane("warn").style.zIndex=460;
  map.createPane("sites");map.getPane("sites").style.zIndex=470;
  let layers=[],timer=null,ring=null,siteLayer=L.layerGroup().addTo(map),warnLayer=L.layerGroup({pane:"warn"}),zoneLayer=L.layerGroup({pane:"zones"}),me=null;
  const P=()=>PRODS.find(p=>p[0]===S.prod)||PRODS[0],single=()=>!["MOSAIC","HRRR","PTYPE"].includes(S.prod);
  const site=()=>S.sites.find(s=>s.id===S.site)||{id:S.site,name:"",lat:37.2,lon:-77};
  const icao=s=>s.id.length>3?s.id:((s.lat>50||s.lon<-140)?"P":(s.lat<20&&s.lon>-70)?"T":"K")+s.id;   // KAKQ, PAHG, TJUA
  const fmtT=d=>d.toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit"});
  const ago=d=>{const m=Math.round((Date.now()-d)/6e4);return m<1?"just now":m<60?m+" min ago":Math.floor(m/60)+" h "+m%60+" min ago"};
  let avail=null;   // products this radar has right now (IEM); null = not known yet, show the basics
  const shown=()=>{const ok=k=>["MOSAIC","HRRR","PTYPE","N0B"].includes(k)||(avail?avail.includes(k):["N0U","N0S"].includes(k));
    const L2=PRODS.filter(p=>ok(p[0]));return L2.filter((p,i)=>!(p[0]==="N0G"&&L2.some(q=>q[0]==="N0U")))};   // one "Velocity" button
  async function products(){try{const j=await fetch(`${IEM}/json/radar.py?operation=products&radar=${S.site}&start=${iso(new Date(Date.now()-36e5))}`).then(r=>r.json());
      avail=(Array.isArray(j)?j:(j.products||[])).map(p=>p.id);if(single()&&!avail.includes(S.prod)&&S.prod!=="N0B"){S.prod=avail.includes("N0U")&&P()[2]==="vel"?"N0U":avail.includes("N0S")&&P()[2]==="vel"?"N0S":"N0B";load()}drawProds()}catch(e){}}
  function drawProds(){prodBar.replaceChildren(...shown().map(([k,n])=>h("button",{text:n,"aria-pressed":String(k===S.prod),onclick(){S.prod=k;save();drawProds();load()}})))}
  const PTKEY=[["#80e0ec","Light snow"],["#48a8f0","Snow"],["#0a10e0","Heavy snow"],["#e2c0e8","Light mix"],["#c470d6","Mix"],["#9a28b0","Heavy mix"],["#a0ffa0","Light rain"],["#00d000","Rain"],["#008000","Heavy rain"],["#ffc000","Hail"],["#ffcfc8","Light freezing rain"],["#ff2410","Freezing rain"]];
  function drawKey(){const t=P()[2],v=t==="vel";
    if(t==="ptype"){key.replaceChildren(...PTKEY.map(([c,n])=>h("i",{class:"ptk",style:`background:${c}`,title:n})),h("em",{text:"blue snow · purple rain/snow mix · green rain · pink/red freezing rain"}));return}
    if(t==="cc"||t==="zdr"){key.replaceChildren(h("span",{text:t==="cc"?"CC 0.2–1.0":"ZDR dB"}),h("em",{text:t==="cc"?"low values inside a hook echo can mean tornado debris":"big positive values: large drops; near 0: hail or snow"}));return}
    key.replaceChildren(h("span",{text:v?"kt":"dBZ"}),...(v?velKey:reflKey).map(([x,c])=>h("i",{style:`background:${c}`,title:x+(v?" kt":" dBZ"),text:v?(x%20?"":String(Math.abs(x))):(x%10?"":String(x))})),...(v?[h("em",{text:"green toward · red away"})]:[]))}
  function head(){const s=site();if(single()){title.replaceChildren(h("b",{text:icao(s)}),h("span",{text:" "+(s.name||"")}))}else title.replaceChildren(h("b",{text:S.prod==="HRRR"?"Future radar":"United States"}),h("span",{text:S.prod==="HRRR"?" HRRR model forecast":S.prod==="PTYPE"?" rain, snow and ice":" NEXRAD mosaic"}))}
  function show(k){S.i=k;scrub.value=k;layers.forEach((l,j)=>l.setOpacity(j===k?S.op/100:0));const f=S.frames[k];if(!f)return;
    const nr=layers.filter(l=>l._ok).length;loadEl.textContent=nr<layers.length?`Loading ${nr}/${layers.length}`:"";
    [...ticks.children].forEach((t,j)=>t.classList.toggle("on",j===k));
    when.textContent=S.prod==="HRRR"?`${f.label} · ${fmtT(f.t)}`:`${fmtT(f.t)} · ${ago(f.t)}`+(k===S.frames.length-1&&S.prod!=="HRRR"?" · latest":"")}
  // ~5 frames a second at 1×; frames still downloading are skipped so the loop never flashes blank, and it pauses while you pan or zoom
  let moving=false;
  function tick(){if(!S.frames.length)return;let n=S.i;
    for(let k=1;k<=S.frames.length;k++){const j=(S.i+k)%S.frames.length;if(layers[j]&&layers[j]._ok){n=j;break}}
    if(!moving)show(n);timer=setTimeout(tick,(n===S.frames.length-1?1400:200)/S.speed)}
  function setPlay(p){S.playing=p;play.textContent=p?"❚❚":"▶";play.setAttribute("aria-label",p?"Pause loop":"Play loop");clearTimeout(timer);if(p)timer=setTimeout(tick,700/S.speed)}
  play.onclick=()=>setPlay(!S.playing);
  scrub.oninput=()=>{setPlay(false);show(+scrub.value)};
  spd.onchange=()=>{S.speed=+spd.value;save();if(S.playing)setPlay(true)};nsel.onchange=()=>{S.n=+nsel.value;save();load()};
  op.oninput=()=>{S.op=+op.value;save();show(S.i)};
  document.addEventListener("keydown",e=>{if(!mapEl.isConnected||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))return;
    if(e.key===" "){e.preventDefault();setPlay(!S.playing)}else if(e.key==="ArrowRight"||e.key==="ArrowLeft"){setPlay(false);show((S.i+(e.key==="ArrowRight"?1:-1)+S.frames.length)%S.frames.length)}});
  const iso=d=>d.toISOString().slice(0,16)+"Z",stamp=s=>s.replace(/[-:TZ]/g,"").slice(0,12);
  let gen=0;
  async function frameList(){
    if(S.prod==="HRRR")return Array.from({length:18},(_,k)=>({url:`${TILE}hrrr::REFP-F${String((k+1)*60).padStart(4,"0")}-0/{z}/{x}/{y}.png`,t:new Date(Math.ceil(Date.now()/36e5)*36e5+k*36e5),label:`+${k+1} h`}));
    if(S.prod==="PTYPE"){                 // Environment Canada's North American radar precipitation type, every 6 minutes for 3 hours
      let last=Math.floor((Date.now()-12*6e4)/36e4)*36e4;
      try{const x=await fetch(`${GEOMET}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities&LAYER=Radar_1km_SfcPrecipType`).then(r=>r.text());const m=x.match(/Radar_1km_SfcPrecipType<\/Name>[\s\S]*?default="([^"]+)"/);if(m)last=Date.parse(m[1])}catch(e){}
      const n=Math.min(Math.max(S.n,6),30);return Array.from({length:n},(_,k)=>{const t=new Date(last-(n-1-k)*36e4);return{wms:true,url:GEOMET,key:"pt"+t.toISOString(),time:t.toISOString().slice(0,19)+"Z",t}})}
    if(S.prod==="MOSAIC"){const now=Math.floor(Date.now()/3e5)*3e5,n=Math.min(S.n,11),ms=Array.from({length:n},(_,k)=>(n-1-k)*5);
      return ms.map(m=>({url:`${TILE}nexrad-n0q-900913${m?"-m"+String(m).padStart(2,"0")+"m":""}/{z}/{x}/{y}.png?t=${now}`,t:new Date(now-m*6e4)}))}
    const end=new Date(),start=new Date(Date.now()-(S.n*5+15)*6e4);
    try{const j=await fetch(`${IEM}/json/radar.py?operation=list&radar=${S.site}&product=${S.prod}&start=${iso(start)}&end=${iso(end)}`).then(r=>r.json());
      const sc=(j.scans||[]).slice(-S.n);
      if(sc.length)return sc.map(s=>({url:`${TILEC}ridge::${S.site}-${S.prod}-${stamp(s.ts)}/{z}/{x}/{y}.png`,t:new Date(s.ts)}))}catch(e){}
    return [{url:`${TILE}ridge::${S.site}-${S.prod}-0/{z}/{x}/{y}.png?t=${Math.floor(Date.now()/12e4)}`,t:new Date(),latestOnly:true}]}
  async function load(keep){
    const g=++gen;head();drawKey();const fr=await frameList();if(g!==gen)return;
    const K=f=>f.key||f.url;
    if(keep&&fr.length&&S.frames.length&&K(fr[fr.length-1])===K(S.frames[S.frames.length-1]))return;     // nothing new
    const old=layers,byUrl=new Map(old.map(l=>[l._key||l._url,l]));S.frames=fr;
    layers=fr.map(f=>{if(byUrl.has(K(f))){const l=byUrl.get(K(f));byUrl.delete(K(f));return l}   // already downloaded: keep it
      const o={opacity:0,zIndex:300,maxZoom:13,maxNativeZoom:S.prod==="HRRR"||S.prod==="MOSAIC"?8:11,className:"rs-radar",keepBuffer:3,updateWhenZooming:false};
      const l=f.wms?L.tileLayer.wms(f.url,{...o,maxNativeZoom:13,layers:"Radar_1km_SfcPrecipType",styles:"",format:"image/png",transparent:true,version:"1.3.0",time:f.time,tileSize:512,zoomOffset:-1,attribution:'Precipitation type: <a href="https://eccc-msc.github.io/open-data/">Environment and Climate Change Canada</a> (Open Government Licence – Canada)'}):L.tileLayer(f.url,o);l._key=K(f);
      l.on("loading",()=>{l._ok=false});l.on("load",()=>{l._ok=true;if(!S.playing)show(S.i)});return l.addTo(map)});
    setTimeout(()=>byUrl.forEach(l=>map.removeLayer(l)),900);
    scrub.max=Math.max(0,fr.length-1);ticks.replaceChildren(...fr.map(()=>h("i")));
    show(S.prod==="HRRR"?0:fr.length-1);setPlay(fr.length>1&&S.playing);
    if(fr.length===1&&fr[0].latestOnly)when.textContent="Latest scan · this product has no loop here";
    drawRing()}
  function drawRing(){if(ring){map.removeLayer(ring);ring=null}if(!single())return;const s=site();ring=L.circle([s.lat,s.lon],{radius:230e3,color:"#ffffff",weight:1,opacity:.25,fill:false,dashArray:"4 6",interactive:false}).addTo(map)}
  function pick(id,fly){S.site=id;save();drawSites();if(!single()){S.prod="N0B";drawProds()}avail=null;products();load();const s=site();if(fly)map.flyTo([s.lat,s.lon],Math.max(map.getZoom(),7.5),{duration:.8})}
  function drawSites(){siteLayer.clearLayers();S.sites.forEach(s=>{const on=s.id===S.site;
    const m=L.circleMarker([s.lat,s.lon],{pane:"sites",radius:on?7:4.5,color:on?"#f2b230":"#cfd8e3",weight:on?3:1.5,fillColor:on?"#f2b230":"#1b2633",fillOpacity:1});
    m.bindTooltip(`${icao(s)} · ${s.name}`,{direction:"top",offset:[0,-6]});m.on("click",e=>{L.DomEvent.stop(e);pick(s.id,false)});siteLayer.addLayer(m)})}
  async function sites(){try{const j=await fetch(`${IEM}/json/radar.py?operation=available&start=${iso(new Date())}`).then(r=>r.json());
      S.sites=(j.radars||[]).filter(r=>r.type==="NEXRAD").map(r=>({id:r.id,name:r.name,lat:r.lat,lon:r.lon}));drawSites();head();drawRing()}catch(e){}}
  // NWS alerts: live storm-based warnings (tornado, severe thunderstorm, flash flood...) on top, and underneath every
  // watch, warning and advisory issued by county or zone (winter storms, floods, tornado/severe watches), which the
  // site's build slims into data/wawa.json. Tapping any of them shows the NWS statement itself.
  const sigRank=ps=>({W:0,A:1,Y:2})[(ps||"").split(".")[1]]??3;
  function alertText(box,find){box.replaceChildren(h("small",{text:"Loading the statement…"}));
    find().then(a=>{if(!a){box.replaceChildren(h("small",{text:"The full text isn't available right now. Check weather.gov."}));return}
      const P=a.properties||a;box.replaceChildren(...[P.headline&&h("b",{text:P.headline}),P.description&&h("p",{text:P.description}),P.instruction&&h("p",{class:"rs-instr",text:P.instruction})].filter(Boolean))})
      .catch(()=>box.replaceChildren(h("small",{text:"Couldn't reach the National Weather Service. Try again in a minute."})))}
  function popup(title,area,until,find,extra=[]){const txt=h("div",{class:"rs-txt",hidden:true});
    const more=h("button",{class:"rs-more",text:"Read the statement",onclick(){txt.hidden=!txt.hidden;more.textContent=txt.hidden?"Read the statement":"Hide";if(!txt.hidden&&!txt.childNodes.length)alertText(txt,find)}});
    return h("div",{class:"rs-pop"},[h("b",{text:title}),area&&h("div",{class:"rs-area",text:area}),until&&h("small",{text:"Until "+fmtT(new Date(until))}),...extra,more,txt].filter(Boolean))}
  async function warnings(){if(!S.warn){map.removeLayer(warnLayer);map.removeLayer(zoneLayer);wlist.hidden=true;return}
    const cnt={},col={},put=(e,c)=>{cnt[e]=(cnt[e]||0)+1;col[e]=c};
    const [sb,wz]=await Promise.all([
      fetch("https://api.weather.gov/alerts/active?status=actual&event="+encodeURIComponent(WARN.map(w=>w[0]).join(",")),{headers:{Accept:"application/geo+json"}}).then(r=>r.json()).catch(()=>null),
      fetch("data/wawa.json?t="+Math.floor(Date.now()/600000)).then(r=>r.json()).catch(()=>null)]);
    if(wz){zoneLayer.clearLayers();
      (wz.features||[]).slice().sort((a,b)=>sigRank(b.properties.ps)-sigRank(a.properties.ps)).forEach(f=>{const p=f.properties,sig=(p.ps||"").split(".")[1],c=p.c||"#aaa";put(p.e,c);
        L.geoJSON(f,{pane:"zones",style:{color:c,weight:sig==="A"?2.4:1.4,dashArray:sig==="A"?"6 5":null,fillColor:c,fillOpacity:sig==="W"?.16:sig==="Y"?.08:0,opacity:.9}})
          .bindPopup(()=>popup(p.e,`${p.u.length} ${p.u.length===1?"county or zone":"counties/zones"} · NWS ${p.wfo}`,p.x,
            async()=>{const j=await fetch("https://api.weather.gov/alerts/active?zone="+encodeURIComponent(p.u[0]),{headers:{Accept:"application/geo+json"}}).then(r=>r.json());
              return(j.features||[]).find(a=>a.properties.event===p.e)||null}),{maxWidth:340}).addTo(zoneLayer)});
      zoneLayer.addTo(map)}
    if(sb){warnLayer.clearLayers();const fs=(sb.features||[]).filter(f=>f.geometry);
      fs.forEach(f=>{const c=(WARN.find(w=>w[0]===f.properties.event)||[0,"#fff"])[1];put(f.properties.event,c);
        L.geoJSON(f,{pane:"warn",style:{color:c,weight:2.5,fillOpacity:.08,fillColor:c}}).bindPopup(()=>{const p=f.properties;
          return popup(p.event,p.areaDesc,p.ends||p.expires,async()=>f,[...(p.parameters&&p.parameters.maxHailSize?[h("div",{text:"Hail up to "+p.parameters.maxHailSize[0]+" in"})]:[]),...(p.parameters&&p.parameters.maxWindGust?[h("div",{text:"Gusts to "+p.parameters.maxWindGust[0]})]:[])])},{maxWidth:340}).addTo(warnLayer)});
      warnLayer.addTo(map)}
    const top=Object.entries(cnt).sort((a,b)=>sigRank(/Watch/.test(a[0])?"x.A":/Advisory/.test(a[0])?"x.Y":"x.W")-sigRank(/Watch/.test(b[0])?"x.A":/Advisory/.test(b[0])?"x.Y":"x.W")||b[1]-a[1]);
    wlist.hidden=!top.length;wlist.replaceChildren(...top.slice(0,6).map(([e,n])=>h("span",{},[h("i",{style:"background:"+col[e]}),`${n} ${e}`])),...(top.length>6?[h("span",{text:`+${top.length-6} more`})]:[]))}
  wbtn.onclick=()=>{S.warn=!S.warn;wbtn.setAttribute("aria-pressed",String(S.warn));save();warnings()};
  // tap anywhere: where that is relative to the radar
  map.on("click",e=>{if(!single()){info.hidden=true;return}const s=site(),R=3958.8,r=Math.PI/180,la1=s.lat*r,la2=e.latlng.lat*r,dl=(e.latlng.lng-s.lon)*r;
    const d=2*R*Math.asin(Math.sqrt(Math.sin((la2-la1)/2)**2+Math.cos(la1)*Math.cos(la2)*Math.sin(dl/2)**2)),b=(Math.atan2(Math.sin(dl)*Math.cos(la2),Math.cos(la1)*Math.sin(la2)-Math.sin(la1)*Math.cos(la2)*Math.cos(dl))/r+360)%360;
    info.hidden=false;info.textContent=`${e.latlng.lat.toFixed(3)}°, ${e.latlng.lng.toFixed(3)}° · ${d.toFixed(1)} mi ${["N","NE","E","SE","S","SW","W","NW"][Math.round(b/45)%8]} of ${icao(s)}`+(d>143?" (beyond this radar's range; pick a closer one)":"")});
  loc.onclick=()=>{if(!navigator.geolocation)return;loc.classList.add("busy");navigator.geolocation.getCurrentPosition(p=>{loc.classList.remove("busy");const{latitude:la,longitude:lo}=p.coords;
      if(me)map.removeLayer(me);me=L.circleMarker([la,lo],{pane:"sites",radius:6,color:"#fff",weight:2,fillColor:"#2f8cff",fillOpacity:1}).addTo(map);
      let best=null,bd=1e9;S.sites.forEach(s=>{const d=(s.lat-la)**2+((s.lon-lo)*Math.cos(la*Math.PI/180))**2;if(d<bd){bd=d;best=s}});
      if(best){S.site=best.id;if(!single())S.prod="N0B";avail=null;products();drawProds();drawSites();load()}map.flyTo([la,lo],9,{duration:.8});save()},()=>loc.classList.remove("busy"),{timeout:10000})};
  map.on("movestart zoomstart",()=>{moving=true});map.on("moveend",()=>{moving=false;save()});
  drawProds();drawKey();head();sites();products();load();warnings();
  const iv=setInterval(()=>{if(!mapEl.isConnected){clearInterval(iv);return}if(!document.hidden){load(true);warnings()}},120000);
}

// ---------- GOES-19 (GOES-East) satellite
function satellite(box){
  let band="GEOCOLOR",sect="CONUS";
  const bsel=h("select",{"aria-label":"Satellite channel"},BANDS.map(([k,n])=>h("option",{value:k,text:n}))),ssel=h("select",{"aria-label":"Sector"},SECT.map(([k,n])=>h("option",{value:k,text:n})));
  const img=h("img",{class:"rimg sat",alt:"GOES-19 loop"}),hi=h("a",{target:"_blank",rel:"noopener",text:"Latest full-resolution image ↗"}),note=h("span");
  const bust=()=>"?t="+Math.floor(Date.now()/300000);
  const set=()=>{band=bsel.value;sect=ssel.value;const c=sect==="CONUS";
    img.src=c?`${GOES}CONUS/${band}/GOES19-CONUS-${band}-625x375.gif${bust()}`:`${GOES}SECTOR/${sect}/${band}/GOES19-${sect.toUpperCase()}-${band}-600x600.gif${bust()}`;
    hi.href=c?`${GOES}CONUS/${band}/1250x750.jpg`:`${GOES}SECTOR/${sect}/${band}/1200x1200.jpg`;
    note.textContent=BANDS.find(b=>b[0]===band)[1]+" · "+SECT.find(s=>s[0]===sect)[1]};
  img.onerror=()=>{img.onerror=null;img.src=hi.href+bust()};       // no loop for this channel: show the latest still
  bsel.onchange=ssel.onchange=()=>{img.onerror=()=>{img.onerror=null;img.src=hi.href+bust()};set()};set();
  box.append(h("div",{class:"card"},[h("div",{class:"rhead"},[h("b",{text:"GOES-19 (GOES-East)"}),bsel,ssel]),img,h("div",{class:"meta"},[note,hi])]),
    h("h3",{text:"Right now"}),
    h("div",{class:"grid"},[["GEOCOLOR","GeoColor"],["13","Infrared"],["08","Water Vapor"]].map(([b,n])=>h("div",{class:"card"},[h("b",{text:n+" · United States"}),h("img",{class:"rimg",loading:"lazy",alt:n,src:`${GOES}CONUS/${b}/1250x750.jpg${bust()}`}),h("div",{class:"meta"},[h("span",{text:"NOAA/NESDIS STAR"})])]))),
    h("p",{class:"rsrc",text:"Imagery: NOAA/NESDIS Center for Satellite Applications and Research (cdn.star.nesdis.noaa.gov)."}));
}
window.radar=radar;
