# CommunicateWx update log

Every change to the site, newest first, in plain English. A new line is added with each update.
(The full technical history is under "Commits" on GitHub. Visitors see the highlights on the site's What's new page.)

## December 18, 2026

- **Outlooks page renamed NWS Outlooks and filled out.** Severe storms now also has today's tornado, wind and hail chances, Days 4–8, current watches and mesoscale discussions. Winter adds 8"+ snow and quarter-inch ice chances. New tabs: Fire weather (SPC Day 1, 2 and 3–8), Fronts & hazards (fronts now, 24 and 48 h, Days 3–7, and WPC's 3–7 day hazards), Warm or cold ahead (CPC 6–10 day, 8–14 day and weeks 3–4 temperature and precipitation), and Drought (U.S. Drought Monitor). Each has a color key and a plain tip. Any NOAA image that's missing hides itself.
- **Fixed: Member View & Mean meteograms (like 24-hour snowfall) needed scrolling.** The member rows now shrink to fit the window, so the whole grid and the chart under it fit on one screen (numbers hide when rows get too thin; colors stay).
- **Cleanup**: header buttons use simple line icons instead of emoji (phone, desktop, coffee cup), and the Home coffee box too; the menu tabs are a bit tighter on laptop screens so "Observations" and the rest aren't cut off; every "Loading…" message has the same look (a small pulsing dot); Atlanta shows as EchoPark Speedway (Atlanta) on Race Weather.
- **Soundings moved onto the Models page.** Click any spot on a model map (or tap it on a phone, then "Sounding here") for a Skew-T at that spot and time, like Tropical Tidbits, with arrows to step through the hours. Uses that model's newest run from Open-Meteo (the AI GFS, RRFS and the Blend fall back to the GFS/HRRR and say so). The separate Soundings & Cross Sections page is gone; its old link now forwards to Models. Each build writes a small map-to-lat/lon file per region (data/geo/).
- **2 m dew point and 850 mb temperature maps now look like the 2 m temperature map**: the same smooth color ramp, city values, white state lines. Dew point is land only like temperature; 850 mb (°C) covers the ocean too. New runs only. City labels no longer say "-0°".
- **Snowfall amounts printed on the 6 hr snowfall maps too** (total, Kuchera, 24 hr and 7 day already had them), on every model that has snow.
- **Copying a map is easier**: right-click the map on a computer for Copy image / Download / Copy link / Sounding here (Shift+right-click still opens the browser's menu), Ctrl/Cmd+C copies the map, and on phones Share › "Open image to copy" shows the map as a picture you can press and hold to copy or save.
- **GIFs: pick the hours.** Share › GIF hours lets you choose a range (for example F228 to F384) before saving the loop.
- **Race Weather**: a small live radar loop for each track, the full 2027 Cup Series schedule (tap a race to jump to that track), each track's next race, and a race-day forecast (temperature at the green flag, chance of rain during the race, gusts, sky) once the race is within about 15 days. Only the Clash and Daytona 500 start times are out so far; the rest use a usual start time until NASCAR posts them. Added Chicagoland Speedway and the San Diego street course.
- **Meteograms fit on one screen** on computers and tablets: tall charts (stacked panels, member views) shrink to the window height instead of making you scroll.
- **Learn**: 16 new guides (500 mb troughs and ridges, vorticity, 850 mb temperature, dew point, pressure and fronts, wind barbs, severe weather ingredients, reading a Skew-T, radar colors, rain totals, AI models, the National Blend, run times and the Euro delay, ensemble mean vs members, lake-effect snow, MJO/ENSO/NAO).
- **Home**: a row of quick links under the big buttons (Meteograms, Observations, Outlooks, Race weather, Learn); the satellite picture has its size set so the page doesn't jump while it loads.
- **Fixed: pasting a link to an older run of the model you already had open did nothing.** The page only reacted when the link was for a different model; now any map link opens that exact run, region, map and hour.
- **Speed**: scripts and the stylesheet are minified when the site is published (about 15% smaller downloads; the readable copies stay in the repo), and tools.js/outlooks.js now get the same cache-busting version as the other scripts.

- **Soundings & Cross Sections page** (sounding.html): tap anywhere on the map for a Skew-T (temperature, dew point, wind barbs, plus a plain-English readout: freezing level, warm layer aloft, 850/500 mb temperatures, cloud layers), or tap two points for a cross section (moisture shading, temperature lines with 0 °C in bold, wind barbs, terrain). Models: GFS, Euro, Euro AI, CMC, ICON and HRRR, with an hour slider. Data from Open-Meteo's free model API, so it works for any point without us storing anything.
- **Observations page** (obs.html): the latest reading from about 2,500 airport stations on a map (temperature, dew point, feels like, wind & gusts, today's high/low, precipitation, snowfall reports, peak gust, pressure, visibility), refreshed with every build; and an Observed Snowfall tab with NOAA's National Snowfall Analysis (24 h, 48 h, 72 h, season).
- **Tropical page rebuilt**: model tracks (spaghetti plots) for every active Atlantic and eastern Pacific storm from the National Hurricane Center's public model guidance (NHC official, consensus, GFS, Euro, CMC, UK, HAFS, COAMPS-TC, GEFS and Euro ensemble means, and the 30 GFS ensemble members), dots coloured by strength, an intensity chart, and the NHC 7-day outlooks. With no storms active it shows the outlook and a replay of Isaias (2026) as an example.
- **New models**: ICON (German global), CMC RGEM (Canadian regional, 10 km to 84 h) and the NBM (National Blend of Models, with its own snowfall amounts). The NAM 3 km isn't available anymore: NOAA retired the NAM and replaced it with the RRFS, which is already on the site. HRDPS (Canada's 2.5 km model) is not added yet.
- **Race Weather page** (race.html): every NASCAR track, the next 7 days, chance of rain by hour from the GFS and Euro ensembles, temperatures and the wettest hours.
- **Town forecast pages for Google**: 725 pages like forecast-richmond-va.html ("Richmond, VA Weather Forecast"), one per bigger airport town, each opening My Forecast for that town, plus a towns.html index and all of them in sitemap.xml.
- **Share previews**: links copied from popular US maps (GFS, Euro, CMC, HRRR... temperature, precip type, radar, snow, QPF, 500 mb) now go through a small page whose preview image on X / Facebook / iMessage is the map itself.
- Home footer links to the new pages; menus include Soundings, Observations and Race Weather.

- **Vorticity maps for every main model** (GFS, GEFS mean, Euro, Euro AI, AI GFS, CMC): 500, 700 and 850 mb height & absolute vorticity with wind barbs, like Tropical Tidbits. Worked out from each model's own winds so every model's map matches; lightly smoothed. 500 mb also on the US regional maps. New hours and runs from now on (adding a map no longer makes a run start drawing over).
- **Fixed: white panels on the Models page.** The new layout reused a class name already used by the meteogram charts (white background, black text), which turned the map area white and the "Init / Hour" line black on dark. The map now shows at its real size (1040 px wide, like Tropical Tidbits) instead of stretching, and the forecast-hour column no longer scrolls sideways.
- **Product lists cleaned up**: no emojis; sections named by level and type (Surface › Temperature, Surface › Precipitation, Surface › Winter, Surface › Pressure & Wind, Surface › Clouds & Moisture, Severe › Instability & Shear, Upper Air with 850/700/500/250 mb, Ensemble › Probabilities / Spread). Map names use standard terms (2 m Temperature Anomaly, 10 m Wind Gust, Simulated Composite Reflectivity, Probability of Snowfall ≥ 1"...). Simple view uses the same proper names and its list is called "Main products". Meteogram chart names tidied the same way.
- **Fixed: models getting stuck overnight.** The always-on server ran out of open files after running for a long time ("Too many open files"), so from about 11:30 PM ET every GFS, AI GFS and CMC map it tried to draw failed and those models stopped moving. The server now raises its open-file limit, closes the town-data files it reads, writes how many files it has open into its status log, and restarts itself cleanly (nothing drawn is lost) before it could ever run out again.
- **Fixed: CMC maps missing fields.** Six download threads were importing the Herbie library at the same moment, which sometimes broke it ("cannot import name 'Herbie'") and that hour lost its temperature and snow fields. It's now imported once before the threads start.
- **Fixed: "Right now" conditions and alerts not loading.** weather.gov refuses some browsers outright ("Access Denied"), which is why Home and My Forecast said current conditions weren't available. Current conditions, alerts, the forecaster discussion and the radar's storm warnings and statements now come from the Iowa Environmental Mesonet's copy of the same NWS data first, with weather.gov as the backup.
- **Smoother, faster radar**: loop frames now switch with a quick fade instead of being taken off and put back on the page (that made phones redraw every frame), and the loop runs at about 8 frames a second at 1× (16 at 2×). Rain / Snow / Ice shows the newest frame first and loads the rest one after another, and asks Environment Canada for far fewer precipitation-type images (one shared image per area and half hour instead of one per tile per frame), so it fills in several times faster.
- **Ensemble meteograms: GFS ensemble (GEFS) members.** GEFS now has Member View & Mean, plumes, spread and multi-run charts from all 31 members (from NOAA's free copy on Amazon), like the Euro and Canadian ensembles. AI GEFS, GEFS and the Canadian ensemble also get a 10 m wind member view (they don't give gusts).
- **Meteograms Run menu**: pick the latest run or one of the 3 before it, like the Models page. A note says when a newer run is still coming in.
- **Snow totals written on the map**: Total Snowfall, Kuchera, 24-hour snow and snow depth change maps now print the amount (0.5, 1, 2.5, 12...) over land where it snows. New runs from now on.
- **Models page layout**: Run and Region are now two dropdown menus side by side above the map (the long region list is gone), the page uses more of a wide screen, and the map grows to fill the screen height.
- **Long Range tab (GEFS Extended, 35 days)**: 7-day snowfall, 7-day precipitation and total snow / precipitation out to day 35, one map a day, for CONUS and North America. The ECMWF extended ensemble isn't part of ECMWF's free data (only paid services like WeatherBell have it), so this uses NOAA's GEFS, which runs out to 35 days every day at 00z. One older run is kept (a few MB).

## December 17, 2026

- **AI GFS (and Euro) US maps come in sooner**: these models release every hour at once, but the server gives the GFS first turn whenever a new GFS hour lands, so the AI GFS's US and North America maps could trail by an hour (16 of 53 at 11:20 AM ET while GitHub had 37 of 53 regional hours). Until the server is within 4 hours of done, GitHub now draws those big maps too, and the site shows whichever copy has more hours.
- **Fixed: links to a specific map opened a different one in Simple view.** Simple view swapped any map outside its everyday list (like Total Snowfall) for the first everyday map, so shared links and the new guide pages' buttons opened Precip Type instead. A link now always opens the map it points to, and that map shows in the Simple list while you're on it.
- **Multi-run meteograms load faster**: the earlier runs' data (about 400 KB each) now downloads all at once instead of one after another.
- **Fixed: a damaged-file build note on the AI GFS.** After the number of map jobs changed, two jobs could hand off the same hour and the copies collided. Each job now hands off only its own hours, and a damaged file only skips that one hour (it's drawn again) instead of the whole model.
- **Euro comes in sooner**: the server now checks for a new Euro run every 90 seconds (was every 5 minutes), and each Euro / Euro AI hour downloads its fields side by side instead of one after another (the rain total was also being downloaded twice per hour). ECMWF only releases the free regular-Euro data after it finishes sending to paying customers (about 2:35 AM Eastern for the 00Z run); the Euro AI comes out as soon as it's made.
- **Fixed: CMC stuck, missing hours and missing snowfall totals.** Cloudflare's bot protection started showing a "Just a moment..." robot check to GitHub's machines on maps.communicatewx.com. Visitors weren't affected, but the builds couldn't read which hours were already published (so the CMC never added new hours and some models dropped hours), the server's heartbeat, or the earlier hours that running totals like snowfall are added up from. Builds and the server now read the map storage directly with its keys, which has no robot check.
- **Fixed: most models vanished from the Models and Meteograms pages** (RRFS greyed out, only HRRR and CMC left). The new time limit stopped one map job while it was saving a town-data file; the half-written file broke the build, which then published a list with only two models. Now map jobs check every file before handing it off and throw away damaged ones, one model's problem can't empty the whole list (the build keeps what was live for that model), and a model missing from the list is rebuilt from the hours already in map storage instead of being redrawn.
- **Fixed: builds stalling for over an hour.** A Canadian (CMC) map job could get stuck waiting on Canada's data server and hold the whole build for 80 minutes, so no new hours of any model went live. Every download now gives up after 45 seconds, and each map job hands off the hours it finished and stops about 2.5 minutes after its time is up.
- **Builds no longer crowd themselves out**: GitHub gives the site 20 machines at a time. Ensembles were supposed to run every other build, but every build the site starts by itself ran them too (26 slow jobs each time), and scheduled builds ran on top of those, so two builds split the 20 machines. Now ensembles really run every other build, only one build runs at a time, and jobs start in priority order: HRRR, then CMC, AI GFS and Euro AI (7, 7 and 5 map jobs, up from 5, 5 and 4), then the rest.
- **Home screen app**: CommunicateWx can now be added to a phone's home screen and opens full screen like an app, with its own icon and shortcuts to Radar, Model maps and My Forecast. Home shows an "Add to home screen" box on phones and browsers that support it (on iPhone it explains Safari's Share → Add to Home Screen). With no connection it shows a simple offline page instead of an error. Nothing is stored, so maps are always fresh.
- **New pages for Google searches**: Free weather model maps, AIGFS maps, GFS vs Euro, Euro model maps, Snowfall forecast maps and HRRR maps. Each explains the model in plain words and links straight to its maps. They're linked at the bottom of Home.
- **sitemap.xml and robots.txt** so Google can find every page.
- **Coffee button in the top right**: now a button instead of a link, because ad blockers were hiding links to Buy Me a Coffee.
- **Model map GIFs carry the site's name**: every frame of a saved GIF loop now has a bar along the bottom with the model, map, run and hour on the left and communicatewx.com on the right (yellow), like saved images already had. When people repost a loop, it points back here.
- **CMC and AI GFS come in much faster**: the always-on server now draws their North America and CONUS maps the minute each hour is out, like it does for the GFS and Euro (those two still go first). GitHub keeps drawing the regional and state maps.

## December 16, 2026

### Evening
- **Build housekeeping**: each build now deletes old copies of the map builders' work folders (keeps the newest two of each), so GitHub's 10 GB cache limit never throws away work still in progress.
- **Smoother radar**: warning and watch outlines are drawn on one canvas instead of hundreds of separate shapes, the loop frames you aren't looking at are taken off the page so zooming moves one layer instead of 12, and Rain / Snow / Ice does its coloring in the background so the map doesn't freeze while it loads.
- **Faster CMC and AI GFS maps**: each forecast hour has hundreds of maps (big maps, regions, every state). When an hour didn't finish inside one build's few minutes, the next build threw it away and started that hour over, so those two models crawled. Builds now keep the maps already drawn and pick up where the last one stopped.
- **Buy Me a Coffee button in the top right of every page** (yellow, next to Light / dark). On smaller screens it shrinks to a ☕ with "Coffee" under it.
- **Fixed: radar county lines didn't show** (the county map was being loaded from the wrong address).
- **Rain / Snow / Ice radar rebuilt (Weatherwise-style)**: real NEXRAD reflectivity at full detail, colored by precipitation type (snow blues, mix pinks, ice purples, rain green-yellow-red), a 1-hour loop every 5 minutes, and county lines on the map from zoom 6.
- **Buy Me a Coffee**: a small "Help keep the maps running" section on Home and a button on About, both linking to https://buymeacoffee.com/communicat0. Cash App/PayPal placeholders removed.
- **Fixed: ensemble Member View totals went blank** after an hour the model skipped (the Euro's latest run is missing hour 36). Totals now carry on through gaps, and a dry forecast says "No member shows measurable precipitation" instead of ".00 to .00".
- **Waukesha County Airport (KUES)** added to the ensemble meteograms (it was already on the others).
- **Radar Rain / Snow / Ice redrawn like a weather app**: smooth edges with no tile seams, shading from the radar's rain rate (light to heavy), weather.com-style colors (teal snow, pink mix, purple ice, green-yellow-orange-red rain) and a gradient legend. The colors are a bit see-through so the map shows.
- **Radar map style menu**: light or dark map, with or without roads. Roads, highway shields, state lines and city names sit on top of the radar. Default is the light map with roads.
- **Legal section** at the bottom of About (not an official forecast, no warranty, data credits and licences, no affiliation/trademarks, privacy, copyright). Home footer has a © line linking to it.
- **About page**: fixed the Instagram link to @MrWyatt212.
- **About page filled in**: your photo, "My story" (weather since age 7, meteorology degree by 2030, Hampton VA, eNASCAR with the Kansas City Pioneers), "Why I built CommunicateWx", and real links for X (@CommunicateWx and @MrWyat5), Instagram (@MrWyatt212) and email. Facebook, YouTube, TikTok, Cash App and PayPal still say "Coming soon".
- **Home footer** shows your photo instead of the "WT" initials.
- **Radar: new "Rain / Snow / Ice" view**: live radar colored by what's falling (snow, rain/snow mix, rain, freezing rain, hail) for all of North America, with a 3-hour loop. Data from Environment Canada (free).
- **Ensemble meteograms rebuilt**:
  - "Member View & Mean" grids with every member listed down the left side and the average on top, for daily highs, lows, temperature, 24-hour and total rain, 24-hour and total snow, cloud cover, gusts, CAPE, precipitable water, 500 mb height and 850 mb temperature.
  - New charts: Daily High/Low, 500 mb Height & 850 mb Temp, temperature plume, high/low spread, multi-run daily highs/lows and 6-hour rain/snow.
  - All ensemble charts (including the AI ones) now use the site's own look instead of looking like WeatherBell.
  - The pipeline now saves gusts, CAPE, highs/lows, 500 mb heights and 850 mb temperatures for each member where the model offers them. The Canadian ensemble's cloud cover and precipitable water are now picked up too.
- **Meteograms**: removed the HRRR and RRFS tabs.
- **Tropical tab** added (says "Coming soon"). The Tropics tab was removed from Outlooks.
- **Visitor tracking**: Cloudflare Web Analytics (free, no cookies) on every page. See it in Cloudflare under Analytics & Logs, then Web Analytics.
- **Clearer model maps** (new runs from now on):
  - State lines, borders and coasts have a thin white edge so they show through any color.
  - Zoomed-in regional maps have smooth edges instead of blocky squares.
  - Rain, snow and ice on precipitation-type maps meet without white gaps.
- **Hourly forecast** on My Forecast: the next 48 hours with temperature, feels-like, chance of rain or snow, wind and a graph. Tap an hour for more. An "Hour by hour" link was added on Home.
- **Fixed**: Home's "Next 18 hours" strip and the HRRR town data were disappearing once a run finished.

### Earlier today
- Severe weather maps (shear, helicity, STP, updraft helicity, hail) and winter maps (wind chill, snow-depth change, 24-hour high/low).
- Trend view on the Models page (compare the same time across recent runs).
- Map color strength slider (◐). Precipitation maps default to 70%.
- Darker map outlines.
- HRRR every hour, keeping the last 12 hours of runs.
- What's new page.
- Radar county/zone watches, warnings and advisories, with the full statement.
- NWS forecast discussion on My Forecast.
- Glossary bubbles fixed on phones.
- Share menu (copy link or image, download, GIF), favorites, first-visit tour, °F/°C switch.
- Keep the last 4 runs of every model, with a Run menu to load older ones.
- Faster builds.
