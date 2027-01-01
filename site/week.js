/* week.html: a member of The Week Ahead sets their first name and town. The private link's key is after the # in the address, so it is never sent to whoever hosts the page. The other side is server/week.py. */
(async()=>{
const $=id=>document.getElementById(id),key=location.hash.slice(1),say=t=>{$("wkS").textContent=t||""};
const NO={name:"Use just your first name, letters only.",town:"Pick your town from the list.",wait:"That's a lot of tries. Wait an hour, then try again."};
const call=async(what,j)=>{const r=await fetch("https://alerts.communicatewx.com:8443/v1/week/"+what,{method:"POST",body:JSON.stringify({key,...j})}),a=await r.json();if(!r.ok)throw Object.assign(Error(a.no),{why:a.no});return a};
const shut=(h,p)=>{$("wkF").hidden=true;$("wkNo").hidden=false;$("wkNoH").textContent=h;$("wkNoP").textContent=p};
let town=null,stop=false,show=[],at=-1,P=null;
const fill=a=>{$("wkN").value=a.name;$("wkT").value=a.town;stop=a.stop;$("wkE").textContent=stop?"Sunday emails are off":"Sunday emails are on";$("wkX").textContent=stop?"Turn them back on":"Stop the emails"};
if(!key)return shut("Open this from your email","The link in your Week Ahead email opens this page for you.");
let had="";try{const a=await call("me");fill(a);had=a.town}catch(e){return e.why==="link"||e.why==="off"?shut("This link isn’t working","Use the link in your newest Week Ahead email, or reply to it and I’ll help."):shut("This page didn’t load","Check your connection, then open the link again.")}
$("wkF").hidden=false;
const T=$("wkT"),L=$("wkL"),close=()=>{L.hidden=true;at=-1;T.setAttribute("aria-expanded","false");T.removeAttribute("aria-activedescendant")};
const pick=r=>{town=r;T.value=`${r[0]}, ${r[1]}`;close();say("")};
const draw=()=>{L.replaceChildren(...show.map((r,i)=>{const o=document.createElement("div");o.className="pr-opt";o.id="wkO"+i;o.setAttribute("role","option");o.setAttribute("aria-selected",i===at);o.textContent=`${r[0]}, ${r[1]}`;o.onmousedown=e=>{e.preventDefault();pick(r)};return o}));L.hidden=!show.length;T.setAttribute("aria-expanded",!L.hidden);at<0?T.removeAttribute("aria-activedescendant"):T.setAttribute("aria-activedescendant","wkO"+at)};
T.oninput=async()=>{town=null;at=-1;try{P=P||await loadPlaces()}catch(e){return say("The list of towns didn't load. Try again in a minute.")}show=placeMatches(P,T.value).filter(r=>/^[A-Z]{2}$/.test(r[1])).slice(0,6);draw()};
T.onkeydown=e=>{if(L.hidden)return;if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();at=(at+(e.key==="ArrowDown"?1:show.length-(at<0?0:1)))%show.length;draw()}else if(e.key==="Enter"&&show.length){e.preventDefault();pick(show[Math.max(at,0)])}else if(e.key==="Escape")close()};
T.onblur=close;
const go=async(b,f)=>{b.disabled=true;say("");try{await f()}catch(e){say(NO[e.why]||"That didn't save. Try again in a few minutes.")}b.disabled=false};
$("wkF").onsubmit=e=>{e.preventDefault();go(e.submitter||$("wkF").querySelector(".pr-b"),async()=>{
  if(!town&&had&&T.value===had){P=P||await loadPlaces();town=P.find(r=>`${r[0]}, ${r[1]}`===had)}
  if(!town)throw{why:"town"};const a=await call("save",{name:$("wkN").value,town:town[0],st:town[1],lat:town[2]/100,lon:town[3]/100});fill(a);had=a.town;say(`Saved. Your next one will have the forecast for ${a.town}.`)})};
$("wkX").onclick=()=>go($("wkX"),async()=>fill(await call("stop",{stop:!stop})));
})();
