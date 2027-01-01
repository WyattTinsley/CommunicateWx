// brief.html: a storm brief for ?n=town&st=state&la=&lo=&for=school|team|work, made from the newest forecast each time it is opened.
{const q=new URLSearchParams(location.search),box=document.querySelector("#brief"),J=async u=>{for(let k=0;;k++)try{const r=await fetch(u,{headers:{Accept:"application/geo+json"}});if(!r.ok)throw Error(r.status);return await r.json()}catch(e){if(k)throw e;await new Promise(r=>setTimeout(r,1200))}};
const say=t=>{box.replaceChildren(Object.assign(document.createElement("p"),{className:"wait",textContent:t}))};
(async()=>{const la=+(+q.get("la")).toFixed(2),lo=+(+q.get("lo")).toFixed(2);
  if(!la||!lo)return say("This link is missing its town. Ask for a new one.");say("Getting the newest forecast…");
  try{// the town's name comes from the town list, not the link, so a link can't put other words on this page
    let b=null;for(const x of await fetch("places.json").then(r=>r.json())){const d=Math.hypot(x[2]/100-la,(x[3]/100-lo)*Math.cos(la*Math.PI/180))-(x[0]===q.get("n")&&x[1]===q.get("st")?.2:0);if(!b||d<b.d)b={d,n:x[0],st:x[1]}}
    const p=(await J(`https://api.weather.gov/points/${la},${lo}`)).properties,[d,h,g,a]=await Promise.all([J(p.forecast),J(p.forecastHourly),J(p.forecastGridData).catch(()=>null),J(`https://api.weather.gov/alerts/active?point=${la},${lo}`).catch(()=>null)]),pop=x=>(x.probabilityOfPrecipitation||{}).value||0,wind=s=>Math.max(0,...(String(s||"").match(/\d+/g)||[]).map(Number));
    const r=cwxBrief({n:b.n,st:b.st,tz:p.timeZone,c:q.get("c")==="1",aud:q.get("for"),at:Date.now(),g:g&&g.properties,d:d.properties.periods.map(x=>[x.name,x.isDaytime?1:0,x.temperature,pop(x),x.shortForecast,x.detailedForecast,x.startTime,x.endTime]),h:h.properties.periods.slice(0,62).map(x=>[x.startTime,x.temperature,pop(x),wind(x.windSpeed),x.windDirection,x.shortForecast,x.isDaytime?1:0]),
      a:a?a.features.map(f=>f.properties).filter(x=>x.status==="Actual"&&x.messageType!=="Cancel"&&!/^\/O\.(CAN|UPG)\./.test(((x.parameters||{}).VTEC||[])[0])).map(x=>({e:x.event,x:x.ends||x.expires})):[]});
    box.innerHTML=r.html;document.title=r.title+" | CommunicateWeather";if(!a)box.querySelector("header").insertAdjacentHTML("afterend",'<section class="bfa"><p>Alerts didn\'t load, so there could be one that isn\'t shown here.</p></section>');document.querySelector("#tools").hidden=false}
  catch(e){console.warn(e);say("The National Weather Service isn't answering right now. Reload this page in a minute.")}
})();document.querySelector("#print").onclick=()=>print()}
