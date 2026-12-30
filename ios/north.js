// ---- Alaska, Hawaii, Puerto Rico and Guam: the national radar (smooth.js) stops at the lower 48, so the phone reads NOAA's own mosaic for these places
// (MRMS, a scan every 2 minutes) straight from its public bucket. It fills Next 2 hours, the radar on Today and "Radar + future"; the storm view already
// had their radars. prepare.py puts this file after scope.js.
const MR="https://noaa-mrms-pds.s3.amazonaws.com/",MRR="MergedReflectivityQComposite_00.50",MRF="PrecipFlag_00.00",MRD={AK:"ALASKA",HI:"HAWAII",PR:"CARIB",VI:"CARIB",GU:"GUAM",MP:"GUAM"};let dom=c=>c&&MRD[c.st];   // canada.js adds to this
NORAD=c=>FAR(c)&&!dom(c);
// {time: file} for the last `min` minutes
async function mrKeys(d,p,min){const o={},from=Date.now()-min*6e4,iso=t=>new Date(t).toISOString().replace(/[-:]/g,"").replace("T","-").slice(0,15);for(const day of new Set([from,Date.now()].map(t=>iso(t).slice(0,8)))){const pre=`${d}/${p}/${day}/`,r=await fetch(`${MR}?list-type=2&prefix=${pre}&start-after=${pre}MRMS_${p}_${iso(from)}`);if(!r.ok)throw Error("radar list "+r.status);
  for(const[,k,a,b]of(await r.text()).matchAll(/<Key>([^<]+_(\d{8})-(\d{6})\.grib2\.gz)/g))o[Date.UTC(a.slice(0,4),a.slice(4,6)-1,a.slice(6),b.slice(0,2),b.slice(2,4),b.slice(4))]=k}return o}
const unz=(b,k)=>new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream(k))).arrayBuffer().then(x=>new Uint8Array(x));
// One file: a GRIB message with a gray PNG inside (8 or 16 bits). {w,h,west,north,d, at(i): the value of a cell}
let mrQ=Promise.resolve();const mrRead=k=>{const p=mrQ.then(()=>mrRead1(k));mrQ=p.catch(()=>{});return p};   // one at a time: Alaska unpacks to 22 MB
async function mrRead1(k){const r=await fetch(MR+k,{signal:AbortSignal.timeout?AbortSignal.timeout(2e4):undefined});if(!r.ok)throw Error("radar scan "+r.status);const b=await unz(await r.arrayBuffer(),"gzip"),v=new DataView(b.buffer),i16=o=>{const x=v.getUint16(o);return x&32768?-(x&32767):x},i32=o=>{const x=v.getUint32(o);return x&2147483648?-(x&2147483647):x};
  let p=16,g={},ref,e,d,png;while(v.getUint32(p)!==0x37373737){const n=v.getUint32(p),s=b[p+4];if(s===3)g={w:v.getUint32(p+30),h:v.getUint32(p+34),north:i32(p+46)/1e6,west:i32(p+50)/1e6,d:v.getUint32(p+63)/1e6};if(s===5){if(v.getUint16(p+9)!==41)throw Error("radar file changed");ref=v.getFloat32(p+11);e=i16(p+15);d=i16(p+17)}if(s===7)png=p+5;p+=n}
  if(g.west>180)g.west-=360;const{w,h}=g,bits=b[png+24],n=bits/8,A=[];if(v.getUint32(png+16)!==w||v.getUint32(png+20)!==h||n!==1&&n!==2)throw Error("radar file changed");
  for(let o=png+8;;){const n=v.getUint32(o),t=v.getUint32(o+4);if(t===0x49444154)A.push(b.subarray(o+8,o+8+n));if(t===0x49454e44)break;o+=12+n}
  const z=await unz(new Blob(A),"deflate"),L=w*n;   // undo the PNG row filters in place
  for(let y=0;y<h;y++){const f=z[y*(L+1)],q=y*(L+1)+1,u=y?q-L-1:-1;if(f===1)for(let i=n;i<L;i++)z[q+i]+=z[q+i-n];else if(f===2){if(y)for(let i=0;i<L;i++)z[q+i]+=z[u+i]}
    else if(f>2)for(let i=0;i<L;i++){const a=i<n?0:z[q+i-n],c=y?z[u+i]:0;if(f===3)z[q+i]+=a+c>>1;else{const k=y&&i>=n?z[u+i-n]:0,s=a+c-k,x=Math.abs(s-a),l=Math.abs(s-c),m=Math.abs(s-k);z[q+i]+=x<=l&&x<=m?a:l<=m?c:k}}}
  const lut=new Float32Array(n===1?256:65536);for(let i=0;i<lut.length;i++)lut[i]=(ref+i*2**e)/10**d;
  return{...g,at:n===1?i=>lut[z[i+(i/w|0)+1]]:i=>{const o=i*2+(i/w|0)+1;return lut[z[o]<<8|z[o+1]]}}}
const mrNear=(K,t,far)=>{const b=Object.keys(K).map(Number).reduce((a,x)=>a==null||Math.abs(x-t)<Math.abs(a-t)?x:a,null);return b!=null&&Math.abs(b-t)<=far?b:null};
// Four pictures around the town (now, 10, 20 and 30 minutes ago), laid out as radarAround in forecast.js makes them
async function mrAround(d,la,lo){const K=await mrKeys(d,MRR,45),T=Object.keys(K).map(Number).sort((a,b)=>a-b),t0=T.at(-1);if(!t0||Date.now()-t0>15*6e4)throw Error("radar is late");
  const N=32768,X=(lo+180)/360*N,Y=(1-Math.asinh(Math.tan(la*Math.PI/180))/Math.PI)/2*N,frames=[];
  // echo that NOAA says doesn't reach the ground is left out of the newest picture, or high thin snow over Anchorage would count as falling
  const F=await mrKeys(d,MRF,45),f=mrNear(F,t0,9e5),fl=f&&await mrRead(F[f]);
  for(const m of[0,10,20,30]){const t=mrNear(K,t0-m*6e4,4*6e4);if(t==null)throw Error("a radar scan is missing");const G=await mrRead(K[t]),o=new Float32Array(65536).fill(-32),cx=x=>Math.round((x-G.west)/G.d),cy=y=>Math.round((G.north-y)/G.d);
    if(!m){const i=cx(lo),j=cy(la);if(i<0||j<0||i>=G.w||j>=G.h||G.at(j*G.w+i)<=-900)throw Error("no radar sees this town")}
    for(let j=0;j<256;j++){const y=cy(Math.atan(Math.sinh(Math.PI*(1-2*(Y+j-128)/N)))*180/Math.PI);if(y<0||y>=G.h)continue;for(let i=0;i<256;i++){const x=cx((X+i-128)/N*360-180);if(x>=0&&x<G.w&&(m||!fl||fl.w!==G.w||fl.at(y*G.w+x)>0))o[j*256+i]=Math.max(-32,G.at(y*G.w+x))}}frames.push(o)}
  return{valid:t0,frames,mpp:40075/N*Math.cos(la*Math.PI/180)}}
{const s=soon;soon=async()=>{const c=city(),d=dom(c);if(!d)return s();await script("forecast.js").catch(()=>{});const r=radarAround;radarAround=(a,o)=>a===c.la&&o===c.lo?mrAround(d,a,o):r(a,o);try{await s()}finally{radarAround=r}}}

// One scan as the future radar's layer wants it: dBZ x 3 at half the detail, and 1 rain or 2 snow on a coarser grid, spread out from where something falls
async function mrHour(q){const G=await mrRead(q.key),w=G.w>>1,h=G.h>>1,v=new Uint8Array(w*h);for(let y=0,i=0;y<h;y++)for(let x=0;x<w;x++,i++){const a=(y*G.w+x)*2,A=[G.at(a),G.at(a+1),G.at(a+G.w),G.at(a+G.w+1)],m=Math.max(...A);if(m>3)v[i]=Math.min(75,(m+A.reduce((s,z)=>s+Math.max(0,z),0)/4)/2)*3}
  const Z={w,h,west:G.west+G.d/2,north:G.north-G.d/2,dx:G.d*2,dy:G.d*2,v};await rest();
  const F=q.flag&&await mrRead(q.flag).catch(()=>null),k=16,W=Math.floor(G.w/k),H=Math.floor(G.h/k),P=new Uint8Array(W*H).fill(1);if(F&&F.w===G.w&&F.h===G.h){let S=new Float32Array(W*H),R=new Float32Array(W*H);
    for(let y=0;y<H*k;y+=2)for(let x=0;x<W*k;x+=2){const f=F.at(y*F.w+x);if(f>0){const i=(y/k|0)*W+(x/k|0);f===3?S[i]++:R[i]++}}
    for(let n=0;n<40;n++){const s=S.slice(),r=R.slice();let left=0;for(let y=0,i=0;y<H;y++)for(let x=0;x<W;x++,i++){if(S[i]+R[i])continue;left=1;for(const[a,b]of[[1,0],[-1,0],[0,1],[0,-1]]){const X=x+a,Y=y+b;if(X>=0&&Y>=0&&X<W&&Y<H){s[i]+=S[Y*W+X];r[i]+=R[Y*W+X]}}}S=s;R=r;if(!left)break}
    for(let i=0;i<P.length;i++)P[i]=S[i]>R[i]?2:1}
  return{Z,P:{w:W,h:H,west:G.west+G.d*(k-1)/2,north:G.north-G.d*(k-1)/2,dx:G.d*k,dy:G.d*k,v:P},s:shrink(Z.v,w,h,8,1/3,15)}}
{const h=hourAt;hourAt=q=>{if(!q.key)return h(q);if(!HRS.has(q.id)){const p=mrHour(q);p.catch(()=>HRS.delete(q.id));HRS.set(q.id,p)}return HRS.get(q.id)}}
async function mrScans(d,min){const[K,F]=await Promise.all([mrKeys(d,MRR,min+8),mrKeys(d,MRF,min+20).catch(()=>({}))]),T=Object.keys(K).map(Number).sort((a,b)=>a-b),t0=T.at(-1),o=[];if(!t0||Date.now()-t0>15*6e4)throw Error("radar is late");
  // near the same clock times every time, so scans already here stay in use
  const add=t=>{if(t!=null&&!o.some(q=>q.t===t)){const f=mrNear(F,t,2e6);o.push({t,key:K[t],flag:f&&F[f],id:d+t})}};add(t0);for(let t=Math.floor((t0-3e5)/6e5)*6e5;t>=t0-min*6e4;t-=6e5)add(mrNear(K,t,3e5));return o.sort((a,b)=>a.t-b.t)}
// the future radar's layer, showing real scans
const MrRadar=FutureRadar.extend({options:{pane:"rad",attribution:"Radar: NOAA MRMS"},setFrames(L2){this.setHours(L2)},failed(){return!this._f.length}});
{const f=miniOn;miniOn=async()=>{const c=city(),d=dom(c),el=$("#mini");if(!d||!el||!window.L)return f();
  const m=L.map(el,{zoomControl:false,attributionControl:false,dragging:false,touchZoom:false,scrollWheelZoom:false,doubleClickZoom:false,boxZoom:false,keyboard:false,tap:false,fadeAnimation:false}).setView([c.la,c.lo],6),me=mini={map:m};baseTo(m);pinTo(m,c,1);
  try{const L2=await mrScans(d,0);if(me.off)return;const r=new MrRadar();r.on("progress",()=>r.draw(L2[0].t));r.addTo(m);r._t=L2[0].t;r.setFrames(L2);r.draw(L2[0].t);$("#mt1").textContent=tm(L2[0].t,c.tz)}catch(e){console.warn("small radar:",e.message);const x=$("#mt1");if(!me.off&&x)x.textContent="didn't load"}}}
{const f=frames;frames=async first=>{const m=M,d=m&&!STV&&S.mode==="radar"&&!S.us&&dom(m.c);if(m&&m.sm&&!!m.sm.mr!==!!d){m.map.removeLayer(m.sm);m.sm=null}
  if(!d)return f(first);
  const g=m.g=(m.g||0)+1,end=first||!m.fr.length||m.i>=m.now-.01,live=()=>M===m&&!m.off&&m.g===g;if(!m.fr.length)$("#ms").textContent="Loading…";
  try{const L2=await smTry(()=>mrScans(d,60),[900]);if(!live())return;if(!m.sm){const sm=new MrRadar(d==="EC"?{attribution:"Canada: Environment and Climate Change Canada"}:{});sm.mr=d;sm.on("lost",()=>{if(m.sm===sm){m.map.removeLayer(sm);m.sm=null;setTimeout(()=>M===m&&frames(),600)}});sm.on("progress",()=>{if(M===m&&m.sm===sm&&!m.play&&m.fr.length)seek(m.i)});sm.addTo(m.map);m.sm=sm}
    for(const[u,l]of m.k)m.map.removeLayer(l);m.k.clear();const was=end?0:timeAt(m,m.i);m.fr=L2.map(q=>({t:q.t,k:"s"}));m.now=m.fr.length-1;$("#sl").max=m.now;$("#lbe").textContent="Now";m.i=end?m.now:posAt(m,Math.min(was,m.fr.at(-1).t));m.sm._t=timeAt(m,m.i);m.sm.setFrames(L2);seek(m.i)}
  catch(e){console.warn("area radar:",e.message);if(live()&&!m.fr.length)$("#ms").textContent=navigator.onLine===false?"No signal. Radar needs the internet.":"This radar didn't load. Try the storm view."}}}
// the map reaches the Aleutians and Utqiagvik
{const f=mapInit;mapInit=()=>{f();const m=M;if(m&&FAR(m.c))m.map.setMaxBounds(["GU","MP"].includes(m.c.st)?[[-5,120],[35,170]]:[[-5,-200],[78,-40]])}}
// no model hours for these places yet, so nothing on the page promises them
{const r=PG.radar;PG.radar=()=>dom(city())?r().replace(">Radar + future</button>",">Wide radar</button>").replace(/<div class="chips hop".*?<\/div>/s,""):r()}
