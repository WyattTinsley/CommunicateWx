// The weather a business puts on its own website (mybox.html in a frame; made on pricing.html). Everything it shows comes from the address:
// lat, lon, town, name, color=navy|white|red|pine, deal + at (shows when the rain chance gets that high), open, close, days=0123456 (an open or closed sign that follows set hours), key (from the email a buyer gets; server/plus.py knows if it's paid).
{
const Q=new URLSearchParams(location.search),el=(t,c,x,k=[])=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;e.append(...k);return e},root=document.getElementById("my"),cut=(k,n)=>(Q.get(k)||"").slice(0,n).trim();
const num=k=>Q.get(k)===null||Q.get(k)===""?NaN:+Q.get(k),lat=num("lat"),lon=num("lon"),town=cut("town",60),name=cut("name",40)||town,deal=cut("deal",110),at=num("at"),open=num("open"),close=num("close"),days=cut("days",7);
document.body.dataset.color=["navy","white","red","pine"].includes(Q.get("color"))?Q.get("color"):"navy";document.title=`Weather at ${name}`;
const DAY=["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"],dow=d=>new Date(d+"T12:00:00Z").getUTCDay(),short=d=>DAY[dow(d)].slice(0,3);
function sign(x){if(!(open>=0&&close>open&&days))return null;const today=days.includes(String(dow(x.day)));
  if(today&&x.h>=open&&x.h<close)return el("p","sign on",`Open until ${WD.hr(close)}`);
  for(let i=today&&x.h<open?0:1;i<8;i++){const d=(dow(x.day)+i)%7;if(days.includes(String(d)))return el("p","sign",`Closed now. Opens ${i===0?"today":i===1?"tomorrow":DAY[d]} at ${WD.hr(open)}`)}return null}
const foot=t=>el("p","foot",t,[Object.assign(el("a","","CommunicateWeather"),{href:"https://communicatewx.com/",target:"_blank",rel:"noopener"})]);
let F=null;
// the preview on our own Pricing page needs no key. If our server can't be reached or is busy, a paying customer's box must not go blank, so only a clear "no" turns it off
const ours=(()=>{try{return parent!==self&&parent.location.origin===location.origin}catch(e){return false}})();
async function paid(){if(ours)return true;const key=cut("key",64);if(!key)return false;try{const r=await fetch("https://alerts.communicatewx.com:8443/v1/plus/widget",{method:"POST",body:JSON.stringify({key}),signal:AbortSignal.timeout(6000)});return!r.ok||(await r.json()).on!==false}catch(e){return true}}
function off(){F=null;root.replaceChildren(el("h1","","Weather"),el("p","sorry","This weather widget isn't turned on."),el("p","foot","Is this your website? ",[Object.assign(el("a","","See your options"),{href:"https://communicatewx.com/pricing.html#widget",target:"_blank",rel:"noopener"})]))}
function draw(){const H=F.hours.filter(x=>x.ms+36e5>Date.now()),n=H[0];if(!n)throw new Error("no hours");
  const by=new Map();for(const x of F.hours){if(!by.has(x.day))by.set(x.day,[]);by.get(x.day).push(x)}const full=[...by].filter(([,a],i)=>i>0&&a.length>=20).slice(0,3),worst=Math.max(...H.slice(0,12).map(x=>x.rain==null?0:x.rain));
  root.replaceChildren(...[el("h1","",`Weather at ${name}`),sign(n),deal&&at>0&&worst>=at?el("p","deal",deal):null,
    el("div","now",null,[el("b","",n.temp+"°"),el("span","",`${n.sky} this hour`)]),
    el("div","hrs",null,H.slice(1,7).map(x=>el("div","",null,[el("small","",WD.hr(x.h)),el("b","",x.temp+"°"),el("small","",x.rain==null?"–":x.rain+"% rain"),el("small","",x.wind==null?"–":x.wind+" mph")]))),
    el("div","dys",null,full.map(([d,a])=>el("div","",null,[el("b","",short(d)),el("span","",`${Math.max(...a.map(x=>x.temp))}° / ${Math.min(...a.map(x=>x.temp))}°`),el("small","",`${Math.max(...a.map(x=>x.rain||0))}% rain`)]))),
    foot(`National Weather Service forecast, updated ${new Date(F.updated).toLocaleString("en-US",{timeZone:F.tz,weekday:"short",hour:"numeric",minute:"2-digit"})}. Shown by `)].filter(Boolean))}
async function go(){try{if(!Number.isFinite(lat)||!Number.isFinite(lon))throw new Error("no place");const[ok,f]=await Promise.all([paid(),WD.load(lat,lon).catch(()=>null)]);if(!ok)return off();if(!f)throw new Error("no forecast");F=f;draw()}catch(e){if(F&&Date.now()-F.updated<18*36e5)try{return draw()}catch(e){}F=null;root.replaceChildren(el("h1","",`Weather at ${name||"your place"}`),el("p","sorry",Number.isFinite(lat)&&Number.isFinite(lon)?"The forecast isn't available right now. It will come back by itself.":"This box doesn't have a place set yet."),foot("Shown by "))}}
go();setInterval(()=>{if(!document.hidden)go()},30*60*1000);setInterval(()=>{if(F&&!document.hidden)try{draw()}catch(e){}},5*60*1000);
}
