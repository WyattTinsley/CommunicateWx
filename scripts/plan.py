"""Works out, for every model, the newest run whose first file is published, and the shard matrix for the workflow. Needs only `requests`."""
import datetime as dt, json, os, re, requests

# Order = priority: GitHub gives this account 20 machines at once and starts jobs in this order, so the quick HRRR
# goes first, then the slow CMC / AI GFS / Euro AI, then the rest, ensembles last.
MODELS = {"hrrr": 6, "hafs": 2, "gdps": 7, "aigfs": 7, "aifs": 5, "gfs": 8, "ifs": 6, "rrfs": 5, "gefs": 4, "refs": 4, "ukmo": 4, "eps": 6, "aifsens": 6, "geps": 6, "aigefs": 8, "reps": 2, "gefsx": 3, "hafsb": 2,
          "rgem": 4, "nbm": 3, "icon": 4, "gfswave": 3, "gfssat": 2, "cfs": 1,
          "gfsplus": 2, "ifsplus": 2, "rrfsplus": 3}      # model id -> number of parallel shard jobs. The "More maps" companions go last and wait for their parent run (below)
now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)

def newest(step, lag, urls, tries=6):
    """Newest run whose first file is out: start at the cycle `lag` hours ago and step back until one exists."""
    t = (now - dt.timedelta(hours=lag)); t = t.replace(hour=(t.hour // step) * step)
    for k in range(tries):
        c = t - dt.timedelta(hours=step * k)
        try:
            if requests.head(urls(c), timeout=(8, 15), allow_redirects=True).status_code == 200: return c
        except Exception as e: print("  head failed:", urls(c)[:90], type(e).__name__, flush=True)
    return None

def hafs_run(v="hfsa"):
    """The hurricane model only runs while a tropical storm is active: its newest run from the last 15 hours, if any."""
    t = now - dt.timedelta(hours=3); t = t.replace(hour=(t.hour // 6) * 6)
    for k in range(3):
        c = t - dt.timedelta(hours=6 * k)
        try:
            r = requests.get(f"https://noaa-nws-hafs-pds.s3.amazonaws.com/?list-type=2&prefix={v}/{c:%Y%m%d}/{c:%H}/&max-keys=1000", timeout=(8, 20))
            if r.status_code == 200 and re.search(rf"\.{v}\.storm\.atm\.f000\.grb2\.idx<", r.text): return c
        except Exception as e: print("  hafs listing failed:", type(e).__name__, flush=True)
    return None

_REPS = "{h}/{t:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/{t:%H}/000/{t:%Y%m%d}T{t:%H}Z_MSC_REPS_TMP_AGL-2m_RLatLon0.09x0.09_PT000H.grib2"
FINDERS = {
    "hafs": hafs_run, "hafsb": lambda: hafs_run("hfsb"),
    "ukmo": lambda: newest(6, 5, lambda t: f"https://met-office-atmospheric-model-data.s3.amazonaws.com/global-deterministic-10km/{t:%Y%m%dT%H%M}Z/{t:%Y%m%dT%H%M}Z-PT0000H00M-temperature_at_screen_level.nc"),
    "refs": lambda: newest(6, 2, lambda t: f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/refs/prod/refs.{t:%Y%m%d}/{t:%H}/ensprod/refs.t{t:%H}z.mean.f01.conus.grib2.idx"),
    "gfswave": lambda: newest(6, 3, lambda t: f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{t:%Y%m%d}/{t:%H}/wave/gridded/gfswave.t{t:%H}z.global.0p25.f000.grib2.idx"),
    "gfssat": lambda: newest(6, 3, lambda t: f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{t:%Y%m%d}/{t:%H}/atmos/gfs.t{t:%H}z.goessimpgrb2.0p25.f000.idx"),
    "cfs": lambda: newest(24, 6, lambda t: f"https://noaa-cfs-pds.s3.amazonaws.com/cfs.{t:%Y%m%d}/00/monthly_grib_01/flxf.01.{t:%Y%m%d}00.{t.year + (t.month + 4) // 12}{(t.month + 4) % 12 + 1:02d}.avrg.grib.grb2.idx"),
    "reps": lambda: newest(6, 3, lambda t: _REPS.format(h="https://hpfx.collab.science.gc.ca", t=t)) or newest(6, 3, lambda t: _REPS.format(h="https://dd.weather.gc.ca", t=t)),
    "hrrr": lambda: newest(1, 1, lambda t: f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{t:%Y%m%d}/conus/hrrr.t{t:%H}z.wrfsfcf00.grib2.idx"),
    "rrfs": lambda: newest(6, 1, lambda t: f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.{t:%Y%m%d}/{t:%H}/rrfs.t{t:%H}z.2dfld.3km.f000.conus.grib2.idx"),
    "gfs": lambda: newest(6, 1, lambda t: f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{t:%Y%m%d}/{t:%H}/atmos/gfs.t{t:%H}z.pgrb2.0p25.f000.idx"),
    "gefs": lambda: newest(6, 1, lambda t: f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{t:%Y%m%d}/{t:%H}/atmos/pgrb2ap5/geavg.t{t:%H}z.pgrb2a.0p50.f000"),
    "ifs": lambda: newest(6, 1, lambda t: f"https://storage.googleapis.com/ecmwf-open-data/{t:%Y%m%d}/{t:%H}z/ifs/0p25/oper/{t:%Y%m%d%H}0000-0h-oper-fc.index"),
    "aifs": lambda: newest(6, 1, lambda t: f"https://storage.googleapis.com/ecmwf-open-data/{t:%Y%m%d}/{t:%H}z/aifs-single/0p25/oper/{t:%Y%m%d%H}0000-0h-oper-fc.index"),
    "gdps": lambda: newest(12, 1, lambda t: f"https://dd.weather.gc.ca/{t:%Y%m%d}/WXO-DD/model_gdps/15km/{t:%H}/000/{t:%Y%m%d}T{t:%H}Z_MSC_GDPS_AirTemp_AGL-2m_LatLon0.15_PT000H.grib2")
                    or newest(12, 1, lambda t: f"https://dd.weather.gc.ca/today/model_gdps/15km/{t:%H}/000/{t:%Y%m%d}T{t:%H}Z_MSC_GDPS_AirTemp_AGL-2m_LatLon0.15_PT000H.grib2"),
    "aigfs": lambda: newest(6, 1, lambda t: f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/aigfs.{t:%Y%m%d}/{t:%H}/model/atmos/grib2/aigfs.t{t:%H}z.sfc.f000.grib2.idx"),
    "eps": lambda: newest(6, 1, lambda t: f"https://storage.googleapis.com/ecmwf-open-data/{t:%Y%m%d}/{t:%H}z/ifs/0p25/enfo/{t:%Y%m%d%H}0000-0h-enfo-ef.index"),
    "aifsens": lambda: newest(6, 1, lambda t: f"https://storage.googleapis.com/ecmwf-open-data/{t:%Y%m%d}/{t:%H}z/aifs-ens/0p25/enfo/{t:%Y%m%d%H}0000-0h-enfo-pf.index"),
    "geps": lambda: newest(12, 1, lambda t: f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/naefs/prod/cmce.{t:%Y%m%d}/{t:%H}/pgrb2ap5/cmc_gec00.t{t:%H}z.pgrb2a.0p50.f000.idx"),
    "aigefs": lambda: newest(6, 1, lambda t: f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/aigefs.{t:%Y%m%d}/{t:%H}/mem000/model/atmos/grib2/aigefs.t{t:%H}z.pres.f000.grib2.idx"),
    "rgem": lambda: newest(6, 3, lambda t: f"https://dd.weather.gc.ca/{t:%Y%m%d}/WXO-DD/model_rdps/10km/{t:%H}/000/{t:%Y%m%d}T{t:%H}Z_MSC_RDPS_AirTemp_AGL-2m_RLatLon0.09_PT000H.grib2"),
    "nbm": lambda: newest(6, 2, lambda t: f"https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{t:%Y%m%d}/{t:%H}/core/blend.t{t:%H}z.core.f264.co.grib2.idx"),
    "gefsx": lambda: newest(24, 0, lambda t: f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{t:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f840"),   # day 35 is out about a day later
    "gfsplus": lambda: FINDERS["gfs"](), "ifsplus": lambda: FINDERS["ifs"](), "rrfsplus": lambda: FINDERS["rrfs"](),
    "icon": lambda: newest(6, 1, lambda t: f"https://opendata.dwd.de/weather/nwp/v1/m/icon/p/T_2M/r/{t:%Y-%m-%dT%H}%3A00/s/PT000H00M.grib2"),
}

# Ensembles are heavy (dozens of members per hour) and fill GitHub's 20 job slots; run them every other build
# (the :11 and :41 ones) so the single models, which people check as each hour lands, never wait behind them.
ENS = {"eps", "aifsens", "geps", "aigefs", "gefsx", "reps",       # (GEFS Extended: slow, one run a day, so it rides with them)
       "refs", "ukmo", "gfswave", "gfssat", "cfs", "hafsb", "gfsplus", "ifsplus", "rrfsplus"}                                  # the models added Dec 19 ride with them too, so the quick builds stay as quick as before
# (Builds started by the previous build are workflow_dispatch too, so this can't depend on how the build started:
# it used to, and every chained build ran all 26 ensemble jobs and crowded out the single models.)
if (dt.datetime.now(dt.timezone.utc).minute // 10) % 2:
    for m in ENS: MODELS.pop(m, None)
    print("ensembles skipped this build")
# Models the always-on server already has on R2 at their newest run are left to it (checked below, once the newest runs
# are known); if it stops or falls behind, GitHub draws them as before.
srv = {}
try:
    import r2read; hb = r2read.get_json("live/live.json")      # straight from storage: the public address now robot-checks GitHub
    age = (dt.datetime.utcnow() - dt.datetime.fromisoformat(hb["heartbeat"].rstrip("Z"))).total_seconds()
    if age < 900: srv = {m: v for m, v in (hb.get("runs") or {}).items() if isinstance(v, list)}
    print("server heartbeat", int(age), "s ago, has", srv)
except Exception as e: print("no server heartbeat:", type(e).__name__)
runs = {}
from concurrent.futures import ThreadPoolExecutor, wait
pool = ThreadPoolExecutor(len(MODELS))
futs = {m: pool.submit(FINDERS[m]) for m in MODELS}
wait(futs.values(), timeout=240)                      # one slow server must not hold up the whole build
for m, fu in futs.items():
    t = fu.result() if fu.done() and not fu.exception() else None
    if t: runs[m] = t.isoformat()
    else: print("no run found for", m, "(timed out)" if not fu.done() else "", flush=True)
pool.shutdown(wait=False, cancel_futures=True)
gh = {}                                               # how far GitHub's own copy of each run got
found = bool(runs)
GHE = {}
try:
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import r2read
    GHE = {e["id"]: e for e in (r2read.live_manifest() or {}).get("models", [])}
    gh = {k: (e.get("tag"), e.get("nh", 0)) for k, e in GHE.items()}
except Exception: pass
# A model whose newest run is already fully on the site (every hour, current map style) needs no machines this time.
# Leaving it out frees GitHub's 20 job slots, so the models still coming in start at once instead of queueing.
try: RV = int(re.search(r"^RENDER_VERSION\s*=\s*(\d+)", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "models.py")).read(), re.M).group(1))
except Exception: RV = None
for m in list(runs):
    e, t = GHE.get(m) or {}, dt.datetime.fromisoformat(runs[m]).strftime("%Y%m%d%H")
    ver = str(e.get("sig", "")).split("-")[0].lstrip("v")
    if RV and e.get("hp") and e.get("tag") == t and e.get("all_n") and e.get("nh", 0) >= e["all_n"] and ver == str(RV):
        print(m, t, "is complete on the site; no shards this build"); runs.pop(m)
# While the fast lane (lane.yml, lane-more.yml) is putting a model's newest run online, every region included, drawing it here as well
# would only slow both down. Once the lane is done (or silent for 12 minutes) the build draws its own lasting copy as before.
LANE_BUSY = []
for m in ("gfs", "ifs", "aigfs", "gdps"):
    try: ln = r2read.get_json(f"live/lane-{m}-v.json")
    except Exception: ln = None
    if not ln or m not in runs or ln.get("tag") != dt.datetime.fromisoformat(runs[m]).strftime("%Y%m%d%H"): continue
    age = (dt.datetime.utcnow() - dt.datetime.fromisoformat(ln["at"].rstrip("Z"))).total_seconds()
    if ln["nh"] < ln["all_n"] and age < 720: print("fast lane has", m, ln, "- left out of this build"); runs.pop(m); LANE_BUSY.append(m)
# "More maps" companions (gfsplus, ifsplus, rrfsplus: extra forecaster maps from the same files) must never slow the real maps down.
# They ride with the ensemble builds (ENS), start last (end of MODELS), use the short budget, are never drawn by the server
# or the fast lanes, and are drawn only once their parent's newest run is complete on the site (or its fast lane is done).
# If the parent is stuck for 9 hours they go ahead anyway. While any fast lane is busy with a new run they always wait.
PARENT = {"gfsplus": "gfs", "ifsplus": "ifs", "rrfsplus": "rrfs"}
for m, par in PARENT.items():
    if m not in runs: continue
    t = dt.datetime.fromisoformat(runs[m]).strftime("%Y%m%d%H"); e = GHE.get(par) or {}
    done = e.get("tag") == t and e.get("all_n") and e.get("nh", 0) >= e["all_n"]
    try: ln = r2read.get_json(f"live/lane-{par}-v.json")
    except Exception: ln = None
    if ln and ln.get("tag") == t and ln.get("all_n") and ln.get("nh", 0) >= ln["all_n"]: done = True
    old = (now - dt.datetime.fromisoformat(runs[m])).total_seconds() / 3600 > 9
    if not done and not old: print(m, "waits until", par, t, "is complete"); runs.pop(m)
    elif LANE_BUSY: print(m, "waits: a fast lane is drawing", LANE_BUSY); runs.pop(m, None)     # new GFS / Euro / AI GFS hours are landing: keep every machine free for them
# Models the server is keeping up with: it draws their big maps (North America, CONUS, hemisphere) within minutes,
# and GitHub's parallel machines draw only the state and regional close-ups, which take the server's 2 CPUs hours.
FAST = "na,conus"          # the hemisphere maps go to GitHub too: the server spends its 2 CPUs on the maps people open first
skip = {}
# (Measured Dec 19: the AI GFS is not all at once. f000 is posted 3 h 35 min after the run time and f384 36 minutes
# later, about one 6 h step every 35 seconds. The rule below still fits: it arrives far faster than the server draws.)
# Except: the AI GFS and the regular Euro release every hour at once, and the server gives the GFS first turn whenever a
# new GFS hour lands (it trickles in about one a minute), so for those two the server can sit an hour behind on the big
# maps. Until the server is within 4 hours of done, GitHub draws their big maps too (the site shows whichever copy has
# more hours of a map).
ALL_AT_ONCE = {"aigfs", "ifs"}
for m in list(runs):
    t = dt.datetime.fromisoformat(runs[m]).strftime("%Y%m%d%H")
    if m in srv and srv[m][0] >= t:
        alln = (GHE.get(m) or {}).get("all_n") or 0
        if m in ALL_AT_ONCE and srv[m][0] == t and alln and srv[m][1] < alln - 4:
            print("server has", m, srv[m], f"but is behind ({srv[m][1]}/{alln}) - GitHub draws the big maps too"); continue
        print("server has", m, srv[m], "- GitHub draws only states and regions"); skip[m] = FAST
if not found: raise SystemExit("no model runs found")
matrix = {"include": [{"model": m, "shard": i, "n": MODELS[m], "run": r, "skip": skip.get(m, "")} for m, r in runs.items() for i in range(MODELS[m])]}
print("runs", runs, flush=True)
out = os.environ.get("GITHUB_OUTPUT")
if out:
    # Europe always comes after the US (scripts/europe.py): tell its machines how many this build needs, so they stop if there
    # isn't room for both, and say whether Europe has anything to draw once this build's own maps are done.
    eu = False
    try:
        import europe
        europe.say_busy(len(matrix["include"])); eu = bool(europe.due())
    except Exception as e: print("europe:", type(e).__name__, str(e)[:100])
    with open(out, "a") as f: f.write(f"matrix={json.dumps(matrix)}\nruns={json.dumps(runs)}\neurope={str(eu).lower()}\n")

os._exit(0)   # do not wait for any HEAD request still hanging
