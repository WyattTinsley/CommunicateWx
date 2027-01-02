/* Pricing (pricing.html): Plus, the memberships and the website widget, which shows the visitor's own town and name.
   Payments are Stripe payment links in pricing.html; whoever buys the widget gets an email with a link to #website=their key, and then the page makes the code to paste. The widget itself is mybox.html. */
window.pricingPage=function(){
const SITE="https://communicatewx.com/",$=id=>document.getElementById(id);
// ---- Plus: the price, and our own model on the interactive map
const pay=y=>{$("ppM").setAttribute("aria-pressed",String(!y));$("ppY").setAttribute("aria-pressed",String(y));$("ppP").textContent=y?"$29.99":"$4.99";$("ppPer").textContent=y?"a year":"a month";$("ppNote").textContent=y?"About $2.50 a month. Renews every year until you cancel.":"Renews every month until you cancel."};$("ppM").onclick=()=>pay(false);$("ppY").onclick=()=>pay(true);
fetch("plus.json").then(r=>r.json()).then(c=>{if(c.on!==true){$("ppBuy").textContent="Opens soon";$("ppBuy").removeAttribute("href")}}).catch(()=>{});
oneMap($("ppMap"),"ptype").catch(e=>{console.warn("our model:",e.message);$("ppMap").hidden=true});
const own=PLACE.get(),S={p:own&&own.lat!=null&&own.n?{n:own.n,st:own.st,lat:own.lat,lon:own.lon}:{n:"Hampton",st:"VA",lat:37.03,lon:-76.35},mine:!!(own&&own.n)};
const place=()=>`${S.p.n}, ${S.p.st}`;

// ---- the town
const inp=$("prTown"),sug=$("prSug"),msg=$("prMsg");let opts=[],act=-1,tm;
const hide=()=>{sug.hidden=true;inp.setAttribute("aria-expanded","false");inp.removeAttribute("aria-activedescendant");act=-1};
function pick(n,st,lat,lon){S.p={n,st,lat,lon};S.mine=true;inp.value="";hide();msg.textContent="";run()}
async function find(go){const q=inp.value.trim();if(q.length<2){hide();if(go)msg.textContent="Type your town, like Hampton, VA, or a 5-digit ZIP code.";return}
  try{if(/^\d+$/.test(q)){hide();if(q.length<5)return;ZIPS=ZIPS||await WD.J("zips.json",1);const Z=ZIPS[q];if(Z)return pick(Z[2],Z[3],Z[0]/100,Z[1]/100);msg.textContent="That ZIP code isn't in our list. Try the town's name.";return}
    const P=await loadPlaces();if(inp.value.trim()!==q)return;opts=placeMatches(P,q).filter(r=>ST_NAMES[r[1]]);}catch(e){msg.textContent="The town list didn't load. Please try again in a minute.";return}
  if(go&&opts.length){const r=opts[Math.max(act,0)];return pick(r[0],r[1],r[2]/100,r[3]/100)}
  act=-1;msg.textContent=opts.length?"":"No US town by that name. Try a ZIP code.";if(!opts.length)return hide();
  sug.replaceChildren(...opts.map((r,i)=>h("div",{class:"pr-opt",role:"option",id:"prOpt"+i,"aria-selected":"false",onpointerdown(e){e.preventDefault()},onclick(){pick(r[0],r[1],r[2]/100,r[3]/100)}},[h("b",{text:r[0]}),`, ${r[1]}`])));sug.hidden=false;inp.setAttribute("aria-expanded","true")}
inp.oninput=()=>{clearTimeout(tm);tm=setTimeout(()=>find(false),130)};inp.onblur=()=>setTimeout(hide,150);
inp.onkeydown=e=>{if(e.key==="Escape")hide();else if(e.key==="Enter"){e.preventDefault();clearTimeout(tm);find(true)}else if((e.key==="ArrowDown"||e.key==="ArrowUp")&&!sug.hidden){e.preventDefault();act=(act+(e.key==="ArrowDown"?1:-1)+opts.length)%opts.length;[...sug.children].forEach((c,i)=>c.setAttribute("aria-selected",String(i===act)));inp.setAttribute("aria-activedescendant","prOpt"+act)}};
$("prGo").onclick=()=>find(true);

function run(){$("prNow").textContent=S.mine?place():`${place()} (an example until you pick your town)`;box()}

// ---- the weather for their own website
const KEY=(/^#website=([0-9a-f]{20})$/.exec(location.hash)||[])[1];
if(KEY){$("wbBuy").hidden=true;$("wbMine").hidden=false;$("website").scrollIntoView()}
const W={name:$("wbName"),color:$("wbColor"),deal:$("wbDeal"),at:$("wbAt"),sign:$("wbSign"),from:$("wbFrom"),to:$("wbTo")};let bt;
const days=[...document.querySelectorAll("[name=wbDay]")];
for(const[el,a,b,v]of[[W.from,5,12,10],[W.to,13,23,18]]){el.replaceChildren(...Array.from({length:b-a+1},(_,i)=>h("option",{value:a+i,text:WD.hr(a+i)})));el.value=v}
function box(){$("wbHours").hidden=!W.sign.checked;$("wbDealAt").hidden=!W.deal.value.trim();
  const q=new URLSearchParams({lat:S.p.lat.toFixed(3),lon:S.p.lon.toFixed(3),town:place(),color:W.color.value});const n=W.name.value.trim();if(n)q.set("name",n);if(W.deal.value.trim()){q.set("deal",W.deal.value.trim());q.set("at",W.at.value)}
  if(W.sign.checked){q.set("open",W.from.value);q.set("close",W.to.value);q.set("days",days.filter(x=>x.checked).map(x=>x.value).join(""))}
  const u="mybox.html?"+q;if($("wbFrame").getAttribute("src")!==u)$("wbFrame").src=u;
  if(KEY){q.set("key",KEY);$("wbCode").value=!S.mine?"Pick your town first, above.":`<iframe src="${SITE}mybox.html?${q.toString().replace(/&/g,"&amp;")}" width="400" height="680" style="border:0;max-width:100%" loading="lazy" title="${("Weather at "+(n||place())).replace(/&/g,"&amp;").replace(/"/g,"&quot;").replace(/</g,"&lt;")}"></iframe>`}}
$("wbCode").onclick=()=>$("wbCode").select();
$("wbCopy").onclick=async()=>{const s=$("wbSay");if(!S.mine){s.textContent="Pick your town first, above.";return}try{await navigator.clipboard.writeText($("wbCode").value);s.textContent="Copied. Paste it into your page's HTML."}catch(e){$("wbCode").focus();$("wbCode").select();s.textContent="Press Ctrl+C (or Cmd+C) to copy the selected code."}};
// the preview is our own page, so the frame can be exactly as tall as what's in it
$("wbFrame").onload=()=>{const m=$("wbFrame").contentDocument.getElementById("my"),fit=()=>{$("wbFrame").style.height=m.offsetHeight+2+"px"};if(m){fit();new ResizeObserver(fit).observe(m)}};
for(const e of[...Object.values(W),...days])e.addEventListener("input",()=>{clearTimeout(bt);bt=setTimeout(box,350)});
run();
};
