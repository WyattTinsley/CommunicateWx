
const WMS="https://opengeo.ncep.noaa.gov/geoserver/conus/conus_bref_qcd/ows";
const GOES="https://cdn.star.nesdis.noaa.gov/GOES19/ABI/";
const BANDS=[["GEOCOLOR","GeoColor (true color by day)"],["02","Visible"],["13","Infrared (clean longwave)"],["08","Water Vapor (upper level)"],["AirMass","Air Mass"],["Sandwich","Sandwich (storm tops)"]];
const SECT=[["CONUS","United States"],["ne","Northeast"],["se","Southeast"],["cgl","Central Great Lakes"],["umv","Upper Mississippi Valley"],["smv","Southern Mississippi Valley"],["sp","Southern Plains"]];
const reflKey=[[5,"#04e9e7"],[10,"#019ff4"],[15,"#0300f4"],[20,"#02fd02"],[25,"#01c501"],[30,"#008e00"],[35,"#fdf802"],[40,"#e5bc00"],[45,"#fd9500"],[50,"#fd0000"],[55,"#d40000"],[60,"#bc0000"],[65,"#f800fd"],[70,"#9854c6"],[75,"#fdfdfd"]];


/* RadarScope-style radar: a full-screen dark map; every NEXRAD site as a dot; tap one for that radar's own data
   (Iowa Environmental Mesonet single-site Level III tiles), loops of the last hour of scans, NWS warning polygons,
   national mosaic and HRRR future radar. */
const IEM="https://mesonet.agron.iastate.edu",TILE=IEM+"/cache/tile.py/1.0.0/",TILEC=IEM+"/c/tile.py/1.0.0/";
const GEOMET="https://geo.weather.gc.ca/geomet";
// ---- Rain / Snow / Ice, drawn like a weather app. Shading: the NEXRAD reflectivity mosaic (IEM tiles; their 256-colour
// n0q table turns each pixel back into dBZ). Type: Environment Canada's 1 km radar precipitation type for the same
// spot and time. Each echo is coloured on a ramp for its type (snow blues, mix pinks, ice purples, rain green-yellow-red).
// Tiles are drawn at zoom 7 at most (about the data's 1 km); closer in, the browser enlarges them smoothly.
const N0Q_HEX="85718f85728f86738d87758b87768b887789897987897a878a7b858b7d848b7e848c7f828d81808d82808e837e8f847c8f857c90877b918879918979928b77938d759691539894579b975b9d9a60a09d64a3a068a5a36da8a671aaa976adac7ab0af7eb2b283b7b88cbabb90bdbe94bfc199c2c49dc4c7a2c7caa6cacdaaccd0afd2d4b4cfd2b4c9ccb4c6c9b4c3c7b4c0c4b4bdc1b4b9beb4b6bbb4b3b9b4b0b6b4adb3b4aab0b4a4abb4a0a8b49da5b49aa2b497a0b4949db4919ab4949bb59098b48c95b38892b2808cb07c89af7886ae7483ac7080ab6c7daa6779a96376a85f73a75b70a6576da44f67a24b64a14761a0435e9f415b9e4361a24568a6486faa4a76ae4d7db24f84b6518bbb5699c3599fc75ba6cb5eadcf60b4d462bbd865c2dc67c9e06ad0e46fd6e868d6d759d6b352d6a24bd69043d67e3cd66d35d65b11d51811d11710cd1710c81610c4160fbc150fb7140eb3140eaf130eab130da6120da2120d9e110c99110c95100c91100b880f0b840e0a800e0a7c0d0a770d09730c096f0c096b0b08660b08620a095e09327308467d085b88076f9207849d0698a806adb205c1bd05d6c704ead204ffe200ffd800ffd300ffce00ffc900ffc400ffc000ffbb00ffb600ffb100ffac00ffa700ffa200ff9900ff9400ff8f00ff8a00ff8500ff8000ff0000f80000f10000ea0000e30000d50000cd0000c60000bf0000b80000b10000aa0000a300009b00009400008d00007f0000780000710000fffffffff5ffffeaffffdfffffd4ffffc9ffffbeffffb3ffff9dffff92ffff75fffc6bfdf960faf656f7f34bf4f040f1ed36efea2bece720e9e10be3b200ffac00fca400f79b00f49300ef8800ea8300e87900e27200dd6900db05ecf005ebf005eaf005dde005dce005dbe005cdd005ccd004bdc004bcc004bbc004aeb004adb0049ea0049da0049ca0038e90038d90038c90037e80037d80036f70036e70036d70025f60025e60024f50024e50024d50023f40023e40023d40013030012f30012020011f20011e203a67b53a66b53a65b53a64b53a63b53a62b5";
const PT_SRC=[[127,224,236,2],[71,165,241,2],[0,0,225,2],[225,190,231,3],[196,109,211,3],[156,39,176,3],
  [155,254,155,1],[0,204,0,1],[0,128,0,1],[255,193,7,5],[255,204,201,4],[255,36,16,4]];
const PT_RAMP={1:[[12,[120,200,120]],[18,[90,200,95]],[25,[40,165,70]],[32,[18,120,50]],[38,[246,214,60]],[44,[242,150,44]],[50,[226,74,40]],[56,[196,16,46]],[62,[160,0,100]],[70,[255,90,255]]],   // rain (dBZ)
  2:[[2,[200,236,250]],[10,[150,214,244]],[17,[86,176,232]],[24,[44,124,212]],[31,[26,82,176]],[38,[18,48,140]],[46,[12,28,96]]],                                                    // snow
  3:[[2,[248,206,226]],[15,[238,150,194]],[25,[218,82,152]],[35,[170,30,110]],[45,[120,10,80]]],                                                                                       // rain/snow mix
  4:[[2,[228,214,248]],[15,[186,150,234]],[25,[138,92,212]],[35,[92,48,170]],[45,[60,24,120]]],                                                                                        // freezing rain / ice
  5:[[30,[250,170,60]],[60,[200,30,90]]]};                                                                                                                                          // hail
const PT_MIN={1:12,2:2,3:2,4:2,5:20};                       // weakest echo drawn for each type (dBZ); light rain-free echoes are mostly clutter
// The per-pixel work (decode dBZ, find the type, colour) runs in background workers so the map never freezes
// while 12 frames of tiles are coloured; browsers without OffscreenCanvas in workers do it on the page as before.
function ptCore(){
  const N0Q=new Map(),ptCls=new Map(),ptDbz=new Map(),HEXN=[];
  for(let i=0;i<255;i++){const c=parseInt(N0Q_HEX.substr(i*6,6),16);HEXN.push(c);N0Q.set(c,-32+i*.5)}
  function ptClass(r,g,b){const k=(r<<16)|(g<<8)|b;let c=ptCls.get(k);if(c!==undefined)return c;let best=1,bd=1e9;
    for(const s of PT_SRC){const d=(s[0]-r)**2+(s[1]-g)**2+(s[2]-b)**2;if(d<bd){bd=d;best=s[3]}}ptCls.set(k,best);return best}
  function ptDb(r,g,b){const k=(r<<16)|(g<<8)|b;let v=N0Q.get(k);if(v!==undefined)return v;v=ptDbz.get(k);if(v!==undefined)return v;
    let bi=0,bd=1e9;for(let i=0;i<255;i++){const c=HEXN[i],d=((c>>16)-r)**2+(((c>>8)&255)-g)**2+((c&255)-b)**2;if(d<bd){bd=d;bi=i}}v=bd<300?-32+bi*.5:null;ptDbz.set(k,v);return v}
  function ptRamp(ty,v){const R=PT_RAMP[ty]||PT_RAMP[1];if(v<=R[0][0])return R[0][1];
    for(let i=1;i<R.length;i++)if(v<=R[i][0]){const f=(v-R[i-1][0])/(R[i][0]-R[i-1][0]),a=R[i-1][1],b=R[i][1];return[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,a[2]+(b[2]-a[2])*f]}return R[R.length-1][1]}
  // q: reflectivity tile pixels, d: precip-type pixels (or null). Returns RGBA pixels, or null when there is no echo.
  function ptPaint(q,d,T){const N=T*T,ty=new Uint8Array(N),o=new Uint8ClampedArray(N*4);let any=false;
    if(d)for(let i=0,p=0;i<N;i++,p+=4)if(d[p+3]>=128)ty[i]=ptClass(d[p],d[p+1],d[p+2]);
    for(let i=0,p=0;i<N;i++,p+=4){if(q[p+3]<128)continue;const db=ptDb(q[p],q[p+1],q[p+2]);if(db==null)continue;
      let t=ty[i];if(!t){const x=i%T,y=(i/T)|0;search:for(let rr=1;rr<=4;rr++)for(let dy=-rr;dy<=rr;dy++)for(let dx=-rr;dx<=rr;dx++){const xx=x+dx,yy=y+dy;if(xx<0||yy<0||xx>=T||yy>=T)continue;const tt=ty[yy*T+xx];if(tt){t=tt;break search}}if(!t)t=1}
      if(db<PT_MIN[t])continue;const c=ptRamp(t,db);o[p]=c[0];o[p+1]=c[1];o[p+2]=c[2];o[p+3]=Math.round(225*Math.min(1,(db-PT_MIN[t]+3)/6));any=true}
    return any?o:null}
  async function ptPix(url,T){const r=await fetch(url);if(!r.ok)throw new Error(r.status);const bm=await createImageBitmap(await r.blob());
    const c=typeof OffscreenCanvas!=="undefined"?new OffscreenCanvas(T,T):Object.assign(document.createElement("canvas"),{width:T,height:T});
    const x=c.getContext("2d",{willReadFrequently:true});x.drawImage(bm,0,0,T,T);bm.close&&bm.close();return x.getImageData(0,0,T,T).data}
  // Type images are fetched for the tile two zoom levels up (one image covers 16 tiles) and kept, so a 1-hour loop asks
  // Environment Canada for a handful of images instead of one per tile per frame (each one takes 1-2 s to come back).
  const typCache=new Map();
  function typPix(url,T){let p=typCache.get(url);if(!p){p=ptPix(url,T).catch(()=>null);typCache.set(url,p);if(typCache.size>160)typCache.delete(typCache.keys().next().value)}return p}
  async function ptTile(ref,typ,T,sub){const [q,D]=await Promise.all([ptPix(ref,T),typPix(typ,T)]);let d=D;
    if(D&&sub&&sub.k>1){d=new Uint8ClampedArray(T*T*4);const k=sub.k;
      for(let y=0;y<T;y++){const sy=Math.min(T-1,((y+sub.dy*T)/k)|0);for(let x=0;x<T;x++){const sx=Math.min(T-1,((x+sub.dx*T)/k)|0),a=(sy*T+sx)*4,b=(y*T+x)*4;d[b]=D[a];d[b+1]=D[a+1];d[b+2]=D[a+2];d[b+3]=D[a+3]}}}
    return ptPaint(q,d,T)}
  return {ptTile};
}
const PT_CONST=`const N0Q_HEX=${JSON.stringify(N0Q_HEX)},PT_SRC=${JSON.stringify(PT_SRC)},PT_RAMP=${JSON.stringify(PT_RAMP)},PT_MIN=${JSON.stringify(PT_MIN)};`;
let ptLocal=null,ptPool=null,ptSeq=0;const ptWait=new Map();
function ptWorkers(){if(ptPool!==null)return ptPool;ptPool=[];
  try{if(typeof Worker==="undefined"||typeof OffscreenCanvas==="undefined")return ptPool;
    const src=`${PT_CONST}const {ptTile}=(${ptCore.toString()})();onmessage=async e=>{const {id,ref,typ,T,sub}=e.data;try{const o=await ptTile(ref,typ,T,sub);postMessage({id,o},o?[o.buffer]:[])}catch(err){postMessage({id,err:String(err)})}};`;
    const url=URL.createObjectURL(new Blob([src],{type:"text/javascript"}));
    const n=Math.max(2,Math.min(4,(navigator.hardwareConcurrency||4)-1));
    for(let k=0;k<n;k++){const w=new Worker(url);w.onmessage=e=>{const cb=ptWait.get(e.data.id);ptWait.delete(e.data.id);if(cb)cb(e.data)};w.onerror=()=>{};ptPool.push(w)}}catch(e){ptPool=[]}
  return ptPool}
function ptRun(ref,typ,T,sub){const P=ptWorkers();
  // the same type image always goes to the same worker, so its copy is reused
  if(P.length)return new Promise((res,rej)=>{const id=++ptSeq;let hs=0;for(let i=0;i<typ.length;i++)hs=(hs*31+typ.charCodeAt(i))|0;
    ptWait.set(id,d=>d.err?rej(new Error(d.err)):res(d.o));P[Math.abs(hs)%P.length].postMessage({id,ref,typ,T,sub})});
  if(!ptLocal)ptLocal=ptCore();                            // fallback: the same code on the page
  return ptLocal.ptTile(ref,typ,T,sub)}
const PtypeLayer=L.GridLayer.extend({
  createTile(co,done){const T=256,cv=document.createElement("canvas");cv.width=cv.height=T;
    const dz=Math.min(2,co.z),pz=co.z-dz,px=co.x>>dz,py=co.y>>dz,sub={k:1<<dz,dx:co.x-(px<<dz),dy:co.y-(py<<dz)};
    const size=40075016.686,res=size/(T*2**pz),x0=-size/2+px*T*res,y1=size/2-py*T*res;
    const bb=[x0,y1-T*res,x0+T*res,y1].map(v=>v.toFixed(1)).join(",");
    const ref=new URL(this.options.refl.replace("{z}",co.z).replace("{x}",co.x).replace("{y}",co.y),location.href).href;
    const typ=`${GEOMET}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=Radar_1km_SfcPrecipType&STYLES=&CRS=EPSG:3857&BBOX=${bb}&WIDTH=${T}&HEIGHT=${T}&FORMAT=image/png&TRANSPARENT=TRUE&TIME=${this.options.time}`;
    ptRun(ref,typ,T,sub).then(o=>{if(o)cv.getContext("2d").putImageData(new ImageData(o,T,T),0,0);done(null,cv)}).catch(e=>done(e,cv));
    return cv}});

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
  const S={site:st.site||"AKQ",prod:/ptype/.test(location.hash)?"PTYPE":st.prod||"N0B",op:st.op||85,bm:st.bm||"light-roads",warn:st.warn!==false,n:st.n||12,speed:st.speed||1,frames:[],i:0,playing:true,sites:[],center:st.center,zoom:st.zoom};
  const save=()=>{try{const c=map.getCenter();localStorage.setItem("radarScope",JSON.stringify({site:S.site,prod:S.prod,op:S.op,bm:S.bm,warn:S.warn,n:S.n,speed:S.speed,center:[c.lat,c.lng],zoom:map.getZoom()}))}catch(e){}};
  const mapEl=h("div",{class:"rsmap"}),title=h("div",{class:"rs-site"}),when=h("div",{class:"rs-when"}),loadEl=h("span",{class:"rs-load"}),info=h("div",{class:"rs-info",hidden:true});
  const prodBar=h("div",{class:"rs-prods",role:"group","aria-label":"Radar product"});
  const play=h("button",{class:"rs-play","aria-label":"Pause loop",text:"❚❚"}),scrub=h("input",{type:"range",min:0,max:0,value:0,class:"rs-scrub","aria-label":"Scan time"});
  const ticks=h("div",{class:"rs-ticks"}),spd=h("select",{"aria-label":"Loop speed"},[[.5,"0.5×"],[1,"1×"],[2,"2×"],[3,"3×"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.speed})));
  const nsel=h("select",{"aria-label":"Loop length"},[[6,"30 min"],[12,"1 hr"],[24,"2 hr"],[36,"3 hr"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.n})));
  const op=h("input",{type:"range",min:30,max:100,value:S.op,"aria-label":"Radar opacity",class:"rs-op"});
  const bmsel=h("select",{"aria-label":"Map style"},[["light-roads","Light map + roads"],["light","Light map"],["dark-roads","Dark map + roads"],["dark","Dark map"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.bm})));
  const wbtn=h("button",{class:"rs-tool","aria-pressed":String(S.warn),title:"NWS watches, warnings and advisories","aria-label":"Show NWS watches, warnings and advisories",text:"⚠"}),loc=h("button",{class:"rs-tool",title:"Find me and my nearest radar","aria-label":"Find me and my nearest radar",text:"◎"});
  const key=h("div",{class:"rs-key"}),wlist=h("div",{class:"rs-wlist"});let nlList=null;
  box.append(h("div",{class:"rscope"},[mapEl,
    h("div",{class:"rs-top"},[h("div",{class:"rs-id"},[title,when,loadEl]),prodBar,sw]),
    h("div",{class:"rs-tools"},[loc,wbtn]),info,wlist,
    h("div",{class:"rs-bottom"},[play,h("div",{class:"rs-tl"},[ticks,scrub]),h("div",{class:"rs-opts"},[bmsel,nsel,spd,h("label",{class:"rs-opl"},["Opacity",op])]),key])]));
  const map=_rmap=L.map(mapEl,{zoomSnap:.25,zoomControl:false,fadeAnimation:false,attributionControl:true,worldCopyJump:true,minZoom:3,maxZoom:13}).setView(S.center||[37.2,-77],S.zoom||7);
  // The scroll wheel scrolls the page until the map is clicked (or Ctrl/⌘ is held, or the radar is full screen),
  // so scrolling past the radar no longer zooms it out to the whole country.
  {map.scrollWheelZoom.disable();let armed=false,hintT=0;const hint=h("div",{class:"rs-wheelhint",hidden:true,text:"Click the map, or hold Ctrl while scrolling, to zoom"});mapEl.append(hint);
    const on=()=>{armed=true;map.scrollWheelZoom.enable()},off=()=>{if(document.body.classList.contains("rsfull"))return;armed=false;map.scrollWheelZoom.disable()};
    mapEl.addEventListener("pointerdown",on);mapEl.addEventListener("mouseleave",off);
    mapEl.addEventListener("wheel",e=>{if(armed||document.body.classList.contains("rsfull"))return;
      if(e.ctrlKey||e.metaKey){e.preventDefault();map.setZoomAround(map.mouseEventToContainerPoint(e),map.getZoom()+(e.deltaY<0?.5:-.5));return}
      hint.hidden=false;clearTimeout(hintT);hintT=setTimeout(()=>hint.hidden=true,1400)},{passive:false});
    let wasFull=false;new MutationObserver(()=>{const f=document.body.classList.contains("rsfull");if(f===wasFull)return;wasFull=f;if(f)on();else off()}).observe(document.body,{attributes:true,attributeFilter:["class"]})}
  L.control.zoom({position:"bottomright"}).addTo(map);
  // Esri's dark gray canvas: free, no key (CARTO's dark tiles started asking for one)
  const ESRI="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/";
  // Base map (light or dark gray), then the radar, then roads and highway shields, then state lines and city names on top.
  map.createPane("roads");map.getPane("roads").style.zIndex=440;map.getPane("roads").style.pointerEvents="none";
  map.createPane("labels");map.getPane("labels").style.zIndex=450;map.getPane("labels").style.pointerEvents="none";
  let bmLayers=[];
  function baseMap(){bmLayers.forEach(l=>map.removeLayer(l));const dark=S.bm.startsWith("dark"),roads=S.bm.endsWith("roads"),G=dark?"Dark":"Light";
    document.querySelector(".rscope")?.classList.toggle("rs-light",!dark);
    bmLayers=[L.tileLayer(ESRI+`World_${G}_Gray_Base/MapServer/tile/{z}/{y}/{x}`,{maxZoom:13,maxNativeZoom:16,zIndex:1,attribution:'Base map © <a href="https://www.esri.com/">Esri</a>, HERE, Garmin, © OpenStreetMap contributors · Radar: NWS via <a href="https://mesonet.agron.iastate.edu/">IEM</a> · Warnings: NWS'}),
      L.tileLayer(TILEC+"uscounties/{z}/{x}/{y}.png",{minZoom:6,maxZoom:13,maxNativeZoom:10,pane:"roads",opacity:dark?.35:.3}),
      ...(roads?[L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}",{maxZoom:13,maxNativeZoom:16,pane:"roads",opacity:dark?.55:.8})]:[]),
      L.tileLayer(ESRI+`World_${G}_Gray_Reference/MapServer/tile/{z}/{y}/{x}`,{maxZoom:13,maxNativeZoom:16,pane:"labels"})];
    bmLayers.forEach(l=>l.addTo(map))}
  baseMap();bmsel.onchange=()=>{S.bm=bmsel.value;save();baseMap()};
  map.createPane("zones");map.getPane("zones").style.zIndex=455;
  map.createPane("warn");map.getPane("warn").style.zIndex=460;
  map.createPane("sites");map.getPane("sites").style.zIndex=470;
  let layers=[],timer=null,ring=null,siteLayer=L.layerGroup().addTo(map),warnLayer=L.layerGroup({pane:"warn"}),zoneLayer=L.layerGroup({pane:"zones"}),me=null;
  // Warning shapes on one canvas each instead of hundreds of SVG paths: SVG redraws every county outline on every pan and zoom.
  const zoneR=L.canvas({pane:"zones",padding:.3}),warnR=L.canvas({pane:"warn",padding:.3});
  const TOUCH=matchMedia("(pointer:coarse)").matches||"ontouchstart" in window;
  const P=()=>PRODS.find(p=>p[0]===S.prod)||PRODS[0],single=()=>!["MOSAIC","HRRR","PTYPE"].includes(S.prod);
  const site=()=>S.sites.find(s=>s.id===S.site)||{id:S.site,name:"",lat:37.2,lon:-77};
  const icao=s=>s.id.length>3?s.id:((s.lat>50||s.lon<-140)?"P":(s.lat<20&&s.lon>-70)?"T":"K")+s.id;   // KAKQ, PAHG, TJUA
  const fmtT=d=>d.toLocaleString([],d-Date.now()>5*864e5?{weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}:{weekday:"short",hour:"numeric",minute:"2-digit"});   // a week-long river flood warning shows its date too
  const ago=d=>{const m=Math.round((Date.now()-d)/6e4);return m<1?"just now":m<60?m+" min ago":Math.floor(m/60)+" h "+m%60+" min ago"};
  let avail=null;   // products this radar has right now (IEM); null = not known yet, show the basics
  const shown=()=>{const ok=k=>["MOSAIC","HRRR","PTYPE","N0B"].includes(k)||(avail?avail.includes(k):["N0U","N0S"].includes(k));
    const L2=PRODS.filter(p=>ok(p[0]));return L2.filter((p,i)=>!(p[0]==="N0G"&&L2.some(q=>q[0]==="N0U")))};   // one "Velocity" button
  async function products(){try{const j=await fetch(`${IEM}/json/radar.py?operation=products&radar=${S.site}&start=${iso(new Date(Date.now()-36e5))}`).then(r=>r.json());
      if(_rmap!==map)return;avail=(Array.isArray(j)?j:(j.products||[])).map(p=>p.id);if(single()&&!avail.includes(S.prod)&&S.prod!=="N0B"){S.prod=avail.includes("N0U")&&P()[2]==="vel"?"N0U":avail.includes("N0S")&&P()[2]==="vel"?"N0S":"N0B";load()}drawProds()}catch(e){}}
  function drawProds(){prodBar.replaceChildren(...shown().map(([k,n])=>h("button",{text:n,"aria-pressed":String(k===S.prod),onclick(){S.prod=k;save();drawProds();load()}})))}
  function drawKey(){const t=P()[2],v=t==="vel";
    if(t==="ptype"){const bar=(ty,n)=>{const R=PT_RAMP[ty],lo=R[0][0],hi=R[R.length-1][0];return h("span",{class:"ptbar"},[h("b",{text:n}),h("i",{style:`background:linear-gradient(90deg,${R.map(([v,c])=>`rgb(${c.map(Math.round).join(",")}) ${Math.round((v-lo)/(hi-lo)*100)}%`).join(",")})`})])};
      key.replaceChildren(bar(2,"Snow"),bar(3,"Mix"),bar(4,"Ice"),bar(1,"Rain"));return}
    if(t==="cc"||t==="zdr"){key.replaceChildren(h("span",{text:t==="cc"?"CC 0.2–1.0":"ZDR dB"}),h("em",{text:t==="cc"?"low values inside a hook echo can mean tornado debris":"big positive values: large drops; near 0: hail or snow"}));return}
    key.replaceChildren(h("span",{text:v?"kt":"dBZ"}),...(v?velKey:reflKey).map(([x,c])=>h("i",{style:`background:${c}`,title:x+(v?" kt":" dBZ"),text:v?(x%20?"":String(Math.abs(x))):(x%10?"":String(x))})),...(v?[h("em",{text:"green toward · red away"})]:[]));
    // words under the reflectivity colours: roughly light rain from 20 dBZ, moderate 30, heavy 45, hail possible 60+
    if(!v){const lab=h("div",{class:"rkeyw"},[["Light",20],["Moderate",30],["Heavy",45],["Hail possible",60]].map(([w,x])=>{const i=reflKey.findIndex(([y])=>y>=x);return h("span",{class:"rkw",text:w,"data-x":i<0?reflKey.length-1:i})}));
      key.append(lab);requestAnimationFrame(()=>{const cells=key.querySelectorAll("i"),kr=key.getBoundingClientRect();lab.querySelectorAll(".rkw").forEach(sp=>{const c=cells[+sp.dataset.x];if(c){sp.style.left=Math.max(0,Math.min(c.getBoundingClientRect().left-kr.left,kr.width-sp.offsetWidth-14))+"px"}})})}}
  function head(){const s=site();if(single()){title.replaceChildren(h("b",{text:icao(s)}),h("span",{text:" "+(s.name||"")}))}else title.replaceChildren(h("b",{text:S.prod==="HRRR"?"Future radar":"United States"}),h("span",{text:S.prod==="HRRR"?" HRRR model forecast":S.prod==="PTYPE"?" rain, snow and ice":" NEXRAD mosaic"}))}
  // Frames swap by opacity only (each frame is its own GPU layer, so a swap costs nothing and the loop can run fast and
  // smooth); the old frame fades out over a few hundredths of a second. While you pan or zoom, frames not on screen are
  // taken off the page so the map moves one layer instead of 12.
  function show(k){S.i=k;scrub.value=k;layers.forEach((l,j)=>{const on=j===k;l.setOpacity(on?S.op/100:0);const c=l.getContainer&&l.getContainer();
      if(c){c.style.display=on||!moving?"":"none";c.style.transition=on?"none":"opacity 90ms linear";c.style.willChange="opacity"}});const f=S.frames[k];if(!f)return;
    if(layers.length&&layers.every(l=>l._bad)){loadEl.textContent="";when.textContent="Radar isn't loading right now. A blank map doesn't mean clear skies.";return}
    const nr=layers.filter(l=>l._ok).length;loadEl.textContent=nr<layers.length?`Loading ${nr}/${layers.length}`:"";
    [...ticks.children].forEach((t,j)=>t.classList.toggle("on",j===k));
    when.textContent=S.prod==="HRRR"?`${f.label} · ${fmtT(f.t)}`:`${fmtT(f.t)} · ${ago(f.t)}`+(k===S.frames.length-1&&S.prod!=="HRRR"?" · latest":"")}
  // ~8 frames a second at 1× (16 at 2×); frames still downloading are skipped so the loop never flashes blank, and it pauses while you pan or zoom
  let moving=false;
  function tick(){if(!S.frames.length)return;let n=S.i;
    for(let k=1;k<=S.frames.length;k++){const j=(S.i+k)%S.frames.length;if(layers[j]&&layers[j]._ok){n=j;break}}
    if(!moving)show(n);timer=setTimeout(tick,(n===S.frames.length-1?1200:125)/S.speed)}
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
    if(S.prod==="PTYPE"){                 // NEXRAD mosaic (IEM, every 5 min) coloured by Environment Canada's precipitation type
      let last=Math.floor((Date.now()-12*6e4)/36e4)*36e4;
      try{const x=await fetch(`${GEOMET}?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetCapabilities&LAYER=Radar_1km_SfcPrecipType`).then(r=>r.text());const m=x.match(/Radar_1km_SfcPrecipType<\/Name>[\s\S]*?default="([^"]+)"/);if(m)last=Date.parse(m[1])}catch(e){}
      const now=Math.floor(Date.now()/3e5)*3e5,n=Math.min(S.n,12),ms=Array.from({length:n},(_,k)=>(n-1-k)*5);
      return ms.map(m=>{const t=new Date(now-m*6e4),et=new Date(Math.min(last,Math.round(t/18e5)*18e5));return{wms:true,key:"pt"+t.toISOString(),refl:`${TILE}nexrad-n0q-900913${m?"-m"+String(m).padStart(2,"0")+"m":""}/{z}/{x}/{y}.png?t=${now}`,time:et.toISOString().slice(0,19)+"Z",t}})}
    if(S.prod==="MOSAIC"){const now=Math.floor(Date.now()/3e5)*3e5,n=Math.min(S.n,11),ms=Array.from({length:n},(_,k)=>(n-1-k)*5);
      return ms.map(m=>({url:`${TILE}nexrad-n0q-900913${m?"-m"+String(m).padStart(2,"0")+"m":""}/{z}/{x}/{y}.png?t=${now}`,t:new Date(now-m*6e4)}))}
    const end=new Date(),start=new Date(Date.now()-(S.n*5+15)*6e4);
    try{const j=await fetch(`${IEM}/json/radar.py?operation=list&radar=${S.site}&product=${S.prod}&start=${iso(start)}&end=${iso(end)}`).then(r=>r.json());
      const sc=(j.scans||[]).slice(-S.n);
      if(sc.length)return sc.map(s=>({url:`${TILEC}ridge::${S.site}-${S.prod}-${stamp(s.ts)}/{z}/{x}/{y}.png`,t:new Date(s.ts)}))}catch(e){}
    return [{url:`${TILE}ridge::${S.site}-${S.prod}-0/{z}/{x}/{y}.png?t=${Math.floor(Date.now()/12e4)}`,t:new Date(),latestOnly:true}]}
  async function load(keep){
    const g=++gen;head();drawKey();const fr=await frameList();if(g!==gen||_rmap!==map)return;
    const K=f=>f.key||f.url;
    if(keep&&fr.length&&S.frames.length&&K(fr[fr.length-1])===K(S.frames[S.frames.length-1]))return;     // nothing new
    const old=layers,byUrl=new Map(old.map(l=>[l._key||l._url,l]));S.frames=fr;
    layers=fr.map(f=>{if(byUrl.has(K(f))){const l=byUrl.get(K(f));byUrl.delete(K(f));return l}   // already downloaded: keep it
      const o={opacity:0,zIndex:300,maxZoom:13,maxNativeZoom:S.prod==="HRRR"||S.prod==="MOSAIC"?8:11,className:"rs-radar",keepBuffer:1,updateWhenZooming:false};
      const l=f.wms?new PtypeLayer({...o,maxNativeZoom:7,refl:f.refl,time:f.time,attribution:'Radar: NWS NEXRAD via IEM · Precipitation type: <a href="https://eccc-msc.github.io/open-data/">Environment and Climate Change Canada</a> (Open Government Licence – Canada)'}):L.tileLayer(f.url,o);l._key=K(f);
      l.on("loading",()=>{l._ok=false;l._got=l._err=0});l.on("tileload",()=>{l._got=(l._got||0)+1});l.on("tileerror",()=>{l._err=(l._err||0)+1});
      l.on("load",()=>{l._ok=true;l._bad=!!l._err&&!l._got;if(!S.playing)show(S.i);if(l._next){const n=l._next;l._next=null;n.addTo(map)}});
      return f.wms?l:l.addTo(map)});
    // Rain / Snow / Ice: the newest frame loads first and shows right away, then each older one in turn (all 12 at once
    // made every frame wait on the others)
    const pend=layers.filter(l=>l instanceof PtypeLayer&&!map.hasLayer(l)).reverse();
    pend.forEach((l,k)=>{l._next=pend[k+1]||null});if(pend.length){pend[0].addTo(map);setTimeout(()=>pend.forEach(l=>{if(!map.hasLayer(l)){l._next=null;l.addTo(map)}}),20000)}
    setTimeout(()=>byUrl.forEach(l=>map.removeLayer(l)),900);
    scrub.max=Math.max(0,fr.length-1);ticks.replaceChildren(...fr.map(()=>h("i")));
    show(S.prod==="HRRR"?0:fr.length-1);setPlay(fr.length>1&&S.playing);
    if(fr.length===1&&fr[0].latestOnly&&!layers[0]._bad)when.textContent="Latest scan · this product has no loop here";
    drawRing()}
  function drawRing(){if(ring){map.removeLayer(ring);ring=null}if(!single())return;const s=site();ring=L.circle([s.lat,s.lon],{radius:230e3,color:"#ffffff",weight:1,opacity:.25,fill:false,dashArray:"4 6",interactive:false}).addTo(map)}
  function pick(id,fly){S.site=id;save();drawSites();if(!single()){S.prod="N0B";drawProds()}avail=null;products();load();const s=site();if(fly)map.flyTo([s.lat,s.lon],Math.max(map.getZoom(),7.5),{duration:.8})}
  // the dots are ~10 px and a fingertip ~40, so each dot gets an invisible, larger ring that also takes the tap
  // (phones could only pick a radar by a near-perfect tap). Rings go in first so every dot sits on top of them.
  function drawSites(){siteLayer.clearLayers();const go=s=>e=>{L.DomEvent.stop(e);pick(s.id,false)},dots={};
    S.sites.forEach(s=>{const hit=L.circleMarker([s.lat,s.lon],{pane:"sites",radius:TOUCH?20:10,stroke:false,fill:true,fillOpacity:0,bubblingMouseEvents:false});
      hit.on("click",go(s));hit.on("mouseover",()=>dots[s.id]?.openTooltip());hit.on("mouseout",()=>dots[s.id]?.closeTooltip());siteLayer.addLayer(hit)});
    S.sites.forEach(s=>{const on=s.id===S.site;
      const m=L.circleMarker([s.lat,s.lon],{pane:"sites",radius:on?(TOUCH?8:7):(TOUCH?5.5:4.5),color:on?"#f2b230":"#cfd8e3",weight:on?3:1.5,fillColor:on?"#f2b230":"#1b2633",fillOpacity:1,bubblingMouseEvents:false});
      m.bindTooltip(`${icao(s)} · ${s.name}`,{direction:"top",offset:[0,-6]});m.on("click",go(s));dots[s.id]=m;siteLayer.addLayer(m)})}
  async function sites(){try{const j=await fetch(`${IEM}/json/radar.py?operation=available&start=${iso(new Date())}`).then(r=>r.json());
      if(_rmap!==map)return;S.sites=(j.radars||[]).filter(r=>r.type==="NEXRAD").map(r=>({id:r.id,name:r.name,lat:r.lat,lon:r.lon}));drawSites();head();drawRing()}catch(e){}}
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
  // What could be checked: a feed that failed must never read as "no warnings". null = still checking.
  let wst=null;
  async function warnings(){if(!S.warn){map.removeLayer(warnLayer);map.removeLayer(zoneLayer);wlist.hidden=true;return}
    const cnt={},col={},put=(e,c)=>{cnt[e]=(cnt[e]||0)+1;col[e]=c};
    const [sb,wz]=await Promise.all([
      // storm-based warnings: IEM's live copy first (weather.gov refuses some browsers), weather.gov as the backup
      fetch(IEM+"/geojson/sbw.geojson?t="+Math.floor(Date.now()/60000)).then(r=>{if(!r.ok)throw 0;return r.json()}).then(g=>({features:(g.features||[]).filter(f=>f.geometry&&Date.parse(f.properties.expire_utc||f.properties.expire)>Date.now()&&WARN.some(w=>w[0]===f.properties.ps)).map(f=>{const p=f.properties;
        return{type:"Feature",geometry:f.geometry,properties:{event:p.ps,areaDesc:"NWS "+p.wfo,ends:p.expire_utc||p.expire,_pid:p.product_id,parameters:{...(p.hailtag?{maxHailSize:[p.hailtag]}:{}),...(p.windtag?{maxWindGust:[p.windtag+" mph"]}:{})}}}})}))
        .catch(()=>fetch("https://api.weather.gov/alerts/active?status=actual&event="+encodeURIComponent(WARN.map(w=>w[0]).join(",")),{headers:{Accept:"application/geo+json"}}).then(r=>{if(!r.ok)throw 0;return r.json()})).catch(()=>null),
      fetch("data/wawa.json?t="+Math.floor(Date.now()/600000)).then(r=>{if(!r.ok)throw 0;return r.json()}).then(j=>j.t&&!j.down?j:null).catch(()=>null)]);
    if(_rmap!==map)return;
    const wt=wz?Date.parse(wz.t.replace(" UTC","Z").replace(" ","T")):0;wst={ok:!!(sb&&wz),old:wt&&Date.now()-wt>90*6e4?wt:0};
    if(wz)wz.features=(wz.features||[]).filter(f=>!(Date.parse(f.properties.x)<Date.now()));
    if(wz){zoneLayer.clearLayers();
      (wz.features||[]).slice().sort((a,b)=>sigRank(b.properties.ps)-sigRank(a.properties.ps)).forEach(f=>{const p=f.properties,sig=(p.ps||"").split(".")[1],c=p.c||"#aaa";put(p.e,c);
        L.geoJSON(f,{pane:"zones",renderer:zoneR,smoothFactor:1.5,style:{color:c,weight:sig==="A"?2.4:1.4,dashArray:sig==="A"?"6 5":null,fillColor:c,fillOpacity:sig==="W"?.16:sig==="Y"?.08:0,opacity:.9}})
          .bindPopup(()=>popup(p.e,`${p.u.length} ${p.u.length===1?"county or zone":"counties/zones"} · NWS ${p.wfo}`,p.x,
            async()=>{if(p.id!=null)try{const st=await fetch(IEM+"/api/1/vtec/events_status.json").then(r=>r.json()),[ph,sg]=(p.ps||"").split(".");
                const s=(st.data||[]).find(x=>x.wfo===p.wfo&&x.eventid===p.id&&x.phenomena===ph&&x.significance===sg);
                if(s&&s.last_product_id)return{headline:"",description:cleanProduct(await iemText(s.last_product_id))}}catch(e){}
              const j=await fetch("https://api.weather.gov/alerts/active?zone="+encodeURIComponent(p.u[0]),{headers:{Accept:"application/geo+json"}}).then(r=>r.json());
              return(j.features||[]).find(a=>a.properties.event===p.e)||null}),{maxWidth:340}).addTo(zoneLayer)});
      zoneLayer.addTo(map)}
    if(sb){warnLayer.clearLayers();const fs=(sb.features||[]).filter(f=>f.geometry);
      fs.forEach(f=>{const c=(WARN.find(w=>w[0]===f.properties.event)||[0,"#fff"])[1];put(f.properties.event,c);
        L.geoJSON(f,{pane:"warn",renderer:warnR,smoothFactor:1.5,style:{color:c,weight:2.5,fillOpacity:.08,fillColor:c}}).bindPopup(()=>{const p=f.properties;
          return popup(p.event,p.areaDesc,p.ends||p.expires,async()=>p._pid?{headline:"",description:cleanProduct(await iemText(p._pid))}:f,[...(p.parameters&&p.parameters.maxHailSize?[h("div",{text:"Hail up to "+p.parameters.maxHailSize[0]+" in"})]:[]),...(p.parameters&&p.parameters.maxWindGust?[h("div",{text:"Gusts to "+p.parameters.maxWindGust[0]})]:[])])},{maxWidth:340}).addTo(warnLayer)});
      warnLayer.addTo(map)}
    const top=Object.entries(cnt).sort((a,b)=>sigRank(/Watch/.test(a[0])?"x.A":/Advisory/.test(a[0])?"x.Y":"x.W")-sigRank(/Watch/.test(b[0])?"x.A":/Advisory/.test(b[0])?"x.Y":"x.W")||b[1]-a[1]);
    wlist.hidden=!top.length;wlist.replaceChildren(...top.slice(0,6).map(([e,n])=>h("span",{},[h("i",{style:"background:"+col[e]}),`${n} ${e}`])),...(top.length>6?[h("span",{text:`+${top.length-6} more`})]:[]));if(nlList)nlList()}
  // New look: a full-screen button, and a "Warnings in view" list beside the map
  {
    const FSI='<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>';
    const fsb=h("button",{class:"rs-tool rs-fs",title:"Full screen","aria-label":"Full screen","aria-pressed":"false"});fsb.innerHTML=FSI;
    const setFs=on=>{document.body.classList.toggle("rsfull",on);fsb.setAttribute("aria-pressed",String(on));fsb.title=on?"Exit full screen":"Full screen";fsb.setAttribute("aria-label",fsb.title);setTimeout(()=>map.invalidateSize(),60)};
    fsb.onclick=()=>setFs(!document.body.classList.contains("rsfull"));
    document.addEventListener("keydown",e=>{if(e.key==="Escape"&&document.body.classList.contains("rsfull"))setFs(false)});
    box.querySelector(".rs-tools").append(fsb);
    const lst=h("div",{class:"nl-wl"}),side=h("aside",{class:"nl-rside"},[h("div",{class:"nl-rcard"},[h("div",{class:"nl-rh"},[h("h2",{text:"Warnings in view"}),h("small",{class:"nl-rn"})]),lst]),
      h("p",{class:"nl-rsrc",text:"Radar from the NWS NEXRAD network via Iowa Environmental Mesonet. Warnings from the National Weather Service. Tap one to read the statement."})]);
    box.classList.add("nl-rbox");box.append(side);
    // Final mockup: title row with Radar/Satellite and the products above the map, map style on the map, color key and source under it
    const scopeEl=box.querySelector(".rscope"),src=side.querySelector(".nl-rsrc");
    box.before(h("div",{class:"nl-rtitle"},[h("h1",{text:"Radar"}),sw,prodBar]));
    box.querySelector(".rs-id").after(h("div",{class:"nl-bm"},[bmsel]));
    scopeEl.after(h("div",{class:"nl-rbelow"},[key,src]));
    if(document.documentElement.classList.contains("phone")){const o=document.querySelector(".rs-opts");if(o){o.classList.add("nl-ropts");scopeEl.after(o)}}   // phone: loop, speed and opacity as a row under the map
    // right now near you (the town picked on My Forecast)
    const nowC=h("div",{class:"nl-rcard nl-rnow"},[h("h2",{text:"Right now near you"}),h("p",{class:"nl-wnone",text:"Loading…"})]);side.prepend(nowC);
    (async()=>{try{const a=typeof myTown==="function"?myTown():null;if(!a){nowC.querySelector("p").textContent="Pick your town on My Forecast to see it here.";return}
      const o=await nwsObs(a),F=c=>c==null?null:Math.round(c*9/5+32),t=F(o.temperature.value),w=o.windSpeed.value==null?null:Math.round(o.windSpeed.value/1.609),d=o.windDirection.value,tx=(o.textDescription||"").toLowerCase();
      const ic=/snow|flurr/.test(tx)?"🌨️":/thunder/.test(tx)?"⛈️":/rain|drizzle|shower/.test(tx)?"🌧️":/fog|mist|haze/.test(tx)?"🌫️":/overcast|cloudy/.test(tx)?(/partly|mostly clear/.test(tx)?"⛅":"☁️"):(a.lat!=null&&typeof sunUp==="function"&&!sunUp(a.lat,a.lon)?"🌙":"☀️");
      nowC.replaceChildren(h("h2",{text:"Right now near you"}),h("div",{class:"nl-rnowb"},[h("span",{class:"nl-rnowi",text:ic}),h("b",{text:t==null?"–":t+"°"}),h("div",{},[h("span",{text:o.textDescription||""}),h("span",{text:w==null?"":w<1?"Calm":`${d==null?"":["N","NE","E","SE","S","SW","W","NW"][Math.round(d/45)%8]+" "}${w} mph`})])]),
        h("small",{class:"nl-rwhere",text:a.n}))}catch(e){nowC.querySelector("p").textContent="Current conditions aren't available right now."}})();
    nlList=()=>{const B=map.getBounds(),items=[];
      [[warnLayer,0],[zoneLayer,1]].forEach(([grp,z])=>{if(!map.hasLayer(grp))return;grp.eachLayer(g=>{let b;try{b=g.getBounds()}catch(e){return}if(!b.isValid()||!B.intersects(b))return;
        const f=(g.getLayers&&g.getLayers()[0]||{}).feature;if(!f)return;const p=f.properties;
        const ev=z?p.e:p.event,c=z?(p.c||"#aaa"):((WARN.find(w=>w[0]===p.event)||[0,"#888"])[1]),until=z?p.x:(p.ends||p.expires),area=z?`${(p.u||[]).length} ${(p.u||[]).length===1?"county or zone":"counties/zones"} · NWS ${p.wfo}`:p.areaDesc;
        items.push({ev,c,until,area,g,b,r:z?sigRank(p.ps):-1})})});
      items.sort((a,b)=>a.r-b.r);
      side.querySelector(".nl-rn").textContent=items.length?items.length+" active":"";
      const wgov=t=>h("p",{class:"nl-wnone nl-wdown"},[t+" ",h("a",{href:"https://www.weather.gov/",target:"_blank",rel:"noopener",text:"Check weather.gov"})]);
      const wnote=!S.warn||!wst?null:!wst.ok?wgov("Some or all warnings can't be checked right now, so this list may be missing some."):wst.old?wgov(`County and zone alerts are from ${fmtT(new Date(wst.old))}. Newer ones may be missing.`):null;
      lst.replaceChildren(...(wnote?[wnote]:[]),...(items.length?items.slice(0,8).map(it=>h("button",{class:"nl-w",style:"--wc:"+it.c,onclick(){map.fitBounds(it.b,{maxZoom:9});it.g.openPopup(it.b.getCenter())}},[
          h("span",{class:"nl-wd",style:"background:"+it.c}),h("b",{text:it.ev}),h("small",{text:[it.area,it.until&&Date.parse(it.until)>Date.now()?"until "+fmtT(new Date(it.until)):""].filter(Boolean).join(" · ")}),h("em",{text:"Read the statement ›"})])):
        wnote?[]:[h("p",{class:"nl-wnone",text:S.warn?(wst?"No watches or warnings in this part of the map right now.":"Checking for warnings…"):"Warnings are turned off (the ⚠ button on the map)."})]),
        ...(items.length>8?[h("small",{class:"nl-wmore",text:`+${items.length-8} more on the map`})]:[]))};
    map.on("moveend",()=>nlList())}
  wbtn.onclick=()=>{S.warn=!S.warn;wbtn.setAttribute("aria-pressed",String(S.warn));save();warnings()};
  // tap anywhere: where that is relative to the radar
  map.on("click",e=>{if(!single()){info.hidden=true;return}const s=site(),R=3958.8,r=Math.PI/180,la1=s.lat*r,la2=e.latlng.lat*r,dl=(e.latlng.lng-s.lon)*r;
    const d=2*R*Math.asin(Math.sqrt(Math.sin((la2-la1)/2)**2+Math.cos(la1)*Math.cos(la2)*Math.sin(dl/2)**2)),b=(Math.atan2(Math.sin(dl)*Math.cos(la2),Math.cos(la1)*Math.sin(la2)-Math.sin(la1)*Math.cos(la2)*Math.cos(dl))/r+360)%360;
    info.hidden=false;info.textContent=`${e.latlng.lat.toFixed(3)}°, ${e.latlng.lng.toFixed(3)}° · ${d.toFixed(1)} mi ${["N","NE","E","SE","S","SW","W","NW"][Math.round(b/45)%8]} of ${icao(s)}`+(d>143?" (beyond this radar's range; pick a closer one)":"")});
  loc.onclick=()=>{if(!navigator.geolocation)return;loc.classList.add("busy");navigator.geolocation.getCurrentPosition(p=>{loc.classList.remove("busy");const{latitude:la,longitude:lo}=p.coords;
      if(me)map.removeLayer(me);me=L.circleMarker([la,lo],{pane:"sites",radius:6,color:"#fff",weight:2,fillColor:"#2f8cff",fillOpacity:1}).addTo(map);
      let best=null,bd=1e9;S.sites.forEach(s=>{const d=(s.lat-la)**2+((s.lon-lo)*Math.cos(la*Math.PI/180))**2;if(d<bd){bd=d;best=s}});
      if(best){S.site=best.id;if(!single())S.prod="N0B";avail=null;products();drawProds();drawSites();load()}map.flyTo([la,lo],9,{duration:.8});save()},()=>loc.classList.remove("busy"),{timeout:10000})};
  map.on("movestart zoomstart",()=>{moving=true;layers.forEach((l,j)=>{const c=l.getContainer&&l.getContainer();if(c&&j!==S.i)c.style.display="none"})});
  map.on("moveend",()=>{moving=false;save();show(S.i)});
  drawProds();drawKey();head();sites();products();load();warnings();
  const iv=setInterval(()=>{if(!mapEl.isConnected){clearInterval(iv);return}if(!document.hidden){load(true);warnings()}},120000);
}

// ---------- GOES-19 (GOES-East) satellite
function satellite(box){
  let band="GEOCOLOR",sect="CONUS";
  const bsel=h("select",{"aria-label":"Satellite channel"},BANDS.map(([k,n])=>h("option",{value:k,text:n}))),ssel=h("select",{"aria-label":"Sector"},SECT.map(([k,n])=>h("option",{value:k,text:n})));
  const img=h("img",{class:"rimg sat",alt:"GOES-19 loop"}),hi=h("a",{target:"_blank",rel:"noopener",text:"Latest full-resolution image ↗"}),note=h("span");
  const bust=()=>"?t="+Math.floor(Date.now()/300000);
  const set=()=>{band=(BANDS.find(b=>b[0]===bsel.value)||BANDS[0])[0];sect=(SECT.find(s=>s[0]===ssel.value)||SECT[0])[0];   // only known channel/sector names go into image addresses
    const c=sect==="CONUS";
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
