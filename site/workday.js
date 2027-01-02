// The National Weather Service's hourly forecast for one point, used by mybox.html (the widget a business puts on its own website) and pricing.html.
const WD=(()=>{
  const wait=ms=>new Promise(r=>setTimeout(r,ms)),NWS="https://api.weather.gov/";
  async function J(u,tries=3){for(let i=0;;i++){try{const r=await fetch(u);if(r.status===404)throw Object.assign(new Error("404"),{gone:true});if(!r.ok)throw new Error(r.status);return await r.json()}catch(e){if(e.gone||i>=tries-1)throw e;await wait(900*(i+1))}}}      // the weather service often answers 500 or 503 once
  const parts=(ms,tz)=>{const p=Object.fromEntries(new Intl.DateTimeFormat("en-US",{timeZone:tz,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",hourCycle:"h23"}).formatToParts(ms).map(x=>[x.type,x.value]));return{day:`${p.year}-${p.month}-${p.day}`,h:+p.hour}};
  // "2026-12-30T14:00:00+00:00/P1DT2H" is one value that lasts 26 hours
  function gusts(g){const out=new Map();if(!g||!g.values)return out;const k=/km_h/.test(g.uom||"")?.621371:/m_s/.test(g.uom||"")?2.23694:null;if(!k)return out;
    for(const v of g.values){const[t,d]=v.validTime.split("/"),m=/P(?:(\d+)D)?(?:T(?:(\d+)H)?)?/.exec(d)||[],n=(+m[1]||0)*24+(+m[2]||0)||1,t0=Date.parse(t);if(v.value!=null)for(let i=0;i<n;i++)out.set(t0+i*36e5,Math.round(v.value*k))}return out}
  // {tz, updated, hours:[{ms,day,h,temp,rain,wind,gust,sky,storm}]}. Gusts are left out (null) when that part of the forecast is missing.
  async function load(lat,lon){
    const p=(await J(`${NWS}points/${(+lat).toFixed(4).replace(/\.?0+$/,"")},${(+lon).toFixed(4).replace(/\.?0+$/,"")}`)).properties,tz=p.timeZone;
    const[f,g]=await Promise.all([J(p.forecastHourly),J(p.forecastGridData,2).catch(()=>null)]),G=gusts(g&&g.properties.windGust),now=Date.now();
    const hours=f.properties.periods.filter(x=>Date.parse(x.startTime)+36e5>now).map(x=>{const ms=Date.parse(x.startTime),w=Math.max(...(String(x.windSpeed).match(/\d+/g)||[NaN]).map(Number));
      const r=x.probabilityOfPrecipitation&&x.probabilityOfPrecipitation.value;
      return{ms,...parts(ms,tz),temp:x.temperature,rain:r==null?null:r,wind:Number.isFinite(w)?w:null,gust:G.has(ms)?G.get(ms):null,sky:x.shortForecast||"",storm:/thunder/i.test(x.shortForecast||"")}});
    if(!hours.length||Date.now()-Date.parse(f.properties.updateTime)>36*36e5)throw new Error("old forecast");
    return{tz,updated:Date.parse(f.properties.updateTime),hours}}
  const hr=h=>`${h%12||12} ${h%24<12?"AM":"PM"}`;
  return{load,hr,J}
})();
