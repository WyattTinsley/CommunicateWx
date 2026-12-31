// The CW One tab's map: the website's own map (site/imap.js) in a frame of its own, so its styles and names stay apart from the app's. This file gives it
// what it takes from the website's app.js. prepare.py adds a few pieces of the website's code above it. ios/model.js (parent.cwxOne) says who has Plus and which colors to use.
const A=parent.cwxOne,HOST="https://maps.communicatewx.com",MAPSRV="/_maps",M={models:[],keys:{}};
const UNITS=()=>A.metric()?"metric":"us",isSimple=()=>{try{return localStorage.getItem("cwxapp1.onemode")==="simple"}catch(e){return false}},setMode=m=>{try{localStorage.setItem("cwxapp1.onemode",m)}catch(e){}location.reload()};
const hasIn=()=>false,MGROUPS=[],mgroup=()=>"",mrank=()=>0,favs=()=>[],saveFavs=()=>{},euroNote=()=>"";
const CA=new Set(["AB","BC","MB","NB","NL","NS","NT","NU","ON","PE","QC","SK","YT"]);let PLACES=null;const loadPlaces=()=>PLACES||(PLACES=fetch("places.json").then(r=>r.json()).then(L=>L.filter(p=>!CA.has(p[1]))));
{const r=document.documentElement,c=parent.getComputedStyle(parent.document.getElementById("app"));r.dataset.dark=A.dark()?1:0;for(const[a,b]of Object.entries({bg:"bg",pn:"card",ink:"ink",mute:"mute",ln:"line",blue:"blue"}))r.style.setProperty("--"+a,c.getPropertyValue("--"+b))}      // the app's own colors
// The map server is reached through the app. Alaska's and Europe's lists belong to other models, so they aren't asked for.
{const get=window.fetch.bind(window);window.fetch=async(u,o)=>{u=String(u);if(/\/(ak|eun)\/live\//.test(u))return new Response("",{status:404});const r=await get(u.startsWith(HOST)?MAPSRV+u.slice(HOST.length):u,o),id=A.locked&&(/\/h\/(\w+)\/\d+\/index\.json/.exec(u)||[])[1];
  if(!id||!r.ok||A.locked[id]==null)return r;const x=await r.json();x.locked=A.locked[id];return new Response(JSON.stringify(x))}}     // the test copy's pretend lock
window.PLUS={token:()=>A.has()?"yes":"",url:k=>A.has()?A.url(k).then(u=>u.replace(HOST,"").replace(/^\/_maps/,"")).then(u=>HOST+u):Promise.reject(Object.assign(Error("plus"),{plus:true,why:"plus"}))};
async function lists(){const L=await Promise.all(["aimodel","aimodel-hr"].map(k=>fetch(`${HOST}/${A.src(k)}/live.json?t=${Date.now()}`,{cache:"no-store"}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).then(j=>j.models)));return L.flat()}
// links: Plus opens the app's own screen, everything else the website
document.addEventListener("click",e=>{const a=e.target.closest("a[href]");if(!a||a.hasAttribute("download"))return;e.preventDefault();const u=a.getAttribute("href");/^plus\.html/.test(u)?A.plus(/account/.test(u)):A.open(new URL(u,"https://communicatewx.com/").href)},true);
