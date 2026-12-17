/* Outlooks: the official NOAA outlooks for severe storms, heavy rain, winter weather and the tropics, each with a
   plain-English guide, plus the long-range pages (MJO, teleconnections). Images load straight from NOAA. */
const SPC="https://www.spc.noaa.gov/products/outlook/",WPC="https://www.wpc.ncep.noaa.gov/",NHC="https://www.nhc.noaa.gov/";
const OTABS_ALL=[
  ["severe","Severe storms",{
    lede:"The Storm Prediction Center's outlook for thunderstorms that could bring tornadoes, damaging wind or large hail.",
    imgs:[1,2,3].map(d=>[`${SPC}day${d}otlk.png`,d===1?"Today (Day 1)":d===2?"Tomorrow (Day 2)":"Day 3"]),
    key:[["#c1e9c1","Thunderstorms","General storms, not expected to be severe."],["#66a366","1 · Marginal","Isolated severe storms possible."],["#ffe066","2 · Slight","Scattered severe storms possible."],
      ["#ffa366","3 · Enhanced","Numerous severe storms possible."],["#e06666","4 · Moderate","Widespread severe storms likely."],["#ee99ee","5 · High","A major severe weather outbreak is expected."]],
    tip:"Even a Marginal or Slight risk can bring a tornado. On those days, know where you'd take shelter and keep a way to get warnings.",
    src:["Storm Prediction Center","https://www.spc.noaa.gov/products/outlook/"]}],
  ["rain","Heavy rain",{
    lede:"How much rain the Weather Prediction Center expects, and where flash flooding is a risk.",
    imgs:[[`${WPC}qpf/fill_94qwbg.gif`,"Rain today (Day 1)"],[`${WPC}qpf/fill_98qwbg.gif`,"Rain tomorrow (Day 2)"],[`${WPC}qpf/fill_99qwbg.gif`,"Rain Day 3"],[`${WPC}qpf/p168i.gif`,"Total rain, next 7 days"],
      [`${WPC}qpf/94ewbg.gif`,"Flash flood risk today"],[`${WPC}qpf/98ewbg.gif`,"Flash flood risk tomorrow"],[`${WPC}qpf/99ewbg.gif`,"Flash flood risk Day 3"]],
    key:[["#7fff00","Marginal (5%+)","Isolated flash flooding possible."],["#ffa500","Slight (15%+)","Scattered flash flooding possible."],["#ff0000","Moderate (40%+)","Numerous flash floods likely."],["#ff00ff","High (70%+)","Widespread, severe flash flooding expected."]],
    keyTitle:"Flash flood risk levels",
    tip:"The flood maps show the chance that rain overwhelms the ground and streams within 25 miles of a point. Never drive through water on a road.",
    src:["Weather Prediction Center","https://www.wpc.ncep.noaa.gov/"]}],
  ["winter","Winter",{
    lede:"The Weather Prediction Center's chance of 4 inches or more of snow, day by day.",
    imgs:[1,2,3].map(d=>[`${WPC}wwd/day${d}_psnow_gt_04_conus.gif`,`Chance of 4"+ of snow, Day ${d}`]),
    tip:"These are chances, not amounts: 70% means 4 inches or more is likely; 10% means it's possible but unlikely. For amounts, compare the snow maps on the Models page.",
    src:["Weather Prediction Center winter weather desk","https://www.wpc.ncep.noaa.gov/wwd/winter_wx.shtml"]}],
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
  let tab=(location.hash.slice(1))||"severe";if(tab==="tropics"){location.replace("tropical.html");return}if(!OTABS.some(t=>t[0]===tab))tab="severe";
  const bust="?t="+Math.floor(Date.now()/9e5),box=h("div"),tabs=h("div",{class:"tabs otabs",role:"tablist"});
  app.replaceChildren(h("h1",{text:"Outlooks"}),h("p",{class:"lede",text:"The official forecasts from NOAA's national centers, explained. These are made by forecasters, not straight from a computer model."}),tabs,box);
  function draw(){tabs.replaceChildren(...OTABS.map(([k,n])=>h("button",{text:n,role:"tab","aria-selected":String(k===tab),"aria-current":k===tab?"true":false,onclick(){tab=k;history.replaceState(null,"","#"+k);draw()}})));
    const [,name,o]=OTABS.find(t=>t[0]===tab);
    if(tab==="long"){box.replaceChildren(h("p",{class:"lede",text:o.lede}),h("div",{class:"tool-list ol-long"},[
      h("a",{href:"mjo.html"},[h("b",{text:"MJO & Stratosphere"}),h("span",{text:"The tropical pulse and the polar vortex: what they suggest for the next 2 to 6 weeks."})]),
      h("a",{href:"mjo.html#Teleconnections"},[h("b",{text:"Teleconnections"}),h("span",{text:"The AO, NAO and PNA: the big patterns that tilt the next few weeks warm or cold, wet or dry."})]),
      h("a",{href:"enso.html"},[h("b",{text:"ENSO: El Niño & La Niña"}),h("span",{text:"Where the Pacific is headed and what that usually means for the season ahead."})])]));return}
    const grid=h("div",{class:"ol-grid"},o.imgs.map(([u,cap])=>h("figure",{class:"ol-fig"},[h("a",{href:u,target:"_blank",rel:"noopener"},[h("img",{src:u+bust,alt:cap,loading:"lazy",onerror(){this.closest("figure").classList.add("ol-miss")}})]),h("figcaption",{text:cap})])));
    const key=o.key?h("div",{class:"ol-key"},[h("h3",{text:o.keyTitle||"What the colors mean"}),h("ul",{},o.key.map(([c,n,t])=>h("li",{},[h("i",{style:"background:"+c}),h("b",{text:n}),h("span",{text:" "+t})])))]):null;
    const storms=tab==="tropics"?h("div",{class:"ol-storms"}):null;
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
window.outlooksPage=outlooksPage;
