// The Models page's map: the browser draws the model's own numbers (scripts/grids.py), so people can drag, zoom,
// read any spot and turn layers on and off. Loaded by app.js.
window.openInteractive=(()=>{
"use strict";
const el=(t,a={},...k)=>{const e=document.createElement(t);for(const n in a){if(n==="text")e.textContent=a[n];else if(n==="on")for(const v in a.on)e["on"+v]=a.on[v];else e.setAttribute(n,a[n])}e.append(...k.filter(Boolean));return e};
// Every map of every model. Names, units and colour scales come from the site manifest; this table says which numbers a map is
// drawn from (scripts/grids.py saves them) and which layers go on with it. Not listed: the map's own numbers, "x_" + its id.
const WU=["i_u","j_v"],SP={
  t2m:{f:"a_t2m",on:["nums"]},ptype:{f:"b_ptype",on:["press","hl"]},ptype_d:{f:"b_ptype",on:["press","hl","thk"]},ptype1:{on:["press","hl"]},ptype3:{on:["press","hl"]},snow_tot:{f:"c_snow",on:["nums"]},qpf_tot:{f:"d_rain",on:["nums"]},
  gust:{f:"e_gust",on:["wind"]},mslp:{f:"g_msl",on:["press","hl"]},wind10:{f:WU,on:["wind"]},tcwind:{f:WU,k:1/1.15078,on:["press","wind"]},z500:{f:"h_z500",on:["hgt"]},
  vort500:{f:"f_vort",w:["w_u500","w_v500"],on:["hgt"]},vort700:{h:"l_z700",w:["w_u700","w_v700"],on:["hgt"]},vort850:{h:"m_z850",w:["w_u850","w_v850"],on:["hgt"]},
  jet250:{f:["w_u250","w_v250"],on:["wind"]},shear6:{f:["w_ushr6","w_vshr6"],on:["wind"]},wave_h:{on:["wind"]},mslp_anom:{on:["press","hl"]},z500_anom:{on:["hgt"]},
  refc:{},simir:{},cape:{},cloud:{},wave_p:{},swell_h:{},lows:{f:"g_msl",r:["x_lows"],on:["press"]},mem24:{x:["x_mem24_p"],on:["press"]},stories:{x:["x_stories_p"],on:["press"]},pwat:{},uh:{},hail:{},stp:{},srh1:{},srh3:{},
  rh2:{},the2:{w:WU,on:["press","wind"]},wetb:{on:["nums"]},feels:{on:["nums"]},tchg24:{},qpf12:{},snow12:{on:["nums"]},snow_kuch24:{on:["nums"]},lclh:{},fosb:{},z12:{on:["hgt"]},z500_sd:{on:["hgt"]},mslp_sd:{on:["press","hl"]},pwat_sd:{},
  // more of our ensemble (scripts/blend/side_ens.py)
  q24p10:{},q24p50:{},q24p90:{},q24pmm:{},p_sn1:{},p_sn3:{},p_sn6:{},p_sn12:{},p_q05:{},p_q1:{},p_q2:{},p_frz:{},p_zero:{},p_hot:{},p_w25:{},p_c500:{},p_tyr:{},p_tys:{},p_tyi:{},q7an:{},z5d:{},t85d:{},msl5d:{},epw:{},ecl:{},
  snop10:{on:["nums"]},snop50:{on:["nums"]},snop90:{on:["nums"]},snopmm:{on:["nums"]},snomax:{on:["nums"]},t2p10:{on:["nums"]},t2p90:{on:["nums"]},ej250:{f:["w_uej","w_vej"],on:["wind"]},
  // high-detail maps of our short range (scripts/blend/side_hr.py)
  snod:{on:["nums"]},snodp:{on:["nums"]},wvsat:{},refpt:{on:["press"]},ehi1:{},cape3:{},etop:{},vil:{},ltg:{},uh3:{},uhrun:{},hailrun:{},gustrun:{on:["nums"]},refrun:{},updraft:{},ref10:{},
  // from the layers between (scripts/blend/side_up.py)
  soilw:{},lcc:{},mcc:{},hcc:{},dgzw:{},sqp:{on:["press"]},
  cross:{},ehi3:{},li:{},frzl:{on:["nums"]},tmaxc:{on:["nums"]},kratio:{on:["nums"]},
  wind200:{f:["w_u200","w_v200"],h:"n_z200",on:["wind","hgt"]},wind300:{f:["w_u300","w_v300"],h:"n_z300",on:["wind","hgt"]},wind925:{f:["w_u925","w_v925"],h:"n_z925",on:["wind","hgt"]},t500n:{w:["w_u500","w_v500"],on:["hgt","wind"]},t700n:{h:"l_z700",w:["w_u700","w_v700"],on:["hgt","wind"]},rh925:{h:"n_z925",w:["w_u925","w_v925"],on:["hgt","wind"]},
  rh850:{h:"m_z850",w:["w_u850","w_v850"],on:["hgt","wind"]},rh700:{h:"l_z700",w:["w_u700","w_v700"],on:["hgt","wind"]},rh500:{w:["w_u500","w_v500"],on:["hgt","wind"]},rh300:{h:"n_z300",w:["w_u300","w_v300"],on:["hgt","wind"]},rh200:{h:"n_z200",w:["w_u200","w_v200"],on:["hgt","wind"]},td925:{h:"n_z925",w:["w_u925","w_v925"],on:["hgt","wind"]},
  td850:{h:"m_z850",w:["w_u850","w_v850"],on:["hgt","wind"]},omg850:{h:"m_z850",on:["hgt"]},omg700:{h:"l_z700",on:["hgt"]},omg500:{on:["hgt"]},tadv700:{h:"l_z700",w:["w_u700","w_v700"],on:["hgt","wind"]},fgen850:{h:"m_z850",on:["hgt"]},
  okubo:{h:"m_z850",on:["hgt"]},qdiv:{h:"n_z300",on:["hgt"]},lap03:{on:["hgt"]},pv2p:{w:["w_upv","w_vpv"],on:["wind"]},pv330:{w:["w_uis330","w_vis330"],on:["wind"]},isen290:{w:["w_uis290","w_vis290"],on:["wind"]},
  isen300:{w:["w_uis300","w_vis300"],on:["wind"]},ivt:{w:["w_uivt","w_vivt"],on:["wind"]},pv2t:{},
  wind500:{f:["w_u500","w_v500"],on:["wind","hgt"]},wind700:{f:["w_u700","w_v700"],h:"l_z700",on:["wind","hgt"]},wind850:{f:["w_u850","w_v850"],h:"m_z850",on:["wind","hgt"]}};
const HGT={h_z500:["500 mb heights",6],l_z700:["700 mb heights",3],m_z850:["850 mb heights",3],n_z925:["925 mb heights",3],n_z300:["300 mb heights",12],n_z200:["200 mb heights",12]};
const OLD={snow:"snow_tot",rain:"qpf_tot",vort:"vort500"};                                  // names in links shared before every map was here
const LAYERS={press:"Pressure lines",hl:"Highs and lows",hgt:"500 mb heights",thk:"Thickness (1000-500 mb)",frz:"Freezing line",wind:"Moving wind",nums:"Numbers at towns",county:"County lines",dark:"Dark map"};
const PLAIN=["press","hl","hgt","frz","wind","nums","county","dark"];                      // layers offered in Simple view
const VIEWS={US:[-96,38.3,64],Northeast:[-74.5,42.6,17],Southeast:[-83,32,20],"Great Lakes":[-85.5,43.8,19],Midwest:[-93,41.5,20],Plains:[-99,38,24],Texas:[-99,31.2,17],Rockies:[-109,41,24],"West Coast":[-120,40,24]};
// The areas of the site's old maps: links to them zoom to the same place here. The ones without a view of their own above are in the Region menu too.
const AREAS={central:["Central",-105,-85,30,45.5],dakotas:["Dakotas",-105.5,-95.5,42,49.5],deepsouth:["Deep South",-95.5,-80.5,28.5,36.8],east:["East",-92,-66.5,29.5,47.6],ilin:["Illinois and Indiana",-92,-84,36.8,42.8],
  ilmo:["Illinois and Missouri",-96,-87,35.8,42.6],midatl:["Mid Atlantic",-83,-72,35.8,42.5],newengland:["New England",-74.5,-66.5,40.5,47.6],ncentral:["North Central",-104,-86,39,49.5],nplains:["North Plains",-108,-94,40,49.5],
  carolinas:["Carolinas",-85,-75,31.8,36.8],ohvalley:["Ohio Valley",-91,-79,35.5,42.5],shenandoah:["Shenandoah",-81,-76.3,37,40.2],scentral:["South Central",-104,-88,26,37.5],sapps:["Southern Appalachians",-87,-79,33.5,38.5],umidwest:["Upper Midwest",-98,-84,41.5,49.5]},
  AREA_AS={nh:"Northern Hemisphere",conus:"US",na:"US",neast:"Northeast",seast:"Southeast",glakes:"Great Lakes"};
// Europe (GFS and Euro) is a second area with its own numbers, borders and towns. Its places are named like the old maps' regions.
const LIM={"":[-145,-50,15,65],eu:[-32,56,29,73],ak:[-180,-125,15,73]},          // west, east, south, north of the numbers, as in scripts/grids.py
  // a view that shows the whole box, whatever the shape of the screen
  fitBox=([a,b,c,d])=>{const y=q=>Math.log(Math.tan(Math.PI/4+q*Math.PI/360))*180/Math.PI,m=(y(c)+y(d))/2;return[(a+b)/2,Math.atan(Math.exp(m*Math.PI/180))*360/Math.PI-90,b-a,1.25*(y(d)-y(c))/(b-a)]},
  VIEWS_EU=Object.fromEntries(Object.entries({Europe:[-11,41,35,70.5],"UK and Ireland":[-11,2.5,49.6,60],"France and Benelux":[-5.5,9.5,42,53.8],"Spain and Portugal":[-10,4.5,35.8,44],"Germany, Alps and Central Europe":[5,23,45,55.2],"Nordic Countries":[4.5,31.5,54.5,71],"Italy and the Adriatic":[6.5,20,36.5,47.2],"Greece, Balkans and Turkey":[15,44,35,47.5],"Eastern Europe and Baltics":[14,41,44.5,60]}).map(([n,b])=>[n,fitBox(b)]));
// Units: follows the site's °F/°C button (which reloads the page)
const VIEWS_AK=Object.fromEntries(Object.entries({Alaska:[-172,-130,53,71.5],"Anchorage and Southcentral":[-156,-143,58.5,63.5],"Southeast Alaska":[-140,-130,54.5,60],"Fairbanks and the Interior":[-157,-141,62.5,67.5],"North Slope":[-167,-141,67,71.6],"Western Alaska":[-168,-155,58,66.5],Hawaii:[-161,-154.3,18.6,22.5]}).map(([n,b])=>[n,fitBox(b)]));
// The global models go on around the whole northern hemisphere: half-degree numbers under the US ones, in the same files ("gridnh/", scripts/grids.py), or for our own 16-day model in its own (scripts/blend/hemi.py). run.nh is that copy of the run.
const LIM_NH=[-460,260,0,84],VIEWS_NH={"Northern Hemisphere":fitBox([-280,80,0,82]),"North Pacific":fitBox([-230,-110,5,70]),"North Atlantic":fitBox([-85,5,5,70]),"North America":fitBox([-172,-50,12,75]),Asia:fitBox([45,150,5,68])},goesFar=k=>k==="cwxai"||hasIn(k,"nh")||GLOBE.includes(k);
// South of the equator, and the maps the hemisphere lacks (totals, and every map of the GLOBE models): numbers that come in after the US ones, in their own place ("wd/", scripts/areas.py). On the page they are run.nh.s, or run.nh itself for the GLOBE models.
const LIM_WD=[-460,260,-78,84],GLOBE=["gfswave","gfssat","gfsplus","ifsplus","gefsx","cfs"],WHOLE=g=>g==="c_snow"||g==="d_rain",VIEWS_WD={"Whole World":fitBox([-280,80,-62,80]),"South America":fitBox([-92,-30,-57,14]),Africa:fitBox([-22,55,-37,39]),"Australia and New Zealand":fitBox([108,182,-49,2]),"Indian Ocean":fitBox([35,115,-45,30]),"South Pacific":fitBox([-215,-65,-62,8])};
// Alaska and Hawaii, and more models over Europe, exist only here (scripts/areas.py). id: name shown before its first run is read, only: the model has no US maps
const MORE={ak:{at:"ak/",ids:["gfs","ifs","nbm","hrrrak"],got:new Map()},eu:{at:"eun/",ids:["aigfs","aifs","ukmo","iconeu","ukv","icond2","arome"],got:new Map()}},ONLY={hrrrak:["ak","HRRR Alaska"],iconeu:["eu","ICON Europe"],ukv:["eu","UK Met Office 2 km","UK and Ireland"],icond2:["eu","ICON-D2","Germany, Alps and Central Europe"],arome:["eu","AROME (France)","France and Benelux"]}      // the third: the place to open at, for a model that covers only that;
const inArea=(a,k)=>(a==="eu"&&EU.get(k))||(MORE[a]&&MORE[a].got.get(k)),areaIds=a=>[...new Set([...(a==="eu"?EU.keys():[]),...MORE[a].got.keys()])];
const moreOf=a=>Promise.all(MORE[a].ids.map(async k=>{try{const r=await fetch(`https://maps.communicatewx.com/${MORE[a].at}live/lane-${k}.json?t=${Date.now()}`,{cache:"no-store"}),e=r.ok&&((await r.json()).models||[])[0];if(e&&e.nh&&(e.params||[]).length)MORE[a].got.set(k,{...e,area:a})}catch(e){}}));
let moreAt=0;const allMore=far=>emb&&!far||Date.now()-moreAt<9e4?Promise.resolve():(moreAt=Date.now(),Promise.all(["ak","eu"].map(moreOf)));
const met=UNITS()==="metric",dg=v=>Math.round(met?(v-32)*5/9:v)+0+"°",mph=v=>Math.round(met?v*1.609344:v)+(met?" km/h":" mph"),
  snowIn=v=>{const x=met?v*2.54:v;return(v<.1?"0":x<9.95?x.toFixed(1):Math.round(x))+(met?" cm":" in")},rainIn=v=>(v<.01?"0":met?(v*25.4).toFixed(v*25.4<9.95?1:0):v.toFixed(2))+(met?" mm":" in");
Object.assign(VIEWS,Object.fromEntries(Object.values(AREAS).map(([n,...x])=>[n,fitBox(x)])));const VIEWS_CA=Object.fromEntries(Object.entries({"Canada, south":[-140,-52,42,63],"British Columbia":[-140,-113,47.5,60.5],Prairies:[-121,-88,48,60.5],Ontario:[-96,-73,41,57],Quebec:[-80.5,-56,44,59],"Atlantic Canada":[-70,-51.5,42.8,55]}).map(([n,x])=>[n,fitBox(x)]));
const VIEWS_ST={};          // each state's view, worked out from its towns once they are in
const isSnow=m=>/^sno/.test(m),isDiff=m=>/_(anom|spread|sd)$|^(tchg24|z12|vil|ltg|z5d|t85d|msl5d|tadv700|fgen850|pv330|qdiv|lap03)$/.test(m),plus=(m,s)=>/_(anom|sd)$|^(tchg24|z12|z5d|t85d|msl5d|tadv700|qdiv|omg\d+)$/.test(m)&&!/^[-0]/.test(s)?"+"+s:s;
// a map's value in the units on screen: [number, unit]
function inUnits(m,v){const u=(P(m)||{}).units||"";if(u==="hPa")return[v,"mb"];if(!met)return[v,u];return u==="°F"?[isDiff(m)?v*5/9:(v-32)*5/9,"°C"]:u==="in"?(isSnow(m)?[v*2.54,"cm"]:[v*25.4,"mm"]):u==="in/hr"?[v*25.4,"mm/hr"]:u==="mph"?[v*1.609344,"km/h"]:u==="ft"?[v*.3048,"m"]:[v,u]}
const scaleNo=(m,v)=>{const[x]=inUnits(m,v),a=Math.abs(x);return met?String(+x.toFixed(a<10&&a%1>.04?1:0)):String(v)},unitOf=m=>inUnits(m,0)[1];
let P=()=>null;                  // the manifest's row for a map of the model on screen
const TYPE=["Dry","Rain","Snow","Sleet","Freezing rain"],TYPE_C=["","#3cae46","#2d7be0","#8a46d6","#e0206e"];
let box,ver="";
const load=async()=>{const s=document.querySelector('script[src^="app.js"]');ver=((s&&s.src||"").split("?v=")[1]||"");
  if(!document.querySelector("link[data-im]"))await new Promise(ok=>{const l=el("link",{rel:"stylesheet",href:"imap.css?v="+ver,"data-im":""});l.onload=l.onerror=ok;document.head.append(l)})};
let emb=null,grab=false,lone=false;          // lone: just this one hour, the others aren't loaded ahead. emb: on another page (oneMap in app.js), told which map is on. The wheel scrolls that page until the map has been clicked
let srcUrl,EU=new Map();          // EU: the Europe entries of the models that have one, kept fresh by app.js
return async(host,from,still,url,eu)=>{srcUrl=url;EU=eu||EU;emb=from&&from.embed||null;await load();if(!box)box=build(host);if(still())box.start(from);else box.stop();return box};

function build(host){
// ---------------------------------------------------------------- page pieces
const $={};const mk=(id,t,a,...k)=>$[id]=el(t,a,...k);
const btn=(t,on,a={})=>el("button",{type:"button",text:t,on:{click:on},...a});
const ico=(d,z=18)=>{const x=el("span",{class:"im-i","aria-hidden":"true"});x.innerHTML=`<svg width="${z}" height="${z}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;return x},
  ib=(id,label,d,on,a={})=>{const b=mk(id,"button",{type:"button",class:"im-tb","aria-label":label,title:label,...a},ico(d));b.onclick=on;return b},
  sel=(id,label)=>el("label",{class:"im-sl"},mk(id+"T","span",{text:label}),mk(id,"select",{"aria-label":label}));
const DOWN="M6 9l6 6l6-6",STAR="M12 4l2.500 5.100l5.600.800l-4 3.900l.900 5.600L12 16.800l-5 2.600l.900-5.600l-4-3.900l5.600-.800z";
mk("root","div",{class:"im nounits"},
  mk("map","div",{class:"im-map",tabindex:"0",role:"application","aria-label":"Forecast map. Drag to move, scroll or pinch to zoom, click a spot for a 7-day chart."},
    mk("base","canvas"),mk("gl","canvas"),mk("pic","canvas"),mk("wind","canvas"),mk("over","canvas"),mk("tip","div",{class:"im-tip",hidden:""}),el("div",{class:"im-mark",text:"communicatewx.com"}),mk("msg","div",{class:"im-msg",role:"status",text:"Loading the map"})),
  mk("panel","div",{class:"im-panel"},
    mk("head","div",{class:"im-card im-title"},mk("h","h2",{text:"Precipitation Type"}),mk("sub","span",{text:"Newest run"}),mk("prog","span",{class:"im-prog",text:"Loading"}),mk("mode","div",{class:"im-mode",hidden:""}),el("div",{class:"im-foldr"},mk("fold","button",{type:"button",class:"im-fold","aria-expanded":"true",text:"Hide the list"}),mk("plusb","button",{type:"button",class:"im-fold im-plusb",text:"Compare"}))),
    mk("side","aside",{class:"im-card im-side","aria-label":"Model and map"},
      el("div",{class:"im-sel"},el("div",{class:"im-sl"},el("span",{text:"Model","aria-hidden":"true"}),mk("mod","button",{type:"button",class:"im-modb","aria-expanded":"false"},mk("modn","b"),ico(DOWN,16))),sel("runs","Run"),sel("area","Region")),
      mk("modl","div",{class:"im-modl",role:"group","aria-label":"Pick a model",hidden:""}),
      el("div",{class:"im-maps"},mk("mapq","input",{type:"search",class:"im-mapq",placeholder:"Find a map","aria-label":"Find a map",autocomplete:"off"}),mk("chips","div",{class:"im-chips",role:"group","aria-label":"Most-used maps"}),mk("mapsel","select",{class:"im-mapsel","aria-label":"All maps"}),mk("maps","div",{class:"im-list"}),mk("more","p",{class:"im-more"})),
      el("p",{class:"im-note"},"Forecast data: ",mk("src","a",{target:"_blank",rel:"noopener"}),mk("res","span"),"Borders: US Census Bureau and Natural Earth."))),
  el("div",{class:"im-tools"},ib("setb","Settings","M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",()=>pop("set")),ib("layh","Layers","M12 4l8 4.500l-8 4.500l-8-4.500zM4 13l8 4.500l8-4.500",()=>pop("lay")),ib("findb","Find a town","M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14M16 16l4 4",()=>pop("find")),
    ib("shareb","Share or save","M12 15V4M8 8l4-4l4 4M5 13v6h14v-6",()=>pop("share")),ib("star","Pin to Your maps on the Home page",STAR,()=>pinMap(),{"aria-pressed":"false"}),ib("full","Full screen","M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5",()=>document.fullscreenElement?document.exitFullscreen():$.root.requestFullscreen().catch(()=>{})),
    ib("zin","Zoom in","M12 5v14M5 12h14",()=>zoomTo(w/2,h/2,1.6),{class:"im-tb im-z"}),ib("zout","Zoom out","M5 12h14",()=>zoomTo(w/2,h/2,1/1.6),{class:"im-tb im-z"})),
  mk("setp","div",{class:"im-card im-pop",hidden:""},el("h3",{text:"Settings"}),btn("When each model updates",()=>{pop("");sched(true)},{class:"im-mi"}),el("a",{class:"im-mi",href:"accuracy.html",text:"How accurate each model has been"})),
  mk("layp","div",{class:"im-card im-pop",hidden:""},el("h3",{text:"Layers"}),mk("lays","div",{class:"im-lb"}),el("label",{class:"im-rng"},"Color strength",mk("op","input",{type:"range",min:"20",max:"100",value:"85"}))),
  mk("findp","div",{class:"im-card im-pop",hidden:""},el("h3",{text:"Find a town"}),mk("q","input",{type:"search",placeholder:"Town name","aria-label":"Find a town",autocomplete:"off"}),mk("hits","div",{class:"im-hits"})),
  mk("sharep","div",{class:"im-card im-pop",hidden:""},el("h3",{text:"Share or save"}),btn("Copy a link to this map",()=>copyLink(),{class:"im-mi"}),btn("Save a picture",()=>picture(false),{class:"im-mi"}),btn("Save a loop (video or GIF)",()=>{pop("");tool("loop")},{class:"im-mi"}),mk("cpb","button",{type:"button",class:"im-mi",text:"Copy the picture"})),
  mk("plusp","div",{class:"im-card im-pop im-plus",hidden:""},el("h3",{text:"Compare and more"}),...[["cmp","Compare two models","Drag a line between them"],["chg","Change since an earlier run","What the newest run did differently"],["mem","Every member's snow","Total snowfall from every run of an ensemble"],["low","Low tracks","Every ensemble member's storm center"],["real","Forecast or real","A past hour against the radar, or against measured rain and snow"],["loop","Save a loop","Video or GIF for X and TikTok"]].map(([k,t,d])=>el("button",{type:"button",class:"im-mi im-mi2","data-k":k,on:{click(){pop("");tool(k)}}},el("b",{text:t}),el("span",{text:d})))),
  mk("schedp","div",{class:"im-card im-pop im-sched",hidden:""},btn("×",()=>sched(false),{class:"im-x","aria-label":"Close"})),
  mk("bar","div",{class:"im-card im-time"},el("div",{class:"im-btns"},mk("prev","button",{type:"button","aria-label":"Back one map"},ico("M15 5l-7 7l7 7")),mk("play","button",{type:"button",class:"im-play",text:"Play"}),mk("next","button",{type:"button","aria-label":"Forward one map"},ico("M9 5l7 7l-7 7"))),
    mk("hr","input",{type:"range",min:"0",max:"1",value:"0","aria-label":"Forecast hour"}),mk("when","button",{type:"button",class:"im-when","aria-expanded":"false"}),el("div",{class:"im-key"},mk("key","div"))),
  mk("pt","div",{class:"im-card im-pt",hidden:""},btn("×",()=>{pin=null;$.pt.hidden=true;draw()},{class:"im-x","aria-label":"Close chart"}),mk("pn","h3",{}),mk("ps","p",{}),mk("cm","div",{class:"im-cm",role:"group","aria-label":"What to chart",hidden:""}),mk("pc","div",{class:"im-chart"}),mk("sndb","button",{type:"button",class:"im-sndb","aria-expanded":"false",text:"Show the sounding"}),
    mk("ty","div",{class:"im-types"},...TYPE.slice(1).map((t,i)=>el("span",{},el("i",{class:"im-t"+(i+1)}),t)))),
  mk("snd","section",{class:"im-card im-snd",hidden:"","aria-label":"Sounding"}),
  mk("run","section",{class:"im-run","aria-label":"Model run and forecast hours",hidden:""},mk("runh","button",{type:"button",class:"im-gh","aria-expanded":"false"},"Forecast hours",el("span",{class:"im-n"}),ico(DOWN,16)),
    mk("runb","div",{class:"im-runb"},mk("rname","b",{class:"im-rn"}),el("span",{class:"im-rl",text:"Forecast time (local)"}),mk("rwhen","div",{class:"im-rw"}),mk("prog2","span",{class:"im-prog"}),
      el("div",{class:"im-leg"},el("span",{class:"ld",text:"Loaded"}),el("span",{class:"nl",text:"Not loaded"}),el("span",{class:"un",text:"Unavailable"})),mk("hrs","div",{class:"im-hrs",role:"group","aria-label":"Forecast hours"}),mk("eun","div",{}))),
  mk("toast","div",{class:"im-toast",role:"status",hidden:""}));
$.prev.onclick=()=>{stop();step(-1)};$.next.onclick=()=>{stop();step(1)};
$.runh.onclick=$.when.onclick=()=>{if($.run.hidden)return;const o=$.run.classList.toggle("open");for(const b of[$.runh,$.when])b.setAttribute("aria-expanded",String(o));if(o){$.pt.hidden=true;pin=null;draw()}};
if(!$.root.requestFullscreen)$.full.hidden=true;
// One small window at a time, beside the round buttons
const POPS={set:["setp","setb"],lay:["layp","layh"],find:["findp","findb"],share:["sharep","shareb"],plus:["plusp","plusb"]};
function pop(n){const was=n&&!$[POPS[n][0]].hidden;for(const k in POPS){const[p,b]=POPS[k],o=k===n&&!was;$[p].hidden=!o;$[b].setAttribute("aria-expanded",String(o))}if(n==="find"&&!was)$.q.focus()}pop("");
document.addEventListener("pointerdown",e=>{if(!active)return;if(!e.target.closest(".im-pop,.im-tools,.im-plusb"))pop("");if(!e.target.closest(".im-modl,.im-modb"))models(false)});
document.addEventListener("keydown",e=>{if(!active||e.key!=="Escape")return;if(!$.modl.hidden){models(false);return $.mod.focus()}const o=Object.keys(POPS).find(k=>!$[POPS[k][0]].hidden);if(o){pop("");$[POPS[o][1]].focus()}else if(!$.schedp.hidden)sched(false)});
// The update times are part of the old page (app.js); they sit here while someone reads them
function sched(o){const x=document.querySelector(".schedwrap");if(x){(o?$.schedp:document.querySelector(".modwrap .vmid")||x.parentElement).append(x);x.classList.toggle("nl-on",o);x.open=o}$.schedp.hidden=!o||!x}
let tt=0;const say=t=>{$.toast.textContent=t;$.toast.hidden=false;clearTimeout(tt);tt=setTimeout(()=>{$.toast.hidden=true},5000)};
let shut=false;$.fold.onclick=()=>{models(false);shut=!shut;$.root.classList.toggle("im-shut",shut);$.fold.textContent=shut?"Show the list":"Hide the list";$.fold.setAttribute("aria-expanded",String(!shut));if(spot&&!storm)view(home);else draw()};
$.plusb.onclick=()=>pop("plus");$.sndb.onclick=()=>{const o=$.snd.hidden;$.snd.hidden=!o;sndText();if(o)sounding();draw()};
host.append($.root);

// ---------------------------------------------------------------- state
let area="",home=VIEWS.US,spot="US";         // spot: the region picked in the menu, "" once someone drags or zooms away from it. area: "" is North America, "eu" is Europe
let id="gfs",tag=null,run=null,map="ptype",storm=null,f=0,on=new Set(["press","hl","county"]),op=.85,active=false;
// Every model as a bubble, in the panel right under the Model button. [short name on the bubble], in this order; the last three groups open with a tap, and on a short screen the ensembles too.
const PICK=[["CommunicateWeather One",{cwxai:"CW One Global",cwxhr:"CW One Short Range",cwxaiens:"CW One Ensemble",cwxnet:"CW One AI (test)"}],["Global",{gfs:"GFS",ifs:"Euro",gdps:"Canadian",icon:"ICON",ukmo:"UKMO"}],["AI",{aifs:"AI Euro",aigfs:"AI GFS"}],["Short-range",{hrrr:"HRRR",rrfs:"RRFS",nbm:"NBM",rgem:"RGEM"}],
  ["Ensembles",{gefs:"GEFS",eps:"EPS",geps:"GEPS",refs:"REFS",reps:"REPS",aigefs:"AI GEFS",aifsens:"AI EPS"}],["Hurricanes",{hafs:"HAFS-A",hafsb:"HAFS-B"},1],["Long range and ocean",{cfs:"CFSv2 Seasonal",gefsx:"GEFS 35 day",gfswave:"GFS-Wave"},1],["Alaska and Europe only",{hrrrak:"HRRR Alaska",iconeu:"ICON Europe",ukv:"UK 2 km",icond2:"ICON-D2",arome:"AROME"},1]];
// The site draws some GFS, Euro and RRFS maps as models of their own (scripts/models.py). Here they are simply more maps of the GFS, Euro and RRFS.
const KIN={gfssat:"gfs",gfsplus:"gfs",ifsplus:"ifs",rrfsplus:"rrfs"},fam=k=>KIN[k]&&(M.models||[]).some(m=>m.id===KIN[k])?KIN[k]:k;
let modKey="",modOpen=null;
function modelMenu(){const cur=fam(id),L=(M.models||[]).filter(m=>fam(m.id)===m.id),known=PICK.flatMap(g=>Object.keys(g[1])),there=k=>ONLY[k]?!!inArea(ONLY[k][0],k):L.some(m=>m.id===k),
    G=PICK.map(([t,o,x])=>({t,x:x||t==="Ensembles"&&innerHeight<840,l:Object.keys(o).filter(there).map(k=>[k,o[k]])})),rest=L.filter(m=>!known.includes(m.id)).map(m=>[m.id,m.name]);if(rest.length)G.splice(-3,0,{t:"More",l:rest});
  $.modn.textContent=(G.flatMap(g=>g.l).find(x=>x[0]===cur)||[0,nameOf(id)])[1];$.mod.setAttribute("aria-label","Model: "+$.modn.textContent);
  const key=JSON.stringify([cur,modOpen,G]);if(key===modKey)return;modKey=key;
  $.modl.replaceChildren(...G.filter(g=>g.l.length).map(g=>{const op=!g.x||(modOpen==null?g.l.some(x=>x[0]===cur):modOpen===g.t),row=el("div",{class:"im-mods"},...g.l.map(([k,n])=>btn(n,()=>{models(false);$.mod.focus();setModel(k)},{"data-k":k,"aria-pressed":String(k===cur)})));
    return el("div",{class:"im-modg"+(g.x?" im-modx":""),role:"group","aria-label":g.t},g.x?el("button",{type:"button",class:"im-gh","aria-expanded":String(op),"data-g":g.t,on:{click(){modOpen=op?"":g.t;modelMenu();$.modl.querySelector(`[data-g="${g.t}"]`)?.focus()}}},g.t,ico(DOWN,16)):el("h3",{text:g.t}),...(op?[row]:[]),...(g.l[0][0]==="cwxai"?[el("p",{class:"im-more"},el("a",{href:"cwone.html",text:"About our model"}))]:[]))}))}
function models(o){if(o===!$.modl.hidden)return;$.modl.hidden=!o;$.root.classList.toggle("im-picking",o);$.mod.setAttribute("aria-expanded",String(o));if(o){modOpen=null;modelMenu();$.side.scrollTop=0}}
$.mod.onclick=()=>{pop("");models($.modl.hidden)};
// The extra tools (implus.js: compare two models, change since a run, low tracks, real radar, save a loop) are read in when someone opens one.
// X is what the chosen tool changes: build = finish what was loaded, cut + V2 = a second model right of the line, plain = no colors, paint and over = its own drawing.
let X=null,hold=false;const sides=()=>X&&X.V2&&V?[[V,0,X.cut()],[X.V2,X.cut(),w]]:[[V,0,w]],sideAt=x=>X&&X.V2&&V&&x>X.cut()?X.V2:V;
let V=null;                      // what is on screen now: {map,f,tag,g:{field:grid}}. It changes only once every piece of the new map is in.
let G={},places=[],pin=null,hov=null,timer=0,dirty=true,want=0,want2=0;
const R0=()=>Date.parse(run.run+"Z"),vt=x=>new Date(R0()+x*36e5);
const msg=t=>{$.msg.textContent=t||"";$.msg.hidden=!t};

// ---------------------------------------------------------------- runs: every copy of a run the site knows about, newest run first
const idx=new Map();              // index of one copy of a run, or null when it can't be read
const mine=(k=id)=>area?inArea(area,k):(M.models||[]).find(x=>x.id===k),views=()=>area==="ak"?VIEWS_AK:area?VIEWS_EU:{...VIEWS,...VIEWS_CA,...VIEWS_ST,...(goesFar(id)?{...VIEWS_NH,...VIEWS_WD,...VIEWS_AK,...VIEWS_EU}:{})},towns=()=>area==="ak"?akTowns():area?(G.eu?G.eu.towns:[]):run&&run.nh&&G.eu&&places.length?G.allT=G.allT||[...places,...G.eu.towns,...(G.hemi&&G.hemi.towns||[])].sort((a,b)=>b[4]-a[4]):places,akTowns=()=>G.akT||(places.length?G.akT=places.filter(p=>p[1]==="AK"||p[1]==="HI"):[]);
function copies(k=id){const m=mine(k),out=[];if(!m)return out;
  for(const c of[m.live||m,m.alt,m.older,m.older&&m.older.alt])if(c)for(const x of[c,...(c.prev||[])]){const b=x.base||c.base;if(x.tag&&b&&!out.some(o=>o.tag===x.tag&&o.base===b))out.push({tag:x.tag,run:x.run,v:x.v||"",base:b})}
  return out.sort((a,b)=>a.tag<b.tag?1:a.tag>b.tag?-1:/\/srv$/.test(b.base)-/\/srv$/.test(a.base))}
const tags=(k=id)=>[...new Set(copies(k).map(c=>c.tag))].slice(0,13);
const entry=(k=id)=>{const m=mine(k);return m&&(m.live||m)};
P=p=>{const m=entry();for(const e of[m,m&&m.alt,m&&m.older])if(e){const q=(e.params||[]).find(x=>x.id===p);if(q)return q}return null};
const TWO=/^(ptype|refpt|mem24|stories)/,SHEET=/^(snow_mem|mem24|stories)$/;                // TWO: colored by the kind of precipitation. SHEET: one small map per member (implus.js)
// The AI run's points are 100 miles apart: its near-ground wind and wind chill are colors only, never a town's number, and it has no town chart
const rough=V=>!!V&&(V.id||id)==="cwxnet",ROUGH="Too coarse for one town's number";
const spec=(m=map)=>{const s=SP[m]||{},f=[].concat(s.f||"x_"+m),a=[...f,...(s.r||[])];return{f,a,all:[...a,...(s.x||[])],k:s.k||1,h:s.h||"h_z500",w:s.w||(s.f&&s.f[1]&&Array.isArray(s.f)?s.f:WU),on:s.on||["nums"]}};
const keyOf=m=>{const K=M.keys||{};return K[m+"@bc"]||K[m]||[]};
const gn=g=>storm?g+"@"+storm:g,has=(x,g)=>!!(run&&run.at[x]&&run.at[x][gn(g)]);
const canShow=m=>!!run&&(!M.keys||keyOf(m).length>0)&&run.hours.some(x=>spec(m).a.every(g=>has(x,g)));
// Maps to list: the ones this run has numbers for; Simple view keeps to the everyday ones
const canIn=(r,m)=>(!M.keys||keyOf(m).length>0)&&r.hours.some(x=>spec(m).a.every(g=>r.at[x][g]));
function mapsOf(k=id){const m=entry(k),r=k===id?run:kin.get(k);if(!m||!r)return[];const all=[],seenM=new Set();for(const e of[m,m.alt,m.older])for(const p of(e&&e.params)||[])if(!seenM.has(p.id)&&!p.memof&&!/^d_/.test(p.id)&&(k===id?canShow(p.id):canIn(r,p.id))){seenM.add(p.id);all.push(k===id?p:{...p,mid:k})}return all}
const EASY={snow_tot:"Total Snowfall",vort500:"Spin in the Air, 18,000 Feet Up"};      // Simple view's names for the two maps it adds to SIMPLE_MAPS (learn.js)
function everyday(all){if(!isSimple())return all;const easy=SIMPLE_MAPS.map(([i,n])=>{const p=all.find(q=>q.id===i);return p&&{...p,label:n}}).filter(Boolean);
  if(!easy.length)return all;for(const i of["snow_tot","vort500",map]){const p=all.find(q=>q.id===i);if(p&&!easy.some(q=>q.id===i))easy.push({...p,label:EASY[i]||p.label})}return easy}
const mapList=()=>everyday(mapsOf());
// A model together with its KIN: one list of maps. kin: their newest runs, read once the map on screen is in
const kin=new Map(),kinOf=()=>area||storm?[]:[fam(id),...Object.keys(KIN).filter(k=>fam(k)===fam(id)&&k!==fam(id))].filter(k=>mine(k));
const familyMaps=()=>{const L=kinOf();if(L.length<2)return mapsOf();const got=new Map();for(const k of L)for(const p of mapsOf(k))if(!got.has(p.id))got.set(p.id,p);return[...got.values()]};
async function family(){const me=opening;await Promise.all(kinOf().filter(k=>k!==id).map(async k=>{for(const t of tags(k).slice(0,2)){const r=await openRun(t,k);if(r){kin.set(k,r);break}}}));if(me===opening&&active)maps()}
const choose=p=>{if(!p)return;if(!p.mid||p.mid===id)return pick(p.id);asked0=p.id;setModel(p.mid)};
const title1=m=>{const p=mapList().find(x=>x.id===m)||P(m);return p?p.label:"Map"};
async function readIndex(c,id){const k=c.base+"|"+id+"|"+c.tag+"|"+c.v;if(!idx.has(k))idx.set(k,fetch(`${c.base}/h/${id}/${c.tag}/index.json?v=${encodeURIComponent(c.v)}`).then(r=>{if(!r.ok)throw 0;return r.json()}).catch(()=>{idx.delete(k);return null}));return idx.get(k)}
// The copy of a run with the most hours of numbers: {tag,run,base,at:{hour:{field:[file,offset,length]}},hours}
async function openRun(t,mid=id){let best=null,nh=null;
  for(const c of copies(mid).filter(x=>x.tag===t)){const X=await readIndex(c,mid);if(X&&!area&&X.keys.some(k=>k.startsWith("gridnh/"))){const at={};let n=0;for(const[hh,[name,len]]of Object.entries(X.h)){let o=0;len.forEach((q,i)=>{if(q&&X.keys[i].startsWith("gridnh/"))(at[hh]=at[hh]||{})[X.keys[i].slice(7)]=[name,o,q];o+=q});if(at[hh])n++}if(!nh||n>nh.n)nh={id:mid,tag:t,base:c.base,at,v:c.v,n,far:1}}
    if(!X||!X.keys.some(k=>k.startsWith("grid/")))continue;const at={};
    for(const[hh,[name,len]]of Object.entries({...X.h,...X.more})){let o=0;len.forEach((n,i)=>{if(n&&X.keys[i].startsWith("grid/"))(at[hh]=at[hh]||{})[X.keys[i].slice(5)]=[name,o,n];o+=n})}
    const hours=Object.keys(at).map(Number).sort((a,b)=>a-b);if(hours.length&&(!best||hours.length>best.hours.length))best={id:mid,tag:t,run:X.run,base:c.base,at,hours,all:X,locked:X.locked}}
  const far=()=>nh||(mid==="cwxai"?farRun(t,mid):GLOBE.includes(mid)?worldRun(t,mid):null);
  if(best&&!area&&SIDE[mid])[best.nh]=await Promise.all([far(),Promise.race([sideRuns(best),new Promise(ok=>setTimeout(ok,2500))])]);else if(best&&!area)best.nh=await far();return best}
// Maps our own models make beside a run, a little after its normal ones (scripts/blend/side.py): added to the run that is open. SIDE: model -> parts
const SIDE={cwxai:["pt","up"],cwxhr:["pt","hr"],cwxaiens:["ens"]},sideL=new Map();
async function sideRuns(r){const m=entry(r.id),b=m&&m.base;let added=false;if(b)await Promise.all(SIDE[r.id].map(async part=>{const u=`${b}/side/${part}`,k=sideL.get(u);let p=k&&Date.now()-k.t<6e4?k.p:null;
    if(!p){p=fetch(`${u}/live.json?t=${Math.floor(Date.now()/3e4)}`,{cache:"no-store"}).then(x=>x.ok?x.json():null).catch(()=>null);sideL.set(u,{t:Date.now(),p})}
  const e=((await p)||{runs:{}}).runs[r.tag];if(!e||(r.side||{})[part]===e.v)return;const X=await readIndex({base:u,tag:r.tag,v:e.v},r.id);if(!X)return;
  for(const[hh,[name,len]]of Object.entries({...X.h,...X.more})){let o=0;len.forEach((n,i)=>{const g=X.keys[i].slice(5);if(n&&(!r.at[hh]||!r.at[hh][g]||r.at[hh][g][3]))(r.at[hh]=r.at[hh]||{})[g]=[name,o,n,u];o+=n})}
  for(const q of e.params)if(!(m.params||[]).some(z=>z.id===q.id))(m.params=m.params||[]).push(q);
  r.hours=Object.keys(r.at).map(Number).sort((a,c)=>a-c);(r.side=r.side||{})[part]=e.v;added=true}));return added}
// The world copy of a run, or null while it isn't made yet. What is online is asked for at most once a minute.
const WD=new Map();
async function worldRun(t,mid){try{let q=WD.get(mid);if(!q||Date.now()-q.at>55e3)WD.set(mid,q={at:Date.now(),p:fetch(`https://maps.communicatewx.com/wd/live/lane-${mid}.json?t=${Date.now()}`,{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null)});
  const e=((await q.p||{}).models||[])[0],c=e&&[e,...(e.prev||[])].find(x=>x.tag===t);if(!c)return null;const X=await readIndex({base:c.base||e.base,tag:t,v:c.v},mid);if(!X)return null;const at={};
  for(const[hh,[name,len]]of Object.entries(X.h)){let o=0;len.forEach((n,i)=>{if(n)(at[hh]=at[hh]||{})[X.keys[i].slice(5)]=[name,o,n];o+=n})}return{id:mid,tag:t,base:c.base||e.base,at,v:"w"+c.v,n:Object.keys(at).length,all:1}}catch(e){return null}}
// Our own model keeps its southern half beside its northern one (aimodel/sh/)
const worldOf=(t,k)=>k==="cwxai"?farRun(t,k,"sh"):worldRun(t,k);
// Looked up once the map is on screen, so it never waits for this
async function south(){const r=run,me=opening;if(!r||area||storm||!goesFar(r.id)||r.id==="cwxai"&&!r.nh)return;const n=await worldOf(r.tag,r.id);if(!n||r!==run||me!==opening)return;const o=r.nh&&(r.nh.all?r.nh:r.nh.s);const same=o&&o.v===n.v;if(same&&lim===edges())return;
  if(r.nh&&!r.nh.all)r.nh.s=n;else r.nh=n;farLand();lim=edges();regions();if(VIEWS_WD[spot]){far=deep=true;if(w)view(home)}if(far&&!same)refresh()}
// A run's world numbers come in hours after its US maps. Someone looking at the south gets the newest run that has them.
const worldTag=async k=>{if(goesFar(k))for(const t of tags(k))if(await worldOf(t,k))return t;return null};
async function goWorld(n){const me=opening,t=await worldTag(id);if(me!==opening||!active)return;if(!t){regions();say("The world maps of this model aren't in yet. Try again later.");return}
  const was=run&&R0()+f*36e5,other=t!==tag;far=deep=true;spot=n;home=VIEWS_WD[n];if(!other){await south();lim=edges();regions();view(home);return refresh()}tag=t;say(`The newest run with world maps: ${runName(t)}`);open(was,true)}
const farQ={};                    // what is online of our own model's hemispheres (nh, sh), asked for at most once a minute
async function farRun(t,mid,half="nh"){try{const b=(entry(mid)||{}).base;if(!b)return null;let q=farQ[half];if(!q||Date.now()-q.at>6e4)farQ[half]=q={at:Date.now(),p:fetch(`${b}/${half}/live.json?t=${Date.now()}`,{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null)};
  const e=((await q.p)||{runs:{}}).runs[t];if(!e)return null;const base=`${b}/${half}`,X=await readIndex({base,tag:t,v:e.v},mid);if(!X)return null;const at={};
  for(const[hh,[name,len]]of Object.entries({...X.h,...X.more})){let o=0;len.forEach((n,i)=>{if(n)(at[hh]=at[hh]||{})[X.keys[i].slice(5)]=[name,o,n];o+=n})}return{id:mid,tag:t,base,at,v:half[0]+e.v,locked:X.locked,n:Object.keys(at).length}}catch(e){return null}}
const hoursOf=(m=map)=>run?run.hours.filter(x=>spec(m).a.every(g=>has(x,g))):[];

// ---------------------------------------------------------------- numbers
const store=new Map(),small=matchMedia("(max-width:820px)"),ROOM=(small.matches?70:260)*1e6;let held=0;           // decoded numbers kept in memory, in bytes
const gk=(x,g,r=run)=>r.base+(r.far?"~":"")+r.id+r.tag+"|"+x+"|"+gn(g);
const drop=k=>{const p=store.get(k);if(!p)return;store.delete(k);if(p.n)held-=p.n};
// Unpacks a file in browsers from before 2023, which can't do that themselves (the steps are RFC 1951)
function inflate(b,size){const o=new Uint8Array(size);let i=0,k=0,hold=0,have=0;
  const bits=n=>{while(have<n){hold|=b[i++]<<have;have+=8}const v=hold&(1<<n)-1;hold>>>=n;have-=n;return v},
    tree=L=>{const c=new Uint16Array(16),at=new Uint16Array(16),s=[];for(const l of L)c[l]++;c[0]=0;for(let l=1;l<15;l++)at[l+1]=at[l]+c[l];L.forEach((l,n)=>{if(l)s[at[l]++]=n});return{c,s}},
    next=({c,s})=>{let code=0,first=0,at=0;for(let l=1;l<16;l++){code|=bits(1);if(code-c[l]<first)return s[at+code-first];at+=c[l];first=first+c[l]<<1;code<<=1}throw Error("bad numbers")},
    LB=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258],LX=n=>n<8||n===28?0:(n>>2)-1,DB=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577],DX=n=>n<4?0:(n>>1)-1;
  for(let end=0;!end;){end=bits(1);const kind=bits(2);let A,D;
    if(!kind){hold=have=0;const n=b[i]|b[i+1]<<8;i+=4;o.set(b.subarray(i,i+n),k);i+=n;k+=n;continue}
    if(kind===1){A=tree(Array.from({length:288},(_,n)=>n<144?8:n<256?9:n<280?7:8));D=tree(Array(30).fill(5))}
    else{const a=bits(5)+257,d=bits(5)+1,m=bits(4)+4,c=Array(19).fill(0),L=[];for(let n=0;n<m;n++)c[[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15][n]]=bits(3);const C=tree(c);
      while(L.length<a+d){const q=next(C);if(q<16)L.push(q);else{const v=q===16?L[L.length-1]:0;for(let n=q===16?3+bits(2):q===17?3+bits(3):11+bits(7);n--;)L.push(v)}}A=tree(L.slice(0,a));D=tree(L.slice(a))}
    for(let q;(q=next(A))!==256;)if(q<256)o[k++]=q;else{const len=LB[q-257]+bits(LX(q-257)),z=next(D);let from=k-DB[z]-bits(DX(z));for(let n=len;n--;)o[k++]=o[from++]}}
  return o.subarray(0,k)}
async function decode(b){const d=new DataView(b.buffer,b.byteOffset,b.byteLength);if(String.fromCharCode(...b.subarray(0,4))!=="CWG1")throw Error("bad numbers");
  const W=d.getUint16(4,true),H=d.getUint16(6,true),[west,north,dx,dy,off,st]=[8,12,16,20,24,28].map(i=>d.getFloat32(i,true)),n=W*H;
  const z="DecompressionStream"in window?new Uint8Array(await new Response(new Blob([b.subarray(36)]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer()):inflate(b.subarray(38),n*(d.getUint8(32)?3:2));if(z.length!==n*(d.getUint8(32)?3:2))throw Error("cut-off numbers");
  const v=new Uint16Array(n);for(let y=0,i=0;y<H;y++){let s=0;for(let x=0;x<W;x++,i++){s=(s+(z[i]<<8|z[n+i]))&65535;v[i]=s}}
  return{W,H,west,north,dx,dy,off,st,v,t:d.getUint8(32)?z.subarray(2*n):null}}
// Get several fields of one hour; fields next to each other in the file come in one request
async function need(x,gs,r=run){if(far&&r.nh&&!r.nh.all&&!r.nh.s)r.nh.s=await worldOf(r.tag,r.id)||undefined;const N=far&&r.nh,s=N&&N.s&&N.s.at[x],gw=s?gs.filter(g=>s[g]&&(deep||WHOLE(g)||!(N.at[x]||{})[g])):[];
  const[a,b,c]=await Promise.all([need1(x,gs,r),N&&N.at[x]?need1(x,gs,N).catch(()=>null):null,gw.length?need1(x,gw,N.s).catch(()=>null):null]);
  if(b)for(const g of gs)if(a[g]&&b[g])a[g].nh=b[g];if(c)for(const g of gw)if(a[g]&&c[g]){if(c[g].north>1)a[g].nh=c[g];else if(b&&b[g])join(b[g],c[g])}return a}
// The southern half goes under the northern one, as if they had come in one file
function join(n,s){if(n.H2||n.W!==s.W||Math.abs(n.north-n.H*n.dy-s.north)>.1)return;const k=n.W*n.H,v=new Uint16Array(k+s.v.length),off=Math.min(n.off,s.off),put=(g,o)=>{const d=Math.round((g.off-off)/n.st),q=g.st/n.st;if(!d&&q===1)v.set(g.v,o);else for(let i=0;i<g.v.length;i++)v[o+i]=g.v[i]===65535?65535:Math.min(65534,Math.round(g.v[i]*q)+d)};
  put(n,0);put(s,k);if(n.t){const t=new Uint8Array(v.length);t.set(n.t);if(s.t)t.set(s.t,k);n.t=t}n.v=v;n.off=off;n.H2=n.H;n.H+=s.H;n.hl=null}
let deep=false;                   // the map has been moved south of the equator: that half is loaded too
let far=false;                    // the map has been moved past the US numbers: the rest of the hemisphere is loaded too
const wrap=lo=>((lo+180)%360+360)%360-180;
// Hours after a run's "locked" hour are for Plus: their files have names nobody can guess (scripts/blend/lock.py), and plusid.js asks our server for them.
const paid=async(r,file,base=r.base)=>{if(!window.PLUS)await script("plusid.js");const k=(n,b=r.base)=>`${new URL(b).pathname.slice(1)}/h/${r.id}/${r.tag}/${n}`;
  if(PLUS.token())for(const x of r.hours||Object.keys(r.at))if(+x>r.locked)for(const u of new Set(Object.values(r.at[x]).map(a=>k(a[0]+".pk",a[3]))))PLUS.url(u).catch(()=>{});      // the whole run in one question
  return PLUS.url(k(file,base))};
const hasPlus=()=>{try{return!!localStorage.getItem("cwx.plus")}catch(e){return false}};
// An entry of run.at is [file, offset, length, folder]; the folder is only there for maps made beside the run (sideRuns)
function need1(x,gs,r){const A=r.at[x]||{},of=g=>(A[gn(g)][3]||"")+A[gn(g)][0],miss=gs.filter(g=>A[gn(g)]&&!store.has(gk(x,g,r))).sort((a,b)=>of(a)<of(b)?-1:of(a)>of(b)?1:A[gn(a)][1]-A[gn(b)][1]),groups=[];
  for(const g of miss){const[,o,n]=A[gn(g)],q=groups[groups.length-1];if(q&&q.end===o&&of(q.g[0])===of(g)){q.end+=n;q.g.push(g)}else groups.push({o,end:o+n,g:[g]})}
  for(const q of groups){const[name,,,dir]=A[gn(q.g[0])],file=name+".pk",base=dir||r.base,src=x>(r.locked??1e9)?paid(r,file,base):Promise.resolve(`${base}/h/${r.id}/${r.tag}/${file}`),get=()=>src.then(u=>fetch(u,{headers:{Range:`bytes=${q.o}-${q.end-1}`}})),pr=get().catch(e=>{if(e.plus)throw e;return new Promise(ok=>setTimeout(ok,700)).then(get)}).then(async z=>{if(!z.ok)throw Error(z.status);const b=new Uint8Array(await z.arrayBuffer());return z.status===206?b:b.subarray(q.o,q.end)});
    for(const g of q.g){const k=gk(x,g,r),[,o,n]=A[gn(g)],p=pr.then(b=>decode(b.subarray(o-q.o,o-q.o+n)));store.set(k,p);p.then(G=>{if(store.get(k)===p){p.n=G.v.length*(G.t?3:2);held+=p.n}},()=>{if(store.get(k)===p)store.delete(k)})}}
  const ks=gs.map(g=>gk(x,g,r)),out=ks.map(k=>{const p=store.get(k);if(p){store.delete(k);store.set(k,p)}return p||null});
  for(const k of[...store.keys()]){if(held<ROOM)break;if(!ks.includes(k)&&store.get(k).n)drop(k)}
  return Promise.all(out).then(a=>Object.fromEntries(gs.map((g,i)=>[g,a[i]])))}
const cat=t=>[((-.5*t+1)*t-.5)*t,((1.5*t-2.5)*t)*t+1,((-1.5*t+2)*t+.5)*t,((.5*t-.5)*t)*t],bsp=t=>[(1-t)**3/6,(3*t**3-6*t*t+4)/6,(-3*t**3+3*t*t+3*t+1)/6,t**3/6];
function at(g,lo,la,K=cat,type=0){if(!g)return null;if(run&&run.nh)lo=wrap(lo);const gx=(lo-g.west)/g.dx,gy=(g.north-la)/g.dy;if(!(gx>=0&&gy>=0&&gx<=g.W-1&&gy<=g.H-1))return g.nh?at(g.nh,lo,la,K,type):null;
  const x=Math.floor(gx),y=Math.floor(gy),a=K(gx-x),b=K(gy-y),ix=(i,j)=>Math.min(g.H-1,Math.max(0,y+j))*g.W+Math.min(g.W-1,Math.max(0,x+i));let s=0,gap=false;
  for(let j=0;j<4;j++)for(let q=0;q<4;q++){const e=ix(q-1,j-1);if(g.v[e]===65535)gap=true;else s+=a[q]*b[j]*(type?+(g.t[e]===type):g.v[e])}
  if(gap&&!type){s=0;let n=0;for(let j=0;j<2;j++)for(let q=0;q<2;q++){const e=ix(q,j),k=(q?gx-x:1-gx+x)*(j?gy-y:1-gy+y);if(g.v[e]!==65535){s+=k*g.v[e];n+=k}}if(n<.5)return null;s/=n}      // beside missing points: only the ones that are there
  return type?s:s*g.st+g.off}
// the value of the map on screen at a spot
function val(D,m,lo,la,v){if(v&&v.diff)return at(D[spec(m).f[0]],lo,la);const s=spec(m),a=at(D[s.f[0]],lo,la);if(a==null)return a;if(!s.f[1])return (keyOf(m)[0]||[-1])[0]>=0?Math.max(0,a):a;const b=at(D[s.f[1]],lo,la);return b==null?null:Math.hypot(a,b)*s.k}
function typeAt(g,lo,la){let b=1,m=0;for(let t=1;t<5;t++){const q=at(g,lo,la,bsp,t);if(q>m){m=q;b=t}}return b}

// ---------------------------------------------------------------- where the map is looking
const S={x:0,y:0,k:0},mx=l=>(l+180)/360,my=a=>.5-Math.log(Math.tan(Math.PI/4+a*Math.PI/360))/(2*Math.PI),il=x=>x*360-180,ia=y=>Math.atan(Math.exp((.5-y)*2*Math.PI))*360/Math.PI-90;
let w=0,h=0,dpr=1,gq=1;
const px=(lo,la)=>[(mx(lo)-S.x)*S.k+w/2,(my(la)-S.y)*S.k+h/2],ll=(x,y)=>[il((x-w/2)/S.k+S.x),ia((y-h/2)/S.k+S.y)];
let lim=LIM[""];                              // the edges of the numbers on screen; storms can be anywhere
function clampS(){const a=mx(lim[0]),b=mx(lim[1]),c=my(lim[3]),d=my(lim[2]);S.k=Math.min(110000,Math.max(w/Math.min(1,b-a),h/(d-c),S.k));const p=w/2/S.k,q=h/2/S.k;S.x=Math.min(b-p,Math.max(a+p,S.x));S.y=Math.min(d-q,Math.max(c+q,S.y))}
// The room the floating panels leave: a view is centered in what is left, not in the whole screen. RES: where they sit, so map labels keep out from under them.
let PAD={l:0,r:0,t:0,b:0},RES=[],bare=false;
function room(){const m=$.map.getBoundingClientRect(),q=e=>{const r=e.getBoundingClientRect();return r.width&&r.height&&r.bottom>m.top&&r.top<m.bottom?r:null},wide=!small.matches,p=wide?q($.side):null,b=wide?q($.bar):null,t=q($.root.querySelector(".im-tools")),s=wide?null:q($.root.querySelector(".im-sel"));
  PAD={l:p?p.right-m.left+8:0,r:wide&&t?m.right-t.left:0,t:s?s.bottom-m.top:0,b:b?m.bottom-b.top:0};RES=[$.head,$.side,$.bar,t&&$.root.querySelector(".im-tools"),s&&$.root.querySelector(".im-sel"),$.root.querySelector(".im-mark"),$.pt,$.snd,$.run].map(e=>e&&q(e)).filter(Boolean).map(r=>[(r.left+r.right)/2-m.left,(r.top+r.bottom)/2-m.top,r.width/2+2,r.height/2+2])}
function view([lo,la,wd,q=.72]){room();const W=w-PAD.l-PAD.r,H=h-PAD.t-PAD.b;S.k=Math.min(W/(wd/360),H/(wd*q/360)*1.25);clampS();S.x=mx(lo)-(PAD.l-PAD.r)/2/S.k;S.y=my(la)-(PAD.t-PAD.b)/2/S.k;clampS();draw(2)}
function zoomAt(x,y,q){offSpot();const a=(x-w/2)/S.k+S.x,b=(y-h/2)/S.k+S.y;S.k*=q;clampS();S.x=a-(x-w/2)/S.k;S.y=b-(y-h/2)/S.k;clampS();draw(1)}
function size(){if(hold)return;const nw=$.map.clientWidth,nh=$.map.clientHeight;if(!nw||!nh)return;const first=!w,d=Math.min(2,devicePixelRatio||1);if(nw===w&&nh===h&&d===dpr)return;if(!first)S.k*=nw/w;w=nw;h=nh;dpr=d;
  for(const c of $.map.querySelectorAll("canvas")){c.width=Math.round(w*dpr);c.height=Math.round(h*dpr)}if(first)view(home);clampS();draw(2)}

// ---------------------------------------------------------------- colours and lines, drawn by the graphics chip so they stay sharp at any zoom
const gl=$.gl.getContext("webgl2",{premultipliedAlpha:true});
const FS=`#version 300 es
precision highp float;precision highp sampler2D;
precision highp usampler2D;uniform usampler2D F,F2,T,C0,C1,C2,C3;uniform sampler2D K;uniform vec2 c,sz,sF,sF2,s0,s1,s2,s3;uniform vec4 gd,g0,g1,g2,g3;uniform float k,op,fk,hs,dz,lw;uniform int isT,nk,two,wr;uniform vec4 use;uniform vec3 lc;out vec4 o;
vec4 cr(float t){return vec4(((-.5*t+1.)*t-.5)*t,((1.5*t-2.5)*t)*t+1.,((-1.5*t+2.)*t+.5)*t,((.5*t-.5)*t)*t);}
vec4 bs(float t){float u=1.-t;return vec4(u*u*u,3.*t*t*t-6.*t*t+4.,-3.*t*t*t+3.*t*t+3.*t+1.,t*t*t)/6.;}
uint tx(usampler2D s,ivec2 p){return texelFetch(s,clamp(p,ivec2(0),textureSize(s,0)-1),0).r;}
float smp(usampler2D s,vec2 sc,vec2 g,bool b){ivec2 i=ivec2(floor(g));vec2 r=fract(g);vec4 a=b?bs(r.x):cr(r.x),d=b?bs(r.y):cr(r.y);float v=0.;bool gap=false;
 for(int y=0;y<4;y++)for(int x=0;x<4;x++){uint q=tx(s,i+ivec2(x-1,y-1));if(q==65535u)gap=true;else v+=a[x]*d[y]*float(q);}
 if(gap){v=0.;float n=0.;for(int y=0;y<2;y++)for(int x=0;x<2;x++){uint q=tx(s,i+ivec2(x,y));float w=(x==1?r.x:1.-r.x)*(y==1?r.y:1.-r.y);if(q!=65535u){v+=w*float(q);n+=w;}}if(n<.5)return -1e9;v/=n;}
 return v*sc.y+sc.x;}
bool ins(usampler2D s,vec2 g){vec2 m=vec2(textureSize(s,0)-1);return g.x>=0.&&g.y>=0.&&g.x<=m.x&&g.y<=m.y;}
vec4 key(float v,int a,int b){if(v<texelFetch(K,ivec2(a,0),0).r)return vec4(0);int lo=a,hi=b-1;for(int n=0;n<9;n++){if(lo>=hi)break;int m=(lo+hi+1)/2;if(texelFetch(K,ivec2(m,0),0).r<=v)lo=m;else hi=m-1;}return vec4(texelFetch(K,ivec2(lo,0),0).gba,1);}
float line(float v,float st,float wd){float q=v/st,g=length(vec2(dFdx(q),dFdy(q)));float d=abs(fract(q-.5)-.5)/max(g,1e-6);wd*=lw;return (1.-smoothstep(wd-.6,wd+.6,d))*(g>.4?0.:1.);}
void main(){vec2 p=vec2(gl_FragCoord.x,sz.y-gl_FragCoord.y),m=(p-sz*.5)/k+c;float lon=m.x*360.-180.,lat=degrees(2.*atan(exp((.5-m.y)*6.28318530718))-1.57079632679);
 vec2 ge=vec2(lon,lat),g;if(wr>0){lon=gd.x+mod(lon-gd.x,360.);ge.x=lon;}g=vec2(lon-gd.x,gd.y-lat)/gd.zw;bool inn=ins(F,g);if(wr==2){vec2 q=vec2(textureSize(F,0));inn=inn&&g.x>1.5&&g.y>1.5&&g.x<q.x-2.5&&g.y<q.y-2.5;}
 float v=smp(F,sF,g,false);if(two==1&&v>-1e8)v=length(vec2(v,smp(F2,sF2,g,false)))*fk;vec4 q=vec4(0);
 if(isT==1){float w[5];for(int i=0;i<5;i++)w[i]=0.;ivec2 i=ivec2(floor(g));vec4 a=bs(fract(g.x)),d=bs(fract(g.y));for(int y=0;y<4;y++)for(int x=0;x<4;x++)w[min(int(tx(T,i+ivec2(x-1,y-1))),4)]+=a[x]*d[y];int b=1;for(int j=2;j<5;j++)if(w[j]>w[b])b=j;q=key(v,(b-1)*nk/4,b*nk/4);}
 else q=key(v,0,nk);
 if(dz>0.&&abs(v)<dz)q=vec4(0);
 q.a*=op;vec3 rgb=q.rgb*q.a;float al=q.a;
#define GR(G) vec2(lon-G.x,G.y-lat)/G.zw
 vec2 h0=GR(g0),h1=GR(g1),h2=GR(g2),h3=GR(g3);
 float l0=0.,l1=0.,l2=0.,l3=0.,t=0.;if(use.x>0.)l0=line(smp(C0,s0,h0,true),4.,.75)*.8;if(use.y>0.)l1=line(smp(C1,s1,h1,true),hs,1.1);if(use.z>0.){float z=smp(C2,s2,h2,true)-32.,gz=length(vec2(dFdx(z),dFdy(z)));l2=(1.-smoothstep(.8,2.,abs(z)/max(gz,1e-6)))*(gz>1e4?0.:1.);}if(use.w>0.){t=smp(C3,s3,h3,true);l3=line(t,6.,.8);}
 rgb=mix(rgb,t<543.?vec3(.12,.35,.85):vec3(.8,.15,.15),l3);al=mix(al,1.,l3);
 rgb=mix(rgb,lc,l0);al=mix(al,1.,l0);rgb=mix(rgb,lc,l1);al=mix(al,1.,l1);rgb=mix(rgb,vec3(.85,.05,.4),l2);al=mix(al,1.,l2);
 if(!inn)discard;o=vec4(rgb,al);}`;
const SLOT=["F","F2","T","C0","C1","C2","C3","K"],U={};let up={},side=0,tex=[];
function initGL(){up={};const sh=(t,s)=>{const x=gl.createShader(t);gl.shaderSource(x,s);gl.compileShader(x);return x},pr=gl.createProgram();
  gl.attachShader(pr,sh(gl.VERTEX_SHADER,"#version 300 es\nvoid main(){gl_Position=vec4(vec2(gl_VertexID&1,gl_VertexID>>1)*4.-1.,0,1);}"));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);
  if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw Error("graphics: "+gl.getProgramInfoLog(pr));gl.useProgram(pr);for(const n of[...SLOT,"c","sz","gd","g0","g1","g2","g3","sF","sF2","s0","s1","s2","s3","k","op","fk","hs","dz","lw","two","wr","isT","nk","use","lc"])U[n]=gl.getUniformLocation(pr,n);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);tex=[[],[],[],[]];for(const S2 of[3,2,1,0])SLOT.forEach((n,i)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,tex[S2][i]=gl.createTexture());for(const q of[gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,q,gl.NEAREST);for(const q of[gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,q,gl.CLAMP_TO_EDGE);gl.uniform1i(U[n],i);n==="K"?gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,1,1,0,gl.RGBA,gl.FLOAT,new Float32Array(4)):gl.texImage2D(gl.TEXTURE_2D,0,gl.R16UI,1,1,0,gl.RED_INTEGER,gl.UNSIGNED_SHORT,new Uint16Array(1))})}
let soft=null;                    // no graphics chip to draw with: the processor does it, a little coarser (paintSoft)
try{if(!gl)throw 0;initGL()}catch(e){if(e)console.error(e);if(gl){const c=$.gl.cloneNode();$.gl.replaceWith(c);$.gl=c}soft=$.gl.getContext("2d")}
if(!soft){$.gl.addEventListener("webglcontextlost",e=>e.preventDefault());$.gl.addEventListener("webglcontextrestored",()=>{try{initGL();draw()}catch(e){msg("The map stopped drawing. Reload the page.")}})}
const slot=s=>{const i=SLOT.indexOf(s);gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,tex[side][i])};
const put=(s,g,a,sc)=>{if(sc)gl.uniform2f(U[sc],g.off,g.st);slot(s);if(up[s+side]===a)return;up[s+side]=a;
  a.BYTES_PER_ELEMENT===1?gl.texImage2D(gl.TEXTURE_2D,0,gl.R8UI,g.W,g.H,0,gl.RED_INTEGER,gl.UNSIGNED_BYTE,a):gl.texImage2D(gl.TEXTURE_2D,0,gl.R16UI,g.W,g.H,0,gl.RED_INTEGER,gl.UNSIGNED_SHORT,a)};
const place=(n,g)=>gl.uniform4f(U[n],g.west,g.north,g.dx,g.dy);
const rgb=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)/255),scaleOf=keyOf;
const keysOf=v=>v.key||scaleOf(v.map);
function colours(v){const K=keysOf(v);slot("K");gl.uniform1i(U.nk,K.length);if(up["K"+side]===K)return;up["K"+side]=K;const a=steps(v.map,K);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,a.length/4,1,0,gl.RGBA,gl.FLOAT,a)}
function steps(m,K){const E=TWO.test(m)?["rain","snow","sleet","frzr"].flatMap(t=>K.filter(x=>x[3]===t)):K,a=new Float32Array(E.length*4);E.forEach((e,i)=>a.set([e[0],...rgb(e[2])],i*4));if(E.length&&(E[0][0]<=0||E[0][0]>=200))a[0]=-1e8;      // colder or lower than the scale keeps the end colour; a rain or snow scale starts clear
  return a}
const dots=q=>{gq=q;const a=Math.round(w*q),b=Math.round(h*q);if($.gl.width!==a||$.gl.height!==b){$.gl.width=a;$.gl.height=b}};
function paint(){if(soft)return paintSoft();if(!gliding)dots(dpr);gl.viewport(0,0,$.gl.width,$.gl.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);if(!V||X&&X.plain)return;const Q=sides();gl.enable(gl.SCISSOR_TEST);Q.forEach(([v,a,b],i)=>{if(!v||!v.g||b<=a)return;side=i;const l=Math.round(a*gq);gl.scissor(l,0,Math.round(b*gq)-l,$.gl.height);gl.uniform1i(U.wr,run&&run.nh?1:0);if(far&&run&&run.nh){side=2+i;pass({...v,g:Object.fromEntries(Object.entries(v.g).map(([k,g])=>[k,g&&g.nh]))});side=i;gl.uniform1i(U.wr,v.g[spec(v.map).f[0]]?.nh?2:1)}pass(v)});side=0;gl.disable(gl.SCISSOR_TEST)}
function pass(V){const s=spec(V.map),g=V.g[s.f[0]],g2=s.f[1]&&V.g[s.f[1]];if(!g||s.f[1]&&!g2)return;
  put("F",g,g.v,"sF");if(g2)put("F2",g2,g2.v,"sF2");gl.uniform1i(U.two,g2?1:0);gl.uniform1f(U.fk,s.k);gl.uniform1f(U.hs,HGT[s.h][1]);if(g.t)put("T",g,g.t);
  // Half a step off, so a flat patch saved right on a line's value does not fill in solid
  const u=[["press","g_msl","C0","s0","g0"],["hgt",s.h,"C1","s1","g1"],["frz","a_t2m","C2","s2","g2"],["thk","k_thk","C3","s3","g3"]].map(([l,n,t,sc,pl])=>{const X=V.g[n];if(!on.has(l)||!X||V.diff&&n===s.f[0])return 0;put(t,X,X.v,sc);gl.uniform2f(U[sc],X.off+X.st/2,X.st);place(pl,X);return 1});
  colours(V);gl.uniform1f(U.dz,V.diff||0);gl.uniform1i(U.isT,g.t?1:0);place("gd",g);gl.uniform4fv(U.use,u);gl.uniform3fv(U.lc,on.has("dark")?[.85,.9,.95]:[.1,.14,.2]);gl.uniform1f(U.op,op);gl.uniform2f(U.c,S.x,S.y);gl.uniform2f(U.sz,$.gl.width,$.gl.height);gl.uniform1f(U.k,S.k*gq);gl.uniform1f(U.lw,Math.min(1,gq/dpr));gl.drawArrays(gl.TRIANGLES,0,3)}

// The same picture without a graphics chip: every dot is worked out here. One dot a pixel when the map is still, fewer while it moves.
function paintSoft(){if(!gliding)dots(1);else dots(Math.min(.5,gq));const W=$.gl.width,H=$.gl.height;soft.clearRect(0,0,W,H);if(!V||X&&X.plain)return;const im=soft.createImageData(W,H),o=new Uint32Array(im.data.buffer);
  sides().forEach(([v,a,b])=>{if(!v||!v.g||b<=a)return;const l=Math.round(a*gq),r=Math.min(W,Math.round(b*gq)),nh=run&&run.nh;if(far&&nh)passSoft({...v,g:Object.fromEntries(Object.entries(v.g).map(([k,g])=>[k,g&&g.nh]))},o,W,H,l,r);passSoft(v,o,W,H,l,r)});soft.putImageData(im,0,0)}
function passSoft(v,o,W,H,l,r){const s=spec(v.map),g=v.g[s.f[0]],g2=s.f[1]&&v.g[s.f[1]];if(!g||s.f[1]&&!g2)return;
  const K=steps(v.map,keysOf(v)),nk=K.length/4,ink=(R,G,B,A)=>(A*255<<24|B*255<<16|G*255<<8|R*255)>>>0,col=Array.from({length:nk},(_,i)=>ink(K[i*4+1],K[i*4+2],K[i*4+3],op)),nh=!!(run&&run.nh),edge=nh&&g.nh?1.5:0,dz=v.diff||0,
    gx=q=>Float64Array.from({length:W},(_,x)=>{let lo=il((x/gq-w/2)/S.k+S.x);if(nh)lo=q.west+((lo-q.west)%360+360)%360;return(lo-q.west)/q.dx}),gy=(q,y)=>(q.north-ia((y/gq-h/2)/S.k+S.y))/q.dy,
    smp=(q,a,x,y)=>{const i=Math.min(q.W-2,x|0),j=Math.min(q.H-2,y|0),u=x-i,t=y-j,p=j*q.W+i,A=a[p],B=a[p+1],C=a[p+q.W],D=a[p+q.W+1];if(A!==65535&&B!==65535&&C!==65535&&D!==65535)return(A*(1-u)+B*u)*(1-t)+(C*(1-u)+D*u)*t;
      let m=0,n=0;const add=(e,z)=>{if(e!==65535){m+=e*z;n+=z}};add(A,(1-u)*(1-t));add(B,u*(1-t));add(C,(1-u)*t);add(D,u*t);return n<.5?NaN:m/n},
    step=(z,a,b)=>{if(!(z>=K[a*4]))return-1;let e=b-1;while(a<e){const m=a+e+1>>1;if(K[m*4]<=z)a=m;else e=m-1}return a},X0=gx(g),d=on.has("dark"),lc=d?[.85,.9,.95]:[.1,.14,.2],c1=ink(...lc,1),
    L=[["thk","k_thk",6],["frz","a_t2m",0],["hgt",s.h,HGT[s.h][1]],["press","g_msl",4]].map(([k,n,st])=>{const q=v.g[n];return on.has(k)&&q&&!(v.diff&&n===s.f[0])?{q,st,X:q===g?X0:gx(q),up:new Int32Array(W).fill(1e9)}:null}).filter(Boolean);
  for(let y=0;y<H;y++){const Y=gy(g,y);
    if(Y>=edge&&Y<=g.H-1-edge)for(let x=l;x<r;x++){const Q=X0[x];if(!(Q>=edge&&Q<=g.W-1-edge))continue;let z=smp(g,g.v,Q,Y)*g.st+g.off,i;if(g2)z=Math.hypot(z,smp(g2,g2.v,Q,Y)*g2.st+g2.off)*s.k;
      if(g.t){const a=Q|0,b=Y|0,u=Q-a,t=Y-b,n=[0,0,0,0,0],p=b*g.W+a;n[g.t[p]]+=(1-u)*(1-t);n[g.t[p+1]]+=u*(1-t);n[g.t[p+g.W]]+=(1-u)*t;n[g.t[p+g.W+1]]+=u*t;let k=1;for(let j=2;j<5;j++)if(n[j]>n[k])k=j;i=step(z,(k-1)*nk/4,k*nk/4)}else i=step(z,0,nk);
      o[y*W+x]=i<0||dz&&Math.abs(z)<dz?0:col[i]}
    for(const{q,st,X,up}of L){const Y=gy(q,y);if(!(Y>=0&&Y<=q.H-1))continue;let was=1e9;for(let x=l;x<r;x++){const Q=X[x];if(!(Q>=0&&Q<=q.W-1)){was=up[x]=1e9;continue}const z=smp(q,q.v,Q,Y)*q.st+q.off,n=z!==z?1e9:st?Math.floor(z/st):+(z>32);
      if(n!==1e9&&(was!==1e9&&n!==was||up[x]!==1e9&&n!==up[x]))o[y*W+x]=st===6&&q===v.g.k_thk?(z<543?ink(.12,.35,.85,1):ink(.8,.15,.15,1)):st?c1:ink(.85,.05,.4,1);was=up[x]=n}}}}

// ---------------------------------------------------------------- land, borders, labels
const bc=$.base.getContext("2d"),oc=$.over.getContext("2d"),wc=$.wind.getContext("2d");
function path(d){const p=new Path2D();for(const l of d){let x=l[0],y=l[1];p.moveTo(mx(x/1e3)*1e3,my(y/1e3)*1e3);for(let i=2;i<l.length;i+=2){x+=l[i];y+=l[i+1];p.lineTo(mx(x/1e3)*1e3,my(y/1e3)*1e3)}}p.raw=d;return p}
const tf=c=>{const q=S.k*dpr/1e3;c.setTransform(q,0,0,q,(w/2-S.x*S.k)*dpr,(h/2-S.y*S.k)*dpr);return 1e3/S.k};
const geo=()=>area?G[area]||{}:G;
function land(bc){const d=on.has("dark"),sea=d?"#0a121d":"#cfdce8";bc.setTransform(1,0,0,1,0,0);bc.fillStyle=sea;bc.fillRect(0,0,bc.canvas.width,bc.canvas.height);const B=geo();if(wide()){const c=d?"#1a2735":"#fbfbf9";bc.fillStyle=c;for(const o of[-1e3,0,1e3]){tf(bc);bc.translate(o,0);bc.fillStyle=c;bc.fill(G.hemi.land,"evenodd");bc.fillStyle=sea;bc.fill(G.hemi.lakes)}for(const[B,p]of patches()){tf(bc);bc.save();bc.clip(p);bc.fillStyle=sea;bc.fill(p);bc.fillStyle=c;bc.fill(B.land);bc.fillStyle=sea;bc.fill(B.lakes);bc.restore()}return}if(!B.land)return;tf(bc);if(storm){if(!G.world)return;bc.fillStyle=d?"#1a2735":"#fbfbf9";for(const o of[-1e3,0,1e3]){tf(bc);bc.translate(o,0);bc.fill(G.world)}return}
  bc.fillStyle=d?"#1a2735":"#fbfbf9";bc.fill(B.land);bc.fillStyle=sea;bc.fill(B.lakes)}
const base=()=>land(bc);
// Around the hemisphere: a simple world map, with the detailed land and borders of the US, Alaska and Europe set into it
const wide=()=>!!(run&&run.nh&&!area&&!storm&&G.hemi),PATCH=[["",[-144.8,-50.3,15.3,64.8]],["ak",[-179.7,-144.8,15.3,72.6]],["eu",[-31.6,55.6,29.4,72.6]]],box=p=>{const r=new Path2D();r.rect(mx(p[0])*1e3,my(p[3])*1e3,(mx(p[1])-mx(p[0]))*1e3,(my(p[2])-my(p[3]))*1e3);return r},patches=()=>PATCH.map(([a,p])=>[a?G[a]:G,box(p)]).filter(([B])=>B&&B.land);
function tag_(s,x,y,o={}){REC.push([s,(an[0]-w/2)/S.k+S.x,(an[1]-h/2)/S.k+S.y,x-an[0],y-an[1],o,sd]);ink(s,x,y,o)}
function ink(s,x,y,o){oc.font=(o.w||600)+" "+(o.s||12)+"px Barlow,Arial,sans-serif";oc.textAlign="center";oc.textBaseline="middle";oc.lineJoin="round";oc.lineWidth=o.h||3.5;oc.strokeStyle=o.b||"#fff";oc.fillStyle=o.c||"#10233a";oc.strokeText(s,x,y);oc.fillText(s,x,y)}
// Our ensemble's lows: a dot for each member's low, in its model's color (x_lows: a row a member of latitude, longitude, mb)
const FAMS=[["GFS members","#eb6834","GFS"],["Euro members","#2a78d6","Euro"],["Euro AI members","#1baf7a","Euro AI"]],famOf=n=>FAMS.find(q=>q[2]===String(n).replace(/ \d+$/,""));
function lowMarks(g){const N=(P("lows")||{}).names||[];oc.lineWidth=1.5;oc.strokeStyle="#fff";for(let i=0;i<g.H;i++){oc.fillStyle=(famOf(N[i])||FAMS[0])[1];for(let j=0;j<g.W;j+=3){const q=i*g.W+j;if(g.v[q]===65535)break;const[x,y]=px(g.v[q+1]*g.st+g.off,g.v[q]*g.st+g.off);oc.beginPath();oc.arc(x,y,5.5,0,7);oc.fill();oc.stroke()}}}
let boxes=[],edge=null,REC=[],an=[0,0],sd=0;const free=(x,y,a,b)=>{if(x<4||y<4||x>w-4||y>h-4||edge&&(x-a<edge[0]||x+a>edge[1]))return false;for(const q of boxes)if(Math.abs(q[0]-x)<q[2]+a&&Math.abs(q[1]-y)<q[3]+b)return false;boxes.push([x,y,a,b]);an=[x,y];return true};
function lineLabels(g,st){const step=150,d=on.has("dark"),c=d?"#e6eef6":"#17263a",b=d?"#0a121d":"#fff";
  for(let Y=60;Y<h;Y+=step)for(let X=40;X<w;X+=step){let p=null;for(let x=X;x<X+step;x+=5){const q=ll(x,Y),v=at(g,q[0],q[1],bsp);if(v==null){p=null;continue}
    if(p!=null&&Math.floor(v/st)!==Math.floor(p/st)&&Math.abs(v-p)<st){const s=Math.max(Math.floor(v/st),Math.floor(p/st))*st;if(free(x,Y,20,10))tag_(s,x-2,Y,{c,b});break}p=v}}}
function extremes(g){if(g.hl)return g.hl;const v=g.v,o=[],q=.25/g.dx,qy=.25/g.dy,st=Math.max(1,Math.round(q)),e=(g.W>700&&g.dx===.5?1:.5)/g.st;                       // pressure centres: lowest or highest within about 4 degrees
  const X0=Math.ceil(4*q),Y0=Math.ceil(4*qy),ring=[];for(let r=1;r<=17;r=r<3?r+1:r+3)for(let t=0;t<16;t++){const a=Math.round(r*q*Math.cos(t*.3927)),b=Math.round(r*.8*qy*Math.sin(t*.3927));if(a||b)ring.push([a,b,r>3])}
  for(let y=Y0;y<g.H-Y0;y+=st)for(let x=X0;x<g.W-X0;x+=st){const c=v[y*g.W+x];if(c===65535)continue;for(const s of[1,-1]){let ok=true;
    for(const[a,b,far]of ring){const X=x+a,Y=y+b;if(X<0||Y<0||X>=g.W||Y>=g.H)continue;const n=v[Y*g.W+X];if(n===65535||s*(n-c)>(far?-e:0)){ok=false;break}}
    if(ok&&!o.some(p=>p[2]===s&&Math.hypot((p[0]-x)/q,(p[1]-y)/qy)<14))o.push([x,y,s,c*g.st+g.off])}}
  return g.hl=o}
// a value in words; short: only the number, for the map
function show(m,D,v,lo,la,short){if(short&&/^(dgzw|sqp|ehi\d|uh\w*|hail\w*|etop|vil|ltg|updraft|ref\d+|refrun|cape3)$/.test(m)&&v<(keyOf(m)[0]||[0])[0])return"";if(/^(mem24|stories)$/.test(m))return v<.01?short?"":"Dry":short?rainIn(v).split(" ")[0]:["","Rain","Snow","Ice or sleet","Ice or sleet"][typeAt(D["x_"+m],lo,la)]+", "+rainIn(v)+(m==="mem24"?" in 24 hours":" in 6 hours");if(/^ptype[13]$/.test(m)){if(v<.005)return short?"":"Dry";return short?rainIn(v).split(" ")[0]:TYPE[typeAt(D["x_"+m],lo,la)]+", "+rainIn(v)+(m==="ptype1"?" in 1 hour":" in 3 hours")}if(m==="refpt")return v<5?short?"":"No rain or snow":short?String(Math.round(v)):TYPE[typeAt(D.x_refpt,lo,la)]+", "+Math.round(v)+" dBZ";if(/^ptype/.test(m)){if(v<.01)return short?"":"Dry";return short?rainIn(v).split(" ")[0]:TYPE[typeAt(D.b_ptype,lo,la)]+", "+rainIn(v)+"/hr"}
  const p=P(m)||{},u=p.units;let s;if(isSnow(m))s=snowIn(v);else if(u==="in")s=rainIn(Math.max(0,v));else if(u==="mph")s=mph(Math.max(0,v));else if(u==="°F"&&!isDiff(m))s=dg(v);
  else{if(u==="%"&&v>100)v=100;const[x,q]=inUnits(m,v),a=Math.abs(x);if(/^(refc|refrun|ref10)$/.test(m)&&v<5)return short?"":"No rain or snow";s=(/^(lclh|frzl)$/.test(m)?Math.round(x/(met?50:100))*(met?50:100):+x.toFixed(u===""&&m!=="fosb"||u==="ft"&&a<10||isDiff(m)&&a<10?1:0)+0)+(q[0]==="°"?short?"°":q:q==="%"?"%":q?" "+q:"")}
  s=plus(m,s);if(!short)return s;s=s.replace(/ .*$/,"");return s==="0"&&(u==="in"||u==="%"||u==="J/kg"||m==="okubo")||s==="0%"&&/^Ensemble/.test(p.group||"")?"":s}
// Where a model that covers only a part ends: grayed outside, so an empty place there doesn't read as a dry one. [lon,lat,...]
const EDGE={hrrrak:[-180,50,-180,71.9,-176.2,73,-125,73,-125,64,-126.9,58.2,-128.4,51.7,-141.6,51.6,-147.1,51.1,-153.3,50],icond2:[-.48,43.2,-3.9,56.54,-3.9,57.44,4.92,58.1,14.73,58.1,20.28,57.78,20.28,56.6,17.79,43.32],arome:[-8.15,37.5,-12,54.67,-6.25,55.15,-.5,55.38,7.83,55.27,16,54.67,12.2,37.5],ukv:[-17,46,-17,62.5,9,62.5,9,46]},EP={};
function shadeOut(oc){const e=area&&EDGE[id];if(!e)return;if(!EP[id]){const p=new Path2D(),q=(x,y,m)=>p[m?"moveTo":"lineTo"](mx(x)*1e3,my(y)*1e3),r=(L)=>{L.forEach(([x,y],i)=>q(x,y,!i));p.closePath()};
    r([[-230,-10],[-230,84],[90,84],[90,-10]]);const L=[];for(let i=0;i<e.length;i+=2)L.push([e[i],e[i+1]]);r(L);EP[id]=p}
  oc.save();tf(oc);oc.fillStyle=on.has("dark")?"rgba(150,165,185,.35)":"rgba(70,85,105,.38)";oc.fill(EP[id],"evenodd");oc.restore()}
function lines(oc){const d=on.has("dark"),B=geo();shadeOut(oc);
  const inside=B=>{if(!B.states)return;const u=tf(oc);oc.lineJoin="round";for(const[p,c,q]of borderSet(B))if(p){oc.strokeStyle=c;oc.lineWidth=q*u;oc.stroke(p)}};
  if(wide()){const L=patches();for(const o of[-1e3,0,1e3]){const u=tf(oc);oc.save();if(!o){const q=new Path2D();q.rect(-1e4,-1e4,3e4,3e4);for(const[,p]of L)q.addPath(p);oc.clip(q,"evenodd")}{const q=new Path2D();q.rect(-1e4,-1e4,3e4,3e4);for(const x of[-1e3,0,1e3,2e3])q.rect(x-.35,-1e4,.7,3e4);oc.clip(q,"evenodd")}oc.translate(o,0);oc.strokeStyle=d?"rgba(255,255,255,.6)":"rgba(15,25,40,.72)";oc.lineWidth=1.05*u;oc.lineJoin="round";oc.stroke(G.hemi.land);oc.stroke(G.hemi.borders);oc.restore()}
    for(const[B,p]of L){tf(oc);oc.save();oc.clip(p);inside(B);oc.restore()}return}
  if(storm&&G.world)for(const o of[-1e3,0,1e3]){const u=tf(oc);oc.translate(o,0);oc.strokeStyle=d?"rgba(255,255,255,.6)":"rgba(15,25,40,.72)";oc.lineWidth=1.1*u;oc.lineJoin="round";oc.stroke(G.world);oc.stroke(G.wb)}
  else inside(B)}
// [border, color, width] to draw at this zoom, bottom one first
function borderSet(B){const d=on.has("dark"),z=S.k/360,c=d?"rgba(255,255,255,.6)":"rgba(15,25,40,.72)";
  return[...(z>13?[...(on.has("county")?[[B.counties,d?"rgba(255,255,255,.2)":"rgba(20,30,45,.24)",.6]]:[]),[B.ponds,d?"rgba(255,255,255,.4)":"rgba(15,25,40,.45)",.8]]:[]),[B.states,c,z>25?1.3:.9],[B.coast,c,z>25?1.6:1.15]]}
function over(){oc.setTransform(1,0,0,1,0,0);oc.clearRect(0,0,$.over.width,$.over.height);const d=on.has("dark"),z=S.k/360;
  lines(oc);
  oc.setTransform(dpr,0,0,dpr,0,0);room();REC=[];boxes=bare?[]:RES.slice();                // the panels, buttons and site name keep their room
  dot();
  if(V&&V.map==="lows"&&V.g.x_lows&&!X)lowMarks(V.g.x_lows);if(X&&X.over)X.over(oc);
  if(!V||X&&X.plain)return;sides().forEach(([v,a,b],i)=>{if(v&&v.g){sd=i;edge=X&&X.V2?[a,b]:null;words(v,d,z)}});edge=null}
function dot(){if(pin){const[x,y]=px(pin.lo,pin.la);oc.beginPath();oc.arc(x,y,7,0,7);oc.fillStyle="#f2a900";oc.fill();oc.lineWidth=3;oc.strokeStyle="#10233a";oc.stroke();boxes.push([x,y,9,9])}}
const lap=(lo,la)=>{const p=px(lo,la);if(!(run&&run.nh)||p[0]>=0&&p[0]<=w)return p;for(const o of[-360,360]){const q=px(lo+o,la);if(q[0]>=0&&q[0]<=w)return q}return p};      // the same place one trip around the world on, if that is the one in view
function words(V,d,z){const m=V.map,g=V.g[spec(m).f[0]],PR=V.g.g_msl;
  if(on.has("hl")&&PR&&!(V.diff&&g===PR))for(const[G1,x,y,s,v]of PR.nh?extremes(PR.nh).filter(e=>{const la=PR.nh.north-e[1]*PR.nh.dy;return la<78&&la>-68&&Math.abs(la)>12&&(e[2]>0?e[3]>1002:e[3]<1020)})       /* a dent in a big high is not a low */.map(e=>[PR.nh,...e]):extremes(PR).map(e=>[PR,...e])){const[X,Y]=lap(G1.west+x*G1.dx,G1.north-y*G1.dy);if(!free(X,Y+8,18,24))continue;const c=s>0?(d?"#7fb0ff":"#1c4fc4"):(d?"#ff7b7b":"#d01f1f"),b=d?"#0a121d":"#fff";tag_(s>0?"H":"L",X,Y,{s:30,w:700,c,b,h:5});tag_(Math.round(v),X,Y+21,{s:13,c,b})}
  if(on.has("nums")&&g&&!(rough(V)&&/^(wchill|wind10)/.test(m))){let n=0;const near=z>22;for(const p of towns()){if(p[4]<2&&z<45)continue;const lo=p[3]/100,la=p[2]/100,[x,y]=lap(lo,la);if(x<26||y<16||x>w-26||y>h-16)continue;const v=val(V.g,m,lo,la,V);if(v==null)continue;
      const s=V.say?V.say(v,1):show(m,V.g,v,lo,la,1);
      if(!s||!free(x,y,near?34:17,near?17:11))continue;tag_(s,x,y,{s:15,c:d?"#fff":"#10233a",b:d?"#0a121d":"#fff"});if(near)tag_(p[0],x,y+14,{s:11.5,w:500,c:d?"#cfdbe7":"#33475d",b:d?"#0a121d":"#fff",h:3});if(++n>130)break}}
  const H=spec(m).h;if(on.has("press")&&PR&&!(V.diff&&g===PR))lineLabels(PR,4);if(on.has("hgt")&&V.g[H]&&!(V.diff&&g===V.g[H]))lineLabels(V.g[H],HGT[H][1]);if(on.has("thk")&&V.g.k_thk)lineLabels(V.g.k_thk,6)}

// ---------------------------------------------------------------- moving wind
let wt=0;
function windOn(){cancelAnimationFrame(wt);wc.setTransform(1,0,0,1,0,0);wc.clearRect(0,0,$.wind.width,$.wind.height);if(X||hold)return;const W2=V&&spec(V.map).w,u0=V&&V.g[W2[0]],v0=V&&V.g[W2[1]],sp=W2===WU?.05:.0288;if(!active||!on.has("wind")||!u0||!v0)return;
  const still=matchMedia("(prefers-reduced-motion:reduce)").matches,mk=p=>{p.x=Math.random()*w;p.y=Math.random()*h;p.a=Math.random()*70|0;return p},P=Array.from({length:Math.min(2200,w*h/320)|0},()=>mk({}));
  const go=()=>{wc.setTransform(dpr,0,0,dpr,0,0);if(!still){wc.globalCompositeOperation="destination-in";wc.fillStyle="rgba(0,0,0,.93)";wc.fillRect(0,0,w,h);wc.globalCompositeOperation="source-over"}
    wc.strokeStyle=on.has("dark")?"rgba(255,255,255,.75)":"rgba(14,28,48,.62)";wc.lineWidth=1.2;wc.beginPath();
    for(const p of P){let[lo,la]=ll(p.x,p.y),u=u0,v=v0;if(u.nh&&v.nh){lo=wrap(lo);if(lo<u.west||lo>u.west+u.dx*(u.W-1)||la>u.north||la<u.north-u.dy*(u.H-1)){u=u.nh;v=v.nh}}const X=Math.round((lo-u.west)/u.dx),Y=Math.round((u.north-la)/u.dy);if(p.a++>80||X<0||Y<0||X>=u.W||Y>=u.H||p.x<0||p.y<0||p.x>w||p.y>h){mk(p);continue}
      const i=Y*u.W+X;if(u.v[i]===65535||v.v[i]===65535){mk(p);continue}const a=p.x+(u.v[i]*u.st+u.off)*sp,b=p.y-(v.v[i]*v.st+v.off)*sp;wc.moveTo(p.x,p.y);wc.lineTo(a,b);p.x=a;p.y=b}wc.stroke()};
  if(still){for(let i=0;i<40;i++)go();return}
  let last=0;const loop=t=>{if(!active)return;if(t-last>30){last=t;go()}wt=requestAnimationFrame(loop)};wt=requestAnimationFrame(loop)}

// ---------------------------------------------------------------- drawing loop and moving around
// While the map moves, land and labels are not drawn again: a copy of the land a good deal bigger than the screen is slid and stretched, and the labels ride along.
// Borders are drawn by the graphics chip in every frame (chipLines), so they stay thin and sharp while zooming. Everything is drawn in full as soon as it stops.
// If a device still can't keep up, the colors are drawn with fewer dots until then.
let mv=0,raf=0,gliding=false,slow=0,few=1,kept=false,fell=false;const KC={};
// Every piece of a border is a thin box as wide as the line, with soft edges. A computer without a graphics chip draws them the plain way, which is quicker there
let LG;const lg=()=>{if(LG!==undefined)return LG;LG=null;try{const c=document.createElement("canvas"),g=c.getContext("webgl2",{premultipliedAlpha:true});if(!g)return LG;const inf=g.getExtension("WEBGL_debug_renderer_info");if(/swiftshader|llvmpipe|software|basic render/i.test(inf?g.getParameter(inf.UNMASKED_RENDERER_WEBGL):""))return LG=0;const pr=g.createProgram(),sh=(t,x)=>{const q=g.createShader(t);g.shaderSource(q,x);g.compileShader(q);g.attachShader(pr,q)};
  sh(g.VERTEX_SHADER,`#version 300 es
precision highp float;layout(location=0)in vec4 s;uniform vec2 c,sz;uniform float k,wd;out vec2 q;flat out float n;
void main(){vec2 a=(s.xy-c)*k,b=(s.zw-c)*k,d=b-a;n=length(d);d=n>1e-4?d/n:vec2(1,0);float e=wd*.5+1.;bool r=(gl_VertexID&1)==1,u=gl_VertexID>1;q=vec2(r?n+e:-e,u?e:-e);vec2 p=a+d*q.x+vec2(-d.y,d.x)*q.y;gl_Position=vec4(p.x*2./sz.x,-p.y*2./sz.y,0,1);}`);
  sh(g.FRAGMENT_SHADER,`#version 300 es
precision highp float;in vec2 q;flat in float n;uniform float wd;uniform vec4 col;out vec4 o;
void main(){float d=length(vec2(q.x-clamp(q.x,0.,n),q.y)),a=clamp(wd*.5+.5-d,0.,1.)*min(wd,1.);o=vec4(col.rgb*col.a,col.a)*a;}`);
  g.linkProgram(pr);if(!g.getProgramParameter(pr,g.LINK_STATUS))throw Error(g.getProgramInfoLog(pr));g.useProgram(pr);const u={};for(const n of["c","sz","k","wd","col"])u[n]=g.getUniformLocation(pr,n);
  g.enable(g.BLEND);g.blendEquation(g.MAX);g.enableVertexAttribArray(0);g.vertexAttribDivisor(0,1);c.addEventListener("webglcontextlost",()=>{LG=null});LG={c,g,u,b:new Map()}}catch(e){console.error("borders",e)}return LG};
const rim=x=>Math.abs(x-Math.round(x))<35e-5;      // land files are cut at 180 degrees: that cut is not a coast
function segs(p){let b=LG.b.get(p);if(b)return b;const n=p.raw.reduce((a,l)=>a+Math.max(0,l.length/2-1),0),a=new Float32Array(n*4);let i=0;for(const l of p.raw){let x=l[0],y=l[1],X=mx(x/1e3),Y=my(y/1e3);for(let q=2;q<l.length;q+=2){x+=l[q];y+=l[q+1];const X2=mx(x/1e3),Y2=my(y/1e3);if(!rim(X)||!rim(X2)){a[i++]=X;a[i++]=Y;a[i++]=X2;a[i++]=Y2}X=X2;Y=Y2}}
  const g=LG.g;b={n:i/4,b:g.createBuffer()};g.bindBuffer(g.ARRAY_BUFFER,b.b);g.bufferData(g.ARRAY_BUFFER,a,g.STATIC_DRAW);LG.b.set(p,b);return b}
function chipLines(oc){const B=geo();if(storm||!B.states||!lg())return false;const{c,g,u}=LG,W=$.over.width,H=$.over.height;if(c.width!==W||c.height!==H){c.width=W;c.height=H}
  g.viewport(0,0,W,H);g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT);g.uniform2f(u.sz,W,H);g.uniform1f(u.k,S.k*dpr);
  const go=(L,o=0)=>{g.uniform2f(u.c,S.x-o,S.y);for(const[p,col,q]of L){if(!p||!p.raw)continue;const b=segs(p),m=col.match(/[\d.]+/g).map(Number);g.bindBuffer(g.ARRAY_BUFFER,b.b);g.vertexAttribPointer(0,4,g.FLOAT,false,0,0);g.uniform1f(u.wd,q*dpr);g.uniform4f(u.col,m[0]/255,m[1]/255,m[2]/255,m[3]);g.drawArraysInstanced(g.TRIANGLE_STRIP,0,4,b.n)}};
  if(wide()){const c=on.has("dark")?"rgba(255,255,255,.6)":"rgba(15,25,40,.72)",k=S.k*dpr;for(const o of[-1,0,1])go([[G.hemi.land,c,1.05],[G.hemi.borders,c,1.05]],o);
    g.enable(g.SCISSOR_TEST);for(const[a,p]of PATCH){const B=a?G[a]:G;if(!B||!B.land)continue;const x0=Math.round((mx(p[0])-S.x)*k+W/2),x1=Math.round((mx(p[1])-S.x)*k+W/2),y0=Math.round(H/2-(my(p[2])-S.y)*k),y1=Math.round(H/2-(my(p[3])-S.y)*k);g.scissor(x0,y0,Math.max(0,x1-x0),Math.max(0,y1-y0));g.clear(g.COLOR_BUFFER_BIT);if(B.states)go(borderSet(B))}g.disable(g.SCISSOR_TEST)}
  else go(borderSet(B));
  if(!LG||g.isContextLost())return false;oc.setTransform(1,0,0,1,0,0);oc.drawImage(c,0,0);return true}
const kind=()=>[w,h,dpr,area,EDGE[id]?id:"",storm,on.has("dark"),on.has("county"),!!geo().land,!!geo().states,!!G.world,!!geo().counties,wide(),!!G.ak,!!G.eu,!!G.hemi].join();
function keep(m){const W=w,H=h,D=dpr,k=kind();if(!W||!G.land&&!geo().land)return false;kept=true;try{w=Math.ceil(W*m);h=Math.ceil(H*m);dpr=Math.min(D,Math.sqrt(12e6/(w*h)));for(const n of storm?["land","lines"]:["land"]){const c=KC[n]||(KC[n]=document.createElement("canvas")),a=Math.round(w*dpr),b=Math.round(h*dpr);if(c.width!==a||c.height!==b){c.width=a;c.height=b}const x=c.getContext("2d");x.setTransform(1,0,0,1,0,0);x.clearRect(0,0,a,b);n==="land"?land(x):lines(x)}Object.assign(KC,{x:S.x,y:S.y,k:S.k,w,h,kind:k,both:!!storm})}finally{w=W;h=H;dpr=D}return true}
const covers=()=>{if(KC.kind!==kind())return false;const q=S.k/KC.k,a=Math.abs(KC.x-S.x)*S.k,b=Math.abs(KC.y-S.y)*S.k;return q<(KC.both?2.4:1.8)&&KC.w*q/2-a>=w/2-1&&KC.h*q/2-b>=h/2-1};
function glide(){if(!covers()&&!keep(KC.kind===kind()&&S.k<KC.k*.98?2.4:!KC.both&&KC.kind===kind()&&S.k>KC.k*1.02?1.25:1.7)){base();paint();over();return}
  const q=S.k/KC.k,W=KC.w*q,H=KC.h*q,x=(KC.x-S.x)*S.k+w/2-W/2,y=(KC.y-S.y)*S.k+h/2-H/2;bc.setTransform(dpr,0,0,dpr,0,0);bc.drawImage(KC.land,x,y,W,H);dots(Math.max(.35,dpr*few));paint();if(X&&X.paint)X.paint();
  oc.setTransform(1,0,0,1,0,0);oc.clearRect(0,0,$.over.width,$.over.height);if(KC.both){oc.setTransform(dpr,0,0,dpr,0,0);oc.drawImage(KC.lines,x,y,W,H)}else{shadeOut(oc);if(!chipLines(oc))lines(oc)}oc.setTransform(dpr,0,0,dpr,0,0);dot();if(V&&V.map==="lows"&&V.g.x_lows&&!X)lowMarks(V.g.x_lows);if(X&&X.over)X.over(oc);if(!V||X&&X.plain)return;const Q=X&&X.V2?sides():null;
  for(const[s,lx,ly,dx,dy,o,n]of REC){const a=(lx-S.x)*S.k+w/2+dx,b=(ly-S.y)*S.k+h/2+dy;if(a<-20||b<-20||a>w+20||b>h+20||Q&&Q[n]&&(a<Q[n][1]||a>Q[n][2]))continue;ink(s,a,b,o)}}
const calm=()=>{cancelAnimationFrame(wt);wc.setTransform(1,0,0,1,0,0);wc.clearRect(0,0,$.wind.width,$.wind.height)};
function draw(moved){dirty=true;if(moved){if(!mv){calm();if(!fell)few=Math.min(1,few*1.3);fell=false}clearTimeout(mv);mv=setTimeout(()=>{mv=0;gliding=false;draw();windOn()},ptr.size?260:zt?110:140);gliding=moved===1}
  if(!raf&&active&&!hold)raf=requestAnimationFrame(t=>{raf=0;if(dirty&&active&&!hold&&w){dirty=false;if(gliding){kept=false;glide();const skip=kept;requestAnimationFrame(t2=>{if(skip)return;slow=slow*.7+Math.min(200,t2-t)*.3;if(slow>24&&few>.35){fell=true;few*=slow>60?.6:.85;slow=14}})}else{looksFar();base();paint();if(X&&X.paint)X.paint();over();clearTimeout(kt);kt=setTimeout(()=>{if(active&&!hold&&!gliding&&!(covers()&&Math.abs(S.k/KC.k-1)<.02&&Math.hypot(KC.x-S.x,KC.y-S.y)*S.k<w*.1))keep(1.7)},120)}}})}
function looksFar(){if(far&&deep||!V||!run||!run.nh||area||storm||hold)return;const g=V.g[spec(V.map).f[0]];if(!g)return;const[a,b]=ll(0,0),[c,d]=ll(w,h);if(!deep&&d<.5&&run.nh.s){far=deep=true;return refresh()}if(!far&&(a<g.west-.5||c>g.west+g.dx*(g.W-1)+.5||b>g.north+.5||d<g.north-g.dy*(g.H-1)-.5)){far=true;refresh()}}
let kt=0,zq=0,zp=[0,0],zt=0;
// A wheel notch or button is spread over a few frames, so zooming is a glide and not a jump
function zoomTo(x,y,q){zp=[x,y];zq=Math.max(-3,Math.min(3,zq+Math.log(q)));if(!zt){zt=performance.now();const go=t=>{const d=Math.max(4,Math.min(60,t-zt)),p=Math.abs(zq)<.008?zq:zq*(1-Math.exp(-d/55)),k=S.k;zt=t;zq-=p;zoomAt(zp[0],zp[1],Math.exp(p));if(zq&&S.k!==k)requestAnimationFrame(go);else zq=zt=0};requestAnimationFrame(go)}}
const ptr=new Map();let moved=0,pd=0;const xy=e=>{const r=$.map.getBoundingClientRect();return[e.clientX-r.left,e.clientY-r.top]},isCv=()=>true;
$.map.addEventListener("pointerdown",e=>{if(!isCv(e))return;$.map.setPointerCapture(e.pointerId);ptr.set(e.pointerId,xy(e));if(ptr.size===1)moved=0;pd=0;$.map.classList.add("drag")});
$.map.addEventListener("pointermove",e=>{const p=xy(e),q=ptr.get(e.pointerId);if(!q){if(isCv(e)&&e.pointerType==="mouse")tip(...p);else hide();return}
  if(ptr.size===1){const dx=p[0]-q[0],dy=p[1]-q[1];moved+=Math.abs(dx)+Math.abs(dy);if(moved>5){offSpot();S.x-=dx/S.k;S.y-=dy/S.k;clampS();hide();draw(1)}ptr.set(e.pointerId,p)}
  else{ptr.set(e.pointerId,p);const[a,b]=[...ptr.values()],d=Math.hypot(a[0]-b[0],a[1]-b[1]);moved=99;if(pd)zoomAt((a[0]+b[0])/2,(a[1]+b[1])/2,d/pd);pd=d;hide()}});
const end=e=>{const q=ptr.get(e.pointerId);ptr.delete(e.pointerId);pd=0;if(!ptr.size)$.map.classList.remove("drag");if(q&&e.type==="pointerup"&&moved<=5&&e.button<1){const[lo,la]=ll(...q);setPin(lo,la);if(e.pointerType!=="mouse")tip(...q)}};
$.map.addEventListener("pointerup",end);$.map.addEventListener("pointercancel",end);$.map.addEventListener("pointerleave",()=>{if(!ptr.size)hide()});
$.map.addEventListener("pointerdown",()=>{grab=true});$.map.addEventListener("pointerleave",e=>{if(e.pointerType==="mouse")grab=false});
$.map.addEventListener("wheel",e=>{if(!isCv(e)||emb&&!grab&&!e.ctrlKey&&!e.metaKey)return;e.preventDefault();zoomTo(...xy(e),Math.exp(-Math.max(-60,Math.min(60,e.deltaY))*.004))},{passive:false});
// What to call a spot: a town only inside it (bigger towns reach further), otherwise how far and which way from the nearest one. {name, by: that town, when the spot is outside it}
function where(lo,la){let b=null,m=.35;for(const p of towns()){const d=Math.hypot((p[3]/100-lo)*Math.cos(la*.01745),p[2]/100-la);if(d<m){m=d;b=p}}
  if(!b)return{name:Math.abs(la).toFixed(1)+(la<0?"°S, ":"°N, ")+Math.abs((lo+540)%360-180).toFixed(1)+((lo+540)%360-180>0?"°E":"°W")};
  const town=b[0]+", "+b[1],mi=m*69;if(mi<=2+.8*Math.sqrt(b[4]||1))return{name:town};
  const way=["north","northeast","east","southeast","south","southwest","west","northwest"][(Math.round(Math.atan2((lo-b[3]/100)*Math.cos(la*.01745),la-b[2]/100)*4/Math.PI)+8)%8],by=`${Math.round(met?mi*1.609344:mi)} ${met?"km":"miles"} ${way} of ${town}`;return{name:by,by}}
const near=(lo,la)=>where(lo,la).name;
// The county of a US spot, from the National Weather Service; null at sea, outside the US or when it doesn't answer
let counties=null;async function countyOf(lo,la){try{const r=await fetch(`https://api.weather.gov/points/${+la.toFixed(3)},${+wrap(lo).toFixed(3)}`);if(!r.ok)return null;const k=(((await r.json()).properties||{}).county||"").split("/").pop();if(!k)return null;
  counties=counties||await fetch("counties.json?v="+ver).then(r=>r.ok?r.json():null).catch(()=>null);const n=counties&&counties[k];return n?n+(k.startsWith("DC")?"":", "+k.slice(0,2)):null}catch(e){return null}}
function tip(x,y){hov=[x,y];const[lo,la]=ll(x,y),V=sideAt(x),v=V&&V.g&&!(X&&X.plain)?val(V.g,V.map,lo,la,V):null;if(v==null){hide();return}const t=$.tip,m=V.map,s=spec(m);
  t.replaceChildren(el("b",{text:rough(V)&&/^(wchill|wind10)/.test(m)?ROUGH:V.say?V.say(v):show(m,V.g,v,lo,la)}));if(X&&X.V2)t.append(el("div",{text:nameOf(V.id)}));
  for(const[l,n,k]of[["press","g_msl",v=>"Pressure "+Math.round(v)+" mb"],["frz","a_t2m",v=>"Temperature "+dg(v)],["hgt",s.h,v=>HGT[s.h][0].replace("heights","height")+" "+Math.round(v)+" dam"],["thk","k_thk",v=>"Thickness "+Math.round(v)+" dam"]]){const q=on.has(l)&&n!==s.f[0]&&at(V.g[n],lo,la,bsp);if(q!=null&&q!==false)t.append(el("div",{text:k(q)}))}
  t.append(el("div",{text:near(lo,la)}));t.hidden=false;const q=t.offsetWidth;t.style.left=Math.max(6,Math.min(w-q-6,x+16+q>w?x-q-14:x+16))+"px";t.style.top=Math.max(6,Math.min(h-t.offsetHeight-6,y+14))+"px"}
function hide(){hov=null;$.tip.hidden=true}

// ---------------------------------------------------------------- chart for a clicked spot: 7 days of temperature and precipitation, or (Expert) the map on screen
let CD=null,chartMap=false;
const pinName=()=>{$.pn.replaceChildren(pin.name,...(pin.sub?[el("small",{text:pin.sub})]:[]))};
async function setPin(lo,la,name){const at=name?{name}:where(lo,la),p=pin={lo,la,...at};if(at.by)countyOf(lo,la).then(c=>{if(c&&pin===p){p.name=c;p.sub=at.by;pinName()}});draw();$.pt.hidden=false;if(!$.snd.hidden)sounding();$.run.classList.remove("open");$.when.setAttribute("aria-expanded","false");await chartData()}
const sets=()=>{const any=g=>run.hours.some(x=>has(x,g)),one=a=>a.find(any);return{t:id==="cwxnet"?null:one(["0_t2m","a_t2m"]),p:one(["0_ptype","b_ptype"])}};      // the 3 km models have small copies for this
async function chartData(){if(!pin||!run)return;const n=++want2,p=pin,r=run,m=map,Q=sets(),own=!Q.t||(chartMap&&!isSimple()&&!/^(t2m|ptype|ptype_d|ptype1|ptype3)$/.test(m)),F=own?[...spec(m).f,...(/^ptype/.test(m)?["b_ptype"]:[])]:[Q.t,Q.p].filter(Boolean);
  pinName();$.ps.textContent="Loading the chart";$.pc.replaceChildren();CD=null;$.ty.hidden=own||!Q.p;$.cm.hidden=!Q.t||isSimple()||/^(t2m|ptype|ptype_d|ptype1|ptype3)$/.test(m);$.cm.replaceChildren(...[["Temperature and rain",false],[title1(m),true]].map(([t,v])=>btn(t,()=>{chartMap=v;chartData()},{"aria-pressed":String(own===v)})));
  if(id==="cwxnet"&&/^(t2m|wchill|wind10)/.test(m)){$.ps.textContent="No chart for this model: its points are about 100 miles apart. Pick another model for a chart here.";return}
  const H=(own?hoursOf(m):r.hours).filter(x=>(own||x<=168)&&(x<=(r.locked??1e9)||hasPlus())&&F.slice(0,1).every(g=>has(x,g)));if(!H.length){$.ps.textContent="Nothing to chart for this run yet.";return}
  if(own&&H.reduce((a,x)=>a+F.reduce((b,g)=>b+(r.at[x][gn(g)]||[0,0,0])[2],0),0)>14e6){$.ps.textContent="This model is too detailed to chart every hour of this map. Pick Temperature and rain, or hover over the map hour by hour.";return}
  try{const D=[],q=H.slice();let bad=0;const work=async()=>{while(q.length&&n===want2){const x=q.shift(),g0=await need(x,F),g=X&&X.part?X.part(g0):g0;if(n!==want2)return;const step=x-(H[H.indexOf(x)-1]??x);
      if(own)D.push({x,t:val(g,m,p.lo,p.la),a:0,k:0});
      else{const t=at(g[Q.t],p.lo,p.la),v=Q.p?at(g[Q.p],p.lo,p.la):0;D.push({x,t,s:step,a:Math.max(0,v||0)*step,k:v>=.0017?typeAt(g[Q.p],p.lo,p.la):0})}}};
    await Promise.all([work(),work(),work(),work()]);if(n!==want2)return;const ok=D.filter(e=>e.t!=null).sort((a,b)=>a.x-b.x);if(!ok.length){$.ps.textContent=/^(wave_|swell_)/.test(m)?"No waves here: this spot is on land or outside the wave model.":"That spot is outside the area this map covers.";return}
    const T=own?{}:await need(H[H.length-1],["c_snow","d_rain"]);if(n!==want2)return;const tot=k=>{const v=at(T[k],p.lo,p.la);return v==null?null:Math.max(0,v)};CD={D:ok,snow:tot("c_snow"),rain:tot("d_rain"),r,m,own};chart()}
  catch(e){if(n===want2)$.ps.textContent="The chart did not load. Click the map to try again."}}
function chart(){if(!CD||!pin||$.pt.hidden)return;const{D,snow,rain,own,m:cm}=CD,q=$.pc.clientWidth;if(!q||!D.length)return;const last=D[D.length-1].x,X1=Math.max(own?1:24,last),t=D.map(e=>e.t),a=Math.min(...t),b=Math.max(...t),r=Date.parse(CD.r.run+"Z"),base=own?190:108,tall=own?158:76;
  const say=v=>own?show(cm,{},v,0,0):dg(v),brief=v=>own?say(v).replace(/ (?!to).*$/,""):dg(v),all=Math.max(0,...((entry()||{}).all||[])),full=last>=Math.min(own?1e4:168,all),span=full?(own?"Whole run":last>=48?`Next ${Math.round(last/24)} days`:`Next ${last} hours`):`Through ${loc(new Date(r+last*36e5))} (${CD.r.locked!=null&&last>=CD.r.locked?"later days are in Plus":"the rest of this run is still coming in"})`;
  $.ps.textContent=own?`${title1(cm)}. ${span}: highest ${say(b)}, lowest ${say(a)}.`:`${span}: high ${dg(b)}, low ${dg(a)}`+(rain==null?"":`, ${rainIn(rain)} of precipitation`)+(snow==null?"":`, ${snow<.1?"no":snowIn(snow)+" of"} snow${id==="nbm"||isSimple()?"":" (10:1)"}`)+".";
  const X=x=>18+x*(q-36)/X1,Y=v=>base-(v-a)/Math.max(own?1e-6:8,b-a)*tall,m=Math.max(.1,...D.map(e=>e.a)),B=v=>v/m*62;let o="";
  const d0=new Date(r);d0.setHours(24,0,0,0);for(let d=new Date(d0),p=0;;){const x=(d-r)/36e5,e=Math.min(x,X1);if(X(e)-X(p)>=30)o+=`<text x="${(X(p)+X(e))/2}" y="228" text-anchor="middle">${new Date(r+(p+e)/2*36e5).toLocaleDateString([],{weekday:"short"})}</text>`;if(x>=X1)break;o+=`<line x1="${X(x)}" x2="${X(x)}" y1="16" y2="206" class="im-g"/>`;p=x;d.setDate(d.getDate()+1)}
  if(!own&&a<32&&b>32)o+=`<line x1="18" x2="${q-18}" y1="${Y(32)}" y2="${Y(32)}" stroke="#d90d66" stroke-dasharray="4 4"/><text x="20" y="${Y(32)-5}">${dg(32)}</text>`;
  D.forEach(e=>{if(e.k&&e.x>0){const l=X(e.x-e.s),wd=X(e.x)-l;o+=`<rect x="${l+Math.min(1.5,wd*.1)}" width="${Math.max(1.5,wd-Math.min(3,wd*.2))}" y="${206-B(e.a)}" height="${B(e.a)}" rx="${Math.min(2,wd/4)}" fill="${TYPE_C[e.k]}"/>`}});
  const top=D.reduce((p,e)=>e.a>p.a?e:p,D[0]),sum=D.reduce((p,e)=>p+e.a,0);if(top.k&&(rain==null||Math.abs(sum-rain)<=Math.max(.05,rain*.25)))o+=`<text class="im-v" x="${Math.min(q-26,Math.max(28,X(top.x-top.s/2)))}" y="${200-B(top.a)}" text-anchor="middle">${rainIn(top.a)}</text>`;      // no amount when the bars miss part of the time between maps
  if(f<=X1)o+=`<line x1="${X(f)}" x2="${X(f)}" y1="16" y2="206" stroke="#f2a900" stroke-width="3"/>`;
  o+=`<path d="M${D.map(e=>X(e.x)+" "+Y(e.t)).join("L")}" class="im-l"/>`;
  const hi=D[t.indexOf(b)],lo=D[t.indexOf(a)],cur=D.find(e=>e.x===f),gap=X1*.11;for(const e of new Set([hi,lo,...(cur&&Math.min(Math.abs(cur.x-hi.x),Math.abs(cur.x-lo.x))>=gap?[cur]:[])]))o+=`<circle cx="${X(e.x)}" cy="${Y(e.t)}" r="4" class="im-d"/><text class="im-v" x="${Math.min(q-16,Math.max(16,X(e.x)))}" y="${e===lo&&a!==b&&!own?Y(e.t)+18:Y(e.t)-9}" text-anchor="middle">${brief(e.t)}</text>`;
  $.pc.innerHTML=`<svg width="${q}" height="235" role="img" aria-label="${own?"This map's values":"Temperature and precipitation"} at this spot">${o}</svg>`}
// The air above the same spot, from the ground up, at the hour on the map (tools.js draws it from our GFS soundings)
const script=n=>new Promise((ok,no)=>{const s=document.createElement("script");s.src=n+"?v="+ver;s.onload=ok;s.onerror=()=>{s.remove();no(Error(n))};document.head.append(s)});
function sndText(){const o=!$.snd.hidden;$.sndb.textContent=o?"Hide the sounding":"Show the sounding";$.sndb.setAttribute("aria-expanded",String(o))}
let askStorm=null;let st0=0;function sounding(){clearTimeout(st0);if(!pin||!run||$.pt.hidden){$.snd.hidden=true;sndText();return}const p=pin,ms=R0()+f*36e5;st0=setTimeout(async()=>{try{if($.snd.pin===p&&$.snd.m===id&&$.snd.to&&$.snd.to(ms))return;$.snd.pin=p;$.snd.m=id;$.snd.to=null;if(!window.openSounding)await script("tools.js");if(!$.snd.hidden&&pin===p)await window.openSounding(p.la,wrap(p.lo),id,ms,$.snd)}catch(e){$.snd.textContent="The sounding did not load. Try again."}},$.snd.pin===p?250:0)}
new MutationObserver(()=>{if($.pt.hidden&&!$.snd.hidden){$.snd.hidden=true;sndText()}}).observe($.pt,{attributes:true,attributeFilter:["hidden"]});
$.pc.onclick=e=>{if(!CD)return;const x=(e.clientX-$.pc.getBoundingClientRect().left-18)/($.pc.clientWidth-36)*Math.max(CD.own?1:24,CD.D[CD.D.length-1].x);stop();go(x)};

// ---------------------------------------------------------------- controls
const loc=d=>d.toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric"}),zRun=t=>{if(!t)return"";const d=new Date(Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8)));return t.slice(8)+"Z "+d.toLocaleDateString([],{weekday:"short",month:"short",day:"numeric",timeZone:"UTC"})},
  // Simple view: the run's start on the visitor's own clock. The no-break space keeps "1 PM" together where the tools cut a run's name at its first space
  runName=t=>{if(!t||!isSimple())return zRun(t);const d=new Date(Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10)));return d.toLocaleTimeString([],{hour:"numeric"}).replace(/\s/g,"\u00a0")+" "+d.toLocaleDateString([],{weekday:"short",month:"short",day:"numeric"})},
  // "in 3 hours", "in 2 days", "5 hours ago"
  away=ms=>{const h=Math.round((ms-Date.now())/36e5),a=Math.abs(h),n=a<36?a:Math.round(a/24),t=`${n} ${a<36?"hour":"day"}${n===1?"":"s"}`;return!h?"About now":h>0?"In "+t:t+" ago"};
const nameOf=i=>({ifs:"Euro (ECMWF)"}[i=fam(i)]||((M.models||[]).find(m=>m.id===i)||{}).name||(ONLY[i]||[])[1]||i);
function labels(){const H=hoursOf(),i=H.indexOf(f);$.hr.max=Math.max(1,H.length-1);$.hr.value=Math.max(0,i);if(!run)return;const d=mapDay(map,run.run,f)||loc(vt(f));$.when.replaceChildren(d,el("small",{},...(isSimple()?[mapDay(map,run.run,f)?"":away(+vt(f))]:["Hour "+f,ico(DOWN,14)])));$.hr.setAttribute("aria-valuetext",d);runPanel()}
function title(){if(!V)return;if(X&&X.title){X.title();return}$.h.textContent=title1(V.map);$.sub.textContent=`${nameOf(V.id)}, ${runName(V.tag)} run`+(isSimple()||mapDay(V.map,run.run,V.f)?"":`. Valid ${vt(V.f).toISOString().slice(11,13)}Z`);if(V.map==="lows")$.sub.append(el("span",{class:"im-lowk"},...FAMS.map(([n,c])=>{const b=el("b");b.style.background=c;return el("i",{},b,n)}),"Each mark is one member's low, 1010 mb or deeper."))}
const layerSets=(l,m)=>({press:["g_msl"],hl:["g_msl"],hgt:[spec(m).h],thk:["k_thk"],frz:["a_t2m"],wind:spec(m).w}[l]||[]);
const fields=(m=map)=>[...new Set([...spec(m).all,...[...on].flatMap(l=>layerSets(l,m))])];
const canLayer=l=>!(area&&l==="county")&&(!run||run.hours.some(x=>layerSets(l,map).every(g=>has(x,g))));
// Load everything the chosen map needs, then switch the screen over in one go
const make=async(m,x,r)=>{const v={map:m,f:x,tag:r.tag,id:r.id,g:await need(x,fields(m),r)};return X&&X.build?X.build(v,r):v};
// An hour that is in Plus, for someone who doesn't have it: says so over the map, which stays on the last free hour. Some maps start later than that (5 and 7 days), so they have no free hours.
function offer(x){if(!$.offer){if(x==null)return;$.root.append(mk("offer","section",{class:"im-offer","aria-live":"polite"}))}$.offer.hidden=x==null;if(x==null)return;
  const all=!hoursOf().some(h=>h<=run.locked);$.offer.replaceChildren(el("h2",{text:all?run.locked?"This map is in Plus":"This model is in Plus":`${vt(x).toLocaleDateString([],{weekday:"long",month:"short",day:"numeric"})} is in Plus`}),el("p",{text:"Every day from CommunicateWeather One, the ensemble too, for $4.99 a month or $29.99 a year."}),el("a",{class:"im-go",href:"plus.html",text:"See Plus"}),el("a",{href:"plus.html#account",text:"Already have it? Sign in"}),all?btn("Open CW One Global, free for 2 days",()=>setModel("cwxai")):btn("Back to the free days",()=>go(run.locked)),el("small",{text:"The GFS, Euro, HRRR and other models are still free."}))}
async function refresh(){const n=++want;if(!run)return;const H=hoursOf();if(!H.length){V=null;draw();msg("This map isn't in for this run yet");return}
  if(!H.includes(f))f=H.reduce((a,b)=>Math.abs(b-f)<Math.abs(a-f)?b:a);labels();chart();const m=map,x=f,r=run,st=storm,late=setTimeout(()=>{if(n===want)msg("Loading "+title1(m))},180);
  try{const nv=await make(m,x,r);if(n!==want)return;offer();const G0=nv.g[spec(m).f[0]];if(X&&X.done)X.done(nv);V=nv;follow(G0,st);msg(far&&!area&&!st&&r.nh&&(r.nh.all?!r.nh.at[x]:deep&&r.nh.s&&!r.nh.s.at[x]&&ll(0,h)[1]<0)?r.nh.all?"Only North America is in for this hour so far":"South of the equator isn't in for this hour yet":"");title();if(emb)hash();draw();windOn();marks();if(hov)tip(...hov);if($.key.dataset.m!==id+m+(V.diff||""))keyBar();if($.snd&&!$.snd.hidden)sounding();preload()}
  catch(e){if(n===want&&e.plus){stop();msg("");if(!V){$.h.textContent=X&&X.name&&X.pick(m)?X.name():title1(m);$.sub.textContent=`${nameOf(id)}, ${runName(tag)} run`}offer(x)}else if(n===want){console.error(e);msg("This map did not load. Tap it again to retry.")}}finally{clearTimeout(late)}}
// The hurricane model's numbers move with the storm: keep the storm where it is on the screen
let mid0=null;
const edges=()=>run&&run.nh&&!area?run.nh.s||run.nh.all?LIM_WD:LIM_NH:LIM[area];
function follow(g,st){if(!st){if(mid0){mid0=null;lim=edges();view(home)}else{const l=edges();if(l!==lim){lim=l;clampS()}}return}const lo=g.west+g.dx*(g.W-1)/2,la=g.north-g.dy*(g.H-1)/2,k=run.id+st;
  if(!mid0||mid0.k!==k){lim=[lo-70,lo+70,-60,65];view([lo,la,g.dx*g.W*.8])}else{lim=[lo-70,lo+70,-60,65];S.x+=mx(lo)-mx(mid0.lo);S.y+=my(la)-my(mid0.la);clampS()}mid0={k,lo,la}}
// Get the hours after this one ready. The 3 km models are big, so only a few hours ahead until someone presses Play.
async function preload(){if(!V||lone)return;const H=hoursOf(),i=H.indexOf(f),fs=fields(),per=Object.values(V.g).reduce((a,g)=>a+(g?g.v.length*2+(g.nh?g.nh.v.length*2:0):0),0),n=Math.min(per>2.5e6&&!timer?3:999,Math.floor(ROOM*.7/per)),q=[...H.slice(i+1),...H.slice(0,i)].slice(0,n),big=per>2.5e6||n<H.length-1,me=run.tag+run.id+storm+map+fs+H.length+far+deep+(run.nh?run.nh.v+(run.nh.s?run.nh.s.v:""):"")+!!timer+(big?f:"");
  if(preload.k===me)return;preload.k=me;const work=async()=>{while(q.length&&active&&preload.k===me){await need(q.shift(),fs).catch(()=>{});marks()}};await Promise.all([work(),work(),work(),work()])}
function go(x){const H=hoursOf();if(!H.length)return;f=H.reduce((a,b)=>Math.abs(b-x)<Math.abs(a-x)?b:a);return refresh()}
function step(d){const H=hoursOf();if(!H.length)return;return go(H[(H.indexOf(f)+d+H.length)%H.length])}
function stop(){timer=0;$.play.textContent="Play"}
$.play.onclick=async()=>{if(timer)return stop();const me=timer=Date.now();$.play.textContent="Pause";while(timer===me&&active){await Promise.all([step(1),new Promise(r=>setTimeout(r,380))])}};
$.hr.oninput=()=>{stop();const H=hoursOf();if(H.length)go(H[+$.hr.value])};
addEventListener("keydown",e=>{if(!active||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||e.ctrlKey||e.metaKey||e.altKey)return;const k=e.key;if(k==="ArrowLeft"||k==="ArrowRight"){e.preventDefault();stop();step(k==="ArrowLeft"?-1:1)}else if(k==="+"||k==="=")zoomTo(w/2,h/2,1.6);else if(k==="-")zoomTo(w/2,h/2,1/1.6)});
function keyBar(){const q=$.key.clientWidth;if(!q||!run)return;$.key.dataset.m=id+map+(V&&V.diff||"");const K=scaleOf(map);let o="";if(V&&V.key){const k=V.key;k.forEach((e,j)=>{o+=`<rect x="${j*q/k.length}" width="${q/k.length+.4}" height="15" fill="${e[3]||e[2]}"/>`});o+=`<text x="0" y="31">${V.ends[0]}</text><text x="${q/2}" y="31" text-anchor="middle">no change</text><text x="${q}" y="31" text-anchor="end">${V.ends[1]}</text>`;$.key.innerHTML=`<svg width="${q}" height="36" role="img" aria-label="Color scale">${o}</svg>`;return}
  if(TWO.test(map)){const T=[["rain","Rain"],["snow","Snow"],...(map==="mem24"?[]:map==="stories"?[["frzr","Ice or sleet"]]:[["sleet","Sleet"],["frzr","Freezing rain"]])],wd=(q-8*(T.length-1))/T.length;T.forEach(([t,n],i)=>{const k=K.filter(x=>x[3]===t),x0=i*(wd+8);k.forEach((e,j)=>o+=`<rect x="${x0+j*wd/k.length}" width="${wd/k.length+.4}" height="15" fill="${e[2]}"/>`);o+=`<text x="${x0}" y="31">${n}</text>`})}
  else{const k=K.length>150?K.filter(e=>e[0]>=-30&&e[0]<110):K,fine=k.length>60;let r=-99;k.forEach((e,j)=>o+=`<rect x="${j*q/k.length}" width="${q/k.length+.4}" height="15" fill="${e[2]}"/>`);
    k.forEach((e,j)=>{const x=j*q/k.length,s=scaleNo(map,e[0]);if(x-r<Math.max(34,s.length*8+6)||x>q-18-8*unitOf(map).length||(fine&&e[0]%10)||(isSnow(map)&&j&&e[0]%1))return;r=x;o+=`<text x="${x}" y="31">${s}</text>`});o+=`<text x="${q}" y="31" text-anchor="end" class="im-v">${unitOf(map)}</text>`}
  $.key.innerHTML=`<svg width="${q}" height="36" role="img" aria-label="Color scale">${o}</svg>`}
// ---- which run this is, how much of it is in, and every forecast hour
// Only the newest run can still be coming in, so only it is held against the model's full list of hours.
let hoursKey="";
function runPanel(){$.run.hidden=!run||isSimple();if(!run)return;
  const m=entry(),all=m&&m.tag===tag&&m.all&&m.all.length?[...m.all].sort((a,b)=>a-b):run.hours,end=all[all.length-1],last=run.hours[run.hours.length-1],done=last>=end&&run.hours.length>=all.length-1,have=new Set(hoursOf());
  for(const p of[$.prog,$.prog2]){const long=h=>h<72?h+" hours":Math.round(h/24)+" days";p.textContent=isSimple()?done?`Forecast goes out ${long(end)}`:`Still coming in: ${long(last)} of ${long(end)} so far`:done?`All ${end} hours are in`:`Coming in: ${run.hours.length} of ${all.length} hours`}
  $.runh.querySelector(".im-n").textContent=`${last}/${end}`;$.rname.textContent=`${nameOf(id)} ${runName(tag)} run`;$.rwhen.replaceChildren(el("b",{text:`(+${f} hr) `}),mapDay(map,run.run,f)||loc(vt(f)));
  const k=[id,area,tag,storm,map,all.length,have.size].join();if(k!==hoursKey){hoursKey=k;$.eun.replaceChildren(...(["ifs","eps"].includes(id)?[euroNote()]:[]));
    $.hrs.replaceChildren(...[...new Set([...(/^ptype[13]$/.test(map)?[]:all),...have])].sort((a,b)=>a-b).map(x=>{const b=btn(String(x).padStart(3,"0"),()=>{stop();go(x)},{"data-f":x,title:have.has(x)?mapDay(map,run.run,x)||loc(vt(x)):"Not out yet"});b.disabled=!have.has(x);return b}))}
  marks()}
function marks(){if(!run||$.run.hidden)return;const F=spec(map).f;for(const b of $.hrs.children){const x=+b.dataset.f;b.className=b.disabled?"un":F.every(g=>(store.get(gk(x,g))||{}).n)?"ld":"nl";b.setAttribute("aria-current",String(x===f))}}
// ---- the lists: models, maps, layers, places
// Switch between North America and Europe. Pictures of one never mix with the other: the run is opened again for the new area.
function setArea(a,place){tool("");area=a;spot=views()[place]?place:Object.keys(views())[0];home=views()[spot];lim=!a&&goesFar(id)&&far?LIM_NH:LIM[a];mid0=null;storm=null;pin=null;$.pt.hidden=true;run=null;V=null;tag=null;preload.k=null;hide();if(w)view(home);if(a&&!G[a])borders(a)}
function toArea(a,n){if(a===area){if(!views()[n])return;if(VIEWS_WD[n]&&edges()!==LIM_WD)return goWorld(n);spot=n;home=views()[n];return view(home)}stop();const was=run&&R0()+f*36e5;setArea(a,n);if(!mine()){id=(ONLY[id]?["gfs"]:["gfs","ifs"]).find(k=>mine(k))||id;storm=null;opened={}}open(was)}
function offSpot(){if(!spot||storm)return;spot="";$.area.value=""}
function setModel(k){if(k===id)return;if(X&&!(X.model&&X.model(k)))tool("");picked=true;stop();const was=run&&R0()+f*36e5,kin=fam(k)===fam(id);if(ONLY[k]&&(area!==ONLY[k][0]||ONLY[k][2]&&spot==="Europe"))setArea(ONLY[k][0],ONLY[k][2]);else if(goesFar(k)&&area){const p=spot;id=k;setArea("",p)}else if(goesFar(id)&&!area&&(spot in VIEWS_AK&&inArea("ak",k)||spot in VIEWS_EU&&inArea("eu",k)))setArea(spot in VIEWS_AK?"ak":"eu",spot);else if(area&&!inArea(area,k))setArea("");id=k;if(!goesFar(k)&&!area&&!(spot in views())&&spot){spot="US";home=VIEWS.US;if(w)view(home)}tag=null;storm=null;if(!kin)opened={};open(was)}
$.area.onchange=()=>{const[a,n]=$.area.value.split("|");if(a==="pole"){spot="";return tool("pole")}if(toolOn==="pole")tool("");if(a!=="tc")return toArea(a,n);storm=n;mid0=null;pin=null;$.pt.hidden=true;ui();refresh()};
let listed="",opened={};          // opened: the map groups someone opened or closed; the rest follow the map on screen
function maps(){const F=familyMaps(),L=everyday(F),easy=isSimple(),find=$.mapq.value.trim().toLowerCase(),k=[id,tag,storm,map,find,JSON.stringify(opened),L.map(p=>p.id+(p.mid||""))].join();if(k===listed)return;listed=k;
  const hit=L.filter(p=>!find||(p.label+" "+p.group).toLowerCase().includes(find)),b=p=>btn(p.label,()=>choose(p),{"data-m":p.id,"aria-pressed":String(p.id===map)}),ord=bySection(hit),at0=$.maps.scrollTop;
  $.maps.replaceChildren(...ord.map(([s,l])=>{const op=find?true:opened[s]??(l.some(p=>p.id===map)||/(Precipitation|Temperature)$/.test(s));const parts=easy?[["",l]]:inOrder(s,l);return el("div",{class:"im-grp"},el("button",{type:"button",class:"im-gh","aria-expanded":String(op),"data-g":s,"aria-label":`${short(s)}, ${l.length} maps`,on:{click(){opened[s]=!op;maps();$.maps.querySelector(`[data-g="${s}"]`)?.focus()}}},short(s),...(easy?[]:[el("span",{class:"im-n",text:String(l.length)})]),ico(DOWN,16)),...(op?parts.flatMap(([h,x])=>[...(h&&parts.length>1?[el("p",{class:"im-sh",text:h})]:[]),...x.map(b)]):[]))}));$.maps.scrollTop=at0;if(!hit.length&&find)$.maps.append(el("p",{class:"im-more",text:"No map by that name on this model."}));
  $.mapsel.replaceChildren(...bySection(L).map(([s,l])=>el("optgroup",{label:short(s)},...(easy?l:inOrder(s,l).flatMap(x=>x[1])).map(p=>{const o=el("option",{value:p.id,text:p.label});o.selected=p.id===map;return o}))));
  $.root.classList.toggle("im-expert",!easy);
  // phones: the maps people open most, one tap each; everything else is in the menu under them
  $.chips.replaceChildren(...(easy?[["ptype","Rain or snow"],["t2m","Temperature"],["qpf_tot","Total rain"],["snow_tot","Snowfall"],["refc","Future radar"],["gust","Wind gusts"],["z500","Pattern"]]:[["ptype","Precip type"],["t2m","Temperature"],["qpf_tot","Total precip"],["snow_tot","Snowfall"],["refc","Radar"],["gust","Gusts"],["z500","500 mb"]]).filter(([i])=>L.some(p=>p.id===i)).map(([i,t])=>btn(t,()=>choose(L.find(p=>p.id===i)),{"aria-pressed":String(i===map)})));const n=F.length;$.more.hidden=!easy||n<=L.length;$.more.replaceChildren("Simple view shows the most-used maps. ",btn(`Show all ${n} maps (Expert view)`,()=>{stop();setMode("expert")},{class:"im-link"}))}
const short=s=>s.replace(/^Surface › /,""),bySection=L=>{const by=new Map();for(const p of[...L].sort((a,b)=>(b.id==="ptype")-(a.id==="ptype"))){const s=sectionOf(p.group)[0];by.set(s,[...(by.get(s)||[]),p])}return[...by].sort((a,b)=>{const i=x=>{const j=SECTIONS.findIndex(y=>y[0]===x[0]);return j<0?99:j};return i(a)-i(b)})};
$.mapq.oninput=maps;$.mapsel.onchange=()=>choose(everyday(familyMaps()).find(p=>p.id===$.mapsel.value));
function regions(){const m=entry(),st=m&&run?(m.regions||[]).filter(r=>/^tc/.test(r.id)&&run.hours.some(x=>Object.keys(run.at[x]).some(k=>k.endsWith("@"+r.id)))):[],o=(v,t,on)=>{const x=el("option",{value:v,text:t});x.selected=on;return x};$.areaT.textContent=st.length?"Storm":"Region";
  if(st.length)return $.area.replaceChildren(...st.map(r=>o("tc|"+r.id,r.label,r.id===storm)));
  const mine=o("","Your view",!spot),grp=(a,V,t)=>el("optgroup",{label:t},...Object.keys(V).map(n=>o(a+"|"+n,n,a===area&&n===spot)));mine.hidden=true;
  if(goesFar(id)&&!area)return $.area.replaceChildren(mine,grp("",VIEWS,"US"),...(Object.keys(VIEWS_ST).length?[grp("",VIEWS_ST,"States")]:[]),grp("",VIEWS_CA,"Canada"),...(run&&run.nh?[grp(areaIds("ak").includes(id)?"ak":"",VIEWS_AK,"Alaska and Hawaii"),(()=>{const g=grp("",id==="cwxai"&&edges()!==LIM_WD?VIEWS_NH:{...VIEWS_NH,...VIEWS_WD},"World");g.prepend(o("pole|","Northern Hemisphere, from above",toolOn==="pole"));return g})(),grp(areaIds("eu").includes(id)?"eu":"",VIEWS_EU,"Europe")]:[]));
  $.area.replaceChildren(mine,grp("",VIEWS,"US"),...(Object.keys(VIEWS_ST).length?[grp("",VIEWS_ST,"States")]:[]),grp("",VIEWS_CA,"Canada"),...(areaIds("ak").length?[grp("ak",VIEWS_AK,"Alaska and Hawaii")]:[]),...(areaIds("eu").length?[grp("eu",VIEWS_EU,"Europe")]:[]))}
function ui(){modelMenu();starred();maps();regions();runPanel();for(const i of $.lays.querySelectorAll("input")){const l=i.dataset.l;i.checked=on.has(l);i.parentElement.hidden=isSimple()&&!PLAIN.includes(l)||!canLayer(l);if(l==="hgt")i.nextSibling.textContent=isSimple()?"Upper-air height lines":HGT[spec().h][0]}$.map.classList.toggle("dk",on.has("dark"));
  const newest=tags()[0];$.runs.replaceChildren(...tags().filter(t=>!none.has(area+id+t)).map(t=>{const o=el("option",{value:t,text:runName(t).replace(/ \w+,/,""),title:t===newest?"Newest run":""});o.selected=t===tag;return o}));$.runs.disabled=!run;hash()}
const hash=()=>{if(emb){if(active)emb(id,map,V&&V.map===map&&V.id===id?V.f:null,tag);return}if(active)history.replaceState(null,"",`#interactive/${id}/${map}${area?"/"+area:""}`)};
function setMap(m){map=m;on=new Set([...spec(m).on,...["county","dark"].filter(l=>on.has(l))])}
function pick(m){asked0=m;if(SHEET.test(m)&&(toolOn!=="mem"||!X||!X.pick(m))){setMap(m);ui();return tool("mem")}if(X&&X.pick&&!X.pick(m))tool("");setMap(m);ui();refresh();if(pin&&!$.pt.hidden&&(!isSimple()||CD&&CD.own))chartData()}
for(const l in LAYERS){const i=el("input",{type:"checkbox","data-l":l});i.onchange=()=>{i.checked?on.add(l):on.delete(l);ui();refresh()};$.lays.append(el("label",{class:"im-lay"},i,LAYERS[l]))}
$.op.oninput=()=>{op=$.op.value/100;draw()};
$.runs.onchange=()=>{stop();const was=run&&R0()+f*36e5;tag=$.runs.value;open(was,true)};
$.q.oninput=()=>{const s=$.q.value.trim().toLowerCase();$.hits.textContent="";if(s.length<2)return;for(const p of towns().filter(p=>p[1]!=="AK"&&p[1]!=="HI"&&(p[0]+", "+p[1]).toLowerCase().startsWith(s)).slice(0,5))$.hits.append(btn(p[0]+", "+p[1],()=>{pop("");$.hits.textContent="";$.q.value="";offSpot();view([p[3]/100,p[2]/100,8]);setPin(p[3]/100,p[2]/100,p[0]+", "+p[1])}))};
$.q.onkeydown=e=>{if(e.key==="Enter")$.hits.firstChild?.click()};
new ResizeObserver(()=>{if(!active)return;size();keyBar();chart()}).observe($.root);new ResizeObserver(()=>{if(active)size()}).observe($.map);
// the panels' own room changes when a menu folds or the phone turns: keep labels out from under them
new ResizeObserver(()=>{if(active)draw()}).observe($.side);

// ---------------------------------------------------------------- open a model run, and follow new ones as they come in
const none=new Set();             // runs drawn before this map existed
let opening=0,seen="",picked=false,asked0="ptype";
const CREDIT={cwxhr:"CommunicateWeather, from NOAA, ECMWF, DWD and Canadian data",cwxai:"CommunicateWeather, from NOAA, ECMWF, DWD and Canadian data",cwxaiens:"CommunicateWeather, from NOAA and ECMWF data",cwxnet:"Test: ArchesWeather networks run by CommunicateWeather, from ECMWF data (CC BY 4.0), modified",ifs:"ECMWF open data (CC BY 4.0)",aifs:"ECMWF open data (CC BY 4.0)",eps:"ECMWF open data (CC BY 4.0)",aifsens:"ECMWF open data (CC BY 4.0)",ukmo:"Met Office open data (CC BY-SA 4.0)",icon:"DWD open data",iconeu:"DWD open data (CC BY 4.0)",icond2:"DWD open data (CC BY 4.0)",ukv:"Met Office open data (CC BY-SA 4.0)",arome:"Météo-France (Licence Ouverte 2.0)",gdps:"Environment and Climate Change Canada",rgem:"Environment and Climate Change Canada",geps:"Environment and Climate Change Canada",reps:"Environment and Climate Change Canada"};
const young=r=>{const all=(entry()||{}).all||[];return r.hours[r.hours.length-1]<Math.min(24,(all[all.length-1]||24)/2)};       // a run with less than a day in waits its turn
async function open(when,asked){const n=++opening,mid=area+id;++want;listed="";msg("Loading the "+nameOf(id));let r=null;
  if(asked)r=await openRun(tag);
  else{let few=null;const wt=deep&&!area&&(VIEWS_WD[spot]||ia(S.y)<5)?await worldTag(id):null;if(n!==opening)return;for(const t of wt?[wt,...tags().filter(t=>t<wt)]:tags()){const x=await openRun(t);if(n!==opening)return;if(!x){none.add(mid+t);continue}if(!young(x)){r=x;break}few=few||x}r=r||few}
  if(n!==opening)return;
  if(!r){if(asked)none.add(mid+tag);run=null;V=null;ui();draw();$.h.textContent=nameOf(id);$.sub.textContent="";$.prog.textContent="";$.pt.hidden=true;msg(copies().length?(area?"These maps come in after the US ones. Try again later.":"This run isn't saved for this map. Pick another run, or another model."):"This model's maps aren't available right now. Pick another model.");return}
  if(deep&&r.nh&&!r.nh.all&&!r.nh.s){r.nh.s=await worldOf(r.tag,id)||undefined;if(n!==opening)return}
  run=r;tag=r.tag;seen=stamp();const st=[...new Set(r.hours.flatMap(x=>Object.keys(r.at[x]).map(k=>k.split("@")[1]).filter(Boolean)))];storm=st.includes(askStorm)?askStorm:st.includes(storm)?storm:st[0]||null;askStorm=null;if(storm&&!G.world&&!G.asking)world();if(r.nh){farLand();if(!area&&!storm&&(VIEWS_NH[spot]||VIEWS_WD[spot]||VIEWS_AK[spot]||VIEWS_EU[spot])&&(!far||lim!==edges())){lim=edges();far=true;if(w)view(home)}}if(storm){pin=null;$.pt.hidden=true}
  $.src.textContent=CREDIT[fam(id)]||"NOAA "+nameOf(id).replace(/^NOAA /,"");$.src.href=srcUrl(id);
  if(when!=null)f=Math.max(0,Math.round((when-R0())/36e5));if(SHEET.test(asked0)&&canShow(asked0)&&!X){setMap(asked0);setTimeout(()=>toolOn!=="mem"&&map===asked0&&tool("mem"),0)}else if(!canShow(map)||asked0!==map){const L=mapList().map(p=>p.id);setMap([asked0,"ptype","t2m","tcwind","wave_h","snow_tot"].find(x=>L.includes(x))||L[0]||map)}
  if(storm)tool("");if(X&&X.run)X.run();ui();refresh().then(()=>{if(n===opening){family();south()}const g=V&&V.g[spec(V.map).f[0]];if(g&&n===opening)$.res.textContent=`. Colors and lines are drawn from the model's own numbers, about ${id==="cwxnet"?100:Math.max(2,Math.round(g.dy*69))} miles apart, so a mountain or shoreline town can differ from the spot shown. `+(id==="cwxai"&&(entry()||{}).stage==="trial"&&(entry()||{}).tag===tag?"These are the early maps of this run. They are updated once, when the Euro AI is in, about 7 hours after the run time. ":"")+(run.nh&&id==="cwxai"?"Our model learned from US weather, so past the US and southern Canada this is a plain mix of the same models on the GFS's storms. ":"")});if(pin&&!$.pt.hidden)chartData()}
// Each state's view: the box around its towns, with some room
let waitFor="";function stateViews(){const B={};for(const[,st,la,lo]of places){const b=B[st]=B[st]||[lo,lo,la,la];b[0]=Math.min(b[0],lo);b[1]=Math.max(b[1],lo);b[2]=Math.min(b[2],la);b[3]=Math.max(b[3],la)}
  for(const[st,x]of Object.entries(M.ap||{}).sort((a,b)=>a[1].name<b[1].name?-1:1)){const b=B[st];if(!b||st==="AK"||st==="HI"||st==="DC")continue;const[a,c,d,e]=b.map(v=>v/100),px=(c-a)*.08+.25,py=(e-d)*.08+.2;VIEWS_ST[x.name]=fitBox([a-px,c+px,d-py,e+py])}
  if(waitFor&&VIEWS_ST[waitFor]){const n=waitFor;waitFor="";if(!area&&!storm&&spot==="US"){spot=n;home=VIEWS_ST[n];if(w)view(home)}}if(active)regions()}
const placeOf=p=>{if(!p)return p;if(AREA_AS[p])return AREA_AS[p];if(p==="s_ak"||p==="s_hi")return p==="s_ak"?"Alaska":"Hawaii";if(AREAS[p])return AREAS[p][0];if(/^s_/.test(p)){const n=((M.ap||{})[p.slice(2).toUpperCase()]||{}).name||"";if(!VIEWS_ST[n])waitFor=n;return n}return p};
// ---- pin, link and picture
const pinKey=()=>id+"/conus/"+map,canPin=()=>!area&&!storm&&!!(P(map)||{regions:{}}).regions?.conus;
function starred(){const o=favs().some(x=>x.k===pinKey());$.star.hidden=!canPin();$.star.setAttribute("aria-pressed",String(o))}
function pinMap(){const F=favs(),i=F.findIndex(x=>x.k===pinKey());if(i>=0)F.splice(i,1);else F.unshift({k:pinKey(),m:id,r:"conus",p:map});saveFavs(F.slice(0,12));starred();say(i>=0?"Removed from your Home page":"Added to Your maps on the Home page")}
const linkTo=()=>`${location.origin}${emb?"/models.html":location.pathname}#interactive/${id}/${map}/${area||"us"}/f${f}/${tag}${X&&X.link?"/"+toolOn+"-"+X.link():""}`;
async function copyLink(){pop("");const u=linkTo();if(matchMedia("(pointer:coarse)").matches&&navigator.share)try{await navigator.share({title:title1(map)+", "+nameOf(id),url:u});return}catch(e){if(e&&e.name==="AbortError")return}
  try{await navigator.clipboard.writeText(u);say("Link copied. It opens this exact map.")}catch(e){prompt("Copy this link:",u)}}
// The map as a picture: the drawing itself with its title, colors and our name, without the panels
async function drawing(){if(!V||!$.key.firstChild)throw Error("no map");const c=document.createElement("canvas"),W=$.base.width,H=$.base.height,q=Math.max(1,W/1100),A=Math.round(64*q),B=Math.round(56*q),x=c.getContext("2d");c.width=W;c.height=A+H+B;
  const s=$.key.firstChild.cloneNode(true),kw=+s.getAttribute("width");s.setAttribute("xmlns","http://www.w3.org/2000/svg");s.setAttribute("viewBox",`0 0 ${kw} 36`);s.insertAdjacentHTML("afterbegin","<style>text{font:600 12.5px Arial,sans-serif;fill:#10233a}</style>");const im=new Image();im.src="data:image/svg+xml,"+encodeURIComponent(s.outerHTML);await im.decode();
  x.fillStyle="#fff";x.fillRect(0,0,W,c.height);gliding=false;base();paint();if(X&&X.paint)X.paint();const sh=X&&X.sheet&&X.sheet();if(sh){const z=Math.min(W/sh.width,H/sh.height);x.drawImage(sh,(W-sh.width*z)/2,A,sh.width*z,sh.height*z)}else{for(const k of["base","gl","pic","wind"])x.drawImage($[k],0,A);bare=true;over();bare=false;x.drawImage($.over,0,A)}if(X&&X.V2){x.fillStyle="#10233a";x.fillRect(X.cut()*dpr-2,A,4,H)}
  x.fillStyle="#10233a";x.textBaseline="middle";x.font=`700 ${26*q}px "Barlow Condensed",Arial,sans-serif`;x.fillText(X&&X.name?X.name():title1(V.map),18*q,24*q);x.font=`${15*q}px Barlow,Arial,sans-serif`;x.fillText(`${X&&X.about?X.about():`${nameOf(V.id)}, ${zRun(V.tag)} run`}, valid ${mapDay(V.map,run.run,V.f)||loc(vt(V.f))} (hour ${V.f})`,18*q,48*q);
  x.textAlign="right";x.font=`700 ${20*q}px "Barlow Condensed",Arial,sans-serif`;x.fillText("communicatewx.com",W-18*q,32*q);const z=Math.min((W-36*q)/kw,(B-12*q)/36);x.drawImage(im,18*q,A+H+9*q,kw*z,36*z);draw();
  return new Promise((ok,no)=>c.toBlob(b=>b?ok(b):no(Error("picture")),"image/png"))}
// The map alone as a small picture, once it is drawn: the home page's Models button, and the tall forecast card (forecast.js)
async function shot(){for(let i=0;i<100&&!(V&&V.id===id&&V.map===map&&V.tag===tag&&V.f===f&&places);i++)await new Promise(r=>setTimeout(r,200));if(!V||V.map!==map)return null;
  const c=document.createElement("canvas"),x=c.getContext("2d");c.width=$.base.width;c.height=$.base.height;gliding=false;base();paint();for(const k of["base","gl"])x.drawImage($[k],0,0);bare=true;over();bare=false;x.drawImage($.over,0,0);draw();return c.toDataURL("image/jpeg",.85)}
async function picture(){pop("");stop();try{const b=await drawing(),n=`communicatewx-${id}-${map}-${tag}-f${f}.png`,file=new File([b],n,{type:"image/png"});
  if(matchMedia("(pointer:coarse)").matches&&navigator.canShare&&navigator.canShare({files:[file]}))try{await navigator.share({files:[file]});return}catch(e){if(e&&e.name==="AbortError")return}
  const a=el("a",{href:URL.createObjectURL(b),download:n});a.click();setTimeout(()=>URL.revokeObjectURL(a.href),6e4);say("Picture saved")}catch(e){console.error(e);say("The picture could not be made")}}
$.cpb.hidden=!(navigator.clipboard&&window.ClipboardItem);$.cpb.onclick=async()=>{pop("");try{await navigator.clipboard.write([new ClipboardItem({"image/png":drawing()})]);say("Picture copied. Paste it anywhere.")}catch(e){say("Your browser did not allow copying. Use Save a picture.")}};
// ---- the extra tools
let T=null,asked=0,toolOn="";
async function tool(k,o){const n=++asked;if(k==="loop"&&!V)return;if(!k&&!X)return;if(k&&storm&&k!=="loop"){say("Not for the hurricane model.");return}
  try{if(k&&!T){if(!window.imPlus)await script("implus.js");T=window.imPlus(K)}}catch(e){say("That tool did not load. Try again.");return}if(n!==asked&&k)return;
  if(k==="loop"){stop();if(X&&!X.pole&&X.sheet&&X.sheet()){say("Pick one member first to save a loop.");return}return T.loop()}
  if(X){const x=X;X=null;toolOn="";if(x.off)x.off()}$.mode.replaceChildren();$.mode.hidden=true;$.root.classList.remove("im-x","im-plain");$.key.dataset.m="";
  if(k!=="mem"&&SHEET.test(map))setMap(canShow("snow_tot")?"snow_tot":mapList()[0].id);
  if(k){const x=await T[k](o);if(n!==asked){if(x&&x.off)x.off();return}if(x){X=x;toolOn=k;$.mode.hidden=false;$.root.classList.add("im-x");$.root.classList.toggle("im-plain",k==="low")}}
  hide();if(run){ui();await refresh()}}
const K={famOf,extremes,goesFar,farOn(){far=true},decode,geo,setMap:m=>setMap(m),$,el,btn,sel,spec,P:m=>P(m),px,ll,at,val,need,openRun,tags,entry,nameOf,runName,title1,loc,say,refresh,tool,go,stop,setModel,mapDay:(...a)=>mapDay(...a),fitBox,view,draw,keyOf,isDiff,isSnow,inUnits,show,mk,make,base,paint,over,windOn,hoursOf,has,script,young,pick,canShow,mgroups:()=>MGROUPS,mgroup:x=>mgroup(x),mrank:x=>mrank(x),models:()=>area?areaIds(area).map(k=>inArea(area,k)):M.models||[],S,mx,my,clampS,get on(){return on},
  get id(){return id},get tag(){return tag},get run(){return run},get map(){return map},get f(){return f},set f(v){f=v},get V(){return V},set V(v){V=v},get X(){return X},get w(){return w},get h(){return h},get dpr(){return dpr},get PAD(){return PAD},get area(){return area},get active(){return active},get met(){return met},get oc(){return oc},
  size(a,b,c){w=a;h=b;dpr=c;for(const q of $.map.querySelectorAll("canvas")){q.width=Math.round(a*c);q.height=Math.round(b*c)}},hold(v){hold=v},bare(v){bare=v},resize(){size();draw(2)}};
const stamp=()=>copies().slice(0,4).map(c=>c.tag+c.v).join();
setInterval(async()=>{if(active&&!document.hidden&&area)allMore();if(!active||document.hidden||stamp()===seen)return;seen=stamp();const latest=tags().filter(t=>!run||t>tag),mid=area+id,me=opening;       // app.js keeps the model list fresh; this notices
  for(const t of latest){none.delete(mid+t);const x=await openRun(t);if(mid!==area+id||me!==opening)return;if(x&&(!run||!young(x))&&!timer){const was=run?R0()+f*36e5:Date.now();open(was);return}}
  if(!run)return;const x=await openRun(tag);if(mid!==area+id||me!==opening||!x||x.tag!==tag)return;if(x.hours.length>run.hours.length){if(x.nh&&run.nh&&!x.nh.all)x.nh.s=run.nh.s;run=x;ui();labels();preload()}},5000);
setInterval(()=>{if(active&&!document.hidden&&!timer)south()},60500);
setInterval(async()=>{const r=run,me=opening;if(!active||document.hidden||!r||area||id!=="cwxai"||r.id!==id||timer)return;const n=await farRun(r.tag,id);if(me!==opening||r!==run||!n||r.nh&&r.nh.v===n.v)return;if(r.nh)n.s=r.nh.s;r.nh=n;farLand();ui();refresh()},61000);
setInterval(async()=>{const r=run,me=opening;if(!active||document.hidden||!r||area||!SIDE[r.id])return;if(await sideRuns(r)&&me===opening&&r===run){ui();labels()}},63000);
const j=n=>fetch("mapgeo/"+n+".json?v="+ver).then(r=>{if(!r.ok)throw Error(n);return r.json()});
async function world(){G.asking=1;try{const b=await j("world");G.wb=path(b.borders);G.world=path(b.land);draw()}catch(e){console.error("borders",e);G.asking=0}}
async function farLand(){for(const a of["ak","eu"])if(!G[a])borders(a);if(G.hemi||G.askH)return;G.askH=1;try{const b=await j("hemi");G.hemi={land:path(b.land),lakes:path(b.lakes),borders:path(b.borders),towns:b.towns};G.allT=null;draw()}catch(e){console.error("borders",e);G.askH=0}}
async function borders(a){if(G["ask"+a])return;G["ask"+a]=1;try{const b=await j(a==="ak"?"alaska":"europe"),land=path(b.land),lakes=path(b.lakes);G[a]={land,lakes,ponds:lakes,coast:land,states:path(b.borders),towns:b.towns};draw()}catch(e){console.error("borders",e)}G["ask"+a]=0}
(async()=>{
  try{const b=await j("base");for(const k of["land","lakes","states","coast"])G[k]=path(b[k]);G.land.addPath(path(b.us));draw()}catch(e){console.error("borders",e)}
  (async()=>{for(const s of[0,3,10,30]){await new Promise(r=>setTimeout(r,s*1e3));try{places=await loadPlaces();break}catch(e){console.warn("towns",e)}}if(places.length){stateViews();draw()}})();      // the towns, tried again if they don't load
  try{const m=await j("more");G.counties=path(m.counties);G.ponds=path(m.ponds);draw()}catch(e){}})();
const page={shot,model:()=>picked?id:null,area:()=>area,on:()=>id,lists:()=>{if(active)ui()},start(o={}){active=true;lone=!!o.only;if(o.fresh)V=null;picked=false;$.root.hidden=false;
    // a link to a model or area that only this map has: its list comes first
    const own=ONLY[o.model],far=own?own[0]:o.area;if(far&&!o.ready&&!(far==="eu"&&EU.has(o.model))){msg("Loading the map");allMore(1).then(()=>{if(active)page.start({...o,area:far,ready:1})});return}
    allMore().then(()=>{if(active){modelMenu();regions()}});
    if(o.model&&(own?inArea(own[0],o.model):(M.models||[]).some(m=>m.id===o.model))&&o.model!==id){id=o.model;tag=null;run=null;storm=null}
    const a=o.area&&inArea(o.area,id)?o.area:"";if(a!==area||o.place)setArea(a,o.place?placeOf(o.place):own&&own[2]);if(o.box){spot="";home=fitBox(o.box);if(w&&!storm)view(home)}if(o.storm){askStorm=o.storm;run=null;V=null}
    let m=OLD[o.map]||o.map;if(m)if(/^snow_mem/.test(m)){if(!o.tool)o.tool="mem"+(m.length>8?"-"+m.slice(9):"");m="snow_tot"}if(m)m=m==="d_msl"?"mslp":m.replace(/^d_/,"");if(m){asked0=m;if(run?canShow(m):SP[m]||(entry()||{params:[]}).params.some(p=>p.id===m)){if(m!==map)setMap(m)}}
    if(o.tool)setTimeout(()=>{const[k,...z]=o.tool.split("-");if(["cmp","chg","low","real","mem","pole"].includes(k))tool(k,z.join("-"))},900);
    ui();size();if(o.run&&tags().includes(o.run)){tag=o.run;open(o.when,true)}else if(!run)open(o.when);else{if(o.when!=null)f=Math.max(0,Math.round((o.when-R0())/36e5));keyBar();refresh()}},
  stop(){active=false;stop();pop("");models(false);sched(false);cancelAnimationFrame(wt);hide();$.root.hidden=true;preload.k=null}};return page
}
})();
