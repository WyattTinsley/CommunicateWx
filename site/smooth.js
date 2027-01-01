/* The smooth US radar: NOAA MRMS scans, saved as small gray tiles by server/radar.py (the file layout is described there) and
   drawn with WebGL. Between two scans the rain is slid along the motion measured by the server while one scan fades into the
   next, so the loop glides. Light rain is see-through so the map stays readable. The newest scan is always shown exactly as it came in. radar.js uses it for "US radar" and goes
   back to the Iowa State tiles when smoothScans() or the layer fails. */
// Iowa State's tile address turns away about one tile in five (error 502) since it moved on Dec 31, 2026, and answers the same
// tile a moment later. So a tile of theirs that fails is asked for again, up to three times, instead of leaving a hole.
if(window.L){const fail=L.TileLayer.prototype._tileOnError;
  L.TileLayer.include({_tileOnError(done,img,e){const n=img._again||0,u=img.src;if(n>2||!this._map||!u.startsWith("https://iem.weather.im/"))return fail.call(this,done,img,e);
    img._again=n+1;setTimeout(()=>{if(this._map&&img.parentNode)img.src=u},500*2**n)}})}
const SM_BASE="https://maps.communicatewx.com/radar/",SM_PAD=24,SM_STEP=64;
const SM_LEVELS=[{k:4,w:1752,h:876,c:1,r:1},{k:2,w:1000,h:700,c:4,r:3},{k:1,w:1000,h:700,c:7,r:5}];   // same as LEVELS in radar.py
{let at=1;SM_LEVELS.forEach(l=>{l.at=at;at+=l.c*l.r})}                                              // part 0 is the motion
const SM_RAIN=[[5,[92,214,92]],[14,[40,200,60]],[22,[10,168,44]],[30,[0,124,34]],[37,[4,92,28]],[38,[255,232,30]],[44,[255,176,0]],[49,[255,110,0]],[50,[244,40,20]],[56,[190,0,20]],[62,[232,0,160]],[70,[255,150,255]]];
const SM_SNOW=[[2,[176,226,255]],[9,[110,196,255]],[17,[40,150,250]],[25,[20,98,226]],[32,[34,56,186]],[40,[70,30,150]],[48,[130,40,170]]];
const smMerc=y=>Math.log(Math.tan(Math.PI/4+y*Math.PI/360))*180/Math.PI;

// The scans for a loop, oldest first: the newest one, then one near every 6, 10 or 15 minutes on the clock (so the same files
// stay in use as new scans come in). Throws if the feed can't be read or has fallen behind.
const smTry=async(go,waits)=>{for(let i=0;;i++)try{return await go()}catch(e){if(i>=waits.length)throw e;await new Promise(r=>setTimeout(r,waits[i]))}};   // one dropped request on a phone must not bring the old radar back
async function smoothScans(min){
  const all=await smTry(async()=>{const r=await fetch(SM_BASE+"index.json?t="+Math.floor(Date.now()/2e4));if(!r.ok)throw Error("radar list "+r.status);return(await r.json()).s||[]},[500,1500]),last=all[all.length-1];if(!last||Date.now()/1e3-last[0]>900)throw Error("radar list is old");
  const step=(min<=60?6:min<=120?10:15)*60,out=[last];
  for(let t=Math.floor((last[0]-step/3)/step)*step;t>=last[0]-min*60-step/2;t-=step){let b=null;
    for(const s of all)if(!b||Math.abs(s[0]-t)<Math.abs(b[0]-t))b=s;
    if(Math.abs(b[0]-t)<=step/2&&b[0]<out[0][0])out.unshift(b)}
  if(out.length<2)throw Error("not enough scans yet");
  return out.map(([t,name,len])=>{let o=0;return{t:t*1e3,name,len,off:len.map(n=>(o+=n)-n)}})}

const SM_VS="attribute vec2 p;uniform vec4 v,q;varying vec2 g;void main(){g=mix(q.xy,q.zw,p);gl_Position=vec4((g.x-v.x)*v.z-1.,(g.y-v.y)*v.w+1.,0.,1.);}";
// g: longitude and Mercator y. v: view. o: tile's west and north edge in cells, cells per tile cell, minutes between the scans. s: tile size with padding.
const SM_FS=`precision highp float;varying vec2 g;uniform sampler2D A,B,M,L;uniform vec4 o;uniform vec2 s,m;uniform float f,op,weak;
float cub(sampler2D t,vec2 c){vec2 n=vec2(s.x,s.y*1.25),x=clamp(c,vec2(2.),s-2.)-.5,i=floor(x),r=x-i,e=r*r,d=e*r;
  vec2 w0=(1.-3.*r+3.*e-d)/6.,w1=(4.-6.*e+3.*d)/6.,w3=d/6.,w2=1.-w0-w1-w3,a=w0+w1,b=w2+w3,h=(i-.5+w1/a)/n,k=(i+1.5+w3/b)/n;
  return a.y*(a.x*texture2D(t,h).r+b.x*texture2D(t,vec2(k.x,h.y)).r)+b.y*(a.x*texture2D(t,vec2(h.x,k.y)).r+b.x*texture2D(t,k).r);}
float raw(sampler2D t,vec2 c){return texture2D(t,clamp(c,vec2(2.),s-2.)/vec2(s.x,s.y*1.25)).r;}
// round shapes instead of the scan's ragged cells and specks: the average of a small circle (R cells). Heavy cores keep the scan's own numbers.
float smp(sampler2D t,vec2 c){float R=o.z<1.5?2.4:1.6,q=R*.7071,e=cub(t,c),v=e*.28+(raw(t,c+vec2(R,0.))+raw(t,c-vec2(R,0.))+raw(t,c+vec2(0.,R))+raw(t,c-vec2(0.,R)))*.08+(raw(t,c+.55*vec2(q,q))+raw(t,c-.55*vec2(q,q))+raw(t,c+.55*vec2(q,-q))+raw(t,c-.55*vec2(q,-q)))*.10;
  return mix(v,max(v,e),smoothstep(.5,.63,e));}
float sn1(sampler2D t,vec2 c){return texture2D(t,(vec2(0.,s.y)+clamp(c*.25,vec2(.5),s*.25-.5))/vec2(s.x,s.y*1.25)).r;}
float sno(sampler2D t,vec2 c){return(sn1(t,c+vec2(4.,2.))+sn1(t,c+vec2(-2.,4.))+sn1(t,c+vec2(-4.,-2.))+sn1(t,c+vec2(2.,-4.)))*.25;}
void main(){vec2 c=vec2((g.x+130.)*100.,(55.-(2.*atan(exp(g.y/57.29577951308232))-1.5707963267948966)*57.29577951308232)*100.);
  vec2 mv=(texture2D(M,c/(${SM_STEP}.*m)).rg*255.-128.)/30.*o.w/o.z;mv=clamp(mv,-21.,21.);
  vec2 z=(c-o.xy)/o.z+${SM_PAD}.,a=z-mv*f,b=z+mv*(1.-f);
  float d=mix(smp(A,a),smp(B,b),f)*255./3.5-10.,n=smoothstep(.25,.75,mix(sno(A,a),sno(B,b),f)),x=(clamp(d,0.,75.)+.5)/76.;
  vec3 col=mix(texture2D(L,vec2(x,.25)).rgb,texture2D(L,vec2(x,.75)).rgb,n);float lo=mix(3.,1.,n)-weak*9.,al=smoothstep(lo,lo+5.,d)*op*mix(.62,1.,smoothstep(12.,42.,d));gl_FragColor=vec4(col*al,al);}`;

const SmoothRadar=L.Layer.extend({
  options:{pane:"overlayPane",opacity:.85,attribution:'US radar: <a href="https://www.nssl.noaa.gov/projects/mrms/">NOAA MRMS</a>'},
  initialize(o){L.setOptions(this,o);this._f=[];this._by=new Map();this._t=0;this._run=0;
    const cv=this._cv=document.createElement("canvas");cv.className="leaflet-zoom-animated rs-smooth";cv.style.pointerEvents="none";
    if(!(this._gl=cv.getContext("webgl",{premultipliedAlpha:true,antialias:false,depth:false})))throw Error("no WebGL");
    // Phones take the graphics away when the app sits in the background, then give them back: carry on from there. "lost" only if they don't.
    cv.addEventListener("webglcontextlost",e=>{e.preventDefault();if(this._dead)return;this._dead=true;this._run++;
      const wait=()=>{if(!this._map||!this._dead)return;if(document.hidden)return this._back=setTimeout(wait,1500);this.fire("lost")};this._back=setTimeout(wait,5000)});
    cv.addEventListener("webglcontextrestored",()=>{if(!this._map)return;clearTimeout(this._back);for(const f of this._by.values()){f.tex.clear();f.busy.clear()}try{this._setup()}catch(e){return this.fire("lost")}this._dead=false;this._want()});
    this._setup()},
  _setup(){const gl=this._gl;if(gl.getParameter(gl.MAX_TEXTURE_SIZE)<2048||gl.getShaderPrecisionFormat(gl.FRAGMENT_SHADER,gl.HIGH_FLOAT).precision<23)throw Error("graphics too old");
    const pr=gl.createProgram();for(const [t,src] of[[gl.VERTEX_SHADER,SM_VS],[gl.FRAGMENT_SHADER,SM_FS]]){const x=gl.createShader(t);gl.shaderSource(x,src);gl.compileShader(x);gl.attachShader(pr,x)}
    gl.linkProgram(pr);if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw Error("shader");gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([0,0,1,0,0,1,1,1]),gl.STATIC_DRAW);
    const a=gl.getAttribLocation(pr,"p");gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,2,gl.FLOAT,false,0,0);
    this._u={};for(const n of["v","q","o","s","m","f","op","weak","A","B","M","L"])this._u[n]=gl.getUniformLocation(pr,n);["A","B","M","L"].forEach((n,i)=>gl.uniform1i(this._u[n],i));
    const px=new Uint8Array(76*2*4);[SM_RAIN,SM_SNOW].forEach((R,k)=>{for(let d=0;d<76;d++){let c=d<R[0][0]?R[0][1]:R[R.length-1][1];
      for(let i=1;i<R.length;i++)if(d>=R[i-1][0]&&d<=R[i][0]){const w=(d-R[i-1][0])/(R[i][0]-R[i-1][0]);c=R[i-1][1].map((v,j)=>Math.round(v+(R[i][1][j]-v)*w))}px.set([...c,255],(k*76+d)*4)}});
    this._lut=this._tex(gl.RGBA,px,76,2);this._none=this._tex(gl.LUMINANCE,new Uint8Array(1),1,1)},
  _tex(fmt,src,w,h){const gl=this._gl,t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL,gl.NONE);
    if(w)gl.texImage2D(gl.TEXTURE_2D,0,fmt,w,h,0,fmt,gl.UNSIGNED_BYTE,src);else gl.texImage2D(gl.TEXTURE_2D,0,fmt,fmt,gl.UNSIGNED_BYTE,src);
    for(const k of[gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE);for(const k of[gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,k,gl.LINEAR);return t},
  getEvents(){return{move:this._place,zoom:this._place,resize:this._place,moveend:this._want,zoomanim:this._anim}},
  onAdd(){this.getPane().appendChild(this._cv);this._place();this._want()},
  onRemove(){this.off();this._run++;this._cv.remove();clearTimeout(this._raf);clearTimeout(this._back);this._f=[];for(const f of this._by.values())this._free(f);this._by.clear();const x=this._gl.getExtension("WEBGL_lose_context");this._dead=true;if(x)x.loseContext()},
  _free(f){for(const t of f.tex.values())if(t&&t!==this._none)this._gl.deleteTexture(t);f.tex.clear()},
  // f: smoothScans(). Scans already here are kept.
  setFrames(L2){const by=new Map();this._f=L2.map(n=>{const f=this._by.get(n.name)||{...n,tex:new Map(),busy:new Set(),bad:new Set()};by.set(n.name,f);return f});
    for(const [n,f] of this._by)if(!by.has(n))this._free(f);this._by=by;this._want()},
  setOpacity(o){this.options.opacity=o;this.redraw()},setWeak(w){this.options.weak=w;this.redraw()},
  // the loop can run from here to the newest scan: every scan in between has at least its whole-country picture
  start(){let k=this._f.length;while(k>0&&this._ok(this._f[k-1]))k--;return k<this._f.length?this._f[k].t:null},
  end(){return this._f.length?this._f[this._f.length-1].t:null},
  failed(){const f=this._f[this._f.length-1];return!!f&&(f.bad.has(0)||f.bad.has(1))},
  progress(){let n=0,all=0;for(const f of this._f)for(const i of this._need()){if(i>1&&!f.len[i])continue;all++;if(f.tex.has(i)||f.bad.has(i))n++}return[n,all]},
  _ok:f=>f.tex.has(0)&&f.tex.has(1),
  _level(){const d=360/(256*2**this._map.getZoom()*Math.min(2,window.devicePixelRatio||1));return d<.014?2:d<.03?1:0},
  _tiles(){const l=SM_LEVELS[this._level()];if(l.k===4)return[];const b=this._map.getBounds(),x=v=>Math.floor((v+130)*100/l.k/l.w),y=v=>Math.floor((55-v)*100/l.k/l.h),o=[];
    for(let r=Math.max(0,y(b.getNorth()));r<=Math.min(l.r-1,y(b.getSouth()));r++)for(let c=Math.max(0,x(b.getWest()));c<=Math.min(l.c-1,x(b.getEast()));c++)o.push(l.at+r*l.c+c);return o},
  _need(){return[0,1,...this._tiles()]},
  // download what this view needs: the newest scan first, then the rest of the loop from new to old, then the sharp tiles
  _want(){if(!this._map||!this._f.length)return;const run=++this._run,T=this._tiles(),F=[...this._f].reverse(),jobs=[];let n=0;for(const f of this._f)n+=f.tex.size;
    if(n>150)for(const f of this._f)for(const [i,t] of f.tex)if(i>1&&!T.includes(i)){if(t&&t!==this._none)this._gl.deleteTexture(t);f.tex.delete(i)}
    const add=(f,i,j)=>{if(i>1&&!f.len[i])return;if(!f.tex.has(i)&&!f.busy.has(i))jobs.push([f,i,j||i])};
    for(const f of F)f.bad.clear();add(F[0],0,1);T.forEach(i=>add(F[0],i));F.slice(1).forEach(f=>add(f,0,1));F.slice(1).forEach(f=>T.forEach(i=>add(f,i)));
    const next=async()=>{while(jobs.length&&run===this._run&&!this._dead){const [f,i,j]=jobs.shift();if(f.tex.has(i))continue;f.busy.add(i);
        try{await smTry(()=>this._get(f,i,j),[600,1500,3000])}catch(e){f.bad.add(i)}
        f.busy.delete(i);if(this._map)this.fire("progress")}};
    for(let k=0;k<8;k++)next();this.redraw()},
  async _get(f,i,j){const o=f.off[i],end=f.off[j]+f.len[j],r=await fetch(`${SM_BASE}${f.name}.pk`,{headers:{Range:`bytes=${o}-${end-1}`}});if(!r.ok)throw Error(r.status);
    let b=await r.arrayBuffer();if(r.status===200)b=b.slice(o,end);                       // a server that ignores Range sends the whole file
    const im=[];for(let k=i;k<=j;k++)im.push(await createImageBitmap(new Blob([b.slice(f.off[k]-o,f.off[k]-o+f.len[k])],{type:k?"image/webp":"image/png"}),{premultiplyAlpha:"none",colorSpaceConversion:"none"}));
    if(this._dead||this._by.get(f.name)!==f)return;
    im.forEach((m,k)=>{const n=i+k;if(!n)f.m=[m.width,m.height];f.tex.set(n,this._tex(n?this._gl.LUMINANCE:this._gl.RGB,m));m.close()});this.redraw()},
  _place(){const m=this._map;if(!m)return;const z=m.getSize(),d=Math.min(this._dots||2,window.devicePixelRatio||1),cv=this._cv,w=Math.round(z.x*d),h=Math.round(z.y*d);
    if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;cv.style.width=z.x+"px";cv.style.height=z.y+"px"}
    this._tl=m.containerPointToLatLng([0,0]);this._z=m.getZoom();L.DomUtil.setPosition(cv,m.containerPointToLayerPoint([0,0]));this._paint()},
  // Leaflet's zoom animation: stretch the picture along with the map, then draw it again when it ends
  _anim(e){const m=this._map;if(!m)return;const k=m.getZoomScale(e.zoom,this._z);L.DomUtil.setTransform(this._cv,m._latLngToNewLayerPoint(this._tl,e.zoom,e.center),k)},
  draw(t){this._t=t;this._paint()},
  redraw(){if(this._raf)return;this._raf=setTimeout(()=>{this._raf=0;this._paint()},0)},
  _paint(){const gl=this._gl,F=this._f,cv=this._cv;if(this._dead||!this._map||!this._tl)return;gl.viewport(0,0,cv.width,cv.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);
    let k=0;while(k<F.length-2&&F[k+1].t<=this._t)k++;let a=F[k],b=F[k+1]||a;if(!a)return;let f=b===a?0:Math.max(0,Math.min(1,(this._t-a.t)/(b.t-a.t)));
    if(!this._ok(a))a=b;if(!this._ok(b))b=a;if(!this._ok(a))return;if(a===b||f===1){a=b;f=0}
    const u=this._u,z=this._map.getSize(),px=256*2**this._z/360,mins=(b.t-a.t)/6e4;
    gl.uniform4f(u.v,this._tl.lng,smMerc(this._tl.lat),2*px/z.x,2*px/z.y);gl.uniform1f(u.f,f);gl.uniform1f(u.op,this.options.opacity);gl.uniform1f(u.weak,this.options.weak?1:0);gl.uniform2f(u.m,b.m[0],b.m[1]);
    const bind=(i,t)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t)};bind(2,b.tex.get(0));bind(3,this._lut);
    const quad=(l,i,x0,y0,x1,y1)=>{const c=(i-l.at)%l.c,r=Math.floor((i-l.at)/l.c);bind(0,a.len[i]?a.tex.get(i):this._none);bind(1,b.len[i]?b.tex.get(i):this._none);
      gl.uniform4f(u.o,c*l.w*l.k,r*l.h*l.k,l.k,mins);gl.uniform2f(u.s,l.w+2*SM_PAD,l.h+2*SM_PAD);gl.uniform4f(u.q,x0/100-130,smMerc(55-y0/100),x1/100-130,smMerc(55-y1/100));gl.drawArrays(gl.TRIANGLE_STRIP,0,4)};
    const T=this._tiles(),l=SM_LEVELS[this._level()];if(!T.length)return quad(SM_LEVELS[0],1,0,0,7000,3500);
    for(const i of T){const c=(i-l.at)%l.c,r=Math.floor((i-l.at)/l.c),q=[c*l.w*l.k,r*l.h*l.k,Math.min(7000,(c+1)*l.w*l.k),Math.min(3500,(r+1)*l.h*l.k)];
      if(!a.len[i]&&!b.len[i])continue;                                                   // nothing falling there in either scan
      const sharp=x=>!x.len[i]||x.tex.has(i);quad(...(sharp(a)&&sharp(b)?[l,i]:[SM_LEVELS[0],1]),...q)}}
});
