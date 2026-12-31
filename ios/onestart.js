// ios/onemap.html, last: reads the newest runs and the map colors, then opens the map where the person left it.
(async()=>{const box=document.getElementById("box"),K="cwxapp1.onemap";let was={};try{was=JSON.parse(localStorage.getItem(K))||{}}catch(e){}
try{const[L,C]=await Promise.all([lists(),fetch("https://communicatewx.com/data/manifest.json").then(r=>r.json())]);M.models=L;M.keys=C.keys;M.style=C.style;box.textContent="";
  const id=L.some(m=>m.id===was.id)?was.id:"cwxai",page=await window.openInteractive(box,{model:id,map:was.map||"ptype",when:Date.now()+864e5/2},()=>true,()=>"https://communicatewx.com/cwone.html",new Map());
  if(!page)throw Error("no map");A.ready();
  setInterval(()=>{const[,i,m]=(/^#interactive\/(\w+)\/(\w+)/.exec(location.hash)||[]);if(i)try{localStorage.setItem(K,JSON.stringify({id:i,map:m}))}catch(e){}},3000);
  setInterval(async()=>{if(document.hidden||!A.shown())return;try{const N=await lists();if(JSON.stringify(N.map(m=>[m.id,m.v]))!==JSON.stringify(M.models.map(m=>[m.id,m.v]))){M.models=N;page.lists()}}catch(e){}},6e4);
}catch(e){console.error("one map:",e);A.failed()}})();
