// Makes site/mapgeo/us48.json for the NWS Outlooks maps: outlines already drawn on a 960 x 590 map, plus which state each 8 px square is in.
// Run in a folder with: npm i us-atlas@3.0.1 world-atlas@2.0.2 topojson-client@3.1.0 d3-geo@3.1.1   then: node make_us48.mjs <out file>
import fs from'fs';import*as d3 from'd3-geo';import{feature,mesh,merge}from'topojson-client';
const J=f=>JSON.parse(fs.readFileSync(f)),us=J('node_modules/us-atlas/states-10m.json'),wd=J('node_modules/world-atlas/countries-50m.json');
const skip=new Set(['02','15','60','66','69','72','78']);us.objects.states.geometries=us.objects.states.geometries.filter(g=>!skip.has(g.id));
const st=feature(us,us.objects.states),P=d3.geoAlbers().fitExtent([[22,16],[938,574]],st);P.precision(.3);
// whole-number steps of a tenth of a pixel, points closer than .7 px dropped
const ctx=()=>{const out=[];let r=[];const end=()=>{if(r.length>3)out.push(r);r=[]};return{out,moveTo(x,y){end();r=[[x,y]]},lineTo(x,y){const q=r[r.length-1];if(Math.hypot(x-q[0],y-q[1])>.7)r.push([x,y])},closePath(){},arc(){},beginPath(){},done(){end();return out}}};
const draw=(g,min=0,close=1)=>{const c=ctx();d3.geoPath(P,c)(g);return c.done().filter(r=>{const X=r.map(p=>p[0]),Y=r.map(p=>p[1]);return Math.max(...X)-Math.min(...X)+Math.max(...Y)-Math.min(...Y)>min}).map(r=>{let a=0,b=0;return r.map(([x,y],i)=>{x=Math.round(x*10);y=Math.round(y*10);const s=(i?(i===1?'l':' '):'M')+(x-a)/10+','+(y-b)/10;a=x;b=y;return s}).join('')+(close?'z':'')}).join('')};
const usD=draw({type:'Feature',geometry:merge(us,us.objects.states.geometries)},2),stD=draw(mesh(us,us.objects.states,(a,b)=>a!==b),0,0);
P.clipExtent([[-5,-5],[965,595]]);const nb=wd.objects.countries.geometries.filter(g=>['124','484','044','192'].includes(g.id)),land=draw(feature(wd,{type:'GeometryCollection',geometries:nb}),6);
const N=st.features.map(f=>f.properties.name).sort(),S=8,rows=[];
for(let y=4;y<590;y+=S){let o='',last=-2,n=0;const flush=()=>{if(n)o+=(last<0?'':last.toString(36))+'.'+n+' '};for(let x=4;x<960;x+=S){const ll=P.invert([x,y]),f=st.features.find(f=>d3.geoContains(f,ll)),i=f?N.indexOf(f.properties.name):-1;if(i!==last){flush();last=i;n=0}n++}flush();rows.push(o.trim())}
// the same projection for the page: x = tx + k*rho*sin(n*(lon+96)), y = ty - k*(r0 - rho*cos(...))
const r=Math.PI/180,s0=Math.sin(29.5*r),n=(s0+Math.sin(45.5*r))/2,c=1+s0*(2*n-s0),f=(lo,la)=>{const R=Math.sqrt(c-2*n*Math.sin(la*r))/n,t=n*(lo+96)*r;return[R*Math.sin(t),-R*Math.cos(t)]};
const A=[-120,48],B=[-75,27],a=f(...A),b=f(...B),pa=P(A),pb=P(B),k=(pb[0]-pa[0])/(b[0]-a[0]),tx=pa[0]-k*a[0],ty=pa[1]+k*a[1];let e=0;
for(let lo=-124;lo<-67;lo+=3)for(let la=25;la<49;la+=3){const q=f(lo,la),p=P([lo,la]);if(p)e=Math.max(e,Math.hypot(tx+k*q[0]-p[0],ty-k*q[1]-p[1]))}
console.log('projection error px',e);
const s=JSON.stringify({w:960,h:590,p:[k,tx,ty].map(v=>+v.toFixed(3)),names:N,cell:S,cells:rows,us:usD,st:stD,land});fs.writeFileSync(process.argv[2],s);console.log(s.length,usD.length,stD.length,land.length);
