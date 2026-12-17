# CommunicateWx update log

Every change to the site, newest first, in plain English. A new line is added with each update.
(The full technical history is under "Commits" on GitHub. Visitors see the highlights on the site's What's new page.)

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
