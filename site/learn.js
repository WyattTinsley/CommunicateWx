// The one snowfall scale (inches), the same numbers and colours as SNOW_LV and SNOW_C in scripts/models.py: each colour starts at its number.
window.SNOW_SCALE={lv:[.1,.5,1,1.5,2,2.5,3,3.5,4,4.5,5,5.5,6,6.5,7,7.5,8,8.5,9,9.5,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48],
  c:["#d9dee4","#b3bcc6","#8a95a1","#66717e","#a6e6f2","#82d7ed","#5fc8e8","#47b3e4","#2f9fe0","#2888d6","#2272cc","#1c55ac","#2b2a86","#3b2a92","#4a2a9e","#5f2da9","#7430b4","#8a30b6","#a030b8","#bd2fb0","#d8309f","#e345a3","#ee5aa8","#f271b0","#f588b8","#f798bf","#f9a8c5","#fbb8cc","#fbc8d2","#fbd8d8","#f4ecc8","#dcf3dc","#c4f1d4","#abeecc","#93ecc4","#7ce2ba","#66d9b0","#4fcfa6","#44c4a2","#3ab99e","#2fae9a","#33a79d","#37a0a0","#3b9aa3","#3f93a6","#4a90ac","#558cb3","#5f89ba","#6a86c0","#7487c4","#7d88c8","#8788cc","#9089d0","#9a8ad4","#a58ed9","#b092dd","#bc96e2","#c79ae6","#7a2f8f"]};
/* The teaching layer: plain-English help for every map and chart, a hover glossary, Simple/Expert mode,
   forecaster's notes, and the Learn page (guides plus the "rain, snow or ice?" explainers). */

// ---------------------------------------------------------------- Simple / Expert mode
const CWX_MODE=(()=>{try{return localStorage.getItem("cwxMode")||"simple"}catch(e){return"simple"}})();
const isSimple=()=>CWX_MODE==="simple";
function setMode(m){try{localStorage.setItem("cwxMode",m)}catch(e){}location.reload()}
document.documentElement.dataset.mode=CWX_MODE;

// Maps shown in Simple view, in this order, with friendly names
const SIMPLE_MAPS=[["refc","Simulated Radar Reflectivity"],["ptype","Precipitation Type"],["t2m","2 m Temperature"],["t2m_anom","2 m Temperature Anomaly"],["hiday","Daily Highs and Lows"],["t2m_a7","Warm or Cold, Next 5 to 10 Days"],["t2m_mon","Seasonal Temperature Outlook"],["snow_ai","Total Snowfall (AI-Trained)"],["snow_hi24","High-End Snowfall, 24 Hours"],["ps6_24","Chance of 6\"+ Snow in 24 Hours"],["snow_kuch","Total Snowfall (Kuchera)"],
  ["qpf_tot","Total Precipitation"],["qpf24","24 hr Precipitation"],["frzr_tot","Freezing Rain Accumulation"],["wind10","10 m Wind Speed"],["gust","10 m Wind Gust"],
  ["mslp","Mean Sea Level Pressure"],["cloud","Total Cloud Cover"],["simir","Simulated Satellite (Infrared)"],["smoke","Wildfire Smoke"],["z500","500 mb Height"]];
const SIMPLE_CHARTS=["glance","hilo","mmq","winter","sfc","temp","precip","qplume","splume","dhl","pl_t2m","mv_tmax","mv_tmin","mv_snowt","spread_qpf","spread_snow"];

// Expert product list: the model groups folded into sections (level, then type), with sub-headers where a section has several
const SECTIONS=[["Surface \u203a Precipitation","",["Surface · Precipitation"]],["Surface \u203a Temperature","",["Surface · Temperature"]],["Surface \u203a Winter","",["Surface · Winter"]],
  ["Surface \u203a Pressure & Wind","",["Surface · Pressure & Wind"]],["Surface \u203a Clouds & Moisture","",["Surface · Clouds","Surface · Clouds & Satellite","Surface · Moisture"]],
  ["Surface \u203a Air Quality","",["Surface · Air Quality"]],["Severe \u203a Instability & Shear","",["Surface · Convection"]],
  ["Upper Air","",["Upper Air · 850 mb","Upper Air · 700 mb","Upper Air · 500 mb","Upper Air · 250 mb"]],
  ["Ensemble \u203a Probabilities","",["Ensemble · Probabilities","Ensemble · Chances"]],["Ensemble \u203a Spread","",["Ensemble · Spread"]],["Ensemble \u203a Members","",["Ensemble · Members"]],
  ["Marine \u203a Waves","",["Marine · Waves"]],["Tropical \u203a Storm","",["Tropical · Storm"]]];
const SUBHEAD={"Surface · Clouds":"Clouds","Surface · Moisture":"Moisture","Upper Air · 850 mb":"850 mb","Upper Air · 700 mb":"700 mb","Upper Air · 500 mb":"500 mb","Upper Air · 250 mb":"250 mb"};
const sectionOf=g=>(SECTIONS.find(x=>x[2].includes(g))||[g.replace(" · "," \u203a "),"",[g]]);

// ---------------------------------------------------------------- glossary (hover or tap a dotted word)
const GLOSS={
  "QPF":"Quantitative Precipitation Forecast: how much rain, or snow melted down to water, the model expects, in inches.",
  "Kuchera":"A way to turn melted snow into snow depth that adjusts for temperature: colder air makes fluffier snow, so more inches from the same water.",
  "10:1":"Ten inches of snow for every inch of melted water. A rough rule of thumb; real ratios range from about 5:1 (wet) to 20:1 (powder).",
  "ensemble":"The same model run many times from slightly different starting points. Where the runs agree, confidence is high; where they spread out, it's low.",
  "ensemble mean":"The average of all the ensemble runs. Smoother and usually more reliable than any one run, but it can wash out extremes.",
  "members":"The individual runs that make up an ensemble.",
  "thickness":"How deep the layer of air is between the ground and about 18,000 ft. Cold air is dense, so lower thickness means colder air.",
  "540 line":"The 1000-500 mb thickness of 540 decameters, an old rule-of-thumb boundary between rain (south of it) and snow (north of it).",
  "MSLP":"Mean sea-level pressure. Lows (L) usually bring clouds and storms; highs (H) usually bring calmer, drier weather.",
  "anomaly":"How far a value is from normal for that place and time of year. Red is warmer (or higher) than normal, blue colder.",
  "dew point":"The temperature the air would have to cool to for dew or fog to form. Above 65°F feels muggy; below 40°F feels dry.",
  "CAPE":"Convective Available Potential Energy: fuel for thunderstorms. Over about 1,000 J/kg storms can get strong if something sets them off.",
  "precipitable water":"All the water vapor in the air above a spot, if it rained out at once. High values mean heavy rain is possible.",
  "jet stream":"The river of fast wind about 6 miles up that steers storms. Dips (troughs) bring cold and storms; bulges (ridges) bring warmth.",
  "500 mb":"A level about 18,000 ft up, halfway through the atmosphere's weight. Its pattern shows the big troughs and ridges that steer weather.",
  "850 mb":"A level about 5,000 ft up. Its temperature is a good guide to whether snow can reach the ground.",
  "freezing rain":"Rain that falls as liquid and freezes on contact with cold ground, trees and power lines, coating them in ice.",
  "sleet":"Raindrops that refreeze into ice pellets before reaching the ground. They bounce and pile up like sand.",
  "trough":"A dip in the jet stream. Air rises ahead of it, so troughs often bring clouds, storms and colder air behind them.",
  "ridge":"A northward bulge in the jet stream. It usually brings warm, dry, settled weather.",
  "init":"The time a model run started from fresh observations, in UTC (Z). 00Z is 7 PM Eastern Standard Time the evening before.",
  "forecast hour":"How many hours after the run started the map is for. F048 means two days after the init time.",
  "liquid-equivalent":"Measured as if everything were melted into water, so rain, snow and ice can be compared fairly.",
  "spread":"How far apart the ensemble members are. Small spread means the forecast is more certain.",
  "AI model":"A forecast model trained on decades of past weather instead of solving the physics directly. Very fast and often competitive with traditional models."};
const GLOSS_RX=new RegExp("\\b("+Object.keys(GLOSS).sort((a,b)=>b.length-a.length).map(k=>k.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")).join("|")+")\\b","i");
// Wrap the first mention of each glossary word inside el with a hover/tap definition
function glossify(el){
  const seen=new Set(),walk=document.createTreeWalker(el,NodeFilter.SHOW_TEXT,{acceptNode:n=>n.parentElement.closest(".gl,button,a,select,option,svg,input,h1")?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
  const nodes=[];while(walk.nextNode())nodes.push(walk.currentNode);
  nodes.forEach(n=>{let t=n.nodeValue,m;const out=[];
    while((m=t.match(GLOSS_RX))){const key=Object.keys(GLOSS).find(k=>k.toLowerCase()===m[1].toLowerCase());if(seen.has(key)){out.push(t.slice(0,m.index+m[1].length));t=t.slice(m.index+m[1].length);continue}
      seen.add(key);out.push(t.slice(0,m.index));const s=document.createElement("span");s.className="gl";s.tabIndex=0;s.textContent=m[1];s.dataset.tip=GLOSS[key];out.push(s);t=t.slice(m.index+m[1].length)}
    if(out.length){out.push(t);n.replaceWith(...out)}});
  return el}

// ---------------------------------------------------------------- "How to read this" for every map
const HELP={
  wave_h:{what:"Significant wave height: the average height of the tallest third of the waves, the number mariners and surfers go by. Wind barbs show the wind over the water.",read:"Under 3 ft is a calm day; 6 to 9 ft is rough for small boats; 12 ft and up is dangerous. Individual waves can be nearly twice this height. Land is left blank, and the Great Lakes are only roughly covered.",trap:"This is the open water. Waves right at the beach, in bays and near inlets depend on the shape of the bottom, which a global model can't see.",learn:"maps"},
  wave_p:{what:"Peak wave period: the seconds between the crests of the most energetic waves.",read:"Short periods (4 to 7 s) are choppy wind waves made nearby. Long periods (12 s and up) are swell from a distant storm: smoother offshore, but much more powerful at the beach, with stronger rip currents.",trap:"A long period with a small height can still mean dangerous surf and rip currents.",learn:"maps"},
  swell_h:{what:"The height of the main swell: waves that have left the storm that made them and travel across the ocean.",read:"Compare it with the wave height map. Where swell is most of the total, the sea is long, rolling waves; where it is a small part, the waves are local wind chop.",trap:"Swell from a hurricane far offshore can bring big surf to a beach under a clear sky.",learn:"maps"},
  tcwind:{what:"The hurricane model's wind 33 ft (10 m) above the water in knots, with sea level pressure lines. The map follows the storm.",read:"Yellow starts at tropical storm force (34 kt, 39 mph). Dark orange and red are hurricane force (64 kt, 74 mph and up); pink and purple are major hurricanes (Category 4 and 5). The tighter the pressure rings, the stronger the wind.",trap:"One model run is not the forecast. For any storm near land, use the National Hurricane Center's track and warnings.",learn:"maps"},
  pr_refc40:{what:"The share of the ensemble's 14 runs with heavy rain or a thunderstorm (radar echoes of 40 dBZ or more) near each spot at this hour.",read:"Above 50% means most runs put a heavy cell close by. Streaks of 10 to 30% show where storms are possible but the runs don't agree on the place.",trap:"\"Near\" means within about 25 miles. A high chance says storms around you, not necessarily on top of you.",learn:"ensembles"},
  pr_uh75:{what:"The share of the ensemble's runs with a strongly rotating storm (updraft helicity of 75 or more) near each spot in the past hour.",read:"Any color at all is worth attention: rotating storms are the ones that make tornadoes and big hail. 30% and up is a strong signal for supercells.",trap:"It shows where the runs build rotating storms, not where a tornado will be. Check the Storm Prediction Center's outlook.",learn:"ensembles"},
  pr_ltng:{what:"The share of the ensemble's runs with lightning near each spot in this hour.",read:"A quick way to see when and where thunderstorms are expected. Above 50% means most runs have thunder nearby.",trap:"Lightning can strike miles from the storm, even where this map shows a low chance.",learn:"ensembles"},
  pr_wind35:{what:"The share of the ensemble's runs with sustained wind of 35 mph or more at this hour.",read:"High chances over a wide area mean a windy day for everyone; narrow streaks follow fronts and storm lines.",trap:"This is steady wind, not gusts. Gusts run well above it.",learn:"ensembles"},
  pr_q6:{what:"The share of the ensemble's runs with at least half an inch of rain or melted snow in the 6 hours ending at this time.",read:"Half an inch in 6 hours is a soaking. High chances mean the runs agree on where the heavy band sets up.",trap:"Thunderstorms can drop far more than this in one spot while the next town stays dry.",learn:"ensembles"},
  pr_q24:{what:"The share of the ensemble's runs with at least 1 inch of rain or melted snow in the 24 hours ending at this time.",read:"A good first look at flooding rain: the higher and wider the chance, the more of the area gets an inch or more.",trap:"Only shown from hour 24 on, since it needs a full day of forecast.",learn:"ensembles"},
  pr_s6:{what:"The share of the ensemble's runs with at least 1 inch of snow in the 6 hours ending at this time.",read:"Shows when the snow is coming down hard enough to cover roads. Step through the hours to time the heaviest part.",trap:"Uses the model's own snow amounts, which already account for wet or fluffy snow, so it won't match 10:1 maps exactly.",learn:"ensembles"},
  pr_s24:{what:"The share of the ensemble's runs with at least 3 inches of snow in the 24 hours ending at this time.",read:"70% and up: plan on a plowable snow. 20 to 40%: possible, but several runs miss you.",trap:"Sharp edges are common. A town 30 miles away can have a very different chance.",learn:"ensembles"},
  pr_s24b:{what:"The share of the ensemble's runs with at least 6 inches of snow in the 24 hours ending at this time.",read:"Any real chance here means a significant storm is on the table. High chances are warning-level snow.",trap:"Heavy bands are narrow and the runs often shift them 20 to 50 miles between runs.",learn:"ensembles"},
  pr_frz:{what:"The share of the ensemble's runs with the temperature at or below freezing at this hour.",read:"Useful for frost, black ice and whether rain could freeze. Near 50% means it is a coin flip.",trap:"Bridges, valleys and outlying areas freeze before the airport does.",learn:"ensembles"},
  ceil:{what:"How high the lowest cloud layer that covers most of the sky is, in feet above the ground.",read:"Pilots need instruments below 1,000 ft (red and purple). Below 500 ft, hills and tall buildings are in the cloud. No color means 10,000 ft or higher, or no such layer.",trap:"Low clouds often break up or form an hour or two off from the forecast, and valleys can differ from the hills next to them.",learn:"maps"},
  vis:{what:"How far you can see at ground level, in miles.",read:"Under 1 mile is fog, heavy snow or very heavy rain, and driving gets hard. Under a quarter mile is dense fog. No color means 7 miles or more.",trap:"Fog is patchy: one airport can be at zero while the next town is clear.",learn:"maps"},
  shear6:{what:"How much the wind changes in speed and direction between the ground and about 6 km (20,000 ft) up. Arrows show the direction of the change.",read:"Under 30 kt, storms pop up and rain themselves out. 40 kt and up lets storms organize and last for hours; 50+ kt with instability is supercell territory.",trap:"Shear alone makes no storms: it needs instability (CAPE) and something to start them. The GFS uses the wind at 500 mb as a stand-in for 6 km.",learn:"maps"},
  srh3:{what:"Storm-relative helicity in the lowest 3 km: how much spin the low-level winds can feed into a storm's updraft.",read:"Over 150 favors rotating storms (supercells); 300+ is high. Look for where high helicity overlaps CAPE.",trap:"Values near storms and fronts change fast, and models often misplace the exact zone by 50 to 100 miles.",learn:"maps"},
  srh1:{what:"Storm-relative helicity in the lowest 1 km, the layer most tied to tornadoes.",read:"Over 100 is supportive of tornadoes if storms form and stay separate; 200+ is a strong signal.",trap:"Without surface-based storms (warm, moist air at the ground), even very high helicity does nothing.",learn:"maps"},
  stp:{what:"The Significant Tornado Parameter combines instability, low cloud bases, low-level spin and deep shear into one number.",read:"Color starts at 1: yellow, then orange at 2, red at 4 and purple at 8. Above 1 means the ingredients for strong (EF2+) tornadoes are in place; 3 to 4+ is a big warning sign. Zero where any ingredient is missing.",trap:"It tells you the setup, not that storms will form. A capping inversion or storms clustering together can make a high-STP day a bust.",learn:"maps"},
  uh:{what:"Updraft helicity: the HRRR's own simulated storms, and how strongly their updrafts rotate (the strongest value in the past hour).",read:"Color starts at 75: yellow, then orange at 100, red at 150 and purple at 300. Those streaks are the model's rotating supercells, the classic \"tornado tracks\". Step through the hours to see them move.",trap:"These are possible storm paths from one model run, not a forecast of where a tornado will touch down.",learn:"maps"},
  hail:{what:"The largest hail the HRRR's simulated storms produce at the ground in the past hour.",read:"Pale gray is under 1 inch. Yellow starts at 1 inch (quarter size), which is severe; red at 2 inches (hen egg) is significant; purple is 3 inches and up.",trap:"Model hail is a rough guide: real stones depend on storm details the model can't resolve.",learn:"maps"},
  wchill:{what:"What the cold feels like on exposed skin, from the temperature and wind (shown where it's 50°F or colder with wind; the plain temperature elsewhere).",read:"Same colors as the 2 m Temperature map. Below 0°F, frostbite can happen in 30 minutes; below -20°F, in about 10 minutes.",trap:"Wind chill doesn't cool objects below the air temperature: pipes and car batteries only feel the actual temperature.",learn:"maps"},
  snod_chg:{what:"How much deeper the snow on the ground gets since the start of this run, from the model's own snow depth.",read:"Same colors as the total snow maps. Often more realistic than 10:1 snowfall: it accounts for melting, compaction and wet snow that doesn't pile up.",trap:"It can undercount where snow falls on warm ground or melts between bursts, and it never goes down here (losses aren't shown).",learn:"snow"},
  tmax24:{what:"The highest temperature in the 24 hours ending at the time shown.",read:"Use it for the day's high: step to an evening hour to see that day's afternoon high.",trap:"Built from 6-hour model windows, so a brief spike between them can be missed by a degree or two.",learn:"maps"},
  tmin24:{what:"The lowest temperature in the 24 hours ending at the time shown.",read:"Step to a morning hour to see the night's low: frost, freeze and record-cold checks.",trap:"Valleys and calm, clear spots can run several degrees colder than the model grid shows.",learn:"maps"},
  ps1:{what:"The share of the ensemble's runs that give at least 1 inch of snow (10:1) from the start of this run to the time shown.",read:"70% means 35 of 50 runs show an inch or more: likely. 20% means a few runs do: possible, but don't count on it.",trap:"This is a chance, not an amount. A 90% chance of 1 inch can still mean only 1 to 2 inches.",learn:"ensembles"},
  ps3:{what:"The share of the ensemble's runs that give at least 3 inches of snow (10:1) by the time shown.",read:"Above 50% means most runs agree on a plowable snow. Watch how the shading grows or shrinks from run to run.",trap:"Snow ratios vary; wet snow near the coast often totals less than 10:1 suggests.",learn:"ensembles"},
  stories:{what:"Three whole, possible storms from day 5 on. The ensemble's runs that look alike over those days are put in one group, and each group is shown by its most typical run. The first map is our own run.",read:"The percentage is the share of the runs in that group. It counts runs and isn't the exact odds: in our test, the smallest group came true a bit less often than its share on days 5 to 9. If the three maps look alike, the forecast is fairly solid; if they don't, it is still open.",trap:"One storyline is one possible outcome. Don't share a single one as the forecast.",learn:"ensembles"},
  snow_mem:{what:"Total snowfall (10:1) from every run of the ensemble, side by side, once a day. Each small map is one run started from slightly different weather. Click one to open it big.",read:"Count how many small maps put the snow in the same place. If most do, the forecast is solid; if they are all over the place, it is still uncertain.",trap:"Don't share the one wild run with the biggest totals as the forecast; it is one out of dozens.",learn:"ensembles"},
  ps6:{what:"The share of the ensemble's runs that give at least 6 inches of snow (10:1) by the time shown.",read:"Even 30% for 6 inches is a strong signal several days out; high chances this far up mean a significant storm.",trap:"A few wild runs can paint a small area; look for broad, steady shading.",learn:"ensembles"},
  pq05:{what:"The share of the ensemble's runs that give at least half an inch of rain or melted snow by the time shown.",read:"High chances spread over a wide area mean a soaking, well-agreed storm.",trap:"Includes melted snow, so it isn't only rain.",learn:"ensembles"},
  pq1:{what:"The share of the ensemble's runs that give at least 1 inch of rain or melted snow by the time shown.",read:"Above 50% means a heavy rain event is likely; check the flash flood outlook on the Outlooks page too.",trap:"Thunderstorms can bring an inch to one town and nothing to the next; chances smooth that out.",learn:"ensembles"},
  simir:{what:"What an infrared weather satellite would see at that hour if the model is right. It measures how cold the cloud tops are, day or night.",read:"Dark gray is clear sky or low warm cloud, light gray is higher cloud. Color marks the coldest, highest tops: blue and green are deep clouds, yellow and red are strong storms or thick winter storm clouds. A comma or pinwheel shape is a storm winding up.",trap:"Cold cloud tops don't always mean rain or snow at the ground. Check a precipitation map for that.",learn:"maps"},
  d_snow_tot:{what:"How much this run's snowfall changed from the run before it. Blue: more snow now. Orange: less.",read:"White means the two runs agree. Color means the forecast moved, and the darker the color, the bigger the move.",trap:"One jump isn't a trend. If the next run or two keep moving the same way, take it seriously. Close to a storm, small shifts in track paint bold stripes of color.",learn:"models"},
  d_qpf_tot:{what:"How much this run's rain and melted snow changed from the run before it. Green: wetter now. Brown: drier.",read:"White means the two runs agree. Color means the forecast moved, and the darker the color, the bigger the move.",trap:"One jump isn't a trend. If the next run or two keep moving the same way, take it seriously. Close to a storm, small shifts in track paint bold stripes of color.",learn:"models"},
  d_z500:{what:"How the pattern about 18,000 feet up changed from the run before. Red: higher heights now (a stronger ridge or weaker dip). Blue: lower (a deeper dip). The black lines are the newest run.",read:"White means the two runs agree. Color means the forecast moved, and the darker the color, the bigger the move.",trap:"One jump isn't a trend. If the next run or two keep moving the same way, take it seriously. Close to a storm, small shifts in track paint bold stripes of color.",learn:"models"},
  d_msl:{what:"How the surface pressure changed from the run before. Purple: lower pressure now, often a stronger or closer storm. Green: higher. The black lines are the newest run.",read:"White means the two runs agree. Color means the forecast moved, and the darker the color, the bigger the move.",trap:"One jump isn't a trend. If the next run or two keep moving the same way, take it seriously. Close to a storm, small shifts in track paint bold stripes of color.",learn:"models"},
  d_t2m:{what:"How the temperature near the ground changed from the run before. Red: warmer now. Blue: colder.",read:"White means the two runs agree. Color means the forecast moved, and the darker the color, the bigger the move.",trap:"One jump isn't a trend. If the next run or two keep moving the same way, take it seriously. Close to a storm, small shifts in track paint bold stripes of color.",learn:"models"},
  refc:{what:"What a weather radar would show at that hour if the model is right: the short-range models (HRRR, RRFS) simulate storms and showers in fine detail.",read:"Blues and greens are light to moderate rain or snow, yellows and oranges heavy rain, reds and purples intense storms. Use it for timing, \"when does it start and stop here\", more than for exact spots; individual storms rarely land exactly where the model puts them.",trap:"Simulated radar can't tell rain from snow by color here; check the \"Rain, snow or ice?\" map for that.",learn:"maps"},
  precip1:{what:"How much rain or melted snow falls in the one hour ending at the time shown.",read:"A tenth of an inch in an hour is a steady rain; half an inch in an hour is a downpour.",trap:"Short-range models place individual heavy cells only roughly; treat a bright spot as \"downpours possible around here\", not an exact spot.",learn:"maps"},
  ptype:{what:"Where the model expects rain, freezing rain, sleet or snow, and how hard it is coming down (in inches per hour, averaged over 6 hours). The big H and L mark the highs and lows. For the pressure lines and the 540 line, pick the map with MSLP and 1000\u2013500 mb Thickness in its name.",
    read:"Greens are rain, pinks freezing rain, purples sleet or a mix, blues snow. Darker means heavier. Look where the colors change from green to pink to blue: that's the zone where small temperature changes decide what you get.",
    trap:"The boundary between rain and snow is the least certain part of any winter forecast. A shift of 30 miles is well within normal model error, so if you're near the line, check other models and the ensembles.",learn:"ptype"},
  ptype_d:{what:"Where the model expects rain, freezing rain, sleet or snow, and how hard it is coming down (in inches per hour, averaged over 6 hours). Black lines are MSLP, with H and L marking the highs and lows. Dashed lines are thickness: blue is cold enough for snow, red is too warm, and the bold 540 line is the rough boundary.",
    read:"Greens are rain, pinks freezing rain, purples sleet or a mix, blues snow. Darker means heavier. Look where the colors change from green to pink to blue: that's the zone where small temperature changes decide what you get.",
    trap:"The boundary between rain and snow is the least certain part of any winter forecast. A shift of 30 miles is well within normal model error, so if you're near the line, check other models and the ensembles.",learn:"ptype"},
  t2m:{what:"Air temperature about 6 feet above the ground at the valid time shown.",read:"Each color band is 2°F. The numbers over land are the temperature at that spot.",trap:"Models smooth out valleys, cities and coastlines, so your backyard can be a few degrees off, especially on clear, calm nights.",learn:"maps"},
  hiday:{what:"The highest temperature expected during the day named at the top of the map, from the National Blend of Models, which mixes many models and corrects for their usual errors.",read:"Pick High or Low and the day above the map. Each number is that town's high.",trap:"Highs more than a week out can still move by 5 to 10 degrees.",learn:"maps"},
  loday:{what:"The lowest temperature expected overnight, up to the morning named at the top of the map, from the National Blend of Models.",read:"Pick High or Low and the day above the map. 32°F and colder means frost or a freeze is possible.",trap:"Valleys and calm, clear, snowy spots can end up much colder than the map shows.",learn:"maps"},
  t2m_a5:{what:"The average temperature over 5 days, day and night, compared with normal for those dates.",read:"Orange and red mean a warmer stretch than normal, blue a colder one. The dates are at the top of the map.",trap:"It is an average: a cold stretch can still have one mild day in it.",learn:"maps"},
  t2m_a7:{what:"The average temperature over 7 days, day and night, compared with normal for those dates.",read:"Orange and red mean a warmer week than normal, blue a colder one. Pick 5, 7 or 10 days above the map, and use the slider for later weeks.",trap:"It is an average: a cold week can still have one mild day in it.",learn:"maps"},
  t2m_a10:{what:"The average temperature over 10 days, day and night, compared with normal for those dates.",read:"Orange and red mean a warmer stretch than normal, blue a colder one. The dates are at the top of the map.",trap:"The end of a 10-day window is a long way out, so look for the same color from more than one model.",learn:"ensembles"},
  smoke:{what:"Wildfire smoke in the air people breathe, about 25 feet above the ground, from the HRRR model.",read:"The colors change at the EPA's air quality steps: past 35 (orange) is unhealthy for sensitive groups, past 55 unhealthy for everyone, past 125 very unhealthy. No color means little or no smoke.",trap:"It only counts smoke from fires the model knows about, not other pollution. Check AirNow for measured air quality.",learn:"maps"},
  smoke_col:{what:"All the wildfire smoke from the ground to the top of the sky, added up, from the HRRR model.",read:"Darker colors mean a hazier sky and a redder sun. Compare it with Near the ground: high smoke can color the sky without hurting the air you breathe.",trap:"Thick smoke here does not mean bad air at the ground.",learn:"maps"},
  t2m_mon:{what:"How warm or cold each of the next 5 months looks, from NOAA's CFSv2 climate model: the average of its last 12 runs, compared with what the same model said at the same time of year in the last 8 years.",read:"Orange leans warmer than recent years, blue leans colder. Pick the month above the map.",trap:"Seasonal outlooks have low skill. They can hint at the odds for a whole region over a whole month, and they say nothing about any one storm or day.",learn:"ensembles"},
  t2m_anom:{what:"How much warmer or colder than normal it will be for that date and time.",read:"Reds are warmer than normal, blues colder. White is about normal. This is the quickest way to see a pattern change.",trap:"Normal is a 30-year average, so a 'cold' anomaly in spring can still be mild.",learn:"maps"},
  d2m:{what:"The dew point: a measure of how much moisture is in the air.",read:"Greens and blues (60°F+) feel muggy and can fuel storms. Browns are dry air.",trap:"Dew point is not humidity percent; it tells you how the air actually feels.",learn:"maps"},
  mslp:{what:"Mean sea-level pressure with its lines (isobars).",read:"L marks storm centers, H calm high pressure. Lines packed close together mean strong wind.",trap:"The exact track of a low days out is uncertain; watch how it shifts run to run.",learn:"maps"},
  mslp_anom:{what:"How much higher or lower the pressure is than normal.",read:"Blue areas are stormier than normal, red calmer.",trap:"Useful for patterns more than day-to-day details.",learn:"maps"},
  wind10:{what:"Sustained wind about 30 feet above the ground, with barbs showing direction.",read:"The barb points into the wind's direction of travel; each full feather is 10 knots.",trap:"Gusts can be much stronger than the sustained wind.",learn:"maps"},
  gust:{what:"The strongest gusts the model expects.",read:"Over 45 mph can bring down limbs and cause power outages.",trap:"Models often underdo gusts in thunderstorms and over-do them in mountains.",learn:"maps"},
  precip6:{what:"Rain, or snow melted down to water, that falls in the 6 hours ending at the valid time.",read:"Greens are light, yellows and reds heavy.",trap:"This is liquid. For snow, see the snow totals; 0.1 inch of water is roughly an inch of snow.",learn:"maps"},
  qpf24:{what:"Rain and melted snow in the 24 hours ending at the valid time (QPF).",read:"Greys are traces, greens light, blues moderate, yellows and reds heavy, purples extreme.",trap:"Totals in summer thunderstorms are hit or miss: the model knows storms are likely, not exactly where.",learn:"maps"},
  qpf_tot:{what:"All the rain and melted snow from the start of the run to the valid time (QPF).",read:"Step through the hours to watch the totals build. Greys are traces; past 1 inch the colors go yellow, then red, then purple.",trap:"One model run's total is one possible outcome. Compare with other models or the ensemble to see the range.",learn:"ensembles"},
  snow7d:{what:"Snow that falls in the 7 days ending at the time shown, assuming 10:1 (ten inches of snow for each inch of water). Long Range: from the GEFS ensemble average, out to 35 days.",read:"Numbers on the map are inches. Step through the days to see which week looks snowiest.",trap:"This far out it's the average of 31 forecasts, so amounts look smaller and smoother than any one storm. Use it for \"is a snowy pattern coming?\", not for how much at your house."},
  qpf7d:{what:"Rain and melted snow in the 7 days ending at the time shown. Long Range: from the GEFS ensemble average, out to 35 days.",read:"Greens are light, blues and purples wetter weeks.",trap:"Weeks 3-5 are about the pattern (wetter or drier than normal), not exact amounts."},
  snow_tot:{what:"Total snowfall from the start of the run, assuming 10:1 (ten inches of snow for each inch of water).",read:"Gray is under 2 inches, aqua to deep blue 2 to 6, violet 6 to 10, magenta to peach 10 to 20, mint and green 20 to 38, lavender up to 48, and dark plum 48 or more. The printed numbers are the model's amounts at those spots.",trap:"10:1 overdoes snow when it's near freezing (wet snow, melting on warm ground) and underdoes it in very cold air. Kuchera adjusts for that.",learn:"snow"},
  snow_kuch:{what:"Total snowfall using the Kuchera ratio, which gives more snow when the air above the ground is cold and less when it's marginal.",read:"Gray is under 2 inches, aqua to deep blue 2 to 6, violet 6 to 10, magenta to peach 10 to 20, mint and green 20 to 38, lavender up to 48, and dark plum 48 or more. The printed numbers are the model's amounts at those spots.",trap:"Snow totals assume everything that falls sticks. Warm ground, daytime sun or sleet mixing in usually means less on the ground.",learn:"snow"},
  snow_ai:{what:"Total snowfall from CommunicateWeather One. Instead of a fixed 10:1, it learned how much snow really piles up for each inch of water from about 1.7 million snow measurements across the US.",read:"Gray is under 2 inches, aqua to deep blue 2 to 6, violet 6 to 10, magenta to peach 10 to 20, mint and green 20 to 38, lavender up to 48, and dark plum 48 or more. The printed numbers are the model's amounts at those spots.",trap:"It was graded on storms up to three days out. Beyond that the storm itself is the bigger question. Totals add up what fell and don't take off melting or settling.",learn:"snow"},
  snow24_ai:{what:"Snow in the 24 hours ending at the valid time, from what CommunicateWeather One learned from real snow measurements.",read:"Same colors as the total snow maps.",trap:"See the totals for the full storm.",learn:"snow"},
  snow_hi24:{what:"The high end for snow in the 24 hours ending at the valid time: about 1 storm in 10 like this one brings more. From past storms where the models disagreed the same way.",read:"Look at it next to the 24 hr snowfall map. A big gap between the two means the forecast could bust high.",trap:"This is not the most likely amount. Most of the time less falls.",learn:"snow"},
  ps3_24:{what:"The chance of at least 3 inches of snow in the 24 hours ending at the valid time, learned from what fell in past storms.",read:"50% means it happened in half of the past cases that looked like this.",trap:"It is for one spot, not for anywhere in the county.",learn:"snow"},
  ps6_24:{what:"The chance of at least 6 inches of snow in the 24 hours ending at the valid time, learned from what fell in past storms.",read:"Even 20 to 30% is worth preparing for.",trap:"It is for one spot, not for anywhere in the county.",learn:"snow"},
  ps12_24:{what:"The chance of at least 12 inches of snow in the 24 hours ending at the valid time, learned from what fell in past storms.",read:"A foot in a day is rare, so even 10% stands out.",trap:"It is for one spot, not for anywhere in the county.",learn:"snow"},
  snow24:{what:"Snow in the 24 hours ending at the valid time (10:1).",read:"Same colors as the total snow maps.",trap:"See the totals for the full storm.",learn:"snow"},
  snow6:{what:"Snow in the 6 hours ending at the valid time (10:1).",read:"An inch an hour or more (6+ inches in 6 hours) makes roads very hard to keep clear.",trap:"Short windows are the hardest part to time exactly.",learn:"snow"},
  ice_tot:{what:"How thick the ice gets on flat things such as roads and decks, from freezing rain.",read:"Ice around branches and power lines is about 0.4 of this. A quarter inch around a line starts breaking branches, half an inch takes down lines.",trap:"Worked out from the rain rate and temperature with the formula the NWS uses (FRAM). Not every bit of freezing rain sticks: heavy rain runs off.",learn:"ptype"},
  frzr_tot:{what:"Total freezing rain: liquid that freezes on contact (liquid-equivalent).",read:"A quarter inch of ice can bring down trees and power lines; half an inch is crippling.",trap:"Not all of it accrues: heavy rates and temperatures near 32°F mean some runs off.",learn:"ptype"},
  sleet_tot:{what:"Total sleet (ice pellets), liquid-equivalent.",read:"Sleet piles up about 2-3 times deeper than its liquid amount and packs like sand.",trap:"Models often confuse sleet and freezing rain.",learn:"ptype"},
  pwat:{what:"Precipitable water: all the moisture in the air above a spot.",read:"In inches. Tan is dry air, green 0.5 to 1, blue 1 to 1.5, purple 1.5 to 2, pink above 2. Over about 1.5 inches, storms can drop heavy rain quickly.",trap:"Moisture alone doesn't make rain; something has to lift the air.",learn:"maps"},
  cape:{what:"CAPE: fuel for thunderstorms.",read:"Over 1,000 J/kg is enough for strong storms if they form; over 2,500 for severe.",trap:"High CAPE with nothing to trigger storms can mean a quiet, muggy day.",learn:"maps"},
  cloud:{what:"Total cloud cover.",read:"Dark blue is clear, white overcast.",trap:"Cloud forecasts are among the least reliable model fields.",learn:"maps"},
  t850:{what:"Temperature at 850 mb, about 5,000 ft up.",read:"Below 0°C at this level is one of the classic signs that snow can reach the ground.",trap:"A warm layer at a different height can still cause sleet or freezing rain.",learn:"ptype"},
  t850_anom:{what:"How far the 850 mb temperature is from normal.",read:"Great for spotting cold outbreaks and heat waves days ahead.",trap:"It's the air above the ground, not the surface temperature.",learn:"maps"},
  z500:{what:"The 500 mb height: the jet stream pattern about 18,000 ft up.",read:"Lines dipping south are troughs (cooler, stormy); lines bulging north are ridges (warm, quiet).",trap:"This is the big picture that steers storms, not the weather at your house.",learn:"maps"},
  z500_anom:{what:"How far the 500 mb heights are from normal.",read:"Blue is a trough (cooler, more active), red a ridge (warmer, quieter).",trap:"Best for the 1-2 week pattern, not daily details.",learn:"maps"},
  jet250:{what:"Wind speed near the top of the jet stream, about 34,000 ft up.",read:"Storms tend to strengthen under the left front and right rear of a jet streak.",trap:"For forecasting storms, not for the wind you'll feel.",learn:"maps"}};
const HELP_DEFAULT={what:"How spread out the ensemble members are for this field.",read:"Low values mean the members agree; high values mean the forecast is uncertain there.",trap:"Spread grows with time, so compare against other days too.",learn:"ensembles"};
// Meteogram charts
const MHELP={mvgrid:"Each row is one ensemble member, with the control run first and the average of all members in the bold row on top. Each column is a time (or a day). Colors make patterns easy to spot: when most rows look alike, the members agree and the forecast is more certain; when the rows disagree, it is less certain. The chart underneath shows the average (thick line), the control (blue) and how far the members spread (shaded). Scroll sideways for later days.",
  dhl:"Each column is a day. The red dots are every member's high, the blue dots every member's low. The shaded box covers the middle 80% of members and the black line is the middle member (the median). Tall boxes mean the members disagree; short boxes mean they agree.",
  ua_500850:"Top: the 500 mb height, the level that steers storms. Rising lines usually mean a warm ridge is building; falling lines mean a cooler trough. Bottom: the temperature about 5,000 feet up. When it is below 0°C (the dashed line) and it is precipitating, it is usually snow at the ground. Thin lines are members and the thick line is their average.",
  pl_t2m:"Each thin line is one ensemble member's temperature, the thick black line is the average and the blue line is the control. Where the lines bunch together the forecast is more certain; where they fan out it is less certain.",
  mvdots:"Each column is one day and each dot is one ensemble member. Dots that are filled in reach the amount named on top; the % on top is how many members do. The black line is the median (the middle member), with its value under the day, and the shaded box holds the middle 80% of members. A tall spread of dots means the models disagree; a tight cluster means they agree.",glance:"The week in one picture. Cards: each day's high and low, the sky, and how much rain or snow this model expects. Strips, left to right through the week: temperature colors, what's falling (green rain, blue snow, purple mix, pink ice), and the running total of rain and melted snow.",hilo:"Each day's high (red line, top) and low (blue line, bottom) at the nearest model grid point; the shaded band between them is the day's range. The headline sums up the week from these numbers. Bars underneath show rain (blue) or snow (purple) for each day.",
  mmq:"The headline sums up the next 10 days. Top: temperature through each day (line), with the 6-hour high-to-low range as soft bars and each day's high and low labeled. Middle: precipitation every 6 hours (green rain or mix, purple snow as melted water). Bottom: running totals of water and of snow (10:1).",
  sfc:"The headline gives the strongest gusts and the temperature range. Panels, top to bottom: temperature and dew point (the closer they are, the more humid), wind with gust dots and arrows showing where the wind blows toward, cloud cover, the running precipitation total, and pressure with its lowest and highest values. Falling pressure usually means a storm is approaching.",
  winter:"The headline gives the snow and ice totals and when snow starts. Panels: temperature (blue shading is below freezing), snow every 6 hours, total snow by the 10:1 rule and by Kuchera (dashed; adds snow in colder air), and freezing rain and sleet totals.",
  temp:"Temperature (red) and dew point (green). When they come together, fog or precipitation is likely.",precip:"Rain and melted snow every 6 hours (bars) and the running total (dashed).",
  wind:"Sustained wind (line) and gusts (dots).",pres:"Pressure: a sharp drop usually means a storm passing.",cloud:"Cloud cover from 0% (clear) to 100% (overcast).",cape:"CAPE (storm fuel) and precipitable water (moisture).",
  dmr:"Each row is one model run, newest on top. If the colors change a lot from row to row, the forecast is still jumping around; if they stay similar, it's settling in.",
  qplume:"Each line is one ensemble member's running precipitation total. A tight bundle means confidence; a wide fan means uncertainty.",splume:"Each line is one member's running snow total. Look at how many members show meaningful snow, not just the highest one.",
  mv:"Gray lines are the individual members, black is the ensemble mean.",spread:"Box plots of the members' totals: the box holds the middle half, whiskers the extremes.",mr:"The ensemble mean from the last few runs. Steady lines mean a settled forecast; jumps mean it is still changing."};
const LEARN_URL=a=>`learn.html#${a}`;
function helpCard(pid,simpleName){
  const H=HELP[pid]||HELP_DEFAULT;
  const c=h("details",{class:"help",open:isSimple()},[h("summary",{text:simpleName?`How to read “${simpleName}”`:"How to read this map"}),
    h("p",{},[h("b",{text:"What it shows: "}),H.what]),h("p",{},[h("b",{text:"How to read it: "}),H.read]),H.trap?h("p",{class:"trap"},[h("b",{text:"Watch out: "}),H.trap]):null,
    h("a",{href:LEARN_URL(H.learn||"maps"),text:"Learn more →"})]);
  return glossify(c)}
function chartHelp(ch){const k=/^dmr_/.test(ch)?"dmr":/^mv_/.test(ch)?"mvgrid":ch==="spread_tx"?"dhl":/^spread/.test(ch)?"spread":/^mr_/.test(ch)?"mr":ch;const t=MHELP[k];if(!t)return null;
  return glossify(h("details",{class:"help"},[h("summary",{text:"How to read this chart"}),h("p",{text:t}),h("a",{href:LEARN_URL(/plume|mv|spread|mr|dhl|ua_|pl_/.test(k)?"ensembles":"meteograms"),text:"Learn more →"})]))}


// ---------------------------------------------------------------- precipitation type rules (shared by the simulator and real profiles)
// warm: warmest temperature aloft (°F); sfc: temperature at the ground (°F); deep: is the cold layer near the ground deep (thousands of feet)?
function ptypeFrom(warm,sfc,deep){
  if(warm<=32&&sfc<=34)return{t:"snow",why:"The whole column is at or below freezing, so snowflakes never melt on the way down."};
  if(warm<=32&&sfc>34)return{t:sfc>=38?"rain":"snow",why:sfc>=38?"It's below freezing aloft, but the air near the ground is warm enough to melt the flakes into raindrops before they land.":"Below freezing aloft and only a little above freezing at the ground: wet snow that may struggle to stick to pavement."};
  if(warm<=35&&sfc<=32)return{t:"sleet",why:"A shallow warm layer partly melts the snowflakes; they refreeze into ice pellets in the cold air below. Partly melted flakes refreeze easily, so this is sleet or a snow/sleet mix."};
  if(sfc<=32)return deep?{t:"sleet",why:"The warm layer aloft melts the snow completely, but a deep layer of cold air near the ground gives the drops time to refreeze into ice pellets before they land."}:
    {t:"frzr",why:"The warm layer aloft melts the snow into rain, and the cold layer near the ground is too shallow to refreeze it. The drops land as liquid and freeze on contact: freezing rain."};
  return{t:"rain",why:"Above freezing aloft and at the ground, so it's plain rain."}}
const PTN={snow:"Snow",sleet:"Sleet",frzr:"Freezing rain",rain:"Rain"},PTC={snow:"#2d7be0",sleet:"#8a46d6",frzr:"#e0206e",rain:"#2a9e3a"};

// Draw a temperature-with-height column: pts=[[heightFt,tempF]], returns an SVG
function profileSvg(pts,res){const NS="http://www.w3.org/2000/svg",S=(t,a={},k=[])=>{const e=document.createElementNS(NS,t);for(const n in a)e.setAttribute(n,a[n]);[].concat(k).forEach(c=>c!=null&&e.append(c));return e};
  const W=520,H=360,L=60,R=150,T=16,B=40,x0=10,x1=60,y1=12000,X=t=>L+(t-x0)/(x1-x0)*(W-L-R),Y=z=>T+(H-T-B)*(1-z/y1),tx=(x,y,s,a="start",sz=12,f="currentColor")=>{const e=S("text",{x,y,"text-anchor":a,"font-size":sz,fill:f});e.textContent=s;return e};
  const svg=S("svg",{viewBox:`0 0 ${W} ${H}`,class:"prof",role:"img","aria-label":"Temperature by height"});
  svg.append(S("rect",{x:X(32),y:T,width:X(x1)-X(32),height:H-T-B,fill:"#e8402a",opacity:.07}),S("rect",{x:L,y:T,width:X(32)-L,height:H-T-B,fill:"#2d7be0",opacity:.07}));
  for(let z=0;z<=y1;z+=3000){svg.append(S("line",{x1:L,x2:W-R,y1:Y(z),y2:Y(z),stroke:"#8a94a0","stroke-opacity":.35}),tx(L-6,Y(z)+4,z?(z/1000)+"k ft":"Ground","end",11))}
  for(let t=x0;t<=x1;t+=10)svg.append(tx(X(t),H-B+16,t+"°","middle",11));
  svg.append(S("line",{x1:X(32),x2:X(32),y1:T,y2:H-B,stroke:"#2d7be0","stroke-width":2,"stroke-dasharray":"6 4"}),tx(X(32)+4,T+12,"32°F (freezing)","start",11,"#2d7be0"));
  const P=pts.filter(p=>p[1]!=null).sort((a,b)=>a[0]-b[0]);
  if(P.length){svg.append(S("path",{d:P.map((p,i)=>(i?"L":"M")+X(Math.max(x0,Math.min(x1,p[1])))+","+Y(p[0])).join(" "),fill:"none",stroke:"#d9382b","stroke-width":3}));
    P.forEach(p=>svg.append(S("circle",{cx:X(Math.max(x0,Math.min(x1,p[1]))),cy:Y(p[0]),r:4,fill:"#d9382b"}),tx(X(Math.max(x0,Math.min(x1,p[1])))+8,Y(p[0])-6,Math.round(p[1])+"°","start",11)))}
  if(res){const c=PTC[res.t];svg.append(S("rect",{x:W-R+18,y:T+20,width:R-26,height:66,rx:8,fill:c,opacity:.14,stroke:c}),tx(W-R+28,T+44,"At the ground:","start",11),tx(W-R+28,T+70,PTN[res.t],"start",18,c));
    // falling particles: flakes up top, turning into the result
    const icon=(y,k)=>k==="snow"?tx(W-R+60,y,"✻","middle",16,"#2d7be0"):k==="rain"?S("ellipse",{cx:W-R+60,cy:y,rx:3,ry:5,fill:"#2a9e3a"}):k==="frzr"?S("ellipse",{cx:W-R+60,cy:y,rx:3,ry:5,fill:"#e0206e"}):S("circle",{cx:W-R+60,cy:y,r:4,fill:"#8a46d6"});
    svg.append(icon(T+130,"snow"),icon(T+180,res.t==="snow"?"snow":"rain"),icon(T+230,res.t==="sleet"?"sleet":res.t==="snow"?"snow":res.t),icon(H-B-14,res.t))}
  svg.append(tx((L+W-R)/2,H-6,"Temperature (°F)","middle",12));return svg}

// ---------------------------------------------------------------- Learn page
const GUIDES=[
  ["maps","How to read a model map",["A model map is a snapshot of what one computer model expects at one moment, the valid time. The top of every map tells you three things: which model, when it started (the init time), and the forecast hour.","Colors are the field itself, temperature or rain for example, and the color bar at the bottom is your key. Lines usually add a second field: black lines are pressure, dashed lines are thickness.","Step through the hours with the slider to watch weather systems move. Then switch models to see whether they agree. One map from one model is one possible future, not a promise."]],
  ["ensembles","Ensembles: why one run isn't enough",["Tiny errors in today's observations grow as a model steps forward in time. To measure that, forecast centers run the same model dozens of times, each starting from slightly different conditions. That set of runs is an ensemble, and each run is a member.","If 45 of 50 members show more than an inch of rain, you can be confident. If they split 25-25 between rain and nothing, the honest forecast is 'maybe'.","On CommunicateWeather, the Ensembles menu on the Models and Meteograms pages shows the ECMWF, GEFS, Canadian and AI ensembles. Plumes show every member's running total, and the spread charts show the range. My Forecast turns all of that into a confidence label for each day."]],
  ["snow","Snow ratios: 10:1 vs Kuchera",["Models forecast snow as melted water. To get inches of snow you need a snow-to-liquid ratio. The classic rule is 10:1, ten inches of snow from one inch of water.","Real ratios vary a lot. Near 32°F the flakes are wet and heavy, maybe 6:1 to 8:1. In very cold air they're light and fluffy, 15:1 or even 20:1. The Kuchera method estimates the ratio from the warmest temperature in the lower atmosphere, so it gives more snow in cold storms and less in marginal ones.","Either way, totals assume every flake sticks. Warm ground, daytime sun, sleet mixing in and wind can all cut what you measure."]],
  ["ptype","Rain, snow, sleet or freezing rain?",["What reaches the ground depends on the temperatures all the way down from the cloud, not just at the surface. Snow forms high up. If it falls through air that stays below freezing, you get snow.","If it falls through a warm layer, it melts. What happens next depends on the cold air near the ground: a deep cold layer refreezes the drops into ice pellets (sleet); a shallow one leaves them liquid until they hit frozen surfaces (freezing rain).","Try it yourself with the simulator above, then look at a real forecast profile for your town."]],
  ["540","The 540 line",["The dashed lines on the precipitation-type map are 1000-500 mb thickness: how deep the lower half of the atmosphere is. Cold air is denser, so a smaller thickness means colder air.","540 decameters is a long-used rule of thumb for the rain/snow line. North of it, snow is more likely; south of it, rain.","It's only a rule of thumb. A warm layer can sneak in aloft even with thicknesses under 540, which is how you get sleet and freezing rain on the 'snow' side of the line."]],
  ["trust","How far out can you trust a forecast?",["Days 1-3: details like timing and amounts are usually solid. Days 4-7: the pattern and the general idea, a storm or a cold snap, are useful; exact amounts and tracks still shift. Days 8-16: think trends and patterns only, warmer or colder than normal, wetter or drier.","A big swing in one run is less important than a trend over several runs. That's why the Multi-run meteograms and the trend arrows on My Forecast compare the latest runs.","When the ensembles are tightly grouped, you can trust a forecast further out than usual. When they're spread wide, even day 3 can be uncertain."]],
  ["models","Meet the models",["GFS (USA): updated four times a day out to 16 days. Free and fast, sometimes too quick to bring in cold air in the long range.","ECMWF / Euro (Europe): widely considered the most accurate global model on average, especially days 4-10.","CMC GDPS (Canada): a solid third opinion, sometimes too strong with storms.","AI models (ECMWF AIFS, NOAA AIGFS): trained on decades of past weather. They're very good at the big pattern and can be smoother with details like extreme rain or snow. Compare them with the traditional models rather than relying on them alone."]],
  ["meteograms","Meteograms: one place, hour by hour",["A meteogram is a forecast for one point, drawn as charts over time. It's the quickest way to answer 'when will the rain start' or 'how cold will it get Thursday night'.","Values come from the nearest model grid point, so mountains, coasts and cities can make your spot differ a bit."]],
  ["500mb", "500 mb heights: troughs and ridges", ["The 500 mb map shows the height of the 500 millibar pressure level, around 18,000 ft up. It's roughly the middle of the atmosphere, and it steers the storms below it.", "Where the lines dip south into a U shape, that's a trough: cooler air, rising motion on its east side, clouds and storms. Where they bulge north, that's a ridge: warmer, drier and calmer.", "Lines packed close together mean a fast jet stream. Watch how troughs move from run to run. A trough that digs farther south or slows down can change a forecast a lot."]],
  ["vort", "Vorticity: the spin that makes storms", ["Vorticity is how much the air is spinning. The maps show absolute vorticity at 500, 700 and 850 mb, including the spin from the Earth itself.", "Bright blobs of high vorticity riding through a trough are called shortwaves or vort maxes. Air rises ahead of them (to their east), which is where clouds, rain and snow tend to break out.", "A strong vort max diving into a trough is often the trigger for a storm to deepen. When models disagree about a storm, compare where each one puts the vort max."]],
  ["850t", "850 mb temperature", ["850 mb is about 5,000 ft up, above most of the daily heating and cooling at the ground. That makes it a clean way to track warm and cold air masses.", "For winter weather, the 0°C line at 850 mb is a good first look at where snow is possible. If it's above freezing at 850 mb, snow usually melts on the way down.", "In summer, 850 mb temps of 20°C or more usually mean highs in the 90s at the ground on a sunny day."]],
  ["dew", "Dew point: how humid it really feels", ["The dew point is the temperature the air would have to cool to for it to be saturated. Unlike relative humidity, it doesn't change just because the afternoon warmed up, so it's the better number for how muggy it feels.", "Under 50°F feels comfortable. 60s are sticky. 70s are oppressive and feed thunderstorms.", "In winter, a low dew point means dry air. Snow falling into dry air cools it as it evaporates, which can help rain turn to snow sooner than the models show."]],
  ["mslp", "Pressure, fronts and wind", ["Mean sea level pressure maps show highs (H) and lows (L). Air spins counterclockwise around lows and clockwise around highs in the Northern Hemisphere.", "The closer the lines (isobars) are, the stronger the wind. A tightly wound low is a strong storm.", "Fronts usually sit in the kinks of the isobars, with a wind shift and temperature change across them. Rain and storms tend to line up along them."]],
  ["barbs", "How to read wind barbs", ["A wind barb points into the direction the wind is coming from. The line is the stick, and the flags on its end tell you the speed in knots.", "A short flag is 5 knots, a long flag is 10, and a solid triangle is 50. Add them up: a triangle and two long flags is 70 knots.", "1 knot is about 1.15 mph, so 50 knots is roughly 58 mph."]],
  ["severe", "Severe weather ingredients: CAPE, shear and helicity", ["Thunderstorms need moisture, instability and something to lift the air. CAPE measures instability: how much energy a rising pocket of air has. 1,000 J/kg is enough for storms, and over 3,000 is very unstable.", "Wind shear is the change in wind speed and direction with height. With strong shear (40 knots or more from 0 to 6 km), storms can organize into long-lived supercells instead of popping and dying.", "Helicity measures the low-level spin storms can tap into. High CAPE plus strong shear plus high helicity is the setup for tornadoes. One ingredient alone usually isn't enough."]],
  ["sounding", "Soundings: reading a Skew-T", ["A sounding is a slice straight up through the atmosphere at one spot. Click any spot on a model map to see one.", "The red line is temperature and the green line is dew point, with height going up the chart. Where the two lines touch, the air is saturated, which usually means cloud.", "The temperature lines are tilted (skewed) to the right. That's normal and makes the chart easier to read. For snow, check whether the red line stays left of the 0°C line from the cloud down to the ground. The wind barbs on the right show how the wind changes with height."]],
  ["radar", "Radar: what the colors mean", ["Radar sends out a beam and measures what bounces back, in dBZ. Greens are light rain, yellows and oranges are moderate to heavy, and reds and purples mean very heavy rain or hail.", "The beam goes up as it travels outward, so far from the radar it can overshoot low snow or drizzle completely. That's why radar can show nothing while it's lightly snowing.", "Bright spots in winter can be a melting layer (bright banding), not heavy precipitation. The precipitation-type view uses temperatures to color rain, snow and ice differently."]],
  ["qpf", "Precipitation totals (QPF)", ["QPF stands for quantitative precipitation forecast: how much liquid falls, in inches. Snow is counted as its melted water.", "Models put rain in grid boxes, so a thunderstorm forecast is really a guess at an area, not a spot. Your town can get twice the amount on the map, or none.", "For big rain events, compare several models and the ensemble mean. If everything agrees on 2 inches or more, take it seriously."]],
  ["ai", "AI weather models", ["AI models like the ECMWF AIFS and NOAA AIGFS learned from decades of past weather instead of solving the physics equations step by step. Once trained, they run in minutes.", "They're very good at the large-scale pattern, where storms and high pressure will be, and have scored as well as or better than the traditional models on many tests.", "They can be smoother than real weather and are newer at things like exact snow totals and extreme values, so use them alongside the physics models, not instead of them."]],
  ["nbm", "The National Blend of Models", ["The NBM is NOAA's mix of many models, weighted and corrected for each model's past errors. It's a big part of the starting point National Weather Service forecasters use.", "Because it's a blend, it rarely shows extremes. That makes it a good sanity check when one model shows a huge storm and the blend doesn't.", "It's in the Short-range group on the Models page."]],
  ["runs", "Model run times, and why the Euro shows up later", ["Most models start 4 times a day, at 00Z, 06Z, 12Z and 18Z. Z is UTC time, so 12Z is 7 a.m. Eastern in winter and 8 a.m. in summer.", "A run takes a few hours to finish and post. The free Euro data comes out a bit later than the paid feeds, so Euro maps here arrive about an hour after paid sites.", "Each map says which run it is (Init) and how many hours out it is. The run menu lets you look back at older runs to see how the forecast has changed."]],
  ["spread", "Ensemble mean, members and spread", ["The ensemble mean is the average of all the members. It smooths out the noise and is usually the best single guess past day 5, but it can wash out a storm that half the members have in different spots.", "Member view shows each run on its own, so you can see the range of outcomes. Spread maps show where members disagree most, and that's where the forecast is least certain.", "Probability maps answer simple questions like how many members have at least an inch of snow."]],
  ["lake", "Lake-effect snow", ["When very cold air blows over the warmer Great Lakes, the lakes add heat and moisture and narrow bands of heavy snow form downwind.", "A band can drop 2 to 3 inches an hour while a town a few miles away sees sun. Wind direction decides who gets buried, and a small shift moves the band.", "The best setups have a temperature difference of at least 13°C between the lake water and the air at 850 mb, and a long trip across the lake (fetch)."]],
  ["pattern", "Long-range patterns: MJO, ENSO and the NAO", ["Past about 10 days you can't forecast single storms, but large patterns can tilt the odds. El Niño and La Niña (ENSO) are changes in Pacific Ocean temperatures that shift the jet stream for whole seasons.", "The MJO is a slow-moving area of tropical storms that circles the globe in 30 to 60 days. Its position can favor warm or cold patterns in the US a couple of weeks later.", "The NAO and AO describe pressure over the Arctic and North Atlantic. When they go negative, cold air is more likely to drop into the eastern US. The MJO page on this site (mjo.html) tracks all of these."]]];
// New look (Final mockup LearnB): search first, then six topic bubbles; the tools and guides open below when picked
const NL_TOPICS=[["🧭","Start here",["maps","trust","meteograms","ensembles"]],["❄️","Winter",["snow","ptype","540","lake"]],["⛈️","Radar & storms",["radar","severe","qpf","dew"]],
  ["🖥️","Models",["models","ai","nbm","runs","spread"]],["🎈","Upper air",["500mb","vort","850t","sounding","barbs"]],["🏡","Your town",["@real","@sim","mslp","pattern"]]];
// Progress: which guides were read and the best score on each topic's three questions. This device only: localStorage "cwx.learn".
const LP={get(){try{const p=JSON.parse(localStorage.getItem("cwx.learn")||"{}");return{r:p.r||{},q:p.q||{}}}catch(e){return{r:{},q:{}}}},set(p){try{localStorage.setItem("cwx.learn",JSON.stringify(p))}catch(e){}}};
// Three quick questions per topic: [question, answers, index of the right one, why]
const QUIZ={"Start here":[["What does the \"valid time\" on a model map mean?",["When the model started","The moment the map is showing","When the map was uploaded"],1,"The init time is when the run started; the valid time is the moment the map is for."],
    ["45 of 50 ensemble members show over an inch of rain. That means:",["High confidence in a wet day","A coin flip","The model is broken"],0,"When most members agree, you can be confident."],
    ["What is a day 10 forecast good for?",["Exact snow totals","Hour-by-hour timing","The general pattern, like colder than normal"],2,"Past about a week, trust trends and patterns, not details."]],
  "Winter":[["The Kuchera method usually shows less snow than 10:1 when the storm is:",["Close to freezing","Very cold","Very windy"],0,"Warm, wet snow has a low ratio, so Kuchera cuts the totals."],
    ["Snow melts in a warm layer, then falls through a deep cold layer near the ground. What lands?",["Freezing rain","Sleet","Plain rain"],1,"A deep cold layer has time to refreeze the drops into ice pellets."],
    ["What decides which town a lake-effect band buries?",["Wind direction","The time of day","The town's population"],0,"A small shift in the wind moves the whole band."]],
  "Radar & storms":[["Why can radar show nothing while it is lightly snowing far from the radar?",["Snow is invisible to radar","The beam passes over the top of it","The radar is off in winter"],1,"The beam climbs as it travels, so it can overshoot low snow."],
    ["Which mix best supports long-lived supercells?",["Low CAPE and calm winds","High CAPE and strong wind shear","Low dew points"],1,"Instability lifts the air, and shear keeps the storm organized."],
    ["Which number best tells you how muggy it feels?",["Relative humidity","Dew point","Pressure"],1,"Dew point doesn't drop just because the afternoon warmed up."]],
  "Models":[["12Z in winter is what time Eastern?",["7 a.m.","Noon","5 p.m."],0,"Eastern Standard Time is five hours behind UTC."],
    ["Why does the National Blend rarely show a huge storm?",["It only covers summer","Blending many models smooths out extremes","It runs once a week"],1,"That makes it a good sanity check on one wild model run."],
    ["Where the ensemble spread is large, the forecast is:",["Most certain","Least certain","Always too warm"],1,"Spread shows where the members disagree."]],
  "Upper air":[["Lines dip south in a U shape on the 500 mb map. That is a:",["Trough","Ridge","Front"],0,"Troughs bring cooler air, clouds and storms, mostly on their east side."],
    ["A wind barb has one triangle and two long flags. The speed is:",["25 knots","52 knots","70 knots"],2,"A triangle is 50 and each long flag is 10."],
    ["On a sounding, the temperature and dew point lines touch. That layer is:",["Very dry","Saturated, usually cloud","Below freezing"],1,"When they meet, the air is holding all the water it can."]],
  "Your town":[["Isobars packed close together mean:",["Strong wind","Fog","Calm weather"],0,"The tighter the lines, the bigger the pressure change and the stronger the wind."],
    ["Around a low in the Northern Hemisphere, the air spins:",["Clockwise","Counterclockwise","Straight in"],1,"Clockwise is around highs."],
    ["A strongly negative NAO makes what more likely in the eastern US?",["Cold air","Hurricanes","Drought"],0,"High pressure near Greenland lets Arctic air drop south."]]};
function nlLearnHome(show){
  const tname=id=>id==="@sim"?"Rain, snow or ice? Try it":id==="@real"?"Why your town gets what it gets":((GUIDES.find(g=>g[0]===id)||[])[1]||id);
  const open=id=>{if(id[0]==="@"){show(id.slice(1));setTimeout(()=>document.getElementById(id.slice(1))?.scrollIntoView({behavior:"smooth"}),40);return}
    show("guides");inp.value="";res.replaceChildren();setTimeout(()=>document.getElementById(id)?.scrollIntoView({behavior:"smooth"}),40)};
  const res=h("div",{class:"nl-lres",role:"list"}),inp=h("input",{type:"search",placeholder:document.documentElement.classList.contains("phone")?'"freezing rain", "Kuchera"…':'Search the guides: "freezing rain", "Kuchera"…',"aria-label":"Search the guides"});
  const find=()=>{const q=inp.value.trim().toLowerCase();if(q.length<2){res.replaceChildren();return}
    const hits=GUIDES.map(([id,t,ps])=>{const tt=t.toLowerCase(),body=ps.join(" ").toLowerCase();return{id,t,sc:(tt.includes(q)?10:0)+(body.split(q).length-1),ps}}).filter(x=>x.sc>0).sort((a,b)=>b.sc-a.sc).slice(0,6);
    res.replaceChildren(...(hits.length?hits.map(x=>{const body=x.ps.join(" "),i=body.toLowerCase().indexOf(q),snip=i<0?body.slice(0,110):(i>40?"…":"")+body.slice(Math.max(0,i-40),i+80);
      return h("button",{role:"listitem",onclick(){open(x.id)}},[h("b",{text:x.t}),h("span",{text:snip+"…"})])}):[h("p",{class:"note",text:"No guide matches that yet. Try a shorter word."})]))};
  inp.oninput=find;inp.onkeydown=e=>{if(e.key==="Enter"){find();const b=res.querySelector("button");if(b)b.click()}};
  const quick=[["Rain or snow simulator","@sim"],["Why my town gets what it gets","@real"],["Snow ratios","snow"],["Reading radar","radar"]].map(([t,id])=>h("button",{text:t,onclick(){open(id)}}));
  const hero=h("section",{class:"nl-lhero"},[h("h1",{text:"What do you want to understand?"}),h("div",{class:"nl-lsearch"},[inp,h("button",{class:"nl-lgo",text:"Search",onclick(){find();inp.focus()}})]),h("div",{class:"nl-lquick"},quick),res]);
  const grid=h("div",{class:"nl-ltopics"},NL_TOPICS.map(([ic,t,ids])=>h("div",{class:"nl-ltopic"},[h("span",{class:"nl-lti",text:ic}),h("h2",{text:t}),
    h("ul",{},ids.map(id=>h("li",{},[h("button",{text:tname(id),"data-g":id,onclick(){open(id)}})]))),h("div",{class:"nl-lft"},[h("button",{class:"nl-lmore",text:`${ids.length} guides ›`,onclick(){open(ids[0])}}),h("button",{class:"nl-lqb","data-q":t,onclick(){quiz(t)}})])])));
  const prog=h("div",{class:"nl-lprog"}),qbox=h("section",{class:"nl-lquiz",hidden:true});
  // what's read, how far along, and each topic's quick check
  function paint(){const p=LP.get(),n=GUIDES.filter(g=>p.r[g[0]]).length,tot=Object.values(p.q).reduce((a,b)=>a+b,0),pc=Math.round(n/GUIDES.length*100);
    grid.querySelectorAll("[data-g]").forEach(b=>b.classList.toggle("read",!!p.r[b.dataset.g]));grid.querySelectorAll("[data-q]").forEach(b=>{const s=p.q[b.dataset.q];b.textContent=s==null?"Quick check":`${s} of 3 right`;b.classList.toggle("done",s===3)});
    prog.replaceChildren(h("div",{},[h("b",{text:`${n} of ${GUIDES.length} guides read`}),h("span",{text:tot?`${tot} of ${NL_TOPICS.length*3} quick check answers right`:"Tap Mark as read at the end of a guide, then try a quick check."})]),h("div",{class:"nl-lbar",role:"progressbar","aria-valuenow":pc,"aria-valuemin":0,"aria-valuemax":100,"aria-label":"Guides read"},[h("i",{style:`width:${pc}%`})]),
      n||tot?h("button",{text:"Start over",onclick(){if(this.dataset.s){LP.set({r:{},q:{}});dispatchEvent(new Event("cwx-learn"))}else{this.dataset.s=1;this.textContent="Tap again to clear"}}}):null)}
  function quiz(t){const Q=QUIZ[t];let i=0,ok=0;qbox.hidden=false;
    const ask=()=>{const[q,A,r,why]=Q[i],fb=h("div",{class:"nl-lfb","aria-live":"polite"}),B=A.map((x,k)=>h("button",{type:"button",text:x,onclick(){B.forEach((b,j)=>{b.disabled=true;if(j===r)b.classList.add("ok")});if(k===r)ok++;else this.classList.add("no");
          fb.append(h("p",{},[h("b",{text:k===r?"Right. ":"Not quite. "}),why]),h("button",{class:"nl-lnext",type:"button",text:i<2?"Next question":"See my score",onclick(){i++;i<3?ask():end()}}))}}));
        qbox.replaceChildren(h("div",{class:"nl-lqh"},[h("b",{text:`${t}: question ${i+1} of 3`}),h("button",{"aria-label":"Close",text:"×",onclick(){qbox.hidden=true}})]),h("h2",{text:q}),h("div",{class:"nl-lqa"},B),fb)};
    const end=()=>{const p=LP.get();p.q[t]=Math.max(p.q[t]||0,ok);LP.set(p);paint();qbox.replaceChildren(h("h2",{text:`${ok} of 3 right`}),h("p",{text:ok===3?`You know your ${t.toLowerCase()==="start here"?"basics":t.toLowerCase()}. Pick another topic.`:"Read the guides in this topic and try again. Your best score is kept."}),h("div",{class:"nl-lqa"},[h("button",{type:"button",text:"Try again",onclick(){quiz(t)}}),h("button",{type:"button",text:"Close",onclick(){qbox.hidden=true}})]))};
    ask();qbox.scrollIntoView({block:"center",behavior:"smooth"})}
  addEventListener("cwx-learn",paint);paint();
  const path=h("div",{class:"nl-lpath"},[h("span",{class:"nl-lpi",text:"🎓"}),h("div",{},[h("b",{text:"New to weather maps?"}),h("span",{text:'Read the four "Start here" guides in order, about 10 minutes total.'})]),h("button",{text:document.documentElement.classList.contains("phone")?"Start":"Start the path",onclick(){open("maps")}})]);
  app.append(hero,prog,qbox,grid,path)}
function readBtn(id){const nx=NL_TOPICS.flatMap(t=>t[2]).filter(x=>x[0]!=="@"),n=nx[nx.indexOf(id)+1],nt=n&&(GUIDES.find(g=>g[0]===n)||[])[1];
  const b=h("button",{type:"button",class:"nl-lread",onclick(){const p=LP.get();if(p.r[id])delete p.r[id];else p.r[id]=1;LP.set(p);dispatchEvent(new Event("cwx-learn"))}}),pt=()=>{const on=!!LP.get().r[id];b.textContent=on?"✓ Read":"Mark as read";b.setAttribute("aria-pressed",String(on))};pt();addEventListener("cwx-learn",pt);
  return h("div",{class:"nl-lrow"},[b,nt?h("button",{type:"button",class:"nl-lnx",text:`Next: ${nt} ›`,onclick(){document.getElementById(n).scrollIntoView({behavior:"smooth"})}}):null])}
function learnPage(){
  app.append(h("h1",{text:"Learn"}),glossify(h("p",{class:"lede",text:"Short, plain-English guides to reading weather maps and models, plus hands-on tools. The dotted words anywhere on the site have quick definitions: hover or tap them."})));
  const TABS=[["sim","Rain, snow or ice? Try it","Move two sliders and watch what falls"],["real","Why your town gets what it gets","Real model temperatures for your town"],["guides","Guides","24 short guides: maps, models, snow, severe weather and more"]];
  const bar=h("div",{class:"ltabs",role:"tablist"}),panes={};
  const show=k=>{Object.entries(panes).forEach(([id,el])=>el.hidden=id!==k);bar.querySelectorAll("button").forEach(b=>b.setAttribute("aria-selected",b.dataset.k===k?"true":"false"));history.replaceState(null,"","#"+k)};
  TABS.forEach(([k,t,sub])=>bar.append(h("button",{role:"tab","data-k":k,onclick(){show(k)}},[h("b",{text:t}),h("span",{text:sub})])));
  const nl=true;
  if(nl){app.replaceChildren();nlLearnHome(k=>{show(k);bar.hidden=false})}
  app.append(bar);
  // ---- simulator
  const out=h("div",{class:"simout"}),fig=h("div",{class:"simfig"});
  const mk=(lab,min,max,val,unit)=>{const v=h("b",{text:val+unit}),r=h("input",{type:"range",min,max,value:val,"aria-label":lab,oninput(){v.textContent=r.value+unit;upd()}});return[h("label",{class:"simrow"},[h("span",{text:lab}),r,v]),r]};
  const [rw,wr]=mk("Warmest air aloft (around 5,000 ft)",20,48,36,"°F"),[rs,sr]=mk("Temperature at the ground",15,45,29,"°F");
  const deep=h("input",{type:"checkbox",onchange:()=>upd()}),rd=h("label",{class:"simrow"},[h("span",{text:"Deep layer of cold air near the ground (over 3,000 ft)"}),deep]);
  function upd(){const w=+wr.value,s=+sr.value,r=ptypeFrom(w,s,deep.checked),cold=deep.checked?3500:1500;
    const prof=[[0,s],[cold,Math.min(s,32)-(deep.checked?2:0)],[5000,w],[8000,Math.min(w,30)-2],[11500,Math.min(w,24)-8]];
    fig.replaceChildren(profileSvg(prof,r));out.replaceChildren(h("h3",{text:PTN[r.t],class:"pt-"+r.t}),glossify(h("p",{text:r.why})))}
  const presets=[["Classic snow",28,26,false],["Sleet storm",37,27,true],["Ice storm",42,29,false],["Cold rain",44,38,false]].map(([t,w,g,d])=>h("button",{class:"chip",text:t,onclick(){wr.value=w;sr.value=g;deep.checked=d;wr.dispatchEvent(new Event("input"));sr.dispatchEvent(new Event("input"));upd()}}));
  panes.sim=h("section",{class:"lsec",id:"sim"},[h("h2",{text:"Rain, snow or ice? Try it"}),glossify(h("p",{text:"Move the sliders to change the temperature high above the ground and at the ground, and see what falls. This is the same reasoning forecasters use on the precipitation-type map."})),
    h("div",{class:"chips"},[h("span",{text:"Try a classic setup: "}),...presets]),h("div",{class:"sim"},[h("div",{},[rw,rs,rd,out]),fig])]);upd();
  // ---- real profiles, with a walkthrough
  const steps=[["1","Pick your town","Type your ZIP code or choose your state and nearest airport. Then pick a model."],
    ["2","Pick a time","Drag the time slider. It starts at the first time the model has rain or snow falling near you."],
    ["3","Read the red line","It's the temperature as you go up from the ground (bottom) to about 10,000 ft (top). Left is colder, right is warmer."],
    ["4","Compare it with the dashed blue line","That's 32°F. Wherever the red line is to the right of it, the air is warm enough to melt snow."],
    ["5","Read the answer","The box says what reaches the ground and why."]];
  const keys=[["snow","Snow","The red line stays left of 32°F all the way down."],["sleet","Sleet","The red line pokes right of 32°F up high, then a thick cold layer near the ground refreezes the drops."],
    ["frzr","Freezing rain","Right of 32°F up high and left only in a thin layer at the ground, so drops land as liquid and freeze on contact."],["rain","Rain","The red line is right of 32°F at the ground."]];
  panes.real=h("section",{class:"lsec",id:"real"},[h("h2",{text:"Why your town gets what it gets"}),
    glossify(h("p",{text:"The rain, snow or ice map shows what falls, but not why. This tool shows the reason: the model's temperatures stacked up from the ground to about 10,000 ft over your town. Whether snow survives the trip down decides everything."})),
    h("details",{class:"howto",open:true},[h("summary",{text:"How to use this (1 minute)"}),h("ol",{class:"steps"},steps.map(([n,t,d])=>h("li",{},[h("b",{text:t}),h("span",{text:" "+d})]))),
      h("div",{class:"keys"},keys.map(([k,t,d])=>h("div",{class:"key"},[h("b",{text:t,class:"pt-"+k}),h("span",{text:d})])))])]);
  realProfile(panes.real);
  // ---- guides
  panes.guides=h("div",{id:"guides"},[h("nav",{class:"ltoc","aria-label":"Guides"},GUIDES.map(([id,t])=>h("a",{href:"#"+id,text:t,onclick(e){e.preventDefault();document.getElementById(id).scrollIntoView({behavior:"smooth"})}}))),
    ...GUIDES.map(([id,t,ps])=>glossify(h("section",{class:"lsec",id},[h("h2",{text:t}),...ps.map(p=>h("p",{text:p})),readBtn(id)])))]);
  Object.values(panes).forEach(p=>app.append(p));
  const want=location.hash.slice(1);
  if(GUIDES.some(g=>g[0]===want)){show("guides");setTimeout(()=>document.getElementById(want).scrollIntoView(),60)}else if(nl&&!panes[want]){Object.values(panes).forEach(p=>p.hidden=true);bar.hidden=true}else show(panes[want]?want:"sim");
}
async function realProfile(box){
  const MS=(M.models||[]).filter(m=>m.meteo&&m.meteo.length);if(!MS.length){box.append(h("p",{class:"note",text:"No model point data in this build yet."}));return}
  let m=MS.find(x=>x.id==="gfs")||MS[0];const all=m.meteo.flatMap(s=>s.airports.map(a=>({...a,st:s.st,sn:s.name})));
  let ap=(()=>{try{return localStorage.getItem("meteoAirport")}catch(e){return null}})()||"KLFI";if(!all.some(a=>a.id===ap))ap=all[0].id;
  const msel=h("select",{"aria-label":"Model"},MS.map(x=>h("option",{value:x.id,text:x.name,selected:x===m})));
  const TP=townPicker(all,ap,id=>{ap=id;try{localStorage.setItem("meteoAirport",id)}catch(e){}load()},st=>fetch(`${m.mbase||"data/meteo/"+m.id}/${st}.json?t=${encodeURIComponent(m.v||"")}`).then(r=>r.json()).then(X=>X.airports),false);
  const hr=h("input",{type:"range",min:0,max:0,value:0,"aria-label":"Forecast time"}),hl=h("b"),fig=h("div",{class:"simfig"}),out=h("div",{class:"simout"});
  box.append(TP.el,h("div",{class:"tprow"},[h("label",{class:"tplab",text:"Model"}),msel]),h("label",{class:"simrow"},[h("span",{text:"Time (drag to step through the forecast)"}),hr,hl]),h("div",{class:"sim"},[out,fig]));
  let D=null;
  async function load(){const a=all.find(x=>x.id===ap);
    try{D=await fetch(`${m.mbase||"data/meteo/"+m.id}/${a.st}.json?t=${encodeURIComponent(m.v||"")}`).then(r=>r.json())}catch(e){D=null}
    const A=D&&D.airports[ap];if(!A){out.replaceChildren(h("p",{class:"note",text:"No data for this town yet."}));return}
    hr.max=D.hours.length-1;let best=0;const V=A.v;D.hours.forEach((f,i)=>{if(best===0&&f>0&&V.apcp&&V.apcp[i]>.01)best=i});hr.value=best;draw()}
  function draw(){const A=D.airports[ap],V=A.v,i=+hr.value,f=D.hours[i],t=new Date(Date.parse(D.run+"Z")+f*3600e3);
    hl.textContent=t.toLocaleString([],{weekday:"short",month:"short",day:"numeric",hour:"numeric",timeZone:A.tz})+` (F${f})`;
    if(!V.t850){out.replaceChildren(h("p",{class:"note",text:"This model run doesn't include the temperatures above the ground yet. They're being added to the data, so check back after the next run."}));fig.replaceChildren(profileSvg([[0,V.t2m[i]]],null));return}
    const elev=+A.el||0,lv=[[0,V.t2m[i]],[Math.max(100,2500-elev),V.t925&&V.t925[i]],[Math.max(200,5000-elev),V.t850[i]],[Math.max(300,10000-elev),V.t700&&V.t700[i]]];
    const aloft=lv.slice(1).map(p=>p[1]).filter(x=>x!=null),warm=Math.max(...aloft),cold=lv[1][1]!=null&&lv[1][1]<=32&&lv[0][1]<=32;
    const r=ptypeFrom(warm,V.t2m[i],cold),wet=V.apcp&&V.apcp[i]>=.01;
    fig.replaceChildren(profileSvg(lv,r));
    out.replaceChildren(h("h3",{text:wet?`${PTN[r.t]} likely`:`If it precipitates: ${PTN[r.t].toLowerCase()}`,class:"pt-"+r.t}),glossify(h("p",{text:r.why})),
      h("p",{class:"note",text:wet?`The ${m.name} has ${V.apcp[i].toFixed(2)} in of precipitation in the 6 hours ending then.`:`The ${m.name} has no precipitation here at this time; the profile shows what would happen if it did.`}),
      h("p",{class:"note",text:"Simplified: uses the 2 m, 925 mb (~2,500 ft), 850 mb (~5,000 ft) and 700 mb (~10,000 ft) temperatures at the nearest grid point."}))}
  msel.onchange=()=>{m=MS.find(x=>x.id===msel.value);load()};hr.oninput=()=>D&&draw();load()}

// ---------------------------------------------------------------- town picker: ZIP code, or state then airport
// all: [{id,n,st,sn,lat?,lon?}]; loadState(st) -> {ID:{lat,lon}} for finding the nearest airport when the index has no coordinates
// Is the sun up at this spot and time? (solar elevation above -0.83°, i.e. between sunrise and sunset; good to a minute or two)
function sunUp(lat,lon,ms=Date.now()){const r=Math.PI/180,d=ms/864e5-10957.5,g=(357.529+.98560028*d)*r,q=280.459+.98564736*d,L=(q+1.915*Math.sin(g)+.02*Math.sin(2*g))*r,e=(23.439-3.6e-7*d)*r;
  const dec=Math.asin(Math.sin(e)*Math.sin(L)),ra=Math.atan2(Math.cos(e)*Math.sin(L),Math.cos(L)),gmst=(18.697374558+24.06570982441908*d)%24,ha=(gmst*15+lon)*r-ra;
  return Math.asin(Math.sin(lat*r)*Math.sin(dec)+Math.cos(lat*r)*Math.cos(dec)*Math.cos(ha))/r>-.83}
let ZIPS=null,PLACES=null;
// ---- Your place: a real city/town (or your GPS spot) on top of the airport whose model data feeds it.
// Saved on this device only: localStorage "cwx.place" = {n:"Hampton",st:"VA",lat,lon,ap:"KLFI"}. The place applies only
// while its airport is the picked one, so choosing an airport from the list goes back to plain airport names.
const PLACE={get(){try{return JSON.parse(localStorage.getItem("cwx.place")||"null")}catch(e){return null}},
  set(p){try{localStorage.setItem("cwx.place",JSON.stringify(p))}catch(e){}},clear(){try{localStorage.removeItem("cwx.place")}catch(e){}}};
// the airport, dressed as the place: name "Hampton, VA", the place's own lat/lon (alerts, NWS forecast, nearest ensemble point)
function withPlace(a){const p=PLACE.get();if(!a||!p||p.ap!==a.id)return a;return{...a,n:`${p.n}, ${p.st}`,lat:p.lat,lon:p.lon,place:p,apn:a.n}}
// The saved town: its airport id, or "" when nobody has picked one yet (pages then ask, instead of showing someone else's town).
const savedAp=()=>{try{return localStorage.getItem("meteoAirport")||""}catch(e){return""}};
// A town more than this far from every model point gets no model forecast: Honolulu once showed numbers from a California airport.
const NEAR_MI=60;
function nearPoint(list,la,lo){let best=null,bd=1e9;for(const a of list){if(a.lat==null)continue;const x=Math.abs(a.lon-lo),d=(a.lat-la)**2+(Math.min(x,360-x)*Math.cos(la*Math.PI/180))**2;if(d<bd){bd=d;best=a}}
  return best?{a:best,mi:Math.sqrt(bd)*69}:null}
// Save a town. With no model point nearby it is kept with none:1, so the weather service's own reports and alerts still work for it.
function savePlace(n,st,la,lo,ap){PLACE.set({n,st,lat:+la.toFixed(3),lon:+lo.toFixed(3),ap:ap||"",...(ap?{}:{none:1})});try{if(ap)localStorage.setItem("meteoAirport",ap);else localStorage.removeItem("meteoAirport")}catch(e){}}
const noPlace=()=>{const p=PLACE.get();return p&&p.none&&!savedAp()?p:null};
const wxGov=p=>`https://forecast.weather.gov/MapClick.php?lat=${p.lat}&lon=${p.lon}`;
const noModelNote=p=>h("div",{class:"wk nomodel"},[h("h2",{text:`${p.n}, ${p.st}`}),h("p",{text:"No model forecast for this town yet. The nearest place with model numbers is too far away to be right for you."}),
  h("p",{},[h("a",{class:"btn",href:wxGov(p),target:"_blank",rel:"noopener",text:"See the forecast on weather.gov"})])]);
const loadPlaces=()=>PLACES||(PLACES=fetch(window.cwxTest?"iphone-test.places.json":"places.json").then(r=>{if(!r.ok)throw 0;return r.json()}).catch(e=>{PLACES=null;throw e}));
const ST_NAMES={AL:"alabama",AK:"alaska",AZ:"arizona",AR:"arkansas",CA:"california",CO:"colorado",CT:"connecticut",DE:"delaware",DC:"district of columbia",FL:"florida",GA:"georgia",HI:"hawaii",ID:"idaho",IL:"illinois",IN:"indiana",IA:"iowa",KS:"kansas",KY:"kentucky",LA:"louisiana",ME:"maine",MD:"maryland",MA:"massachusetts",MI:"michigan",MN:"minnesota",MS:"mississippi",MO:"missouri",MT:"montana",NE:"nebraska",NV:"nevada",NH:"new hampshire",NJ:"new jersey",NM:"new mexico",NY:"new york",NC:"north carolina",ND:"north dakota",OH:"ohio",OK:"oklahoma",OR:"oregon",PA:"pennsylvania",RI:"rhode island",SC:"south carolina",SD:"south dakota",TN:"tennessee",TX:"texas",UT:"utah",VT:"vermont",VA:"virginia",WA:"washington",WV:"west virginia",WI:"wisconsin",WY:"wyoming",PR:"puerto rico",GU:"guam",VI:"virgin islands"};
// "hampton va", "Hampton, Virginia", "newport n" → best matches, biggest places first
const PKEY=new WeakMap();
function placeMatches(P,q){const plain=s=>s.toLowerCase().replace(/[.'’]/g,"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/-/g," ").replace(/\b(st|ste) (?=\S)/g,(x,a)=>a==="st"?"saint ":"sainte ").replace(/^(mt|ft) /,(x,a)=>a==="mt"?"mount ":"fort ").replace(/\s+/g," ").trim(),
    key=s=>plain(s).replace(/ /g,"");q=plain(q);q={nyc:"new york ny",dc:"washington dc",philly:"philadelphia pa",vegas:"las vegas nv"}[q]||q;if(q.length<2)return[];      // spaces don't count: "ofallon", "O'Fallon" and "o fallon" are one town
  let name=q,st=null;const names={...ST_NAMES,...window.cwxCA};
  // the state is the last one to three words: "st louis mo", "bismarck north dakota"
  for(const m of q.matchAll(/[ ,]+/g)){const t=q.slice(m.index+m[0].length),code=Object.keys(names).find(k=>k.toLowerCase()===t||names[k]===t||names[k]===t+" and labrador");if(code&&m.index){name=q.slice(0,m.index);st=code;break}}
  if(!PKEY.has(P))PKEY.set(P,new Map(P.map(r=>[r,key(r[0])])));const K=PKEY.get(P),kn=key(name),kq=key(q),exact=r=>{const n=K.get(r);return n===kn||n===kq?0:1},out=[];
  for(const[r,n]of K){if(st&&r[1]!==st?n===kq:n.startsWith(kn))out.push(r)}
  return out.sort((a,b)=>exact(a)-exact(b)||b[4]-a[4]).slice(0,8)}
function townPicker(all,cur,onPick,loadState,withGeo,onFar){
  const byState=[...new Map(all.map(a=>[a.st,a.sn])).entries()].sort((a,b)=>a[1].localeCompare(b[1]));
  const zin=h("input",{type:"search",inputmode:"search",autocomplete:"off",spellcheck:"false",placeholder:"City, town or ZIP",class:"zipin cityin","aria-label":"City, town or ZIP code",role:"combobox","aria-expanded":"false","aria-controls":"tpsug","aria-autocomplete":"list"});
  const sug=h("div",{class:"tpsug",id:"tpsug",role:"listbox",hidden:true}),wrap=h("span",{class:"tpsrch"},[zin,sug]);
  const zmsg=h("div",{class:"zmsg"});
  const go=h("button",{class:"btn2",text:"Go",onclick:search});
  const ss=h("select",{"aria-label":"State"},byState.map(([st,nm])=>h("option",{value:st,text:nm})));
  const as=h("select",{"aria-label":"Airport","class":"apsel"});
  // airports listed by the town they serve ("Hampton · Langley AFB"), in two labelled groups; town names fill in once the town list is loaded
  let PL=null;const townOf=a=>{if(!PL||a.lat==null)return null;let best=null,bd=1e9;for(const r of PL){if(r[1]!==a.st)continue;const d=(r[2]/100-a.lat)**2+((r[3]/100-a.lon)*Math.cos(a.lat*Math.PI/180))**2;if(d<bd){bd=d;best=r[0]}}return bd<.06?best:null};
  const optText=a=>{const t=townOf(a);return t&&!a.n.toLowerCase().includes(t.toLowerCase())?`${t} · ${a.n} (${a.id})`:`${a.n} (${a.id})`};
  const fill=st=>{const L=all.filter(a=>a.st===st).map(a=>({a,t:optText(a)})).sort((x,y)=>x.t.localeCompare(y.t)),big=L.filter(x=>x.a.big),small=L.filter(x=>!x.a.big),cur=as.value;
    const opt=x=>h("option",{value:x.a.id,text:x.t});
    as.replaceChildren(...(big.length&&small.length?[h("optgroup",{label:"Main airports"},big.map(opt)),h("optgroup",{label:"Smaller airfields"},small.map(opt))]:L.map(opt)));if(cur&&L.some(x=>x.a.id===cur))as.value=cur};
  setTimeout(()=>loadPlaces().then(P=>{PL=P;fill(ss.value)}).catch(()=>{}),1500);
  const sync=id=>{const a=all.find(x=>x.id===id);if(!a)return;ss.value=a.st;fill(a.st);as.value=id};
  ss.onchange=()=>{PLACE.clear();fill(ss.value);onPick(as.value)};as.onchange=()=>{PLACE.clear();onPick(as.value)};
  // nearest airport with model data to a point
  async function nearest(la,lo,st){const r=nearPoint(all,la,lo);if(r)return{id:r.a.id,mi:r.mi};
    if(loadState&&st)try{const A=await loadState(st),q=nearPoint(Object.entries(A||{}).map(([id,a])=>({id,lat:a.lat,lon:a.lon})),la,lo);if(q)return{id:q.a.id,mi:q.mi}}catch(e){}
    return null}
  async function usePlace(n,st,la,lo){const b=await nearest(la,lo,st);
    if(!b||b.mi>NEAR_MI){zin.value="";hideSug();if(onFar){savePlace(n,st,la,lo,"");zmsg.textContent="";onFar(PLACE.get())}
      else zmsg.replaceChildren(`No model forecast for ${n}, ${st} yet. `,h("a",{href:wxGov({lat:la,lon:lo}),target:"_blank",rel:"noopener",text:"See it on weather.gov"}));return}
    const a=all.find(x=>x.id===b.id);savePlace(n,st,la,lo,b.id);
    zmsg.textContent=`${n}, ${st}. Model numbers come from the nearest airport with model data: ${a?a.n:b.id} (${b.id}, ${Math.round(b.mi)} mi away).`;
    zin.value="";hideSug();sync(b.id);onPick(b.id)}
  let opts=[],act=-1;
  const hideSug=()=>{sug.hidden=true;zin.setAttribute("aria-expanded","false");act=-1};
  const mark=()=>[...sug.children].forEach((c,i)=>c.setAttribute("aria-selected",String(i===act)));
  async function suggest(){const q=zin.value.trim();if(/^\d+$/.test(q)||q.length<2){hideSug();return}
    let P;try{P=await loadPlaces()}catch(e){return}if(zin.value.trim()!==q)return;
    opts=placeMatches(P,q);act=-1;
    if(!opts.length){sug.replaceChildren(h("div",{class:"tpsug-none",text:"No town by that name. Try a ZIP code."}))}
    else sug.replaceChildren(...opts.map((r,i)=>h("div",{class:"tpsug-o",role:"option","aria-selected":"false",
      onpointerdown(e){e.preventDefault()},onclick(){usePlace(r[0],r[1],r[2]/100,r[3]/100)}},[h("b",{text:r[0]}),h("span",{text:", "+r[1]})])));
    sug.hidden=false;zin.setAttribute("aria-expanded","true")}
  let tmo;zin.oninput=()=>{clearTimeout(tmo);tmo=setTimeout(suggest,120)};
  zin.onfocus=()=>{loadPlaces().catch(()=>{})};zin.onblur=()=>setTimeout(hideSug,150);
  zin.onkeydown=e=>{if(e.key==="ArrowDown"||e.key==="ArrowUp"){if(sug.hidden||!opts.length)return;e.preventDefault();act=(act+(e.key==="ArrowDown"?1:-1)+opts.length)%opts.length;mark()}
    else if(e.key==="Escape")hideSug();else if(e.key==="Enter"){e.preventDefault();if(act>=0&&opts[act]){const r=opts[act];usePlace(r[0],r[1],r[2]/100,r[3]/100)}else search()}};
  async function search(){const q=zin.value.trim();
    if(/^\d{5}$/.test(q)){zmsg.textContent="Looking it up on your device…";
      try{ZIPS=ZIPS||await fetch("zips.json").then(r=>r.json())}catch(e){zmsg.textContent="Couldn't load the ZIP list. Pick your state and airport below instead.";return}
      const Z=ZIPS[q];if(!Z){zmsg.textContent="That ZIP code isn't in our list. Try your town's name.";return}
      return usePlace(Z[2],Z[3],Z[0]/100,Z[1]/100)}
    if(q.length<2){zmsg.textContent="Type your city or town (like Hampton, VA) or a 5-digit ZIP code.";return}
    let P;try{P=await loadPlaces()}catch(e){zmsg.textContent="Couldn't load the town list. Pick your state and airport below instead.";return}
    const r=placeMatches(P,q)[0];if(!r){zmsg.textContent="No town by that name. Check the spelling or try a ZIP code.";return}
    usePlace(r[0],r[1],r[2]/100,r[3]/100)}
  // GPS: your exact spot, named after the closest town in the list
  const geo=withGeo?h("button",{class:"btn2",text:"Use my location",onclick(){if(!navigator.geolocation)return;geo.textContent="Finding you…";
    navigator.geolocation.getCurrentPosition(async p=>{geo.textContent="Use my location";const la=p.coords.latitude,lo=p.coords.longitude;
      let n="My location",st="";try{const P=await loadPlaces();let bd=1e9;P.forEach(r=>{const d=(r[2]/100-la)**2+((r[3]/100-lo)*Math.cos(la*Math.PI/180))**2;if(d<bd){bd=d;n=r[0];st=r[1]}})}catch(e){}
      usePlace(n,st,la,lo)},()=>{geo.textContent="Use my location";zmsg.textContent="Location is off. Search your town instead."},{timeout:10000})}}):null;
  if(cur)sync(cur);else fill(ss.value);
  {const p=PLACE.get();if(p&&p.ap===cur){const a=all.find(x=>x.id===cur);if(a)zmsg.textContent=`${p.n}, ${p.st}. Model numbers come from ${a.n} (${a.id}), the nearest airport with model data.`}}
  return{el:h("div",{class:"tpick"},[h("div",{class:"tprow"},[h("label",{class:"tplab",text:"Your town"}),wrap,go,geo]),zmsg,
    h("p",{class:"privacy",text:"🔒 What you type never leaves your device. The site downloads the town and ZIP lists once and finds your spot right in your browser. We don't store, send or track it. Only the town you pick is remembered, on this device, so the page opens there next time."}),
    h("div",{class:"tprow"},[h("label",{class:"tplab",text:"Or pick an airport"}),ss,as])]),sync}}

// ---------------------------------------------------------------- shared header pieces (called from app.js shell())
// a two-way switch: both words show, the one in use is lit, so it's clear which view you're in
function modeToggle(){const sim=isSimple();return h("button",{class:"modeb",role:"switch","aria-checked":String(!sim),title:"Simple view lists the most-used maps; Expert view lists every map and adds forecaster details (Z times, forecast hours)","aria-label":"Expert view",onclick(){setMode(sim?"expert":"simple")}},
  [h("span",{class:sim?"on":"",text:"Simple"}),h("span",{class:sim?"":"on",text:"Expert"})])}

// Glossary bubble: one floating box, placed under (or above) the word and always kept inside the screen,
// so on a phone a definition near the right edge never runs off the side.
(()=>{let tip=null,cur=null;
  const get=()=>{if(!tip){tip=document.createElement("div");tip.className="gltip";tip.setAttribute("role","tooltip");tip.hidden=true;document.body.append(tip)}return tip};
  function show(el){const t=get();cur=el;t.textContent=el.dataset.tip;t.hidden=false;const r=el.getBoundingClientRect(),w=t.offsetWidth,hh=t.offsetHeight;
    t.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left))+"px";t.style.top=(r.bottom+6+hh<innerHeight-8?r.bottom+6:Math.max(8,r.top-6-hh))+"px"}
  function hide(){if(tip)tip.hidden=true;cur=null}
  // Mouse: hover shows it. Touch: only the tap counts (phones also fire a fake hover and focus first,
  // which made the bubble open and close in the same tap). Tap the same word again, or anywhere else, to close.
  let touch=false;
  document.addEventListener("pointerdown",e=>{touch=e.pointerType!=="mouse"},true);
  document.addEventListener("mouseover",e=>{if(touch)return;const g=e.target.closest&&e.target.closest(".gl");if(g&&g!==cur)show(g);else if(!g&&cur)hide()});
  document.addEventListener("focusin",e=>{if(!touch&&e.target.classList&&e.target.classList.contains("gl"))show(e.target)});
  document.addEventListener("focusout",e=>{if(!touch&&e.target===cur)hide()});
  document.addEventListener("click",e=>{const g=e.target.closest&&e.target.closest(".gl");if(!g){if(touch)hide();return}
    if(!touch){show(g);return}
    if(g===cur&&tip&&!tip.hidden)hide();else show(g)});
  let sy=0;addEventListener("touchstart",()=>{sy=scrollY},{passive:true});
  addEventListener("scroll",()=>{if(!touch||Math.abs(scrollY-sy)>30)hide()},{passive:true});addEventListener("resize",hide)})();
