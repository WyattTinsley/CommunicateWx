/* Full soundings (Models page, Observations) and the weather balloon tab on Observations.
   A profile is a list from the ground up: {p mb, t °C, d °C, ws kt, wd °, z m}. sndCalc() works out the numbers, fullSnd() draws them. */
(function(){
const K0=273.15,RD=287.05,G9=9.80665,CP=1005.7,KA=RD/CP,KT=.514444,ip=(a,b,t)=>a+(b-a)*t;
const es=t=>6.112*Math.exp(17.67*t/(t+243.5)),mix=(t,p)=>{const e=Math.min(es(t),p*.9);return .62197*e/(p-e)},tv=(t,d,p)=>{const w=d==null?0:mix(d,p);return(t+K0)*(1+w/.62197)/(1+w)};
const dewOf=(w,p)=>{const e=w*p/(.62197+w),l=Math.log(Math.max(e,1e-6)/6.112);return 243.5*l/(17.67-l)};
// lifted condensation level (Bolton 1980), and the cooling of a saturated parcel as the pressure falls
const lclOf=(t,d,p)=>{const T=t+K0,D=d+K0,TL=1/(1/(D-56)+Math.log(T/D)/800)+56;return{t:TL-K0,p:p*Math.pow(TL/T,1/KA)}};
const dtdp=(t,p)=>{const T=t+K0,r=mix(t,p),L=2.501e6;return(RD*T+L*r)/(CP+L*L*r*.62197/(RD*T*T))/p};
const moist=(t,p0,p1)=>{let n=Math.max(1,Math.ceil(Math.abs(p1-p0)/5)),h=(p1-p0)/n,p=p0;for(let i=0;i<n;i++){const k1=dtdp(t,p),k2=dtdp(t+h/2*k1,p+h/2);t+=h*k2;p+=h}return t};
const thetaE=(t,d,p)=>{const L=lclOf(t,d,p),r=mix(d,p),T=t+K0,TL=L.t+K0;return T*Math.pow(1000/p,.2854*(1-.28*r))*Math.exp((3.376/TL-.00254)*1000*r*(1+.81*r))};
const wetbulb=(t,d,p)=>{if(d==null)return null;const L=lclOf(t,Math.min(d,t),p);return moist(L.t,L.p,p)};
window.sndCalc=function(src){
  const P=src.filter(o=>o.p!=null&&o.t!=null).map(o=>({...o,d:o.d==null?null:Math.min(o.d,o.t)})),s=P[0];
  P.forEach((o,i)=>{if(o.z==null)o.z=i?P[i-1].z+RD*(tv(o.t,o.d,o.p)+tv(P[i-1].t,P[i-1].d,P[i-1].p))/2/G9*Math.log(P[i-1].p/o.p):0});
  P.forEach(o=>{o.a=o.z-s.z;if(o.ws!=null&&o.wd!=null){const r=o.wd*Math.PI/180;o.u=-o.ws*Math.sin(r);o.v=-o.ws*Math.cos(r)}});
  const at=(k,key,x)=>{const L=P.filter(o=>o[key]!=null);if(L.length<2)return null;const up=k==="a";if(up?x<L[0].a-1||x>L[L.length-1].a:x>L[0].p+.1||x<L[L.length-1].p)return null;
    for(let i=1;i<L.length;i++)if(up?L[i].a>=x:L[i].p<=x){const f=up?(x-L[i-1].a)/(L[i].a-L[i-1].a||1):Math.log(L[i-1].p/x)/Math.log(L[i-1].p/L[i].p);return ip(L[i-1][key],L[i][key],f)}return null};
  const byP=(key,p)=>at("p",key,p),byA=(key,a)=>at("a",key,a),top=P[P.length-1].p;
  // ---- parcels
  function lift(p0,t0,d0){const L=lclOf(t0,d0,p0),w=mix(d0,p0),pts=[];let cape=0,cin=0,neg=0,cur=null,best=null,tp=L.t,lp=L.p,prev=null;const ps=[];for(let p=p0;p>=Math.max(top,100);p-=5)ps.push(p);ps.push(L.p);ps.sort((a,b)=>b-a);const layers=[];
    for(const p of ps){let T,D;if(p>=L.p-.001){T=(t0+K0)*Math.pow(p/p0,KA)-K0;D=dewOf(w,p)}else{tp=moist(tp,lp,p);lp=p;T=tp;D=tp}
      const et=byP("t",p),ed=byP("d",p);if(et==null)continue;const b=tv(T,D,p)-tv(et,ed,p),o={p,t:T,b};
      if(prev){const dl=Math.log(prev.p/p),seg=(x,y,l)=>RD*(x+y)/2*l;if(prev.b*b<0){const f=prev.b/(prev.b-b),pc=prev.p*Math.exp(-dl*f);layers.push([prev.p,pc,seg(prev.b,0,dl*f)],[pc,p,seg(0,b,dl*(1-f))])}else layers.push([prev.p,p,seg(prev.b,b,dl)])}
      pts.push(o);prev=o}
    // neighboring slices of the same sign are one layer; the layer with the most energy above the condensation level counts as the storm's
    const M=[];layers.forEach(l=>{const q=M[M.length-1];if(q&&Math.sign(q[2])===Math.sign(l[2])){q[1]=l[1];q[2]+=l[2]}else M.push([...l])});
    // energy the parcel gets below its condensation level isn't counted
    const pos=M.filter(l=>l[2]>0&&l[1]<L.p).map(l=>{if(l[0]<=L.p)return l;let e=0;layers.forEach(q=>{if(q[0]<=L.p+.001&&q[0]<=l[0]&&q[1]>=l[1]&&q[2]>0)e+=q[2]});return[L.p,l[1],e]});
    pos.forEach(l=>{cape+=l[2];if(!best||l[2]>best[2])best=l});if(cape<1)best=null;
    if(best)layers.forEach(l=>{if(l[0]>best[0]+.001&&l[2]<0)cin+=l[2]});
    const h2=p=>{const z=byP("a",p);return z==null?null:z};
    return{p0,t0,d0,cape:Math.round(best?cape:0),cin:Math.round(best?cin:0),lcl:h2(L.p),lclp:L.p,lfc:best?h2(best[0]):null,lfcp:best&&best[0],el:best?h2(best[1]):null,elp:best&&best[1],pts}}
  const R={prof:P,top,byP,byA},wet=s.d!=null;
  if(wet){R.sb=lift(s.p,s.t,s.d);
    let sw=0,st=0,n=0;for(let p=s.p;p>=s.p-100;p-=5){const t=byP("t",p),d=byP("d",p);if(t==null||d==null)continue;sw+=mix(d,p);st+=(t+K0)*Math.pow(1000/p,KA);n++}
    if(n){const w=sw/n,t=st/n*Math.pow(s.p/1000,KA)-K0;R.ml=lift(s.p,t,Math.min(t,dewOf(w,s.p)))}
    let bp=s.p,be=0;for(let p=s.p;p>=s.p-300;p-=5){const t=byP("t",p),d=byP("d",p);if(t==null||d==null)continue;const e=thetaE(t,d,p);if(e>be){be=e;bp=p}}R.mu=lift(bp,byP("t",bp),byP("d",bp));
    let w=0;for(let i=1;i<P.length;i++){const a=P[i-1],b=P[i];if(a.d==null||b.d==null)continue;w+=(mix(a.d,a.p)+mix(b.d,b.p))/2*(a.p-b.p)*100/G9}R.pwat=w/25.4;
    R.wb=P.filter(o=>o.d!=null&&o.p>=300).map(o=>({p:o.p,a:o.a,t:wetbulb(o.t,o.d,o.p)}))}
  // ---- winds: shear, storm motion (Bunkers 2000) and helicity
  const wAt=a=>{const u=byA("u",a),v=byA("v",a);return u==null||v==null?null:[u,v]},w0=wAt(0),sh=a=>{const w=wAt(a);return w&&w0?Math.hypot(w[0]-w0[0],w[1]-w0[1]):null},mean=(a,b)=>{let u=0,v=0,n=0;for(let z=a;z<=b;z+=100){const w=wAt(z);if(w){u+=w[0];v+=w[1];n++}}return n>((b-a)/200)?[u/n,v/n]:null};
  R.sh1=sh(1000);R.sh3=sh(3000);R.sh6=sh(6000);const mw=mean(0,6000),lo=mean(0,500),hi=mean(5500,6000);
  if(mw&&lo&&hi){const x=hi[0]-lo[0],y=hi[1]-lo[1],m=Math.hypot(x,y)||1,D=7.5/KT;R.mw=mw;R.rm=[mw[0]+D*y/m,mw[1]-D*x/m];R.lm=[mw[0]-D*y/m,mw[1]+D*x/m];
    const srh=t=>{let q=0;for(let z=0;z<t;z+=50){const a=wAt(z),b=wAt(z+50);if(!a||!b)return null;q+=(b[0]-R.rm[0])*(a[1]-R.rm[1])-(a[0]-R.rm[0])*(b[1]-R.rm[1])}return q*KT*KT};R.srh1=srh(1000);R.srh3=srh(3000)}
  R.wind=wAt;
  // ---- temperature layers
  const cross=(L,v)=>{const o=[];for(let i=1;i<L.length;i++)if((L[i-1].t-v)*(L[i].t-v)<0||L[i].t===v)o.push(ip(L[i-1].a,L[i].a,(L[i-1].t-v)/(L[i-1].t-L[i].t||1)));return o};
  const low=P.filter(o=>o.p>=300);R.fz=cross(low,0);if(R.wb)R.wbz=cross(R.wb,0);
  const lr=(a,b)=>a&&b&&a.t!=null&&b.t!=null&&b.a>a.a?(a.t-b.t)/(b.a-a.a)*1000:null,pt=p=>({t:byP("t",p),a:byP("a",p)});
  R.lr75=lr(pt(700),pt(500));R.lr03=lr({t:s.t,a:0},{t:byA("t",3000),a:3000});
  const g1=cross(low,-12),g2=cross(low,-18);if(g1.length&&g2.length){const b=g1[g1.length-1],t=g2[g2.length-1];if(t>b){R.dgz=[b,t];let n=0,m=0;for(let z=b;z<=t;z+=50){const T=byA("t",z),d=byA("d",z);if(T!=null&&d!=null){m++;if(T-d<=2.5)n++}}R.dgw=m?n/m:null}}
  if(R.sb&&R.srh1!=null&&R.sh6!=null){const lc=R.sb.lcl??9999,s6=R.sh6*KT;R.stp=R.sb.cape/1500*Math.max(0,Math.min(1,(2000-lc)/1000))*R.srh1/150*(s6<12.5?0:Math.min(1.5,s6/20))}
  if(R.mu&&R.srh3!=null&&R.sh6!=null){const s6=R.sh6*KT;R.scp=R.mu.cape/1000*R.srh3/50*(s6<10?0:Math.min(1,s6/20))}
  return R};
// ---------------------------------------------------------------- drawing
const COL=()=>dark()?{ink:"#dde3ea",mute:"#93a5b5",gr:"#2e3a47",ad:"#4a3d30",bg:"#121c27",t:"#ff7a68",d:"#54c98a",wb:"#57b8e6",par:"#f2c14a",cape:"rgba(255,122,104,.28)",cin:"rgba(87,184,230,.25)",dgz:"rgba(150,130,240,.2)",f:"#c9a6ff"}
  :{ink:"#1b2430",mute:"#5d6d7c",gr:"#d8dee5",ad:"#efdfcc",bg:"#ffffff",t:"#d62a22",d:"#1f9d55",wb:"#1f86c4",par:"#a86a00",cape:"rgba(214,42,34,.18)",cin:"rgba(31,134,196,.17)",dgz:"rgba(110,80,210,.13)",f:"#7a3fd0"};
function barb(ws,wd,x,y,ink){const g=S_("g",{transform:`translate(${x},${y})`});if(ws<2.5){g.append(S_("circle",{r:3.5,fill:"none",stroke:ink}));return g}
  const r=wd*Math.PI/180,len=27,ux=Math.sin(r),uy=-Math.cos(r),px=-uy,py=ux;g.append(S_("line",{x1:0,y1:0,x2:ux*len,y2:uy*len,stroke:ink,"stroke-width":1.4}));let s=Math.round(ws/5)*5,q=len;
  while(s>=50){g.append(S_("path",{d:`M${ux*q},${uy*q} L${ux*q+px*11},${uy*q+py*11} L${ux*(q-7)},${uy*(q-7)} Z`,fill:ink}));q-=9;s-=50}
  while(s>=10){g.append(S_("line",{x1:ux*q,y1:uy*q,x2:ux*q+px*11+ux*4,y2:uy*q+py*11+uy*4,stroke:ink,"stroke-width":1.4}));q-=5;s-=10}
  if(s>=5){if(q===len)q-=5;g.append(S_("line",{x1:ux*q,y1:uy*q,x2:ux*q+px*6+ux*2,y2:uy*q+py*6+uy*2,stroke:ink,"stroke-width":1.4}))}return g}
function skew(R,over){const C=COL(),W=760,Ht=660,L=46,Rt=W-78,T0=16,B0=Ht-34,P0=1050,P1=100,y=p=>T0+(Math.log(p)-Math.log(P1))/(Math.log(P0)-Math.log(P1))*(B0-T0),x=(t,p)=>L+(t+40)*7.2+(B0-y(p))*.9;
  const svg=S_("svg",{viewBox:`0 0 ${W} ${Ht}`,class:"sndsvg",role:"img","aria-label":"Sounding: temperature and dew point by height"}),id="fs"+Math.random().toString(36).slice(2,8);
  svg.append(S_("rect",{width:W,height:Ht,fill:C.bg}),S_("defs",{},[S_("clipPath",{id},[S_("rect",{x:L,y:T0,width:Rt-L,height:B0-T0})])]));const g=S_("g",{"clip-path":`url(#${id})`});svg.append(g);
  const pOf=a=>{const P=R.prof;for(let i=1;i<P.length;i++)if(P[i].a>=a)return P[i-1].p*Math.pow(P[i].p/P[i-1].p,(a-P[i-1].a)/(P[i].a-P[i-1].a||1));return P1};
  if(R.dgz){const a=y(pOf(R.dgz[0])),b=y(pOf(R.dgz[1]));g.append(S_("rect",{x:L,y:b,width:Rt-L,height:a-b,fill:C.dgz}),T_(L+6,(a+b)/2+4,"Snow growth zone","start",11,C.f))}
  for(let t=-110;t<=50;t+=10)g.append(S_("line",{x1:x(t,P0),y1:y(P0),x2:x(t,P1),y2:y(P1),stroke:t===0?"#3b82f6":C.gr,"stroke-width":t===0?1.6:1}));
  const curve=f=>{let d="";for(let p=P0;p>=P1;p-=25)d+=(d?"L":"M")+x(f(p),p).toFixed(1)+","+y(p).toFixed(1);return d};
  for(let th=-30;th<=170;th+=10)g.append(S_("path",{d:curve(p=>(th+K0)*Math.pow(p/1000,.286)-K0),fill:"none",stroke:C.ad}));
  for(let tw=-10;tw<=30;tw+=10){let d="",t=tw;const a=[];for(let p=1000;p>=200;p-=20){a.push([p,t]);t=moist(t,p,p-20)}d=a.map(([p,q],i)=>(i?"L":"M")+x(q,p).toFixed(1)+","+y(p).toFixed(1)).join("");g.append(S_("path",{d,fill:"none",stroke:C.gr,"stroke-dasharray":"5 4"}))}
  [1000,850,700,500,400,300,250,200,150,100].forEach(p=>svg.append(S_("line",{x1:L,x2:Rt,y1:y(p),y2:y(p),stroke:C.gr}),T_(L-6,y(p)+4,p,"end",11,C.ink)));
  for(let t=-40;t<=40;t+=10)svg.append(T_(x(t,P0),B0+16,t+"°","mid",11,t===0?"#3b82f6":C.ink));svg.append(T_((L+Rt)/2,B0+30,"Temperature (°C)","mid",10.5,C.mute));
  // the shaded energy: warmer than the air around it (red) or colder (blue), between the ground and the storm top
  const m=R.sb&&R.sb.cape>=(R.mu?R.mu.cape*.75:0)?R.sb:R.mu;if(m&&m.cape>=25){const seg=(a,b,col)=>g.append(S_("path",{d:`M${x(a.t,a.p)},${y(a.p)}L${x(b.t,b.p)},${y(b.p)}L${x(R.byP("t",b.p),b.p)},${y(b.p)}L${x(R.byP("t",a.p),a.p)},${y(a.p)}Z`,fill:col}));
    for(let i=1;i<m.pts.length;i++){const a=m.pts[i-1],b=m.pts[i];if(b.p<m.elp-1)break;seg(a,b,b.b>0?C.cape:C.cin)}}
  const line=(L_,k,c,w,dash)=>{const d=L_.filter(o=>o[k]!=null&&o.p>=P1&&o.p<=P0).map((o,i)=>(i?"L":"M")+x(o[k],o.p).toFixed(1)+","+y(o.p).toFixed(1)).join("");if(d)g.append(S_("path",{d,fill:"none",stroke:c,"stroke-width":w,"stroke-linejoin":"round",...(dash?{"stroke-dasharray":dash}:{})}))};
  if(over){line(over,"d",C.d,2,"3 5");line(over,"t",C.t,2,"3 5")}else if(R.wb)line(R.wb,"t",C.wb,1.4);
  if(m&&(m.cape>=25||!over))line(m.pts.filter(o=>o.p>=(m.elp?Math.max(100,m.elp-40):300)),"t",C.par,1.8,"7 4");
  line(R.prof,"d",C.d,2.8);line(R.prof,"t",C.t,2.8);svg.append(S_("rect",{x:L,y:T0,width:Rt-L,height:B0-T0,fill:"none",stroke:C.ink}));
  [[m&&m.cape>=25&&m.lclp,"LCL"],[m&&m.cape>=25&&m.lfcp,"LFC"],[m&&m.cape>=25&&m.elp,"EL"]].forEach(([p,t])=>{if(p&&p>=P1)svg.append(S_("line",{x1:Rt-26,x2:Rt,y1:y(p),y2:y(p),stroke:C.par,"stroke-width":2}),T_(Rt-29,y(p)+4,t,"end",11,C.par,{"font-weight":700}))});
  let ly=1e9;R.prof.forEach((o,i)=>{if(o.ws==null||o.wd==null||o.p<P1)return;const yy=y(o.p);if(ly-yy<(i?21:0))return;ly=yy;svg.append(barb(o.ws,o.wd,Rt+38,yy,C.ink))});return svg}
function hodo(R){const C=COL(),W=380,c=W/2,A=[[0,1000,"#e0402a","0–1 km"],[1000,3000,"#e69a00","1–3 km"],[3000,6000,"#2f9a4c","3–6 km"],[6000,9000,"#2a78d6","6–9 km"]],svg=S_("svg",{viewBox:`0 0 ${W} ${W+22}`,class:"sndhodo",role:"img","aria-label":"Hodograph: how the wind changes with height"});svg.append(S_("rect",{width:W,height:W+22,fill:C.bg}));
  const pts=[];for(let z=0;z<=9000;z+=100){const w=R.wind(z);if(w)pts.push([z,...w])}if(pts.length<5){svg.append(T_(c,c,"No wind data","mid",13,C.mute));return svg}
  const mx=Math.max(20,...pts.map(p=>Math.hypot(p[1],p[2])),...(R.rm?[Math.hypot(...R.rm),Math.hypot(...R.lm)]:[])),st=mx>90?30:mx>45?20:10,rings=Math.ceil(mx/st),s=(c-12)/(rings*st),X=u=>c+u*s,Y=v=>c-v*s;
  for(let r=1;r<=rings;r++)svg.append(S_("circle",{cx:c,cy:c,r:r*st*s,fill:"none",stroke:C.gr}),T_(c+3,c+r*st*s-3,r*st+" kt","start",10,C.mute));svg.append(S_("line",{x1:12,x2:W-12,y1:c,y2:c,stroke:C.gr}),S_("line",{y1:12,y2:W-12,x1:c,x2:c,stroke:C.gr}));
  A.forEach(([a,b,col,t],i)=>{const d=pts.filter(p=>p[0]>=a&&p[0]<=b).map((p,k)=>(k?"L":"M")+X(p[1]).toFixed(1)+","+Y(p[2]).toFixed(1)).join("");if(d)svg.append(S_("path",{d,fill:"none",stroke:col,"stroke-width":3,"stroke-linejoin":"round"}));svg.append(S_("rect",{x:14+i*92,y:W+7,width:12,height:4,fill:col}),T_(30+i*92,W+13,t,"start",11,C.ink))});
  const dot=(w,t,l)=>{if(w)svg.append(S_("circle",{cx:X(w[0]),cy:Y(w[1]),r:4.5,fill:"none",stroke:C.ink,"stroke-width":2}),T_(X(w[0])+(l?-8:8),Y(w[1])+4,t,l?"end":"start",11,C.ink,{"font-weight":700}))};dot(R.rm,"Right mover",R.lm&&R.lm[0]>R.rm[0]);dot(R.lm,"Left mover",R.lm&&R.lm[0]<=R.rm[0]);return svg}
const ft=m=>m==null?null:(Math.round(m*3.28084/100)*100).toLocaleString()+" ft",cz=(v,u="",d=0)=>v==null||!isFinite(v)?"–":(+v.toFixed(d)===0?(0).toFixed(d):v.toFixed(d))+u,mot=w=>w?`${Math.round((270-Math.atan2(w[1],w[0])*180/Math.PI+360)%360)}° at ${Math.round(Math.hypot(...w))} kt`:"–";
function rows(R){const pr=(n,q)=>[n,q?cz(q.cape):"–",q?cz(q.cin):"–",q?ft(q.lcl)||"–":"–",q&&ft(q.lfc)||"none",q&&ft(q.el)||"none"];return{
  par:[pr("From the ground",R.sb),pr("Lowest 100 mb",R.ml),pr("Most unstable",R.mu)],
  wind:[["Shear, ground to 1 km",cz(R.sh1," kt")],["Shear, ground to 3 km",cz(R.sh3," kt")],["Shear, ground to 6 km",cz(R.sh6," kt")],["Spin (SRH), 0–1 km",cz(R.srh1," m²/s²")],["Spin (SRH), 0–3 km",cz(R.srh3," m²/s²")],["Storm motion, right mover",mot(R.rm)],["Storm motion, left mover",mot(R.lm)],["Supercell composite",cz(R.scp,"",1)],["Significant tornado (fixed)",cz(R.stp,"",1)]],
  cold:[["Moisture in the column",cz(R.pwat," in",2)],["Freezing level",R.fz.length?R.fz.map(ft).slice(0,3).join(", "):"at or below the ground"],["Wet-bulb zero",R.wbz&&R.wbz.length?R.wbz.map(ft).slice(0,3).join(", "):R.wb?"at or below the ground":"–"],["Snow growth zone",R.dgz?`${ft(R.dgz[0])} to ${ft(R.dgz[1])}`:"–"],["How wet that zone is",R.dgw==null?"–":R.dgw>.7?"moist, good for big flakes":R.dgw>.25?"partly moist":"dry"],["Lapse rate, 700–500 mb",cz(R.lr75,"°C/km",1)],["Lapse rate, 0–3 km",cz(R.lr03,"°C/km",1)]]}}
/** The Full view. `o`: {title, over: a second profile drawn dashed, overName} */
window.fullSnd=function(prof,o){const R=sndCalc(prof),V=rows(R),sk=skew(R,o.over),hd=hodo(R),C=COL(),tbl=L=>h("table",{class:"fs-t"},L.map(([a,b])=>h("tr",{},[h("th",{text:a}),h("td",{text:b})])));
  const leg=[[C.t,"Temperature"],[C.d,"Dew point"],...(o.over?[]:[[C.wb,"Wet bulb"]]),[C.par,"Rising air (dashed)"]].map(([c,t])=>{const i=h("i");i.style.background=c;return h("span",{},[i,t])});if(o.over)leg.push(h("span",{text:`Dotted: ${o.overName}`}));
  const csv=()=>[o.title,"",["Pressure (mb)","Height (ft)","Temp (°C)","Dew point (°C)","Wind from (°)","Wind (kt)"].join("\t"),...R.prof.map(q=>[q.p,Math.round(q.z*3.28084),q.t,q.d,q.wd==null?null:Math.round(q.wd),q.ws==null?null:Math.round(q.ws)].map(v=>v==null?"":v).join("\t")),"",["Parcel","CAPE (J/kg)","CIN (J/kg)","LCL","LFC","EL"].join("\t"),...V.par.map(r=>r.join("\t")),"",...[...V.wind,...V.cold].map(r=>r.join("\t"))].join("\n");
  const flash=(b,t)=>{const w=b.textContent;b.textContent=t;setTimeout(()=>b.textContent=w,1800)};
  const save=h("button",{class:"btn2",text:"Save picture",async onclick(){try{const cv=await picture(o.title,sk,hd,V,C),bl=await new Promise(r=>cv.toBlob(r,"image/png")),a=h("a",{href:URL.createObjectURL(bl),download:o.title.replace(/[^\w]+/g,"-").toLowerCase()+".png"});a.click();setTimeout(()=>URL.revokeObjectURL(a.href),9e3)}catch(e){flash(save,"Couldn't save it")}}});
  const copy=h("button",{class:"btn2",text:"Copy numbers",async onclick(){try{await navigator.clipboard.writeText(csv());flash(copy,"Copied")}catch(e){flash(copy,"Couldn't copy")}}});
  return h("div",{class:"fs"},[h("div",{class:"fs-l"},[sk,h("div",{class:"fs-key"},leg)]),h("div",{class:"fs-r"},[hd,h("div",{class:"fs-b"},[save,copy])]),
    h("div",{class:"fs-n"},[h("div",{class:"fs-pw"},[h("h3",{text:"Storm energy"}),h("table",{class:"fs-t fs-p"},[h("tr",{},["Air starting…","CAPE","CIN","LCL","LFC","EL"].map(t=>h("th",{text:t}))),...V.par.map(r=>h("tr",{},r.map((c,i)=>h(i?"td":"th",{text:c}))))])]),
      h("div",{},[h("h3",{text:"Wind and spin"}),tbl(V.wind)]),h("div",{},[h("h3",{text:"Moisture, freezing and snow"}),tbl(V.cold)])])])};
const img=(svg,w,ht)=>new Promise((ok,no)=>{const s=svg.cloneNode(true);s.setAttribute("xmlns","http://www.w3.org/2000/svg");s.setAttribute("width",w);s.setAttribute("height",ht);s.setAttribute("font-family","Barlow, Arial, sans-serif");const i=new Image();i.onload=()=>ok(i);i.onerror=no;i.src="data:image/svg+xml;charset=utf-8,"+encodeURIComponent(new XMLSerializer().serializeToString(s))});
async function picture(title,sk,hd,V,C){const W=1320,H=1010,c=document.createElement("canvas");c.width=W*1.5;c.height=H*1.5;const x=c.getContext("2d");x.scale(1.5,1.5);x.fillStyle=C.bg;x.fillRect(0,0,W,H);x.fillStyle="#0a1b30";x.fillRect(0,0,W,46);const F=(s,w=600)=>x.font=`${w} ${s}px Barlow, Arial, sans-serif`;x.textBaseline="middle";
  x.fillStyle="#fff";F(20,700);x.fillText(title,18,24);x.textAlign="right";x.fillStyle="#f2a900";F(15);x.fillText("communicatewx.com",W-18,24);x.textAlign="left";
  const [a,b]=await Promise.all([img(sk,1520,1320),img(hd,760,804)]);x.drawImage(a,8,54,876,761);x.drawImage(b,898,56,408,432);
  const T=(L,X,Y,w)=>L.forEach(([k,v],i)=>{x.fillStyle=C.mute;F(14);x.textAlign="left";x.fillText(k,X,Y+i*24);x.fillStyle=C.ink;F(14.5,700);x.textAlign="right";x.fillText(v,X+w,Y+i*24)});T(V.wind,900,520,400);T(V.cold,900,520+V.wind.length*24+22,400);x.textAlign="left";
  const cx=[20,250,360,470,610,750];["Air starting…","CAPE","CIN","LCL","LFC","EL"].forEach((t,i)=>{x.fillStyle=C.mute;F(14);x.fillText(t,cx[i],850)});V.par.forEach((r,k)=>r.forEach((t,i)=>{x.fillStyle=i?C.ink:C.mute;F(15,i?700:600);x.fillText(t,cx[i],880+k*28)}));return c}
// a model profile from Open-Meteo's hourly block at index i
window.omProf=(H,i,el)=>{const sp=H.surface_pressure[i],q=(k,p)=>(H[`${k}_${p}hPa`]||[])[i];return[{p:sp,t:H.temperature_2m[i],d:H.dew_point_2m[i],ws:H.wind_speed_10m[i],wd:H.wind_direction_10m[i],z:el},...SND_P.filter(p=>p<sp-3).map(p=>({p,t:q("temperature",p),d:q("dew_point",p),ws:q("wind_speed",p),wd:q("wind_direction",p),z:q("geopotential_height",p)}))].filter(o=>o.t!=null&&o.p)};
// ---------------------------------------------------------------- weather balloons (Observations)
const SITES="ABQ Albuquerque NM 35.04 -106.62|ABR Aberdeen SD 45.45 -98.41|ALB Albany NY 42.69 -73.83|AMA Amarillo TX 35.23 -101.7|APX Gaylord MI 44.91 -84.72|BIS Bismarck ND 46.77 -100.75|BMX Birmingham AL 33.18 -86.78|BNA Nashville TN 36.25 -86.57|BOI Boise ID 43.57 -116.21|BRO Brownsville TX 25.92 -97.42|BUF Buffalo NY 42.94 -78.72|CAR Caribou ME 46.87 -68.01|CHS Charleston SC 32.9 -80.03|CRP Corpus Christi TX 27.77 -97.5|DDC Dodge City KS 37.76 -99.97|DRT Del Rio TX 29.37 -100.92|DTX Detroit MI 42.7 -83.47|DVN Davenport IA 41.61 -90.58|EPZ El Paso TX 31.87 -106.7|FFC Atlanta GA 33.36 -84.57|FGZ Flagstaff AZ 35.23 -111.82|FWD Fort Worth TX 32.83 -97.3|GGW Glasgow MT 48.21 -106.63|GJT Grand Junction CO 39.12 -108.53|GRB Green Bay WI 44.48 -88.13|GSO Greensboro NC 36.08 -79.95|GYX Portland ME 43.89 -70.26|IAD Washington DC 38.98 -77.49|ILN Wilmington OH 39.42 -83.82|ILX Lincoln IL 40.15 -89.34|INL International Falls MN 48.56 -93.4|JAN Jackson MS 32.32 -90.08|JAX Jacksonville FL 30.48 -81.7|KEY Key West FL 24.55 -81.79|LBF North Platte NE 41.13 -100.68|LCH Lake Charles LA 30.13 -93.22|LIX New Orleans LA 30.34 -89.83|LKN Elko NV 40.86 -115.74|LZK Little Rock AR 34.84 -92.26|MAF Midland TX 31.94 -102.19|MFL Miami FL 25.75 -80.38|MFR Medford OR 42.38 -122.87|MHX Morehead City NC 34.78 -76.88|MPX Minneapolis MN 44.85 -93.57|NKX San Diego CA 32.85 -117.12|OAK Oakland CA 37.73 -122.22|OAX Omaha NE 41.32 -96.37|OKX Long Island NY 40.87 -72.86|OTX Spokane WA 47.68 -117.63|OUN Norman OK 35.18 -97.44|PIT Pittsburgh PA 40.53 -80.22|PSR Phoenix AZ 33.45 -111.95|REV Reno NV 39.57 -119.8|RIW Riverton WY 43.06 -108.48|RNK Blacksburg VA 37.2 -80.41|SGF Springfield MO 37.24 -93.4|SHV Shreveport LA 32.45 -93.84|SLC Salt Lake City UT 40.77 -111.96|SLE Salem OR 44.92 -123.01|TBW Tampa FL 27.7 -82.4|TFX Great Falls MT 47.46 -111.38|TOP Topeka KS 39.07 -95.62|TUS Tucson AZ 32.23 -110.96|UIL Quillayute WA 47.95 -124.55|UNR Rapid City SD 44.07 -103.21|VBG Vandenberg CA 34.75 -120.57|VEF Las Vegas NV 36.05 -115.18|WAL Wallops Island VA 37.94 -75.47|XMR Cape Canaveral FL 28.47 -80.55|PADQ Kodiak AK 57.75 -152.49|PAKN King Salmon AK 58.68 -156.65|PANC Anchorage AK 61.16 -150.01|PANT Annette AK 55.04 -131.57|PABE Bethel AK 60.78 -161.84|PABR Utqiagvik AK 71.29 -156.78|PAFA Fairbanks AK 64.82 -147.88|PAMC McGrath AK 62.95 -155.6|PAOM Nome AK 64.5 -165.43|PAOT Kotzebue AK 66.89 -162.6|PAYA Yakutat AK 59.51 -139.67|PHLI Lihue HI 21.99 -159.34|PHTO Hilo HI 19.72 -155.05|TJSJ San Juan PR 18.43 -66"
  .split("|").map(r=>{const m=/^(\S+) (.+) (\S\S) (\S+) (\S+)$/.exec(r);return{id:m[1].length===3?"K"+m[1]:m[1],n:m[2],st:m[3],lat:+m[4],lon:+m[5]}});
const MODELS=[["","None"],["gfs_global","GFS"],["ecmwf_ifs025","Euro (ECMWF IFS)"],["ncep_hrrr_conus","HRRR"],["gem_global","CMC GDPS"],["gem_regional","CMC RGEM"],["icon_global","ICON"],["ecmwf_aifs025_single","ECMWF AIFS"]];
window.balloons=function(box){
  const S={site:null,t:null,m:""},C={},J=ms=>C[ms]||(C[ms]=fetch(`https://mesonet.agron.iastate.edu/json/raob.py?ts=${new Date(ms).toISOString().slice(0,16).replace(/[-T:]/g,"")}`).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(j=>{const o={};(j.profiles||[]).forEach(p=>{const L=p.profile.filter(x=>x.tmpc!=null&&x.pres).map(x=>({p:x.pres,t:x.tmpc,d:x.dwpc,ws:x.sknt,wd:x.drct,z:x.hght}));if(L.length>9)o[p.station]=L});return o}).catch(e=>{delete C[ms];throw e}));
  const base=Math.floor(Date.now()/432e5)*432e5,times=Array.from({length:10},(_,i)=>base-i*432e5),lab=ms=>`${new Date(ms).toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric"})} (${String(new Date(ms).getUTCHours()).padStart(2,"0")}Z)`;
  const ts=h("select",{"aria-label":"Launch time",onchange(){S.t=+ts.value;draw()}},times.map(t=>h("option",{value:t,text:lab(t)}))),ms=h("select",{"aria-label":"Model to draw on top",onchange(){S.m=ms.value;view()}},MODELS.map(([k,t])=>h("option",{value:k,text:t})));
  const mapEl=h("div",{class:"ob-map bl-map"}),out=h("div",{class:"bl-out"}),msg=h("span",{class:"ob-when"});
  box.replaceChildren(h("div",{class:"tl-bar bl-bar"},[h("label",{class:"selb"},[h("span",{text:"Launch"}),ts]),h("label",{class:"selb"},[h("span",{text:"Forecast on top"}),ms]),msg]),mapEl,out,
    h("p",{class:"note"},["Real balloon readings, launched twice a day, from the National Weather Service through the ",h("a",{href:"https://mesonet.agron.iastate.edu/",target:"_blank",rel:"noopener",text:"Iowa Environmental Mesonet"}),". They show up about two hours after launch. Model forecasts from ",h("a",{href:"https://open-meteo.com/",target:"_blank",rel:"noopener",text:"Open-Meteo"})," (CC BY 4.0)."]));
  const map=L.map(mapEl,{zoomSnap:.5,minZoom:3}).setView([38.5,-96],innerWidth<700?3.5:4.5);wheelGuard(map,mapEl);baseMap(map);fixSize(map,mapEl);const pins=L.layerGroup().addTo(map);let D={},seq=0;
  const plot=()=>{pins.clearLayers();SITES.forEach(s=>{const on=!!D[s.id],me=S.site===s;L.circleMarker([s.lat,s.lon],{radius:me?10:on?7:4,color:me?"#0a1b30":"#fff",weight:me?3:1.5,fillColor:on?"#f2a900":"#8a97a5",fillOpacity:on?1:.6}).bindTooltip(`${s.n}, ${s.st}${on?"":" · no balloon at this time"}`).on("click",()=>{S.site=s;plot();view();out.scrollIntoView({block:"nearest",behavior:"smooth"})}).addTo(pins)})};
  async function draw(){const q=++seq;msg.textContent="Loading the balloons…";try{const d=await J(S.t);if(q!==seq)return;D=d}catch(e){if(q!==seq)return;D={};plot();msg.textContent="";out.replaceChildren(h("p",{class:"note",text:"The balloon data isn't answering right now. Try again in a minute."}));return}
    msg.textContent=`${SITES.filter(s=>D[s.id]).length} balloons`;plot();view()}
  async function view(){const s=S.site,P=D[s.id],q=++seq;if(!P){out.replaceChildren(h("p",{class:"note",text:`No balloon from ${s.n}, ${s.st} at this time. Yellow dots have one.`}));return}
    let over=null,why="";const mn=(MODELS.find(x=>x[0]===S.m)||[])[1];
    if(S.m){out.classList.add("bl-wait");try{over=await model(s,S.t,S.m)}catch(e){why=String(e.message)==="429"?"The free forecast service is busy right now. Try again in a minute.":`${mn} doesn't have a forecast for this spot and time.`}out.classList.remove("bl-wait");if(q!==seq)return}
    const title=`${s.n}, ${s.st} balloon · ${lab(S.t)}`,by=(L,k,p)=>{for(let i=0;i<L.length;i++){if(Math.abs(L[i].p-p)<.6&&L[i][k]!=null)return L[i][k];if(i&&L[i].p<p&&L[i-1].p>p&&L[i][k]!=null&&L[i-1][k]!=null){const f=Math.log(L[i-1].p/p)/Math.log(L[i-1].p/L[i].p);return L[i-1][k]+(L[i][k]-L[i-1][k])*f}}return null};
    const lv=[1000,925,850,700,500,400,300,250,200,100].filter(p=>by(P,"t",p)!=null),n1=v=>v==null?"–":v.toFixed(1),df=(a,b)=>a==null||b==null?"–":(b-a>0?"+":"")+(b-a).toFixed(1),near=(L,p)=>L.filter(o=>o.ws!=null&&o.wd!=null).reduce((a,o)=>!a||Math.abs(o.p-p)<Math.abs(a.p-p)?o:a,null);
    const head=["Level","Height","Temp °C","Dew point °C","Wind",...(over?[mn+" temp","Miss"]:[])];
    const tb=h("table",{class:"fs-t fs-p bl-t"},[h("tr",{},head.map(t=>h("th",{text:t}))),...lv.map(p=>{const w=near(P,p),t=by(P,"t",p),mt=over&&by(over,"t",p),z=by(P,"z",p);return h("tr",{},[h("th",{text:p+" mb"}),...[z==null?"–":Math.round(z*3.28084).toLocaleString()+" ft",n1(t),n1(by(P,"d",p)),w&&Math.abs(w.p-p)<25?`${Math.round(w.wd)}° ${Math.round(w.ws)} kt`:"–",...(over?[n1(mt),df(t,mt)]:[])].map(x=>h("td",{text:x}))])})]);
    let miss="";if(over){const E=lv.filter(p=>p>=300).map(p=>[by(P,"t",p),by(over,"t",p)]).filter(q=>q[0]!=null&&q[1]!=null).map(q=>Math.abs(q[1]-q[0]));if(E.length)miss=`${mn} was off by ${(E.reduce((a,b)=>a+b,0)/E.length).toFixed(1)}°C on average from the ground to 300 mb.`}
    out.replaceChildren(...[h("h2",{text:title}),why||miss?h("p",{class:"note",text:why||miss}):null,fullSnd(P,{title:title+(over?" vs "+mn:""),over,overName:mn}),h("h3",{text:"Level by level"}),h("div",{class:"bl-tw"},[tb])].filter(Boolean))}
  const MC={};async function model(s,t,m){const k=s.id+t+m;if(MC[k])return MC[k];const iso=new Date(t).toISOString().slice(0,13)+":00",v=["temperature","dew_point","wind_speed","wind_direction","geopotential_height"].flatMap(q=>SND_P.map(p=>`${q}_${p}hPa`));
    const j=await fetch(`${OM}?latitude=${s.lat}&longitude=${s.lon}&hourly=${v.join(",")},surface_pressure,temperature_2m,dew_point_2m,wind_speed_10m,wind_direction_10m&models=${m}&wind_speed_unit=kn&timezone=GMT&start_hour=${iso}&end_hour=${iso}`).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
    const P=j.hourly.temperature_850hPa&&j.hourly.temperature_850hPa[0]!=null&&j.hourly.surface_pressure[0]!=null?omProf(j.hourly,0,j.elevation):null;if(!P)throw new Error("none");return MC[k]=P}
  // opens on the newest launch that has come in, at the balloon site closest to the saved town
  (async()=>{const tw=typeof myTown==="function"&&myTown(),d=s=>tw&&tw.lat!=null?(s.lat-tw.lat)**2+((s.lon-tw.lon)*Math.cos(s.lat*Math.PI/180))**2:s.id==="KIAD"?0:1;
    for(const t of times.slice(0,3)){S.t=t;try{const X=await J(t);if(SITES.filter(s=>X[s.id]).length>=15){D=X;break}}catch(e){break}}
    ts.value=S.t;S.site=SITES.filter(s=>D[s.id]).sort((a,b)=>d(a)-d(b))[0]||SITES.find(s=>s.id==="KIAD");draw()})()};
})();
