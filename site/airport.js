/* Observations page, "Airport reports": the newest METAR in plain words and as sent, and the TAF (the airport forecast a
   National Weather Service forecaster writes) as a color-coded timeline. Both come from the Iowa Environmental Mesonet. */
const CATS={VFR:["VFR","#2e9e4f","Good flying weather"],MVFR:["MVFR","#2f6fe0","Marginal: clouds 1,000 to 3,000 ft, or 3 to 5 miles visibility"],IFR:["IFR","#d62a22","Instruments needed: clouds 500 to 1,000 ft, or 1 to 3 miles"],LIFR:["LIFR","#b02fb8","Very low: clouds under 500 ft, or under 1 mile"]};
// flight category: the worse of the ceiling (lowest broken or overcast layer) and the visibility, by the FAA's limits
function flightCat(vis,sky){const c=Math.min(...sky.filter(s=>/BKN|OVC|VV/.test(s[0])&&s[1]!=null).map(s=>+s[1]),1e9),v=vis==null?99:vis;
  return c<500||v<1?"LIFR":c<1000||v<3?"IFR":c<=3000||v<=5?"MVFR":"VFR"}
const WXW={DZ:"drizzle",RA:"rain",SN:"snow",SG:"snow grains",PL:"sleet",GR:"hail",GS:"small hail",UP:"unknown precipitation",BR:"mist",FG:"fog",FU:"smoke",HZ:"haze",DU:"dust",SA:"sand",SQ:"squalls",FC:"funnel cloud",IC:"ice crystals",SS:"sandstorm",DS:"dust storm",VA:"volcanic ash"};
function wxWords(code){   // "-SHSN" → "light snow showers"
  let c=code,out=[];const near=c.startsWith("VC");if(near)c=c.slice(2);const lv=c[0]==="-"?"light":c[0]==="+"?"heavy":"";if(lv)c=c.slice(1);const d=/^(TS|SH|FZ|BL|DR|MI|BC|PR)/.exec(c);if(d)c=c.slice(2);
  for(let i=0;i<c.length;i+=2)if(WXW[c.slice(i,i+2)])out.push(WXW[c.slice(i,i+2)]);let w=out.join(" and ");
  const D=d&&d[1];if(D==="TS")w=w?`thunderstorm with ${lv?lv+" ":""}${w}`:"thunderstorm";else{if(D==="SH")w=w?w+" showers":"showers";if(D==="FZ")w="freezing "+w;if(D==="BL")w="blowing "+w;if(D==="DR")w="drifting "+w;if(D==="MI"||D==="BC"||D==="PR")w="patchy "+w;if(lv)w=lv+" "+w}
  return(w||code)+(near?" nearby":"")}
const SKYW={SKC:"Clear",CLR:"Clear",NSC:"No low clouds",FEW:"A few clouds",SCT:"Scattered clouds",BKN:"Mostly cloudy",OVC:"Overcast",VV:"Sky hidden"};
const cap1=s=>s?s[0].toUpperCase()+s.slice(1):s,ftc=n=>(+n).toLocaleString("en-US")+" ft",windW=(d,k,g)=>k==null?"Not reported":k<1?"Calm":`${d==null?"Variable":["North","Northeast","East","Southeast","South","Southwest","West","Northwest"][Math.round(d/45)%8]} at ${Math.round(k)} kt (${Math.round(k*1.151)} mph)`+(g>0?`, gusts ${Math.round(g)} kt (${Math.round(g*1.151)} mph)`:"");
const skyW=S=>S.length?S.map(([c,l])=>SKYW[c]?SKYW[c]+(l!=null&&!/CLR|SKC|NSC/.test(c)?" at "+ftc(l):""):"").filter(Boolean).join(", "):"Not reported";
const visW=v=>v==null?"Not reported":v>6?"More than 6 miles":v>=1?`${+v.toFixed(1)} ${v===1?"mile":"miles"}`:`${+v.toFixed(2)} mile`;
window.airportReports=function(box,stations){
  const saved=(()=>{try{return localStorage.getItem("cwx.metar")||savedAp()||""}catch(e){return""}})(),icao=s=>/^[A-Z0-9]{3}$/.test(s)&&/[A-Z]/.test(s)?"K"+s:s;
  const inp=h("input",{type:"search",list:"apList",placeholder:"Airport name or code","aria-label":"Airport name or code",autocomplete:"off"}),dl=h("datalist",{id:"apList"}),out=h("div",{class:"ap-out"}),msg=h("span",{class:"note"});
  const names=()=>stations().filter(s=>/^[A-Z]{3,4}$/.test(s.id)).map(s=>({id:icao(s.id),n:s.name,big:s.big}));
  function go(q){q=(q||"").trim();if(!q)return;const L=names(),u=q.toUpperCase(),code=/\(([A-Z0-9]{4})\)$/.exec(u),m=code?{id:code[1]}:L.find(s=>s.id===u||s.id==="K"+u)||L.filter(s=>s.n.toUpperCase().includes(u)).sort((a,b)=>(b.big||0)-(a.big||0)||a.n.length-b.n.length)[0]||(/^[KPT][A-Z0-9]{3}$/.test(u)?{id:u}:null);
    if(!m){msg.textContent="No airport by that name. Try its code, like KORD.";return}msg.textContent="";const s=L.find(x=>x.id===m.id);inp.value=s?`${s.n} (${s.id})`:m.id;try{localStorage.setItem("cwx.metar",m.id)}catch(e){}load(m.id,s)}
  let gen=0;
  async function load(id,s){const g=++gen;out.replaceChildren(h("p",{class:"note",text:"Loading "+id+"…"}));
    const[o,t]=await Promise.all([iemJ(`/api/1/currents.json?station=${iemId(id)}`).then(j=>(j.data||[]).filter(r=>/ASOS|AWOS/.test(r.network)&&r.raw).sort((a,b)=>Date.parse(b.utc_valid)-Date.parse(a.utc_valid))[0]).catch(()=>null),iemJ(`/api/1/nws/taf.json?station=${id}`).then(j=>j.data||[]).catch(()=>[])]);
    if(g!==gen)return;out.replaceChildren(metar(o,id,s),taf(t,id))}
  const tag=c=>h("span",{class:"ap-cat",style:"background:"+CATS[c][1],text:c,title:CATS[c][2]});
  function metar(o,id,s){if(!o)return h("section",{class:"wk ap-card"},[h("h2",{text:"Latest report (METAR)"}),h("p",{text:`No report from ${id} right now.`})]);
    const sky=[1,2,3,4].map(i=>[o["skyc"+i],o["skyl"+i]]).filter(x=>x[0]),c=flightCat(o.vsby,sky),wx=[].concat(o.wxcodes||[]).map(wxWords).join(", "),mins=Math.round((Date.now()-Date.parse(o.utc_valid))/6e4),C=f=>Math.round((f-32)*5/9);
    const row=(k,v)=>v?h("div",{},[h("dt",{text:k}),h("dd",{text:v})]):null;
    return h("section",{class:"wk ap-card"},[h("div",{class:"ap-h"},[h("h2",{text:(o.name||s&&s.n||id).toLowerCase().replace(/(^|[ \/-])[a-z]/g,x=>x.toUpperCase())}),tag(c),h("span",{class:"note",text:`${id} · ${mins<2?"just now":mins<100?mins+" min ago":"at "+new Date(o.utc_valid).toLocaleString([],{weekday:"short",hour:"numeric",minute:"2-digit"})}`})]),
      h("p",{text:CATS[c][2]+"."}),h("dl",{},[row("Wind",windW(o.drct,o.sknt,o.gust)),row("Visibility",o.vsby>=10?"10 miles or more":visW(o.vsby)),row("Weather",cap1(wx)),row("Sky",skyW(sky)),
        row("Temperature",o.tmpf==null?"":`${Math.round(o.tmpf)}°F (${C(o.tmpf)}°C)`),row("Dew point",o.dwpf==null?"":`${Math.round(o.dwpf)}°F (${C(o.dwpf)}°C)`),row("Pressure",o.alti==null?"":`${o.alti.toFixed(2)} in`+(o.mslp!=null?` (${o.mslp.toFixed(1)} mb)`:""))]),
      h("h3",{text:"As sent"}),h("code",{class:"ap-raw",text:o.raw})])}
  function taf(T,id){const card=k=>h("section",{class:"wk ap-card"},[h("h2",{text:"Airport forecast (TAF)"}),...k]);
    if(!T.length)return card([h("p",{text:`There is no airport forecast for ${id}. Only about 700 larger airports get one, so try the nearest big airport.`})]);
    const z=Date.parse(T[0].utc_taf_expire),a=Date.parse(T[0].utc_taf_issue),sky=r=>(r.skyc||[]).map((c,i)=>[c,(r.skyl||[])[i]]);
    const main=T.filter(r=>/Observation|Forecast|Becoming/i.test(r.ftype)&&!r.is_tempo),side=T.filter(r=>!main.includes(r));main.forEach((r,i)=>{r.a=Math.max(a,Date.parse(r.utc_valid));r.b=i+1<main.length?Math.max(r.a,Date.parse(main[i+1].utc_valid)):z});
    // a change line lists only what changes, so the rest carries over from the line before
    main.forEach((r,i)=>{const p=main[i-1];r.v=r.visibility??(p&&p.v);r.s=sky(r).length?sky(r):p?p.s:[];r.k=r.sknt??(p&&p.k);r.d=r.sknt!=null?r.drct:p&&p.d;r.g=r.sknt!=null?r.gust:p&&p.g;r.c=flightCat(r.v,r.s)});
    const at=t=>new Date(t).toLocaleTimeString([],{hour:"numeric"}),day=t=>new Date(t).toLocaleDateString([],{weekday:"short"}),span=(x,y)=>`${day(x)} ${at(x)} to ${day(y)===day(x)?"":day(y)+" "}${at(y)}`,pc=t=>Math.max(0,Math.min(100,(t-a)/(z-a)*100)).toFixed(2);
    side.forEach(r=>{r.a=Math.max(a,Date.parse(r.utc_valid));r.b=Math.min(z,Date.parse(r.utc_end_valid||T[0].utc_taf_expire));const m=[...main].reverse().find(x=>x.a<=r.a)||main[0];r.c=flightCat(r.visibility??m.v,sky(r).length?sky(r):m.s)});
    const seg=(r,cl)=>h("button",{class:"taf-s "+cl,style:`left:${pc(r.a)}%;width:${(pc(r.b)-pc(r.a)).toFixed(2)}%;background:${CATS[r.c][1]}`,title:span(r.a,r.b),"aria-label":`${span(r.a,r.b)}: ${r.c}`,text:r.b-r.a>5*36e5||cl==="side"?r.c:"",onclick(){document.getElementById("taf"+T.indexOf(r))?.scrollIntoView({block:"nearest",behavior:"smooth"})}});
    const now=Date.now(),hrs=[];for(let t=Math.ceil(a/108e5)*108e5;t<z;t+=(z-a>25*36e5?216e5:108e5))hrs.push(t);
    const words=r=>{const wx=[].concat(r.presentwx||[]).map(wxWords).join(", "),S=sky(r);return[r.sknt!=null?"Wind "+windW(r.drct,r.sknt,r.gust).replace(/^./,x=>x.toLowerCase()):"",wx?cap1(wx):"",r.visibility!=null?"Visibility "+visW(r.visibility).toLowerCase():"",S.length?skyW(S):""].filter(Boolean).join(". ")+"."};
    return card([h("p",{class:"note",text:`Covers ${span(a,z)}, in your time zone.`}),
      h("div",{class:"taf",role:"group","aria-label":"Forecast timeline"},[h("div",{class:"taf-r"},main.map(r=>seg(r,"main"))),side.length?h("div",{class:"taf-r sm"},side.map(r=>seg(r,"side"))):null,now>a&&now<z?h("i",{class:"taf-now",style:`left:${pc(now)}%`,title:"Now"}):null,h("div",{class:"taf-x"},hrs.map(t=>h("span",{style:`left:${pc(t)}%`,text:at(t)})))]),
      h("div",{class:"taf-key"},Object.entries(CATS).map(([k,c])=>h("span",{},[h("i",{style:"background:"+c[1]}),k]))),side.length?h("p",{class:"note",text:"The thin bar is for spells that come and go, or that are only possible."}):null,
      h("ul",{class:"taf-l"},T.map((r,i)=>h("li",{id:"taf"+i},[tag(r.c),h("div",{},[h("b",{text:(r.is_tempo||/tempo/i.test(r.ftype)?"At times, ":/prob/i.test(r.ftype)?(/PROB(\d+)/.exec(r.raw)||[,"30"])[1]+"% chance, ":"")+span(r.a,r.b)}),h("span",{text:words(r)})])]))),
      h("h3",{text:"As sent"}),h("code",{class:"ap-raw",text:`TAF ${id}\n`+T.map(r=>r.raw).join("\n")})])}
  box.append(h("form",{class:"ap-pick",onsubmit(e){e.preventDefault();go(inp.value)}},[inp,dl,h("button",{class:"btn2",text:"Show"}),msg]),out);
  inp.onfocus=()=>{if(!dl.children.length)dl.append(...names().sort((a,b)=>(b.big||0)-(a.big||0)).map(s=>h("option",{value:`${s.n} (${s.id})`})));inp.select()};inp.onchange=()=>{if(/\([A-Z0-9]{4}\)$/.test(inp.value))go(inp.value)};
  go(saved||"KORD")};

// ---- Today's extremes: the five biggest numbers in the lower 48 since midnight (each station's own local day).
// A bad sensor always wins a contest like this (44 inches of rain in Tampa, 98° in Arkansas in December), so a reading only
// counts when stations near it back it up. Mount Washington's wind is real and has no neighbors like it, so it is let through.
window.obsExtremes=function(S){
  const US=S.filter(o=>o.lat>24.4&&o.lat<49.5&&o.lon>-125&&o.lon<-66.8),mi=(a,b)=>Math.hypot((a.lat-b.lat)*69,(a.lon-b.lon)*69*Math.cos(a.lat*Math.PI/180));
  const near=(o,k)=>US.filter(x=>x!==o&&x[k]!=null&&Math.abs(x.lat-o.lat)<1.5&&Math.abs(x.lon-o.lon)<2&&mi(o,x)<90).map(x=>x[k]);
  const mid=N=>[...N].sort((a,b)=>a-b)[N.length>>1];
  const ok={max_tmpf:(v,N)=>v-mid(N)<=14,min_tmpf:(v,N)=>mid(N)-v<=25,max_gust:(v,N,o)=>o.id==="MWN"||v<=Math.max(...N)*1.5+5,pday:(v,N)=>v<=Math.max(...N)*3+.5,snow:(v,N)=>v<=24};
  const top=(k,dir,min)=>{const L=US.filter(o=>o[k]!=null&&(min==null||o[k]>=min)).sort((a,b)=>dir*(b[k]-a[k]));for(const o of L.slice(0,40)){const N=near(o,k);if(k==="snow"||N.length>=3?ok[k](o[k],N.length?N:[0],o):false)return o}return null};
  return[["Hottest","max_tmpf",top("max_tmpf",1),v=>Math.round(v)+"°"],["Coldest","min_tmpf",top("min_tmpf",-1),v=>Math.round(v)+"°"],["Strongest gust","max_gust",top("max_gust",1),v=>Math.round(v*1.151)+" mph"],["Most rain","pday",top("pday",1,.01),v=>v.toFixed(2)+" in"],["Most snow","snow",top("snow",1,.1),v=>v.toFixed(1)+" in"]]};
