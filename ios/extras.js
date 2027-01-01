// ---- only in the iPhone app: prepare.py puts this file at the end of phone.js, inside its block, so it can use everything in there.
const native=(k,v="")=>window.webkit&&webkit.messageHandlers.native?webkit.messageHandlers.native.postMessage({k,v}):Promise.reject(Error("not in the app"));
const MAPS="/_maps",runAt=t=>Date.UTC(+t.slice(0,4),+t.slice(4,6)-1,+t.slice(6,8),+t.slice(8,10)),pctl=(L,p)=>{const s=[...L].sort((a,b)=>a-b),x=(s.length-1)*p,i=Math.floor(x);return s[i]+((s[i+1]??s[i])-s[i])*(x-i)};
let MAN=null,manAt=0;
const manifest=()=>MAN&&Date.now()-manAt<10*6e4?MAN:(manAt=Date.now(),MAN=J("https://communicatewx.com/data/manifest.json").then(j=>j.models).catch(e=>{MAN=null;throw e}));

// ---- How sure is the forecast? Every run of three ensembles (about 120) at the nearest big airport, scored the way My Forecast on the website does it.
const ENSM=["eps","aifsens","geps"];
async function sureFor(c){const ms=(await manifest()).filter(m=>ENSM.includes(m.id)&&m.ensmeteo),D={},dk=t=>new Date(t).toLocaleDateString("en-CA",{timeZone:c.tz}),now=Date.now();let used=0,town="";
  await Promise.all(ms.map(async m=>{try{const T=m.ensmeteo.tag,at=`${MAPS}/ens/${m.id}/${T}/`,X=await J(at+"index.json");let b=null;
    for(const s of X.states)for(const a of s.airports){const d=Math.hypot(a.lat-c.la,(a.lon-c.lo)*Math.cos(c.la*Math.PI/180));if(!b||d<b.d)b={d,a,st:s.st}}
    if(!b||b.d>1.1)return;const[t,q,s]=await Promise.all(["t2m","apcp","snow"].map(v=>J(`${at}${b.st}/${v}.json`))),r0=runAt(T);town=b.a.n;
    const each=(X,k,shift,f)=>{const o={};(X.ap[b.a.id]||[]).forEach((row,mi)=>row.forEach((v,i)=>{const t=r0+X.hours[i]*36e5;if(v==null||t<=now||shift&&!X.hours[i])return;const y=o[dk(t-shift)]??={};y[mi]=f(y[mi],v/X.scale)}));for(const y in o)((D[y]??={t:[],q:[],s:[]})[k]).push(...Object.values(o[y]))};
    each(t,"t",0,(a,v)=>Math.max(a??-999,v));each(q,"q",108e5,(a,v)=>(a||0)+v);each(s,"s",108e5,(a,v)=>(a||0)+v);used+=m.ensmeteo.n}catch(e){console.warn("how sure:",m.id,e.message)}}));
  if(!used)throw Error("no ensembles");
  const days=weekD(c).map(([p],i)=>{const x=D[dk(p[6])];if(!x||x.t.length<20||x.q.length<20)return null;const lo=pctl(x.t,.1),hi=pctl(x.t,.9),wet=x.q.filter(v=>v>=.01).length/x.q.length,q1=pctl(x.q,.1),q9=pctl(x.q,.9),s1=x.s.length?pctl(x.s,.1):0,s9=x.s.length?pctl(x.s,.9):0;
    let n=hi-lo>12?2:hi-lo>6?1:0;n+=wet>.3&&wet<.7?2:wet>.15&&wet<.85?1:0;if(q9-q1>1)n++;if(s9-s1>4)n=Math.max(n+1,2);if(i>=5)n=Math.max(n,2);
    return{p,lo,hi,wet,s1,s9,lv:n<=1?0:n<=2?1:2}}).filter(Boolean);
  if(!days.length)throw Error("no days");
  // days 8 to 14: only the range in the models. The last date is left out because the runs end partway through it.
  const end=dk(Date.parse(weekD(c).at(-1)[0][6])),far=Object.keys(D).sort().slice(0,-1).filter(k=>k>end&&D[k].t.length>=20).slice(0,7).map(k=>({k,lo:pctl(D[k].t,.1),mid:pctl(D[k].t,.5),hi:pctl(D[k].t,.9),wet:D[k].q.length>=20?D[k].q.filter(v=>v>=.01).length/D[k].q.length:null}));
  return{days,far,used,town,at:now,raw:D}}   // raw: every run's day, for the week's totals (week.js)
const SURE=[["Very sure","g","The models agree"],["Fairly sure","y","Some models differ"],["Not sure yet","r","The models are far apart"]];
const NORUNS="This one isn't made for Alaska, Hawaii or Puerto Rico yet.";
const HOW={};   // by place id
async function sureLoad(){const c=city(),id=S.city;if(!ok(c)||HOW[id]&&(HOW[id].busy||Date.now()-HOW[id].at<36e5))return;const old=HOW[id];HOW[id]={...old,busy:1,at:Date.now()};
  try{HOW[id]=await sureFor(c)}catch(e){console.warn("how sure:",e.message);HOW[id]={...old,busy:0,at:Date.now()-33e5,bad:e.message==="no ensembles"&&["AK","HI","PR"].includes(c.st)?2:1}}if(id===S.city&&!busy())draw(1)}
const dots=l=>`<span class="dots ${SURE[l][1]}" aria-hidden="true">${[0,1,2].map(i=>`<i${i<3-l?"":' class="o"'}></i>`).join("")}</span>`;
B.sure=c=>{const h=HOW[c.id];if(!h||!h.days)return"";const d=h.days[0],off=h.days.find(x=>x.lv===2);return`<button class="card tapc" data-sub="sure"><h2>How sure is the forecast?</h2><span class="sp"><span><b>${SURE[d.lv][0]} about ${dl(c,d.p)==="Today"?"today":dl(c,d.p)}</b><br><span class="mu">${off&&off!==d?`Less sure from ${dl(c,off.p)} on`:SURE[d.lv][2]}</span></span>${dots(d.lv)}</span></button>`};
PG.sure=()=>{const c=city(),h=HOW[S.city],hd=head("How sure is it?",`${esc(c.n)}, ${c.st}`,"today");if(!h||!h.days)return hd+`<div class="pg"><section class="card"><p style="margin:0">${h&&h.bad===2?NORUNS:h&&h.bad?"The model runs didn't load. Try again in a few minutes.":"Reading the model runs…"}</p></section></div>`;
  const rng=(a,b)=>{const x=T(a),y=T(b);return x===y?`about ${x}`:`${x} to ${y}`},inch=v=>(v*=S.c?2.54:1)<.95?"under 1":Math.round(v);
  return hd+`<div class="pg"><section class="card" style="padding-bottom:6px">${h.days.map(d=>`<div class="row sure"><b style="flex:none;width:58px">${dl(c,d.p)}</b><span style="flex:1"><b>${SURE[d.lv][0]}</b><small>Highs in the models: ${rng(d.lo,d.hi)}</small><small>${Math.round(d.wet*100)}% of them have rain or snow${d.s9>=1?`, snow ${/under/.test(inch(d.s1))?"up to":inch(d.s1)+" to"} ${inch(d.s9)} ${S.c?"cm":"in"}`:""}</small></span>${dots(d.lv)}</div>`).join("")}</section>
  <p class="mu">Compares ${h.used} runs of the European, European AI and Canadian models near ${esc(h.town)}. When they agree, the forecast is more likely to be right. The ranges leave out the highest and lowest 10%. Model highs can differ a little from the official forecast.</p></div>`};
BLK.splice(4,0,["sure","How sure is it?"]);
{const b=today;today=()=>{sureLoad();return b()};PG.today=today;const p=put;B.week=(w=>c=>w(c)+(S.hide.includes("sure")?"":B.sure(c)))(B.week)}

// ---- Future radar: the HRRR model's own numbers from our map server, up to 48 hours ahead: every hour for the first 18, then every 3 hours.
// The newest run first, the last long run (00, 06, 12 or 18Z) after that. Between two model hours the rain is slid along the motion worked out
// here (flow) while one hour fades into the next, the way smooth.js does it for the real radar, so it glides instead of jumping.
async function gridAt(run,hh,id){const[file,o,n]=run.at[hh][id],r=await fetch(`${MAPS}/h/hrrr/${run.tag}/${file}.pk`,{headers:{Range:`bytes=${o}-${o+n-1}`},signal:AbortSignal.timeout?AbortSignal.timeout(15e3):undefined});if(!r.ok)throw Error("future radar "+r.status);let b=new Uint8Array(await r.arrayBuffer());if(r.status!==206)b=b.subarray(o,o+n);
  const d=new DataView(b.buffer,b.byteOffset),w=d.getUint16(4,true),h=d.getUint16(6,true),[west,north,dx,dy,off,sc]=[8,12,16,20,24,28].map(i=>d.getFloat32(i,true)),N=w*h,z=new Uint8Array(await new Response(new Blob([b.subarray(36)]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer());
  if(d.getUint8(32))return{w,h,west,north,dx,dy,v:z.slice(2*N)};                                   // kind of precipitation: 1 rain, 2 snow, 3 ice, 4 sleet
  const v=new Uint8Array(N);for(let y=0,i=0;y<h;y++){let a=0;for(let x=0;x<w;x++,i++){a=a+(z[i]<<8|z[N+i])&65535;if(a!==65535)v[i]=Math.max(0,Math.min(75,off+a*sc))*3}}
  return{w,h,west,north,dx,dy,v}}                                                                  // strength: dBZ x 3
const RUNS=new Map(),HRS=new Map();   // run indexes; model hours already here
async function hrrrRun(tag,v){const k=tag+v;if(!RUNS.has(k))RUNS.set(k,J(`${MAPS}/h/hrrr/${tag}/index.json?v=${encodeURIComponent(v)}`).then(X=>{const at={};for(const[hh,[file,len]]of Object.entries(X.h)){let o=0;len.forEach((n,i)=>{if(n&&/^grid\/(x_refc|0_ptype|x_smoke)$/.test(X.keys[i]))(at[+hh]??={})[X.keys[i].slice(5)]=[file,o,n];o+=n})}return{tag,at}}).catch(e=>{RUNS.delete(k);throw e}));return RUNS.get(k)}
// F.hours: the model hours to load, from the last one before now. F itself: one step an hour for the slider, so it moves at one speed.
async function futureHours(){const m=(await manifest()).find(x=>x.id==="hrrr"),all=[m,...(m.prev||[])],long=all.filter(r=>+r.tag.slice(8)%6===0).slice(0,2),pick=all.filter((r,i)=>i<3||long.includes(r)),
    runs=(await Promise.all(pick.map(r=>hrrrRun(r.tag,r.v).catch(()=>null)))).filter(Boolean),F=[],H=[],h0=Math.floor(Date.now()/36e5)*36e5;
  for(let k=0;k<=48;k++){const t=h0+k*36e5,r=runs.find(r=>{const a=r.at[(t-runAt(r.tag))/36e5];return a&&a.x_refc&&a["0_ptype"]});if(r)H.push({t,run:r,hh:(t-runAt(r.tag))/36e5,id:r.tag+"|"+t})}
  if(H.length>1)for(let t=h0+36e5;t<=H.at(-1).t;t+=36e5)if(t>=Date.now()+12e5&&t>=H[0].t)F.push({t,k:"f",u:"hrrr|"+t});if(F.length)F.at(-1).hours=H;return F}
async function hourAt(q){if(!HRS.has(q.id)){const p=Promise.all([gridAt(q.run,q.hh,"x_refc"),gridAt(q.run,q.hh,"0_ptype")]).then(([Z,P])=>({Z,P,s:shrink(Z.v,Z.w,Z.h,8,1/3,15)}));p.catch(()=>HRS.delete(q.id));HRS.set(q.id,p)}return HRS.get(q.id)}

// Motion between two hours on a grid of 8x8 cells (about 20 miles), coarse to fine: the smoothest field that carries one picture onto the other (Horn-Schunck).
// Tried on 13 sets of HRRR hours with the middle one left out: closer to the real middle hour than fading alone.
function shrink(z,w,h,k,sc=1,cut=0){const W=Math.ceil(w/k),H=Math.ceil(h/k),v=new Float32Array(W*H),q=sc/k/k;for(let y=0;y<h;y++){const r=(y/k|0)*W;for(let x=0,i=y*w;x<w;x++,i++)if(z[i]>cut)v[r+(x/k|0)]+=(z[i]-cut)*q}return{v,w:W,h:H}}
const lin=(a,W,H,x,y)=>{x=x<0?0:x>W-1.001?W-1.001:x;y=y<0?0:y>H-1.001?H-1.001:y;const i=x|0,j=y|0,f=x-i,g=y-j,k=j*W+i;return(a[k]*(1-f)+a[k+1]*f)*(1-g)+(a[k+W]*(1-f)+a[k+W+1]*f)*g};
const soft=({v:a,w:W,h:H})=>{const d=new Float32Array(W*H),e=new Float32Array(W*H);for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++)d[i]=(a[x?i-1:i]+2*a[i]+a[x<W-1?i+1:i])/4;for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++)e[i]=(d[y?i-W:i]+2*d[i]+d[y<H-1?i+W:i])/4;return e};
const rest=()=>new Promise(r=>setTimeout(r,0));
async function flow(A,B,was,mul){let U=was&&was.u.map(x=>x*mul),V=was&&was.v.map(x=>x*mul),pw=A.w,ph=A.h,pk=1;
  for(const k of[4,2,1]){const a1=k>1?shrink(A.v,A.w,A.h,k):A,W=a1.w,H=a1.h,a=soft(a1),b=soft(k>1?shrink(B.v,B.w,B.h,k):B),N=W*H,u=new Float32Array(N),v=new Float32Array(N);
    if(U){const r=pk/k;for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++){u[i]=lin(U,pw,ph,(x+.5)/r-.5,(y+.5)/r-.5)*r;v[i]=lin(V,pw,ph,(x+.5)/r-.5,(y+.5)/r-.5)*r}}
    for(let q=0;q<4;q++){await rest();const P=new Float32Array(N),Q=new Float32Array(N),gx=new Float32Array(N),gy=new Float32Array(N),c=new Float32Array(N),dn=new Float32Array(N);
      for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++){P[i]=lin(a,W,H,x-u[i]/2,y-v[i]/2);Q[i]=lin(b,W,H,x+u[i]/2,y+v[i]/2)}
      for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++){const l=x?i-1:i,r=x<W-1?i+1:i,t=y?i-W:i,d=y<H-1?i+W:i;gx[i]=(P[r]-P[l]+Q[r]-Q[l])/4;gy[i]=(P[d]-P[t]+Q[d]-Q[t])/4;c[i]=Q[i]-P[i]-gx[i]*u[i]-gy[i]*v[i];dn[i]=1/(256+gx[i]*gx[i]+gy[i]*gy[i])}
      for(let n=0;n<40;n++)for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++){const l=x?i-1:i,r=x<W-1?i+1:i,t=y?i-W:i,d=y<H-1?i+W:i,ub=(u[l]+u[r]+u[t]+u[d])/4,vb=(v[l]+v[r]+v[t]+v[d])/4,e=(gx[i]*ub+gy[i]*vb+c[i])*dn[i];u[i]=ub-gx[i]*e;v[i]=vb-gy[i]*e}}
    U=u;V=v;pw=W;ph=H;pk=k}
  return{u:U,v:V,w:pw,h:ph}}

const FU_ICE=[[8,[255,190,205]],[25,[240,95,130]],[45,[170,20,70]]],FU_SLT=[[8,[205,190,240]],[25,[145,115,210]],[45,[85,50,150]]];
const FU_FS=`precision highp float;varying vec2 g;uniform sampler2D A,B,S,T,M,L;uniform vec4 e,k;uniform vec2 s,m;uniform float f,mx;
float cub(sampler2D t,vec2 c){vec2 x=clamp(c,vec2(2.),s-2.)-.5,i=floor(x),r=x-i,e=r*r,d=e*r;vec2 w0=(1.-3.*r+3.*e-d)/6.,w1=(4.-6.*e+3.*d)/6.,w3=d/6.,w2=1.-w0-w1-w3,a=w0+w1,b=w2+w3,h=(i-.5+w1/a)/s,k=(i+1.5+w3/b)/s;
  return a.y*(a.x*texture2D(t,h).r+b.x*texture2D(t,vec2(k.x,h.y)).r)+b.y*(a.x*texture2D(t,vec2(h.x,k.y)).r+b.x*texture2D(t,k).r);}
float smp(sampler2D t,vec2 c){return mix(cub(t,c),texture2D(t,clamp(c,vec2(2.),s-2.)/s).r,.35);}
void main(){float la=(2.*atan(exp(g.y/57.29577951308232))-1.5707963267948966)*57.29577951308232;vec2 c=vec2((g.x-e.x)/e.z,(e.y-la)/e.w)+.5;
  vec2 mv=(texture2D(M,c/(8.*m)).rg*255.-128.)/127.*mx,a=c-mv*f,b=c+mv*(1.-f);
  float x=smp(A,a),y=smp(B,b),d=mix(mix(x,y,f),max(x,y),f*(1.-f))*85.;
  vec3 w=mix(texture2D(S,(a-.5)*k.xy+k.zw).rgb,texture2D(T,(b-.5)*k.xy+k.zw).rgb,f);w=smoothstep(.2,.8,w);float n=w.r+w.g+w.b;w/=max(1.,n);n=min(1.,n);
  float q=(clamp(d,0.,75.)+.5)/76.;vec3 col=texture2D(L,vec2(q,.125)).rgb*(1.-n)+texture2D(L,vec2(q,.375)).rgb*w.r+texture2D(L,vec2(q,.625)).rgb*w.g+texture2D(L,vec2(q,.875)).rgb*w.b;
  float lo=mix(12.,7.,n),al=smoothstep(lo,lo+5.,d)*.88*mix(.62,1.,smoothstep(14.,42.,d));gl_FragColor=vec4(col*al,al);}`;
const FutureRadar=SmoothRadar.extend({
  initialize(o){L.setOptions(this,o);this._f=[];this._by=new Map();this._run=0;this._tx=new Map();this._mv=new Map();this._t=0;
    const cv=this._cv=document.createElement("canvas");cv.className="leaflet-zoom-animated rs-future";cv.style.pointerEvents="none";const gl=this._gl=cv.getContext("webgl",{premultipliedAlpha:true,antialias:false,depth:false});if(!gl)throw Error("no WebGL");
    cv.addEventListener("webglcontextlost",e=>{e.preventDefault();if(!this._dead){this._dead=true;this.fire("lost")}});
    const pr=gl.createProgram();for(const[t,src]of[[gl.VERTEX_SHADER,SM_VS],[gl.FRAGMENT_SHADER,FU_FS]]){const x=gl.createShader(t);gl.shaderSource(x,src);gl.compileShader(x);gl.attachShader(pr,x)}
    gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw Error("future radar shader");gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,1,0,0,1,1,1]),gl.STATIC_DRAW);const a=gl.getAttribLocation(pr,"p");gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);
    this._u={};for(const n of["v","q","e","k","s","m","f","mx"])this._u[n]=gl.getUniformLocation(pr,n);["A","B","S","T","M","L"].forEach((n,i)=>gl.uniform1i(gl.getUniformLocation(pr,n),i));
    const px=new Uint8Array(76*4*4);[SM_RAIN,SM_SNOW,FU_ICE,FU_SLT].forEach((R,k)=>{for(let d=0;d<76;d++){let c=d<R[0][0]?R[0][1]:R.at(-1)[1];for(let i=1;i<R.length;i++)if(d>=R[i-1][0]&&d<=R[i][0]){const w=(d-R[i-1][0])/(R[i][0]-R[i-1][0]);c=R[i-1][1].map((v,j)=>Math.round(v+(R[i][1][j]-v)*w))}px.set([...c,255],(k*76+d)*4)}});
    this._lut=this._tex(gl.RGBA,px,76,4);this._still=this._tex(gl.RGB,new Uint8Array([128,128,0]),1,1)},
  onRemove(){this.off();this._run++;this._dead=true;clearTimeout(this._raf);this._cv.remove();this._tx.clear();this._mv.clear();const x=this._gl.getExtension("WEBGL_lose_context");if(x)x.loseContext()},
  setHours(H){const ids=new Set(H.map(q=>q.id));this._f=H.filter(q=>!q.bad);for(const[i,t]of this._tx)if(!ids.has(i)){this._gl.deleteTexture(t[0]);this._gl.deleteTexture(t[1]);this._tx.delete(i)}
    for(const i of HRS.keys())if(!ids.has(i))HRS.delete(i);for(const[i,v]of this._mv)if(!i.split(">").every(x=>ids.has(x))){this._gl.deleteTexture(v.tex);this._mv.delete(i)}this._want()},
  _pair(t){const F=this._f;let k=0;while(k<F.length-2&&F[k+1].t<t)k++;return[F[k],F[k+1]||F[k]]},
  ready(t){const[a,b]=this._pair(t);return!a||this._tx.has(a.id)&&this._tx.has(b.id)&&(a===b||this._mv.has(a.id+">"+b.id))},
  shown(t){const[a,b]=this._pair(t);return!a||this._tx.has(a.id)&&this._tx.has(b.id)},
  // hours and motions still missing: from the time on screen forward, then the ones behind it
  _next(L2,has){const t=this._t,o=x=>x.b.t>=t?x.b.t-t:1e12+t-x.b.t;return L2.filter(x=>!has(x)).sort((p,q)=>o(p)-o(q))[0]},
  _want(){if(!this._map||this._dead||!this._f.length)return;if(this._go){this._go=2;return}this._go=1;const run=this._run,busy=new Set(),live=()=>run===this._run&&!this._dead;
    const load=async()=>{let x;while(live()&&(x=this._next(this._f.map(b=>({b})),x=>this._tx.has(x.b.id)||busy.has(x.b.id)))){const q=x.b;busy.add(q.id);
        try{const h=await hourAt(q).catch(()=>new Promise(r=>setTimeout(r,900)).then(()=>hourAt(q)));if(!live())return;if(this._f.includes(q)){this._put(q,h);this.fire("progress")}}catch(e){console.warn(e.message);q.bad=1;this._f=this._f.filter(y=>y!==q);this.fire("progress")}busy.delete(q.id)}};
    const move=async()=>{while(live()){const P=this._f.slice(1).map((b,i)=>({a:this._f[i],b,k:this._f[i].id+">"+b.id})),x=this._next(P.filter(x=>this._tx.has(x.a.id)&&this._tx.has(x.b.id)),x=>this._mv.has(x.k));if(!x){if(P.every(x=>this._mv.has(x.k)))return;await new Promise(r=>setTimeout(r,60));continue}
        const[A,B]=await Promise.all([hourAt(x.a),hourAt(x.b)]),i=P.findIndex(y=>y.k===x.k),was=i&&this._mv.get(P[i-1].k),v=await flow(A.s,B.s,was&&was.v,was?(x.b.t-x.a.t)/was.dt:1);if(!live())return;
        let mx=.01;for(let j=0;j<v.u.length;j++)mx=Math.max(mx,Math.abs(v.u[j]),Math.abs(v.v[j]));const b=new Uint8Array(v.u.length*3);for(let j=0;j<v.u.length;j++){b[j*3]=128+127*v.u[j]/mx;b[j*3+1]=128+127*v.v[j]/mx}
        this._mv.set(x.k,{v,dt:x.b.t-x.a.t,mx:mx*8,tex:this._tex(this._gl.RGB,b,v.w,v.h)});this.fire("progress")}};
    Promise.all([load(),load(),load(),load(),move()]).catch(e=>console.warn("future radar:",e.message)).then(()=>{const more=this._go===2;this._go=0;if(more)this._want()})},
  _put(q,{Z,P}){const gl=this._gl,c=new Uint8Array(P.v.length*3);for(let i=0;i<P.v.length;i++)if(P.v[i]>1)c[i*3+P.v[i]-2]=255;this._tx.set(q.id,[this._tex(gl.LUMINANCE,Z.v,Z.w,Z.h),this._tex(gl.RGB,c,P.w,P.h),Z,P])},
  _paint(){const gl=this._gl,cv=this._cv;if(this._dead||!this._map||!this._tl||cv.style.display==="none")return;gl.viewport(0,0,cv.width,cv.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);
    const[a,b]=this._pair(this._t);if(!a||!this._tx.has(a.id)||!this._tx.has(b.id))return;const A=this._tx.get(a.id),B=this._tx.get(b.id),mv=this._mv.get(a.id+">"+b.id),u=this._u,Z=A[2],P=A[3],z=this._map.getSize(),px=256*2**this._z/360,w=Z.west-Z.dx/2,n=Z.north+Z.dy/2;
    gl.uniform4f(u.v,this._tl.lng,smMerc(this._tl.lat),2*px/z.x,2*px/z.y);gl.uniform4f(u.q,w,smMerc(n),w+Z.w*Z.dx,smMerc(n-Z.h*Z.dy));gl.uniform4f(u.e,Z.west,Z.north,Z.dx,Z.dy);
    gl.uniform4f(u.k,Z.dx/P.dx/P.w,Z.dy/P.dy/P.h,((Z.west-P.west)/P.dx+.5)/P.w,((P.north-Z.north)/P.dy+.5)/P.h);gl.uniform2f(u.s,Z.w,Z.h);gl.uniform1f(u.f,a===b?0:Math.max(0,Math.min(1,(this._t-a.t)/(b.t-a.t))));
    gl.uniform1f(u.mx,mv?mv.mx:0);gl.uniform2f(u.m,mv?mv.v.w:1,mv?mv.v.h:1);[A[0],B[0],A[1],B[1],mv?mv.tex:this._still,this._lut].forEach((t,i)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t)});gl.drawArrays(gl.TRIANGLE_STRIP,0,4)}
});
// the time at a slider position, and back
const timeAt=(m,x)=>{const a=m.fr[Math.floor(x)],b=m.fr[Math.ceil(x)]||a;return a?a.t+(b.t-a.t)*(x-Math.floor(x)):0},posAt=(m,t)=>{let i=0;while(i<m.fr.length-2&&m.fr[i+1].t<=t)i++;const a=m.fr[i],b=m.fr[i+1]||a;return b===a?i:i+Math.max(0,Math.min(1,(t-a.t)/(b.t-a.t)))};
function futureOn(m){if(m.fu)return m.fu;const fu=m.fu=new FutureRadar({pane:"rad"});fu.on("progress",()=>{if(M===m&&!m.play&&m.i>m.now)seek(m.i)});
  fu.on("lost",()=>{m.fu=null;m.map.removeLayer(fu);if(M===m&&(m.lost=(m.lost||0)+1)<4)setTimeout(()=>{if(M===m&&!m.fu&&m.hours){futureOn(m);seek(m.i)}},400)});fu._cv.style.display="none";fu.addTo(m.map);fu._t=timeAt(m,m.i);fu.setHours(m.hours);return fu}
{const t0=tile;tile=(m,f)=>{if(f.k!=="f")return t0(m,f);let l=m.k.get(f.u);if(!l){l=L.layerGroup();l.setOpacity=()=>{};Object.defineProperty(l,"ok",{get:()=>!m.fu||m.fu.ready(f.t)});m.k.set(f.u,l)}return l}}
{const s0=seek;seek=x=>{const m=M,c=city();if(m&&!m.c.tz&&c&&c.tz)m.c=c;s0(x);if(!m||!m.fr.length)return;const lo=m.fr[Math.floor(x)],hi=m.fr[Math.ceil(x)]||lo,on=hi.k==="f"&&m.fu;
  if(m.sm)m.sm._cv.style.opacity="";if(!on){if(m.fu){m.fu._cv.style.display="none";m.fu._t=timeAt(m,x)}return}
  const fu=m.fu,t=timeAt(m,x);let g=1;if(lo.k!=="f"){g=x-Math.floor(x);if(!fu.shown(hi.t))g=0;else if(!m.sm)g=g<.5?0:1;if(m.sm){m.sm._cv.style.display=g<1?"":"none";m.sm._cv.style.opacity=1-g;m.sm.draw(lo.t)}}   // the last scan fades into the model
  fu._cv.style.display=g?"":"none";fu._cv.style.opacity=g;fu.draw(t);
  if(lo.k==="f"||x-Math.floor(x)>=.5){const r=Math.round(t/6e5)*6e5;$("#ms").textContent=`${day(r,m.c.tz)} ${tm(r,m.c.tz)} · ${fu.shown(t)?"model forecast":"loading…"}`}}}
{const f0=frames;frames=async first=>{const m0=M,t=m0&&m0.fr.length&&m0.i>m0.now+.01?timeAt(m0,m0.i):0;await f0(first);const m=M,z=m&&m===m0&&m.fr.at(-1);if(!z||z.k!=="f")return;
  $("#lbe").textContent=Math.round((z.t-Date.now())/36e5)+" hr ahead";m.hours=z.hours;if(m.fu)m.fu.setHours(m.hours);else try{futureOn(m)}catch(e){console.warn(e.message)}
  seek(t&&!first?posAt(m,t):m.i)}}   // same time as before, even when the list has moved on an hour

// ---- the town goes to the widgets
{const d0=draw;let was="";draw=k=>{d0(k);const c=S.places[S.city],v=JSON.stringify(c?{n:c.n,st:c.st,la:c.la,lo:c.lo,c:S.c,s:(W[S.city]||{}).cs}:{});if(v!==was){was=v;native("town",v).catch(()=>{})}}}

// ---- alerts when the app is closed: the choices live here, server/alerts.py watches the weather and sends them
const ALM={on:false,soon:true,types:["storm","winter","flood","other"],more:true,quiet:false,from:22,to:7,off:[],daily:false,dhour:7,shift:false};try{Object.assign(ALM,JSON.parse(localStorage.getItem("cwxapp1.push")||"{}"))}catch(e){}
const KINDS=[["storm","warn","r","Tornado and thunderstorm","Tornadoes, severe thunderstorms and hurricanes"],["winter","snow","b","Winter","Snow, ice and blizzards"],["flood","drop","g","Flooding","Flash floods, rivers and coasts"],["other","wind","y","Everything else","Wind, heat, cold, fog and fire"]];
const almPlaces=()=>S.mine.map(i=>S.places[i]).filter(p=>p&&!ALM.off.includes(p.id));
const almBody=token=>({v:1,token,tz:Intl.DateTimeFormat().resolvedOptions().timeZone,places:almPlaces().map(({id,n,st,la,lo})=>({id,n,st,la:+la.toFixed(2),lo:+lo.toFixed(2)})),soon:ALM.soon,types:ALM.types,more:ALM.more,quiet:ALM.quiet?[ALM.from,ALM.to]:null,daily:ALM.daily?ALM.dhour:null,shift:ALM.shift,c:S.c});
let almT,almNote="";const almKeep=()=>{try{localStorage.setItem("cwxapp1.push",JSON.stringify(ALM))}catch(e){}};
// what the server has is remembered as ALM.sent; anything different is sent again, also after a failed try
async function almSync(ask){if(!ALM.on&&!ALM.sent)return;let t=ALM.token;const show=n=>{if(n!==almNote){almNote=n;if(S.sub==="alertset")draw(1)}};
  if(!ALM.on){try{await native("remove",JSON.stringify({token:t}));ALM.sent="";almKeep();show("")}catch(e){show("Your phone is still signed up because the server didn't answer. The app will try again.")}return}
  try{t=await native("push")}catch(e){if(ask){ALM.on=false;almKeep();almNote="";draw(1);sheet(`<h2>Alerts are turned off for this app</h2><p>Turn on notifications for CommunicateWeather in your iPhone's Settings, then try again.</p><button class="btn" data-act="phoneset">Open Settings</button>`)}else show("Notifications are turned off for this app in your iPhone's Settings.");return}
  const v=JSON.stringify(almBody(t));if(v===ALM.sent&&Date.now()-(ALM.at||0)<3*864e5)return show("");
  try{await native("signup",v);ALM.token=t;ALM.sent=v;ALM.at=Date.now();almKeep();show("")}catch(e){show("Not saved yet: the alert server didn't answer. The app will try again.")}}
const almSoon=ask=>{almKeep();clearTimeout(almT);almT=setTimeout(()=>almSync(ask),ask?0:900)};
const hourName=h=>`${h%12||12} ${h<12?"AM":"PM"}`,hourPick=(k,v)=>`<select data-alm="${k}" aria-label="${{from:"Quiet from",to:"Quiet until",dhour:"Summary time"}[k]}">${Array.from({length:24},(_,h)=>`<option value="${h}"${h===v?" selected":""}>${hourName(h)}</option>`).join("")}</select>`;
const almRow=(i,cl,t,s,on,act)=>`<div class="row"><span class="ti ${cl}">${ic(i)}</span><span><b>${t}</b><small>${s}</small></span>${sw(on,act,t)}</div>`;
PG.alertset=()=>head("Alert settings","Sent to your phone, even when the app is closed",S.tab==="alerts"?"alerts":"settings")+`<div class="pg">${window.cwxTest?`<section class="card"><b>This is the test page.</b> <span class="mu">You can try the switches, but no alerts are sent from here.</span></section>`:""}${almNote?`<section class="card"><b>${almNote}</b></section>`:""}<section class="card" style="padding:4px 16px">${almRow("bell","y","Alerts on this phone",ALM.on?"On":"Off",ALM.on,"almon")}</section>${ALM.on?`
  <section class="card" style="padding:4px 16px">${almRow("drop","b","Rain or snow starting soon","About 10 to 30 minutes ahead, from radar",ALM.soon,"almsoon")}</section>
  <section class="card" style="padding:14px 16px 4px"><h2>Your forecast</h2>${almRow("cal","y","Daily summary",ALM.daily?`Every day around ${hourName(ALM.dhour)}`:"Today and tonight in one notification",ALM.daily,"almdaily")}${ALM.daily?`<label class="fl1" style="padding:0 0 14px">Time${hourPick("dhour",ALM.dhour)}</label>`:""}${almRow("flag","b","Forecast changed","When tomorrow's high moves 8°F, or snow by 2 inches",ALM.shift,"almshift")}${almPlaces()[0]?`<p class="mu" style="margin:0;padding:10px 0">For ${esc(almPlaces()[0].n)}, ${almPlaces()[0].st}, your first place with alerts on</p>`:""}</section>
  <section class="card" style="padding:14px 16px 4px"><h2>Warnings</h2>${KINDS.map(([k,i,cl,t,s])=>almRow(i,cl,t,s,ALM.types.includes(k),"almt-"+k)).join("")}${almRow("eye","","Watches and advisories too","Off means warnings only",ALM.more,"almmore")}</section>
  <section class="card" style="padding:14px 16px 4px"><h2>Places</h2>${S.mine.map(i=>S.places[i]).map((p,n)=>almRow("pin","",`${esc(p.n)}, ${p.st}`,ALM.off.includes(p.id)?"No alerts":"Alerts on",!ALM.off.includes(p.id),"almp-"+n)).join("")}<button class="btn q" data-tab="places" style="margin:10px 0">Add a family member's town</button></section>
  <section class="card" style="padding:4px 16px">${almRow("moonI","","Quiet hours","Tornado and flash flood warnings still come through",ALM.quiet,"almquiet")}${ALM.quiet?`<div class="fl2" style="padding:0 0 14px"><label>From${hourPick("from",ALM.from)}</label><label>Until${hourPick("to",ALM.to)}</label></div>`:""}</section>`:""}
  <p class="mu">Warnings come from the National Weather Service. An alert can be late or missed if your phone has no signal, so keep your iPhone's emergency alerts turned on. The server keeps your phone's address, these places and these choices, and deletes them when you turn alerts off.</p></div>`;
const almTog=f=>()=>{f();almSoon();draw(1)},flipIn=(k,v)=>{ALM[k]=ALM[k].includes(v)?ALM[k].filter(x=>x!==v):[...ALM[k],v]};
Object.assign(ACT,{almon:()=>{ALM.on=!ALM.on;almNote="";almSoon(1);draw(1)},almsoon:almTog(()=>ALM.soon=!ALM.soon),almmore:almTog(()=>ALM.more=!ALM.more),almquiet:almTog(()=>ALM.quiet=!ALM.quiet),almdaily:almTog(()=>ALM.daily=!ALM.daily),almshift:almTog(()=>ALM.shift=!ALM.shift),phoneset:()=>{close();native("phone-settings").catch(()=>{})}});
for(const[k]of KINDS)ACT["almt-"+k]=almTog(()=>flipIn("types",k));for(let n=0;n<13;n++)ACT["almp-"+n]=almTog(()=>flipIn("off",S.mine[n]));
document.addEventListener("change",e=>{const k=e.target.dataset.alm;if(k){ALM[k]=+e.target.value;almSoon();draw(1)}});
{const a=PG.alerts,s=PG.settings,box=()=>`<section class="card" style="padding:4px 16px">${item("alertset","bell","y",ALM.on?"Alert settings":"Get alerts on your phone",ALM.on?"Types, places and quiet hours":"Warnings, and rain or snow starting soon")}</section>`;
  PG.alerts=()=>a().replace('<div class="pg">','<div class="pg">'+box()).replace(" It can't wake your phone, so keep"," Keep");PG.settings=()=>s().replace('<div class="pg">','<div class="pg">'+box());
  const d0=draw;let mine="";draw=k=>{d0(k);const v=JSON.stringify(S.mine);if(v!==mine){mine=v;almSoon()}}}
// ---- About, at the bottom of More: the short version of the website's About page
ICONS.mail='<path d="M3 6h18v12H3zM3 7l9 6 9-6"></path>';ICONS.info='<circle cx="12" cy="12" r="9"></circle><path d="M12 11v6M12 7.5v.5"></path>';
{const m=PG.more;PG.more=()=>m().replace('<p class="mu"><a href="privacy.html"',`<section class="card" style="padding:4px 16px">${item("about","info","b","About","Who makes this, and where the weather comes from")}</section><p class="mu"><a href="app-support.html" style="color:inherit">Help</a> · <a href="app-privacy.html"`)}
PG.about=()=>{const f=t=>`<p style="margin:0 0 12px">${t}</p>`;return head("About","CommunicateWeather","more")+`<div class="pg"><section class="card"><div style="display:flex;gap:14px;align-items:center;margin-bottom:14px"><img src="wyatt-sm.jpg" alt="Wyatt Tinsley" width="84" height="84" style="border-radius:50%;flex:none"><span><b class="c" style="font-size:24px">Wyatt Tinsley</b><br><span class="mu">Founder<br>Hampton, Virginia</span></span></div>
  ${f("I'm 20 years old and from Hampton, Virginia. Ever since I was 7, I've been fascinated by the weather. I'd sit and watch storms roll through and watch the snow come down every winter, and it turned into a passion that never went away. I'm working on a degree in meteorology and hope to have it by 2030.")}${f("When I'm not looking at the weather, I'm racing. I compete full time in the eNASCAR Coca-Cola iRacing Series for the Kansas City Pioneers. In 2024 I won the Clash at Daytona and the season opener at Daytona, and in 2026 I made the Championship 4 at the NASCAR Hall of Fame.")}${link("https://x.com/WyattTinsley20","share","","Wyatt's X","@WyattTinsley20")}</section>
  <section class="card"><div style="display:flex;gap:14px;align-items:center;margin-bottom:14px"><span class="c" aria-hidden="true" style="width:84px;height:84px;border-radius:50%;flex:none;display:grid;place-items:center;background:var(--navy);color:var(--onn);font-size:32px">JM</span><span><b class="c" style="font-size:24px">Jason Middleton</b><br><span class="mu">Frankfort, Kentucky</span></span></div>
  ${f("I'm 20 years old, and I am from Frankfort, Kentucky. From a very young age, I can always remember being fascinated by the weather and how it worked. Watching storms was never enough, I needed to know the inner workings and what made them happen. That led me into a love for weather that has never and will never diminish.")}${f("I'm now working on my degree, and hope to be graduated by 2030.")}${f("When I'm not looking at the weather, I'm almost certainly on my racing simulator. I build setups in the eNASCAR Coca-Cola iRacing Series for Nexxus eSports, and have also built for Team Redline, having multiple race wins, and a heavy accumulation of poles.")}${link("https://x.com/JasonTheMiner","share","","Jason's X","@JasonTheMiner")}</section>
  <section class="card"><h2>Why I built CommunicateWeather</h2>${f("I originally built this just for me, so I could have all my weather stuff in one place instead of jumping between a bunch of different sites.")}<p style="margin:0">Then I had a thought: this could be a place where anyone can learn about the weather. That's what CommunicateWeather is about: communicating the weather to everyone.</p></section>
  <section class="card" style="padding:4px 16px">${link("https://www.facebook.com/CommunicateWeather","share","b","Facebook","CommunicateWeather")}${link("https://x.com/CommunicateWx","share","","X","@CommunicateWx")}${link("mailto:CommunicateWx@gmail.com","mail","y","Get help","CommunicateWx@gmail.com")}</section>
  <section class="card"><h2>Where the weather comes from</h2>${f("Forecasts, warnings and radar are from NOAA and the National Weather Service. How sure is it? uses models from ECMWF (Europe, CC BY 4.0) and Environment and Climate Change Canada. Backup radar is from Iowa State University. Air quality is from AirNow and the UV index is from the Environmental Protection Agency. Tides and water temperature are from NOAA. Satellite pictures are from NOAA and NASA. Map lines are from the US Census Bureau and Natural Earth, and town names are from GeoNames (CC BY 4.0).")}<p class="mu" style="margin:0">CommunicateWeather isn't affiliated with any of them.</p></section>
  <section class="card"><h2>Not an official forecast</h2><p style="margin:0">It can be delayed or wrong, so don't rely on it alone when safety is at stake. For official warnings, go to the National Weather Service and follow your local officials. In an emergency, call 911.</p></section></div>`};

// a tapped alert opens that town
window.cwxOpen=v=>{const[i,to]=v.split("#");if(!S.places[i])return;go({city:i,tab:to==="forecast"?to:"alerts",sub:""});refresh()};
native("ready").catch(()=>{});document.addEventListener("visibilitychange",()=>{if(!document.hidden)almSoon()});
