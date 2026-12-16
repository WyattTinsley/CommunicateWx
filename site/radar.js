/* Radar & Satellite: live NWS radar (MRMS reflectivity WMS from opengeo.ncep.noaa.gov) with NWS warnings,
   NWS radar loops (radar.weather.gov), and NOAA GOES-19 imagery (cdn.star.nesdis.noaa.gov). */
const WMS="https://opengeo.ncep.noaa.gov/geoserver/conus/conus_bref_qcd/ows";
const RIDGE="https://radar.weather.gov/ridge/standard/",GOES="https://cdn.star.nesdis.noaa.gov/GOES19/ABI/";
const RREG=[["CONUS","United States"],["NORTHEAST","Northeast"],["SOUTHEAST","Southeast"],["CENTGRLAKES","Central Great Lakes"],["UPPERMISSVLY","Upper Mississippi Valley"],["SOUTHMISSVLY","Southern Mississippi Valley"],["SOUTHPLAINS","Southern Plains"]];
const SITES=[["KAKQ","Wakefield, VA"],["KFCX","Roanoke, VA"],["KLWX","Sterling, VA (DC)"],["KDOX","Dover, DE"],["KDIX","Philadelphia, PA"],["KCCX","State College, PA"],["KPBZ","Pittsburgh, PA"],["KOKX","New York City, NY"],["KENX","Albany, NY"],["KBGM","Binghamton, NY"],["KBUF","Buffalo, NY"],["KBOX","Boston, MA"],["KGYX","Portland, ME"],["KCXX","Burlington, VT"],
  ["KRAX","Raleigh, NC"],["KMHX","Morehead City, NC"],["KLTX","Wilmington, NC"],["KGSP","Greer, SC"],["KCAE","Columbia, SC"],["KCLX","Charleston, SC"],["KFFC","Atlanta, GA"],["KJAX","Jacksonville, FL"],["KTLH","Tallahassee, FL"],["KTBW","Tampa Bay, FL"],["KMLB","Melbourne, FL"],["KAMX","Miami, FL"],
  ["KMRX","Knoxville, TN"],["KOHX","Nashville, TN"],["KNQA","Memphis, TN"],["KHTX","Huntsville, AL"],["KBMX","Birmingham, AL"],["KMOB","Mobile, AL"],["KDGX","Jackson, MS"],["KLIX","New Orleans, LA"],["KSHV","Shreveport, LA"],["KLZK","Little Rock, AR"],
  ["KRLX","Charleston, WV"],["KJKL","Jackson, KY"],["KLVX","Louisville, KY"],["KPAH","Paducah, KY"],["KILN","Cincinnati, OH"],["KCLE","Cleveland, OH"],["KIND","Indianapolis, IN"],["KIWX","Northern Indiana"],["KLOT","Chicago, IL"],["KILX","Lincoln, IL"],["KLSX","St. Louis, MO"],["KSGF","Springfield, MO"],["KEAX","Kansas City, MO"],
  ["KDTX","Detroit, MI"],["KGRR","Grand Rapids, MI"],["KMKX","Milwaukee, WI"],["KGRB","Green Bay, WI"],["KARX","La Crosse, WI"],["KMPX","Minneapolis, MN"],["KDMX","Des Moines, IA"],["KDVN","Quad Cities, IA"],["KOAX","Omaha, NE"],["KUEX","Hastings, NE"],["KFSD","Sioux Falls, SD"],["KABR","Aberdeen, SD"],["KBIS","Bismarck, ND"],
  ["KTWX","Topeka, KS"],["KICT","Wichita, KS"],["KINX","Tulsa, OK"],["KTLX","Oklahoma City, OK"],["KFWS","Dallas/Fort Worth, TX"],["KHGX","Houston, TX"],["KEWX","Austin/San Antonio, TX"]];
const BANDS=[["GEOCOLOR","GeoColor (true color by day)"],["02","Visible"],["13","Infrared (clean longwave)"],["08","Water Vapor (upper level)"],["AirMass","Air Mass"],["Sandwich","Sandwich (storm tops)"]];
const SECT=[["CONUS","United States"],["ne","Northeast"],["se","Southeast"],["cgl","Central Great Lakes"],["umv","Upper Mississippi Valley"],["smv","Southern Mississippi Valley"],["sp","Southern Plains"]];
const ALERT_COL=[[/Tornado Warning/,"#ff0000"],[/Severe Thunderstorm Warning/,"#ffa500"],[/Flash Flood Warning/,"#8b0000"],[/Flood Warning/,"#00ff00"],[/Tornado Watch/,"#ffff00"],[/Severe Thunderstorm Watch/,"#db7093"],
  [/Blizzard/,"#ff4500"],[/Winter Storm Warning/,"#ff69b4"],[/Ice Storm/,"#8b008b"],[/Winter Storm Watch/,"#4682b4"],[/Winter Weather Advisory/,"#7b68ee"],[/Wind Chill|Extreme Cold|Cold Weather/,"#5f9ea0"],[/Freeze|Frost/,"#6495ed"],
  [/Heat/,"#c71585"],[/Wind/,"#d2b48c"],[/Fog/,"#708090"],[/Flood/,"#2e8b57"],[/Special Marine|Marine|Gale|Small Craft/,"#d8bfd8"],[/.*/,"#999999"]];
const acol=e=>ALERT_COL.find(([r])=>r.test(e))[1];
const reflKey=[[5,"#04e9e7"],[10,"#019ff4"],[15,"#0300f4"],[20,"#02fd02"],[25,"#01c501"],[30,"#008e00"],[35,"#fdf802"],[40,"#e5bc00"],[45,"#fd9500"],[50,"#fd0000"],[55,"#d40000"],[60,"#bc0000"],[65,"#f800fd"],[70,"#9854c6"],[75,"#fdfdfd"]];

function radar(){
  let tab=(location.hash.slice(1).split("/")[0])||"live";if(!["live","loops","sat"].includes(tab))tab="live";
  const box=h("div");
  app.append(h("h1",{text:"Radar & Satellite"}),h("p",{class:"lede",text:"Live NWS radar and NOAA GOES-19 satellite, straight from the National Weather Service and NOAA. Updates every few minutes."}),box);
  const draw=()=>{box.replaceChildren(tabbed(["Live Radar","Radar Loops","Satellite"],{live:"Live Radar",loops:"Radar Loops",sat:"Satellite"}[tab],n=>{tab={"Live Radar":"live","Radar Loops":"loops","Satellite":"sat"}[n];history.replaceState(null,"","#"+tab);draw()},true));
    ({live:liveRadar,loops:radarLoops,sat:satellite})[tab](box)};
  draw();
}

// ---------- live radar: animated MRMS reflectivity on a Leaflet map + NWS warnings
let _map=null;
function liveRadar(box){
  if(_map){_map.remove();_map=null}
  const mapEl=h("div",{class:"rmap"}),stamp=h("span",{class:"rstamp",text:"Loading radar…"});
  const play=h("button",{class:"rbtn",text:"⏸ Pause"}),slider=h("input",{type:"range",min:0,max:0,value:0,"aria-label":"Radar frame"});
  const op=h("input",{type:"range",min:20,max:100,value:75,"aria-label":"Radar opacity"});
  const warnCb=h("input",{type:"checkbox",checked:true,id:"rw"}),legend=h("div",{class:"rkey"},[h("span",{text:"dBZ"}),...reflKey.map(([v,c])=>h("i",{style:`background:${c}`,title:v+" dBZ",text:v%10?"":String(v)}))]);
  const wlist=h("div",{class:"wlist"}),srcNote=h("p",{class:"rsrc",text:"Loading radar…"});
  box.append(h("div",{class:"rbar"},[play,slider,stamp,h("label",{class:"rop"},["Opacity ",op]),h("label",{class:"rop"},[warnCb," NWS warnings"])]),mapEl,legend,
    srcNote,wlist);
  const dark=document.documentElement.dataset.theme==="dark"||(!document.documentElement.dataset.theme&&matchMedia("(prefers-color-scheme: dark)").matches);
  const map=_map=L.map(mapEl,{zoomSnap:.5,worldCopyJump:true}).setView([38.5,-82],6);
  const ESRI="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/",cv=dark?"World_Dark_Gray":"World_Light_Gray";
  L.tileLayer(`${ESRI}${cv}_Base/MapServer/tile/{z}/{y}/{x}`,{maxZoom:16,attribution:"Base map: Esri, HERE, Garmin, © OpenStreetMap contributors"}).addTo(map);
  L.tileLayer(`${ESRI}${cv}_Reference/MapServer/tile/{z}/{y}/{x}`,{maxZoom:16,pane:"shadowPane"}).addTo(map);    // labels and borders above the radar
  let frames=[],layers=[],i=0,timer=null,playing=true;
  const show=k=>{layers.forEach((l,j)=>l.setOpacity(j===k?op.value/100:0));i=k;slider.value=k;
    const t=new Date(frames[k]);stamp.textContent=t.toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit",timeZoneName:"short"})+(k===frames.length-1?" · latest":"")};
  const tick=()=>{if(!frames.length)return;const n=i+1>=frames.length?0:i+1;show(n);timer=setTimeout(tick,n===frames.length-1?1800:450)};
  play.onclick=()=>{playing=!playing;play.textContent=playing?"⏸ Pause":"▶ Play";clearTimeout(timer);if(playing)tick()};
  slider.oninput=()=>{playing=false;play.textContent="▶ Play";clearTimeout(timer);show(+slider.value)};
  op.oninput=()=>show(i);
  // NWS opengeo (MRMS) first; when it refuses (it sometimes blocks browsers or is down), fall back to the
  // Iowa Environmental Mesonet NEXRAD composite, which keeps the last 50 minutes in 5-minute steps.
  const IEM="https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/nexrad-n0q-900913";
  let src="nws";
  const probe=()=>new Promise(r=>{const im=new Image(),t=setTimeout(()=>r(false),6000);im.onload=()=>{clearTimeout(t);r(im.naturalWidth>0)};im.onerror=()=>{clearTimeout(t);r(false)};
    im.src=WMS+"?service=WMS&request=GetMap&layers=conus_bref_qcd&styles=&format=image/png&transparent=true&version=1.3.0&width=8&height=8&crs=EPSG:3857&bbox=-9400000,4400000,-9300000,4500000&t="+Date.now()});
  async function loadFrames(){
    let ok=false;
    if(await probe()){try{const x=await fetch(WMS+"?service=wms&version=1.3.0&request=GetCapabilities&t="+Date.now()).then(r=>r.text());
      const all=((x.match(/<Dimension[^>]*name="time"[^>]*>([^<]*)</)||[])[1]||"").split(",").map(s=>s.trim()).filter(Boolean);
      const pick=[];for(let k=all.length-1;k>=0&&pick.length<13;k-=4)pick.unshift(all[k]);frames=pick;ok=pick.length>0}
      catch(e){frames=[new Date().toISOString()];ok=true}}
    layers.forEach(l=>map.removeLayer(l));
    if(ok){src="nws";layers=frames.map(t=>L.tileLayer.wms(WMS,{layers:"conus_bref_qcd",format:"image/png",transparent:true,version:"1.3.0",time:t,opacity:0,zIndex:300,attribution:"NWS/NCEP MRMS"}).addTo(map))}
    else{src="iem";const now=Math.floor(Date.now()/3e5)*3e5,mins=[50,45,40,35,30,25,20,15,10,5,0];frames=mins.map(m=>now-m*6e4);
      layers=mins.map(m=>L.tileLayer(`${IEM}${m?"-m"+String(m).padStart(2,"0")+"m":""}/{z}/{x}/{y}.png?t=${now}`,{opacity:0,zIndex:300,maxNativeZoom:10,attribution:"NEXRAD composite: Iowa Environmental Mesonet"}).addTo(map))}
    srcNote.textContent=src==="nws"?"Radar: NWS/NCEP MRMS base reflectivity mosaic (opengeo.ncep.noaa.gov). Warnings: api.weather.gov. Base map: Esri."
      :"Radar: NEXRAD base reflectivity composite via the Iowa Environmental Mesonet (the NWS feed isn't answering right now). Warnings: api.weather.gov. Base map: Esri.";
    slider.max=frames.length-1;show(frames.length-1);clearTimeout(timer);if(playing)timer=setTimeout(tick,1500)}
  loadFrames();
  // NWS warnings
  let wl=null;
  async function warnings(){
    try{const j=await fetch("https://api.weather.gov/alerts/active?status=actual&message_type=alert,update",{headers:{Accept:"application/geo+json"}}).then(r=>r.json());
      const feats=j.features.filter(f=>f.geometry&&/Warning|Watch/.test(f.properties.event));
      if(wl)map.removeLayer(wl);
      wl=L.geoJSON({type:"FeatureCollection",features:feats},{style:f=>({color:acol(f.properties.event),weight:2,fillOpacity:.12}),
        onEachFeature:(f,l)=>l.bindPopup(`<b>${f.properties.event}</b><br>${f.properties.areaDesc}<br><small>Until ${new Date(f.properties.ends||f.properties.expires).toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit"})}</small>`)});
      if(warnCb.checked)wl.addTo(map);
      const counts={};feats.forEach(f=>counts[f.properties.event]=(counts[f.properties.event]||0)+1);
      wlist.replaceChildren(h("h3",{text:"Active warnings & watches with map areas"}),h("div",{class:"wchips"},Object.entries(counts).sort((a,b)=>b[1]-a[1]).map(([e,n])=>h("span",{class:"wchip"},[h("i",{style:`background:${acol(e)}`}),`${e} (${n})`]))))}
    catch(e){wlist.replaceChildren(h("p",{class:"note",text:"Couldn't load NWS warnings right now."}))}}
  warnCb.onchange=()=>{if(!wl)return;warnCb.checked?wl.addTo(map):map.removeLayer(wl)};
  warnings();
  const iv=setInterval(()=>{if(!document.body.contains(mapEl)){clearInterval(iv);return}if(!document.hidden){loadFrames();warnings()}},5*60*1000);
}

// ---------- NWS radar loops (radar.weather.gov RIDGE images)
function radarLoops(box){
  let saved="";try{saved=localStorage.getItem("radarSite")||""}catch(e){}
  const sel=h("select",{"aria-label":"Radar site"},SITES.map(([id,n])=>h("option",{value:id,text:`${id} · ${n}`})));sel.value=SITES.some(s=>s[0]===saved)?saved:"KAKQ";
  const bust=()=>"?t="+Math.floor(Date.now()/120000);
  const site=h("img",{class:"rimg",alt:"Local radar loop"});const setSite=()=>{site.src=RIDGE+sel.value+"_loop.gif"+bust();try{localStorage.setItem("radarSite",sel.value)}catch(e){}};
  sel.onchange=setSite;setSite();
  box.append(h("div",{class:"card"},[h("div",{class:"rhead"},[h("b",{text:"Local radar"}),sel]),site,h("div",{class:"meta"},[h("span",{text:"NWS NEXRAD base reflectivity loop"}),h("a",{href:"https://radar.weather.gov/",target:"_blank",rel:"noopener",text:"radar.weather.gov"})])]),
    h("div",{class:"grid"},RREG.map(([k,n])=>h("div",{class:"card"},[h("b",{text:n}),h("img",{class:"rimg",src:RIDGE+k+"_loop.gif"+bust(),alt:n+" radar loop",loading:"lazy"}),h("div",{class:"meta"},[h("span",{text:"NWS regional radar loop"})])]))));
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
