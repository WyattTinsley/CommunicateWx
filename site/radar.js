
const STAR="https://cdn.star.nesdis.noaa.gov/";
const BANDS=[["GEOCOLOR","GeoColor (true color by day)"],["02","Visible"],["13","Infrared (clean longwave)"],["08","Water Vapor (upper level)"],["AirMass","Air Mass"],["Sandwich","Sandwich (storm tops)"]];
// Views: [name, satellite, code, picture size, minutes between pictures, minute the first one lands on, group]. East sees the eastern two thirds of the country, West the Pacific side.
const SECT=[["CONUS","United States",19,"1250x750",5,1,"Whole country"],["pnw","Northwest",18,"1200x1200",5,1,"West"],["psw","Southwest",18,"1200x1200",5,1,"West"],["nr","Northern Rockies",19,"1200x1200",5,1,"West"],["sr","Southern Rockies",19,"1200x1200",5,1,"West"],
  ["umv","Upper Mississippi Valley",19,"1200x1200",5,1,"Central"],["cgl","Great Lakes",19,"1200x1200",5,1,"Central"],["sp","Southern Plains",19,"1200x1200",5,1,"Central"],["smv","Southern Mississippi Valley",19,"1200x1200",5,1,"Central"],
  ["ne","Northeast",19,"1200x1200",5,1,"East"],["se","Southeast",19,"1200x1200",5,1,"East"],["ak","Alaska",18,"1000x1000",10,0,"Alaska and Hawaii"],["hi","Hawaii",18,"1200x1200",10,0,"Alaska and Hawaii"]];


/* RadarScope-style radar. "US radar" is NOAA MRMS drawn by smooth.js, with the Iowa State mosaic as its backup: a full-screen dark map; every NEXRAD site as a dot; tap one for that radar's own data
   (Iowa Environmental Mesonet single-site Level III tiles), loops of the last hour of scans, NWS warning polygons,
   national mosaic and HRRR future radar. */
const IEM="https://iem.weather.im",TILE=IEM+"/cache/tile.py/1.0.0/",TILEC=IEM+"/c/tile.py/1.0.0/";
// The 256-colour table of the Iowa State radar tiles, -32 dBZ up in half steps
const N0Q_HEX="85718f85728f86738d87758b87768b887789897987897a878a7b858b7d848b7e848c7f828d81808d82808e837e8f847c8f857c90877b918879918979928b77938d759691539894579b975b9d9a60a09d64a3a068a5a36da8a671aaa976adac7ab0af7eb2b283b7b88cbabb90bdbe94bfc199c2c49dc4c7a2c7caa6cacdaaccd0afd2d4b4cfd2b4c9ccb4c6c9b4c3c7b4c0c4b4bdc1b4b9beb4b6bbb4b3b9b4b0b6b4adb3b4aab0b4a4abb4a0a8b49da5b49aa2b497a0b4949db4919ab4949bb59098b48c95b38892b2808cb07c89af7886ae7483ac7080ab6c7daa6779a96376a85f73a75b70a6576da44f67a24b64a14761a0435e9f415b9e4361a24568a6486faa4a76ae4d7db24f84b6518bbb5699c3599fc75ba6cb5eadcf60b4d462bbd865c2dc67c9e06ad0e46fd6e868d6d759d6b352d6a24bd69043d67e3cd66d35d65b11d51811d11710cd1710c81610c4160fbc150fb7140eb3140eaf130eab130da6120da2120d9e110c99110c95100c91100b880f0b840e0a800e0a7c0d0a770d09730c096f0c096b0b08660b08620a095e09327308467d085b88076f9207849d0698a806adb205c1bd05d6c704ead204ffe200ffd800ffd300ffce00ffc900ffc400ffc000ffbb00ffb600ffb100ffac00ffa700ffa200ff9900ff9400ff8f00ff8a00ff8500ff8000ff0000f80000f10000ea0000e30000d50000cd0000c60000bf0000b80000b10000aa0000a300009b00009400008d00007f0000780000710000fffffffff5ffffeaffffdfffffd4ffffc9ffffbeffffb3ffff9dffff92ffff75fffc6bfdf960faf656f7f34bf4f040f1ed36efea2bece720e9e10be3b200ffac00fca400f79b00f49300ef8800ea8300e87900e27200dd6900db05ecf005ebf005eaf005dde005dce005dbe005cdd005ccd004bdc004bcc004bbc004aeb004adb0049ea0049da0049ca0038e90038d90038c90037e80037d80036f70036e70036d70025f60025e60024f50024e50024d50023f40023e40023d40013030012f30012020011f20011e203a67b53a66b53a65b53a64b53a63b53a62b5";
// The color key is built from the same table the tiles are drawn with, so the key and the map can't drift apart.
const n0q=dbz=>"#"+N0Q_HEX.substr((dbz+32)*2*6,6);
const reflKey=[5,10,15,20,25,30,35,40,45,50,55,60,65,70,75].map(d=>[d,n0q(d)]);
// Radar tiles with the weakest echoes (under 5 dBZ, mostly clutter, bugs and birds) left out. Expert view can turn them back on.
const WEAK=(()=>{const s=new Set();for(let i=0;i<(5+32)*2;i++)s.add(parseInt(N0Q_HEX.substr(i*6,6),16));return s})();
const ReflLayer=L.TileLayer.extend({
  createTile(co,done){const cv=document.createElement("canvas"),im=new Image();cv.width=cv.height=256;im.crossOrigin="anonymous";
    im.onload=()=>{try{const x=cv.getContext("2d",{willReadFrequently:true});x.drawImage(im,0,0,256,256);const D=x.getImageData(0,0,256,256),d=D.data;let cut=false;
        for(let p=0;p<d.length;p+=4)if(d[p+3]&&WEAK.has((d[p]<<16)|(d[p+1]<<8)|d[p+2])){d[p+3]=0;cut=true}
        if(cut)x.putImageData(D,0,0)}catch(e){}done(null,cv)};
    const u=this.getTileUrl(co);let n=0;im.onerror=e=>{if(n>2||!this._map)done(e,cv);else setTimeout(()=>{im.src=u},500*2**n++)};im.src=u;return cv}});

// NWS forecast offices by code, so a warning reads "NWS Flagstaff" instead of "NWS FGZ"
const WFO={"ABQ":"Albuquerque","ABR":"Aberdeen","AKQ":"Wakefield","ALY":"Albany","AMA":"Amarillo","APX":"Gaylord","ARX":"La Crosse","BGM":"Binghamton","BIS":"Bismarck","BMX":"Birmingham","BOI":"Boise","BOU":"Denver","BOX":"Boston","BRO":"Brownsville","BTV":"Burlington","BUF":"Buffalo","BYZ":"Billings","CAE":"Columbia","CAR":"Caribou","CHS":"Charleston SC","CLE":"Cleveland","CRP":"Corpus Christi","CTP":"State College","CYS":"Cheyenne","DDC":"Dodge City","DLH":"Duluth","DMX":"Des Moines","DTX":"Detroit","DVN":"Quad Cities","EAX":"Kansas City","EKA":"Eureka","EPZ":"El Paso","EWX":"Austin-San Antonio","FFC":"Peachtree City","FGF":"Grand Forks","FGZ":"Flagstaff","FSD":"Sioux Falls","FWD":"Dallas-Fort Worth","GGW":"Glasgow","GID":"Hastings","GJT":"Grand Junction","GLD":"Goodland","GRB":"Green Bay","GRR":"Grand Rapids","GSP":"Greenville-Spartanburg","GYX":"Portland ME","HGX":"Houston-Galveston","HNX":"San Joaquin Valley","HUN":"Huntsville","ICT":"Wichita","ILM":"Wilmington NC","ILN":"Wilmington OH","ILX":"Lincoln","IND":"Indianapolis","IWX":"Northern Indiana","JAN":"Jackson MS","JAX":"Jacksonville","JKL":"Jackson KY","KEY":"Key West","LBF":"North Platte","LCH":"Lake Charles","LIX":"New Orleans","LKN":"Elko","LMK":"Louisville","LOT":"Chicago","LOX":"Los Angeles","LSX":"St. Louis","LUB":"Lubbock","LWX":"Baltimore-Washington","LZK":"Little Rock","MAF":"Midland-Odessa","MEG":"Memphis","MFL":"Miami","MFR":"Medford","MHX":"Morehead City","MKX":"Milwaukee","MLB":"Melbourne","MOB":"Mobile","MPX":"Twin Cities","MQT":"Marquette","MRX":"Morristown","MSO":"Missoula","MTR":"San Francisco","OAX":"Omaha","OHX":"Nashville","OKX":"New York","OTX":"Spokane","OUN":"Norman","AFC":"Anchorage","AFG":"Fairbanks","PAH":"Paducah","AJK":"Juneau","PBZ":"Pittsburgh","PDT":"Pendleton","GUM":"Guam","HFO":"Honolulu","PHI":"Philadelphia","PIH":"Pocatello-Idaho Falls","PQR":"Portland OR","PSR":"Phoenix","PUB":"Pueblo","RAH":"Raleigh","REV":"Reno","RIW":"Riverton","RLX":"Charleston WV","RNK":"Blacksburg","SEW":"Seattle","SGF":"Springfield","SGX":"San Diego","SHV":"Shreveport","SJT":"San Angelo","SLC":"Salt Lake City","STO":"Sacramento","TAE":"Tallahassee","TBW":"Tampa Bay","TFX":"Great Falls","JSJ":"San Juan","TOP":"Topeka","TSA":"Tulsa","TWC":"Tucson","UNR":"Rapid City","VEF":"Las Vegas"};
const wfoName=c=>"NWS "+(WFO[(c||"").length===4?c.slice(1):c]||c||"");
// Which alert matters most: the order of the NWS's own hazard map (Blizzard 22, Winter Storm 26, Flood 39...). Anything not listed goes last.
const PRI={"Tornado Warning":2,"Extreme Wind Warning":3,"Severe Thunderstorm Warning":4,"Flash Flood Warning":5,"Storm Surge Warning":17,"Hurricane Force Wind Warning":18,"Hurricane Warning":19,"Special Marine Warning":21,"Blizzard Warning":22,"Snow Squall Warning":23,"Ice Storm Warning":24,"Winter Storm Warning":26,"Lake Effect Snow Warning":27,"Dust Storm Warning":28,"High Wind Warning":30,"Tropical Storm Warning":31,"Storm Warning":32,"Flood Warning":39,"Coastal Flood Warning":40,"Extreme Cold Warning":50};
const priOf=e=>PRI[e]??99;
// Future radar (HRRR) is colored by what falls: these are the bars of the provider's own legend (0 to 55 dBZ)
const HRRR_KEY=[["Rain",["#d6efd0","#b4e1ad","#73c476","#40aa5d","#117b38","#00441b","#ffe81a","#ffa000"]],["Snow",["#81c0d5","#3399bb","#0080aa","#006699","#00266e","#d81b6a","#f08cb4"]],
  ["Freezing rain",["#fedecf","#fca588","#fb7858","#f7593f","#a50f15"]],["Sleet",["#eeecf4","#b4b4d7","#8885be","#5e3a98","#3f007d"]]];
const PRODS=[["N0B","Storm view","refl"],["N0U","Velocity","vel"],["N0G","Velocity","vel"],["N0S","Storm-relative velocity","vel"],["N0C","Correlation (debris)","cc"],["N0X","Differential reflectivity","zdr"],["MOSAIC","US radar","refl"],["HRRR","Future","fut"],["SAT","Satellite","sat"]];
const PROD_ORDER=["MOSAIC","N0B","HRRR","SAT"];      // the row everyone sees; wind and debris products follow in Expert view
const WARN=[["Tornado Warning","#ff1e1e"],["Severe Thunderstorm Warning","#ffd21e"],["Flash Flood Warning","#22d36b"],["Special Marine Warning","#ff9b1e"],["Snow Squall Warning","#5fd7ff"],["Extreme Wind Warning","#ff4fd8"],["Dust Storm Warning","#d8b46b"]];
const velKey=[[-60,"#02fc02"],[-40,"#01c501"],[-26,"#008e00"],[-10,"#5a8f5a"],[0,"#6e6e6e"],[10,"#8f5a5a"],[26,"#8e0000"],[40,"#c50101"],[60,"#fc0202"]];
let _rmap=null;
// Storm report groups: [name, marker color, text color]. The number on a marker is inches of snow, rain, sleet or hail, or mph of wind.
const LSR={snow:["Snow","#2467c9","#fff"],ice:["Ice","#d8438f","#fff"],wind:["Wind","#8a5a00","#fff"],hail:["Hail","#1f7a4d","#fff"],tornado:["Tornado","#d62a22","#fff"],flood:["Flood","#0f7f86","#fff"],rain:["Rain","#3cbf3c","#06240a"]};
function lsrRead(j){const cap=s=>s.toLowerCase().replace(/(^|[ \/-])[a-z]/g,x=>x.toUpperCase()),W={"NON-TSTM WND GST":"Wind gust","TSTM WND GST":"Thunderstorm wind gust","NON-TSTM WND DMG":"Wind damage","TSTM WND DMG":"Thunderstorm wind damage","HIGH SUST WINDS":"Strong steady wind","MARINE TSTM WIND":"Thunderstorm wind on the water"};
  const kind=t=>/TORNADO|FUNNEL|WATER ?SPOUT|LANDSPOUT/.test(t)?"tornado":/HAIL/.test(t)?"hail":/SNOW|BLIZZARD/.test(t)?"snow":/SLEET|FREEZ|ICE|ICING/.test(t)?"ice":/WND|WIND|DOWNBURST/.test(t)?"wind":/FLOOD|DEBRIS FLOW|STORM SURGE/.test(t)?"flood":/RAIN/.test(t)?"rain":"";
  const rank={tornado:9,flood:4,hail:5,ice:4,wind:3,snow:3,rain:1},seen=new Map();
  for(const f of j.features||[]){const p=f.properties,ty=(p.typetext||"").toUpperCase(),k=kind(ty);if(!k||p.lat==null)continue;const v=p.magf!=null&&p.magf>0?p.magf:null,mph=/mph|kt/i.test(p.unit||""),n=v==null?null:/kt/i.test(p.unit||"")?v*1.151:v;
    if(v==null&&/GST|^SNOW$|^RAIN$/.test(ty))continue;                                   // a measurement with no number says nothing
    if(k==="snow"&&/mesonet|awos|asos|automated/i.test(p.source||""))continue;                // automatic snow sensors go wrong often (51 inches in West Virginia, Dec 2026); people's measurements stay
    const num=n==null?"":mph?String(Math.round(n)):String(+n.toFixed(n<1?2:n<10?1:0)),e={k,name:W[ty]||cap(ty),v:n,val:n==null?"":mph?`${Math.round(n)} mph`:`${+n.toFixed(2)} in`,mk:num||({tornado:"T",flood:"~",wind:"!"})[k]||"•",lat:p.lat,lon:p.lon,city:p.city||"",st:p.st||p.state||"",t:Date.parse(p.valid),src:p.source,rem:p.remark,wfo:p.wfo};
    e.sc=rank[k]*100+(k==="wind"?(n||45)*2:k==="hail"?(n||.5)*100:(n||1)*8);seen.set([p.lat,p.lon,ty,p.valid].join(),e)}    // a corrected report replaces the first one
  const L=[...seen.values()],near=(a,b)=>Math.hypot((a.lat-b.lat)*69,(a.lon-b.lon)*69*Math.cos(a.lat*Math.PI/180))<50;
  // a snow report over 4 times higher than every other one within 50 miles is a typo or a season total (the same test as scripts/snowdata.py)
  return L.filter(e=>{if(e.k!=="snow"||!(e.v>=12))return true;const N=L.filter(x=>x!==e&&x.k==="snow"&&x.v&&near(e,x));return!N.length||N.some(x=>x.v*4>=e.v)}).sort((a,b)=>b.sc-a.sc)}
function radar(){
  let tab=(location.hash.slice(1).split("/")[0])||"radar";if(tab!=="sat")tab="radar";
  document.body.classList.toggle("radarpg",tab==="radar");
  const box=h("div");app.replaceChildren(box);
  const sw=h("div",{class:"rmode"},[["radar","Radar map"],["sat","Satellite images"]].map(([k,n])=>h("button",{text:n,"aria-pressed":String(k===tab),onclick(){location.hash=k;radar()}})));
  if(tab==="sat"){if(_rmap){_rmap.remove();_rmap=null}box.append(h("div",{class:"nl-rtitle"},[h("h1",{text:"Satellite"}),sw]),h("p",{class:"lede",text:"Full-size pictures straight from NOAA's two weather satellites, for every part of the country."}));satellite(box);return}
  scope(box,sw);
}

// ---- Storm view: one NWS radar's own scans, drawn beam by beam (nexrad.js), on a dark map of our own lines so everything stays crisp at any zoom.
const SVK={N0B:"refl",VEL:"vel",N0C:"cc",TYPE:"type",TOT:"tot",TOP:"top"},svCan=()=>typeof Pro!=="undefined";
let SVL=null,SVR=null;
const svGet=f=>fetch(f).then(r=>{if(!r.ok)throw Error(f);return r.json()}),
  svLines=()=>SVL||(SVL=svGet("radar-lines.json").then(d=>{const tw=d.tw;delete d.tw;return{...nxUnpack(d),tw}}).catch(e=>{SVL=null;throw e})),svRoads=()=>SVR||(SVR=svGet("radar-roads.json").then(d=>nxUnpack(d).rd).catch(()=>{SVR=null;return[]}));
// the line map under one Leaflet map. on() rejects when the lines can't be loaded.
function svMap(map){let on=false,P=null,names=null,B=null,Z=0,run=0;
  async function draw(){const me=++run;if(!on)return;const D=await svLines();if(!on||me!==run||!map._loaded)return;const z=map.getZoom(),b=map.getBounds();label(D);
    const lv=x=>Object.values(NLS).filter(q=>x>=q[1]).length;if(B&&B.contains(b)&&Math.abs(Z-z)<1.2&&lv(z)===lv(Z))return;
    const put=rd=>{B=b.pad(.6);Z=z;const w=B.getWest(),e=B.getEast(),s=B.getSouth(),n=B.getNorth();for(const k in NLS)P[k].setLatLngs(z<NLS[k][1]?[]:(k==="rd"?rd:D[k]).filter(l=>l.e>w&&l.w<e&&l.n>s&&l.s<n).map(l=>l.p))};
    put([]);if(z>=NLS.rd[1]){const rd=await svRoads();if(on&&me===run)put(rd)}}
  // town names, biggest first, only where there is room
  function label(D){const b=map.getBounds(),w=b.getWest()*100,e=b.getEast()*100,s=b.getSouth()*100,n=b.getNorth()*100,A=map.getSize(),most=Math.min(34,Math.round(A.x*A.y/26000)),T=[];names.clearLayers();
    for(const[t,la,lo]of D.tw){if(T.length>=most)break;if(la<s||la>n||lo<w||lo>e)continue;const q=map.latLngToContainerPoint([la/100,lo/100]),k=t.length*8+22;if(T.some(r=>q.x<r.x+r.w+22&&r.x<q.x+k+22&&Math.abs(r.y-q.y)<44))continue;T.push({x:q.x,y:q.y,w:k});
      L.marker([la/100,lo/100],{pane:"svn",interactive:false,keyboard:false,icon:L.divIcon({className:"svt",iconSize:null,iconAnchor:[4,8],html:"<i></i>"+t.replace(/</g,"")})}).addTo(names)}}
  return{async on(){if(on)return;on=true;if(!P){for(const[n,z]of[["svl",440],["svn",468]]){const p=map.createPane(n).style;p.zIndex=z;p.pointerEvents="none"}const r=nxCanvas({pane:"svl",padding:.25});P={};for(const k in NLS)P[k]=L.polyline([],{renderer:r,interactive:false,smoothFactor:1.1,...NLS[k][0]});names=L.layerGroup()}
      for(const k in P)P[k].addTo(map);names.addTo(map);B=null;map.on("moveend",later);map.getContainer().classList.add("sv");await draw()},
    off(){if(!on)return;on=false;run++;map.off("moveend",later);for(const k in P)map.removeLayer(P[k]);map.removeLayer(names);map.getContainer().classList.remove("sv")}};
  function later(){draw().catch(()=>{})}}

function scope(box,sw){
  if(_rmap){_rmap.remove();_rmap=null}
  // With no saved town the map opens on the whole country; with one, on that town. Later visits come back to
  // the last view, unless the saved town has changed since.
  const town=typeof myTown==="function"?myTown():null,tkey=town?`${town.id}|${town.n}`:"";
  let st={};try{st=JSON.parse(localStorage.getItem("cwx.radar2")||"{}")}catch(e){}
  if(st.town!==tkey)st={bm:st.bm,op:st.op,warn:st.warn,speed:st.speed,n:st.n,weak:st.weak,town:tkey,fresh:true};
  if(st.prod==="PTYPE"||(st.v||0)<2&&st.prod==="N0B")st.prod="";   // Dec 2026: the smooth US radar opens first (once more for v1, when the location button still switched to Nearest radar); a product picked after that is remembered. PTYPE was the Rain / Snow / Ice view, now part of US radar
  if(svCan()){const k={N0U:"vel",N0G:"vel",N0C:"cc"}[st.prod];if(k){st.prod="N0B";st.sv=k}}   // these were buttons of their own before Storm view (Jan 2027)
  const HOME=town&&town.lat!=null?[town.lat,town.lon]:null,simple=typeof isSimple==="function"&&isSimple();
  const S={site:st.site||"",prod:({"#ptype":"MOSAIC","#future":"HRRR","#satmap":"SAT"})[location.hash]||st.prod||"MOSAIC",op:st.op||85,bm:st.bm||"light-roads",warn:st.warn!==false,weak:!simple&&!!st.weak,n:st.n||12,speed:st.speed||1,sv:svCan()&&PR[st.sv]?st.sv:"refl",tilt:0,trk:st.trk!==false,lock:"",frames:[],i:0,playing:true,sites:[],center:st.center,zoom:st.zoom};
  if(!PROD_ORDER.includes(S.prod)&&simple)S.prod="MOSAIC";
  const save=()=>{try{const c=map.getCenter();localStorage.setItem("cwx.radar2",JSON.stringify({v:2,town:tkey,site:S.site,prod:S.prod,op:S.op,bm:S.bm,warn:S.warn,weak:S.weak,n:S.n,speed:S.speed,sv:S.sv,trk:S.trk,center:[c.lat,c.lng],zoom:map.getZoom()}))}catch(e){}};
  const mapEl=h("div",{class:"rsmap"}),title=h("div",{class:"rs-site"}),when=h("div",{class:"rs-when"}),loadEl=h("span",{class:"rs-load"}),info=h("div",{class:"rs-info",hidden:true});
  const prodBar=h("div",{class:"rs-prods",role:"group","aria-label":"Radar product"});
  const play=h("button",{class:"rs-play","aria-label":"Pause loop",text:"❚❚"}),scrub=h("input",{type:"range",min:0,max:0,value:0,class:"rs-scrub","aria-label":"Scan time"});
  const ticks=h("div",{class:"rs-ticks"}),spd=h("select",{"aria-label":"Loop speed"},[[.5,"0.5×"],[1,"1×"],[2,"2×"],[3,"3×"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.speed})));
  const nsel=h("select",{"aria-label":"Loop length"},[[6,"30 min"],[12,"1 hr"],[24,"2 hr"],[36,"3 hr"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.n})));
  const op=h("input",{type:"range",min:30,max:100,value:S.op,"aria-label":"Radar opacity",class:"rs-op"});
  const bmsel=h("select",{"aria-label":"Map style"},[["light-roads","Light map + roads"],["light","Light map"],["dark-roads","Dark map + roads"],["dark","Dark map"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===S.bm})));
  const wbtn=h("button",{class:"rs-tool","aria-pressed":String(S.warn),title:"NWS watches, warnings and advisories","aria-label":"Show NWS watches, warnings and advisories",text:"⚠"}),loc=h("button",{class:"rs-tool",title:"Find me on the map","aria-label":"Find me on the map",text:"◎"}),
    rbtn=h("button",{class:"rs-tool rs-lsrb","aria-pressed":"false",title:"Storm reports, last 24 hours","aria-label":"Show storm reports from the last 24 hours",text:"⚑"});
  const lsrBox=h("div",{class:"lsr-box",hidden:true});
  const key=h("div",{class:"rs-key"}),wlist=h("div",{class:"rs-wlist"});let nlList=null;
  box.append(h("div",{class:"rscope"},[mapEl,
    h("div",{class:"rs-top"},[h("div",{class:"rs-id"},[title,when,loadEl]),prodBar,sw]),
    h("div",{class:"rs-tools"},[loc,wbtn,rbtn]),lsrBox,info,wlist,
    h("div",{class:"rs-bottom"},[play,h("div",{class:"rs-tl"},[ticks,scrub]),h("div",{class:"rs-opts"},[bmsel,nsel,spd,h("label",{class:"rs-opl"},["Opacity",op]),...(simple?[]:[h("label",{class:"rs-opl",title:"Echoes under 5 dBZ are mostly clutter, bugs and birds"},[h("input",{type:"checkbox",checked:S.weak,onchange(e){S.weak=e.target.checked;save();if(sm)sm.setWeak(S.weak);else load()}}),"Weak echoes"])])]),key])]));
  const map=_rmap=L.map(mapEl,{zoomSnap:.25,zoomControl:false,fadeAnimation:false,attributionControl:true,worldCopyJump:true,minZoom:3,maxZoom:13});
  if(S.center||HOME)map.setView(S.center||HOME,S.zoom||7);else map.fitBounds([[24.5,-124.5],[49.5,-67]]);
  // The scroll wheel scrolls the page until the map is clicked (or Ctrl/⌘ is held, or the radar is full screen),
  // so scrolling past the radar no longer zooms it out to the whole country.
  wheelGuard(map,mapEl);
  L.control.zoom({position:"bottomright"}).addTo(map);
  // Map credit folds behind an "i" so it never covers the play bar
  map.attributionControl.setPrefix('<a href="https://leafletjs.com/">Leaflet</a>');
  {const c=map.attributionControl.getContainer(),b=h("button",{class:"rs-ib",text:"i","aria-label":"Map and data credits","aria-expanded":"false",title:"Map and data credits",onclick(){const on=!mapEl.classList.contains("rs-cr");mapEl.classList.toggle("rs-cr",on);b.setAttribute("aria-expanded",String(on))}});mapEl.append(b);L.DomEvent.disableClickPropagation(b);L.DomEvent.disableClickPropagation(c)}
  // Esri's dark gray canvas: free, no key (CARTO's dark tiles started asking for one)
  const ESRI="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/";
  // Base map (light or dark gray), then the radar, then roads and highway shields, then state lines and city names on top.
  map.createPane("roads");map.getPane("roads").style.zIndex=440;map.getPane("roads").style.pointerEvents="none";
  map.createPane("labels");map.getPane("labels").style.zIndex=450;map.getPane("labels").style.pointerEvents="none";
  let bmLayers=[];
  const NM=svMap(map),SVA="Warnings: NWS · Towns: GeoNames · Roads: Natural Earth";let svOn=false;
  function baseMap(){bmLayers.forEach(l=>map.removeLayer(l));bmLayers=[];const R0=document.querySelector(".rscope");R0?.classList.toggle("rs-sv",svOn);
    if(!svOn){map.attributionControl.removeAttribution(SVA);NM.off();return tiles(S.bm)}
    R0?.classList.remove("rs-light");map.attributionControl.addAttribution(SVA);NM.on().catch(e=>{console.warn("map lines:",e.message);if(svOn&&!bmLayers.length)tiles("dark-roads")})}
  function tiles(bm){const dark=bm.startsWith("dark"),roads=bm.endsWith("roads"),G=dark?"Dark":"Light";
    document.querySelector(".rscope")?.classList.toggle("rs-light",!dark);
    bmLayers=[L.tileLayer(ESRI+`World_${G}_Gray_Base/MapServer/tile/{z}/{y}/{x}`,{maxZoom:13,maxNativeZoom:16,zIndex:1,attribution:'Base map © <a href="https://www.esri.com/">Esri</a>, HERE, Garmin, © OpenStreetMap contributors · Radar: NWS via <a href="https://mesonet.agron.iastate.edu/">IEM</a> · Warnings: NWS'}),
      L.tileLayer(TILEC+"uscounties/{z}/{x}/{y}.png",{minZoom:6,maxZoom:13,maxNativeZoom:10,pane:"roads",opacity:dark?.35:.3}),
      ...(roads?[L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}",{maxZoom:13,maxNativeZoom:16,pane:"roads",opacity:dark?.55:.8})]:[]),
      L.tileLayer(ESRI+`World_${G}_Gray_Reference/MapServer/tile/{z}/{y}/{x}`,{maxZoom:13,maxNativeZoom:16,pane:"labels"})];
    bmLayers.forEach(l=>l.addTo(map))}
  baseMap();bmsel.onchange=()=>{S.bm=bmsel.value;save();baseMap();VW.base()};
  map.createPane("zones");map.getPane("zones").style.zIndex=455;
  map.createPane("smooth");map.getPane("smooth").style.zIndex=300;map.getPane("smooth").style.pointerEvents="none";
  map.createPane("warn");map.getPane("warn").style.zIndex=460;
  map.createPane("sites");map.getPane("sites").style.zIndex=470;
  // ---- Side by side: 2 or 4 maps that move together and play on one clock, each with its own product. This map is the first view; the
  // others are plain Leaflet maps with the same tiles. Each shows its own newest picture at or before the time on the play bar.
  const VW=(()=>{const KIND=[["N0B","Storm view"],["VEL","Velocity (wind)"],["MOSAIC","US radar"],["SAT","Satellite"],["N0C","Correlation (debris)"],["TYPE","Precip type"],["TOT","Rain total"],["TOP","Storm tops"],["N0X","Differential reflectivity"]],
      kinds=k=>KIND.filter(([c],i)=>i<4||c===k||(avail||[]).includes(c)||SVK[c]&&svCan());       // the last two only while the tile service has them
    let V={n:1,p:["VEL","N0B","SAT"]},panes=[],now=Date.now(),busy=false;try{V={...V,...JSON.parse(localStorage.getItem("cwx.rviews")||"{}")}}catch(e){}V.n=[1,2,4].includes(V.n)?V.n:1;
    const keep=()=>{try{localStorage.setItem("cwx.rviews",JSON.stringify(V))}catch(e){}},code=k=>k==="VEL"?["N0U","N0G","N0S"].find(c=>(avail||["N0S"]).includes(c))||"N0S":k,one=k=>k!=="MOSAIC"&&k!=="SAT";
    const pk=p=>svCan()&&!noGL&&SVK[p.k];
    function base(p){p.bm.forEach(l=>p.map.removeLayer(l));p.bm=[];if(pk(p)){p.el.classList.add("rs-pdark");p.nm.on().catch(()=>{});return}p.nm.off();const dark=S.bm.startsWith("dark"),G=dark?"Dark":"Light";p.el.classList.toggle("rs-pdark",dark);
      p.bm=[L.tileLayer(ESRI+`World_${G}_Gray_Base/MapServer/tile/{z}/{y}/{x}`,{maxZoom:13,zIndex:1}),L.tileLayer(TILEC+"uscounties/{z}/{x}/{y}.png",{minZoom:6,maxZoom:13,maxNativeZoom:10,pane:"labels",opacity:dark?.35:.3}),L.tileLayer(ESRI+`World_${G}_Gray_Reference/MapServer/tile/{z}/{y}/{x}`,{maxZoom:13,pane:"labels"})];p.bm.forEach(l=>l.addTo(p.map))}
    async function fill(p){const g=++p.gen,k=code(p.k),sid=S.site;let fr=[];if(one(p.k)&&!S.site){if(!S.sites.length)return;S.site=nearestSite(map.getCenter());avail=null;products();return}
      if(pk(p))return fillSv(p,g);if(p.pro){p.map.removeLayer(p.pro);p.pro=null;p.fr=[]}
      try{fr=await frameList(k)}catch(e){}if(g!==p.gen||!panes.includes(p))return;
      if(fr.length>12){const st=Math.ceil(fr.length/12);fr=fr.filter((f,i)=>(fr.length-1-i)%st===0)}       // at most 12 pictures a view, so four loops stay light
      const key=f=>f.key||f.url,old=new Map(p.fr.map(f=>[key(f),f]));p.fr=fr.map(f=>{const o=old.get(key(f));if(o){old.delete(key(f));return o}
        const kind=(PRODS.find(x=>x[0]===k)||[])[2],opt={opacity:0,zIndex:300,maxZoom:13,maxNativeZoom:f.nz||(one(p.k)?11:8),keepBuffer:1,updateWhenZooming:false};
        f.l=kind==="refl"&&!S.weak?new ReflLayer(f.url,opt):L.tileLayer(f.url,opt);f.l.on("loading",()=>{f.ok=false;f.got=0}).on("tileload",()=>f.got++).on("load",()=>{f.ok=true;f.bad=!f.got;p.on=null;turn(p)});f.l.addTo(p.map);return f});
      old.forEach(f=>p.map.removeLayer(f.l));p.on=null;turn(p)}
    // one of Storm view's products in this view, from the radar picked on the main map
    async function fillSv(p,g){const k=SVK[p.k],s=svSite(),live=()=>g===p.gen&&panes.includes(p);if(!s)return;p.fr.forEach(f=>f.l&&p.map.removeLayer(f.l));p.fr=p.fr.filter(f=>f.name);
      try{const r=await nxList({la:s.la,lo:s.lo},PR[k].tilts[0][0],s,Math.min(60,S.n*5),svStep(),true);if(!live())return;if(!p.pro){const l=p.pro=new Pro({pane:"overlayPane"});l.on("lost",()=>{if(p.pro===l){p.map.removeLayer(l);p.pro=null;if(panes.includes(p))fill(p)}});l.addTo(p.map)}
        p.fr=r.names.map(name=>({t:new Date(nxTime(name)),name}));p.site=s;p.kd=k;p.on=null;turn(p);for(const f of[...p.fr].reverse()){await nxGet(f.name).catch(()=>{});if(!live())return;p.on=null;turn(p)}}
      catch(e){if(live()){p.fr=[];if(p.pro)p.pro.show(k,"",s);turn(p)}}}
    function turn(p){if(p.pro&&p.fr.length){const L2=p.fr.filter(f=>PX.has(f.name));let f=L2[0];for(const x of L2)if(+x.t<=now+6e4)f=x;if(!f){p.cap.textContent="Loading…";return}if(f!==p.on){p.on=f;p.pro.show(p.kd,f.name,p.site)}p.cap.textContent=`${icao(site())} · ${f.t.toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}`;return}
      if(!p.fr.length){p.cap.textContent=one(p.k)?"This radar isn't sending this right now":"Not available right now";return}
      const L2=p.fr.filter(f=>f.ok&&!f.bad),L3=L2.length?L2:p.fr;let f=L3[0];for(const x of L3)if(+x.t<=now+6e4)f=x;if(f===p.on)return;p.on=f;p.fr.forEach(x=>x.l.setOpacity(x===f?S.op/100:0));
      p.cap.textContent=p.fr.every(x=>x.bad)?"Not loading right now":`${one(p.k)?icao(site())+" · ":""}${f.t.toLocaleTimeString([],{hour:"numeric",minute:"2-digit"})}${code(p.k)==="N0S"?" · storm-relative":""}${f.latestOnly?" · latest only":""}${one(p.k)&&map.getZoom()<5.5?" · zoom in to see it":""}`}
    function warnP(p){p.w.clearLayers();if(S.warn)warnLayer.eachLayer(g=>g.eachLayer&&g.eachLayer(x=>{if(x.feature)L.geoJSON(x.feature,{interactive:false,style:{color:x.options.color,weight:2.5,fillOpacity:.06,fillColor:x.options.color}}).addTo(p.w)}))}
    // one map moves, the rest follow; a dot on the others marks the spot under the mouse
    const follow=(src)=>{if(busy)return;busy=true;const c=src.getCenter(),z=src.getZoom();[map,...panes.map(p=>p.map)].forEach(m=>{if(m!==src)m.setView(c,z,{animate:false})});busy=false;panes.forEach(p=>{p.on=null;turn(p)})},
      point=(src,e)=>{const all=[{map,cur:mainCur},...panes];all.forEach(o=>{if(!o.cur)return;if(o.map===src||!e)o.map.removeLayer(o.cur);else o.cur.setLatLng(e.latlng).addTo(o.map)})};
    const dot=()=>L.circleMarker([0,0],{radius:5,color:"#fff",weight:2,fillColor:"#0a1b30",fillOpacity:1,interactive:false,pane:"tooltipPane"}),mainCur=dot();
    function build(){const box=mapEl.parentNode;panes.forEach(p=>{p.map.remove();p.el.remove()});panes=[];box.classList.toggle("rs-v2",V.n===2);box.classList.toggle("rs-v4",V.n===4);map.invalidateSize({animate:false});if(V.n===1){point(null,null);return}
      const c=map.getCenter(),z=map.getZoom();
      for(let i=0;i<V.n-1;i++){const me=h("div",{class:"rs-pmap"}),cap=h("span",{class:"rs-pcap"}),sel=h("select",{"aria-label":`View ${i+2}: what to show`},kinds(V.p[i]).map(([k,t])=>h("option",{value:k,text:t,selected:k===V.p[i]}))),el=h("div",{class:`rs-pane rs-p${i+2}`},[me,h("div",{class:"rs-phead"},[sel,cap])]);
        mapEl.after(el);const m=L.map(me,{zoomSnap:.25,zoomControl:false,fadeAnimation:false,zoomAnimation:false,attributionControl:false,worldCopyJump:true,minZoom:3,maxZoom:13}).setView(c,z);wheelGuard(m,me);m.createPane("labels");m.getPane("labels").style.zIndex=450;m.getPane("labels").style.pointerEvents="none";
        const p={el,map:m,nm:svMap(m),cap,k:V.p[i],fr:[],bm:[],gen:0,on:null,cur:dot(),w:L.layerGroup().addTo(m)};panes.push(p);m.on("move zoomend",()=>follow(m));m.on("mousemove",e=>point(m,e));m.on("mouseout",()=>point(null,null));
        sel.onchange=()=>{p.k=V.p[i]=sel.value;keep();cap.textContent="Loading…";base(p);fill(p)};base(p);cap.textContent="Loading…";fill(p);warnP(p)}
      setTimeout(()=>panes.forEach(p=>p.map.invalidateSize({animate:false})),80)}
    map.on("move zoomend",()=>{if(panes.length)follow(map)});map.on("mousemove",e=>{if(panes.length)point(map,e)});map.on("mouseout",()=>{if(panes.length)point(null,null)});map.on("resize",()=>panes.forEach(p=>p.map.invalidateSize({animate:false})));
    const ic=n=>`<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2" y="2" width="16" height="16" rx="3"/>${n>1?'<path d="M10 2v16"/>':""}${n>2?'<path d="M2 10h16"/>':""}</svg>`;
    const btn=h("button",{class:"rs-tool rs-vb",title:"Side by side views",onclick(){V.n=V.n===1?2:V.n===2?4:1;keep();paint();build()}}),paint=()=>{btn.innerHTML=ic(V.n);btn.setAttribute("aria-pressed",String(V.n>1));btn.setAttribute("aria-label",`${V.n} ${V.n===1?"view":"views"}. Switch to ${V.n===1?"2 views":V.n===2?"4 views":"1 view"}`)};
    paint();rbtn.after(btn);
    return{names:()=>panes.flatMap(p=>p.fr.map(f=>f.name)),start(){if(V.n>1)build()},sync(t){now=t;panes.forEach(turn)},reload(){panes.forEach(fill)},warn(){panes.forEach(warnP)},base(){panes.forEach(base)}}})();
  let sm=null,layers=[],timer=null,ring=null,siteLayer=L.layerGroup().addTo(map),warnLayer=L.layerGroup({pane:"warn"}),zoneLayer=L.layerGroup({pane:"zones"}),me=null;
  // Warning shapes on one canvas each instead of hundreds of SVG paths: SVG redraws every county outline on every pan and zoom.
  const zoneR=L.canvas({pane:"zones",padding:.3}),warnR=L.canvas({pane:"warn",padding:.3});
  const TOUCH=matchMedia("(pointer:coarse)").matches||"ontouchstart" in window;
  const P=()=>PRODS.find(p=>p[0]===S.prod)||PRODS[0],single=()=>!["MOSAIC","HRRR","SAT"].includes(S.prod);
  const site=()=>S.sites.find(s=>s.id===S.site)||{id:S.site,name:"",lat:null,lon:null};
  const icao=s=>s.id.length>3?s.id:((s.lat>50||s.lon<-140)?"P":(s.lat<20&&s.lon>-70)?"T":"K")+s.id;   // KAKQ, PAHG, TJUA
  const fmtT=d=>d.toLocaleString([],d-Date.now()>5*864e5?{weekday:"short",month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}:{weekday:"short",hour:"numeric",minute:"2-digit"});   // a week-long river flood warning shows its date too
  const ago=d=>{const m=Math.round((Date.now()-d)/6e4);return m<1?"just now":m<60?m+" min ago":Math.floor(m/60)+" h "+m%60+" min ago"};
  let avail=null;   // products this radar has right now (IEM); null = not known yet, show the basics
  const shown=()=>{const ok=k=>PROD_ORDER.includes(k)||!simple&&!(svCan()&&["N0U","N0G","N0C"].includes(k))&&(avail?avail.includes(k):["N0U","N0S"].includes(k));
    const at=k=>{const i=PROD_ORDER.indexOf(k);return i<0?9:i},L2=PRODS.filter(p=>ok(p[0])).sort((a,b)=>at(a[0])-at(b[0]));return L2.filter((p,i)=>!(p[0]==="N0G"&&L2.some(q=>q[0]==="N0U")))};   // one "Velocity" button
  async function products(){if(!S.site)return;try{const j=await fetch(`${IEM}/json/radar.py?operation=products&radar=${S.site}&start=${iso(new Date(Date.now()-36e5))}`).then(r=>r.json());
      if(_rmap!==map)return;avail=(Array.isArray(j)?j:(j.products||[])).map(p=>p.id);if(single()&&!avail.includes(S.prod)&&S.prod!=="N0B"){S.prod=!svCan()&&avail.includes("N0U")&&P()[2]==="vel"?"N0U":avail.includes("N0S")&&P()[2]==="vel"?"N0S":"N0B";load()}drawProds();VW.reload()}catch(e){}}
  function drawProds(){prodBar.replaceChildren(...shown().map(([k,n])=>h("button",{text:n,"aria-pressed":String(k===S.prod),onclick(){S.prod=k;if(k==="N0B"&&map.getZoom()<6.5)map.setView(HOME&&map.getBounds().contains(HOME)?HOME:map.getCenter(),8,{animate:false});if(single()&&(!S.site||k==="N0B"&&!S.lock))S.site=nearestSite(map.getCenter());save();drawProds();drawSites();products();load();warnings()}})));
    const on=prodBar.querySelector("[aria-pressed=true]");if(on&&prodBar.scrollWidth>prodBar.clientWidth)prodBar.scrollLeft=on.offsetLeft-prodBar.offsetLeft-(prodBar.clientWidth-on.offsetWidth)/2}   // phones: keep the chosen product on screen
  const nearestSite=c=>{let best="",bd=1e9;S.sites.forEach(s=>{const d=(s.lat-c.lat)**2+((s.lon-c.lng)*Math.cos(c.lat*Math.PI/180))**2;if(d<bd){bd=d;best=s.id}});return best};
  function drawKey(){const t=P()[2],v=t==="vel";svUI();
    if(pro){const p=PR[S.sv];key.replaceChildren(...(p.cls?[60,70,80,40,50,90,100,110].map(k=>h("span",{class:"svc"},[h("i",{style:"background:"+NXK[k][1]}),NXK[k][0]])):[h("div",{class:"svk"},[h("div",{style:`background:linear-gradient(90deg,${Array.from({length:65},(_,k)=>`rgb(${ramp(p.R,p.lo+(p.hi-p.lo)*k/64)})`).join(",")})`}),
      ...p.tk.map((q,k,A)=>{const[x,s]=Array.isArray(q)?q:[q,String(q)];return h("span",{style:`left:${Math.max(3,Math.min(k===A.length-1?93:97,(x-p.lo)/(p.hi-p.lo)*100))}%`,text:s+(k===A.length-1&&/^\d+$/.test(s)&&p.u?" "+p.u:"")})})])]));return}
    if(sm){const bar=(n,R)=>{const lo=R[0][0],hi=R[R.length-1][0];return h("span",{class:"ptbar"},[h("b",{text:n}),h("i",{style:`background:linear-gradient(90deg,${R.map(([v,c])=>`rgb(${c.join(",")}) ${Math.round((v-lo)/(hi-lo)*100)}%`).join(",")})`})])};
      key.replaceChildren(bar("Rain",SM_RAIN),bar("Snow",SM_SNOW),h("em",{text:"light to heavy"}));return}
    if(t==="fut"){key.replaceChildren(...HRRR_KEY.map(([n,C])=>h("span",{class:"ptbar"},[h("b",{text:n}),h("i",{style:`background:linear-gradient(90deg,${C.join(",")})`})])),h("em",{text:"light to heavy"}));return}
    if(t==="sat"){key.replaceChildren(h("em",{text:"White and gray are clouds. At night, blue shades are low cloud and fog, and bright white tops are the tallest storms."}),h("a",{href:"#sat",text:"Full-size satellite pictures \u203a",onclick(){setTimeout(radar)}}));return}
    if(t==="cc"||t==="zdr"){key.replaceChildren(h("span",{text:t==="cc"?"CC 0.2–1.0":"ZDR dB"}),h("em",{text:t==="cc"?"low values inside a hook echo can mean tornado debris":"big positive values: large drops; near 0: hail or snow"}));return}
    key.replaceChildren(h("span",{text:v?"kt":"dBZ"}),...(v?velKey:reflKey).map(([x,c])=>h("i",{style:`background:${c}`,title:x+(v?" kt":" dBZ"),text:v?(x%20?"":String(Math.abs(x))):(x%10?"":String(x))})),...(v?[h("em",{text:"green toward · red away"})]:[]));
    // words under the reflectivity colours: roughly light rain from 20 dBZ, moderate 30, heavy 45, hail possible 60+
    if(!v){const lab=h("div",{class:"rkeyw"},[["Light",20],["Moderate",30],["Heavy",45],["Hail possible",60]].map(([w,x])=>{const i=reflKey.findIndex(([y])=>y>=x);return h("span",{class:"rkw",text:w,"data-x":i<0?reflKey.length-1:i})}));
      key.append(lab);requestAnimationFrame(()=>{const cells=key.querySelectorAll("i"),kr=key.getBoundingClientRect();lab.querySelectorAll(".rkw").forEach(sp=>{const c=cells[+sp.dataset.x];if(c){sp.style.left=Math.max(0,Math.min(c.getBoundingClientRect().left-kr.left,kr.width-sp.offsetWidth-14))+"px"}})})}}
  function head(){const s=site();if(single()){title.replaceChildren(h("b",{text:icao(s)}),h("span",{text:" "+(s.name||"")}))}else title.replaceChildren(h("b",{text:{HRRR:"Future radar",SAT:"Satellite"}[S.prod]||"United States"}),h("span",{text:{HRRR:" HRRR model forecast",SAT:" NOAA GOES"}[S.prod]||" all radars"}))}
  // Frames swap by opacity only (each frame is its own GPU layer, so a swap costs nothing and the loop can run fast and
  // smooth); the old frame fades out over a few hundredths of a second. While you pan or zoom, frames not on screen are
  // taken off the page so the map moves one layer instead of 12.
  function show(k){if(sm)return showSmooth(k);if(pro)return showStorm(k);S.i=k;scrub.value=k;layers.forEach((l,j)=>{const on=j===k;l.setOpacity(on?S.op/100:0);const c=l.getContainer&&l.getContainer();
      if(c){c.style.display=on||!moving?"":"none";c.style.transition=on?"none":"opacity 90ms linear";c.style.willChange="opacity"}});const f=S.frames[k];if(!f)return;
    if(layers.length&&layers.every(l=>l._bad)){loadEl.textContent="";when.textContent="Radar isn't loading right now. A blank map doesn't mean clear skies.";return}
    const nr=layers.filter(l=>l._ok).length;loadEl.textContent=nr<layers.length?`Loading ${nr}/${layers.length}`:"";
    [...ticks.children].forEach((t,j)=>t.classList.toggle("on",j===k));
    when.textContent=S.prod==="HRRR"?`${f.label} · ${fmtT(f.t)} · from the ${f.run} run`:f.latestOnly&&S.prod==="SAT"?"Latest infrared picture · the loop isn't available right now":`${fmtT(f.t)} · ${ago(f.t)}`+(k===S.frames.length-1?" · latest":"");VW.sync(+f.t)}
  // ~8 frames a second at 1× (16 at 2×); frames still downloading are skipped so the loop never flashes blank, and it pauses while you pan or zoom
  let moving=false;
  // Smooth US radar: S.i is minutes into the loop instead of a frame number, and the clock runs on every screen refresh
  const smAt=()=>sm.start()??sm.end();
  function showSmooth(k){const t0=S.frames[0].t,t=Math.max(smAt(),Math.min(sm.end(),+t0+k*6e4)),end=t>=sm.end()-1e3;S.i=(t-t0)/6e4;scrub.value=S.i;sm.draw(t);
    const [n,all]=sm.progress();loadEl.textContent=n<all?`Loading ${Math.round(n/all*100)}%`:"";const d=new Date(t);when.textContent=`${fmtT(d)} · ${ago(d)}`+(end?" · latest":"");VW.sync(t)}
  let last=0,hold=0;
  function glide(now){if(!sm||_rmap!==map||!S.playing)return;const len=(sm.end()-S.frames[0].t)/6e4,dt=Math.min(100,now-last);last=now;
    if(hold>0){hold-=dt;if(hold<=0)showSmooth(0)}else if(smAt()<sm.end()){const k=S.i+dt*S.speed*len/(2500+25*len);showSmooth(k);if(k>=len)hold=1200/S.speed}      // an hour takes 4 seconds
    timer=requestAnimationFrame(glide)}
  function dropSmooth(){if(!sm)return;const l=sm;sm=null;cancelAnimationFrame(timer);map.removeLayer(l);scrub.step=1}
  async function loadSmooth(g){                 // true if the smooth radar is on the map; false sends load() to the Iowa State tiles
    if(S.prod!=="MOSAIC"||typeof SmoothRadar==="undefined"||noGL)return false;
    let fr;try{fr=await smoothScans(S.n*5)}catch(e){console.warn("smooth radar:",e.message);return false}
    if(g!==gen||_rmap!==map)return true;
    if(sm&&sm.failed())return false;
    const fresh=!sm,atEnd=fresh||S.i>=(sm.end()-S.frames[0].t)/6e4-.05,was=fresh?0:+S.frames[0].t+S.i*6e4;
    if(fresh){try{sm=new SmoothRadar({pane:"smooth",opacity:S.op/100,weak:S.weak})}catch(e){noGL=true;console.warn("smooth radar:",e.message);return false}
      sm.on("lost",()=>{noGL=true;dropSmooth();load()});sm.on("progress",()=>{if(!sm)return;if(sm.failed()){load();return}if(!S.playing||hold>0||smAt()===sm.end())showSmooth(hold>0||!S.playing?S.i:1e6)});
      clearTimeout(timer);layers.forEach(l=>map.removeLayer(l));layers=[]}
    S.frames=fr.map(f=>({t:new Date(f.t)}));if(fresh)sm.addTo(map);sm.setFrames(fr);scrub.step="any";scrub.max=(sm.end()-fr[0].t)/6e4;ticks.replaceChildren();
    drawKey();showSmooth(atEnd?1e6:(was-fr[0].t)/6e4);if(fresh){hold=0;setPlay(S.playing)}drawRing();return true}
  // ---- Storm view. Scans are whole pictures of one moment, so the loop steps from scan to scan; nothing between two scans is made up.
  let pro=null,svLd=0,tk=null,tkKey="",tkSite="",svTry="",svT=0;
  const svSite=()=>NXS.find(s=>s.id===S.site),svStep=()=>S.n<=6?3:S.n<=12?5:10,svOp=()=>{pro._cv.style.opacity=Math.min(1,S.op/85)},
    svCode=()=>{const T=PR[S.sv].tilts;return T[Math.min(S.tilt,T.length-1)][0]};
  const svBar=h("div",{class:"sv-bar",hidden:true}),svHelp=h("details",{class:"sv-help",hidden:true});
  function svUI(){const on=S.prod==="N0B"&&svOn;svBar.hidden=svHelp.hidden=!on;if(!on)return;const p=PR[S.sv],x=(svBar.firstChild||{}).scrollLeft||0,go=f=>()=>{f();save();drawKey();when.textContent="Loading…";load()};
    svBar.replaceChildren(h("div",{class:"sv-pr",role:"group","aria-label":"Storm view product"},Object.entries(PR).map(([k,q])=>h("button",{text:q.n,"aria-pressed":String(k===S.sv),onclick:go(()=>{S.sv=k;S.tilt=0;svHelp.open=false})}))),
      p.tilts.length>1?h("div",{class:"sv-tilt",role:"group","aria-label":"Beam height"},[h("span",{text:"Beam height"}),...p.tilts.map(([,n],k)=>h("button",{text:n,"aria-pressed":String(k===S.tilt),onclick:go(()=>{S.tilt=k})}))]):h("div",{class:"sv-tilt"},[h("span",{text:p.sub})]));svBar.firstChild.scrollLeft=x;
    if(svHelp.dataset.k!==S.sv){svHelp.dataset.k=S.sv;svHelp.replaceChildren(h("summary",{text:"What am I looking at?"}),...p.p.split("<br><br>").map(x=>h("p",{text:x})))}}
  const svMode=on=>{if(on===svOn)return;svOn=on;baseMap();tbtn.hidden=!on};
  function dropStorm(){svLd++;if(pro){const l=pro;pro=null;map.removeLayer(l);S.frames=[];S.i=0;info.hidden=true}if(tk){map.removeLayer(tk);tk=null;tkKey=""}svMode(false)}
  // true when Storm view is on the map or has said why it isn't; false sends load() to the old Iowa State pictures
  async function loadStorm(g,keep){if(!svCan()||noGL)return false;svMode(true);svUI();if(!S.site)S.site=nearestSite(map.getCenter());const s=svSite();if(!s)return false;const c=map.getCenter(),code=svCode();let r;
    const clear=()=>{dropSmooth();clearTimeout(timer);layers.forEach(l=>map.removeLayer(l));layers=[];S.frames=[]};
    try{r=await smTry(()=>nxList({la:c.lat,lo:c.lng},code,s,S.n*5,svStep(),S.lock===S.site),[900])}
    catch(e){if(g!==gen||_rmap!==map)return true;console.warn("storm view:",e.message);const none=/close/.test(e.message);if(!none&&S.sv==="refl"&&!pro)return false;if(keep&&pro&&S.frames.length&&Date.now()-S.frames[S.frames.length-1].t<18e5)return true;
      clear();if(pro)pro.show(S.sv,"",s);if(tk)tk.remove();ticks.replaceChildren();loadEl.textContent="";info.hidden=true;drawKey();drawRing();when.textContent=!none?"This isn't loading right now. Trying again soon.":S.lock===S.site?`${icao(site())} isn't sending this right now. Try another radar.`:"No radar close by is sending this right now.";return true}
    if(g!==gen||_rmap!==map)return true;
    if(!pro){let l;try{l=new Pro({pane:"smooth",attribution:"Radar: NWS NEXRAD"});clear();l.addTo(map)}catch(e){noGL=true;console.warn("storm view:",e.message);return false}pro=l;svOp();l.on("lost",()=>{if(pro===l){pro=null;map.removeLayer(l);load()}})}
    if(r.site.id!==S.site){S.site=r.site.id;save();drawSites();VW.reload()}
    const was=S.frames[S.i],end=!S.frames.length||S.i>=S.frames.length-1,names=r.names;S.frames=names.map(name=>({t:new Date(nxTime(name)),name}));let i=names.length-1;if(!end&&was)S.frames.forEach((f,j)=>{if(j&&f.t<=was.t||!j)i=j});
    scrub.step=1;scrub.max=names.length-1;ticks.replaceChildren(...names.map(()=>h("i")));head();drawKey();drawRing();show(i);if(!keep)setPlay(S.playing);svFiles(names);svTracks();return true}
  // the newest scan first, then back in time, three at once
  async function svFiles(names){const run=++svLd,Q=[...names].reverse().filter(n=>!PX.has(n)),live=()=>run===svLd&&pro&&_rmap===map;
    const one=async()=>{while(Q.length&&live()){await nxGet(Q.shift()).catch(e=>console.warn("radar scan:",e.message));if(live()&&!moving)show(S.i)}};await Promise.all([one(),one(),one()]);if(!live())return;
    const used=new Set([...names,...VW.names()]);for(const n of PX.keys()){if(PX.size<=40)break;if(!used.has(n)){PX.delete(n);pro.drop(n)}}}
  function showStorm(k){S.i=k;scrub.value=k;const f=S.frames[k];if(!f)return;let j=k;while(j>=0&&!PX.has(S.frames[j].name))j--;if(j<0)j=S.frames.findIndex(x=>PX.has(x.name));const on=S.frames[j];pro.show(S.sv,on?on.name:"",svSite());
    const nr=S.frames.filter(x=>PX.has(x.name)).length;loadEl.textContent=nr<S.frames.length?`Loading ${nr}/${S.frames.length}`:"";[...ticks.children].forEach((t,i)=>t.classList.toggle("on",i===k));
    when.textContent=on?`${fmtT(on.t)} · ${ago(on.t)}`+(j===S.frames.length-1?" · latest":""):"Loading…";svMark();svSay();VW.sync(+(on||f).t)}
  // what is under the mouse, or the last spot tapped
  let spot=null;
  function svSay(){if(!pro)return;const f=S.frames[S.i],s=svSite();if(!spot||!f||!s||!PX.has(f.name)){info.hidden=true;return}const p=PR[S.sv],q=nxRead(f.name,S.sv,s,spot.lat,spot.lng),T=p.tilts[Math.min(S.tilt,p.tilts.length-1)];
    const[a,b]=q.far?["Out of range","pick a closer radar"]:q.fold?["No reading","the radar can't be sure this far out"]:q.v==null?["Nothing here",""]:p.say(q.v),el=S.sv==="vel"?.5:parseFloat(T[1]||0),
      ft=el&&!q.far?Math.round((q.d*Math.sin(el*Math.PI/180)+q.d*q.d/(2*8495e3))*3.281/100)*100:0;      // how high the middle of the beam is there (it rises, and the earth curves away)
    info.hidden=false;info.replaceChildren(h("b",{text:a}),h("span",{text:(b?b+" · ":"")+`${Math.round(q.d/1609.344)} mi ${["N","NE","E","SE","S","SW","W","NW"][Math.round(q.az/45)%8]} of ${icao(site())}`+(ft?` · beam ${ft.toLocaleString("en-US")} ft up`:"")}))}
  // where the radar's own computer expects each strong storm to go in the next hour
  const tbtn=h("button",{class:"rs-tool",hidden:true,"aria-pressed":String(S.trk),title:"Storm tracks: a dot every 15 minutes","aria-label":"Show where strong storms are headed",onclick(){S.trk=!S.trk;tbtn.setAttribute("aria-pressed",String(S.trk));save();svMark()}});
  tbtn.innerHTML='<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="5" cy="19" r="2.6" fill="currentColor"/><path d="M7 17 20 4M9.5 11l3.5 3.5M13.5 6.5l4 4"/></svg>';rbtn.after(tbtn);
  const svMark=()=>{if(tk)tk[pro&&S.trk&&tkSite===S.site&&S.i===S.frames.length-1&&map.getZoom()>=7?"addTo":"remove"](map)};
  async function svTracks(){const s=svSite();try{const r=await nxTracks(s,tkSite===s.id?tkKey:"");if(!r||!pro||S.site!==s.id)return;if(!map.getPane("tracks"))map.createPane("tracks").style.zIndex=465;if(tk)tk.remove();tk=L.layerGroup();tkKey=r.key;tkSite=s.id;
      for(const x of r.L){const a=x.Q[0],b=x.Q[x.Q.length-1],dy=b[0]-a[0],dx=(b[1]-a[1])*Math.cos(a[0]*Math.PI/180),mph=Math.round(Math.hypot(dx,dy)*69.1/((x.Q.length-1)/4)),way=["north","northeast","east","southeast","south","southwest","west","northwest"][Math.round(Math.atan2(dx,dy)*4/Math.PI+8)%8];
        nxTrack(x.Q,"tracks").addTo(tk);L.circleMarker(a,{pane:"tracks",radius:14,stroke:false,fillOpacity:0}).bindPopup(h("div",{class:"rs-pop"},[h("b",{text:mph<4?"This storm is barely moving":`Moving ${way} at ${mph} mph`}),h("span",{text:`Strongest: ${x.z} dBZ. The white dots are 15 minutes apart, if it keeps going the same way.`})])).addTo(tk)}svMark()}catch(e){console.warn("storm tracks:",e.message)}}
  // Storm view moves on to the next radar as the map is dragged there. A radar picked by its dot stays until the map is far from it.
  function svFollow(){if(!pro)return;clearTimeout(svT);svT=setTimeout(()=>{if(!pro||_rmap!==map||map.getZoom()<6.5)return;const c=map.getCenter(),at={la:c.lat,lo:c.lng},s=svSite();if(!s||S.lock===s.id&&km(at,s)<300)return;S.lock="";
    const b=NXS.reduce((a,x)=>km(at,x)<km(at,a)?x:a);if(b!==s&&km(at,b)+25<km(at,s)&&svTry!==b.id){svTry=b.id;S.site=b.id;save();drawSites();avail=null;products();load()}},400)}
  function tick(){if(!S.frames.length)return;let n=S.i;
    for(let k=1;k<=S.frames.length;k++){const j=(S.i+k)%S.frames.length;if(pro?PX.has(S.frames[j].name):layers[j]&&layers[j]._ok){n=j;break}}
    if(!moving)show(n);timer=setTimeout(tick,(n===S.frames.length-1?1200:125)/S.speed)}
  function setPlay(p){S.playing=p;play.textContent=p?"❚❚":"▶";play.setAttribute("aria-label",p?"Pause loop":"Play loop");clearTimeout(timer);cancelAnimationFrame(timer);if(sm){hold=p&&S.i>=scrub.max-.05?700:0;last=performance.now();if(p)timer=requestAnimationFrame(glide);return}if(p)timer=setTimeout(tick,700/S.speed)}
  play.onclick=()=>setPlay(!S.playing);
  scrub.oninput=()=>{setPlay(false);show(+scrub.value)};
  spd.onchange=()=>{S.speed=+spd.value;save();if(S.playing)setPlay(true)};nsel.onchange=()=>{S.n=+nsel.value;save();load();VW.reload()};
  op.oninput=()=>{S.op=+op.value;save();if(sm)sm.setOpacity(S.op/100);else if(pro)svOp();else show(S.i)};
  document.addEventListener("keydown",e=>{if(!mapEl.isConnected||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))return;
    if(e.key===" "&&e.target.closest&&e.target.closest("button,a,summary"))return;      // Space presses the button that has the keyboard focus
    if(e.key===" "){e.preventDefault();setPlay(!S.playing)}else if(e.key==="ArrowRight"||e.key==="ArrowLeft"){setPlay(false);if(sm){const m=+scrub.max,k=S.i+(e.key==="ArrowRight"?2:-2);show(k>m+1.9?0:k<-1.9?m:k);return}show((S.i+(e.key==="ArrowRight"?1:-1)+S.frames.length)%S.frames.length)}});
  const iso=d=>d.toISOString().slice(0,16)+"Z",stamp=s=>s.replace(/[-:TZ]/g,"").slice(0,12);
  let gen=0,noGL=false;
  // Satellite on the same map and play bar: NASA's GOES tiles (one every 10 minutes), West or East by where the map is.
  // If NASA's tiles are down, the newest infrared picture from Iowa State stands in.
  async function satFrames(){const west=map.getCenter().lng<-112,lay=`GOES-${west?"West":"East"}_ABI_GeoColor`,base=`https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/${lay}/default/`,Z="GoogleMapsCompatible_Level7";
    const at=t=>t.toISOString().slice(0,19)+"Z";
    let last=Math.floor((Date.now()-3e5)/6e5)*6e5,ok=false;
    for(let k=0;k<12&&!ok;k++,last-=ok?0:6e5){try{const r=await fetch(`${base}${at(new Date(last))}/${Z}/4/${west?6:6}/${west?2:4}.png`);ok=r.ok;if(ok)break}catch(e){break}}
    if(!ok)return[{key:"satir"+Math.floor(Date.now()/6e5),url:`${TILE}goes_${west?"west":"east"}_conus_ch13/{z}/{x}/{y}.png?t=${Math.floor(Date.now()/3e5)}`,t:new Date(),latestOnly:true,sat:true}];
    return Array.from({length:12},(_,k)=>{const t=new Date(last-(11-k)*6e5);return{key:lay+at(t),url:`${base}${at(t)}/${Z}/{z}/{y}/{x}.png`,t,sat:true,nz:7}})}
  async function frameList(prod=S.prod){
    if(prod==="HRRR"){                  // the run's real start time comes from the tile provider, so each frame has its true hour
      const j=await fetch(IEM+"/data/gis/images/4326/hrrr/refp_1080.json?t="+Math.floor(Date.now()/3e5)).then(r=>{if(!r.ok)throw 0;return r.json()}),init=Date.parse(j.model_init_utc),run=stamp(new Date(init).toISOString());
      const rn=new Date(init).toLocaleTimeString([],{hour:"numeric"});
      return Array.from({length:18},(_,i)=>({url:`${TILE}hrrr::REFP-F${String((i+1)*60).padStart(4,"0")}-${run}/{z}/{x}/{y}.png`,t:new Date(init+(i+1)*36e5),run:rn})).filter(f=>f.t>Date.now())
        .map(f=>({...f,label:"+"+(Math.round((f.t-Date.now())/36e5)||"under 1")+" h"}))}
    if(prod==="SAT")return satFrames();
    if(prod==="MOSAIC"){const now=Math.floor(Date.now()/3e5)*3e5,ms=Array.from({length:S.n},(_,k)=>(S.n-1-k)*5);
      // the last 55 minutes have their own tile names; older frames are asked for by time
      return ms.map(m=>{const t=new Date(now-m*6e4);return{key:"us"+t.toISOString(),url:m>55?`${TILEC}ridge::USCOMP-N0Q-${stamp(t.toISOString())}/{z}/{x}/{y}.png`:`${TILE}nexrad-n0q-900913${m?"-m"+String(m).padStart(2,"0")+"m":""}/{z}/{x}/{y}.png?t=${now}`,t}})}
    if(!S.site)return[];
    const end=new Date(),start=new Date(Date.now()-(S.n*5+15)*6e4);
    try{const j=await fetch(`${IEM}/json/radar.py?operation=list&radar=${S.site}&product=${prod}&start=${iso(start)}&end=${iso(end)}`).then(r=>r.json());
      const sc=(j.scans||[]).slice(-S.n);
      if(sc.length)return sc.map(s=>({url:`${TILEC}ridge::${S.site}-${prod}-${stamp(s.ts)}/{z}/{x}/{y}.png`,t:new Date(s.ts)}))}catch(e){}
    return [{url:`${TILE}ridge::${S.site}-${prod}-0/{z}/{x}/{y}.png?t=${Math.floor(Date.now()/12e4)}`,t:new Date(),latestOnly:true}]}
  let weakWas=S.weak;
  // Future and Satellite have one fixed loop
  function loopMenu(){const fix=S.prod==="HRRR"||S.prod==="SAT";nsel.hidden=fix;nsel.value=String(S.n)}
  async function load(keep){
    const g=++gen;if(S.prod!=="N0B")dropStorm();head();drawKey();loopMenu();let fr=[];
    if(S.prod==="N0B"&&await loadStorm(g,keep))return;if(g!==gen||_rmap!==map)return;
    if(await loadSmooth(g))return;if(g!==gen||_rmap!==map)return;
    if(sm){dropSmooth();S.frames=[];S.i=0;drawKey();keep=false}
    try{fr=await frameList()}catch(e){}if(g!==gen||_rmap!==map)return;
    if(!fr.length){if(keep)return;layers.forEach(l=>map.removeLayer(l));layers=[];S.frames=[];ticks.replaceChildren();setPlay(false);S.playing=true;loadEl.textContent="";when.textContent=S.prod==="HRRR"?"Future radar isn't available right now.":"Finding your nearest radar…";drawRing();return}
    const K=f=>f.key||f.url;
    if(keep&&fr.length&&S.frames.length&&K(fr[fr.length-1])===K(S.frames[S.frames.length-1]))return;     // nothing new
    const old=layers,byUrl=new Map(weakWas!==S.weak?[]:old.map(l=>[l._key||l._url,l]));if(weakWas!==S.weak){old.forEach(l=>map.removeLayer(l));weakWas=S.weak}S.frames=fr;
    layers=fr.map(f=>{if(byUrl.has(K(f))){const l=byUrl.get(K(f));byUrl.delete(K(f));return l}   // already downloaded: keep it
      const o={opacity:0,zIndex:300,maxZoom:13,maxNativeZoom:f.nz||(S.prod==="HRRR"||S.prod==="MOSAIC"||S.prod==="SAT"?8:11),className:"rs-radar",keepBuffer:1,updateWhenZooming:false};
      const l=P()[2]==="refl"&&!S.weak?new ReflLayer(f.url,o):L.tileLayer(f.url,{...o,...(f.sat?{attribution:f.nz?"Satellite: NASA GIBS, NOAA GOES":"Satellite: NOAA GOES via IEM"}:{})});l._key=K(f);
      l.on("loading",()=>{l._ok=false;l._got=l._err=0});l.on("tileload",()=>{l._got=(l._got||0)+1});l.on("tileerror",()=>{l._err=(l._err||0)+1});
      l.on("load",()=>{l._ok=true;l._bad=!!l._err&&!l._got;if(!S.playing)show(S.i)});
      return l.addTo(map)});
    setTimeout(()=>byUrl.forEach(l=>map.removeLayer(l)),900);
    scrub.max=Math.max(0,fr.length-1);ticks.replaceChildren(...fr.map(()=>h("i")));
    show(S.prod==="HRRR"?0:fr.length-1);setPlay(fr.length>1&&S.playing);
    if(fr.length===1&&fr[0].latestOnly&&S.prod!=="SAT"&&!layers[0]._bad)when.textContent="Latest scan · this product has no loop here";
    drawRing()}
  function drawRing(){if(ring){map.removeLayer(ring);ring=null}if(!single())return;const s=site();if(s.lat==null)return;ring=L.circle([s.lat,s.lon],{radius:pro?46e4:230e3,color:"#ffffff",weight:1,opacity:.25,fill:false,dashArray:"4 6",interactive:false}).addTo(map)}
  function pick(id,fly){S.site=S.lock=id;save();drawSites();if(!single()){S.prod="N0B";drawProds()}avail=null;products();load();warnings();const s=site();if(fly)map.flyTo([s.lat,s.lon],Math.max(map.getZoom(),7.5),{duration:.8})}
  // the dots are ~10 px and a fingertip ~40, so each dot gets an invisible, larger ring that also takes the tap
  // (phones could only pick a radar by a near-perfect tap). Rings go in first so every dot sits on top of them.
  let dotsOn=false;                         // the radar dots show once you zoom in; on the whole-country map they hid the rain
  function drawSites(){siteLayer.clearLayers();dotsOn=map.getZoom()>=6;if(!dotsOn)return;const go=s=>e=>{L.DomEvent.stop(e);pick(s.id,false)},dots={};
    S.sites.forEach(s=>{const hit=L.circleMarker([s.lat,s.lon],{pane:"sites",radius:TOUCH?20:10,stroke:false,fill:true,fillOpacity:0,bubblingMouseEvents:false});
      hit.on("click",go(s));hit.on("mouseover",()=>dots[s.id]?.openTooltip());hit.on("mouseout",()=>dots[s.id]?.closeTooltip());siteLayer.addLayer(hit)});
    S.sites.forEach(s=>{const on=s.id===S.site;
      const m=L.circleMarker([s.lat,s.lon],{pane:"sites",radius:on?(TOUCH?8:7):(TOUCH?5.5:4.5),color:on?"#f2b230":"#cfd8e3",weight:on?3:1.5,fillColor:on?"#f2b230":"#1b2633",fillOpacity:1,bubblingMouseEvents:false});
      m.bindTooltip(`${icao(s)} · ${s.name}`,{direction:"top",offset:[0,-6]});m.on("click",go(s));dots[s.id]=m;siteLayer.addLayer(m)})}
  async function sites(){try{const j=await fetch(`${IEM}/json/radar.py?operation=available&start=${iso(new Date())}`).then(r=>r.json());
      if(_rmap!==map)return;const L2=(j.radars||[]).filter(r=>r.type==="NEXRAD").map(r=>({id:r.id,name:r.name,lat:r.lat,lon:r.lon}));if(L2.length)S.sites=L2;if(!S.site){const c=HOME?{lat:HOME[0],lng:HOME[1]}:map.getCenter();if(HOME||single()){S.site=nearestSite(c);avail=null;products();if(single())load()}}drawSites();head();drawRing();VW.reload()}catch(e){if(single()&&!S.site)when.textContent="The radar list isn't loading right now. US radar still works."}}
  // NWS alerts: live storm-based warnings (tornado, severe thunderstorm, flash flood...) on top, and underneath every
  // watch, warning and advisory issued by county or zone (winter storms, floods, tornado/severe watches), which the
  // site's build slims into data/wawa.json. Tapping any of them shows the NWS statement itself.
  const evRank=e=>/Warning/.test(e)?0:/Watch/.test(e)?1:/Advisory/.test(e)?2:3;
  const sigRank=ps=>({W:0,A:1,Y:2})[(ps||"").split(".")[1]]??3;
  function alertText(box,find){box.replaceChildren(h("small",{text:"Loading the statement…"}));
    find().then(a=>{if(!a){box.replaceChildren(h("small",{text:"The full text isn't available right now. Check weather.gov."}));return}
      const P=a.properties||a;box.replaceChildren(...[P.headline&&h("b",{text:P.headline}),P.description&&h("p",{text:P.description}),P.instruction&&h("p",{class:"rs-instr",text:P.instruction})].filter(Boolean))})
      .catch(()=>box.replaceChildren(h("small",{text:"Couldn't reach the National Weather Service. Try again in a minute."})))}
  function popup(title,area,until,find,extra=[]){const txt=h("div",{class:"rs-txt",hidden:true});
    const more=h("button",{class:"rs-more",text:"Read the statement",onclick(){txt.hidden=!txt.hidden;more.textContent=txt.hidden?"Read the statement":"Hide";if(!txt.hidden&&!txt.childNodes.length)alertText(txt,find)}});
    return h("div",{class:"rs-pop"},[h("b",{text:title}),area&&h("div",{class:"rs-area",text:area}),until&&h("small",{text:"Until "+fmtT(new Date(until))}),...extra,more,txt].filter(Boolean))}
  // What could be checked: a feed that failed must never read as "no warnings". null = still checking.
  let wst=null,minorOn=false,hidMinor=false;
  async function warnings(){if(!S.warn||S.prod==="HRRR"){if(nlList)setTimeout(nlList);map.removeLayer(warnLayer);map.removeLayer(zoneLayer);wlist.hidden=true;return}
    const SVW=S.prod==="N0B"&&svCan();   // in Storm view county alerts are thin outlines, so the radar underneath stays readable
    const cnt={},col={},put=(e,c)=>{cnt[e]=(cnt[e]||0)+1;col[e]=c};
    const [sb,wz]=await Promise.all([
      // storm-based warnings: IEM's live copy first (weather.gov refuses some browsers), weather.gov as the backup
      fetch(IEM+"/geojson/sbw.geojson?t="+Math.floor(Date.now()/60000)).then(r=>{if(!r.ok)throw 0;return r.json()}).then(g=>({features:(g.features||[]).filter(f=>f.geometry&&Date.parse(f.properties.expire_utc||f.properties.expire)>Date.now()&&WARN.some(w=>w[0]===f.properties.ps)).map(f=>{const p=f.properties;
        return{type:"Feature",geometry:f.geometry,properties:{event:p.ps,areaDesc:wfoName(p.wfo),ends:p.expire_utc||p.expire,_pid:p.product_id,parameters:{...(p.hailtag?{maxHailSize:[p.hailtag]}:{}),...(p.windtag?{maxWindGust:[p.windtag+" mph"]}:{})}}}})}))
        .catch(()=>fetch("https://api.weather.gov/alerts/active?status=actual&event="+encodeURIComponent(WARN.map(w=>w[0]).join(",")),{headers:{Accept:"application/geo+json"}}).then(r=>{if(!r.ok)throw 0;return r.json()})).catch(()=>null),
      fetch("data/wawa.json?t="+Math.floor(Date.now()/600000)).then(r=>{if(!r.ok)throw 0;return r.json()}).then(j=>j.t&&!j.down?j:null).catch(()=>null)]);
    if(_rmap!==map||!S.warn||S.prod==="HRRR")return;
    const wt=wz?Date.parse(wz.t.replace(" UTC","Z").replace(" ","T")):0;wst={ok:!!(sb&&wz),old:wt&&Date.now()-wt>90*6e4?wt:0};
    if(wz)wz.features=(wz.features||[]).filter(f=>!(Date.parse(f.properties.x)<Date.now()));
    // zoomed out, only warnings and watches are drawn: every advisory outline at once hid the radar itself
    minorOn=map.getZoom()>=6;const minor=p=>sigRank(p.ps)>1;hidMinor=!minorOn&&!!wz&&wz.features.some(f=>minor(f.properties));
    if(wz){zoneLayer.clearLayers();
      wz.features.filter(f=>minorOn||!minor(f.properties)).slice().sort((a,b)=>sigRank(b.properties.ps)-sigRank(a.properties.ps)).forEach(f=>{const p=f.properties,sig=(p.ps||"").split(".")[1],c=p.c||"#aaa";put(p.e,c);
        L.geoJSON(f,{pane:"zones",renderer:zoneR,smoothFactor:1.5,style:{color:c,weight:SVW?1:sig==="A"?2.4:1.4,dashArray:sig==="A"?"6 5":null,fillColor:c,fillOpacity:SVW?0:sig==="W"?.16:sig==="Y"?.08:0,opacity:SVW?sig==="W"?.7:.4:.9}})
          .bindPopup(()=>popup(p.e,`${p.u.length} ${p.u.length===1?"county or zone":"counties/zones"} · ${wfoName(p.wfo)}`,p.x,
            async()=>{if(p.id!=null)try{const st=await fetch(IEM+"/api/1/vtec/events_status.json").then(r=>r.json()),[ph,sg]=(p.ps||"").split(".");
                const s=(st.data||[]).find(x=>x.wfo===p.wfo&&x.eventid===p.id&&x.phenomena===ph&&x.significance===sg);
                if(s&&s.last_product_id)return{headline:"",description:cleanProduct(await iemText(s.last_product_id))}}catch(e){}
              const j=await fetch("https://api.weather.gov/alerts/active?zone="+encodeURIComponent(p.u[0]),{headers:{Accept:"application/geo+json"}}).then(r=>r.json());
              return(j.features||[]).find(a=>a.properties.event===p.e)||null}),{maxWidth:340}).addTo(zoneLayer)});
      zoneLayer.addTo(map)}
    if(sb){warnLayer.clearLayers();const fs=(sb.features||[]).filter(f=>f.geometry);
      fs.forEach(f=>{const c=(WARN.find(w=>w[0]===f.properties.event)||[0,"#fff"])[1];put(f.properties.event,c);
        L.geoJSON(f,{pane:"warn",renderer:warnR,smoothFactor:1.5,style:{color:c,weight:2.5,fillOpacity:SVW?0:.08,fillColor:c}}).bindPopup(()=>{const p=f.properties;
          return popup(p.event,p.areaDesc,p.ends||p.expires,async()=>p._pid?{headline:"",description:cleanProduct(await iemText(p._pid))}:f,[...(p.parameters&&p.parameters.maxHailSize?[h("div",{text:"Hail up to "+p.parameters.maxHailSize[0]+" in"})]:[]),...(p.parameters&&p.parameters.maxWindGust?[h("div",{text:"Gusts to "+p.parameters.maxWindGust[0]})]:[])])},{maxWidth:340}).addTo(warnLayer)});
      warnLayer.addTo(map);VW.warn()}
    const top=Object.entries(cnt).sort((a,b)=>priOf(a[0])-priOf(b[0])||evRank(a[0])-evRank(b[0])||b[1]-a[1]);
    wlist.hidden=!top.length;wlist.replaceChildren(...top.slice(0,6).map(([e,n])=>h("span",{},[h("i",{style:"background:"+col[e]}),`${n} ${e}`])),...(top.length>6?[h("span",{text:`+${top.length-6} more`})]:[]));if(nlList)nlList()}
  // New look: a full-screen button, and a "Warnings in view" list beside the map
  {
    const FSI='<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg>';
    const fsb=h("button",{class:"rs-tool rs-fs",title:"Full screen","aria-label":"Full screen","aria-pressed":"false"});fsb.innerHTML=FSI;
    const setFs=on=>{document.body.classList.toggle("rsfull",on);fsb.setAttribute("aria-pressed",String(on));fsb.title=on?"Exit full screen":"Full screen";fsb.setAttribute("aria-label",fsb.title);setTimeout(()=>map.invalidateSize(),60)};
    fsb.onclick=()=>setFs(!document.body.classList.contains("rsfull"));
    document.addEventListener("keydown",e=>{if(e.key==="Escape"&&document.body.classList.contains("rsfull"))setFs(false)});
    box.querySelector(".rs-tools").append(fsb);
    const lst=h("div",{class:"nl-wl"}),side=h("aside",{class:"nl-rside"},[h("div",{class:"nl-rcard"},[h("div",{class:"nl-rh"},[h("h2",{text:"Warnings, worst first"}),h("small",{class:"nl-rn"})]),lst]),
      h("p",{class:"nl-rsrc",text:"US radar from NOAA's MRMS, a new scan every 2 minutes; the movement between scans is estimated. Storm view is each NWS NEXRAD radar's own scans, drawn as they came in. Warnings from the National Weather Service. Tap a row to see them."})]);
    box.classList.add("nl-rbox");box.append(side);
    // Final mockup: title row with Radar/Satellite and the products above the map, map style on the map, color key and source under it
    const scopeEl=box.querySelector(".rscope"),src=side.querySelector(".nl-rsrc");
    box.before(h("div",{class:"nl-rtitle"},[h("h1",{text:"Radar"}),sw,prodBar]),svBar);
    box.querySelector(".rs-id").after(h("div",{class:"nl-bm"},[bmsel]));
    scopeEl.after(h("div",{class:"nl-rbelow"},[key,svHelp,src]));
    if(document.documentElement.classList.contains("phone")){const o=document.querySelector(".rs-opts");if(o){o.classList.add("nl-ropts");scopeEl.after(o)}}   // phone: loop, speed and opacity as a row under the map
    // right now near you (the town picked on My Forecast)
    const nowC=h("div",{class:"nl-rcard nl-rnow"},[h("h2",{text:"Right now near you"}),h("p",{class:"nl-wnone",text:"Loading…"})]);side.prepend(nowC);
    (async()=>{try{const a=typeof myTown==="function"?myTown():null;if(!a){nowC.querySelector("p").replaceChildren(h("a",{href:"forecast.html",text:"Pick your town"})," to see its weather here.");return}
      const o=await nwsObs(a),F=c=>c==null?null:Math.round(c*9/5+32),t=F(o.temperature.value),w=o.windSpeed.value==null?null:Math.round(o.windSpeed.value/1.609),d=o.windDirection.value,tx=(o.textDescription||"").toLowerCase();
      const ic=/snow|flurr/.test(tx)?"🌨️":/thunder/.test(tx)?"⛈️":/rain|drizzle|shower/.test(tx)?"🌧️":/fog|mist|haze/.test(tx)?"🌫️":/overcast|cloudy/.test(tx)?(/partly|mostly clear/.test(tx)?"⛅":"☁️"):(a.lat!=null&&typeof sunUp==="function"&&!sunUp(a.lat,a.lon)?"🌙":"☀️");
      nowC.replaceChildren(h("h2",{text:"Right now near you"}),h("div",{class:"nl-rnowb"},[h("span",{class:"nl-rnowi"},[wxi(ic)]),h("b",{text:t==null?"–":t+"°"}),h("div",{},[h("span",{text:o.textDescription||""}),h("span",{text:w==null?"":w<1?"Calm":`${d==null?"":["N","NE","E","SE","S","SW","W","NW"][Math.round(d/45)%8]+" "}${w} mph`})])]),
        h("small",{class:"nl-rwhere",text:a.n}))}catch(e){nowC.querySelector("p").textContent="Current conditions aren't available right now."}})();
    let openEv=null;
    nlList=()=>{const B=map.getBounds(),items=[];
      [[warnLayer,0],[zoneLayer,1]].forEach(([grp,z])=>{if(!map.hasLayer(grp))return;grp.eachLayer(g=>{let b;try{b=g.getBounds()}catch(e){return}if(!b.isValid()||!B.intersects(b))return;
        const f=(g.getLayers&&g.getLayers()[0]||{}).feature;if(!f)return;const p=f.properties;
        const ev=z?p.e:p.event,c=z?(p.c||"#aaa"):((WARN.find(w=>w[0]===p.event)||[0,"#888"])[1]),until=z?p.x:(p.ends||p.expires),area=z?`${(p.u||[]).length} ${(p.u||[]).length===1?"county or zone":"counties/zones"} · ${wfoName(p.wfo)}`:p.areaDesc;
        items.push({ev,c,until,area,g,b,r:z?sigRank(p.ps):-1})})});
      // one row per kind of alert, worst first; a row with several areas opens into its areas
      const G=new Map();items.forEach(it=>{const g=G.get(it.ev)||{ev:it.ev,c:it.c,L:[]};g.L.push(it);G.set(it.ev,g)});
      const rows=[...G.values()].sort((a,b)=>priOf(a.ev)-priOf(b.ev)||evRank(a.ev)-evRank(b.ev)||b.L.length-a.L.length);
      side.querySelector(".nl-rn").textContent=items.length?items.length+" in view":"";
      const wgov=t=>h("p",{class:"nl-wnone nl-wdown"},[t+" ",h("a",{href:"https://www.weather.gov/",target:"_blank",rel:"noopener",text:"Check weather.gov"})]);
      if(S.prod==="HRRR"){lst.replaceChildren(h("p",{class:"nl-wnone",text:"Future radar shows the hours ahead, so today's warnings are hidden here. Pick US radar or Storm view to see them."}));return}
      const wnote=!S.warn||!wst?null:!wst.ok?wgov("Some or all warnings can't be checked right now, so this list may be missing some."):wst.old?wgov(`County and zone alerts are from ${fmtT(new Date(wst.old))}. Newer ones may be missing.`):null;
      const until=it=>it.until&&Date.parse(it.until)>Date.now()?"until "+fmtT(new Date(it.until)):"";
      const go=it=>{map.fitBounds(it.b,{maxZoom:9});it.g.openPopup(it.b.getCenter())};
      lst.replaceChildren(...(wnote?[wnote]:[]),...(rows.length?rows.map(g=>{const one=g.L.length===1,it=g.L[0],op=openEv===g.ev;
          const b=h("button",{class:"nl-w",style:"--wc:"+g.c,"aria-expanded":one?false:String(op),onclick(){if(one){go(it);return}openEv=op?null:g.ev;nlList()}},[
            h("span",{class:"nl-wd",style:"background:"+g.c}),h("b",{text:one?g.ev:`${g.ev}, ${g.L.length} areas`}),h("small",{text:one?[it.area,until(it)].filter(Boolean).join(" · "):op?"Tap an area to read its statement":[...new Set(g.L.map(x=>(x.area||"").split(" · ").pop()))].slice(0,3).join(", ")+(new Set(g.L.map(x=>(x.area||"").split(" · ").pop())).size>3?" and more":"")}),h("em",{text:one?"Read the statement ›":op?"Close":"See them ›"})]);
          return op&&!one?h("div",{class:"nl-wg"},[b,...g.L.slice(0,40).map(x=>h("button",{class:"nl-w2",style:"--wc:"+x.c,onclick(){go(x)}},[h("span",{text:x.area}),h("small",{text:until(x)})]))]):b}):
        wnote?[]:[h("p",{class:"nl-wnone",text:S.warn?(wst?"No watches or warnings in this part of the map right now.":"Checking for warnings…"):"Warnings are turned off (the ⚠ button on the map)."})]),
        ...(S.warn&&hidMinor?[h("small",{class:"nl-wmore",text:"Zoom in to see advisories too."})]:[]))};
    map.on("moveend",()=>nlList())}
  wbtn.onclick=()=>{S.warn=!S.warn;wbtn.setAttribute("aria-pressed",String(S.warn));save();warnings();VW.warn()};
  // tap anywhere: where that is relative to the radar
  map.on("preclick",e=>{if(pro){spot=e.latlng;svSay()}});
  if(!TOUCH){map.on("mousemove",e=>{if(pro&&!moving){spot=e.latlng;svSay()}});map.on("mouseout",()=>{spot=null;svSay()})}
  map.on("click",e=>{if(pro)return;if(!single()||site().lat==null){info.hidden=true;return}const s=site(),R=3958.8,r=Math.PI/180,la1=s.lat*r,la2=e.latlng.lat*r,dl=(e.latlng.lng-s.lon)*r;
    const d=2*R*Math.asin(Math.sqrt(Math.sin((la2-la1)/2)**2+Math.cos(la1)*Math.cos(la2)*Math.sin(dl/2)**2)),b=(Math.atan2(Math.sin(dl)*Math.cos(la2),Math.cos(la1)*Math.sin(la2)-Math.sin(la1)*Math.cos(la2)*Math.cos(dl))/r+360)%360;
    info.hidden=false;info.textContent=`${e.latlng.lat.toFixed(3)}°, ${e.latlng.lng.toFixed(3)}° · ${d.toFixed(1)} mi ${["N","NE","E","SE","S","SW","W","NW"][Math.round(b/45)%8]} of ${icao(s)}`+(d>143?" (beyond this radar's range; pick a closer one)":"")});
  let infoT=0;
  loc.onclick=()=>{if(!navigator.geolocation){info.hidden=false;info.textContent="Location is off. Search your town instead.";return}loc.classList.add("busy");navigator.geolocation.getCurrentPosition(p=>{loc.classList.remove("busy");const{latitude:la,longitude:lo}=p.coords;
      if(me)map.removeLayer(me);me=L.circleMarker([la,lo],{pane:"sites",radius:6,color:"#fff",weight:2,fillColor:"#2f8cff",fillOpacity:1}).addTo(map);
      let best=null,bd=1e9;S.sites.forEach(s=>{const d=(s.lat-la)**2+((s.lon-lo)*Math.cos(la*Math.PI/180))**2;if(d<bd){bd=d;best=s}});
      if(best){S.site=best.id;S.lock="";avail=null;products();drawProds();drawSites();if(single()){load();warnings()}}map.flyTo([la,lo],9,{duration:.8});save()},()=>{loc.classList.remove("busy");info.hidden=false;info.textContent="Location is off. Search your town instead.";clearTimeout(infoT);infoT=setTimeout(()=>info.hidden=true,8000)},{timeout:10000})};
  map.on("movestart zoomstart",()=>{moving=true;layers.forEach((l,j)=>{const c=l.getContainer&&l.getContainer();if(c&&j!==S.i)c.style.display="none"})});
  map.on("moveend",()=>{moving=false;save();if(!sm)show(S.i);svFollow();const near=map.getZoom()>=6;if(near!==dotsOn)drawSites();if(near!==minorOn&&S.warn&&S.prod!=="HRRR")warnings();
    if(S.prod==="SAT"&&S.frames.length&&S.frames[0].nz&&(map.getCenter().lng<-112)!==/West/.test(S.frames[0].key))load()});
  // Storm reports: what people and instruments told the weather service in the last 24 hours (NWS Local Storm Reports through IEM).
  // Reports crowd together, so on a wide view only the biggest one in each spot is drawn; zoom in for the rest.
  map.createPane("lsr");map.getPane("lsr").style.zIndex=480;
  const lsrL=L.layerGroup();let lsr=null,lsrOn=false,lsrK="",lsrN=0;
  const lsrCard=e=>L.popup({className:"lsr-pop",maxWidth:270}).setLatLng([e.lat,e.lon]).setContent(h("div",{},[h("b",{text:`${e.name}${e.v!=null?": "+e.val:""}`}),h("span",{text:`${e.city}, ${e.st} · ${fmtT(new Date(e.t))}`}),e.rem?h("p",{text:e.rem.length>260?e.rem.slice(0,257)+"…":e.rem}):null,h("small",{text:`Reported by: ${e.src||"not given"} · ${wfoName(e.wfo)}`})])).openOn(map);
  function lsrDraw(){lsrL.clearLayers();if(!lsrOn||!lsr)return;const z=map.getZoom(),b=map.getBounds().pad(.05),px=z>=9?14:z>=7?26:34,took=[];
    for(const e of lsr){if(lsrK&&e.k!==lsrK||!b.contains([e.lat,e.lon]))continue;const q=map.latLngToContainerPoint([e.lat,e.lon]);if(took.some(p=>Math.abs(p.x-q.x)<px&&Math.abs(p.y-q.y)<px*.8))continue;took.push(q);
      const G=LSR[e.k];L.marker([e.lat,e.lon],{pane:"lsr",keyboard:true,alt:`${e.name} ${e.val||""} ${e.city}`,icon:L.divIcon({className:"lsr-m",html:`<span style="background:${G[1]};color:${G[2]}">${e.mk}</span>`,iconSize:[32,24],iconAnchor:[16,12]})}).on("click",()=>lsrCard(e)).addTo(lsrL)}}
  function lsrPanel(){lsrBox.hidden=!lsrOn;if(!lsrOn)return;const n=k=>lsr?lsr.filter(e=>!k||e.k===k).length:0;
    lsrBox.replaceChildren(h("b",{text:lsr?"Storm reports, last 24 hours":"Loading storm reports…"}),...(lsr?[["","All"],...Object.entries(LSR).map(([k,g])=>[k,g[0]])].filter(([k])=>!k||n(k)).map(([k,t])=>{const i=h("i");if(k)i.style.background=LSR[k][1];
      return h("button",{type:"button","aria-pressed":String(k===lsrK),onclick(){lsrK=k;lsrDraw();lsrPanel()}},[k?i:null,`${t} ${n(k)}`])}):[]))}
  async function lsrLoad(){try{const j=await fetch(IEM+"/geojson/lsr.php?hours=24").then(r=>{if(!r.ok)throw 0;return r.json()});if(_rmap!==map)return;lsr=lsrRead(j);if(lsrK&&!lsr.some(e=>e.k===lsrK))lsrK="";lsrDraw();lsrPanel()}
    catch(e){if(!lsr)lsrBox.replaceChildren(h("b",{text:"Storm reports aren't loading right now. Try again in a minute."}))}}
  rbtn.onclick=()=>{lsrOn=!lsrOn;rbtn.setAttribute("aria-pressed",String(lsrOn));if(lsrOn){lsrL.addTo(map);lsrPanel();lsrDraw();lsrLoad()}else{map.removeLayer(lsrL);map.closePopup();lsrPanel()}};
  map.on("moveend",lsrDraw);if(location.hash==="#reports")rbtn.click();
  // the panels beside and under the map changed its size after the first fit, which cut off the East Coast
  map.invalidateSize(false);if(!S.center&&!HOME)map.fitBounds([[24.5,-124.5],[49.5,-67]],{animate:false});
  if(svCan()){S.sites=NXS.map(s=>({id:s.id,name:s.n,lat:s.la,lon:s.lo}));drawSites()}   // known from the start, so Storm view never waits for Iowa State
  VW.start();drawProds();drawKey();head();sites();products();load();warnings();
  const iv=setInterval(()=>{if(!mapEl.isConnected){clearInterval(iv);return}if(!document.hidden){load(true);warnings();VW.reload();if(lsrOn&&++lsrN%3===0)lsrLoad()}},120000);
}

// ---------- Satellite pictures: NOAA's full-size stills, played with the same bar as the radar. NOAA names every picture by
// its time, so the loop asks for the last two hours by name; a picture that isn't there is skipped.
function satellite(box){
  let sv={};try{sv=JSON.parse(localStorage.getItem("cwx.sat")||"{}")}catch(e){}
  const known=(L,k)=>L.some(x=>x[0]===k)?k:L[0][0],S={band:known(BANDS,sv.band),sect:known(SECT,sv.sect),speed:1,i:0,playing:false,frames:[],gen:0};
  const bsel=h("select",{"aria-label":"Satellite channel"},BANDS.map(([k,n])=>h("option",{value:k,text:n,selected:k===S.band})));
  const ssel=h("select",{"aria-label":"Part of the country"},[...new Set(SECT.map(s=>s[6]))].map(g=>h("optgroup",{label:g},SECT.filter(s=>s[6]===g).map(([k,n])=>h("option",{value:k,text:n,selected:k===S.sect})))));
  const cv=h("canvas",{class:"satcv",role:"img"}),x=cv.getContext("2d"),play=h("button",{class:"rs-play","aria-label":"Play loop",text:"▶"}),scrub=h("input",{type:"range",min:0,max:0,value:0,class:"rs-scrub","aria-label":"Picture time"}),when=h("b",{class:"sat-when",role:"status"}),load=h("span",{class:"rs-load"});
  const spd=h("select",{"aria-label":"Loop speed"},[[.5,"0.5×"],[1,"1×"],[2,"2×"]].map(([v,n])=>h("option",{value:v,text:n,selected:v===1}))),hi=h("a",{target:"_blank",rel:"noopener",text:"Open the largest picture ↗"}),note=h("span");
  const sec=()=>SECT.find(s=>s[0]===S.sect),dir=()=>{const s=sec();return`${STAR}GOES${s[2]}/ABI/${s[0]==="CONUS"?"CONUS":"SECTOR/"+s[0]}/${S.band}/`};
  const name=ms=>{const d=new Date(ms),s=sec(),p=(v,n)=>String(v).padStart(n,"0"),doy=Math.floor((ms-Date.UTC(d.getUTCFullYear(),0,1))/864e5)+1;return`${d.getUTCFullYear()}${p(doy,3)}${p(d.getUTCHours(),2)}${p(d.getUTCMinutes(),2)}_GOES${s[2]}-ABI-${s[0]}-${S.band}-${s[3]}.jpg`};
  const pic=u=>new Promise((ok,no)=>{const im=new Image();im.onload=()=>ok(im);im.onerror=no;im.src=u});
  let timer=0;
  function show(k){const f=S.frames[k];if(!f)return;S.i=k;scrub.value=k;if(cv.width!==f.im.naturalWidth||cv.height!==f.im.naturalHeight){cv.width=f.im.naturalWidth;cv.height=f.im.naturalHeight}x.drawImage(f.im,0,0);
    const m=f.t?Math.round((Date.now()-f.t)/6e4):null;when.textContent=f.t?`${new Date(f.t).toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit"})} · ${m<60?m+" min ago":Math.floor(m/60)+" h "+m%60+" min ago"}`:"Latest picture";cv.setAttribute("aria-label",`${sec()[1]} from space, ${when.textContent}`)}
  function tick(){if(!cv.isConnected||!S.playing)return;if(S.frames.length>1){const n=(S.i+1)%S.frames.length;show(n);timer=setTimeout(tick,(n===S.frames.length-1?1300:220)/S.speed)}else timer=setTimeout(tick,300)}
  function setPlay(p){S.playing=p;play.textContent=p?"❚❚":"▶";play.setAttribute("aria-label",p?"Pause loop":"Play loop");clearTimeout(timer);if(p){older();timer=setTimeout(tick,200)}}
  // the newest picture first; the older eleven are only downloaded when someone presses play or moves the slider
  async function start(){const g=++S.gen,s=sec(),step=s[4]*6e4,off=s[5]*6e4,was=S.playing;clearTimeout(timer);S.frames=[];S.asked=false;scrub.max=0;load.textContent="Loading…";
    try{localStorage.setItem("cwx.sat",JSON.stringify({band:S.band,sect:S.sect}))}catch(e){}
    hi.href=dir()+(s[0]==="CONUS"?"2500x1500":s[0]==="ak"?"2000x2000":s[0]==="hi"?"2400x2400":"2400x2400")+".jpg";note.textContent=`${BANDS.find(b=>b[0]===S.band)[1]} · ${s[1]} · GOES-${s[2]} (${s[2]===19?"East":"West"})`;
    let t=Math.floor((Date.now()-off)/step)*step+off,f=null;
    for(let k=0;k<10&&!f;k++,t-=step){try{f={im:await pic(dir()+name(t)),t};break}catch(e){}if(g!==S.gen)return}
    if(!f)try{f={im:await pic(dir()+s[3]+".jpg?t="+Math.floor(Date.now()/3e5)),t:0}}catch(e){}
    if(g!==S.gen||!cv.isConnected)return;load.textContent="";
    if(!f){when.textContent="NOAA's pictures aren't loading right now. Try again in a few minutes.";x.clearRect(0,0,cv.width,cv.height);play.disabled=true;return}
    play.disabled=!f.t;S.newest=f.t;S.frames=[f];show(0);if(was&&f.t)setPlay(true);else setPlay(false)}
  async function older(){if(S.asked||!S.newest)return;S.asked=true;const g=S.gen,step=10*6e4;let got=0;const N=11;load.textContent=`Loading 0/${N}`;
    await Promise.all(Array.from({length:N},(_,k)=>S.newest-(k+1)*step).map(t=>pic(dir()+name(t)).then(im=>({im,t})).catch(()=>null).then(f=>{if(g!==S.gen)return;got++;load.textContent=got<N?`Loading ${got}/${N}`:"";
      if(f){const cur=S.frames[S.i];S.frames.push(f);S.frames.sort((a,b)=>a.t-b.t);S.i=S.frames.indexOf(cur);scrub.max=S.frames.length-1;scrub.value=S.i}})));
    if(g===S.gen&&S.frames.length<2){setPlay(false);when.textContent+=" · no loop for this view right now"}}
  play.onclick=()=>setPlay(!S.playing);scrub.onpointerdown=()=>older();scrub.oninput=()=>{setPlay(false);show(+scrub.value)};spd.onchange=()=>{S.speed=+spd.value};
  bsel.onchange=()=>{S.band=bsel.value;start()};ssel.onchange=()=>{S.sect=ssel.value;start()};
  box.append(h("div",{class:"card satcard"},[h("div",{class:"satsel"},[h("label",{},[h("span",{text:"View"}),ssel]),h("label",{},[h("span",{text:"Channel"}),bsel])]),cv,
      h("div",{class:"satbar"},[play,h("div",{class:"rs-tl"},[scrub]),when,load,spd]),h("div",{class:"meta"},[note,hi])]),
    h("p",{class:"rsrc"},["Pictures: NOAA/NESDIS Center for Satellite Applications and Research. Want clouds under the warnings and your town? ",h("a",{href:"#satmap",text:"See satellite on the radar map",onclick(){setTimeout(radar)}}),"."]));
  start();const iv=setInterval(()=>{if(!cv.isConnected){clearInterval(iv);return}if(!document.hidden&&!S.playing&&S.i===S.frames.length-1)start()},300000)}
window.radar=radar;
