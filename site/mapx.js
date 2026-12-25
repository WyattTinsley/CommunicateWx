/* Models page, classic maps: things drawn on top of the finished map picture, and its keyboard shortcuts.
   My town (a marker with the map's value there), county lines, highways, numbers at cities and UTC times. The pictures are never
   redrawn for this: data/geo/{region}.json gives the latitude and longitude of every 40th pixel, and that is turned around here to
   find the pixel for a place. app.js hands over what it needs in `A`; choices are kept in localStorage "cwx.mapx". */
window.MapX=function(A){
  const on=Object.assign({town:true},(()=>{try{return JSON.parse(localStorage.getItem("cwx.mapx")||"{}")}catch(e){return{}}})()),keep=()=>{try{localStorage.setItem("cwx.mapx",JSON.stringify(on))}catch(e){}};
  const geo={},data={},town=()=>typeof myTown==="function"?myTown():null;
  // ---- place -> pixel
  function load(r){if(geo[r]!==undefined)return geo[r];geo[r]=null;fetch(`data/geo/${r}.json`).then(x=>x.ok?x.json():Promise.reject()).then(G=>{geo[r]=solver(G);A.again()}).catch(()=>{geo[r]=false});return null}
  function solver(G){const{nx,ny,step}=G,L=G.ll.map(q=>q&&[q[0]>180?q[0]-360:q[0],q[1]]);
    let has=0,sx=0,sy=0;L.forEach((q,i)=>{if(q){has++;sx+=i%nx;sy+=Math.floor(i/nx)}});if(has<9)return false;
    // the grid stops at the map frame: carry it on past the edge in straight lines, so places next to the frame still work
    for(let k=0;k<3;k++){const add=[];for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){if(L[j*nx+i])continue;for(const[a,b]of[[1,0],[-1,0],[0,1],[0,-1]]){const p=i+a,q=j+b,p2=i+2*a,q2=j+2*b;if(p2<0||q2<0||p2>=nx||q2>=ny)continue;const u=L[q*nx+p],v=L[q2*nx+p2];if(u&&v){add.push([j*nx+i,[2*u[0]-v[0],2*u[1]-v[1]]]);break}}}add.forEach(([i,q])=>{L[i]=q})}
    let ci=Math.round(sx/has),cj=Math.round(sy/has);const c0=[ci,cj];
    function solve(lo,la,fx,fy){for(let n=0;n<14;n++){const i=Math.max(0,Math.min(nx-2,Math.floor(fx))),j=Math.max(0,Math.min(ny-2,Math.floor(fy))),a=L[j*nx+i],b=L[j*nx+i+1],c=L[(j+1)*nx+i],d=L[(j+1)*nx+i+1];if(!a||!b||!c||!d)return null;
        const u=fx-i,v=fy-j,f=k=>(a[k]*(1-u)+b[k]*u)*(1-v)+(c[k]*(1-u)+d[k]*u)*v,ex=lo-f(0),ey=la-f(1),xu=(b[0]-a[0])*(1-v)+(d[0]-c[0])*v,yu=(b[1]-a[1])*(1-v)+(d[1]-c[1])*v,xv=(c[0]-a[0])*(1-u)+(d[0]-b[0])*u,yv=(c[1]-a[1])*(1-u)+(d[1]-b[1])*u,D=xu*yv-xv*yu;
        if(!D)return null;const dx=(ex*yv-ey*xv)/D,dy=(ey*xu-ex*yu)/D;if(!isFinite(dx+dy)||Math.abs(fx+dx-i)>3*nx||Math.abs(fy+dy-j)>3*ny)return null;fx+=dx;fy+=dy;if(Math.abs(dx)+Math.abs(dy)<.002)return[fx,fy];
        if(fx<-1||fy<-1||fx>nx||fy>ny){if(n>3)return null}}return null}
    const box=[1e9,-1e9,1e9,-1e9];let x0=nx,x1=0,y0=ny,y1=0;G.ll.forEach((q,i)=>{if(!q)return;const lo=q[0]>180?q[0]-360:q[0];box[0]=Math.min(box[0],lo);box[1]=Math.max(box[1],lo);box[2]=Math.min(box[2],q[1]);box[3]=Math.max(box[3],q[1]);x0=Math.min(x0,i%nx);x1=Math.max(x1,i%nx);y0=Math.min(y0,Math.floor(i/nx));y1=Math.max(y1,Math.floor(i/nx))});
    const fr=G.fr||[x0*step,y0*step,x1*step,y1*step];      // the map's frame inside the picture
    return{w:G.w,h:G.h,box,fr,px(lo,la){const p=solve(lo,la,ci,cj)||solve(lo,la,...c0);if(!p)return null;ci=p[0];cj=p[1];return[p[0]*step,p[1]*step]},in(p,m=0){return p&&p[0]>=fr[0]+m&&p[0]<=fr[2]-m&&p[1]>=fr[1]+m&&p[1]<=fr[3]-m}}}
  // ---- line files (the interactive map's own county file, plus highways), loaded the first time they're switched on
  const FILES={county:["mapgeo/more.json",j=>[j.counties]],road:["mapgeo/roads.json",j=>[j.int,j.us]]},paths={};
  function lines(k){if(data[k])return data[k];if(data[k]===undefined){data[k]=null;fetch(FILES[k][0]).then(r=>r.ok?r.json():Promise.reject()).then(j=>{data[k]=FILES[k][1](j).map(S=>S.map(l=>{let x=l[0],y=l[1];const o=[x/1e3,y/1e3];for(let i=2;i<l.length;i+=2){x+=l[i];y+=l[i+1];o.push(x/1e3,y/1e3)}return o}));A.again()}).catch(()=>{data[k]=undefined;on[k]=false;A.toast("Couldn't load that layer. Try again in a minute.");menuDraw()})}return null}
  function path(k,r,G){const id=k+r;if(paths[id])return paths[id];const D=lines(k);if(!D)return null;const b=G.box;
    return paths[id]=D.map(S=>{const p=new Path2D();for(const l of S){let hit=false;for(let i=0;i<l.length;i+=2)if(l[i]>b[0]-.5&&l[i]<b[1]+.5&&l[i+1]>b[2]-.5&&l[i+1]<b[3]+.5){hit=true;break}if(!hit)continue;let pen=false;for(let i=0;i<l.length;i+=2){const q=G.px(l[i],l[i+1]);if(!q){pen=false;continue}pen?p.lineTo(q[0],q[1]):p.moveTo(q[0],q[1]);pen=true}}return p})}
  // ---- text over the map: dark letters with a white edge, readable on every color
  function word(c,t,x,y,s,al="center"){c.font=`700 ${s}px Barlow,system-ui,sans-serif`;c.textAlign=al;c.textBaseline="middle";c.lineJoin="round";c.lineWidth=s*.28;c.strokeStyle="rgba(255,255,255,.95)";c.strokeText(t,x,y);c.fillStyle="#0a1b30";c.fillText(t,x,y)}
  let P=null;const wide=r=>r==="na"||r==="conus"||r==="nh";
  /** Draw every layer that's on. `vals` is false where the numbers under the pointer aren't this map's (the compare and trend panes). */
  function draw(c,W,vals=true){const r=A.region();if(!["town","county","road","city"].some(k=>on[k]))return;const G=load(r);if(!G)return;const k=W/G.w;c.save();c.scale(k,k);c.beginPath();c.rect(G.fr[0],G.fr[1],G.fr[2]-G.fr[0],G.fr[3]-G.fr[1]);c.clip();
    if(on.county&&r!=="nh"){const p=path("county",r,G);if(p){c.strokeStyle="rgba(20,30,45,.42)";c.lineWidth=wide(r)?.35:.7;c.stroke(p[0])}}
    if(on.road&&r!=="nh"){const p=path("road",r,G);if(p){if(!wide(r)){c.strokeStyle="rgba(120,60,20,.75)";c.lineWidth=.9;c.stroke(p[1])}c.strokeStyle="rgba(255,255,255,.85)";c.lineWidth=wide(r)?1.6:3.2;c.stroke(p[0]);c.strokeStyle="#b3282d";c.lineWidth=wide(r)?.8:1.7;c.stroke(p[0])}}
    const took=[],t=on.town&&town(),tp=t&&t.lat!=null&&G.px(t.lon,t.lat),small=G.w/(c.canvas.clientWidth||G.w),ts=Math.max(13,Math.min(24,13*small));       // on a phone the picture is shrunk, so the letters are drawn bigger
    if(tp&&G.in(tp))took.push([tp[0],tp[1],1.5]);
    if(on.city&&vals&&P){for(const q of P){if(q[2]<G.box[2]||q[2]>G.box[3]||q[3]<G.box[0]||q[3]>G.box[1])continue;const p=G.px(q[3],q[2]);if(!G.in(p,16)||took.some(o=>Math.abs(o[0]-p[0])<58*o[2]*ts/13&&Math.abs(o[1]-p[1])<32*o[2]*ts/13))continue;if(q[4]<(wide(r)?8:2)||A.busy(p[0]/G.w,p[1]/G.h,ts*3/G.w,ts*2.6/G.h))continue;const v=A.value(p[0]/G.w,p[1]/G.h,true);if(!v)continue;took.push([p[0],p[1],1]);
        word(c,v,p[0],p[1]-ts*.45,ts*1.08);word(c,q[0],p[0],p[1]+ts*.55,ts*.8);if(took.length>90)break}}
    if(tp&&G.in(tp)){const v=vals&&A.value(tp[0]/G.w,tp[1]/G.h),n=t.place?t.place.n:t.n;c.beginPath();c.arc(tp[0],tp[1],ts*.42,0,7);c.fillStyle="#f2a900";c.fill();c.lineWidth=ts*.16;c.strokeStyle="#0a1b30";c.stroke();
      const s=ts*1.02,txt=v?`${n} · ${v}`:n;c.font=`700 ${s}px Barlow,system-ui,sans-serif`;const w=c.measureText(txt).width+s*1.3,x=Math.max(G.fr[0]+3,Math.min(G.fr[2]-w-3,tp[0]-w/2)),y=tp[1]-s*2.5<G.fr[1]?tp[1]+s*.9:tp[1]-s*2.5;
      c.beginPath();c.roundRect(x,y,w,s*1.7,s*.85);c.fillStyle="rgba(10,27,48,.94)";c.fill();c.fillStyle="#fff";c.textAlign="left";c.textBaseline="middle";c.fillText(txt,x+s*.65,y+s*.88)}
    c.restore()}
  // ---- the two buttons beside the map's star: My town, and the menu with the rest
  function set(k,v){on[k]=v;keep();if(k==="city"&&v&&!P)loadPlaces().then(L=>{P=L.map(r=>[r[0],r[1],r[2]/100,r[3]/100,r[4]]);A.again()}).catch(()=>{});if(k==="utc")A.times();A.again();menuDraw()}
  const tb=h("button",{class:"mx-t",type:"button",text:"My town",onclick(){const t=town();if(!t){location.href="forecast.html";return}set("town",!on.town);if(on.town){const G=geo[A.region()];if(G&&!G.in(G.px(t.lon,t.lat)))A.toast(`${t.n} isn't on this map. Pick a region that includes it.`)}}});
  const menu=h("div",{class:"smenu mx-m",hidden:true}),mb=h("button",{class:"mx-b",type:"button",text:"Layers ▾","aria-haspopup":"menu",onclick(e){e.stopPropagation();menu.hidden=!menu.hidden;A.keepIn(menu)}});
  document.addEventListener("click",e=>{if(!menu.hidden&&!menu.contains(e.target))menu.hidden=true});
  const KEYS=[["← →","Hour before or after"],["Home End","First or last hour"],["Space","Play or pause"],["J K","Next or previous map"],["M","My town"],["C","Compare models"],["U","UTC times"]];
  function menuDraw(){tb.setAttribute("aria-pressed",String(!!on.town&&!!town()));tb.title=town()?"Mark your town and show the map's value there":"Pick your town first";
    const box=(k,t,s)=>h("label",{class:"mx-r"},[h("input",{type:"checkbox",checked:!!on[k],onchange(e){set(k,e.target.checked)}}),h("span",{},[h("b",{text:t}),s?h("small",{text:s}):null])]);
    menu.replaceChildren(box("county","County lines"),box("road","Highways"),box("city","City numbers","Read from the map's colors"),box("utc","Times in UTC"),...(matchMedia("(pointer:coarse)").matches?[]:[h("div",{class:"mx-k"},[h("b",{text:"Keyboard"}),...KEYS.map(([k,t])=>h("div",{},[h("kbd",{text:k}),h("span",{text:t})]))])]))}
  menuDraw();if(on.city)set("city",true);
  return{draw,on,el:[tb,h("span",{class:"swrap"},[mb,menu])],utc:()=>!!on.utc,
    key(e){if(e.ctrlKey||e.metaKey||e.altKey)return false;const k=e.key.toLowerCase();if(k==="m")tb.click();else if(k==="u")set("utc",!on.utc);else if(k==="home"||k==="end")A.hour(k==="end");else if(k==="j"||k==="k")A.map(k==="j"?1:-1);else if(k==="c")A.compare();else return false;return true}}};
