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
/* ---------- The page itself (new look, Jan 2 2027): buttons that show today's risk, one big map we draw from the official shapes (data/ol.json), a town or tapped spot, and the forecasters' own words.
   Winter, fronts and drought have no shapes, so they show the agencies' pictures in the same layout. If a day's shapes are missing, its official picture takes the map's place. ---------- */
const OV_T=p=>p===0?"#a9b4bf":p>0?(p>=90?"#7d1410":p>=80?"#a51f17":p>=70?"#c8321f":p>=60?"#e0552c":p>=50?"#ee8142":p>=40?"#f6ab66":"#fbd3a0"):(p<=-70?"#173f86":p<=-60?"#1d4fa8":p<=-50?"#3b76cf":p<=-40?"#74a5e6":"#b3d0f5");
const OV_P=p=>p===0?"#a9b4bf":p>0?(p>=70?"#0e6a35":p>=60?"#23904b":p>=50?"#4fb56c":p>=40?"#8ed39a":"#c8ecc8"):(p<=-60?"#6b4216":p<=-50?"#95601f":p<=-40?"#c08a45":"#e6c796");
// Level of one shape: -1 = not in any. Fire: 0 = dry lightning only.
const SPC_LV={TSTM:0,MRGL:1,SLGT:2,ENH:3,MDT:4,HIGH:5},ERO_LV={Marginal:1,Slight:2,Moderate:3,High:4};
const fireLv=f=>{const x=`${f.k||""} ${f.n||""}`.toLowerCase();return /extreme/.test(x)?3:/dry|thunder|iso|sct|scatt/.test(x)?0:/crit/.test(x)?2:/elev/.test(x)?1:-1};
const cpcLv=f=>f.k==="Normal"?0:(f.k==="Above"?1:-1)*(f.p||33);
const OV={
  severe:{k:["spc1","spc2","spc3"],lv:f=>SPC_LV[f.k]??-1,of:5,col:["#c1e9c1","#66a366","#ffe066","#ffa366","#e06666","#ee99ee"],nm:["Thunderstorms","Marginal","Slight","Enhanced","Moderate","High"],
    about:["Not expected to be severe","Isolated severe storms","Scattered severe storms","Numerous severe storms","Widespread severe storms","A major outbreak"],none:"No thunderstorms expected",low:"Storms, not severe",empty:"No severe risk areas",
    say:["No thunderstorms are expected WHEN","No severe storms are expected WHEN","Isolated severe storms are possible WHEN","Scattered severe storms are possible WHEN","Numerous severe storms are possible WHEN","Widespread severe storms are likely WHEN","A major severe weather outbreak is expected WHEN"],
    haz:[["h_torn","Tornado"],["h_wind","Wind"],["h_hail","Hail"]],drawn:6},
  rain:{k:["ero1","ero2","ero3","ero4","ero5"],lv:f=>ERO_LV[String(f.k||"").split(" ")[0]]??-1,of:4,col:[0,"#7fff00","#ffa500","#ff3b30","#ff4dff"],nm:[0,"Marginal","Slight","Moderate","High"],
    about:[0,"5%+ chance, isolated flash floods","15%+ chance, scattered flash floods","40%+ chance, numerous flash floods","70%+ chance, widespread and severe"],none:"No flooding rain expected",empty:"No flood risk areas",
    say:["No flooding rain is expected WHEN",0,"Isolated flash flooding is possible WHEN","Scattered flash flooding is possible WHEN","Numerous flash floods are likely WHEN","Widespread, severe flash flooding is expected WHEN"]},
  fire:{k:["fire1","fire2","fire3"],lv:fireLv,of:3,col:["#c08040","#e8c199","#ff8c00","#ff00ff"],nm:["Dry thunderstorms","Elevated","Critical","Extremely critical"],
    about:["Lightning with little rain can start fires","Fires could spread if they start","Fires can spread quickly","Any fire could grow out of control"],none:"No fire weather concern",low:"Dry lightning",empty:"No fire risk areas",
    say:["No fire weather areas are drawn WHEN","Lightning with little rain could start fires WHEN","Any fire that starts could spread WHEN","Fires can spread quickly WHEN","Extremely dangerous fire weather is expected WHEN"],drawn:2},
  temps:{k:["c610t","c814t"],lv:cpcLv,cpc:["warmer","colder"],c:OV_T,ramp:[-60,-50,-40,-33,0,33,40,50,60,70,80,90]},
  precip:{k:["c610p","c814p"],lv:cpcLv,cpc:["wetter","drier"],c:OV_P,ramp:[-60,-50,-40,-33,0,33,40,50,60,70]}};
const ovCol=(o,l)=>o.c?o.c(l):o.col[l];
const olPath=rs=>rs.map(r=>"M"+r.map(p=>p[0].toFixed(1)+","+p[1].toFixed(1)).join("L")+"Z").join("");
function outlooksPage(){
  const Q=Object.fromEntries(OTABS_ALL.map(([k,n,o])=>[k,{n,...o}])),T3=Q.temps.imgs;
  Q.temps={...Q.temps,n:"Warm or cold",lede:"The Climate Prediction Center's odds of a warmer or colder stretch than normal.",imgs:T3.filter(i=>/^Temp/.test(i[1])),tip:"These are odds, not temperatures. 60% warmer than normal still leaves a 40% chance that it isn't."};
  Q.precip={...Q.temps,n:"Wet or dry",lede:"The Climate Prediction Center's odds of a wetter or drier stretch than normal.",imgs:T3.filter(i=>/^Prec/.test(i[1])),tip:"These are odds, not rain amounts. They cover the whole stretch of days, so a wet outlook can still include dry days."};
  Q.town={n:"All outlooks for your town"};
  // the flood pictures come after the rain totals in the list above
  Q.rain.imgs=[...Q.rain.imgs.slice(4),...Q.rain.imgs.slice(0,4)];
  const MAIN=["severe","rain","winter","fire","temps","precip"],ALSO=["fronts","drought","long","town"];
  let tab=location.hash.slice(1)||"severe";if(tab==="tropics"){location.replace("tropical.html");return}if(!Q[tab]||tab==="tropics")tab="severe";
  let day=0,haz="",pic=0,spot=null,town=null,OL=null,GEO=null,ready=false;
  const bust="?t="+Math.floor(Date.now()/9e5),tabs=h("div",{class:"ov-tabs",role:"tablist","aria-label":"Outlooks"}),also=h("div",{class:"ov-also"}),box=h("div",{class:"ov-box"});
  app.replaceChildren(h("div",{class:"ov-title"},[h("h1",{text:"NWS Outlooks"}),h("p",{text:"What the National Weather Service's national centers expect, in plain English."})]),tabs,also,box);
  const go=k=>{tab=k;day=0;haz="";pic=0;history.replaceState(null,"","#"+k);draw()};
  addEventListener("hashchange",()=>{const k=location.hash.slice(1);if(Q[k]&&k!=="tropics"&&k!==tab)go(k)});

  // ---- shapes on our map
  const PX={};                                                  // each day's shapes on the map: [{l: level, r: rings in map pixels, b: bounds}], mildest first
  const proj=(lo,la)=>{const r=Math.PI/180,s0=Math.sin(29.5*r),n=(s0+Math.sin(45.5*r))/2,R=Math.sqrt(1+s0*(2*n-s0)-2*n*Math.sin(la*r))/n,t=n*(lo+96)*r,[k,tx,ty]=GEO.p;return[tx+k*R*Math.sin(t),ty+k*R*Math.cos(t)]};
  const inUS=(lo,la)=>lo>-130&&lo<-60&&la>22&&la<52,o=()=>OV[tab];
  const px=k=>PX[k]||(PX[k]=(OL[k]||[]).map(f=>{const r=f.r.filter(r=>r.every(p=>inUS(p[0],p[1]))).map(r=>r.map(p=>proj(p[0],p[1]))),X=r.flatMap(q=>q.map(p=>p[0])),Y=r.flatMap(q=>q.map(p=>p[1]));
    return{l:/^h_/.test(k)?Math.round(parseFloat(f.k)*100)||0:Object.values(OV).find(q=>q.k.includes(k)).lv(f),r,b:[Math.min(...X),Math.min(...Y),Math.max(...X),Math.max(...Y)]}}).filter(f=>f.r.length).sort((a,b)=>Math.abs(a.l)-Math.abs(b.l)));
  const best=L=>L.reduce((m,f)=>m===null||Math.abs(f.l)>Math.abs(m.l)?f:m,null),have=k=>!!(GEO&&OL&&OL[k]),top=k=>have(k)?px(k).reduce((m,f)=>Math.max(m,f.l),-1):null;
  let CELLS=null;const cells=()=>{if(CELLS)return CELLS;CELLS=[];const S=GEO.cell;GEO.cells.forEach((row,j)=>{let x=0;row.split(" ").forEach(t=>{const[a,n]=t.split(".");for(let i=0;i<+n;i++,x++)if(a!=="")CELLS.push([x*S+S/2,j*S+S/2,parseInt(a,36)])})});return CELLS};
  // for every map square in the lower 48: the level it is in (or null)
  const LV={},levels=k=>LV[k]||(LV[k]=cells().map(([x,y])=>{const f=best(px(k).filter(f=>x>=f.b[0]&&x<=f.b[2]&&y>=f.b[1]&&y<=f.b[3]&&olInside([x,y],f.r)));return f?f.l:null}));
  const statesAt=(k,ok)=>{const n={};levels(k).forEach((l,i)=>{if(l!==null&&ok(l)){const s=GEO.names[cells()[i][2]];n[s]=(n[s]||0)+1}});return Object.entries(n).sort((a,b)=>b[1]-a[1]).map(e=>e[0])};
  const list=(L,max=5)=>{const A=L.length>max?[...L.slice(0,max),`${L.length-max} more state${L.length-max>1?"s":""}`]:L;return A.length<2?A.join(""):A.slice(0,-1).join(", ")+" and "+A.at(-1)};
  const parts=(L,max)=>L.length?`parts of ${list(L,max)}`:"a small area";

  // ---- words
  const tx=k=>(OL&&OL.tx&&OL.tx[k])||null,clock=d=>d.toLocaleTimeString([],{hour:"numeric",minute:"2-digit"}).replace(":00",""),wday=d=>d.toLocaleDateString("en-US",{weekday:"long"});
  const dayEnd=i=>{const e=tx(o().k[0])?.end;return e?new Date(Date.parse(e)+i*864e5):null};
  function dayName(i){if(o().cpc){const f=(OL&&OL[o().k[i]]||[])[0],d=(t,m)=>new Date(t).toLocaleDateString("en-US",{timeZone:"UTC",...(m?{month:"long"}:{}),day:"numeric"});
      if(!f||!f.s||!f.e)return i?"8 to 14 days":"6 to 10 days";return`${d(f.s,1)} to ${d(f.e,new Date(f.s).getUTCMonth()!==new Date(f.e).getUTCMonth())}`}
    const e=dayEnd(i);if(!e)return["Today","Tomorrow","Day 3","Day 4","Day 5"][i];const st=new Date(+e-864e5),now=new Date();
    return i===0&&e>now?(st.toDateString()===now.toDateString()||st>now?"Today":"Tonight"):wday(st)}
  const when=i=>{const n=dayName(i);return/^To|^Day/.test(n)?n.toLowerCase().replace("day ","on day "):n};
  const pc=(k,ok)=>{const L=levels(k);return L.filter(l=>l!==null&&ok(l)).length/L.length};
  function cpcSay(k){const[u,d]=o2(k).cpc,w=pc(k,l=>l>0),c=pc(k,l=>l<0),C=x=>x[0].toUpperCase()+x.slice(1);
    const big=(x,p)=>p>=.99?`${C(x)} than normal is favored across the lower 48`:`${C(x)} than normal is favored for most of the country`;
    return w>=.5?big(u,w):c>=.5?big(d,c):w>=.2&&c>=.2?`Some of the country leans ${u}, some leans ${d}`:w>=.2?`Part of the country leans ${u} than normal`:c>=.2?`Part of the country leans ${d} than normal`:"Most of the country has no strong lean"}
  const o2=k=>Object.values(OV).find(q=>q.k.includes(k));
  function cpcSub(k){const[u,d]=o2(k).cpc,out=[];for(const[w,sg]of[[u,1],[d,-1]]){const m=levels(k).reduce((a,l)=>l===null?a:Math.max(a,l*sg),0);if(m>=40)out.push(`Best odds of ${w}, ${m}% or more: ${parts(statesAt(k,l=>l*sg===m),4)}.`)}return out.join(" ")||"The odds are close to even everywhere."}
  function tileText(k){const q=OV[k];if(k==="winter")return["Chances of snow and ice"];if(!ready)return["Loading…"];if(!q||!GEO||!have(q.k[0]))return["See the official maps"];
    if(q.cpc){const s=cpcSay(q.k[0]).toLowerCase(),[u,d]=q.cpc,C=x=>x[0].toUpperCase()+x.slice(1);return[/^some/.test(s)?`${C(u)} and ${d} areas`:/^most/.test(s)?"No strong lean":`${/^part/.test(s)?"Partly":"Mostly"} ${s.includes(u)?u:d}`]}
    const e=tx(q.k[0])?.end;if(e&&Date.parse(e)<Date.now())return["Waiting for the new outlook"];
    const l=top(q.k[0]);return l<1?[l===0?q.low:"No risk today",0]:[`Level ${l} of ${q.of}, ${q.nm[l]}`,l]}

  // ---- the map
  const SV=(k,big,label)=>{const q=o(),hz=/^h_/.test(k),t=h("div",{class:big?"ov-svg":"ov-th"});      // every piece is our own file or a number, never outside text
    t.innerHTML=`<svg viewBox="0 0 ${GEO.w} ${GEO.h}" ${big?'role="img"':'aria-hidden="true"'}>${big?`<path class="ov-land" d="${GEO.land}"/>`:""}<path class="ov-us" d="${GEO.us}"/><g clip-path="url(#ov-clip)">${px(k).filter(f=>hz||q.cpc||f.l>=0).map(f=>`<path class="ov-a" fill="${hz?hzCol(k,f.l):ovCol(q,f.l)}" d="${olPath(f.r)}"/>`).join("")}</g><path class="ov-st" d="${GEO.st}"/></svg>`;
    if(label)t.firstChild.setAttribute("aria-label",label);return t};
  const hzCol=(k,p)=>k==="h_torn"?(p>=30?"#ff80ff":p>=15?"#ff8080":p>=10?"#ffe066":p>=5?"#c5a392":"#79ba7a"):(p>=60?"#aa80ff":p>=45?"#ff80ff":p>=30?"#ff8080":p>=15?"#ffe066":"#dcb29d");
  const clip=()=>{if(document.getElementById("ov-clip"))return;const d=h("div",{class:"ov-defs","aria-hidden":"true"});d.innerHTML=`<svg width="0" height="0"><clipPath id="ov-clip"><path d="${GEO.us}"/></clipPath></svg>`;document.body.append(d)};
  const img=(u,cap,cls)=>h("figure",{class:cls},[h("a",{href:u,target:"_blank",rel:"noopener"},[h("img",{src:u+bust,alt:cap,loading:"lazy",onerror(){this.closest("figure").classList.add("ol-miss")}})]),...(cls==="ol-fig"?[h("figcaption",{text:cap})]:[])]);
  const pin=()=>{const m=box.querySelector(".ov-in");if(!m||!GEO)return;m.querySelector(".ov-pin")?.remove();const p=spot||(town&&inUS(town.lon,town.lat)&&!/^(AK|HI)$/.test(town.st)?proj(town.lon,town.lat):null);if(!p)return;
    const e=h("i",{class:"ov-pin",style:`left:${p[0]/GEO.w*100}%;top:${p[1]/GEO.h*100}%`});e.innerHTML='<svg viewBox="0 0 24 31" aria-hidden="true"><path d="M12 1a11 11 0 0 0-11 11c0 8 11 18 11 18s11-10 11-18A11 11 0 0 0 12 1Z" fill="#dc3325" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="#fff"/></svg>';m.append(e)};

  // ---- your town, or the spot tapped on the map
  const TC=h("div",{class:"ov-card ov-town"}),th=h("h3",{text:"Your town"}),tn=h("div",{class:"ov-tn"}),ans=h("div",{class:"ov-ans","aria-live":"polite"}),pickBox=h("div",{class:"ov-pick"});TC.append(th,tn,pickBox,ans);
  let pickOpen=false;
  (async()=>{const X=olTowns();if(!X)return;const set=async id=>{let a=withPlace(X.all.find(x=>x.id===id));if(!a)return;if(a.lat==null)try{const q=(await X.loadState(a.st))[id];a={...a,lat:q.lat,lon:q.lon}}catch(e){return}town={id,n:a.place?a.n:`${a.n}, ${a.st}`,st:a.place?a.place.st||a.st:a.st,lat:a.lat,lon:a.lon};spot=null;pickOpen=false;answer();pin()};
    pickBox.append(townPicker(X.all,savedAp(),id=>{try{localStorage.setItem("meteoAirport",id)}catch(e){}set(id)},X.loadState,true).el);const a=savedAp();if(X.all.some(x=>x.id===a))await set(a);answer()})();
  function answer(){const q=o(),who=spot?"Spot you tapped":town?town.n:"";
    tn.replaceChildren(...(who?[h("b",{text:who}),h("button",{class:"ov-b",text:spot&&town?"Back to my town":pickOpen?"Close":town?"Change town":"Pick my town",onclick(){if(spot&&town){spot=null;answer();pin()}else{pickOpen=!pickOpen;answer()}}})]:[]));
    pickBox.hidden=!!(who&&!pickOpen);ans.replaceChildren();
    if(tab==="winter"&&(town&&!spot)){const me=town,ul=h("ul",{class:"ov-rows"},[h("li",{text:"Checking…"})]);ans.append(ul);winterRows(me.lat,me.lon).then(W=>{if(town===me)ul.replaceChildren(...W.map((v,i)=>h("li",{},[h("i",{style:"background:"+v.c}),h("span",{text:["Today","Tomorrow",wday(new Date(Date.now()+2*864e5))][i]}),h("b",{text:v.t})])))}).catch(()=>ul.replaceChildren(h("li",{text:"The local forecast isn't available right now."})));return}
    if(!q||!who||!ready)return;const k=haz||q.k[day];let c="#9fb0c0",t;
    if(!OL[k])t="Not available right now";
    else{const L=spot?px(k):OL[k].map(f=>({l:haz?Math.round(parseFloat(f.k)*100)||0:q.lv(f),r:f.r})),p=spot||[town.lon,town.lat];let f=best(L.filter(f=>olInside(p,f.r)));if(!f&&q.cpc)f=spot?olNear(p,L,1,3.2):olNear(p,L);
      if(haz){const n=q.haz.find(z=>z[0]===haz)[1].toLowerCase();t=f?`${f.l}% ${n} chance`:`No ${n} risk area here`;if(f)c=hzCol(k,f.l)}
      else if(q.cpc){if(f&&f.l){t=`Leaning ${q.cpc[f.l>0?0:1]} (${Math.abs(f.l)}% chance)`;c=q.c(f.l)}else t=f?"Near normal":"Outside this outlook's map"}
      else if(f&&f.l>=0){t=f.l?`Level ${f.l} of ${q.of}: ${q.nm[f.l]}`:q.nm[0]+" possible";t=t.replace("Dry thunderstorms possible","Dry lightning possible");c=q.col[f.l]}else t=q.none}
    ans.append(h("div",{class:"ov-a1"},[h("i",{style:"background:"+c}),h("div",{},[h("b",{text:t}),h("span",{text:dayName(day)})])]),...(box.querySelector(".ov-svg")?[h("p",{class:"ov-hint",text:"Or tap anywhere on the map to check that spot."})]:[]))}

  const card=(t,kids,cls="")=>h("section",{class:"ov-card "+cls},[h("h3",{text:t}),...kids]);
  const src=()=>{const q=Q[tab];return h("a",{href:q.src[1],target:"_blank",rel:"noopener",text:"See the official maps"})};
  const more=L=>L.length?h("section",{class:"ov-more"},[h("h2",{text:"More official maps"}),h("div",{class:"ol-grid"},L.map(([u,c])=>img(u,c,"ol-fig")))]):null;
  const thumbs=(n,sel,mk,name,sub,pick)=>h("div",{class:"ov-days ov-n"+Math.min(n,6)},Array.from({length:n},(_,i)=>h("button",{"aria-pressed":String(i===sel),"data-i":i,onclick(){pick(i);draw();box.querySelector(`.ov-days [data-i="${i}"]`)?.focus({preventScroll:true})}},[mk(i),h("div",{},[h("b",{text:name(i)}),...(sub(i)?[h("span",{text:sub(i)})]:[])])])));
  // the agencies' own pictures in the same layout
  function picPage(q){const L=q.imgs,main=h("section",{class:"ov-card ov-main"},[h("div",{class:"ov-head"},[h("h2",{text:L[pic][1]}),h("p",{text:q.lede})]),img(L[pic][0],L[pic][1],"ov-pic"),
      ...(L.length>1?[thumbs(L.length,pic,i=>h("div",{class:"ov-th"},[h("img",{src:L[i][0]+bust,alt:"",loading:"lazy",onerror(){this.remove()}})]),i=>L[i][1],()=>"",i=>pic=i)]:[])]);
    const key=q.key?card(q.keyTitle||"What the colors mean",[h("ul",{class:"ov-lad"},q.key.map(([c,n,t])=>h("li",{},[h("i",{style:"background:"+c}),h("div",{},[h("b",{text:n}),h("span",{text:t})])])))]):null;
    return[main,h("aside",{class:"ov-side"},[...(tab==="winter"?[TC]:[]),...(key?[key]:[]),card("Good to know",[h("p",{text:q.tip}),h("p",{class:"ov-src"},[q.src[0]+". ",src()])])])]}
  function mapPage(q){const v=o(),K=v.k.filter((k,i)=>i<(v.cpc?2:3)||have(k));if(day>=K.length)day=0;const k=K[day],t=top(k),x=tx(k),L=GEO&&have(k);
    let title,sub="";const e=v.cpc?null:dayEnd(day),now=new Date();
    if(!L){title=q.imgs[Math.min(day,q.imgs.length-1)][1];sub="Our own map isn't available right now, so this is the official one."}
    else if(v.cpc){title=cpcSay(k);sub=cpcSub(k)}
    else{title=(v.say[t+1]||v.say[0]).replace("WHEN",when(day));const m=t>0?statesAt(k,l=>l===t):t===0?statesAt(k,l=>l===0):[];
      if(t>0)sub=`${v.of>3||t>1?"Highest risk":"At risk"}: ${parts(m)}. `;else if(t===0)sub=`${tab==="fire"?"Dry lightning":"Ordinary thunderstorms"} possible in ${parts(m)}. `;
      if(e)sub+=e<now?`This outlook ended ${clock(e)} ${wday(e)}. The next one isn't in yet.`:day===0?`Good through ${clock(e)} ${wday(e)}.`:`${clock(new Date(+e-864e5))} ${wday(new Date(+e-864e5))} to ${clock(e)} ${wday(e)}.`}
    let mp;if(L){const hk=haz&&have(haz)?haz:k,ht=haz&&have(haz)?Math.max(0,...px(haz).map(f=>f.l)):0;const inn=h("div",{class:"ov-in",onclick(ev){const r=this.querySelector("svg").getBoundingClientRect(),a=(ev.clientX-r.left)/r.width*GEO.w,b=(ev.clientY-r.top)/r.height*GEO.h;if(a<0||b<0||a>GEO.w||b>GEO.h)return;spot=[a,b];answer();pin()}},[SV(hk,true,title)]);mp=h("div",{class:"ov-map"},[inn]);
      const F=px(hk).filter(f=>haz?f.l===ht:!v.cpc&&t>0&&f.l===t),R=F.flatMap(f=>f.r).filter(r=>r.some(p=>p[0]>0&&p[0]<GEO.w)).map(r=>{const X=r.map(p=>p[0]),Y=r.map(p=>p[1]);return[Math.min(...X),Math.max(...X),Math.min(...Y),Math.max(...Y)]}).sort((a,b)=>(b[1]-b[0])*(b[3]-b[2])-(a[1]-a[0])*(a[3]-a[2]))[0];
      if(R)inn.append(h("span",{class:"ov-tag",style:`left:${Math.min(90,Math.max(10,(R[0]+R[1])/2/GEO.w*100))}%;top:${Math.min(94,Math.max(6,(R[3]-R[2]<90?(R[2]>60?R[2]-24:R[3]+24):(R[2]+R[3])/2)/GEO.h*100))}%`,text:haz?`${ht}% ${v.haz.find(z=>z[0]===haz)[1].toLowerCase()}`:v.nm[t]}));
      else if(!v.cpc&&(haz||t<1))inn.append(h("span",{class:"ov-none",text:haz?"No risk area":v.empty}));
      if(v.haz&&day===0&&v.haz.some(z=>have(z[0])))mp.append(h("div",{class:"ov-haz"},[["",t>0?"All":"Overall"],...v.haz.filter(z=>have(z[0]))].map(([z,n])=>{const m=z?Math.max(0,...px(z).map(f=>f.l)):0;return h("button",{class:"ov-b","aria-pressed":String(haz===z),"data-z":z,text:z?`${n} ${m?m+"%":"none"}`:n,onclick(){haz=z;draw();box.querySelector(`[data-z="${z}"]`)?.focus({preventScroll:true})}})})))}
    else mp=img(...q.imgs[Math.min(day,q.imgs.length-1)],"ov-pic");
    const tt=i=>{const a=top(K[i]);return v.cpc?"":a===null?"Not available":a<0?"No risk":a===0?v.low:`Level ${a} of ${v.of}`};
    const days=GEO&&OL?thumbs(K.length,day,i=>have(K[i])?SV(K[i]):h("div",{class:"ov-th"}),dayName,tt,i=>{day=i;haz=""}):null;
    let ahead=null;if(L&&!v.cpc&&day===0){const A=K.map(top),m=Math.max(...A.slice(1).map(a=>a??-1)),i=A.indexOf(m,1);if(m>Math.max(1,t))ahead=h("button",{class:"ov-ahead",onclick(){day=i;haz="";draw();box.scrollIntoView({block:"start"})}},[h("b",{text:`Bigger risk ahead: Level ${m} of ${v.of} ${when(i)}`}),h("span",{text:(s=>s[0].toUpperCase()+s.slice(1))(parts(statesAt(K[i],l=>l===m)))+"."})])}
    const key=v.cpc?card("What the colors mean",[h("div",{class:"ov-ramp"},v.ramp.map(r=>h("i",{style:"background:"+v.c(r)}))),h("div",{class:"ov-rl"},[h("span",{text:v.cpc[1][0].toUpperCase()+v.cpc[1].slice(1)+" favored"}),h("span",{text:"Near normal"}),h("span",{text:v.cpc[0][0].toUpperCase()+v.cpc[0].slice(1)+" favored"})]),h("p",{text:"Darker means forecasters are more confident."})])
      :card("Risk levels",[h("ul",{class:"ov-lad"},v.nm.map((n,i)=>n?h("li",{class:L&&i===t&&t>0?"ov-now":""},[h("i",{style:"background:"+v.col[i]}),h("div",{},[...(L&&i===t&&t>0?[h("em",{text:"Highest "+when(day)})]:[]),h("b",{text:i?`${i} ${n}`:n}),h("span",{text:v.about[i]})])]):null).filter(Boolean).reverse())]);
    const at=x&&x.at?new Date(x.at):null,chk=OL&&OL.at?new Date(OL.at):null,credit=h("p",{class:"ov-src"},[`${q.src[0]}. `,...(at?[`Issued ${clock(at)} ${wday(at)}. `]:chk?[`Checked ${clock(chk)}. `]:[]),src()]);
    return[h("section",{class:"ov-card ov-main"},[h("div",{class:"ov-head"},[h("h2",{text:title}),h("p",{text:sub})]),mp,...(days?[days]:[]),...(ahead?[ahead]:[])]),
      h("aside",{class:"ov-side"},[TC,key,...(x&&x.q?[card("In the forecasters' words",[h("blockquote",{text:`“${x.q}”`}),credit])]:[]),card("Good to know",[h("p",{text:q.tip}),...(x&&x.q?[]:[credit])])])]}
  function longPage(){const wk=`${CPC}WK34/gifs/WK34temp.gif`;return[h("p",{class:"nl-ollede",text:Q.long.lede}),h("div",{class:"nl-ollong"},[["🌀","MJO","mjo.html","The tropical pulse: what it suggests for the next 2 to 6 weeks."],["🧭","Stratospheric warming","mjo.html#Stratosphere","Is the polar vortex about to break down? Maps, a 3D view and the chance of it from three ensembles."],["🔗","Teleconnections","mjo.html#Teleconnections","The AO, NAO and PNA: the big patterns that tilt the next few weeks warm or cold, wet or dry."],["🌊","ENSO: El Niño & La Niña","enso.html","Where the Pacific is headed and what that usually means for the season ahead."]].map(([ic,t,u,d])=>h("a",{href:u},[h("span",{class:"nl-lti",text:ic}),h("div",{},[h("b",{text:t+" ›"}),h("span",{text:d})])]))),h("div",{class:"nl-ol34"},[img(wk,"Furthest official outlook: weeks 3 and 4","ol-fig"),
      h("div",{class:"ol-tip nl-oltip"},[h("h3",{text:"Good to know"}),h("p",{text:"Past about two weeks, nobody can forecast a single storm. These patterns tilt the odds for a whole stretch of weeks, warm or cold, wet or dry."})])])]}
  function draw(){
    const was=document.activeElement?.dataset?.k;
    tabs.replaceChildren(...MAIN.map(k=>{const[t,l]=tileText(k),q=OV[k];return h("button",{role:"tab","data-k":k,"aria-selected":String(k===tab),onclick(){go(k)}},[h("b",{text:Q[k].n}),h("span",{text:t}),...(l!=null?[h("div",{class:"ov-pips","aria-hidden":"true"},Array.from({length:q.of},(_,i)=>h("i",i<l?{class:"on",style:`--c:${q.col[l]}`}:{})))]:[])])}));
    also.replaceChildren(h("span",{text:"Also:"}),...ALSO.map(k=>h("button",{class:"ov-b","data-k":k,"aria-pressed":String(k===tab),text:Q[k].n,onclick(){go(k)}})));
    if(was)app.querySelector(`[data-k="${was}"]`)?.focus({preventScroll:true});
    if(tab==="town"||tab==="long"){box.className="nl-olbox";if(tab==="town")olTown(box,k=>{go(k);scrollTo({top:0,behavior:"smooth"})});else box.replaceChildren(...longPage());return}
    box.className="ov-box";const q=Q[tab],v=OV[tab];
    if(v&&!ready){box.replaceChildren(h("p",{class:"note",text:"Loading the outlooks…"}));return}
    const rest=v?more(q.imgs.slice(v.drawn||(v.cpc?2:3))):null;
    box.replaceChildren(h("div",{class:"ov-two"},v?mapPage(q):picPage(q)),...(rest?[rest]:[]));answer();if(v&&GEO)pin()}
  draw();
  Promise.all([fetch("data/ol.json"+bust),fetch("mapgeo/us48.json?v=1")].map(p=>p.then(r=>{if(!r.ok)throw 0;return r.json()}).catch(()=>null))).then(([a,b])=>{OL=a||{};GEO=b;ready=true;if(GEO)clip();draw()});
}
// New look: every outlook for one town, in plain words. Shapes come from data/ol.json (built from SPC, WPC and CPC every 15 minutes).
function olInside(pt,rings){let c=false;const[x,y]=pt;for(const r of rings)for(let i=0,j=r.length-1;i<r.length;j=i++){const[xi,yi]=r[i],[xj,yj]=r[j];if((yi>y)!==(yj>y)&&x<(xj-xi)*(y-yi)/(yj-yi)+xi)c=!c}return c}
// The Climate Prediction Center's shapes cover the whole country, but they are smoothed, so a town on the coast or on a seam can sit just outside all of them (Boston did).
// Such a town takes the nearest shape within about 10 miles.
function olNear([x,y],L,kx=Math.cos(y*Math.PI/180),bd=.15){let best=null;for(const f of L)for(const r of f.r)for(let i=1;i<r.length;i++){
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
// every town with model data, and how to load a state's towns
function olTowns(){const D=((typeof M!=="undefined"&&M.models)||[]).filter(m=>m.meteo&&m.meteo.length)[0];
  return D?{all:D.meteo.flatMap(s=>s.airports.map(a=>({...a,st:s.st,sn:s.name}))),loadState:st=>fetch(`${D.mbase||"data/meteo/"+D.id}/${st}.json?t=${encodeURIComponent(D.v||"")}`).then(r=>r.json()).then(X=>X.airports)}:null}
async function olTown(box,goTab){
  const X=olTowns();if(!X){box.replaceChildren(h("p",{class:"note",text:"Town data isn't loaded yet. Try again in a minute."}));return}
  const all=X.all,loadState=X.loadState;
  let ap=savedAp();if(!all.some(a=>a.id===ap))ap="";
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
      card("Wet or dry ahead","precip","💧",[row("6–10 days",cpc("c610p","wetter","drier")),row("8–14 days",cpc("c814p","wetter","drier"))],null));
    winterRows(lat,lon,a).then(W=>wBox.querySelector("ul").replaceChildren(...W.map((v,i)=>row(days[i],v)))).catch(()=>wBox.querySelector("ul").replaceChildren(...days.map(d=>row(d,{t:"Not available right now",c:"#8aa0b3"}))));
    foot.replaceChildren("From the local National Weather Service office, the Storm Prediction Center, Weather Prediction Center and Climate Prediction Center. Checked ",new Date(Date.parse(OL.at)||Date.now()).toLocaleTimeString([],{hour:"numeric",minute:"2-digit"}),". Tap a card for the full map.")}
  run()}
window.outlooksPage=outlooksPage;
