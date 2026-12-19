# CommunicateWx: notes for a new chat

Start a new chat with: "Read PROJECT_NOTES.md and CHANGELOG.md in GitHub repo WyattTinsley/CommunicateWx, then …"

## Owner and rules
- Owner: Wyatt Tinsley (GitHub WyattTinsley, X @CommunicateWx / racing @MrWyat5, Instagram @MrWyatt212, email CommunicateWx@gmail.com).
- **Don't spend money.** Already approved: R2 storage for 4 saved runs (~$0.55/mo) and 12 h of HRRR runs (~$0.01/mo). Hetzner server ~$20/mo. Anything else that costs money needs Wyatt's OK first.
- Never type, see or handle passwords, card/bank numbers, codes or the R2 keys. R2 keys live only in GitHub secrets and on the server (/etc/cwx.env).
- Ask before any post to X, any purchase, or any account change. Show the exact text first.
- Keep posts and site copy plain and in Wyatt's voice (people noticed "AI-polished" wording).
- After every change: add a line to **CHANGELOG.md** (plain English, newest first, under today's date) and, for visitor-facing changes, an item in `site/whatsnew.json`.

## How the site works
- **Site**: static files in `site/`, served by GitHub Pages at https://communicatewx.com. Pushing to `main` + the next build publishes it.
- **Maps**: Cloudflare R2 bucket `wyattsweather`, public at https://maps.communicatewx.com.
- **Builds**: `.github/workflows/update.yml` runs about every 5–10 min: `plan` (scripts/plan.py picks new runs, skips models already complete) → `shard` matrix (scripts/shard.py / models.py draw hour packs to R2) → `site` (scripts/build.py writes data/manifest.json etc.) → `next`.
  Trigger one by hand: `gh api -X POST repos/WyattTinsley/CommunicateWx/actions/workflows/update.yml/dispatches -f ref=main`.
- **Server**: Hetzner CPX22 runs `server/watcher.py`, drawing GFS, ECMWF IFS, AIGFS and CMC GDPS North America/CONUS maps fast (in that priority order) (R2 prefix `srv/`). It pulls `main` automatically (`server/update.sh`).
- **Models** (scripts/models.py, scripts/ens.py): HRRR (hourly runs, keep 12 h), RRFS, GFS, ECMWF IFS, CMC GDPS, AIFS, AIGFS, GEFS mean; ensembles ECMWF EPS, AIFS ens, CMC GEPS, AIGEFS. Last 4 runs kept. `RENDER_VERSION` in models.py: bumping it redraws every live map (expensive, avoid).
- **Town data**: airport meteogram JSON per state (`data/meteo/{model}/{ST}.json` or R2 `meteo/{model}/{run}/`, `mbase` in the manifest points to it); ensembles at R2 `ens/{model}/{run}/{ST}/{var}.json`. Ensemble towns = medium/large airports plus `EXTRA_TOWNS` in models.py (KUES added on request).

## Main pages (site/)
- `index.html` + app.js: Home (your weather, next 18 h, what changed, latest maps, Buy Me a Coffee box).
- `forecast.js`: My Forecast (NWS forecast + discussion, hourly 48 h, 7 day cards).
- `radar.js`: radar (IEM NEXRAD single site/mosaic, HRRR future, Rain / Snow / Ice = IEM n0q reflectivity coloured by Environment Canada GeoMet precip type, warnings/zones, map style menu, county lines).
- `models.html` / app.js: model maps (Share, Trend, Compare, color strength, Run + Region dropdowns above the map, favorites; Long Range tab).
- `meteo.js`: Meteograms (deterministic editorial charts; ensemble Member View & Mean grids, plumes, spread, multi-run).
- `outlooks.js`, `learn.js` (glossary, help text), `about.html` (bio, links, legal), `tropical.html` (coming soon), `whatsnew.html`.
- Visitor stats: Cloudflare Web Analytics (Cloudflare → Analytics & Logs → Web Analytics). Support: https://buymeacoffee.com/communicat0.

## Testing
- The cloud workspace can't reach communicatewx.com, maps.*, NOAA or IEM directly. Use:
  - `probe.yml` (workflow id 455597744): runs `scripts/checks/<script>`; sweeps: probe_sweep_pages.py, probe_sweep_models.py, probe_sweep_meteo.py, probe_func.py.
  - `smoke.yml` (id 455638878, inputs model + hour): test-renders one hour to R2 `smoke/{model}/…` (Conus, NA, Mid Atlantic).
  - Wyatt's browser pane for live checks (ask first if heavy; it uses a lot of usage).

## Open to-do list
- **Dec 19**: server watcher `step()` compared only the run time with mcache/{model}/run.txt, not the render version, so a RENDER_VERSION bump never redrew the server's na/conus maps (srv/ index stayed `sig v9` for ifs 18Z and gdps 12Z while GitHub's were v10). Fixed: it compares run + version like models.render_hours. `scripts/checks/probe_snowmaps.py` prints each model's index `sig` for both copies (gh and srv) and saves the newest snow maps to the probe-out artifact.
- **Dec 19 (audit)**: GFS, GEFS, AIGFS, IFS, AIFS are 6-hourly to the end now (models.py `hours`; the 12-hourly tail after 240 is gone, and with it the GEFSMem 12 h bridge in ens.py). HRRR/RRFS (hourly, then 3 h), RGEM (3 h) and gefsx (daily) were left alone: ask Wyatt before cutting those to 6 h. Runs already complete keep 53/51 hours (plan.py skips them); the server draws the extra hours for its current runs. Check after the next GFS run: 65 hours, 246/258... present, totals past 240 look right.
  New map `ptype_d` (P(..., detail=True)): the pre-Dec-18 precipitation type map (isobars, thickness, small H/L, PT_RAMPS_D colours, white background). In REGION_PARAMS and HRRR params_only, not in STATE_PARAMS (states don't get it, to save draw time). `ptype` stays the broadcast look.
  The site version (`live.json` app, `?v=` on scripts) is the newest commit's time (build.py CODE_V), not the build time, so pages reload only after a real change.
  Test rig used this session (not in the repo): mock manifest + hour packs made from models.py, every page opened and clicked through in headless Chrome with all outside hosts stubbed. Worth rebuilding under scripts/checks/ if another full sweep is wanted.
- **Dec 18**: added workflows codeql.yml (JS, Python, Actions), links.yml (lychee, Mondays), lighthouse.yml (+ .github/lighthouserc.json, static copy of site/, Mondays). First runs: links 0 errors of 273, Lighthouse met all thresholds. This session couldn't read code-scanning alerts (403); Wyatt can see them under Security > Code scanning.
- **Dec 18**: communicatewx.com is behind Cloudflare's proxy now, which robot-checks GitHub runners. Builds (build.py, plan.py, shard.py) read the live model list via r2read.live_manifest() = R2 key site/manifest.json (each build writes packs/site/manifest.json). Never fetch communicatewx.com from a build. Map drawing ~2x faster: relief image cached per region (_RELIEF), WebP straight from canvas pixels. Profile with branch `prof` (smoke.yml PROFILE=1).
- **Dec 18**: new map look merged to main (terrain shading, thin borders, city amounts on snow/qpf totals via CITY_AMT, broadcast-style ptype with pastel PT_RAMPS, white edge, big H/L, no isobars/thickness). Dark map option NOT built: it would mean drawing every map twice. Branch maplooks = same code.
- **Dec 18**: Cloudflare proxy (orange cloud) turned on for communicatewx.com/www, SSL mode Full (Strict). Watch for GitHub Pages certificate renewal failing behind the proxy (site shows Cloudflare Error 526). Fix: SSL/TLS → Full, or grey-cloud the two records ~15 min so GitHub renews. Check the padlock expiry date when starting a chat.
- **Dec 18 (night)**: new pages tools.js: sounding.html (Open-Meteo, any point), obs.html (data/obs.json from build.py + NOHRSC PNGs), race.html (Open-Meteo + ensemble API), tropical.html (scripts/tracks.py -> data/tracks/, demo site/tracks-demo.json). Open-Meteo is free for non-commercial use (<10k calls/day); if traffic grows a lot, check their terms. New models icon / rgem (RDPS via Herbie "rdps", regridded) / nbm (AWS, ASNOW used for snow). NAM is retired (RRFS replaced it). HRDPS not added. Town pages forecast-*.html + towns.html + sitemap and share pages map-*.html + og/*.webp are written by build.py each build (not in git).
- **Dec 18 (4:21 list)**: sounding.html retired (redirect). Soundings open from a click on the Models map: app.js soundAt() reads data/geo/{region}.json (written by build.py via models.region_geo: lat/lon every 40 px of each region image) and lazy-loads tools.js openSounding(). d2m/t850 use the t2m "broadcast" style (BC_STYLE in models.py; colour keys d2m@bc/t850@bc). Race page has CUP27 schedule + IEM radar loop. Site job minifies JS/CSS with esbuild (continue-on-error).
- **Dec 18 (later)**: vorticity maps `vort500/700/850` computed in models.add_vort from u/v (fields VORT_NCEP / VORT_ECMWF / GDPS UWind). The cache signature (`_sig`) is now run + RENDER_VERSION only, so adding a map doesn't restart a run. CMC vorticity not yet seen on a test render (the CMC smoke test timed out on Canada's server); check a real CMC run. HRRR/RRFS and the ensembles have no vorticity maps.
- Models page layout class is `.modwrap` (`.mwrap` belongs to the meteogram charts; reusing it caused the white panels).
- **Dec 18**: server watcher now logs `files` / `file_limit` in live/status.json and restarts itself before running out of open files (it hit "Too many open files" on Dec 18). If `files` keeps climbing between restarts, find the leak (suspects: cfgrib datasets left open, accum pool). `scripts/checks/probe_stuck.py` prints every model's progress + the server log.
- **Dec 18**: "Right now", alerts, forecaster discussion and radar storm warnings read IEM first (app.js iemObs/iemAlerts, radar.js sbw.geojson), weather.gov second. wawa.json features now carry the VTEC event id (`id`) so statements come from IEM.
- **Dec 18**: GEFS meteograms use all 31 members (ens.GEFSMem, from AWS noaa-gefs-pds, no rate limit), fetched inside GEFS map shards. Runs drawn before Dec 18 05:30Z have members only for the later hours.
- **Dec 18**: Long Range tab = `gefsx` (GEFS 00z out to day 35, one map a day, conus + na, 7-day/total snow + precip from the mean; keeps 1 older run). ECMWF extended ensemble is NOT in ECMWF open data (paid only). Records at R2 acc/gefsx/{tag}/w2/.
- **Dec 17 overnight (see CHANGELOG + the Dec 17 overnight report doc)**: Cloudflare shows a robot check (403, cf-mitigated: challenge) to GitHub machines on maps.communicatewx.com. Builds/server/tests now read R2 directly (`scripts/r2read.py`; tests use `scripts/checks/r2route.py`). Never read maps.* over HTTPS from GitHub code again. Wyatt to check Cloudflare Bot Fight Mode for maps.* (visitors flagged by it would get blank maps).
- Test browsers on GitHub: probe.yml now has read-only R2 keys; probe_sweep*.py, probe_func.py, probe_guides.py, probe_meteo1.py, probe_radarloop.py, probe_srvlog.py (server status log), probe_snow.py (totals maps per model), probe_r2.py.
- Idea not done: ensembles in their own workflow so single models publish without waiting ~12 extra min (risk: two site jobs overwriting each other's manifest; needs a merge-on-publish design).
- **Dec 17**: Radar Share menu (copy link to exact view, watermarked image, GIF loop) is built and tested on branch `share-tools`, parked on Wyatt's call. Merge radar.js/radar.html/style.css from there if he wants it.
- **Dec 17**: Google Search Console: Wyatt needs to add communicatewx.com and submit https://communicatewx.com/sitemap.xml (his account; offer to add the verification file if he pastes the code). Search pages: weather-model-maps, aigfs-maps, gfs-vs-euro, euro-model-maps, snowfall-forecast-maps, hrrr-maps (.html).
- (fixed Dec 17) snow_tot links opened ptype: Simple view swapped non-everyday maps; links now honoured.
- **Dec 17**: GitHub shows 'Node.js 20 is deprecated' warnings on every job (actions/checkout@v4, cache@v4, setup-python@v5, upload/download-artifact@v4...). Harmless for now; bump versions on a quiet day and test with one build.
- Build speed (Dec 17): one build at a time (workflow concurrency `build`), ensembles every other build for all builds, plan.py MODELS order = start priority (hrrr, gdps 7, aigfs 7, aifs 5, ...), shard.py 45 s socket timeout + watchdog at SHARD_BUDGET+150 s. 20 GitHub machines is the hard limit.
- **First: look at the new Rain / Snow / Ice radar live** (commit "NEXRAD mosaic reflectivity … coloured by ECCC precipitation type", Dec 16 late). Already confirmed with `probe_ptype.py`: IEM and Environment Canada both allow browser reads (CORS *), the IEM loop frames to -m55m exist, the n0q colour table matches 100%. County lines were fixed (they must use TILEC `/c/`, the `/cache/` path 404s). Still needed: an eyeball check that it looks right on the page.
- Check the new radar speed-ups live (warnings on canvas, hidden loop frames off the page, Rain / Snow / Ice coloured in Web Workers; radar.html CSP now allows `worker-src 'self' blob:`).
- CMC GDPS / AIGFS speed: builds now keep frames already drawn (an hour used to restart every build and never finish). First build after: AIGFS shards finished up to 4 hours each instead of 0; GDPS 1–2. Dec 17: the server now draws their North America/CONUS maps too (default `CWX_MODELS` = gfs,ifs,aigfs,gdps). Check GFS/Euro hours still go live as fast.
- Radar: keep improving toward Weatherwise (radar site labels on the map, smoother loop, legend strip).
- Map style check: new outlines/smoothing on new GFS/Euro runs; consider see-through precip colors if still too heavy.
- Dec 23 reminder list: NAM, ICON, RGEM/HRDPS, REFS, simulated IR, upper-air extras, soundings anywhere, cross sections, hurricane models.
- Change the Buy Me a Coffee link from communicat0 to communicatewx if Wyatt renames it (update `BMC` in app.js, index.html + about.html).
