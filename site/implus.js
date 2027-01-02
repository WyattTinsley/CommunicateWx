// The extra tools of the Models page's map, loaded when someone opens one (imap.js calls imPlus(K) once; K is the map's own parts).
// Each tool returns what the map should change while it is on (X in imap.js), or null when it can't start.
window.imPlus=K=>{"use strict";
const{$,el,btn,spec,say}=K,hrs=36e5,R=r=>Date.parse(r.run+"Z"),mode=(...k)=>$.mode.replaceChildren(...k.filter(Boolean)),
  close=()=>btn("×",()=>K.tool(""),{class:"im-x im-mx","aria-label":"Close this tool"}),
  pills=(label,items)=>el("div",{class:"im-seg",role:"group","aria-label":label},...items.map(([t,on,go])=>{const b=btn(t,go,{"aria-pressed":String(!!on)});return b})),
  field=(label,s)=>el("label",{class:"im-sl"},el("span",{text:label}),s),
  shortRun=t=>K.runName(t).replace(/ \w+,/,"");

// ------------------------------------------------------------------ 1. two models, one on each side of a line
async function cmp(o){
  let b=null,runs=new Map(),at=.5,cut=()=>K.PAD.l+(K.w-K.PAD.l-K.PAD.r)*at;const X={V2:null,cut:()=>Math.round(cut())};
  const list=()=>K.models().filter(m=>m.id!==K.id&&!m.tropical&&(m.params||[]).some(p=>p.id===K.map)),prefer=["ifs","gfs","gdps","icon","hrrr","aifs"];
  const line=el("div",{class:"im-cut"}),knob=btn("",()=>{},{class:"im-knob",role:"slider","aria-label":"Drag the line between the two models","aria-valuemin":"0","aria-valuemax":"100"}),tags=el("div",{class:"im-cuts"}),A=el("b"),B=el("b",{class:"b"});
  knob.innerHTML='<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 7l-5 5l5 5M16 7l5 5l-5 5"/></svg>';
  tags.append(A,B);line.append(tags,knob);$.map.append(line);
  const move=()=>{line.style.left=X.cut()+"px";knob.setAttribute("aria-valuenow",String(Math.round(at*100)))},set=v=>{at=Math.max(.03,Math.min(.97,v));move();K.draw()};
  knob.addEventListener("pointerdown",e=>{e.stopPropagation();e.preventDefault();knob.setPointerCapture(e.pointerId);const r=$.map.getBoundingClientRect(),go=q=>{set((q.clientX-r.left-K.PAD.l)/(K.w-K.PAD.l-K.PAD.r))},up=()=>{knob.removeEventListener("pointermove",go);knob.removeEventListener("pointerup",up);knob.removeEventListener("pointercancel",up)};
    knob.addEventListener("pointermove",go);knob.addEventListener("pointerup",up);knob.addEventListener("pointercancel",up)});
  for(const t of["click","pointerup"])knob.addEventListener(t,e=>e.stopPropagation());
  knob.addEventListener("keydown",e=>{const d={ArrowLeft:-.04,ArrowRight:.04}[e.key];if(d){e.preventDefault();e.stopPropagation();set(at+d)}});
  // the other model's run: the same start time when there is one that reaches this hour, else the newest that does
  const open=async(m,t)=>{const k=m+t;if(!runs.has(k))runs.set(k,K.openRun(t,m).catch(()=>null));const r=await runs.get(k);if(!r)runs.delete(k);return r};
  const near=(r,ms)=>{const x=(ms-R(r))/hrs,H=r.hours.filter(h=>spec(K.map).f.every(g=>r.at[h][g])&&Math.abs(h-x)<=3);return H.length?H.reduce((a,c)=>Math.abs(c-x)<Math.abs(a-x)?c:a):null};
  async function second(ms){let best=null;for(const t of[...new Set([K.tag,...K.tags(b)])].filter(t=>K.tags(b).includes(t)).slice(0,6)){const r=await open(b,t);if(!r)continue;const x=near(r,ms);if(x==null)continue;if(Math.abs(R(r)+x*hrs-ms)<1)return[r,x];best=best||[r,x]}return best}
  function box(){const L=list();if(!L.some(m=>m.id===b))b=(prefer.map(i=>L.find(m=>m.id===i)).find(Boolean)||L[0]||{}).id||null;
    const s=el("select",{"aria-label":"Right side"},...K.mgroups().map(g=>{const q=L.filter(x=>K.mgroup(x)===g.k).sort((a,c)=>K.mrank(a)-K.mrank(c));return q.length&&el("optgroup",{label:g.label},...q.map(m=>{const o=el("option",{value:m.id,text:K.nameOf(m.id)});o.selected=m.id===b;return o}))}).filter(Boolean));s.onchange=()=>{b=s.value;K.refresh()};
    mode(close(),field("Compare with (right side)",s),btn("Swap sides",()=>{const n=b;b=K.id;swap=true;K.setModel(n)},{class:"im-sndb"}))}
  let swap=false,last=null;if(o&&K.models().some(m=>m.id===o))b=o;if(!list().length){line.remove();say("No other model has this map.");return null}
  box();move();
  Object.assign(X,{link:()=>b||"",pick:()=>true,name:()=>K.title1(K.map),about:()=>`Left: ${A.textContent}. Right: ${B.textContent}. ${K.nameOf(K.id)} ${shortRun(K.tag)} run`,
    model:k=>{if(k===b&&!swap){b=K.id}swap=false;runs=new Map();return true},run(){box()},
    async build(v,r){box();v.B=null;if(!b)return v;const q=b,ms=R(r)+v.f*hrs,z=await second(ms);if(!z)return v;const[r2,x]=z,g=Object.keys(v.g).filter(k=>r2.at[x][k]);v.B={map:v.map,f:x,tag:r2.tag,id:q,g:await K.need(x,g,r2),off:Math.round((R(r2)+x*hrs-ms)/hrs)};return v},
    done(v){X.V2=v.B;last=v;move()},
    title(){const B2=X.V2,m=K.V.map;$.h.textContent=K.title1(m);$.sub.textContent=B2&&B2.tag===K.V.tag?`Both from the ${K.runName(K.V.tag)} run`:`${K.nameOf(K.V.id)} ${shortRun(K.V.tag)}`+(B2?`, ${K.nameOf(B2.id)} ${shortRun(B2.tag)}`:"");
      A.textContent=K.nameOf(K.V.id);B.textContent=B2?K.nameOf(B2.id)+(B2.off?`, ${Math.abs(B2.off)} h ${B2.off>0?"later":"earlier"}`:""):b?K.nameOf(b)+" has no map at this hour":""},
    off(){line.remove()}});
  if(!X.V2)X.V2={g:null};new ResizeObserver(()=>{if(line.isConnected)move()}).observe($.map);new MutationObserver(()=>{if(line.isConnected){K.draw();requestAnimationFrame(move)}}).observe($.root,{attributes:true,attributeFilter:["class"]});return X}

// ------------------------------------------------------------------ 2. what the run on screen changed from an earlier one
const TOTAL=/^(snow_tot|snow_kuch|snow_ai|qpf_tot|frzr_tot|ice_tot|sleet_tot)$/,MORE=["#cde2f7","#8cbef0","#4a8cdc","#1e5ab9","#0c2d78"],LESS=["#f7dcbe","#f0b478","#e0823c","#be5519","#823210"],WARM=["#fbd5cd","#f3a08f","#e2604f","#bd2c2c","#7d1020"];
function steps(m){const u=(K.P(m)||{}).units;if(u==="in")return K.isSnow(m)?[1,2,4,6,12]:/^frzr/.test(m)?[.02,.05,.1,.25,.5]:[.1,.25,.5,1,2];if(u==="°F")return[2,5,10,15,25];if(u==="hPa")return[2,4,8,12,20];if(u==="mph")return[5,10,15,20,30];if(/^z\d|^h_z/.test(m)||u==="dam")return[3,6,12,18,24];
  const k=K.keyOf(m),a=k.length?k[k.length-1][0]-k[0][0]:10;return[.02,.05,.1,.2,.4].map(q=>{const x=a*q,p=10**Math.floor(Math.log10(x));return Math.max(1,Math.round(x/p))*p})}
async function chg(o){
  const able=m=>{const s=spec(m);return!/^(ptype|sim)/.test(m)&&s.f.length===1&&!K.isDiff(m)&&K.canShow(m)},want=()=>able(K.map)?K.map:["snow_tot","qpf_tot","t2m","z500"].find(able);
  if(!want()){say("This model has no map that can be compared run to run.");return null}
  let old=o||null,runs=new Map(),note="";const others=()=>K.tags().filter(t=>t<K.tag);
  const X={pick:m=>{if(able(m))return true;say("This map can't be compared with an earlier run. Pick a total, a temperature or a pressure map.");return false},model:()=>true,link:()=>old||""};
  const open=t=>{if(!runs.has(t))runs.set(t,K.openRun(t).catch(()=>null));return runs.get(t)};
  function box(){const L=others();if(!L.includes(old))old=L[0]||null;const go=t=>()=>{old=t;box();K.refresh()};
    let c;if(!L.length)c=el("p",{class:"im-more",text:"There is no earlier run saved to compare with. Pick a newer run."});else if(L.length<=4)c=pills("Earlier run",L.map(t=>[shortRun(t).split(" ")[0],t===old,go(t)]));else{c=el("select",{"aria-label":"Earlier run"},...L.map(t=>{const x=el("option",{value:t,text:shortRun(t)});x.selected=t===old;return x}));c.onchange=()=>go(c.value)()}
    mode(close(),el("span",{class:"im-ml",text:"Compare with the run from"}),c,note&&el("p",{class:"im-more",text:note}))}
  // new minus old, point by point. Totals start at different times, so what the older run had before the newer one began is taken off.
  function minus(a,b,b0){const n=a.v.length,v=new Uint16Array(n),st=Math.max(a.st,b.st),off=-32000*st,same=q=>!q||q.W===a.W&&q.H===a.H&&Math.abs(q.west-a.west)<1e-3&&Math.abs(q.north-a.north)<1e-3;if(!same(b)||!same(b0))throw Error("grids differ");
    for(let i=0;i<n;i++){const p=a.v[i],q=b.v[i],z=b0?b0.v[i]:0;if(p===65535||q===65535||b0&&z===65535){v[i]=65535;continue}const old=q*b.st+b.off-(b0?z*b0.st+b0.off:0),d=p*a.st+a.off-(b0?Math.max(0,old):old);v[i]=Math.max(0,Math.min(65534,Math.round((d-off)/st)))}
    let nh=null;if(a.nh&&b.nh&&(!b0||b0.nh))try{const H=Math.min(a.nh.H,b.nh.H,b0?b0.nh.H:1e9),cut=q=>q.H===H?q:{...q,H,v:q.v.subarray(0,H*q.W)};nh=minus(cut(a.nh),cut(b.nh),b0&&cut(b0.nh))}catch(e){}return{W:a.W,H:a.H,west:a.west,north:a.north,dx:a.dx,dy:a.dy,off,st,v,t:null,nh}}      // (nh: the rest of the world, as far south as both runs have it)
  const unit=(m,v)=>{const u=(K.P(m)||{}).units;if(u==="°F")return K.met?[v*5/9,"°"]:[v,"°"];const[x,q]=K.inUnits(m,v),z=K.inUnits(m,0)[0];return[x-z,q[0]==="°"?"°":q?" "+q:""]};
  const words=m=>(v,short)=>{const[x,u]=unit(m,v),a=Math.abs(x),S=steps(m)[0];if(short&&Math.abs(v)<S)return"";const n=+a.toFixed(a<1&&Math.abs(unit(m,S)[0])<1?2:a<10&&Math.abs(unit(m,S)[0])<2?1:0);return n===0?short?"":"No change":(x>0?"+":"-")+n+(short?u==="°"?u:"":u)};
  const cache=new Map();
  Object.assign(X,{run(){runs=new Map();cache.clear();box()},
    async build(v,r){note="";const m=v.map,g=spec(m).f[0],k=[r.id,r.tag,old,m,v.f,(v.g[g]&&v.g[g].nh||{}).H].join(),fail=t=>{note=t;v.g={...v.g,[g]:undefined};v.diff=1e9;v.key=null;box();return v};
      if(!old)return fail("");if(!cache.has(k)){const p=await open(old);if(!p)return fail("That run did not load.");const h=(R(r)-R(p))/hrs,x=v.f+h,tot=TOTAL.test(m);
        if(!(p.at[x]&&p.at[x][g]))return fail("The earlier run has no map for this hour. Try another hour or run.");if(tot&&!(p.at[h]&&p.at[h][g]))return fail("These two runs can't be compared for totals. Try another run.");
        const[b,b0]=await Promise.all([K.need(x,[g],p),tot?K.need(h,[g],p):null]);cache.set(k,minus(v.g[g],b[g],b0&&b0[g]));if(cache.size>24)cache.delete(cache.keys().next().value)}
      const S=steps(m),up=(K.P(m)||{}).units==="°F"?WARM:MORE,dn=up===WARM?MORE:LESS,e=q=>{const[x,u]=unit(m,q);return+Math.abs(x).toFixed(Math.abs(x)<1?2:Math.abs(x)<10?1:0)+u};
      v.g={...v.g,[g]:cache.get(k)};v.diff=S[0];v.key=keys(m,S,up,dn);v.say=words(m);v.ends=up===WARM?[e(S[4])+" colder",e(S[4])+" warmer"]:/^(hPa|dam|ft)$/.test((K.P(m)||{}).units)||/^z\d/.test(m)?[e(S[4])+" lower",e(S[4])+" higher"]:[e(S[4])+" less",e(S[4])+" more"];return v},
    title(){$.h.textContent=K.title1(K.V.map)+", Change";$.sub.textContent=old?`${K.nameOf(K.id)}, ${K.runName(K.tag)} minus ${shortRun(old)}`:K.nameOf(K.id)},name:()=>K.title1(K.V.map)+", Change",about:()=>`${K.nameOf(K.id)}, ${K.runName(K.tag)} run minus the ${shortRun(old)} run`});
  const KS=new Map(),keys=(m,S,up,dn)=>{if(!KS.has(m))KS.set(m,[[-1e8,"",dn[4]],...[4,3,2,1].map(i=>[-S[i],"",dn[i-1]]),[-S[0],"","#ffffff"],...S.map((x,i)=>[x,"",up[i]])]);return KS.get(m)};
  box();const m=want();if(m!==K.map){K.pick(m)}return X}

// ------------------------------------------------------------------ 3. every ensemble member's lows and their paths
const LOWS={gefs:"GEFS",eps:"Euro ensemble"},store="https://maps.communicatewx.com/lows/",files=new Map();
const getLows=(m,t)=>{const k=m+"/"+t;if(!files.has(k))files.set(k,fetch(`${store}${k}.json`).then(r=>r.ok?r.json():null).catch(()=>null).then(j=>{if(!j)files.delete(k);return j}));return files.get(k)};
async function low(o){
  if(K.area){say("Low tracks are for North America.");return null}
  let m=LOWS[o]?o:LOWS[K.id]?K.id:"gefs",D=null,paths=true;const X={plain:true,model:k=>!!LOWS[k],pick:()=>false,link:()=>K.id};
  if(K.id!==m){K.setModel(m);for(let i=0;i<80&&!(K.tag&&K.run&&K.run.id===m);i++)await new Promise(r=>setTimeout(r,150));if(K.id!==m||!K.tag)return null}
  const load=async()=>{D=await getLows(K.id,K.tag)};await load();
  if(!D){for(const t of K.tags().slice(1,4))if(await getLows(K.id,t)){$.runs.value=t;if($.runs.value===t){$.runs.onchange();setTimeout(()=>K.tool("low"),1200)}return null}say("The low tracks aren't in for this run yet. They come about 6 hours after the run starts.");return null}
  const idx=()=>{const H=D.hours;return past()?-9:H.reduce((a,h,i)=>Math.abs(h-K.f)<Math.abs(H[a]-K.f)?i:a,0)};
  // [lat, lon, mb] of a track at step i
  const past=()=>K.f>D.hours[D.hours.length-1]+3,spot=(t,i)=>{if(i<0)return null;const q=(i-t[0])*3+1;return i>=t[0]&&q<t.length?[t[q]/10,t[q+1]/10,t[q+2]]:null};
  function box(){const i=idx();let n=0,deep=[1e4];D.m.forEach(T=>{const L=T.map(t=>spot(t,i)).filter(Boolean).filter(q=>{const[x,y]=K.px(q[1],q[0]);return x>K.PAD.l&&x<K.w-K.PAD.r&&y>0&&y<K.h-K.PAD.b});if(L.length)n++;for(const q of L)if(q[2]<deep[0])deep=[q[2]]});
    mode(close(),el("p",{class:"im-more im-lowt",text:past()?`Low tracks stop at day ${Math.round(D.hours[D.hours.length-1]/24)}. Pick an earlier hour.`:n?`${n} of ${D.n} members have a low in view. Deepest: ${deep[0]} mb.`:"No lows in view at this hour."}),btn(paths?"Hide the paths":"Show the paths",()=>{paths=!paths;box();K.draw()},{class:"im-sndb"}))}
  let bt=0;Object.assign(X,{async run(){D=null;await load();if(!D)say("The low tracks aren't in for this run yet.");else box();K.draw()},done(){if(D)box()},
    title(){$.h.textContent="Low Tracks";$.sub.textContent=`${LOWS[K.id]||K.nameOf(K.id)}, all ${D?D.n:""} members, ${K.runName(K.tag)} run`},name:()=>"Low Tracks",about:()=>`${LOWS[K.id]}, every member's lows, ${K.runName(K.tag)} run`,
    over(c){if(!D)return;clearTimeout(bt);bt=setTimeout(()=>{if(K.X===X&&D)box()},200);const i=idx(),dk=K.on.has("dark"),wide=K.S.k/360;c.lineJoin="round";c.lineCap="round";const P=[];
      for(const T of D.m)for(const t of T){const q=spot(t,i);if(!q)continue;const[x,y]=K.px(q[1],q[0]);if(x<-200||y<-200||x>K.w+200||y>K.h+200)continue;P.push([x,y,q[2]]);
        if(paths){c.beginPath();for(let j=Math.max(t[0],i-4);j<=i+4;j++){const z=spot(t,j);if(!z)break;const p=K.px(z[1],z[0]);j===Math.max(t[0],i-4)?c.moveTo(...p):c.lineTo(...p)}c.strokeStyle=dk?"rgba(255,140,130,.5)":"rgba(192,57,43,.42)";c.lineWidth=1.8;c.stroke()}}
      c.textAlign="center";c.textBaseline="middle";const put=(s,x,y,f,col)=>{c.font=f;c.lineWidth=4;c.strokeStyle=dk?"#0a121d":"#fff";c.strokeText(s,x,y);c.fillStyle=col;c.fillText(s,x,y)};P.sort((a,b)=>b[2]-a[2]);const T2=[];
      for(const[x,y,mb]of P){put("L",x,y,"700 26px Barlow,Arial,sans-serif",dk?"#ff7b7b":"#d3121b");if((wide>9||P.length<60)&&!T2.some(q=>Math.abs(q[0]-x)<32&&Math.abs(q[1]-y)<15)&&T2.push([x,y]))put(String(mb),x,y+19,"700 13px Barlow,Arial,sans-serif",dk?"#fff":"#10233a")}}});
  box();return X}

// ------------------------------------------------------------------ every ensemble member's total snow: all of them side by side, or one on the map
const memName=nm=>/[A-Z]/.test(nm)?nm:/^(0|c00|000)$/.test(nm)?"Control":"Member "+(String(nm).replace(/^p?0*/,"")||"0");
async function mem(o){
  const SH={snow_mem:["Total Snowfall (10:1)","Total snowfall, member by member"],mem24:["Past 24 Hours","Rain and snow in the past 24 hours, member by member"],stories:["Three Ways It Could Go","Rain and melted snow in 6 hours"]},M_=SH[K.map]&&K.map!=="snow_mem"&&K.canShow(K.map)?K.map:"snow_mem",G_="x_"+M_,story=M_==="stories",able=()=>K.canShow(M_);if(K.area){say("Member maps are for North America.");return null}
  if(!able()){const L=["gefs","eps","geps","aigefs","aifsens","reps"].filter(k=>k!==K.id&&K.entry(k)&&(K.entry(k).params||[]).some(p=>p.id===M_));
    for(const k of L.slice(0,3)){K.setModel(k);for(let i=0;i<80&&!(K.tag&&K.run&&K.run.id===k);i++)await new Promise(r=>setTimeout(r,150));if(able())break}
    if(!able()){say("The maps of each member didn't load. Try again in a few minutes.");return null}}
  const names=()=>{const p=K.P(M_)||{},n=p.names||p.mem||[];if(Array.isArray(n))return n;const k=Object.keys(n).map(Number).sort((a,b)=>a-b);return n[k.filter(x=>x<=K.f).pop()??k[0]]||[]};let one=o&&names().includes(o)?names().indexOf(o):-1,all=null;K.setMap(M_);
  if(!K.hoursOf().includes(K.f)){const H=K.hoursOf();K.f=H.find(x=>x>K.f)||H[H.length-1]}
  const cv=el("canvas"),host=el("div",{class:"im-memg",tabindex:"0",role:"img","aria-label":SH[M_][0]+", every member. Pick one from the list to see it big."},cv),X={grid:true};host.hidden=true;$.map.append(host);
  for(const t of["pointerdown","pointermove","pointerup","wheel","dblclick"])host.addEventListener(t,e=>e.stopPropagation());
  const cut=(G,i)=>{const n=names().length||1,h=G.H/n;return h%1?G:{...G,H:h,v:G.v.subarray(i*h*G.W,(i+1)*h*G.W),t:G.t?G.t.subarray(i*h*G.W,(i+1)*h*G.W):null}},go=i=>{one=i;K.refresh()};
  function box(){const N=names(),s=el("select",{"aria-label":"Member"},...[[story?"All four":"All members",-1],...N.map((n,i)=>[memName(n),i])].map(([t,v])=>{const q=el("option",{value:v,text:t});q.selected=v===one;return q}));s.onchange=()=>go(+s.value);
    mode(close(),field(SH[M_][1],s),el("div",{class:"im-seg"},btn("Previous",()=>go(one<0?N.length-1:one-1)),btn("Next",()=>go(one>=N.length-1?-1:one+1))),one<0&&el("p",{class:"im-more",text:story?"Members that look alike over these days are one storyline, drawn from its most typical member. The percentage counts members; it is not the odds.":"Pick any small map to see it big."}))}
  // The small maps: as many side by side as fit, never narrower than 150 px
  // Pressure lines on a small map: every st mb, straight through each square of the numbers
  function lines(y,g,z,m0,st,d){y.setTransform(1,0,0,1,0,0);y.beginPath();const X=j=>(K.mx(g.west+j*g.dx)-K.mx(B[0]))*1e3*z,Y=i=>(K.my(g.north-i*g.dy)-m0)*1e3*z,xs=Array.from({length:g.W},(_,j)=>X(j)),ys=Array.from({length:g.H},(_,i)=>Y(i));
    for(let i=0;i<g.H-1;i++)for(let j=0;j<g.W-1;j++){const e=i*g.W+j,q=[g.v[e],g.v[e+1],g.v[e+g.W+1],g.v[e+g.W]];if(q.includes(65535))continue;const v=q.map(a=>a*g.st+g.off+.01),P=[[xs[j],ys[i]],[xs[j+1],ys[i]],[xs[j+1],ys[i+1]],[xs[j],ys[i+1]]];
      for(let c=Math.ceil(Math.min(...v)/st)*st;c<Math.max(...v);c+=st){const o=[];for(let k=0;k<4;k++){const a=v[k],b=v[(k+1)%4];if(a<c!==b<c){const t=(c-a)/(b-a),A=P[k],C=P[(k+1)%4];o.push([A[0]+(C[0]-A[0])*t,A[1]+(C[1]-A[1])*t])}}for(let k=0;k+1<o.length;k+=2){y.moveTo(...o[k]);y.lineTo(...o[k+1])}}}
    y.strokeStyle=K.on.has("dark")?"rgba(255,255,255,.85)":"rgba(10,20,34,.8)";y.lineWidth=(story?1.1:.6)*d;y.stroke()}
  let L=null,press=null;const B=[-126,-66,23.5,50.5];
  function sheet(){if(one>=0||!all)return;const P=K.PAD,ph=innerWidth<=820;Object.assign(host.style,{left:P.l+(ph?0:8)+"px",right:(ph?54:P.r)+"px",top:P.t+(ph?0:12)+"px",bottom:P.b+(ph?20:8)+"px"});const W=host.clientWidth-20,H=host.clientHeight-20,N=names(),n=N.length;if(W<100||!n)return;
    const asp=(K.my(B[2])-K.my(B[3]))/(K.mx(B[1])-K.mx(B[0])),top=story?24:16;let c=1;for(c=1;c<(story?ph?1:2:12)&&(Math.ceil(n/c)*(W/c*asp+top)>H)&&W/(c+1)>=140;c++);
    const q=W/c,a=q*asp+top,d=K.dpr,x=cv.getContext("2d"),dk=K.on.has("dark");L={c,q,a};cv.width=Math.round(W*d);cv.height=Math.round(Math.ceil(n/c)*a*d);cv.style.width=W+"px";cv.style.height=Math.ceil(n/c)*a+"px";
    const KY=K.keyOf(M_).map(k=>[k[0],[1,3,5].map(i=>parseInt(k[2].slice(i,i+2),16)),k[3]]),by=["rain","rain","snow","sleet","frzr"].map(t=>KY.filter(k=>!k[2]||k[2]===t)),w=Math.round((q-6)*d),h=Math.round((a-top)*d),G0=K.geo(),z=w/((K.mx(B[1])-K.mx(B[0]))*1e3);
    const xs=Array.from({length:w},(_,i)=>B[0]+(B[1]-B[0])*(i+.5)/w),m0=K.my(B[3]),ys=Array.from({length:h},(_,j)=>Math.atan(Math.exp((.5-(m0+j/z/1e3))*2*Math.PI))*360/Math.PI-90);
    x.fillStyle=dk?"#0a121d":"#eef3f8";x.fillRect(0,0,cv.width,cv.height);
    const t=document.createElement("canvas");t.width=w;t.height=h;const y=t.getContext("2d"),land=(clip)=>{y.setTransform(z,0,0,z,-K.mx(B[0])*1e3*z,-m0*1e3*z);if(!clip){y.fillStyle=dk?"#1a2735":"#fff";y.fill(G0.land);return}y.strokeStyle=dk?"rgba(255,255,255,.6)":"rgba(16,35,58,.65)";y.lineWidth=.7*d/z;y.stroke(G0.states);y.stroke(G0.coast)};
    N.forEach((nm,i)=>{const g=cut(all,i),im=y.createImageData(w,h),p=im.data;let ok=false;
      for(let j=0,e=0;j<h;j++){const gy=(g.north-ys[j])/g.dy,r=Math.floor(gy),fy=gy-r;for(let k=0;k<w;k++,e+=4){const gx=(xs[k]-g.west)/g.dx,s=Math.floor(gx),fx=gx-s;if(r<0||s<0||r>=g.H-1||s>=g.W-1)continue;const b=r*g.W+s,A=g.v[b],C=g.v[b+1],D=g.v[b+g.W],E=g.v[b+g.W+1];if(A===65535||C===65535||D===65535||E===65535)continue;ok=true;
        const v=((A*(1-fx)+C*fx)*(1-fy)+(D*(1-fx)+E*fx)*fy)*g.st+g.off;let u=null;for(const K2 of by[g.t?g.t[b+(fy>.5?g.W:0)+(fx>.5?1:0)]:0]){if(v<K2[0])break;u=K2[1]}if(u){p[e]=u[0];p[e+1]=u[1];p[e+2]=u[2];p[e+3]=235}}}
      y.setTransform(1,0,0,1,0,0);y.fillStyle=dk?"#0a121d":"#cfdce8";y.fillRect(0,0,w,h);if(G0.land)land();const c2=sheet.t=sheet.t||document.createElement("canvas");c2.width=w;c2.height=h;c2.getContext("2d").putImageData(im,0,0);y.setTransform(1,0,0,1,0,0);y.drawImage(c2,0,0);if(G0.states)land(true);if(press)lines(y,cut(press,i),z,m0,story?4:8,d);
      const X0=Math.round(i%c*q*d),Y0=Math.round(Math.floor(i/c)*a*d);x.drawImage(t,X0,Y0+top*d);x.fillStyle=dk?"#f4f8fc":"#10233a";x.font=`600 ${12.5*d}px Barlow,Arial,sans-serif`;x.textBaseline="middle";const fm=K.famOf(nm);if(fm){x.beginPath();x.arc(X0+6*d,Y0+top*d/2,4*d,0,7);x.fillStyle=fm[1];x.fill();x.fillStyle=dk?"#f4f8fc":"#10233a"}x.fillText(memName(nm)+(ok?"":", no data"),X0+(fm?13:2)*d,Y0+top*d/2)})}
  cv.onclick=e=>{if(!L)return;const i=Math.floor(e.offsetY/L.a)*L.c+Math.floor(e.offsetX/L.q);if(i<names().length)go(i)};
  const ro=new ResizeObserver(()=>{if(X.on)sheet()});ro.observe($.map);
  Object.assign(X,{pick:m=>m===M_,model:k=>((K.entry(k)||{}).params||[]).some(p=>p.id===M_),link:()=>one<0?"":names()[one],run(){if(!able()){K.tool("");return}if(one>=names().length)one=-1;box()},sheet:()=>one<0&&all?cv:null,part:g=>g[G_]?{...g,[G_]:cut(g[G_],Math.max(0,one)),...(M_!=="snow_mem"&&{g_msl:g[G_+"_p"]?cut(g[G_+"_p"],Math.max(0,one)):null})}:g,
    async build(v){if(v.map===M_&&v.g[G_]){v.all=v.g[G_];v.press=v.g[G_+"_p"];v.g=X.part(v.g)}return v},
    done(v){all=v.all||null;press=v.press||null;X.on=true;host.hidden=one>=0||!all;box();requestAnimationFrame(sheet)},
    title(){$.h.textContent=X.name();$.sub.textContent=X.about()},name:()=>SH[M_][0]+(one<0?story?"":", Every Member":", "+memName(names()[one])),about:()=>`${K.nameOf(K.id).replace(/ Mean$/,"")}, ${K.runName(K.tag)} run`,
    off(){X.on=false;ro.disconnect();host.remove()}});
  box();return X}

// ------------------------------------------------------------------ the northern hemisphere seen from above the pole, North America at the bottom
async function pole(){
  if(!K.run||!K.run.nh){say("This run has no numbers around the hemisphere yet.");return null}
  K.farOn();const cv=el("canvas"),tip=el("div",{class:"im-tip",hidden:""}),host=el("div",{class:"im-memg im-pole",role:"img","aria-label":"The northern hemisphere seen from above the pole. Move over it or tap it for values."},cv,tip),X={pole:true};host.hidden=true;$.map.append(host);
  for(const t of["pointerdown","pointermove","pointerup","wheel","dblclick"])host.addEventListener(t,e=>e.stopPropagation());
  const LO=-100,S0=12,D2=Math.PI/180,rad=la=>Math.tan((90-la)*D2/2)/Math.tan((90-S0)*D2/2),to=(lo,la)=>{const r=rad(la),a=(lo-LO)*D2;return[r*Math.sin(a),r*Math.cos(a)]},back=(x,y)=>[((Math.atan2(x,y)/D2+LO+180)%360+360)%360-180,90-2*Math.atan(Math.hypot(x,y)*Math.tan((90-S0)*D2/2))/D2];
  let V=null,at=null,geo=null,table=null;const LN={h_z500:6,l_z700:3,m_z850:3};
  const shape=p=>{const o=new Path2D();for(const l of p.raw){let x=l[0],y=l[1],out=true;const pts=[[x,y]];for(let i=2;i<l.length;i+=2){x+=l[i];y+=l[i+1];pts.push([x,y])}if(pts.every(q=>q[1]<S0*1e3))continue;pts.forEach((q,i)=>o[i?"lineTo":"moveTo"](...to(q[0]/1e3,Math.max(-30,q[1]/1e3))))}return o};
  // what each dot of the disc looks at; kept until the size changes
  function disc(n){if(table&&table.n===n)return table;const lo=new Float32Array(n*n).fill(999),la=new Float32Array(n*n);for(let j=0;j<n;j++)for(let i=0;i<n;i++){const x=(i+.5)*2/n-1,y=(j+.5)*2/n-1;if(x*x+y*y<1)[lo[j*n+i],la[j*n+i]]=back(x,y)}return table={n,lo,la}}
  const nhOf=g=>g&&(g.nh||(g.dx*(g.W-1)>350?g:null));
  function iso(c,g,st,R,lab){const k=Math.max(1,Math.round(1/g.dx)),W=Math.floor((g.W-1)/k)+1,H=Math.floor((g.H-1)/k)+1,P=[],T=[],N=[];for(let i=0;i<H;i++){const la=g.north-i*k*g.dy;for(let j=0;j<W;j++){const q=g.v[i*k*g.W+j*k];T.push(q===65535?NaN:q*g.st+g.off+.003);P.push(to(g.west+j*k*g.dx,la))}}
    c.beginPath();for(let i=0;i<H-1&&g.north-i*k*g.dy>S0;i++)for(let j=0;j<W-1;j++){const e=i*W+j,I=[e,e+1,e+W+1,e+W],v=I.map(q=>T[q]),a=Math.min(...v),b=Math.max(...v);if(!(b>a))continue;for(let L=Math.ceil(a/st)*st;L<b;L+=st){const o=[];for(let q=0;q<4;q++){const A=v[q],B=v[(q+1)%4];if(A<L!==B<L){const t=(L-A)/(B-A),p=P[I[q]],z=P[I[(q+1)%4]];o.push([p[0]+(z[0]-p[0])*t,p[1]+(z[1]-p[1])*t])}}for(let q=0;q+1<o.length;q+=2){c.moveTo(...o[q]);c.lineTo(...o[q+1])}if(o.length&&lab&&!N.some(z=>Math.hypot(z[0]-o[0][0],z[1]-o[0][1])<.26)&&Math.hypot(...o[0])<.93&&(i*7+j*3)%11===0)N.push([...o[0],L])}}
    c.stroke();return N}
  function paint(c,v,W,H,d){const n=Math.round(Math.min(W,H)*.97/2)*2,cx=W/2,cy=H/2,dk=K.on.has("dark"),x=c.getContext("2d"),s=K.spec(v.map),G0=K.geo().hemi;c.width=W;c.height=H;x.fillStyle=dk?"#0a121d":"#eef3f8";x.fillRect(0,0,W,H);
    if(G0&&!geo)geo={land:shape(G0.land),lakes:shape(G0.lakes),borders:shape(G0.borders)};
    const unit=()=>x.setTransform(n/2,0,0,n/2,cx,cy),sea=dk?"#0a121d":"#cfdce8";x.save();unit();x.beginPath();x.arc(0,0,1,0,7);x.fillStyle=sea;x.fill();x.clip();if(geo){x.fillStyle=dk?"#1a2735":"#fbfbf9";x.fill(geo.land);x.fillStyle=sea;x.fill(geo.lakes)}
    const g=nhOf(v.g[s.f[0]]),g2=s.f[1]?nhOf(v.g[s.f[1]]):null;
    if(g&&(!s.f[1]||g2)){const m=Math.min(n,900),T=disc(m),t=document.createElement("canvas");t.width=t.height=m;const y=t.getContext("2d"),im=y.createImageData(m,m),p=im.data,KY=K.keyOf(v.map).map(k=>[k[0],[1,3,5].map(i=>parseInt(k[2].slice(i,i+2),16)),k[3]]),by=["rain","rain","snow","sleet","frzr"].map(t=>KY.filter(k=>!k[2]||k[2]===t)),low=KY.length&&(KY[0][0]<=0||KY[0][0]>=200),
        bil=(g,lo,la)=>{const gx=(((lo-g.west)%360)+360)%360/g.dx,gy=(g.north-la)/g.dy,j=Math.min(g.W-2,Math.floor(gx)),i=Math.floor(gy);if(i<0||i>g.H-2)return NaN;const a=gx-j,b=gy-i,e=i*g.W+j,A=g.v[e],B=g.v[e+1],C=g.v[e+g.W],D=g.v[e+g.W+1];if(A===65535||B===65535||C===65535||D===65535)return NaN;at=e+(b>.5?g.W:0)+(a>.5?1:0);return((A*(1-a)+B*a)*(1-b)+(C*(1-a)+D*a)*b)*g.st+g.off};
      for(let q=0,e=0;q<m*m;q++,e+=4){const lo=T.lo[q];if(lo>900)continue;let z=bil(g,lo,T.la[q]);const k=by[g.t?g.t[at]:0];if(g2)z=Math.hypot(z,bil(g2,lo,T.la[q]))*s.k;if(z!==z)continue;let u=low&&!g.t&&k[0]&&z<k[0][0]?k[0][1]:null;if(!u){let a=0,b=k.length;while(a<b){const c=a+b>>1;if(z<k[c][0])b=c;else a=c+1}u=a?k[a-1][1]:null}if(u){p[e]=u[0];p[e+1]=u[1];p[e+2]=u[2];p[e+3]=225}}
      y.putImageData(im,0,0);x.setTransform(1,0,0,1,0,0);x.drawImage(t,cx-n/2,cy-n/2,n,n);unit()}
    if(geo){x.strokeStyle=dk?"rgba(255,255,255,.6)":"rgba(16,35,58,.7)";x.lineWidth=1.9*d/n;x.stroke(geo.land);x.lineWidth=1.2*d/n;x.stroke(geo.borders)}
    const L=[];x.lineWidth=2.4*d/n;x.strokeStyle=dk?"rgba(235,242,250,.9)":"rgba(20,30,44,.85)";const ln=(l,id,st)=>{const q=K.on.has(l)&&nhOf(v.g[id]);if(q)L.push(...iso(x,q,st,n/2,true))};ln("press","g_msl",4);ln("hgt",s.h,LN[s.h]||6);x.restore();
    x.setTransform(1,0,0,1,cx,cy);x.textAlign="center";x.textBaseline="middle";x.lineJoin="round";const put=(t,a,b,z,w,col)=>{x.font=`${w} ${z*d}px Barlow,Arial,sans-serif`;x.lineWidth=3*d;x.strokeStyle=dk?"#0a121d":"#fff";x.strokeText(t,a,b);x.fillStyle=col;x.fillText(t,a,b)};
        const Q=[],P=K.on.has("hl")&&nhOf(v.g.g_msl);if(P)for(const[i,j,t,mb]of[...K.extremes(P)].sort((a,b)=>Math.abs(b[3]-1013)-Math.abs(a[3]-1013))){const la=P.north-j*P.dy;if(la<22||la>87||(t>0?mb<=1002:mb>=1020))continue;const[a,b]=to(P.west+i*P.dx,la).map(q=>q*n/2),hi=t>0;if(Q.some(q=>Math.hypot(q[0]-a,q[1]-b)<30*d))continue;Q.push([a,b]);put(hi?"H":"L",a,b,18,700,hi?dk?"#7ab4ff":"#1c4bb0":dk?"#ff7b7b":"#c0141c");put(Math.round(mb),a,b+13*d,10,600,dk?"#fff":"#10233a")}
    for(const[a,b,t]of L)if(!Q.some(q=>Math.hypot(q[0]-a*n/2,q[1]-b*n/2)<26*d))put(Math.round(t),a*n/2,b*n/2,10.5,600,dk?"#e6eef6":"#17263a");
    x.beginPath();x.arc(0,0,n/2,0,7);x.lineWidth=1.5*d;x.strokeStyle=dk?"#3a4d63":"#8fa3b8";x.stroke();return n}
  let size=null;function sheet(){if(!V)return;const P=K.PAD,ph=innerWidth<=820;Object.assign(host.style,{left:P.l+(ph?0:8)+"px",right:(ph?54:P.r)+"px",top:P.t+(ph?0:12)+"px",bottom:P.b+(ph?20:8)+"px"});const W=host.clientWidth-20,H=host.clientHeight-20,d=K.dpr;if(W<80||H<80)return;const n=paint(cv,V,Math.round(W*d),Math.round(H*d),d);cv.style.width=W+"px";cv.style.height=H+"px";size=[W,H,n/d]}
  const look=e=>{if(!V||!size)return;const r=cv.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,u=(x-size[0]/2)*2/size[2],q=(y-size[1]/2)*2/size[2];if(Math.hypot(u,q)>=1){tip.hidden=true;return}const[lo,la]=back(u,q),D=Object.fromEntries(Object.entries(V.g).map(([k,g])=>[k,nhOf(g)])),v=K.val(D,V.map,lo,la,V);tip.hidden=v==null;if(v==null)return;
    tip.replaceChildren(el("b",{text:K.show(V.map,D,v,lo,la)}),el("div",{text:`${Math.round(la)}°N, ${Math.abs(Math.round(lo))}°${lo<0?"W":"E"}`}));tip.style.left=Math.min(size[0]-110,x+18)+"px";tip.style.top=Math.max(4,y-30)+"px"};
  cv.onpointermove=cv.onpointerdown=look;cv.onpointerleave=()=>tip.hidden=true;
  const ro=new ResizeObserver(()=>{if(X.on)sheet()});ro.observe($.map);
  Object.assign(X,{pick:()=>true,model:k=>K.goesFar(k),link:()=>"",sheet:()=>cv,done(v){V=v;X.on=true;host.hidden=false;tip.hidden=true;mode(close(),el("p",{class:"im-more im-pn",text:nhOf(v.g[K.spec(v.map).f[0]])?"Seen from above the North Pole, with North America at the bottom.":K.run.nh&&!K.run.nh.at[v.f]?"This run has no hemisphere maps for this hour. Newer runs have them all.":"This map isn't made around the whole hemisphere. Pick another one."}));requestAnimationFrame(sheet)},
    shot(v,W,H){const c=document.createElement("canvas");paint(c,v,W,H,W/620);return c},title(){$.h.textContent=K.title1(K.V.map);$.sub.textContent=`${K.nameOf(K.id)}, ${K.runName(K.tag)} run`},off(){X.on=false;ro.disconnect();host.remove()}});
  if(!K.canShow(K.map)||!K.run.hours.some(h=>K.run.nh.at[h]&&K.run.nh.at[h][K.spec().f[0]]))K.setMap(["z500_anom","z500","mslp","t2m"].find(m=>K.canShow(m))||K.map);
  return X}

// ------------------------------------------------------------------ 4. a forecast against the radar for the same time
async function real(){
  if(K.area){say("The radar covers the US only.");return null}
  const pc=$.pic.getContext("2d"),tiles=new Map(),sums=new Map(),bits=new Map();let seen=true,note="",img=null,got=false;const X={pick:()=>true,model:()=>true,link:()=>"r"};
  // Rain and snow totals are checked against what was measured, every other map against the radar. Measured amounts come in 6-hour pieces ending at 00, 06, 12 and 18Z.
  const kindOf=m=>/^snow_(tot|kuch|ai)$/.test(m)?"snow":m==="qpf_tot"?"rain":"",six=t=>+t.slice(8)%6===0;
  const past=()=>K.hoursOf().filter(x=>x>0&&(kindOf(K.map)?(R(K.run)/hrs+x)%6===0&&six(K.tag)&&R(K.run)+x*hrs<Date.now()-1.5*hrs:R(K.run)+x*hrs<Date.now()-6*6e4)),Z=5,X0=4,Y0=10,NX=7,NY=5;
  const old=t=>(Date.now()-Date.UTC(+t.slice(0,4),t.slice(4,6)-1,+t.slice(6,8),+t.slice(8)))/hrs;
  if(!kindOf(K.map)&&K.canShow("refc")&&K.map!=="refc")K.pick("refc");
  // an hour nobody can check yet: go to the last one that has passed, in a run old enough to have some
  {const tot=kindOf(K.map);if(tot?past().length<4:!past().length){const L=K.tags().filter(t=>t<=K.tag&&(!tot||six(t))),t=tot?L.find(t=>old(t)>25)||L.filter(t=>old(t)>8).pop():L.find(t=>old(t)>7);
    if(t&&t!==K.tag){$.runs.value=t;$.runs.onchange();for(let i=0;i<40&&!(K.tag===t&&K.run&&K.run.tag===t);i++)await new Promise(r=>setTimeout(r,150))}if(!past().length){say("This model has no hour here that can be checked yet.");return null}}}
  // what was measured from the start of the run to this hour: the 6-hour pieces added up, only when every piece is there
  const piece=(k,t)=>{const u=k+"/"+t;if(!bits.has(u))bits.set(u,fetch("https://maps.communicatewx.com/obs/"+u+".bin").then(async r=>{if(!r.ok)throw Error("none");return K.decode(new Uint8Array(await r.arrayBuffer()))}).catch(()=>{bits.delete(u);return null}));return bits.get(u)};
  async function measured(k,r,x){const u=[k,r.tag,x].join();if(sums.has(u))return sums.get(u);const T=[];for(let h=6;h<=x;h+=6)T.push(new Date(R(r)+h*hrs).toISOString().replace(/[-T:]/g,"").slice(0,10));
    const P=await Promise.all(T.map(t=>piece(k,t)));if(!P.length||P.some(p=>!p||p.W!==P[0].W||p.H!==P[0].H))return null;const v=P[0].v.slice();for(const p of P.slice(1))for(let i=0;i<v.length;i++)v[i]=v[i]===65535||p.v[i]===65535?65535:Math.min(65534,v[i]+p.v[i]);
    const o={...P[0],v,t:null};sums.set(u,o);if(sums.size>12)sums.delete(sums.keys().next().value);return o}
  // the hour to open at: the one on screen if it can be checked, or else the newest one that can (measured snow comes in hours after the fact)
  async function settle(){const p=past(),k=kindOf(K.map),r=K.run,m=K.map;if(!p.length)return;let to=p.includes(K.f)?K.f:p[p.length-1];if(k)for(const x of[to,...p.slice(-4).reverse()])if(await measured(k,r,x)){to=x;break}if(K.run===r&&K.map===m&&to!==K.f)K.go(to)}
  await settle();
  // The picture fills in tile by tile. A tile that never comes is said out loud, since a gap would look like dry weather.
  function radar(ms){const d=new Date(Math.round(ms/3e5)*3e5).toISOString().replace(/[-T:]/g,"").slice(0,12);if(tiles.has(d))return tiles.get(d);
    const c=document.createElement("canvas"),x=c.getContext("2d",{willReadFrequently:true}),o={c,left:NX*NY,bad:0},q=[];c.width=NX*256;c.height=NY*256;for(let i=0;i<NX;i++)for(let j=0;j<NY;j++)q.push([i,j]);
    q.sort((a,b)=>Math.hypot(a[0]-3,a[1]-2)-Math.hypot(b[0]-3,b[1]-2));
    const one=async()=>{while(q.length){const[i,j]=q.shift();for(let n=0;n<4;n++)try{const r=await fetch(`https://iem.weather.im/cache/tile.py/1.0.0/ridge::USCOMP-N0Q-${d}/${Z}/${X0+i}/${Y0+j}.png`,{signal:AbortSignal.timeout(5e3+n*4e3)});if(!r.ok)throw 0;x.drawImage(await createImageBitmap(await r.blob()),i*256,j*256);
        const D=x.getImageData(i*256,j*256,256,256),a=D.data;for(let k=0;k<a.length;k+=4)if(a[k+3]&&Math.max(a[k],a[k+1],a[k+2])-Math.min(a[k],a[k+1],a[k+2])<55)a[k+3]=0;x.putImageData(D,i*256,j*256);break}catch(e){if(n===3)o.bad++;else await new Promise(k=>setTimeout(k,300))}
      o.left--;if(img===o){if(!o.left)box();K.draw()}}};
    o.all=Promise.all([1,2,3,4,5,6].map(one)).then(()=>{if(o.bad)tiles.delete(d)});tiles.set(d,o);if(tiles.size>14)tiles.delete(tiles.keys().next().value);return o}
  const name=v=>got?(kindOf(v.map)==="snow"?"Measured Snowfall":"Measured Precipitation"):seen&&img?"Real Radar":K.title1(v.map);
  function box(){mode(close(),pills("Forecast or real",[["Forecast",!seen,()=>{seen=false;box();K.refresh()}],[kindOf(K.map)?"Measured":"Real radar",seen,()=>{seen=true;box();K.refresh()}]]),el("p",{class:"im-more",text:note||(seen&&img&&img.left?"Loading the radar picture...":seen&&img&&img.bad?"Part of the radar picture did not load, so some rain or snow may be missing. Change the hour to try again.":seen&&kindOf(K.map)?`What really fell from the start of this run to this hour. ${kindOf(K.map)==="snow"?"Snowfall analysis by NOAA NOHRSC.":"Radar and gauges, by NOAA MRMS."}`:seen?"What the radars saw. From NWS radars, by Iowa State.":`What the ${K.nameOf(K.id)} said would happen.`)}))}
  Object.assign(X,{run(){setTimeout(settle,50)},
    async build(v,r){const ms=R(r)+v.f*hrs;note="";v.radar=null;v.got=false;const k=kindOf(v.map);if(k){if(!seen)return v;const g=spec(v.map).f[0],q=six(r.tag)&&v.f%6===0&&ms<Date.now()?await measured(k,r,v.f):null;if(q){v.g={...v.g,[g]:q};v.got=true}else{note=!six(r.tag)?"Measured amounts are kept for runs that start at 00, 06, 12 or 18Z. Pick one of those.":v.f%6?"Measured amounts come every 6 hours. Pick hour "+Math.max(6,Math.round(v.f/6)*6)+".":ms>Date.now()?"This hour hasn't happened yet. Pick an earlier one.":"The measured amounts for this hour are not in yet. Pick an earlier one.";v.g={...v.g,[g]:undefined}}return v}if(ms>Date.now())note="This hour hasn't happened yet. Pick an earlier one.";else if(seen)v.radar=radar(ms);return v},
    done(v){img=v.radar;got=v.got;box()},title(){const v=K.V;$.h.textContent=name(v);$.sub.textContent=`${K.nameOf(v.id)}, ${K.runName(v.tag)} run, hour ${v.f}`},name:()=>name(K.V),about:()=>got?`${kindOf(K.map)==="snow"?"NOAA NOHRSC":"NOAA MRMS"}, since the start of the ${K.runName(K.tag)} run`:seen&&img?"NWS radars, by Iowa State":`${K.nameOf(K.id)}, ${K.runName(K.tag)} run`,
    paint(){pc.setTransform(1,0,0,1,0,0);pc.clearRect(0,0,$.pic.width,$.pic.height);X.plain=seen&&!!img;$.gl.style.opacity=X.plain?0:"";if(!X.plain)return;const S=K.S,z=S.k/2**Z,d=K.dpr;pc.setTransform(d,0,0,d,0,0);pc.imageSmoothingEnabled=z<400;pc.drawImage(img.c,(X0/2**Z-S.x)*S.k+K.w/2,(Y0/2**Z-S.y)*S.k+K.h/2,NX*z,NY*z)},
    off(){pc.setTransform(1,0,0,1,0,0);pc.clearRect(0,0,$.pic.width,$.pic.height);$.gl.style.opacity=""}});
  box();return X}

// ------------------------------------------------------------------ 5. a loop to post: video or GIF
const SHAPE={wide:["Wide","X, YouTube",1280,720],square:["Square","X, Facebook",1080,1080],tall:["Tall","TikTok, Reels",1080,1920]},SPEED=[["Slow",800],["Normal",500],["Fast",250]];
function loop(){
  if(document.querySelector(".im-loopw"))return;const V0=K.V,f0=K.f,S=K.S,keep={x:S.x,y:S.y,k:S.k},w0=K.w,h0=K.h,d0=K.dpr,P0={...K.PAD},all=K.hoursOf();if(all.length<2){say("This map has only one picture, so there is no loop to save.");return}
  let shape=innerWidth<700?"tall":"wide",sp=1,kind="video",a=all.indexOf(f0),b,busy=false,playing=0,gone=false,see=null,token=0;if(a>all.length-6)a=Math.max(0,all.length-24);b=Math.min(all.length-1,a+23);
  const view=el("canvas",{class:"im-lc",role:"img","aria-label":"What the loop will look like. Drag to move the map."}),text=el("p",{class:"im-more",role:"status"}),save=btn("Save the video",()=>go(),{class:"im-play im-ls"}),play=btn("Play",()=>{playing?stop():run()},{class:"im-sndb"}),right=el("div",{class:"im-lr"});
  const shut=btn("×",()=>end(),{class:"im-x","aria-label":"Close"}),back=el("div",{class:"im-loopw",role:"dialog","aria-modal":"true","aria-label":"Save a loop"},el("div",{class:"im-card im-loop"},shut,el("div",{class:"im-ll"},view),right));$.root.append(back);
  const esc=e=>{if(e.key==="Escape"&&!busy)end()};addEventListener("keydown",esc);K.hold(true);
  // sizes: a header with the title and the time, the color scale under it, then the map
  const dims=()=>{const[,,W,H]=SHAPE[shape],u=W/1080,big=shape==="tall"?1:shape==="square"?.92:.62,A=Math.round((shape==="tall"?250:118)*big*(shape==="tall"?1:u)),C=Math.round(74*big*(shape==="tall"?1:u));return{W,H,A,C,u:big*(shape==="tall"?1:u),mh:H-A-C}};
  let mv={cx:S.x+(P0.l-P0.r)/2/S.k,cy:S.y+(P0.t-P0.b)/2/S.k,span:(h0-P0.t-P0.b)/S.k,wide:(w0-P0.l-P0.r)/S.k};
  const step=()=>{const n=b-a+1,s=Math.max(1,Math.ceil(n/80));return all.slice(a,b+1).filter((x,i)=>i%s===0||i===n-1)};
  async function data(x){const v=await K.make(K.map,x,K.run);if(v.radar)await v.radar.all;return v}
  let key=null;async function legend(){const s=$.key.firstChild&&$.key.firstChild.cloneNode(true);if(!s)return;const kw=+s.getAttribute("width");s.setAttribute("xmlns","http://www.w3.org/2000/svg");s.setAttribute("viewBox",`0 0 ${kw} 36`);s.setAttribute("width",kw*3);s.setAttribute("height",108);s.insertAdjacentHTML("afterbegin","<style>text{font:600 13px Arial,sans-serif;fill:#10233a}</style>");const im=new Image();im.src="data:image/svg+xml,"+encodeURIComponent(s.outerHTML);await im.decode();key=[im,kw]}
  // one picture of the loop on canvas c, at q times the size of the finished one
  function paint(c,v,x,q){const D=dims(),ds=2,cw=D.W/ds,ch=D.mh/ds;K.V=v;K.f=x;if(K.X&&K.X.done)K.X.done(v);K.size(cw,ch,ds*q);S.k=Math.max(cw/mv.wide,Math.min(ch/mv.span,1e9))*1;if(shape!=="wide")S.k=ch/mv.span;S.x=mv.cx;S.y=mv.cy;K.clampS();K.bare(true);K.base();K.paint();if(K.X&&K.X.paint)K.X.paint();K.over();K.bare(false);
    if(c.width!==Math.round(D.W*q)||c.height!==Math.round(D.H*q)){c.width=Math.round(D.W*q);c.height=Math.round(D.H*q)}const g=c.getContext("2d");g.setTransform(q,0,0,q,0,0);g.fillStyle="#fff";g.fillRect(0,0,D.W,D.H);const top=D.A+D.C;if(K.X&&K.X.pole)g.drawImage(K.X.shot(v,Math.round(D.W*q),Math.round(D.mh*q)),0,top,D.W,D.mh);else for(const n of["base","gl","pic","over"])g.drawImage($[n],0,top,D.W,D.mh);
    if(K.X&&K.X.V2){const l=K.X.cut()*ds;g.fillStyle="#10233a";g.fillRect(l-3,top,6,D.mh);g.font=`700 ${34*D.u}px "Barlow Condensed",Arial,sans-serif`;g.textBaseline="middle";for(const[t,al,dx]of[[K.nameOf(v.id),"right",-16],[K.X.V2.id?K.nameOf(K.X.V2.id):"","left",16]])if(t){g.textAlign=al;g.lineWidth=8;g.strokeStyle="#fff";g.lineJoin="round";g.strokeText(t,l+dx*D.u,top+34*D.u);g.fillStyle="#10233a";g.fillText(t,l+dx*D.u,top+34*D.u)}}
    g.fillStyle="#0a1b30";g.fillRect(0,0,D.W,D.A);const u=D.u,pad=30*u,tall=shape==="tall",y1=tall?D.A-150*u:40*u,y2=tall?D.A-96*u:88*u,X1=K.X;g.textBaseline="middle";g.textAlign="left";g.fillStyle="#fff";const name=X1&&X1.name?X1.name():K.title1(K.map),when=K.mapDay(K.map,K.run.run,x)||K.loc(new Date(R(K.run)+x*hrs));
    const fit=(t,s,x0,y,max,w="700",fam='"Barlow Condensed",Arial,sans-serif')=>{do{g.font=`${w} ${s}px ${fam}`;s-=2}while(g.measureText(t).width>max&&s>14);g.fillText(t,x0,y)};
    fit(name,(tall?64:46)*u,pad,y1,D.W-2*pad-(tall?0:400*u));fit(X1&&X1.V2!==undefined&&X1.V2?`${K.nameOf(v.id)} and ${X1.V2.id?K.nameOf(X1.V2.id):""}, ${K.runName(v.tag)} run`:X1&&X1.about?X1.about():`${K.nameOf(v.id)}, ${K.runName(v.tag)} run`,(tall?34:27)*u,pad,y2,D.W-2*pad-(tall?0:380*u),"500","Barlow,Arial,sans-serif");
    g.fillStyle="#ffc93d";if(tall)fit(when,52*u,pad,D.A-40*u,D.W-2*pad-340*u);else{g.textAlign="right";fit(when,42*u,D.W-pad,y1,380*u)}g.fillStyle="#fff";g.textAlign="right";fit("communicatewx.com",(tall?36:28)*u,D.W-pad,tall?D.A-40*u:y2,330*u);
    if(key&&!(X1&&X1.plain)){const z=Math.min((D.W-2*pad)/key[1],(D.C-10*u)/36);g.drawImage(key[0],pad,D.A+7*u,key[1]*z,36*z)}else{g.textAlign="left";g.fillStyle="#10233a";fit(X1&&X1.name&&X1.name()==="Low Tracks"?"Each L is one member's storm center, with its pressure in mb":"Real radar picture",28*u,pad,D.A+D.C/2,D.W-2*pad,"600","Barlow,Arial,sans-serif")}}
  const ready=(async()=>{await legend().catch(()=>{});try{await Promise.all([document.fonts.load('700 40px "Barlow Condensed"'),document.fonts.load("500 20px Barlow")])}catch(e){}})();
  const small=()=>{const D=dims(),r=view.parentElement.getBoundingClientRect(),z=Math.min((r.width-8)/D.W,(r.height-8)/D.H);view.style.width=D.W*z+"px";view.style.height=D.H*z+"px";return Math.min(1,z*Math.min(2,devicePixelRatio||1))};
  async function show(x){const n=++token;await ready;const v=await data(x);if(n!==token||gone||busy)return;see=[v,x];paint(view,v,x,small())}
  const again=()=>{if(see&&!busy)paint(view,see[0],see[1],small())};
  function stop(){playing=0;play.textContent="Play"}
  async function run(){const me=playing=Date.now()+Math.random();play.textContent="Stop";const H=step();for(let i=0;playing===me&&!gone&&!busy;i=(i+1)%H.length)await Promise.all([show(H[i]).catch(()=>{}),new Promise(r=>setTimeout(r,SPEED[sp][1]))])}
  let from=null;view.addEventListener("pointerdown",e=>{if(busy)return;from=[e.clientX,e.clientY];view.setPointerCapture(e.pointerId)});view.addEventListener("pointermove",e=>{if(!from)return;const D=dims(),z=D.W/view.getBoundingClientRect().width/2;mv.cx-=(e.clientX-from[0])*z/S.k;mv.cy-=(e.clientY-from[1])*z/S.k;from=[e.clientX,e.clientY];again();mv.cx=S.x;mv.cy=S.y});for(const t of["pointerup","pointercancel"])view.addEventListener(t,()=>{from=null});
  const zoom=q=>{mv.span/=q;mv.wide/=q;again();mv.cx=S.x;mv.cy=S.y};view.addEventListener("wheel",e=>{e.preventDefault();if(!busy)zoom(Math.exp(-Math.max(-60,Math.min(60,e.deltaY))*.004))},{passive:false});
  function side(){const pick=(i0,on,f)=>{const s=el("select",{},...all.map((x,i)=>{const o=el("option",{value:i,text:K.mapDay(K.map,K.run.run,x)||K.loc(new Date(R(K.run)+x*hrs))});o.selected=i===i0;return o}));s.onchange=()=>{on(+s.value);side();stop();show(all[a])};return s},n=step().length;
    save.textContent=kind==="gif"?"Save the GIF":"Save the video";
    right.replaceChildren(el("h2",{text:"Save a loop"}),el("div",{class:"im-lft"},field("From",pick(a,v=>{a=v;if(b<=a)b=Math.min(all.length-1,a+1);if(a===b)a--})),field("To",pick(b,v=>{b=v;if(b<=a)a=Math.max(0,b-1);if(a===b)b++}))),
      el("div",{},el("span",{class:"im-ml",text:"Shape"}),pills("Shape",Object.keys(SHAPE).map(k=>[SHAPE[k][0],k===shape,()=>{shape=k;side();again()}])),el("p",{class:"im-more",text:"Good for "+SHAPE[shape][1]+". Drag the picture to move the map."})),
      el("div",{class:"im-seg"},btn("Zoom in",()=>zoom(1.25)),btn("Zoom out",()=>zoom(.8))),
      el("div",{},el("span",{class:"im-ml",text:"Speed"}),pills("Speed",SPEED.map(([t],i)=>[t,i===sp,()=>{sp=i;side()}]))),
      el("div",{},el("span",{class:"im-ml",text:"Save as"}),pills("Save as",[["Video",kind==="video",()=>{kind="video";side()}],["GIF",kind==="gif",()=>{kind="gif";side()}]])),
      el("p",{class:"im-more",text:`${n} pictures, about ${Math.max(1,Math.round((n*SPEED[sp][1]+1200)/1e3))} seconds.`}),text,el("div",{class:"im-lb2"},play,save))}
  const type=()=>window.MediaRecorder?["video/mp4;codecs=avc1.640028","video/mp4;codecs=avc1.42E01F","video/mp4","video/webm;codecs=vp9","video/webm"].find(t=>MediaRecorder.isTypeSupported(t)):null,wait=ms=>new Promise(r=>setTimeout(r,ms));
  async function go(){if(busy)return;stop();token++;const H=step(),c=document.createElement("canvas"),D=dims();if(kind==="video"&&!type()){text.textContent="This browser can't make videos. Save a GIF instead.";return}
    busy=true;save.disabled=play.disabled=true;back.classList.add("im-busy");const prog=t=>{text.textContent=t};try{await ready;let blob,ext;
      if(kind==="gif"){const q=Math.min(1,(shape==="wide"?800:600)/D.W),fr=[];for(let i=0;i<H.length;i++){prog(`Drawing ${i+1} of ${H.length}`);const v=await data(H[i]);if(gone)return;paint(c,v,H[i],q);fr.push(c.getContext("2d").getImageData(0,0,c.width,c.height).data);await wait(0)}
        blob=await gif(fr,c.width,c.height,SPEED[sp][1],i=>prog(`Making the GIF, ${i} of ${H.length}`));ext="gif"}
      else{for(let i=0;i<H.length;i++){prog(`Loading ${i+1} of ${H.length}`);await data(H[i]);if(gone)return}
        const mt=type(),out=document.createElement("canvas");out.width=D.W;out.height=D.H;const g=out.getContext("2d");paint(c,await data(H[0]),H[0],1);g.drawImage(c,0,0);const st=out.captureStream(30),rec=new MediaRecorder(st,{mimeType:mt,videoBitsPerSecond:9e6}),got=[];rec.ondataavailable=e=>{if(e.data.size)got.push(e.data)};const fin=new Promise((ok,no)=>{rec.onstop=ok;rec.onerror=no});
        // the recorder takes what is on the canvas in real time, so the same picture is drawn over and over until its turn is up
        rec.start(500);let next=performance.now();for(let i=0;i<H.length;i++){prog(`Recording ${i+1} of ${H.length}. Keep this tab open.`);paint(c,await data(H[i]),H[i],1);next=Math.max(next,performance.now()-200)+SPEED[sp][1]+(i===H.length-1?1200:0);while(performance.now()<next){g.drawImage(c,0,0);await wait(30)}if(gone){rec.stop();return}}
        rec.stop();await fin;st.getTracks().forEach(t=>t.stop());ext=/mp4/.test(mt)?"mp4":"webm";blob=new Blob(got,{type:mt.split(";")[0]})}
      const name=`communicatewx-${K.id}-${K.map}-${K.tag}.${ext}`,file=new File([blob],name,{type:blob.type});let sent=false;
      if(matchMedia("(pointer:coarse)").matches&&navigator.canShare&&navigator.canShare({files:[file]}))try{await navigator.share({files:[file]});sent=true}catch(e){sent=e&&e.name==="AbortError"}
      if(!sent){const l=el("a",{href:URL.createObjectURL(blob),download:name});l.click();setTimeout(()=>URL.revokeObjectURL(l.href),6e4)}
      prog(`Saved, ${(blob.size/1e6).toFixed(1)} MB.`+(ext==="webm"?" X and TikTok may want an MP4: use Chrome, Edge or Safari for that.":""))}
    catch(e){console.error(e);prog("The loop could not be made. Try fewer hours.")}
    finally{busy=false;save.disabled=play.disabled=false;back.classList.remove("im-busy");if(!gone)again()}}
  function end(){gone=true;stop();token++;removeEventListener("keydown",esc);removeEventListener("resize",again);back.remove();Object.assign(S,keep);K.V=V0;K.f=f0;K.size(w0,h0,d0);K.hold(false);Object.assign(S,keep);if(K.X&&K.X.done)K.X.done(V0);K.resize();K.refresh();$.shareb.focus()}
  addEventListener("resize",again);side();show(all[a]);shut.focus({preventScroll:true})}

// A plain GIF89a writer: one palette of the 255 commonest colors of all the pictures, only the changed box of each picture, standard LZW
async function gif(F,W,H,ms,tick){const N=new Uint32Array(32768),sum=[0,1,2].map(()=>new Float64Array(32768)),n=W*H;for(const d of F)for(let i=0;i<n*4;i+=8){const c=d[i]>>3<<10|d[i+1]>>3<<5|d[i+2]>>3;N[c]++;sum[0][c]+=d[i];sum[1][c]+=d[i+1];sum[2][c]+=d[i+2]}
  const top=[...N.keys()].filter(c=>N[c]).sort((a,b)=>N[b]-N[a]),pal=[];for(const c of top){if(pal.length>=255)break;const p=[0,1,2].map(k=>Math.round(sum[k][c]/N[c]));if(pal.length>120&&pal.some(q=>Math.abs(q[0]-p[0])+Math.abs(q[1]-p[1])+Math.abs(q[2]-p[2])<14))continue;pal.push(p)}while(pal.length<256)pal.push([0,0,0]);
  const map=new Int16Array(32768).fill(-1),near=(r,g,b)=>{const c=r>>3<<10|g>>3<<5|b>>3;if(map[c]>=0)return map[c];let best=0,m=1e9;for(let k=0;k<255;k++){const p=pal[k],d=(p[0]-r)**2*3+(p[1]-g)**2*4+(p[2]-b)**2*2;if(d<m){m=d;best=k}}return map[c]=best};
  let out=new Uint8Array(1<<20),o=0;const by=(...x)=>{if(o+x.length>out.length){const b=new Uint8Array(out.length*2);b.set(out);out=b}for(const v of x)out[o++]=v},w16=v=>by(v&255,v>>8);
  for(const c of"GIF89a")by(c.charCodeAt(0));w16(W);w16(H);by(0xf7,0,0);for(const p of pal)by(...p);by(0x21,0xff,11);for(const c of"NETSCAPE2.0")by(c.charCodeAt(0));by(3,1,0,0,0);
  let prev=null;for(let q=0;q<F.length;q++){tick(q+1);await new Promise(r=>setTimeout(r));const d=F[q],ix=new Uint8Array(n);for(let i=0,j=0;i<n;i++,j+=4)ix[i]=near(d[j],d[j+1],d[j+2]);let x0=0,y0=0,x1=W-1,y1=H-1;
    if(prev){x0=W;y0=H;x1=y1=-1;for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++)if(ix[i]!==prev[i]){if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;y1=y}if(x1<0)x0=y0=x1=y1=0}
    by(0x21,0xf9,4,4);w16(Math.round((ms+(q===F.length-1?1200:0))/10));by(0,0);by(0x2c);w16(x0);w16(y0);w16(x1-x0+1);w16(y1-y0+1);by(0,8);
    let tab=new Map(),nx=258,sz=9,acc=0,bits=0,blk=[];const push=c=>{acc|=c<<bits;bits+=sz;while(bits>=8){blk.push(acc&255);acc>>>=8;bits-=8;if(blk.length===255){by(255,...blk);blk=[]}}};push(256);let cur=-1;
    for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){const c=ix[y*W+x];if(cur<0){cur=c;continue}const k=cur<<8|c,t=tab.get(k);if(t!==undefined){cur=t;continue}push(cur);if(nx<4096){tab.set(k,nx);if(nx===1<<sz&&sz<12)sz++;nx++}else{push(256);tab=new Map();nx=258;sz=9}cur=c}
    push(cur);push(257);if(bits>0){blk.push(acc&255);if(blk.length===255){by(255,...blk);blk=[]}}if(blk.length)by(blk.length,...blk);by(0);prev=ix}
  by(0x3b);return new Blob([out.slice(0,o)],{type:"image/gif"})}
return{pole,mem,cmp,chg,low,real,loop}};
