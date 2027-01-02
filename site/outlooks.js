/* Outlooks: the official NOAA outlooks for severe storms, heavy rain, winter weather and the tropics, each with a
   plain-English guide, plus the long-range pages (MJO, teleconnections). Images load straight from NOAA. */
const SPC="https://www.spc.noaa.gov/products/outlook/",SPCP="https://www.spc.noaa.gov/products/",WPC="https://www.wpc.ncep.noaa.gov/",NHC="https://www.nhc.noaa.gov/",CPC="https://www.cpc.ncep.noaa.gov/products/predictions/";
const CPC_KEY=[["#e7642b","Above normal","Shading shows the chance of warmer (or wetter) than normal. Darker = more confident."],["#3d7fd1","Below normal","Colder (or drier) than normal."],["#d8d8d8","Near normal / equal chances","No strong lean either way."]];
const OTABS_ALL=[
  ["severe","Severe storms",{
    lede:"The Storm Prediction Center's outlook for thunderstorms that could bring tornadoes, damaging wind or large hail.",
    imgs:[...[1,2,3].map(d=>[`${SPC}day${d}otlk.png`,d===1?"Today (Day 1)":d===2?"Tomorrow (Day 2)":"Day 3"]),
      [`${SPC}day1probotlk_torn.png`,"Today: chance of a tornado"],[`${SPC}day1probotlk_wind.png`,"Today: chance of damaging wind"],[`${SPC}day1probotlk_hail.png`,"Today: chance of large hail"],
      [`${SPCP}exper/day4-8/day48prob.gif`,"Days 4 to 8"],[`${SPCP}watch/validww.png`,"Tornado & severe thunderstorm watches now"],[`${SPCP}md/validmd.png`,"Mesoscale discussions now (storms forecasters are watching)"]],
    key:[["#c1e9c1","Thunderstorms","General storms, not expected to be severe."],["#66a366","1 · Marginal","Isolated severe storms possible."],["#ffe066","2 · Slight","Scattered severe storms possible."],
      ["#ffa366","3 · Enhanced","Numerous severe storms possible."],["#e06666","4 · Moderate","Widespread severe storms likely."],["#ee99ee","5 · High","A major severe weather outbreak is expected."]],
    tip:"Even a Marginal or Slight risk can bring a tornado. On those days, know where you'd take shelter and keep a way to get warnings.",
    src:["Storm Prediction Center","https://www.spc.noaa.gov/products/outlook/"]}],
  ["rain","Rain & flooding",{
    lede:"How much rain the Weather Prediction Center expects, and where flash flooding is a risk.",
    imgs:[[`${WPC}qpf/fill_94qwbg.gif`,"Rain today (Day 1)"],[`${WPC}qpf/fill_98qwbg.gif`,"Rain tomorrow (Day 2)"],[`${WPC}qpf/fill_99qwbg.gif`,"Rain Day 3"],[`${WPC}qpf/p168i.gif`,"Total rain, next 7 days"],
      [`${WPC}qpf/94ewbg.gif`,"Flash flood risk today"],[`${WPC}qpf/98ewbg.gif`,"Flash flood risk tomorrow"],[`${WPC}qpf/99ewbg.gif`,"Flash flood risk Day 3"]],
    key:[["#7fff00","Marginal (5%+)","Isolated flash flooding possible."],["#ffa500","Slight (15%+)","Scattered flash flooding possible."],["#ff0000","Moderate (40%+)","Numerous flash floods likely."],["#ff00ff","High (70%+)","Widespread, severe flash flooding expected."]],
    keyTitle:"Flash flood risk levels",
    tip:"The flood maps show the chance that rain overwhelms the ground and streams within 25 miles of a point. Never drive through water on a road.",
    src:["Weather Prediction Center","https://www.wpc.ncep.noaa.gov/"]}],
  ["winter","Winter",{
    lede:"The Weather Prediction Center's chance of 4 and 8 inches of snow, and a quarter inch of ice, day by day.",
    imgs:[...[1,2,3].map(d=>[`${WPC}wwd/day${d}_psnow_gt_04_conus.gif`,`Chance of 4"+ of snow, Day ${d}`]),...[1,2,3].map(d=>[`${WPC}wwd/day${d}_psnow_gt_08_conus.gif`,`Chance of 8"+ of snow, Day ${d}`]),
      ...[1,2].map(d=>[`${WPC}wwd/day${d}_pice_gt_25_conus.gif`,`Chance of a quarter inch of ice, Day ${d}`])],
    tip:"These are chances, not amounts: 70% means 4 inches or more is likely; 10% means it's possible but unlikely. For amounts, compare the snow maps on the Models page.",
    src:["Weather Prediction Center winter weather desk","https://www.wpc.ncep.noaa.gov/wwd/winter_wx.shtml"]}],
  ["fire","Fire weather",{
    lede:"Where dry air, strong wind and dry ground could let fires spread fast, from the Storm Prediction Center.",
    imgs:[[`${SPCP}fire_wx/day1otlk_fire.gif`,"Fire weather today (Day 1)"],[`${SPCP}fire_wx/day2otlk_fire.gif`,"Fire weather tomorrow (Day 2)"],[`${SPCP}exper/fire_wx/imgs/day38_fire.gif`,"Days 3 to 8"]],
    key:[["#d9b38c","Elevated","Fires could spread if they start."],["#ff8c00","Critical","Strong wind and very dry air: fires can spread quickly."],["#ff00ff","Extremely critical","Very dangerous: any fire could grow out of control."],["#c08040","Dry thunderstorms","Lightning with little rain, which can start new fires."]],
    tip:"On Critical days, skip burning yard waste, don't park on dry grass, and secure anything that throws sparks (trailer chains, mowers).",
    src:["Storm Prediction Center fire weather","https://www.spc.noaa.gov/products/fire_wx/"]}],
  ["fronts","Fronts & hazards",{
    lede:"Where the highs, lows and fronts are now and where forecasters expect them, plus the big weather threats over the next week.",
    imgs:[[`${WPC}sfc/namussfcwbg.gif`,"Fronts and pressure right now"],[`${WPC}basicwx/92fndfd.gif`,"Fronts tomorrow (24 hours)"],[`${WPC}basicwx/99fndfd.gif`,"Fronts in 48 hours"],
      [`${WPC}medr/9jhwbg_conus.gif`,"Day 3"],[`${WPC}medr/9khwbg_conus.gif`,"Day 4"],[`${WPC}medr/9lhwbg_conus.gif`,"Day 5"],[`${WPC}medr/9mhwbg_conus.gif`,"Day 6"],[`${WPC}medr/9nhwbg_conus.gif`,"Day 7"],
      [`${WPC}threats/final/hazards_d3_7_contours.png`,"Weather hazards, Days 3 to 7"]],
    key:[["#1f4fd8","Cold front","Blue line with triangles: colder air is pushing in."],["#d81e1e","Warm front","Red line with half circles: warmer air is moving north."],["#8a46d6","Occluded front","Purple: the storm has matured and is wrapping up."],["#666","H and L","High pressure (usually calm and dry) and low pressure (storms)."]],
    keyTitle:"How to read the front maps",
    tip:"Most rain and storms line up along fronts and around lows. Comparing Day 3 through Day 7 is a quick way to see when the next storm arrives.",
    src:["Weather Prediction Center","https://www.wpc.ncep.noaa.gov/"]}],
  ["temps","Warm or cold ahead",{
    lede:"The Climate Prediction Center's odds of warmer or colder, wetter or drier than normal, from about a week out to a month.",
    imgs:[[`${CPC}610day/610temp.new.gif`,"Temperature, 6 to 10 days"],[`${CPC}610day/610prcp.new.gif`,"Precipitation, 6 to 10 days"],[`${CPC}814day/814temp.new.gif`,"Temperature, 8 to 14 days"],
      [`${CPC}814day/814prcp.new.gif`,"Precipitation, 8 to 14 days"],[`${CPC}WK34/gifs/WK34temp.gif`,"Temperature, weeks 3 and 4"],[`${CPC}WK34/gifs/WK34prcp.gif`,"Precipitation, weeks 3 and 4"]],
    key:CPC_KEY,keyTitle:"What the colors mean",
    tip:"These are odds, not amounts. 60% above normal still leaves a 40% chance it isn't. They're best for planning a trip or a project weeks out.",
    src:["Climate Prediction Center","https://www.cpc.ncep.noaa.gov/"]}],
  ["drought","Drought",{
    lede:"How dry the ground is across the country this week, from the U.S. Drought Monitor.",
    imgs:[["https://droughtmonitor.unl.edu/data/png/current/current_usdm.png","U.S. Drought Monitor (updated Thursdays)"]],
    key:[["#ffff00","D0 · Abnormally dry","Heading into or coming out of drought."],["#fcd37f","D1 · Moderate","Some crop and pasture damage, streams low."],["#ffaa00","D2 · Severe","Water shortages common."],["#e60000","D3 · Extreme","Major crop losses, widespread shortages."],["#730000","D4 · Exceptional","Emergencies from water shortages."]],
    tip:"Drought builds and fades slowly. One big rain helps the top of the soil, but it usually takes weeks of wet weather to change the map.",
    src:["U.S. Drought Monitor","https://droughtmonitor.unl.edu/"]}],
  ["tropics","Tropics",{
    lede:"The National Hurricane Center's 7-day outlook for the Atlantic and Eastern Pacific, and any active storms.",
    imgs:[[`${NHC}xgtwo/two_atl_7d0.png`,"Atlantic: next 7 days"],[`${NHC}xgtwo/two_pac_7d0.png`,"Eastern Pacific: next 7 days"]],
    key:[["#ffff00","Low","Under 40% chance of becoming a tropical storm or hurricane in 7 days."],["#ff8c00","Medium","40–60% chance."],["#ff0000","High","Over 60% chance."]],
    keyTitle:"Development chance (shaded areas, X = where it is now)",
    tip:"Hurricane season runs June 1 to November 30 in the Atlantic. The cone shows where the center may go, not how big the storm is: impacts often reach well outside it.",
    src:["National Hurricane Center","https://www.nhc.noaa.gov/"]}],
  ["long","Long range",{lede:"The slow patterns that steer the weather weeks ahead."}]];
function outlooksPage(){
  const OTABS=OTABS_ALL.filter(t=>t[0]!=="tropics");        // the tropics have their own tab now (Tropical, coming soon)
  const nl=true;if(nl)OTABS.push(["town","Your town",{}]);
  let tab=(location.hash.slice(1))||"severe";if(tab==="tropics"){location.replace("tropical.html");return}if(!OTABS.some(t=>t[0]===tab))tab="severe";
  const bust="?t="+Math.floor(Date.now()/9e5),box=h("div"),tabs=h("div",{class:"tabs otabs",role:"tablist"});
  if(nl)box.addEventListener("click",e=>{const t=e.target.closest(".nl-olside h3");if(t&&document.documentElement.classList.contains("phone"))t.parentElement.classList.toggle("nl-open")});
  if(nl){box.className="nl-olbox";app.replaceChildren(h("div",{class:"nl-oltitle"},[h("h1",{text:"NWS Outlooks"}),h("p",{class:"lede",text:"The official forecasts from the National Weather Service's national centers, explained."})]),tabs,box)}
  else app.replaceChildren(h("h1",{text:"NWS Outlooks"}),h("p",{class:"lede",text:"The official forecasts from the National Weather Service's national centers, explained: severe storms, flooding, snow and ice, fire weather, fronts and the weeks ahead. People make these, not a computer model on its own."}),tabs,box);
  const PH=nl&&document.documentElement.classList.contains("phone"),SHORT={"Severe storms":"Severe","Rain & flooding":"Rain","Fire weather":"Fire","Fronts & hazards":"Fronts","Warm or cold ahead":"Warm/cold","Long range":"Long range"};
  const shortCap=c=>c.replace(/^Today \((Day 1)\)$/,"$1").replace(/^Tomorrow \((Day 2)\)$/,"$1").replace(/^Today: chance of (a |large |damaging )?/,"").replace(/^./,x=>x.toUpperCase());
  function draw(){tabs.replaceChildren(...OTABS.map(([k,n])=>h("button",{text:PH&&SHORT[n]||n,role:"tab","aria-selected":String(k===tab),"aria-current":k===tab?"true":false,onclick(){tab=k;history.replaceState(null,"","#"+k);draw()}})));
    const [,name,o]=OTABS.find(t=>t[0]===tab);
    if(tab==="town"){olTown(box,k=>{tab=k;history.replaceState(null,"","#"+k);draw();scrollTo({top:0,behavior:"smooth"})});return}
    if(tab==="long"&&nl){const wk=`${CPC}WK34/gifs/WK34temp.gif`,bust2="?t="+Math.floor(Date.now()/9e5);
      box.replaceChildren(h("p",{class:"nl-ollede",text:o.lede}),h("div",{class:"nl-ollong"},[["🌀","MJO","mjo.html","The tropical pulse: what it suggests for the next 2 to 6 weeks."],["🧭","Stratospheric warming","mjo.html#Stratosphere","Is the polar vortex about to break down? Maps, a 3D view and the chance of it from three ensembles."],["🔗","Teleconnections","mjo.html#Teleconnections","The AO, NAO and PNA: the big patterns that tilt the next few weeks warm or cold, wet or dry."],["🌊","ENSO: El Niño & La Niña","enso.html","Where the Pacific is headed and what that usually means for the season ahead."]].map(([ic,t,u,d])=>h("a",{href:u},[h("span",{class:"nl-lti",text:ic}),h("div",{},[h("b",{text:t+" ›"}),h("span",{text:d})])]))),
        h("div",{class:"nl-ol34"},[h("figure",{class:"ol-fig"},[h("a",{href:wk,target:"_blank",rel:"noopener"},[h("img",{src:wk+bust2,alt:"Week 3-4 temperature outlook",loading:"lazy",onerror(){this.closest("figure").classList.add("ol-miss")}})]),h("figcaption",{text:"Furthest official outlook: weeks 3 and 4"})]),
          h("div",{class:"ol-tip nl-oltip"},[h("h3",{text:"Good to know"}),h("p",{text:"Past about two weeks, nobody can forecast a single storm. These patterns tilt the odds for a whole stretch of weeks, warm or cold, wet or dry."})])]));return}
    if(tab==="long"){box.replaceChildren(h("p",{class:"lede",text:o.lede}),h("div",{class:"tool-list ol-long"},[
      h("a",{href:"mjo.html"},[h("b",{text:"MJO"}),h("span",{text:"The tropical pulse: what it suggests for the next 2 to 6 weeks."})]),
      h("a",{href:"mjo.html#Stratosphere"},[h("b",{text:"Stratospheric warming"}),h("span",{text:"Is the polar vortex about to break down? Maps, a 3D view and the chance of it from three ensembles."})]),
      h("a",{href:"mjo.html#Teleconnections"},[h("b",{text:"Teleconnections"}),h("span",{text:"The AO, NAO and PNA: the big patterns that tilt the next few weeks warm or cold, wet or dry."})]),
      h("a",{href:"mjo.html#ENSO"},[h("b",{text:"ENSO: El Niño & La Niña"}),h("span",{text:"Where the Pacific is headed and what that usually means for the season ahead."})])]));return}
    const imgs=nl?o.imgs.slice(0,6):o.imgs,extra=nl?o.imgs.slice(6):[];
    const grid=h("div",{class:"ol-grid"},imgs.map(([u,cap])=>h("figure",{class:"ol-fig"},[h("a",{href:u,target:"_blank",rel:"noopener"},[h("img",{src:u+bust,alt:cap,loading:"lazy",onerror(){this.closest("figure").classList.add("ol-miss")}})]),h("figcaption",{text:cap})])));
    const key=o.key?h("div",{class:"ol-key"},[h("h3",{text:o.keyTitle||"What the colors mean"}),h("ul",{},o.key.map(([c,n,t])=>h("li",{},[h("i",{style:"background:"+c}),h("b",{text:n}),h("span",{text:" "+t})])))]):null;
    const storms=tab==="tropics"?h("div",{class:"ol-storms"}):null;
    let dtabs=null;if(PH&&imgs.length>1){const figs=[...grid.children];let on=0;dtabs=h("div",{class:"nl-oldays"});
      const pick=i=>{on=i;figs.forEach((f,j)=>f.classList.toggle("nl-on",j===i));dtabs.querySelectorAll("button").forEach((b,j)=>b.setAttribute("aria-pressed",String(j===i)))};
      dtabs.append(...imgs.map(([,c],i)=>h("button",{text:shortCap(c),onclick(){pick(i)}})));grid.classList.add("nl-one");pick(0)}
    if(nl){box.replaceChildren(h("p",{class:"nl-ollede",text:o.lede}),...(dtabs?[dtabs]:[]),grid,h("div",{class:"nl-olside"},[...(key?[key]:[]),h("div",{class:"ol-tip nl-oltip"},[h("h3",{text:"Good to know"}),h("p",{text:o.tip}),h("small",{},["Source: ",h("a",{href:o.src[1],target:"_blank",rel:"noopener",text:o.src[0]}),". Tap a map for full size."])])]),
      ...(extra.length?[h("div",{class:"nl-olextra"},[h("span",{text:"Also on this tab:"}),...extra.map(([u,cap])=>h("a",{href:u,target:"_blank",rel:"noopener",text:cap}))])]:[]));return}
    box.replaceChildren(h("p",{class:"lede",text:o.lede}),...(storms?[storms]:[]),grid,...(key?[key]:[]),h("p",{class:"ol-tip"},[h("b",{text:"Good to know: "}),o.tip]),
      h("p",{class:"note"},["Source: ",h("a",{href:o.src[1],target:"_blank",rel:"noopener",text:o.src[0]}),". Images update on NOAA's schedule; tap one for full size."]));
    if(storms)fetch("data/tropics.json?t="+Math.floor(Date.now()/3e5)).then(r=>r.json()).then(j=>{const S=j.activeStorms||[];
      if(!S.length){storms.replaceChildren(h("p",{class:"al-none",text:"No active tropical storms or hurricanes right now."}));return}
      storms.replaceChildren(h("h3",{text:"Active storms"}),...S.map(s=>{const bas=(s.id||"").slice(0,2).toLowerCase(),num=(s.id||"").slice(2,4),dir={al:"AT",ep:"EP",cp:"CP"}[bas]||"AT",
        cone=`${NHC}storm_graphics/${dir}${num}/${(s.id||"").toUpperCase()}_5day_cone_with_line_and_wind.png`;
        return h("div",{class:"ol-storm"},[h("img",{src:cone+bust,alt:"Forecast cone for "+s.name,loading:"lazy",onerror(){this.remove()}}),
          h("div",{},[h("b",{text:`${s.classification==="HU"?"Hurricane":s.classification==="TS"?"Tropical Storm":s.classification==="TD"?"Tropical Depression":"Storm"} ${s.name}`}),
            h("div",{text:[s.intensity?`Winds ${Math.round(s.intensity*1.15)} mph`:"",s.pressure?`${s.pressure} mb`:"",s.movementDir!=null&&s.movementSpeed!=null?`moving ${["N","NE","E","SE","S","SW","W","NW"][Math.round(s.movementDir/45)%8]} at ${Math.round(s.movementSpeed*1.15)} mph`:""].filter(Boolean).join(" · ")}),
            ...(s.publicAdvisory&&s.publicAdvisory.url?[h("a",{href:s.publicAdvisory.url,target:"_blank",rel:"noopener",text:"Latest advisory →"})]:[])])])}))}).catch(()=>storms.remove())}
  draw();
}
// New look: every outlook for one town, in plain words. Shapes come from data/ol.json (built from SPC, WPC and CPC every 15 minutes).
function olInside(pt,rings){let c=false;const[x,y]=pt;for(const r of rings)for(let i=0,j=r.length-1;i<r.length;j=i++){const[xi,yi]=r[i],[xj,yj]=r[j];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c}return c}
// The Climate Prediction Center's shapes cover the whole country, but they are smoothed, so a town on the coast or on a seam can sit just outside all of them (Boston did).
// Such a town takes the nearest shape within about 10 miles.
function olNear([x,y],L){const kx=Math.cos(y*Math.PI/180);let best=null,bd=.15;for(const f of L)for(const r of f.r)for(let i=1;i<r.length;i++){
  const ax=(r[i-1][0]-x)*kx,ay=r[i-1][1]-y,dx=(r[i][0]-x)*kx-ax,dy=r[i][1]-y-ay,t=Math.max(0,Math.min(1,-(ax*dx+ay*dy)/(dx*dx+dy*dy||1))),d=Math.hypot(ax+t*dx,ay+t*dy);if(d<bd){bd=d;best=f}}return best}
// Snow and ice for the town, day by day, from the local National Weather Service office's own forecast grid (api.weather.gov)
async function winterRows(lat,lon,a){
  const p=(await nwsJ(`/points/${lat.toFixed(4)},${lon.toFixed(4)}`)).properties,g=(await nwsJ(p.forecastGridData.replace(NWS,""))).properties,tz=p.timeZone;
  const key=t=>new Intl.DateTimeFormat("en-CA",{timeZone:tz}).format(new Date(t)),D=[0,1,2].map(i=>key(Date.now()+i*864e5));
  const sum=k=>{const s=[0,0,0];let any=false;((g[k]||{}).values||[]).forEach(v=>{const[t,d]=v.validTime.split("/"),m=/P(?:(\d+)D)?T?(?:(\d+)H)?/.exec(d),n=(+(m[1]||0)*24+ +(m[2]||0))||1;any=true;
    for(let i=0;i<n;i++){const T=Date.parse(t)+i*36e5,j=D.indexOf(key(T));if(j>=0&&T>Date.now()-36e5)s[j]+=(v.value||0)/n/25.4}});if(!any)throw 0;return s};      // hours already gone don't count, so "Today" is what is still to come
  const sn=sum("snowfallAmount"),ic=sum("iceAccumulation");
  return D.map((_,i)=>{const s=sn[i],z=ic[i],ice=z>=.01?`ice ${z<.1?"under 0.1":z.toFixed(1)} in`:"",r=s<.1?"":s<1?"under 1 in of snow":s<2?"about 1 in of snow":`about ${Math.round(s)} in of snow`;
    return{t:r||ice?(x=>x[0].toUpperCase()+x.slice(1))([r,ice].filter(Boolean).join(", ")):"No snow or ice expected",c:z>=.25?"#c400c4":z>=.01?"#d8438f":s>=6?"#1b3f9c":s>=1?"#2467c9":s>=.1?"#6fa8e8":"#8aa0b3"}})}
async function olTown(box,goTab){
  const DET=((typeof M!=="undefined"&&M.models)||[]).filter(m=>m.meteo&&m.meteo.length);
  if(!DET.length){box.replaceChildren(h("p",{class:"note",text:"Town data isn't loaded yet. Try again in a minute."}));return}
  const all=DET[0].meteo.flatMap(s=>s.airports.map(a=>({...a,st:s.st,sn:s.name})));
  let ap=savedAp();if(!all.some(a=>a.id===ap))ap="";
  const loadState=st=>fetch(`${DET[0].mbase||"data/meteo/"+DET[0].id}/${st}.json?t=${encodeURIComponent(DET[0].v||"")}`).then(r=>r.json()).then(X=>X.airports);
  const head=h("div",{class:"nl-town"}),pick=h("div",{class:"nl-townpick",hidden:true}),cards=h("div",{class:"nl-olcards"}),foot=h("p",{class:"note"});
  const TP=townPicker(all,ap,id=>{ap=id;try{localStorage.setItem("meteoAirport",id)}catch(e){}pick.hidden=true;run()},loadState,true);pick.append(TP.el);
  box.replaceChildren(head,pick,cards,foot);
  let OL=null;
  async function run(){
    if(!ap){pick.hidden=false;head.replaceChildren(h("div",{},[h("span",{class:"nl-tk",text:"Outlooks for your town"}),h("b",{text:"Pick your town"})]));cards.replaceChildren(h("p",{class:"note",text:"Pick your town above to see what every outlook says for it."}));return}
    const a=withPlace(all.find(x=>x.id===ap));
    head.replaceChildren(h("div",{},[h("span",{class:"nl-tk",text:"Outlooks for"}),h("b",{text:a.place?a.n:a.n+", "+a.st})]),h("button",{class:"nl-chg",text:"Change town",onclick(){pick.hidden=!pick.hidden}}));
    cards.replaceChildren(h("p",{class:"note",text:"Checking every outlook for "+a.n+"…"}));
    let lat=a.lat,lon=a.lon;if(lat==null){try{const X=await loadState(a.st),p=X[ap];lat=p.lat;lon=p.lon}catch(e){}}
    try{OL=OL||await fetch("data/ol.json?t="+Math.floor(Date.now()/9e5)).then(r=>{if(!r.ok)throw 0;return r.json()})}catch(e){OL=null}
    if(!OL||lat==null){cards.replaceChildren(h("p",{class:"note",text:"The town view isn't ready yet. The other tabs have the full maps."}));return}
    const pt=[lon,lat],hit=k=>(OL[k]||[]).filter(f=>olInside(pt,f.r));
    const SPC={TSTM:[0,"Thunderstorms possible","#55bb55"],MRGL:[1,"Level 1 of 5: Marginal","#2e8b57"],SLGT:[2,"Level 2 of 5: Slight","#e8c000"],ENH:[3,"Level 3 of 5: Enhanced","#ee8a00"],MDT:[4,"Level 4 of 5: Moderate","#e03a3a"],HIGH:[5,"Level 5 of 5: High","#c400c4"]};
    const spc=d=>{if(!OL["spc"+d])return {t:"Not available right now",c:"#8aa0b3",lv:-1};const f=hit("spc"+d).map(x=>SPC[x.k]).filter(Boolean).sort((a,b)=>b[0]-a[0])[0];return f?{t:f[1],c:f[2],lv:f[0]}:{t:"No storms expected",c:"#8aa0b3",lv:-1}};
    const ERO=[["High",4,"Level 4 of 4: High","#c400c4"],["Moderate",3,"Level 3 of 4: Moderate","#e03a3a"],["Slight",2,"Level 2 of 4: Slight","#e8c000"],["Marginal",1,"Level 1 of 4: Marginal","#2e8b57"]];
    const ero=d=>{if(!OL["ero"+d])return {t:"Not available right now",c:"#8aa0b3",lv:-1};const ks=hit("ero"+d).map(x=>x.k||"");const r=ERO.find(([w])=>ks.some(k=>k.startsWith(w)));return r?{t:r[2],c:r[3],lv:r[1]}:{t:"No flooding rain expected",c:"#8aa0b3",lv:0}};
    const cpc=(k,up,dn)=>{if(!OL[k])return {t:"Not available right now",c:"#8aa0b3",lv:-1};const f=hit(k).sort((a,b)=>(b.p||0)-(a.p||0))[0]||olNear(pt,OL[k]);if(!f||f.k==="Normal"||!f.p)return{t:f&&f.k==="Normal"?"Near normal":"No lean either way",c:"#8aa0b3"};
      const a=f.k==="Above";return{t:`Leaning ${a?up:dn} (${Math.round(f.p)}% chance)`,c:a?(up==="warmer"?"#e0562a":"#2f8f5b"):(up==="warmer"?"#2f6fe0":"#b07a2a")}};
    const days=["Today","Tomorrow","Day 3"],row=(lab,v)=>h("li",{},[h("i",{class:"nl-dot",style:"background:"+v.c}),h("span",{text:lab}),h("b",{text:v.t})]);
    const card=(title,k,icon,rows,note)=>h("button",{class:"nl-olc",onclick(){goTab(k)}},[h("div",{class:"nl-olh"},[h("b",{text:title}),h("span",{class:"nl-olgo",text:"Full map ›"})]),h("ul",{},rows),...(note?[h("p",{text:note})]:[])]);
    const sv=[1,2,3].map(spc),fl=[1,2,3].map(ero);
    // fire weather: the day's worst area this town is in. A day the feed didn't have says so instead of "none".
    const fire=d=>{if(!OL["fire"+d])return{t:"Not available right now",c:"#8aa0b3",lv:0};const n=hit("fire"+d).map(x=>`${x.k||""} ${x.n||""}`.toLowerCase());
      return n.some(x=>/extreme/.test(x))?{t:"Extremely critical",c:"#c400c4",lv:3}:n.some(x=>/crit/.test(x))?{t:"Critical",c:"#e03a3a",lv:2}:n.some(x=>/dry|thunder|iso|sct|scatt/.test(x))?{t:"Dry lightning possible",c:"#a0622a",lv:1}:n.some(x=>/elev/.test(x))?{t:"Elevated",c:"#ee8a00",lv:1}:{t:"No fire weather concern",c:"#8aa0b3",lv:0}};
    const fr=[1,2,3].map(fire),wBox=card("Winter","winter","❄",days.map(d=>row(d,{t:"Checking…",c:"#8aa0b3"})),null);
    cards.replaceChildren(
      card("Severe storms","severe","⚡",sv.map((v,i)=>row(days[i],v)),sv.some(v=>v.lv>=2)?"Level 2 or higher: keep an eye on watches and warnings that day.":null),
      card("Rain & flooding","rain","☔",fl.map((v,i)=>row(days[i],v)),fl.some(v=>v.lv>=2)?"Level 2 or higher: flash flooding is possible, mainly in low spots and along creeks.":null),
      wBox,
      card("Fire weather","fire","🔥",fr.map((v,i)=>row(days[i],v)),fr.some(v=>v.lv>=2)?"Critical or higher: a fire could spread fast. Skip burning and anything that throws sparks.":null),
      card("Warm or cold ahead","temps","🌡",[row("6–10 days",cpc("c610t","warmer","colder")),row("8–14 days",cpc("c814t","warmer","colder"))],"Compared with normal for this time of year, not exact temperatures."),
      card("Wet or dry ahead","temps","💧",[row("6–10 days",cpc("c610p","wetter","drier")),row("8–14 days",cpc("c814p","wetter","drier"))],null));
    winterRows(lat,lon,a).then(W=>wBox.querySelector("ul").replaceChildren(...W.map((v,i)=>row(days[i],v)))).catch(()=>wBox.querySelector("ul").replaceChildren(...days.map(d=>row(d,{t:"Not available right now",c:"#8aa0b3"}))));
    foot.replaceChildren("From the local National Weather Service office, the Storm Prediction Center, Weather Prediction Center and Climate Prediction Center. Checked ",new Date(Date.parse(OL.at)||Date.now()).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"}),". Tap a card for the full map.")}
  run()}
window.outlooksPage=outlooksPage;
