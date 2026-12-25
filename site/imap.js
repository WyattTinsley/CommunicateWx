// Interactive map on the Models page: the browser draws the model's own numbers (scripts/grids.py), so people can drag, zoom,
// read any spot and turn layers on and off. Loaded by app.js only when someone switches to it. The classic maps are separate.
window.openInteractive=(()=>{
"use strict";
const el=(t,a={},...k)=>{const e=document.createElement(t);for(const n in a){if(n==="text")e.textContent=a[n];else if(n==="on")for(const v in a.on)e["on"+v]=a.on[v];else e.setAttribute(n,a[n])}e.append(...k.filter(Boolean));return e};
const MODELS=[["gfs","GFS"],["ifs","Euro"]];
// name, unit, colour scale in the site manifest, field, layers switched on with it
const MAPS={ptype:["Rain, snow and ice","in/hr","ptype","b_ptype",["press","hl"]],t2m:["Temperature","°F","t2m@bc","a_t2m",["nums"]],snow:["Total snowfall (10:1)","in","snow_tot","c_snow",["nums"]],
  rain:["Total precipitation","in","qpf_tot","d_rain",["nums"]],gust:["Wind gusts","mph","gust","e_gust",["wind"]],vort:["500 mb energy (vorticity)","","vort500","f_vort",["z5"]]};
const LAYERS={press:["Pressure lines",["g_msl"]],hl:["Highs and lows",["g_msl"]],frz:["Freezing line",["a_t2m"]],z5:["500 mb heights",["h_z500"]],wind:["Moving wind",["i_u","j_v"]],nums:["Numbers at towns",[]],county:["County lines",[]],dark:["Dark map",[]]};
const VIEWS={US:[-96,38.3,64],Northeast:[-74.5,42.6,17],Southeast:[-83,32,20],"Great Lakes":[-85.5,43.8,19],Midwest:[-93,41.5,20],Plains:[-99,38,24],Texas:[-99,31.2,17],Rockies:[-109,41,24],"West Coast":[-120,40,24]};
// Units: follows the site's °F/°C button (which reloads the page)
const met=UNITS()==="metric",dg=v=>Math.round(met?(v-32)*5/9:v)+0+"°",mph=v=>Math.round(met?v*1.609344:v)+(met?" km/h":" mph"),
  snowIn=v=>{const x=met?v*2.54:v;return(v<.1?"0":x<9.95?x.toFixed(1):Math.round(x))+(met?" cm":" in")},rainIn=v=>(v<.01?"0":met?(v*25.4).toFixed(v*25.4<9.95?1:0):v.toFixed(2))+(met?" mm":" in"),
  scaleNo=(m,v)=>!met||m==="vort"?String(v):String(+({t2m:(v-32)*5/9,snow:v*2.54,gust:v*1.609344}[m]??v*25.4).toFixed(m==="rain"&&v<.4||m==="snow"&&v<4?1:0)),unitOf=m=>met?({t2m:"°C",snow:"cm",gust:"km/h",rain:"mm"}[m]||""):MAPS[m][1];
const TYPE=["Dry","Rain","Snow","Sleet","Freezing rain"],TYPE_C=["","#3cae46","#2d7be0","#8a46d6","#e0206e"];
const FROM={t2m:/^(t2m|tm|wchill|d2m)/,snow:/^(snow|snod)/,rain:/^(qpf|pwat)/,gust:/^(gust|wind)/,vort:/^(vort|z500|jet)/};      // classic product -> map to open on
let box,ver="";
const load=async()=>{const s=document.querySelector('script[src^="app.js"]');ver=((s&&s.src||"").split("?v=")[1]||"");
  if(!document.querySelector("link[data-im]"))await new Promise(ok=>{const l=el("link",{rel:"stylesheet",href:"imap.css?v="+ver,"data-im":""});l.onload=l.onerror=ok;document.head.append(l)})};
return async(host,from,still)=>{await load();if(!box)box=build(host);if(still())box.start(from);else box.stop();return box};

function build(host){
// ---------------------------------------------------------------- page pieces
const $={};const mk=(id,t,a,...k)=>$[id]=el(t,a,...k);
const btn=(t,on,a={})=>el("button",{type:"button",text:t,on:{click:on},...a});
mk("root","div",{class:"im nounits"},
  el("div",{class:"im-main"},
    el("div",{class:"im-card im-title"},mk("h","h2",{}),mk("sub","span",{})),
    mk("map","div",{class:"im-map",tabindex:"0",role:"application","aria-label":"Interactive forecast map. Drag to move, scroll or pinch to zoom, click a spot for a 7-day chart."},
      mk("base","canvas"),mk("gl","canvas"),mk("wind","canvas"),mk("over","canvas"),mk("tip","div",{class:"im-tip",hidden:""}),el("div",{class:"im-mark",text:"communicatewx.com"}),mk("msg","div",{class:"im-msg",role:"status",text:"Loading the map"}),
      el("div",{class:"im-find"},mk("q","input",{type:"search",placeholder:"Find a town","aria-label":"Find a town",autocomplete:"off"}),mk("hits","div",{class:"im-hits"})),
      el("div",{class:"im-zoom"},btn("+",()=>zoomAt(w/2,h/2,1.6),{"aria-label":"Zoom in"}),btn("−",()=>zoomAt(w/2,h/2,1/1.6),{"aria-label":"Zoom out"}))),
    el("div",{class:"im-card im-key"},mk("key","div")),
    el("div",{class:"im-card im-time"},el("div",{class:"im-btns"},btn("◀",()=>{stop();step(-1)},{"aria-label":"Back one map"}),mk("play","button",{type:"button",class:"im-play",text:"Play"}),btn("▶",()=>{stop();step(1)},{"aria-label":"Forward one map"})),
      mk("hr","input",{type:"range",min:"0",max:"1",value:"0","aria-label":"Forecast hour"}),mk("when","div",{class:"im-when"})),
    mk("pt","div",{class:"im-card im-pt",hidden:""},btn("×",()=>{pin=null;$.pt.hidden=true;draw()},{class:"im-x","aria-label":"Close chart"}),mk("pn","h3",{}),mk("ps","p",{}),mk("pc","div",{class:"im-chart"}),
      el("div",{class:"im-types"},...TYPE.slice(1).map((t,i)=>el("span",{},el("i",{class:"im-t"+(i+1)}),t)))),
    el("p",{class:"im-note"},"Forecast data: ",mk("src","span"),". Colors and lines are drawn from the model's own numbers, about 17 miles apart, so a mountain or shoreline town can differ from the spot shown. Borders: US Census Bureau and Natural Earth.")),
  el("aside",{class:"im-side"},
    el("div",{class:"im-card im-model"},mk("mods","div",{class:"im-seg2",role:"group","aria-label":"Model"}),el("label",{},"Run ",mk("runs","select",{"aria-label":"Model run"}))),
    el("div",{class:"im-card im-maps"},el("h3",{text:"Map"}),mk("maps","div",{class:"im-list"})),
    el("div",{class:"im-card im-lays"},el("h3",{text:"Layers"}),mk("lays","div"),el("label",{class:"im-rng"},"Color strength",mk("op","input",{type:"range",min:"20",max:"100",value:"85"}))),
    el("div",{class:"im-card im-goto"},el("h3",{text:"Jump to"}),mk("go","div"))));
host.append($.root);

// ---------------------------------------------------------------- state
let id="gfs",tag=null,run=null,map="ptype",f=0,on=new Set(["press","hl","county"]),op=.85,active=false;
let V=null;                      // what is on screen now: {map,f,tag,g:{field:grid}}. It changes only once every piece of the new map is in.
let G={},places=[],pin=null,hov=null,timer=0,dirty=true,want=0,want2=0;
const R0=()=>Date.parse(run.run+"Z"),vt=x=>new Date(R0()+x*36e5);
const msg=t=>{$.msg.textContent=t||"";$.msg.hidden=!t};

// ---------------------------------------------------------------- runs: every copy of a run the site knows about, newest run first
const idx=new Map();              // index of one copy of a run, or null when it can't be read
function copies(){const m=(M.models||[]).find(x=>x.id===id),out=[];if(!m)return out;
  for(const c of[m.live||m,m.alt,m.older,m.older&&m.older.alt])if(c)for(const x of[c,...(c.prev||[])]){const b=x.base||c.base;if(x.tag&&b&&!out.some(o=>o.tag===x.tag&&o.base===b))out.push({tag:x.tag,run:x.run,v:x.v||"",base:b})}
  return out.sort((a,b)=>a.tag<b.tag?1:a.tag>b.tag?-1:/\/srv$/.test(b.base)-/\/srv$/.test(a.base))}
const tags=()=>[...new Set(copies().map(c=>c.tag))].slice(0,5);
async function readIndex(c){const k=c.base+"|"+id+"|"+c.tag+"|"+c.v;if(!idx.has(k))idx.set(k,fetch(`${c.base}/h/${id}/${c.tag}/index.json?v=${encodeURIComponent(c.v)}`).then(r=>{if(!r.ok)throw 0;return r.json()}).catch(()=>{idx.delete(k);return null}));return idx.get(k)}
// The copy of a run with the most hours of numbers: {tag,run,base,at:{hour:{field:[file,offset,length]}},hours}
async function openRun(t){let best=null;const mid=id;
  for(const c of copies().filter(x=>x.tag===t)){const X=await readIndex(c);if(!X||!X.keys.some(k=>k.startsWith("grid/")))continue;const at={};
    for(const[hh,[name,len]]of Object.entries(X.h)){let o=0;len.forEach((n,i)=>{if(n&&X.keys[i].startsWith("grid/"))(at[hh]=at[hh]||{})[X.keys[i].slice(5)]=[name,o,n];o+=n})}
    const hours=Object.keys(at).filter(q=>at[q].a_t2m).map(Number).sort((a,b)=>a-b);if(hours.length&&(!best||hours.length>best.hours.length))best={id:mid,tag:t,run:X.run,base:c.base,at,hours,all:X}}
  return best}
const hoursOf=(m=map)=>run?run.hours.filter(x=>run.at[x][MAPS[m][3]]):[];

// ---------------------------------------------------------------- numbers
const store=new Map(),MAXG=matchMedia("(max-width:820px)").matches?260:620;
const gk=(x,g)=>run.id+run.tag+"|"+x+"|"+g;
async function decode(b){const d=new DataView(b.buffer,b.byteOffset,b.byteLength);if(String.fromCharCode(...b.subarray(0,4))!=="CWG1")throw Error("bad numbers");
  const W=d.getUint16(4,true),H=d.getUint16(6,true),[west,north,dx,dy,off,st]=[8,12,16,20,24,28].map(i=>d.getFloat32(i,true)),n=W*H;
  const z=new Uint8Array(await new Response(new Blob([b.subarray(36)]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());if(z.length!==n*(d.getUint8(32)?3:2))throw Error("cut-off numbers");
  const v=new Uint16Array(n);for(let y=0,i=0;y<H;y++){let s=0;for(let x=0;x<W;x++,i++){s=(s+(z[i]<<8|z[n+i]))&65535;v[i]=s}}
  return{W,H,west,north,dx,dy,off,st,v,t:d.getUint8(32)?z.subarray(2*n):null}}
// Get several fields of one hour; fields next to each other in the file come in one request
function need(x,gs){const r=run,A=r.at[x]||{},miss=gs.filter(g=>A[g]&&!store.has(gk(x,g))).sort((a,b)=>A[a][1]-A[b][1]),groups=[];
  for(const g of miss){const[,o,n]=A[g],q=groups[groups.length-1];if(q&&q.end===o){q.end+=n;q.g.push(g)}else groups.push({o,end:o+n,g:[g]})}
  for(const q of groups){const get=()=>fetch(`${r.base}/h/${r.id}/${r.tag}/${A[q.g[0]][0]}.pk`,{headers:{Range:`bytes=${q.o}-${q.end-1}`}}),pr=get().catch(()=>new Promise(ok=>setTimeout(ok,700)).then(get)).then(async z=>{if(!z.ok)throw Error(z.status);const b=new Uint8Array(await z.arrayBuffer());return z.status===206?b:b.subarray(q.o,q.end)});
    for(const g of q.g){const k=gk(x,g),[,o,n]=A[g],p=pr.then(b=>decode(b.subarray(o-q.o,o-q.o+n)));store.set(k,p);p.catch(()=>store.delete(k))}}
  while(store.size>MAXG)store.delete(store.keys().next().value);
  return Promise.all(gs.map(g=>{const k=gk(x,g),p=store.get(k);if(p){store.delete(k);store.set(k,p)}return p||null})).then(a=>Object.fromEntries(gs.map((g,i)=>[g,a[i]])))}
const floats=g=>{if(!g.a){g.a=new Float32Array(g.v.length);for(let i=0;i<g.v.length;i++)g.a[i]=g.v[i]===65535?-9999:g.v[i]*g.st+g.off}return g.a};
const cat=t=>[((-.5*t+1)*t-.5)*t,((1.5*t-2.5)*t)*t+1,((-1.5*t+2)*t+.5)*t,((.5*t-.5)*t)*t],bsp=t=>[(1-t)**3/6,(3*t**3-6*t*t+4)/6,(-3*t**3+3*t*t+3*t+1)/6,t**3/6];
function at(g,lo,la,K=cat,type=0){if(!g)return null;const gx=(lo-g.west)/g.dx,gy=(g.north-la)/g.dy;if(!(gx>=0&&gy>=0&&gx<=g.W-1&&gy<=g.H-1))return null;
  const x=Math.floor(gx),y=Math.floor(gy),a=K(gx-x),b=K(gy-y);let s=0;
  for(let j=0;j<4;j++)for(let q=0;q<4;q++){const e=Math.min(g.H-1,Math.max(0,y+j-1))*g.W+Math.min(g.W-1,Math.max(0,x+q-1));if(g.v[e]===65535)return null;s+=a[q]*b[j]*(type?+(g.t[e]===type):g.v[e])}
  return type?s:s*g.st+g.off}
function typeAt(g,lo,la){let b=1,m=0;for(let t=1;t<5;t++){const q=at(g,lo,la,bsp,t);if(q>m){m=q;b=t}}return b}

// ---------------------------------------------------------------- where the map is looking
const S={x:0,y:0,k:0},mx=l=>(l+180)/360,my=a=>.5-Math.log(Math.tan(Math.PI/4+a*Math.PI/360))/(2*Math.PI),il=x=>x*360-180,ia=y=>Math.atan(Math.exp((.5-y)*2*Math.PI))*360/Math.PI-90;
let w=0,h=0,dpr=1;
const px=(lo,la)=>[(mx(lo)-S.x)*S.k+w/2,(my(la)-S.y)*S.k+h/2],ll=(x,y)=>[il((x-w/2)/S.k+S.x),ia((y-h/2)/S.k+S.y)];
function clampS(){const a=mx(-145),b=mx(-50),c=my(65),d=my(15);S.k=Math.min(110000,Math.max(w/(b-a),h/(d-c),S.k));const p=w/2/S.k,q=h/2/S.k;S.x=Math.min(b-p,Math.max(a+p,S.x));S.y=Math.min(d-q,Math.max(c+q,S.y))}
function view([lo,la,wd]){S.x=mx(lo);S.y=my(la);S.k=Math.min(w/(wd/360),h/(wd*.72/360)*1.25);clampS();draw(1)}
function zoomAt(x,y,q){const a=(x-w/2)/S.k+S.x,b=(y-h/2)/S.k+S.y;S.k*=q;clampS();S.x=a-(x-w/2)/S.k;S.y=b-(y-h/2)/S.k;clampS();draw(1)}
function size(){const nw=$.map.clientWidth,nh=$.map.clientHeight;if(!nw||!nh)return;const first=!w,d=Math.min(2,devicePixelRatio||1);if(nw===w&&nh===h&&d===dpr)return;if(!first)S.k*=nw/w;w=nw;h=nh;dpr=d;
  for(const c of $.map.querySelectorAll("canvas")){c.width=Math.round(w*dpr);c.height=Math.round(h*dpr)}if(first)view(VIEWS.US);clampS();draw(1)}

// ---------------------------------------------------------------- colours and lines, drawn by the graphics chip so they stay sharp at any zoom
const gl=$.gl.getContext("webgl2",{premultipliedAlpha:true});
const FS=`#version 300 es
precision highp float;precision highp sampler2D;
uniform sampler2D F,T,C0,C1,C2,K;uniform vec2 c,sz;uniform vec4 gd;uniform float k,op;uniform int isT,nk;uniform vec3 use,lc;out vec4 o;
vec4 cr(float t){return vec4(((-.5*t+1.)*t-.5)*t,((1.5*t-2.5)*t)*t+1.,((-1.5*t+2.)*t+.5)*t,((.5*t-.5)*t)*t);}
vec4 bs(float t){float u=1.-t;return vec4(u*u*u,3.*t*t*t-6.*t*t+4.,-3.*t*t*t+3.*t*t+3.*t+1.,t*t*t)/6.;}
float tx(sampler2D s,ivec2 p){return texelFetch(s,clamp(p,ivec2(0),textureSize(s,0)-1),0).r;}
float smp(sampler2D s,vec2 g,bool b){ivec2 i=ivec2(floor(g));vec2 r=fract(g);vec4 a=b?bs(r.x):cr(r.x),d=b?bs(r.y):cr(r.y);float v=0.;for(int y=0;y<4;y++)for(int x=0;x<4;x++)v+=a[x]*d[y]*tx(s,i+ivec2(x-1,y-1));return v;}
vec4 key(float v,int a,int b){if(v<texelFetch(K,ivec2(a,0),0).r)return vec4(0);int lo=a,hi=b-1;for(int n=0;n<9;n++){if(lo>=hi)break;int m=(lo+hi+1)/2;if(texelFetch(K,ivec2(m,0),0).r<=v)lo=m;else hi=m-1;}return vec4(texelFetch(K,ivec2(lo,0),0).gba,1);}
float line(float v,float st,float wd){float q=v/st,g=length(vec2(dFdx(q),dFdy(q)));float d=abs(fract(q-.5)-.5)/max(g,1e-6);return (1.-smoothstep(wd-.6,wd+.6,d))*(g>.4?0.:1.);}
void main(){vec2 p=vec2(gl_FragCoord.x,sz.y-gl_FragCoord.y),m=(p-sz*.5)/k+c;float lon=m.x*360.-180.,lat=degrees(2.*atan(exp((.5-m.y)*6.28318530718))-1.57079632679);
 vec2 g=vec2(lon-gd.x,gd.y-lat)/gd.zw,mg=vec2(textureSize(F,0)-1);bool inn=g.x>=0.&&g.y>=0.&&g.x<=mg.x&&g.y<=mg.y;
 float v=smp(F,g,false);vec4 q=vec4(0);
 if(isT==1){float w[5];for(int i=0;i<5;i++)w[i]=0.;ivec2 i=ivec2(floor(g));vec4 a=bs(fract(g.x)),d=bs(fract(g.y));for(int y=0;y<4;y++)for(int x=0;x<4;x++)w[clamp(int(tx(T,i+ivec2(x-1,y-1))+.5),0,4)]+=a[x]*d[y];int b=1;for(int j=2;j<5;j++)if(w[j]>w[b])b=j;q=key(v,(b-1)*nk/4,b*nk/4);}
 else q=key(v,0,nk);
 q.a*=op;vec3 rgb=q.rgb*q.a;float al=q.a;
 float l0=line(smp(C0,g,true),4.,.75)*use.x*.8,l1=line(smp(C1,g,true),6.,1.1)*use.y,z=smp(C2,g,true)-32.,gz=length(vec2(dFdx(z),dFdy(z))),l2=(1.-smoothstep(.8,2.,abs(z)/max(gz,1e-6)))*use.z;
 rgb=mix(rgb,lc,l0);al=mix(al,1.,l0);rgb=mix(rgb,lc,l1);al=mix(al,1.,l1);rgb=mix(rgb,vec3(.85,.05,.4),l2);al=mix(al,1.,l2);
 o=inn?vec4(rgb,al):vec4(0);}`;
const SLOT=["F","T","C0","C1","C2","K"],U={};let up={};
function initGL(){up={};const sh=(t,s)=>{const x=gl.createShader(t);gl.shaderSource(x,s);gl.compileShader(x);return x},pr=gl.createProgram();
  gl.attachShader(pr,sh(gl.VERTEX_SHADER,"#version 300 es\nvoid main(){gl_Position=vec4(vec2(gl_VertexID&1,gl_VertexID>>1)*4.-1.,0,1);}"));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);
  if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw Error("graphics: "+gl.getProgramInfoLog(pr));gl.useProgram(pr);for(const n of[...SLOT,"c","sz","gd","k","op","isT","nk","use","lc"])U[n]=gl.getUniformLocation(pr,n);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);SLOT.forEach((n,i)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());for(const q of[gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,q,gl.NEAREST);for(const q of[gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,q,gl.CLAMP_TO_EDGE);gl.uniform1i(U[n],i);gl.texImage2D(gl.TEXTURE_2D,0,gl.R32F,1,1,0,gl.RED,gl.FLOAT,new Float32Array(1))})}
let glOK=!!gl&&"DecompressionStream"in window;if(glOK)try{initGL()}catch(e){console.error(e);glOK=false}
if(gl){$.gl.addEventListener("webglcontextlost",e=>e.preventDefault());$.gl.addEventListener("webglcontextrestored",()=>{try{initGL();draw()}catch(e){msg("The map stopped drawing. Reload the page.")}})}
const put=(s,g,a)=>{if(up[s]===a)return;up[s]=a;gl.activeTexture(gl.TEXTURE0+SLOT.indexOf(s));gl.texImage2D(gl.TEXTURE_2D,0,gl.R32F,g.W,g.H,0,gl.RED,gl.FLOAT,a)};
const rgb=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)/255),scaleOf=m=>(M.keys||{})[MAPS[m][2]]||[];
function colours(m){if(up.K===m)return;up.K=m;const K=scaleOf(m),E=m==="ptype"?["rain","snow","sleet","frzr"].flatMap(t=>K.filter(x=>x[3]===t)):K,a=new Float32Array(E.length*4);E.forEach((e,i)=>a.set([e[0],...rgb(e[2])],i*4));
  gl.activeTexture(gl.TEXTURE5);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,E.length,1,0,gl.RGBA,gl.FLOAT,a);gl.uniform1i(U.nk,E.length)}
function paint(){gl.viewport(0,0,$.gl.width,$.gl.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);const g=V&&V.g[MAPS[V.map][3]];if(!g)return;
  put("F",g,floats(g));if(g.t){g.tf=g.tf||Float32Array.from(g.t);put("T",g,g.tf)}
  const u=[["press","g_msl","C0"],["z5","h_z500","C1"],["frz","a_t2m","C2"]].map(([l,n,s])=>{const X=V.g[n];if(!on.has(l)||!X)return 0;put(s,X,floats(X));return 1});
  colours(V.map);gl.uniform1i(U.isT,g.t?1:0);gl.uniform4f(U.gd,g.west,g.north,g.dx,g.dy);gl.uniform3fv(U.use,u);gl.uniform3fv(U.lc,on.has("dark")?[.85,.9,.95]:[.1,.14,.2]);gl.uniform1f(U.op,op);gl.uniform2f(U.c,S.x,S.y);gl.uniform2f(U.sz,$.gl.width,$.gl.height);gl.uniform1f(U.k,S.k*dpr);gl.drawArrays(gl.TRIANGLES,0,3)}

// ---------------------------------------------------------------- land, borders, labels
const bc=$.base.getContext("2d"),oc=$.over.getContext("2d"),wc=$.wind.getContext("2d");
function path(d){const p=new Path2D();for(const l of d){let x=l[0],y=l[1];p.moveTo(mx(x/1e3)*1e3,my(y/1e3)*1e3);for(let i=2;i<l.length;i+=2){x+=l[i];y+=l[i+1];p.lineTo(mx(x/1e3)*1e3,my(y/1e3)*1e3)}}return p}
const tf=c=>{const q=S.k*dpr/1e3;c.setTransform(q,0,0,q,(w/2-S.x*S.k)*dpr,(h/2-S.y*S.k)*dpr);return 1e3/S.k};
function base(){const d=on.has("dark"),sea=d?"#0a121d":"#cfdce8";bc.setTransform(1,0,0,1,0,0);bc.fillStyle=sea;bc.fillRect(0,0,$.base.width,$.base.height);if(!G.land)return;tf(bc);bc.fillStyle=d?"#1a2735":"#fbfbf9";bc.fill(G.land);bc.fillStyle=sea;bc.fill(G.lakes)}
function tag_(s,x,y,o={}){oc.font=(o.w||600)+" "+(o.s||12)+"px Barlow,Arial,sans-serif";oc.textAlign="center";oc.textBaseline="middle";oc.lineJoin="round";oc.lineWidth=o.h||3.5;oc.strokeStyle=o.b||"#fff";oc.fillStyle=o.c||"#10233a";oc.strokeText(s,x,y);oc.fillText(s,x,y)}
let boxes=[];const free=(x,y,a,b)=>{if(x<4||y<4||x>w-4||y>h-4)return false;for(const q of boxes)if(Math.abs(q[0]-x)<q[2]+a&&Math.abs(q[1]-y)<q[3]+b)return false;boxes.push([x,y,a,b]);return true};
function lineLabels(g,st){const step=150,d=on.has("dark"),c=d?"#e6eef6":"#17263a",b=d?"#0a121d":"#fff";
  for(let Y=60;Y<h;Y+=step)for(let X=40;X<w;X+=step){let p=null;for(let x=X;x<X+step;x+=5){const q=ll(x,Y),v=at(g,q[0],q[1],bsp);if(v==null){p=null;continue}
    if(p!=null&&Math.floor(v/st)!==Math.floor(p/st)&&Math.abs(v-p)<st){const s=Math.max(Math.floor(v/st),Math.floor(p/st))*st;if(free(x,Y,20,10))tag_(s,x-2,Y,{c,b});break}p=v}}}
function extremes(g){if(g.hl)return g.hl;const a=floats(g),o=[];                       // pressure centres: lowest or highest within about 4 degrees
  for(let y=4;y<g.H-4;y++)for(let x=4;x<g.W-4;x++){const v=a[y*g.W+x];for(const s of[1,-1]){let ok=true;
    for(let r=1;r<=17&&ok;r=r<3?r+1:r+3)for(let t=0;t<16;t++){const X=Math.round(x+r*Math.cos(t*.3927)),Y=Math.round(y+r*.8*Math.sin(t*.3927));if(X<0||Y<0||X>=g.W||Y>=g.H)continue;if(s*(a[Y*g.W+X]-v)>(r>3?-.5:0)){ok=false;break}}
    if(ok&&!o.some(e=>e[2]===s&&Math.hypot(e[0]-x,e[1]-y)<14))o.push([x,y,s,v])}}
  return g.hl=o}
const show=(m,g,v,lo,la)=>m==="t2m"?dg(v):m==="gust"?mph(Math.max(0,v)):m==="snow"?snowIn(v):m==="rain"?rainIn(v):m==="vort"?String(Math.round(v)):v<.01?"Dry":TYPE[typeAt(g,lo,la)]+", "+rainIn(v)+"/hr";
function over(){oc.setTransform(1,0,0,1,0,0);oc.clearRect(0,0,$.over.width,$.over.height);const d=on.has("dark"),z=S.k/360;
  if(G.states){const u=tf(oc),ln=(p,c,q)=>{if(p){oc.strokeStyle=c;oc.lineWidth=q*u;oc.stroke(p)}};oc.lineJoin="round";
    if(z>13){if(on.has("county"))ln(G.counties,d?"rgba(255,255,255,.2)":"rgba(20,30,45,.24)",.6);ln(G.ponds,d?"rgba(255,255,255,.4)":"rgba(15,25,40,.45)",.8)}
    const c=d?"rgba(255,255,255,.6)":"rgba(15,25,40,.72)";ln(G.states,c,z>25?1.3:.9);ln(G.coast,c,z>25?1.6:1.15)}
  oc.setTransform(dpr,0,0,dpr,0,0);boxes=[[134,34,132,30],[w-34,62,34,58],[w-80,h-18,86,16]];                // the search box, zoom buttons and site name keep their room
  if(pin){const[x,y]=px(pin.lo,pin.la);oc.beginPath();oc.arc(x,y,7,0,7);oc.fillStyle="#f2a900";oc.fill();oc.lineWidth=3;oc.strokeStyle="#10233a";oc.stroke();boxes.push([x,y,9,9])}
  if(!V)return;const m=V.map,g=V.g[MAPS[m][3]],P=V.g.g_msl;
  if(on.has("hl")&&P)for(const[x,y,s,v]of extremes(P)){const[X,Y]=px(P.west+x*P.dx,P.north-y*P.dy);if(!free(X,Y+8,18,24))continue;const c=s>0?(d?"#7fb0ff":"#1c4fc4"):(d?"#ff7b7b":"#d01f1f"),b=d?"#0a121d":"#fff";tag_(s>0?"H":"L",X,Y,{s:30,w:700,c,b,h:5});tag_(Math.round(v),X,Y+21,{s:13,c,b})}
  if(on.has("nums")&&g){let n=0;const near=z>22;for(const p of places){if(p[4]<2&&z<45)break;const lo=p[3]/100,la=p[2]/100,[x,y]=px(lo,la);if(x<26||y<16||x>w-26||y>h-16)continue;const v=at(g,lo,la);if(v==null)continue;
      let s=m==="ptype"?(v<.01?"":rainIn(v)):show(m,g,v,lo,la);s=s.replace(/ (in|mph|mm|cm|km\/h)$/,"");if((m==="snow"||m==="rain")&&s==="0")s="";
      if(!s||!free(x,y,near?34:17,near?17:11))continue;tag_(s,x,y,{s:15,c:d?"#fff":"#10233a",b:d?"#0a121d":"#fff"});if(near)tag_(p[0],x,y+14,{s:11.5,w:500,c:d?"#cfdbe7":"#33475d",b:d?"#0a121d":"#fff",h:3});if(++n>130)break}}
  if(on.has("press")&&P)lineLabels(P,4);if(on.has("z5")&&V.g.h_z500)lineLabels(V.g.h_z500,6)}

// ---------------------------------------------------------------- moving wind
let wt=0;
function windOn(){cancelAnimationFrame(wt);wc.setTransform(1,0,0,1,0,0);wc.clearRect(0,0,$.wind.width,$.wind.height);const u=V&&V.g.i_u,v=V&&V.g.j_v;if(!active||!on.has("wind")||!u||!v)return;
  const still=matchMedia("(prefers-reduced-motion:reduce)").matches,mk=p=>{p.x=Math.random()*w;p.y=Math.random()*h;p.a=Math.random()*70|0;return p},P=Array.from({length:Math.min(2200,w*h/320)|0},()=>mk({}));
  const go=()=>{wc.setTransform(dpr,0,0,dpr,0,0);if(!still){wc.globalCompositeOperation="destination-in";wc.fillStyle="rgba(0,0,0,.93)";wc.fillRect(0,0,w,h);wc.globalCompositeOperation="source-over"}
    wc.strokeStyle=on.has("dark")?"rgba(255,255,255,.75)":"rgba(14,28,48,.62)";wc.lineWidth=1.2;wc.beginPath();
    for(const p of P){const[lo,la]=ll(p.x,p.y),X=Math.round((lo-u.west)/u.dx),Y=Math.round((u.north-la)/u.dy);if(p.a++>80||X<0||Y<0||X>=u.W||Y>=u.H||p.x<0||p.y<0||p.x>w||p.y>h){mk(p);continue}
      const i=Y*u.W+X;if(u.v[i]===65535||v.v[i]===65535){mk(p);continue}const a=p.x+(u.v[i]*u.st+u.off)*.05,b=p.y-(v.v[i]*v.st+v.off)*.05;wc.moveTo(p.x,p.y);wc.lineTo(a,b);p.x=a;p.y=b}wc.stroke()};
  if(still){for(let i=0;i<40;i++)go();return}
  let last=0;const loop=t=>{if(!active)return;if(t-last>30){last=t;go()}wt=requestAnimationFrame(loop)};wt=requestAnimationFrame(loop)}

// ---------------------------------------------------------------- drawing loop and moving around
let mv=0,raf=0;
function draw(moved){dirty=true;if(moved){cancelAnimationFrame(wt);wc.setTransform(1,0,0,1,0,0);wc.clearRect(0,0,$.wind.width,$.wind.height);clearTimeout(mv);mv=setTimeout(windOn,160)}
  if(!raf&&active)raf=requestAnimationFrame(()=>{raf=0;if(dirty&&active&&w&&glOK){dirty=false;base();paint();over()}})}
const ptr=new Map();let moved=0,pd=0;const xy=e=>{const r=$.map.getBoundingClientRect();return[e.clientX-r.left,e.clientY-r.top]},isCv=e=>!e.target.closest(".im-find,.im-zoom");
$.map.addEventListener("pointerdown",e=>{if(!isCv(e))return;$.map.setPointerCapture(e.pointerId);ptr.set(e.pointerId,xy(e));if(ptr.size===1)moved=0;pd=0;$.map.classList.add("drag");$.hits.textContent=""});
$.map.addEventListener("pointermove",e=>{const p=xy(e),q=ptr.get(e.pointerId);if(!q){if(isCv(e)&&e.pointerType==="mouse")tip(...p);else hide();return}
  if(ptr.size===1){const dx=p[0]-q[0],dy=p[1]-q[1];moved+=Math.abs(dx)+Math.abs(dy);if(moved>5){S.x-=dx/S.k;S.y-=dy/S.k;clampS();hide();draw(1)}ptr.set(e.pointerId,p)}
  else{ptr.set(e.pointerId,p);const[a,b]=[...ptr.values()],d=Math.hypot(a[0]-b[0],a[1]-b[1]);moved=99;if(pd)zoomAt((a[0]+b[0])/2,(a[1]+b[1])/2,d/pd);pd=d;hide()}});
const end=e=>{const q=ptr.get(e.pointerId);ptr.delete(e.pointerId);pd=0;if(!ptr.size)$.map.classList.remove("drag");if(q&&e.type==="pointerup"&&moved<=5&&e.button<1){const[lo,la]=ll(...q);setPin(lo,la);if(e.pointerType!=="mouse")tip(...q)}};
$.map.addEventListener("pointerup",end);$.map.addEventListener("pointercancel",end);$.map.addEventListener("pointerleave",()=>{if(!ptr.size)hide()});
$.map.addEventListener("wheel",e=>{if(!isCv(e))return;e.preventDefault();zoomAt(...xy(e),Math.exp(-Math.max(-60,Math.min(60,e.deltaY))*.004))},{passive:false});
function near(lo,la){let b=null,m=.35;for(const p of places){const d=Math.hypot((p[3]/100-lo)*Math.cos(la*.01745),p[2]/100-la);if(d<m){m=d;b=p}}return b?b[0]+", "+b[1]:Math.abs(la).toFixed(1)+"°N, "+Math.abs(lo).toFixed(1)+"°W"}
function tip(x,y){hov=[x,y];const[lo,la]=ll(x,y),g=V&&V.g[MAPS[V.map][3]],v=at(g,lo,la);if(v==null){hide();return}const t=$.tip;
  t.replaceChildren(el("b",{text:(V.map==="vort"?"Vorticity ":"")+show(V.map,g,v,lo,la)}));
  for(const[l,n,k]of[["press","g_msl",v=>"Pressure "+Math.round(v)+" mb"],["frz","a_t2m",v=>"Temperature "+dg(v)],["z5","h_z500",v=>"500 mb height "+Math.round(v)+" dam"]]){const q=on.has(l)&&n!==MAPS[V.map][3]&&at(V.g[n],lo,la,bsp);if(q!=null&&q!==false)t.append(el("div",{text:k(q)}))}
  t.append(el("div",{text:near(lo,la)}));t.hidden=false;const q=t.offsetWidth;t.style.left=Math.max(6,Math.min(w-q-6,x+16+q>w?x-q-14:x+16))+"px";t.style.top=Math.max(6,Math.min(h-t.offsetHeight-6,y+14))+"px"}
function hide(){hov=null;$.tip.hidden=true}

// ---------------------------------------------------------------- 7-day chart for a clicked spot
let CD=null;
async function setPin(lo,la,name){pin={lo,la,name:name||near(lo,la)};draw();$.pt.hidden=false;await chartData()}
async function chartData(){if(!pin||!run)return;const n=++want2,p=pin,r=run,H=r.hours.filter(x=>x<=168);$.pn.textContent=p.name;$.ps.textContent="Loading the chart";$.pc.replaceChildren();CD=null;
  try{const D=[],q=H.slice();let bad=0;const work=async()=>{while(q.length&&n===want2){const x=q.shift(),g=await need(x,["a_t2m","b_ptype"]);if(n!==want2)return;const t=at(g.a_t2m,p.lo,p.la),v=at(g.b_ptype,p.lo,p.la);D.push({x,t,a:Math.max(0,v||0)*6,k:v>=.0017?typeAt(g.b_ptype,p.lo,p.la):0});if(t==null)bad=1}};
    await Promise.all([work(),work(),work(),work()]);if(n!==want2)return;if(bad){$.ps.textContent="That spot is outside the area this map covers.";return}
    const last=await need(H[H.length-1],["c_snow","d_rain"]);if(n!==want2)return;D.sort((a,b)=>a.x-b.x);CD={D,snow:Math.max(0,at(last.c_snow,p.lo,p.la)||0),rain:Math.max(0,at(last.d_rain,p.lo,p.la)||0),r};chart()}
  catch(e){if(n===want2)$.ps.textContent="The chart did not load. Click the map to try again."}}
function chart(){if(!CD||!pin||$.pt.hidden)return;const{D,snow,rain}=CD,q=$.pc.clientWidth;if(!q||!D.length)return;const X1=Math.max(24,D[D.length-1].x),t=D.map(e=>e.t),a=Math.min(...t),b=Math.max(...t),r=Date.parse(CD.r.run+"Z");
  $.ps.textContent=`${X1>=(id==="ifs"?144:168)?"Next 7 days".replace("7",Math.round(X1/24)):`Through ${loc(new Date(r+X1*36e5))} (the rest of this run is still coming in)`}: high ${dg(b)}, low ${dg(a)}, ${rainIn(rain)} of precipitation, ${snow<.1?"no":snowIn(snow)+" of"} snow (10:1).`;
  const X=x=>18+x*(q-36)/X1,Y=v=>108-(v-a)/Math.max(8,b-a)*76,m=Math.max(.1,...D.map(e=>e.a)),B=v=>v/m*62;let o="";
  const d0=new Date(r);d0.setHours(24,0,0,0);for(let d=new Date(d0),p=0;;){const x=(d-r)/36e5,e=Math.min(x,X1);if(e-p>=14)o+=`<text x="${(X(p)+X(e))/2}" y="228" text-anchor="middle">${new Date(r+(p+e)/2*36e5).toLocaleDateString([],{weekday:"short"})}</text>`;if(x>=X1)break;o+=`<line x1="${X(x)}" x2="${X(x)}" y1="16" y2="206" class="im-g"/>`;p=x;d.setDate(d.getDate()+1)}
  if(a<32&&b>32)o+=`<line x1="18" x2="${q-18}" y1="${Y(32)}" y2="${Y(32)}" stroke="#d90d66" stroke-dasharray="4 4"/><text x="20" y="${Y(32)-5}">${dg(32)}</text>`;
  D.forEach(e=>{if(e.k&&e.x>0)o+=`<rect x="${X(e.x-6)+1.5}" width="${Math.max(2,X(6)-X(0)-3)}" y="${206-B(e.a)}" height="${B(e.a)}" rx="2" fill="${TYPE_C[e.k]}"/>`});
  const top=D.reduce((p,e)=>e.a>p.a?e:p,D[0]);if(top.k)o+=`<text class="im-v" x="${Math.min(q-26,Math.max(28,X(top.x-3)))}" y="${200-B(top.a)}" text-anchor="middle">${rainIn(top.a)}</text>`;
  if(f<=X1)o+=`<line x1="${X(f)}" x2="${X(f)}" y1="16" y2="206" stroke="#f2a900" stroke-width="3"/>`;
  o+=`<path d="M${D.map(e=>X(e.x)+" "+Y(e.t)).join("L")}" class="im-l"/>`;
  const hi=D[t.indexOf(b)],lo=D[t.indexOf(a)],cur=D.find(e=>e.x===f);for(const e of new Set([hi,lo,...(cur&&Math.min(Math.abs(cur.x-hi.x),Math.abs(cur.x-lo.x))>=18?[cur]:[])]))o+=`<circle cx="${X(e.x)}" cy="${Y(e.t)}" r="4" class="im-d"/><text class="im-v" x="${Math.min(q-16,Math.max(16,X(e.x)))}" y="${e===lo&&a!==b?Y(e.t)+18:Y(e.t)-9}" text-anchor="middle">${dg(e.t)}</text>`;
  $.pc.innerHTML=`<svg width="${q}" height="235" role="img" aria-label="7-day temperature and precipitation at this spot">${o}</svg>`}
$.pc.onclick=e=>{if(!CD)return;const x=(e.clientX-$.pc.getBoundingClientRect().left-18)/($.pc.clientWidth-36)*Math.max(24,CD.D[CD.D.length-1].x);stop();go(x)};

// ---------------------------------------------------------------- controls
const loc=d=>d.toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric"}),runName=t=>{const d=new Date(Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8)));return t.slice(8)+"Z "+d.toLocaleDateString([],{weekday:"short",month:"short",day:"numeric",timeZone:"UTC"})};
function labels(){const H=hoursOf(),i=H.indexOf(f);$.hr.max=Math.max(1,H.length-1);$.hr.value=Math.max(0,i);if(!run)return;$.when.replaceChildren(loc(vt(f)),el("small",{text:"Hour "+f}));$.hr.setAttribute("aria-valuetext",loc(vt(f)))}
function title(){if(!V)return;$.h.textContent=MAPS[V.map][0];$.sub.textContent=`${MODELS.find(m=>m[0]===V.id)[1]}, ${runName(V.tag)} run, valid ${loc(vt(V.f))}`}
const fields=(m=map)=>[...new Set([MAPS[m][3],...[...on].flatMap(l=>LAYERS[l][1])])];
// Load everything the chosen map needs, then switch the screen over in one go
async function refresh(){const n=++want;if(!run)return;const H=hoursOf();if(!H.length){V=null;draw();msg("This map isn't in for this run yet");return}
  if(!H.includes(f))f=H.reduce((a,b)=>Math.abs(b-f)<Math.abs(a-f)?b:a);labels();chart();const m=map,x=f,r=run,late=setTimeout(()=>{if(n===want)msg("Loading "+MAPS[m][0].toLowerCase())},180);
  try{const g=await need(x,fields(m));if(n!==want)return;V={map:m,f:x,tag:r.tag,id:r.id,g};msg("");title();draw();windOn();if(hov)tip(...hov);if($.key.dataset.m!==m)keyBar();preload(n)}
  catch(e){if(n===want)msg("This map did not load. Tap it again to retry.")}finally{clearTimeout(late)}}
async function preload(n){const H=hoursOf(),i=H.indexOf(f),q=[...H.slice(i+1),...H.slice(0,i)],fs=fields();if(preload.k===run.tag+map+fs+H.length)return;preload.k=run.tag+map+fs+H.length;const me=preload.k;
  const work=async()=>{while(q.length&&active&&preload.k===me)await need(q.shift(),fs).catch(()=>{})};await Promise.all([work(),work(),work(),work()])}
function go(x){const H=hoursOf();if(!H.length)return;f=H.reduce((a,b)=>Math.abs(b-x)<Math.abs(a-x)?b:a);return refresh()}
function step(d){const H=hoursOf();if(!H.length)return;return go(H[(H.indexOf(f)+d+H.length)%H.length])}
function stop(){timer=0;$.play.textContent="Play"}
$.play.onclick=async()=>{if(timer)return stop();const me=timer=Date.now();$.play.textContent="Pause";while(timer===me&&active){await Promise.all([step(1),new Promise(r=>setTimeout(r,380))])}};
$.hr.oninput=()=>{stop();const H=hoursOf();if(H.length)go(H[+$.hr.value])};
addEventListener("keydown",e=>{if(!active||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)||e.ctrlKey||e.metaKey||e.altKey)return;const k=e.key;if(k==="ArrowLeft"||k==="ArrowRight"){e.preventDefault();stop();step(k==="ArrowLeft"?-1:1)}else if(k==="+"||k==="=")zoomAt(w/2,h/2,1.6);else if(k==="-")zoomAt(w/2,h/2,1/1.6)});
function keyBar(){const q=$.key.clientWidth;if(!q)return;$.key.dataset.m=map;const K=scaleOf(map);let o="";
  if(map==="ptype"){const wd=(q-24)/4;[["rain","Rain"],["snow","Snow"],["sleet","Sleet"],["frzr","Freezing rain"]].forEach(([t,n],i)=>{const k=K.filter(x=>x[3]===t),x0=i*(wd+8);k.forEach((e,j)=>o+=`<rect x="${x0+j*wd/k.length}" width="${wd/k.length+.4}" height="15" fill="${e[2]}"/>`);o+=`<text x="${x0}" y="31">${n}</text>`})}
  else{const k=map==="t2m"?K.filter(e=>e[0]>=-30&&e[0]<110):K;let r=-99;k.forEach((e,j)=>o+=`<rect x="${j*q/k.length}" width="${q/k.length+.4}" height="15" fill="${e[2]}"/>`);
    k.forEach((e,j)=>{const x=j*q/k.length;if(x-r<34||x>q-30||(map==="t2m"&&e[0]%10)||(map==="snow"&&j&&e[0]%1))return;r=x;o+=`<text x="${x}" y="31">${scaleNo(map,e[0])}</text>`});o+=`<text x="${q}" y="31" text-anchor="end" class="im-v">${unitOf(map)}</text>`}
  $.key.innerHTML=`<svg width="${q}" height="36" role="img" aria-label="Color scale">${o}</svg>`}
function ui(){for(const b of $.maps.children)b.setAttribute("aria-pressed",b.dataset.m===map);for(const b of $.mods.children)b.setAttribute("aria-pressed",b.dataset.m===id);for(const i of $.lays.querySelectorAll("input"))i.checked=on.has(i.dataset.l);$.map.classList.toggle("dk",on.has("dark"));
  $.runs.replaceChildren(...tags().filter(t=>!none.has(id+t)).map(t=>{const o=el("option",{value:t,text:runName(t)});o.selected=t===tag;return o}));$.runs.parentElement.hidden=!run;hash()}
const hash=()=>{if(active)history.replaceState(null,"",`#interactive/${id}/${map}`)};
function pick(m){map=m;const keep=["county","dark"].filter(l=>on.has(l));on=new Set([...MAPS[m][4],...keep]);ui();refresh()}
for(const m in MAPS)$.maps.append(btn(MAPS[m][0],()=>pick(m),{"data-m":m}));
for(const[k,n]of MODELS)$.mods.append(btn(n,()=>{if(k!==id){picked=true;stop();const was=run&&R0()+f*36e5;id=k;tag=null;open(was)}},{"data-m":k}));
for(const l in LAYERS){const i=el("input",{type:"checkbox","data-l":l});i.onchange=()=>{i.checked?on.add(l):on.delete(l);ui();refresh()};$.lays.append(el("label",{class:"im-lay"},i,LAYERS[l][0]))}
for(const v in VIEWS)$.go.append(btn(v,()=>view(VIEWS[v])));
$.op.oninput=()=>{op=$.op.value/100;draw()};
$.runs.onchange=()=>{stop();const was=run&&R0()+f*36e5;tag=$.runs.value;open(was,true)};
$.q.oninput=()=>{const s=$.q.value.trim().toLowerCase();$.hits.textContent="";if(s.length<2)return;for(const p of places.filter(p=>p[1]!=="AK"&&p[1]!=="HI"&&(p[0]+", "+p[1]).toLowerCase().startsWith(s)).slice(0,5))$.hits.append(btn(p[0]+", "+p[1],()=>{$.hits.textContent="";$.q.value="";view([p[3]/100,p[2]/100,8]);setPin(p[3]/100,p[2]/100,p[0]+", "+p[1])}))};
$.q.onkeydown=e=>{if(e.key==="Enter")$.hits.firstChild?.click()};
new ResizeObserver(()=>{if(!active)return;size();keyBar();chart()}).observe($.root);new ResizeObserver(()=>{if(active)size()}).observe($.map);

// ---------------------------------------------------------------- open a model run, and follow new ones as they come in
const none=new Set();             // runs drawn before this map existed
let opening=0,seen="",picked=false;
async function open(when,asked){const n=++opening,mid=id;++want;msg("Loading the "+MODELS.find(m=>m[0]===id)[1]);let r=null;
  if(asked)r=await openRun(tag);
  else{let few=null;for(const t of tags()){const x=await openRun(t);if(n!==opening)return;if(!x){none.add(mid+t);continue}if(x.hours[x.hours.length-1]>=24){r=x;break}few=few||x}r=r||few}      // a run with less than a day in waits its turn
  if(n!==opening)return;
  if(!r){if(asked)none.add(mid+tag);run=null;V=null;ui();draw();$.h.textContent=MAPS[map][0];$.sub.textContent="";msg(copies().length?"No interactive maps saved for this run yet. New runs come in every 6 hours. Classic maps has every run.":"This model's maps aren't available right now. Try Classic maps.");return}
  run=r;tag=r.tag;seen=stamp();$.src.textContent=id==="gfs"?"NOAA GFS":"ECMWF open data (CC BY 4.0)";if(when!=null)f=Math.max(0,Math.round((when-R0())/36e5));ui();refresh();if(pin)chartData()}
const stamp=()=>copies().slice(0,4).map(c=>c.tag+c.v).join();
setInterval(async()=>{if(!active||document.hidden||!run||stamp()===seen)return;seen=stamp();const latest=tags().filter(t=>t>tag),mid=id,mine=opening;       // app.js keeps the model list fresh; this notices
  for(const t of latest){none.delete(mid+t);const x=await openRun(t);if(mid!==id||mine!==opening)return;if(x&&x.hours[x.hours.length-1]>=24&&!timer){const was=R0()+f*36e5;open(was);return}}
  const x=await openRun(tag);if(mid!==id||mine!==opening||!x||x.tag!==tag)return;if(x.hours.length>run.hours.length){run=x;ui();labels();preload(want)}},5000);
(async()=>{const j=n=>fetch("mapgeo/"+n+".json?v="+ver).then(r=>{if(!r.ok)throw Error(n);return r.json()});
  try{const b=await j("base");for(const k of["land","lakes","states","coast"])G[k]=path(b[k]);G.land.addPath(path(b.us));draw()}catch(e){console.error("borders",e)}
  try{places=await loadPlaces();draw()}catch(e){}
  try{const m=await j("more");G.counties=path(m.counties);G.ponds=path(m.ponds);draw()}catch(e){}})();
return{model:()=>picked?id:null,start(o={}){active=true;picked=false;$.root.hidden=false;if(!glOK){msg("This browser can't draw the interactive map. Update it, or use Classic maps.");return}
    if(o.model&&MODELS.some(m=>m[0]===o.model)&&o.model!==id){id=o.model;tag=null;run=null}
    const m=o.map&&(MAPS[o.map]?o.map:Object.keys(FROM).find(k=>FROM[k].test(o.map))||(/^(ptype|precip|refc)/.test(o.map)?"ptype":null));if(m&&m!==map){map=m;const keep=["county","dark"].filter(l=>on.has(l));on=new Set([...MAPS[m][4],...keep])}
    ui();size();keyBar();if(!run)open(o.when);else{if(o.when!=null)f=Math.max(0,Math.round((o.when-R0())/36e5));refresh()}},
  stop(){active=false;stop();cancelAnimationFrame(wt);hide();$.root.hidden=true;preload.k=null}}
}
})();
