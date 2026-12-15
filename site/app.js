const NAV=[["home","index.html","Home"],["models","models.html","Models"],["tropics","tropics.html","Tropics"],["enso","enso.html","ENSO"],["tele","teleconnections.html","Teleconnections"],["strat","stratosphere.html","Stratosphere"],["links","links.html","Links"]];
const MODELS=[["GFS",1],["GEFS",0],["ECMWF",0],["CMC",0],["NAM",0],["HRRR",0]];
const SOON=["MSLP & precipitation","2 m temperature","250 mb jet","500 mb height anomaly","850 mb temp anomaly"];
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
  [["ao","AO"],["nao","NAO"],["pna","PNA"],["aao","AAO"]].forEach(([k,n])=>{if(L[k])t.append(h("span",{title:"Latest daily value, "+L[k].d},[n+" ",h("b",{class:L[k].v>=0?"p":"n",text:fmt(L[k].v)})]))});
  if(L.oni)t.append(h("span",{title:"Oceanic Niño Index, "+L.oni.s},["ONI ",h("b",{class:L.oni.v>=0?"p":"n",text:fmt(L.oni.v)})]));
  t.append(h("span",{class:"u",text:"Data built "+M.generated}));
}
function card(p){
  const img=h("img",{src:src(p.frames[0].img),alt:p.title,loading:"lazy"});
  const c=h("article",{class:"card"},[h("h3",{text:p.title}),img]);
  if(p.frames.length>1){const lab=h("span",{text:p.frames[0].label}),r=h("input",{type:"range",min:0,max:p.frames.length-1,value:0,"aria-label":"Forecast hour",oninput(){const f=p.frames[r.value];img.src=src(f.img);lab.textContent=f.label}});c.append(h("div",{class:"ctl"},[r,lab]))}
  c.append(h("div",{class:"meta"},[h("span",{text:"Updated "+p.updated}),p.source?h("a",{href:p.source,target:"_blank",rel:"noopener",text:"Source"}):null]));return c;
}
function home(){
  const G=g=>M.panels.filter(p=>g.includes(p.group));
  app.append(h("h1",{text:"Live model maps and climate drivers"}),h("p",{class:"lede",text:"Maps drawn from NOAA data and CPC products, rebuilt every six hours. Pick a section, or start with the model viewer."}));
  app.append(h("div",{class:"tiles"},[["models.html","Models","GFS maps by forecast hour"],["tropics.html","Tropics","MJO phase and forecasts"],["enso.html","ENSO","El Niño / La Niña"],["teleconnections.html","Teleconnections","AO, NAO, PNA, AAO"],["stratosphere.html","Stratosphere","Polar vortex"],["links.html","Links","Tropical Tidbits, Polar WX"]].map(([u,t,s])=>h("a",{class:"tile",href:u},[h("b",{text:t}),h("span",{text:s})]))));
  app.append(h("div",{class:"sec"},[h("h2",{text:"Latest"})]));
  const pick=["Models","Stratosphere","Tropics","Teleconnections"].map(g=>M.panels.find(p=>p.group===g)).filter(Boolean);
  app.append(h("div",{class:"grid"},pick.map(card)));
}
function groupPage(){
  const ps=M.panels.filter(p=>p.group===D.group);
  app.append(h("h1",{text:D.title}));app.append(h("p",{class:"lede",text:D.blurb||""}));
  app.append(ps.length?h("div",{class:"grid"},ps.map(card)):h("p",{class:"note",text:"Nothing here yet. If this section should have maps, check the build log in the Actions tab."}));
}
function models(){
  const ps=M.panels.filter(p=>["Models","Stratosphere"].includes(p.group));
  const S={p:0,f:0,t:null};
  const side=h("aside",{class:"side"}),tabs=h("div",{class:"tabs"}),hours=h("div",{class:"hours"}),stage=h("div",{class:"stage"});
  const cap=h("div",{class:"cap"}),img=h("img",{alt:""}),info=h("div",{class:"meta"});stage.append(cap,img,info);
  const stop=()=>{clearInterval(S.t);S.t=null},go=n=>{const F=ps[S.p].frames;S.f=(n+F.length)%F.length;draw()};
  function draw(){
    const p=ps[S.p],f=p.frames[S.f];img.src=src(f.img);img.alt=p.title;cap.textContent=p.title;
    info.replaceChildren(h("span",{text:f.label}),h("span",{text:"Region: Northern Hemisphere"}),p.source?h("a",{href:p.source,target:"_blank",rel:"noopener",text:"Data source"}):null);
    side.querySelectorAll("[data-p]").forEach(b=>b.toggleAttribute("aria-current",+b.dataset.p===S.p));
    hours.replaceChildren(h("button",{text:"◀",onclick(){stop();go(S.f-1)},"aria-label":"Previous hour"}),h("button",{class:"go",text:S.t?"Pause":"Play",onclick(){if(S.t)stop();else S.t=setInterval(()=>go(S.f+1),800);draw()}}),h("button",{text:"▶",onclick(){stop();go(S.f+1)},"aria-label":"Next hour"}),...p.frames.map((fr,i)=>h("button",{text:fr.label.split("  ")[0],title:fr.label,"aria-current":i===S.f?"true":false,onclick(){stop();go(i)}})));
  }
  tabs.append(...MODELS.map(([n,on])=>h("button",{text:n,disabled:!on,title:on?"":"Coming soon","aria-current":on?"true":false})));
  side.append(h("h3",{text:"Parameters"}),...ps.map((p,i)=>h("button",{text:p.title.replace(/ \(run.*\)/,""),"data-p":i,onclick(){stop();S.p=i;S.f=0;draw()}})),h("h3",{text:"Coming soon"}),...SOON.map(s=>h("button",{text:s,disabled:true})));
  if(!ps.length){app.append(h("h1",{text:"Models"}),h("p",{class:"note",text:"No model maps in the latest build. Check the Actions tab for the GFS step."}));return}
  const run=(ps[0].title.match(/run (.+)\)/)||[])[1];
  app.append(h("h1",{text:"Models"}),h("p",{class:"lede",text:run?"GFS run "+run+". Use the arrow keys to step through forecast hours.":""}),tabs,h("div",{class:"view"},[side,h("div",{},[hours,stage])]));
  document.onkeydown=e=>{if(e.key==="ArrowRight"){stop();go(S.f+1)}if(e.key==="ArrowLeft"){stop();go(S.f-1)}};
  draw();
}
function links(){
  app.append(h("h1",{text:"Links"}),h("p",{class:"lede",text:"Other sites worth checking, opened in a new tab."}));
  app.append(h("div",{class:"links"},M.links.map(l=>h("a",{href:l.url,target:"_blank",rel:"noopener",text:l.group+": "+l.title}))));
}
async function init(){
  shell();
  try{M=await(await fetch("data/manifest.json?t="+Date.now())).json();T=M.generated}catch(e){}
  ticker();
  if(!M){app.append(h("h1",{text:"No data yet"}),h("p",{class:"note",text:"data/manifest.json is missing. Run the Update weather site workflow in the Actions tab."}));return}
  ({home,models,links,tropics:groupPage,enso:groupPage,tele:groupPage,strat:groupPage})[D.page]();
  if(M.errors&&M.errors.length)app.append(h("p",{class:"note",text:"Some sources failed in the last build: "+M.errors.join("; ")}));
}
init();setInterval(()=>{if(!document.hidden&&D.page!=="models")location.reload()},30*60*1000);
