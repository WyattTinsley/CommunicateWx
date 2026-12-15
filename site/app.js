const NAV=[["home","index.html","Home"],["models","models.html","Models"],["mjo","mjo.html","MJO"],["enso","enso.html","ENSO"],["tele","teleconnections.html","Teleconnections"]];
const h=(t,a={},k=[])=>{const e=document.createElement(t);for(const n in a){if(n==="class")e.className=a[n];else if(n==="text")e.textContent=a[n];else if(n.startsWith("on"))e[n]=a[n];else if(a[n]!==false)e.setAttribute(n,a[n]===true?"":a[n])}[].concat(k).forEach(c=>c!=null&&e.append(c));return e};
const D=document.body.dataset,app=document.getElementById("app");
try{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}catch(e){}
let M,T="";
const src=f=>f+"?t="+encodeURIComponent(T);
const fmt=v=>(v>0?"+":"")+v.toFixed(2);

function shell(){
  const mark=h("span");mark.innerHTML='<svg viewBox="0 0 32 32" width="28" height="28" fill="none" stroke="#f2a900" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="M3 22c6-12 20-12 26 0"/><path d="M8 24c4-7 12-7 16 0"/><path d="M13 26c2-3 4-3 6 0"/></svg>';
  const tb=h("button",{text:"Light / dark","aria-label":"Switch light or dark theme",onclick(){const d=document.documentElement.dataset,dark=d.theme?d.theme==="dark":matchMedia("(prefers-color-scheme:dark)").matches;d.theme=dark?"light":"dark";try{localStorage.setItem("theme",d.theme)}catch(e){}}});
  document.body.prepend(h("header",{class:"top"},[h("a",{class:"brand",href:"index.html"},[mark,"WyattsWeatherModels"]),h("nav",{},NAV.map(([k,u,t])=>h("a",{href:u,text:t,"aria-current":k===D.page?"page":false}))),tb]),h("div",{class:"tick",id:"tick"}));
}
function ticker(){
  const t=document.getElementById("tick");if(!M){t.textContent="Waiting for first data build";return}
  const L=M.latest||{};
  [["ao","AO"],["nao","NAO"],["pna","PNA"],["aao","AAO"]].forEach(([k,n])=>{if(L[k])t.append(h("span",{title:"Latest GFS analysis, "+L[k].d},[n+" ",h("b",{class:L[k].v>=0?"p":"n",text:fmt(L[k].v)})]))});
  if(L.oni)t.append(h("span",{title:"Oceanic Niño Index, "+L.oni.s},["ONI ",h("b",{class:L.oni.v>=0?"p":"n",text:fmt(L.oni.v)})]));
  t.append(h("span",{class:"u",text:"Data built "+M.generated}));
}
function card(p){
  const img=h("img",{src:src(p.frames[0].img),alt:p.title,loading:"lazy"});
  const c=h("article",{class:"card"},[h("h3",{text:p.title}),img]);
  if(p.frames.length>1){const lab=h("span",{text:p.frames[0].label}),r=h("input",{type:"range",min:0,max:p.frames.length-1,value:0,"aria-label":"Forecast hour",oninput(){const f=p.frames[r.value];img.src=src(f.img);lab.textContent=f.label}});c.append(h("div",{class:"ctl"},[r,lab]))}
  c.append(h("div",{class:"meta"},[h("span",{text:"Updated "+p.updated}),p.source?h("a",{href:p.source,target:"_blank",rel:"noopener",text:"Source"}):null]));return c;
}
function groupPage(){
  const ps=M.panels.filter(p=>p.group===D.group);
  app.append(h("h1",{text:D.title}));app.append(h("p",{class:"lede",text:D.blurb||""}));
  app.append(ps.length?h("div",{class:"grid"},ps.map(card)):h("p",{class:"note",text:"Nothing here yet. If this section should have maps, check the build log in the Actions tab."}));
}
function models(){
  const MS=M.models||[];
  const soon=["GEFS","ECMWF","AIFS","CMC","ICON","HRRR","NAM"];
  if(!MS.length){app.append(h("h1",{text:"Models"}),h("p",{class:"note",text:"No model maps in the latest build. Check the Actions tab for the model maps step."}));return}
  const hp=decodeURIComponent(location.hash.slice(1)).split("/");
  const S={m:MS.find(x=>x.id===hp[0])||MS[0],r:hp[1],p:hp[2],f:0,pop:false,speed:1,open:{},q:"",playing:false,gen:0};
  const cur=()=>S.m.params.find(p=>p.id===S.p);
  const regOK=(r,p)=>!!p.regions[r];
  if(!S.m.regions.some(r=>r.id===S.r))S.r=S.m.regions.some(r=>r.id==="conus")?"conus":S.m.regions[0].id;
  if(!cur()||!regOK(S.r,cur()))S.p=(S.m.params.find(p=>p.id==="t2m"&&regOK(S.r,p))||S.m.params.find(p=>regOK(S.r,p))||S.m.params[0]).id;
  const pad=n=>String(n).padStart(3,"0"),url=f=>src(`data/models/${S.m.id}/${S.r}/${S.p}/${pad(f)}.webp`);
  const hrs=()=>cur().regions[S.r]||[];
  // ---- frame cache + canvas: every frame is decoded before it is shown, so stepping and playing never flicker
  const cache=new Map(),cv=h("canvas",{class:"mapcv"}),ctx=cv.getContext("2d");
  const status=h("span",{class:"ldg"});
  function fetchFrame(f){const key=url(f);if(cache.has(key))return cache.get(key);
    const im=new Image();im.decoding="async";const pr=new Promise(res=>{im.onload=()=>{(im.decode?im.decode():Promise.resolve()).catch(()=>{}).then(()=>res(im))};im.onerror=()=>res(null)});im.src=key;cache.set(key,pr);pr.then(v=>{if(v)cache.set(key+"#",v)});return pr}
  const ready=f=>cache.get(url(f)+"#");
  function show(f){const im=ready(f);if(!im)return false;if(cv.width!==im.naturalWidth){cv.width=im.naturalWidth;cv.height=im.naturalHeight}ctx.drawImage(im,0,0);return true}
  async function preload(){const g=++S.gen,H=hrs(),i0=Math.max(H.indexOf(S.f),0),order=[...H.slice(i0),...H.slice(0,i0)];let n=0;
    const q=order.slice();const worker=async()=>{while(q.length&&g===S.gen){const f=q.shift();await fetchFrame(f);n++;if(g===S.gen)status.textContent=n<order.length?`Loading ${n}/${order.length}`:""}};
    await Promise.all([worker(),worker(),worker(),worker(),worker(),worker()])}
  const mtabs=h("div",{class:"tabs"}),left=h("aside",{class:"side prod"}),right=h("aside",{class:"side reg"}),bar=h("div",{class:"vbar"}),stage=h("div",{class:"stage vstage"}),cap=h("div",{class:"meta"});
  const slider=h("input",{type:"range",min:0,max:0,value:0,"aria-label":"Forecast hour",oninput(){stop();S.f=hrs()[+slider.value];render()}});
  const lab=h("span",{class:"hr"}),play=h("button",{class:"go",text:"Play"});
  const spd=h("select",{"aria-label":"Playback speed",onchange(){S.speed=+spd.value}},[[.5,"0.5×"],[1,"1×"],[2,"2×"],[4,"4×"]].map(([v,t])=>h("option",{value:v,text:t,selected:v===1})));
  let raf=0;
  function stop(){S.playing=false;cancelAnimationFrame(raf);play.textContent="Play"}
  const step=d=>{const H=hrs(),i=H.indexOf(S.f);S.f=H[(Math.max(i,0)+d+H.length)%H.length];render()};
  function loop(){ // advance only when the next frame is decoded; dwell on the last frame
    let last=0;const tick=async t=>{if(!S.playing)return;const H=hrs(),nx=H[(H.indexOf(S.f)+1)%H.length],dwell=H.indexOf(S.f)===H.length-1?900:0;
      if(t-last>=(450/S.speed)+dwell){const im=await fetchFrame(nx);if(!S.playing)return;if(im){last=t;S.f=nx;render()}}
      raf=requestAnimationFrame(tick)};raf=requestAnimationFrame(tick)}
  play.onclick=()=>{if(S.playing){stop();return}S.playing=true;play.textContent="Pause";loop()};
  bar.append(h("button",{text:"⏮","aria-label":"First hour",onclick(){stop();S.f=hrs()[0];render()}}),h("button",{text:"◀","aria-label":"Previous hour",onclick(){stop();step(-1)}}),play,h("button",{text:"▶","aria-label":"Next hour",onclick(){stop();step(1)}}),h("button",{text:"⏭","aria-label":"Last hour",onclick(){stop();const H=hrs();S.f=H[H.length-1];render()}}),slider,spd,lab,status);
  stage.append(cv,cap);
  function setView(){ // new product or region: restart the frame cache
    S.gen++;cache.clear();const H=hrs();if(!H.includes(S.f))S.f=H.reduce((a,b)=>Math.abs(b-S.f)<Math.abs(a-S.f)?b:a,H[0]);
    slider.max=H.length-1;render();preload();history.replaceState(null,"","#"+[S.m.id,S.r,S.p].join("/"));
  }
  async function render(){
    const p=cur(),H=hrs(),f=S.f;slider.max=H.length-1;slider.value=H.indexOf(f);
    lab.textContent=`Init: ${S.m.init}   Hour: ${f} / ${H[H.length-1]}`;
    const vt=new Date(Date.parse(S.m.run+"Z")+f*3600e3),rg=S.m.regions.find(r=>r.id===S.r);
    cap.replaceChildren(h("span",{text:`${S.m.name} ${S.m.res} · ${p.label} · ${rg.label}`}),h("span",{text:"Valid "+vt.toUTCString().slice(0,-7)+"Z"}),h("a",{href:"https://registry.opendata.aws/noaa-gfs-bdp-pds/",target:"_blank",rel:"noopener",text:"Data source"}));
    if(!show(f)){await fetchFrame(f);if(S.f===f)show(f)}
  }
  function side(){
    const filt=h("div",{class:"seg"},[["All",false],["Popular",true]].map(([t,v])=>h("button",{text:t,"aria-current":S.pop===v?"true":false,onclick(){S.pop=v;side()}})));
    const avail=S.m.params.filter(p=>regOK(S.r,p)),groups=[...new Set(avail.map(p=>p.group))];
    left.replaceChildren(h("h3",{text:"Product Selection"}),filt,...groups.map(g=>{
      const ps=avail.filter(p=>p.group===g&&(!S.pop||p.popular));if(!ps.length)return null;
      const op=S.open[g]!==undefined?S.open[g]:ps.some(p=>p.id===S.p);
      return h("div",{class:"grp"},[h("button",{class:"gh",text:(op?"▾ ":"▸ ")+g,onclick(){S.open[g]=!op;side()}}),...(op?ps.map(p=>h("button",{class:"pi",text:p.label+" ("+p.units+")","aria-current":p.id===S.p?"true":false,onclick(){stop();S.p=p.id;setView();side()}})):[])]);
    }));
    const q=h("input",{type:"search",placeholder:"Find a state or region",value:S.q,"aria-label":"Find a region",oninput(){S.q=q.value;regList()}});
    const box=h("div",{class:"rlist"});
    function regList(){
      const qq=S.q.trim().toLowerCase(),gs=[...new Set(S.m.regions.map(r=>r.group))];
      box.replaceChildren(...gs.map(g=>{const rs=S.m.regions.filter(r=>r.group===g&&(!qq||r.label.toLowerCase().includes(qq)));if(!rs.length)return null;
        return h("div",{},[h("h4",{text:g}),...rs.map(r=>h("button",{class:"pi",text:r.label,"aria-current":r.id===S.r?"true":false,onclick(){stop();S.r=r.id;if(!regOK(r.id,cur())){const a=S.m.params.find(p=>regOK(r.id,p)&&p.id==="t2m")||S.m.params.find(p=>regOK(r.id,p));S.p=a.id}setView();side()}}))])}));
    }
    right.replaceChildren(h("h3",{text:"Region Selection"}),q);regList();right.append(box);
  }
  mtabs.append(...MS.map(m=>h("button",{text:m.name,"aria-current":m.id===S.m.id?"true":false})),...soon.filter(n=>!MS.some(m=>m.name===n)).map(n=>h("button",{text:n,disabled:true,title:"Coming soon"})));
  app.append(h("h1",{text:"Models"}),mtabs,h("div",{class:"vwrap"},[left,h("div",{class:"vmid"},[bar,stage]),right]));
  document.onkeydown=e=>{if(e.target.tagName==="INPUT"||e.target.tagName==="SELECT")return;if(e.key==="ArrowRight"){stop();step(1)}if(e.key==="ArrowLeft"){stop();step(-1)}if(e.key===" "){e.preventDefault();play.click()}};
  side();setView();
}
function tabbed(items,sel,pick,big){return h("div",{class:"tabs"+(big?" big":"")},items.map(n=>h("button",{text:n,"aria-current":n===sel?"true":false,onclick(){pick(n)}})))}
function mjo(){
  const T=M.panels.filter(p=>p.group==="Tropics"),S=M.panels.filter(p=>p.group==="Stratosphere");
  const subs=[...new Set(T.map(p=>p.tab||"Other"))],hash=decodeURIComponent(location.hash.slice(1));
  let top=hash==="Stratosphere"?"Stratosphere":"MJO",sub=subs.includes(hash)?hash:subs[0];
  const box=h("div");app.append(h("h1",{text:"MJO"}),box);
  function draw(){
    box.replaceChildren(tabbed(["MJO","Stratosphere"],top,n=>{top=n;location.hash=n==="MJO"?sub:n;draw()},true));
    if(top==="MJO")box.append(tabbed(subs,sub,n=>{sub=n;location.hash=n;draw()}),h("div",{class:"grid"},T.filter(p=>(p.tab||"Other")===sub).map(card)));
    else box.append(h("p",{class:"lede",text:"GFS 10 mb height for watching the polar vortex."}),h("div",{class:"grid"},S.map(card)));
  }
  draw();
}
function tele(){
  const P=M.panels.filter(p=>p.group==="Teleconnections"),key=p=>p.title.split(" ")[0],rk=p=>/deterministic/.test(p.title)?0:/ensemble forecast/.test(p.title)?1:/observed/.test(p.title)?2:3;
  const names=["AO","NAO","PNA","AAO"].filter(n=>P.some(p=>key(p)===n)),hash=location.hash.slice(1);
  let sel=names.includes(hash)?hash:names[0];const box=h("div");
  app.append(h("h1",{text:"Teleconnections"}),box);
  function draw(){
    box.replaceChildren(tabbed(names,sel,n=>{sel=n;location.hash=n;draw()},true),h("div",{class:"grid one"},P.filter(p=>key(p)===sel).sort((a,b)=>rk(a)-rk(b)).map(card)));
  }
  draw();
}
async function init(){
  shell();
  if(D.page==="home"){document.getElementById("tick").remove();return}
  if(D.page!=="mjo")document.getElementById("tick").remove();
  try{M=await(await fetch("data/manifest.json?t="+Date.now())).json();T=M.generated}catch(e){}
  if(D.page==='mjo'&&document.getElementById('tick'))ticker();
  if(!M){app.append(h("h1",{text:"No data yet"}),h("p",{class:"note",text:"data/manifest.json is missing. Run the Update weather site workflow in the Actions tab."}));return}
  ({models,mjo,enso:groupPage,tele})[D.page]();
  if(M.errors&&M.errors.length)app.append(h("p",{class:"note",text:"Some sources failed in the last build: "+M.errors.join("; ")}));
}
init();setInterval(()=>{if(!document.hidden&&D.page!=="models"&&D.page!=="home")location.reload()},30*60*1000);
