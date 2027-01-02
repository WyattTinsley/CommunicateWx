import hashlib, re, sys, os
"""Builds the whole site: CPC images, index charts, GFS maps -> site/data/manifest.json.
Every step is isolated: if one source fails, the rest still publish."""
import json, datetime as dt, pathlib, traceback, io
import requests, pandas as pd
import matplotlib.ticker
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data"; IMG = OUT / "img"; IMG.mkdir(parents=True, exist_ok=True)
CFG = json.loads((ROOT / "config.json").read_text())
HDR = {"User-Agent": "personal-weather-dashboard (GitHub Actions)"}
now = dt.datetime.now(dt.timezone.utc)
stamp = now.strftime("%Y-%m-%d %H:%M UTC")
# Version of the site's code = the time of the newest commit, not of this build. Open pages reload themselves when this
# changes (app.js verCheck) and the ?v= on scripts and styles uses it. It used to be the build time, so every build (about
# every 5 minutes) reloaded every open page and made browsers download the scripts again, though nothing had changed.
def _code_version():
    try:
        import subprocess
        t = int(subprocess.check_output(["git", "log", "-1", "--format=%ct"], cwd=str(ROOT), text=True, timeout=20).strip())
        return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y%m%d%H%M")
    except Exception as e:
        print("code version: using the build time (", type(e).__name__, ")"); return now.strftime("%Y%m%d%H%M")
def _code_hash():
    """Fingerprint of the pages, scripts and styles as they are in the repo (before this build adds ?v= or generated pages)."""
    try:
        import subprocess, hashlib
        names = [n for n in subprocess.check_output(["git", "ls-files", "site"], cwd=str(ROOT), text=True, timeout=20).split("\n") if n.endswith((".js", ".css", ".html"))]
        h = hashlib.md5()
        for n in sorted(names):
            h.update(n.encode()); h.update(subprocess.check_output(["git", "show", "HEAD:" + n], cwd=str(ROOT), timeout=20))
        return h.hexdigest()[:12] if names else ""
    except Exception as e:
        print("code fingerprint unavailable:", type(e).__name__); return ""
# A commit that does not touch the pages (a check script, the notes, the map-drawing code) keeps the version the site
# already has, so it does not reload anyone's page: the fingerprint and its version ride along in the manifest ("code").
CODE_H = _code_hash(); CODE_V = _code_version()
try:
    if CODE_H:
        import re; sys.path.insert(0, str(ROOT / "scripts")); import r2read as _r2
        _pc = ((_r2.live_manifest() or {}).get("code") or [None, None])
        if _pc[0] == CODE_H and re.fullmatch(r"\d{12}", str(_pc[1] or "")) and str(_pc[1]) <= CODE_V: CODE_V = str(_pc[1])
except Exception as e: print("code version: previous one unreadable (", type(e).__name__, ")")
print("site code version", CODE_V, CODE_H)
panels, errors, latest = [], [], {}

def get(url):
    r = requests.get(url, headers=HDR, timeout=60); r.raise_for_status(); return r

def add(group, title, frames, source="", tab=""):
    panels.append({"group": group, "title": title, "frames": frames, "source": source, "updated": stamp, "tab": tab})

def safe(name, fn, *a):
    try: fn(*a)
    except Exception as e:
        errors.append(f"{name}: {e}"); traceback.print_exc()

# 1) CPC images, copied so the page never depends on their servers at view time
def cpc_images():
    for i, p in enumerate(CFG["images"]):
        def one(p=p, i=i):
            ext = p["url"].rsplit(".", 1)[-1]
            f = f"cpc_{i}.{ext}"; (IMG / f).write_bytes(get(p["url"]).content)
            add(p["group"], p["title"], [{"label": "", "img": f"data/img/{f}"}], p["source"], p.get("tab", ""))
        safe(p["title"], one)

# 1b) CPC MJO composites: what each of the 8 MJO phases usually does to US temperature and precipitation,
#     one image per 3-month season. One card per variable; its slider steps through the seasons, starting at the current one.
MJO_SEASONS = ["JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ", "DJF"]
_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
def mjo_composites():
    base = "https://www.cpc.ncep.noaa.gov/products/precip/CWlink/MJO/Composites"
    now_i = (now.month - 2) % 12                                   # the season centred on this month (December -> NDJ)
    order = MJO_SEASONS[now_i:] + MJO_SEASONS[:now_i]
    for var, title in (("Temperature", "Temperature by MJO phase"), ("Precipitation", "Precipitation by MJO phase")):
        def one(var=var, title=title):
            frames = []
            for sea in order:
                i = MJO_SEASONS.index(sea)
                try:
                    r = get(f"{base}/{var}/{sea}/combined_image.png")
                    f = f"mjoc_{var[0].lower()}_{sea}.png"; (IMG / f).write_bytes(r.content)
                    lab = f"{sea}: {_MON[i]}–{_MON[(i + 2) % 12]}" + ("  (this season)" if sea == order[0] else "")
                    frames.append({"label": lab, "img": f"data/img/{f}"})
                except Exception as e:
                    print(f"MJO composite {var} {sea}: {e}")
            if frames: add("Tropics", title, frames, f"{base}/{var}/", "Phase Composites")
        safe(f"MJO {var.lower()} composites", one)

# 2) Index time series drawn from raw CPC text files

def oni_chart():
    def one():
        df = pd.read_csv(io.StringIO(get(CFG["oni_url"]).text), sep=r"\s+").tail(60)
        latest["oni"] = {"v": round(float(df.ANOM.iloc[-1]), 2), "s": f"{df.SEAS.iloc[-1]} {df.YR.iloc[-1]}"}
        fig, ax = plt.subplots(figsize=(8, 3.2), dpi=130)
        ax.bar(range(len(df)), df.ANOM, color=["#b5483a" if v >= .5 else "#2f6c8f" if v <= -.5 else "#999" for v in df.ANOM])
        ax.axhline(.5, ls="--", c="#b5483a", lw=.8); ax.axhline(-.5, ls="--", c="#2f6c8f", lw=.8)
        ax.set_xticks(range(0, len(df), 6)); ax.set_xticklabels([f"{r.SEAS} {r.YR}" for r in df.iloc[::6].itertuples()], fontsize=7)
        ax.set_title("Oceanic Niño Index (ONI), last 60 seasons", loc="left"); fig.tight_layout()
        fig.savefig(IMG / "oni.png"); plt.close(fig)
        add("ENSO", "ONI: El Niño / La Niña (observed)", [{"label": "", "img": "data/img/oni.png"}], CFG["oni_url"])
    safe("oni", one)

# 3) GFS maps rendered from NOAA open data (AWS), subset by GRIB index via Herbie
def gfs_maps():
    import cartopy.crs as ccrs, cartopy.feature as cf
    from herbie import Herbie
    run = None
    t = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=5)
    for k in range(6):
        cand = t.replace(hour=(t.hour // 6) * 6) - dt.timedelta(hours=6 * k)
        try:
            H = Herbie(cand.replace(tzinfo=None), model="gfs", product="pgrb2.1p00", fxx=0, verbose=False)
            if H.grib: run = cand; break
        except Exception: pass
    if run is None: raise RuntimeError("no recent GFS run found")
    tag = run.strftime("%Y-%m-%d %HZ")
    st = []
    for f in CFG["gfs_hours"]:
        H = Herbie(run.replace(tzinfo=None), model="gfs", product="pgrb2.1p00", fxx=f, verbose=False)
        valid = (run + dt.timedelta(hours=f)).strftime("%a %d %b %HZ")
        s = H.xarray(":HGT:10 mb").gh / 10
        fig = plt.figure(figsize=(7, 7), dpi=110)
        ax = fig.add_subplot(1, 1, 1, projection=ccrs.NorthPolarStereo()); ax.set_extent([-180, 180, 20, 90], ccrs.PlateCarree())
        ax.add_feature(cf.COASTLINE, lw=.5)
        c = ax.contourf(s.longitude, s.latitude, s, levels=range(2600, 3200, 20), cmap="viridis", extend="both", transform=ccrs.PlateCarree())
        fig.colorbar(c, shrink=.7, label="10 mb height (dam)"); ax.set_title(f"GFS {tag} +{f}h  valid {valid}\n10 mb height (dam)", fontsize=10)
        fn = f"gfs_z10_{f:03d}.png"; fig.savefig(IMG / fn, bbox_inches="tight"); plt.close(fig)
        st.append({"label": f"+{f}h  {valid}", "img": f"data/img/{fn}"})
    add("Stratosphere", f"GFS 10 mb height: polar vortex (run {tag})", st, "https://registry.opendata.aws/noaa-gfs-bdp-pds/")

IDX = [("ao", "z1000"), ("nao", "z500"), ("pna", "z500"), ("aao", "z700")]
RUN_COLORS = ["#e8741a", "#b5121b", "#0a8a3a", "#7fd13b", "#1aa6a6", "#3b78e7", "#7b3fc4", "#6b6b6b"]
CSV = "https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.{n}.{m}.{lv}.120days.csv"
def tele_forecasts():
    import matplotlib.dates as mdates
    fm = matplotlib.ticker.FuncFormatter(lambda x, _: mdates.num2date(x).strftime("%d%b").upper())
    def style(ax, title, lines, ylim, xlim):
        ax.axhline(0, color="k", lw=2); ax.set_ylim(-ylim, ylim); ax.set_xlim(*xlim)
        ax.xaxis.set_major_locator(mdates.DayLocator(interval=5)); ax.xaxis.set_major_formatter(fm)
        ax.grid(True, color="#999", alpha=.5, lw=.6); ax.tick_params(labelsize=8)
        ax.set_title(title, loc="left", fontsize=15, fontweight="bold")
        ax.text(.01, .97, "\n".join(lines), transform=ax.transAxes, va="top", fontsize=9, color="#1f4fd8")
        ax.text(1, 1.02, "CommunicateWeather", transform=ax.transAxes, ha="right", fontsize=8)
    for n, lv in IDX:
        def one(n=n, lv=lv):
            N, col = n.upper(), f"{n}_index"
            rd = lambda m: pd.read_csv(io.StringIO(get(CSV.format(n=n, m=m, lv=lv)).text), parse_dates=["time", "valid_time"])
            g, e = rd("gfs"), rd("gefs")
            an = g[g.lead == 0].sort_values("valid_time").tail(60)
            latest[n] = {"v": round(float(an[col].iloc[-1]), 2), "d": str(an.valid_time.iloc[-1].date())}
            inits = sorted(g.time.unique())[-8:]; last = pd.Timestamp(inits[-1])
            end = last + pd.Timedelta(days=16); xlim = (an.valid_time.iloc[0], end)
            # GFS deterministic: analyzed + last 8 runs
            fig, ax = plt.subplots(figsize=(9, 4.6), dpi=130)
            ax.plot(an.valid_time, an[col], color="#1f4fd8", lw=2.6)
            for i, t in enumerate(inits):
                r = g[g.time == t].sort_values("lead"); c = RUN_COLORS[i]
                if i < len(inits) - 1:
                    ax.plot(r.valid_time, r[col], color=c, lw=1, marker="o", ms=3.5, mfc="none", label=pd.Timestamp(t).strftime("%Y%m%d") + "00")
                else:
                    ax.plot(r.valid_time, r[col], color="k", lw=1.4, marker="o", ms=8, mfc="white", mec="k", label=pd.Timestamp(t).strftime("%Y%m%d") + "00 (latest)")
            lim = max(3.0, float(g[col].abs().max()) + .5)
            style(ax, f"GFS Deterministic {N} Forecast", [f"Analyzed {N}: blue line", "Last 8 GFS forecasts", f"Updated for {last:%Y%m%d}00Z"], lim, xlim)
            ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8, frameon=False); fig.tight_layout(rect=[0, 0, 1, 1])
            fa = f"tele_{n}_gfs.png"; fig.savefig(IMG / fa); plt.close(fig)
            add("Teleconnections", f"{N} GFS deterministic forecast: last 8 runs", [{"label": "", "img": f"data/img/{fa}"}], CSV.format(n=n, m="gfs", lv=lv))
            # GEFS ensemble: members + mean + spread
            sub = e[e.time == e.time.max()].sort_values(["member", "lead"]); t0 = pd.Timestamp(e.time.max())
            fig, ax = plt.subplots(figsize=(9, 4.6), dpi=130)
            ax.plot(an.valid_time, an[col], color="#1f4fd8", lw=2.6)
            for m, r in sub.groupby("member"):
                ax.plot(r.valid_time, r[col], color="#8a8a8a", lw=.8, marker="o", ms=2.5, mfc="none", alpha=.85)
            st = sub.groupby("lead").agg(v=("valid_time", "first"), mu=(col, "mean"), sd=(col, "std")).reset_index()
            ax.fill_between(st.v, st.mu - st.sd, st.mu + st.sd, color="#ffd400", alpha=.55, lw=0)
            ax.plot(st.v, st.mu, color="k", lw=2, marker="o", ms=7, mfc="white", mec="k")
            lim2 = max(3.0, float(max(an[col].abs().max(), sub[col].abs().max())) + .5)
            style(ax, f"GEFS Ensemble {N} Forecast", [f"Analyzed {N}: blue line", f"{sub.member.nunique()} GEFS members (gray), mean (black), spread (yellow)", f"Updated for {t0:%Y%m%d}00Z"], lim2, (an.valid_time.iloc[0], t0 + pd.Timedelta(days=16)))
            fig.tight_layout(); fb = f"tele_{n}_gefs.png"; fig.savefig(IMG / fb); plt.close(fig)
            add("Teleconnections", f"{N} GEFS ensemble forecast", [{"label": "", "img": f"data/img/{fb}"}], CSV.format(n=n, m="gefs", lv=lv))
        safe(f"{n} forecast charts", one)

MODELS = []
def publish_ens(mid, entry, old):
    """Ensemble meteogram JSON goes to R2 with the map bundles (packs/ens/...), never into the Pages site.
    Keep the tags of the last few runs so the site can draw multi-run trends."""
    import shutil
    src = OUT / "ens" / mid
    em = entry.get("ensmeteo")
    if not em or not src.exists():
        if old and old.get("ensmeteo"): entry["ensmeteo"] = old["ensmeteo"]
        return
    dst = ROOT / "packs" / "ens" / mid; dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(dst, ignore_errors=True); shutil.move(str(src), str(dst))
    prev = (old or {}).get("ensmeteo") or {}
    em["runs"] = [em["tag"]] + [t for t in prev.get("runs", [prev.get("tag")] if prev.get("tag") else []) if t and t != em["tag"]][:3]
    for t in prev.get("runs", []):
        if t not in em["runs"]: DELETE.append(f"ens/{mid}/{t}/")

DELETE = []                                                  # R2 prefixes to remove once the new site is live
KEEP_RUNS = 4                                                # older runs kept on R2 besides the newest

def publish_meteo_runs(mid, tag, entry, old):
    """Airport meteogram JSON also goes to R2 per run (meteo/{model}/{run}/), and the last four runs are kept so the
    site can draw multi-run trends. Uploaded only every 12 new hours or when the run is complete, to save R2 writes."""
    import shutil
    prev = list((old or {}).get("mruns") or [])
    entry["mruns"] = [tag] + [t for t in prev if t != tag][:3]
    for t in prev:
        if t not in entry["mruns"]: DELETE.append(f"meteo/{mid}/{t}/")
    src = OUT / "meteo" / mid
    done_n = (old or {}).get("m_n", 0) if (old or {}).get("tag") == tag else 0
    entry["m_n"] = done_n
    if not (entry.get("meteo") or entry.get("hourly")) or not src.exists(): return
    if entry["nh"] >= entry["all_n"] and done_n < entry["nh"]:          # once per run, when it is complete (R2 writes cost money past the free tier)
        dst = ROOT / "packs" / "meteo" / mid / tag; shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst)
        entry["m_n"] = entry["nh"]
    # A complete run's airport data lives on R2 (uploaded above). Point the site there: once the run is complete the
    # build skips the model, so the copy inside the Pages site (data/meteo/...) is no longer rebuilt.
    if entry.get("m_n", 0) >= entry.get("nh", 1) and not str(entry.get("mbase", "")).startswith("http"):
        pub = (os.environ.get("R2_PUBLIC_URL") or "https://maps.communicatewx.com").rstrip("/")
        entry["mbase"] = f"{pub}/meteo/{mid}/{tag}"

def ens_due(entry, old):
    """Ensemble airport JSON is ~300 files per model, so publish it only for a new run, every +24 hours, or at the end."""
    em, om = entry.get("ensmeteo"), (old or {}).get("ensmeteo")
    if not em: return False
    full = entry.get("all_n", 10 ** 6)
    if not om or om.get("tag") != em.get("tag"): return em.get("hours", 0) >= .4 * full or em.get("hours", 0) >= full
    return em.get("hours", 0) >= full > om.get("hours", 0)

AP = {}                                                       # airport list per state, stored once (models list only state codes)
def _shrink(models_):
    """Each model's meteo/hourly index used to repeat all ~3,600 airports (the manifest grew to 4 MB); keep one copy."""
    for m in models_:
        for k in ("meteo", "hourly"):
            v = m.get(k)
            if isinstance(v, list) and v and isinstance(v[0], dict):
                for x in v: AP[x["st"]] = {"name": x["name"], "airports": x["airports"]}
                m[k] = [x["st"] for x in v]
    return models_

def models_step():
    """Manifest entries for every model. Each forecast hour is published as soon as it is drawn (one file per hour on R2)."""
    sys.path.insert(0, str(ROOT / "scripts")); import models, pack, requests
    runs = json.loads(os.environ.get("RUNS") or "{}")
    base = (os.environ.get("R2_PUBLIC_URL") or "").rstrip("/")
    live = {}
    try:                                                     # what the site is showing right now
        import r2read; LM = r2read.live_manifest()
        if LM: live = {m["id"]: m for m in LM.get("models", [])}; AP.update(LM.get("ap") or {})
        else: errors.append("could not read the live model list")
    except Exception as e: print("live manifest:", e)
    def one_model(mid, iso):
        S = models.SOURCES[mid]; run = dt.datetime.fromisoformat(iso); tag = f"{run:%Y%m%d%H}"; models.use_run(S, run)
        entry, notes = models.assemble(mid, OUT / "models", run, ROOT / "mcache", S.hours)
        old = live.get(mid)
        for n in notes[:12]: errors.append(f"{mid} map: " + n)
        _ver = lambda e: int(str((e or {}).get("sig", "v0")).split("-")[0].lstrip("v") or 0)
        if old and _ver(old) > _ver(entry):                    # a newer build already published newer styling: never go back
            print(f"{mid}: live entry is from newer code (v{_ver(old)} > v{_ver(entry)}); keeping it"); MODELS.append(old); return
        if not base:
            if entry["params"]: MODELS.append(entry)
            return
        prev = None
        if old and old.get("hp") and old.get("tag") == tag:
            try:
                import r2read; prev = r2read.get_json(f"{old['base']}/h/{mid}/{tag}/index.json")   # straight from storage (no robot check)
            except Exception as e: print(f"{mid}: live index: {e}")
        if old and old.get("hp") and old.get("tag") == tag and prev is None:
            print(f"{mid}: could not read the live index; keeping the live entry"); MODELS.append(old); return
        if not old:   # not in the site's list (it can get damaged): the hours already published are still in storage
            try:
                import r2read; prev = r2read.get_json(f"h/{mid}/{tag}/index.json")
                if prev: print(f"{mid}: not in the live list; read {len(prev.get('h', {}))} published hours from storage")
            except Exception as e: print(f"{mid}: storage index: {e}")
        index, written, replaced = pack.build_hour_packs(entry, ROOT / "mcache" / "frames", ROOT / "packs", tag, prev)
        DELETE.extend(f"h/{mid}/{tag}/{n}.pk" for n in replaced)
        if not index["h"]:
            print(f"{mid}: nothing drawn yet for {tag}")
            if old and (old.get("hp") or old.get("pack")): MODELS.append(old)
            return
        pack.regions_from_index(entry, index)
        d = ROOT / "packs" / "h" / mid / tag; d.mkdir(parents=True, exist_ok=True)
        if written or prev is None: (d / "index.json").write_text(json.dumps(index, separators=(",", ":")))
        hrs = sorted(int(h) for h in index["h"])
        entry.update(base=base, hp=True, tag=tag, nh=len(hrs), all=list(S.hours), all_n=len(S.hours),
                     v=f"{tag}-{len(hrs)}-{hashlib.md5(json.dumps(index['h'], sort_keys=True).encode()).hexdigest()[:6]}")
        print(f"{mid} {tag}: {len(written)} new hours published, {len(hrs)}/{len(S.hours)} live")
        publish_meteo_runs(mid, tag, entry, old)
        if entry.get("ensmeteo") and ens_due(entry, old): publish_ens(mid, entry, old)
        elif old and old.get("ensmeteo"): entry["ensmeteo"] = old["ensmeteo"]
        else: entry.pop("ensmeteo", None)
        # Keep the last KEEP_RUNS runs' maps so people can step back through them (the Run menu on the Models page).
        prev = [p for p in (old or {}).get("prev", []) if p.get("tag") != tag]
        if old and old.get("hp") and old.get("tag") and old["tag"] != tag:
            prev = [{k: old.get(k) for k in ("tag", "run", "init", "v", "nh", "base")}] + prev
            DELETE.append(f"acc/{mid}/{old['tag']}/")                  # running-total records only matter for the newest run
        kh = getattr(S, "keep_hours", None)                   # HRRR runs every hour: keep the last 12 hours of runs instead of 4
        age = lambda t: (run - dt.datetime.strptime(t, "%Y%m%d%H")).total_seconds() / 3600
        keep = [p for p in prev if age(p["tag"]) <= kh] if kh else prev[:getattr(S, "keep_runs", KEEP_RUNS)]
        for p in prev:
            if p not in keep: DELETE.append(f"h/{mid}/{p['tag']}/")
        entry["prev"] = keep
        import change
        if mid in change.MODELS and old and old.get("tag") != tag: DELETE.extend(change.prefix(mid, p["tag"]) for p in prev[change.KEEP - 1:change.KEEP])     # records for the change maps
        if old and old.get("pack") and not old.get("hp"): DELETE.append(f"{mid}/")                                    # old one-file-per-map layout
        MODELS.append(entry)
    for mid, iso in runs.items():
        n0 = len(MODELS)
        try: one_model(mid, iso)
        except Exception as e:                                # one model's trouble must never empty the whole list
            import traceback; traceback.print_exc()
            errors.append(f"{mid} map: build failed ({type(e).__name__}: {str(e)[:80]}); kept what was live")
            del MODELS[n0:]
            if live.get(mid): MODELS.append(live[mid])
    for mid, old in live.items():                            # a model this build could not find a run for stays as it was
        if mid not in runs and (old.get("pack") or old.get("hp")) and mid in models.SOURCES:
            ex = getattr(models.SOURCES[mid], "expire_hours", None)          # the hurricane model: no new run for this long means the storm is over
            try: age = (dt.datetime.utcnow() - dt.datetime.fromisoformat(old["run"])).total_seconds() / 3600 if ex else 0
            except Exception: age = 0
            if ex and age > ex:
                print(f"{mid}: last run was {age:.0f} h ago and there is no newer one; taking it off the site"); DELETE.append(f"h/{mid}/"); continue
            print(f"{mid}: no run found this time; keeping live entry")
            if (old.get("meteo") or old.get("hourly")) and old.get("m_n", 0) >= old.get("nh", 1) and not str(old.get("mbase", "")).startswith("http") and old.get("tag"):
                old["mbase"] = f"{(os.environ.get('R2_PUBLIC_URL') or 'https://maps.communicatewx.com').rstrip('/')}/meteo/{mid}/{old['tag']}"
            MODELS.append(old)
    if base:
        for m in MODELS:
            if m.get("pack") or m.get("hp"): m["base"] = base
    (ROOT / "r2_delete.txt").write_text("".join(p + "\n" for p in DELETE))

for name, fn in [("cpc images", cpc_images), ("mjo composites", mjo_composites), ("oni", oni_chart), ("tele forecasts", tele_forecasts), ("gfs strat", gfs_maps), ("model maps", models_step)]:
    safe(name, fn)
import shutil as _sh; _sh.rmtree(OUT / "ens", ignore_errors=True)   # ensemble JSON lives on R2 only
(OUT / "live.json").write_text(json.dumps({"generated": stamp, "app": CODE_V, "v": {m["id"]: m.get("v", "") for m in MODELS}}, separators=(",", ":")))
_shrink(MODELS)
try:
    sys.path.insert(0, str(ROOT / "scripts")); import models
    KEYS = models.color_keys(); STYLE = models.RENDER_VERSION          # the colours the keys belong to
except Exception as e: KEYS = {}; STYLE = None; print("colour keys failed:", e)
try:                                                          # observed snowfall, in the model snowfall colours
    import obs_snow; obs_snow.draw(str(OUT))
except Exception as e: print("observed snow:", type(e).__name__, str(e)[:120])
try:                                                          # active hurricanes for the Outlooks page (NHC sends no CORS header)
    r = requests.get("https://www.nhc.noaa.gov/CurrentStorms.json", timeout=20); r.raise_for_status(); (OUT / "tropics.json").write_text(r.text)
except Exception as e:
    print("tropics:", e)
    if not (OUT / "tropics.json").exists(): (OUT / "tropics.json").write_text('{"activeStorms":[]}')
# NWS outlooks as small shapes, so the Outlooks page can say what each one means for one town (point-in-polygon in the browser)
def _simplify(pts, tol=0.04):                                  # Douglas-Peucker; ~4 km is plenty for "is my town inside"
    if len(pts) < 5: return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True; stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop(); (ax, ay), (bx, by) = pts[a], pts[b]; dx, dy = bx - ax, by - ay; L = (dx * dx + dy * dy) ** .5 or 1e-9
        i, dm = 0, 0.0
        for k in range(a + 1, b):
            # a closed shape starts and ends on the same point, so its first cut measures plain distance from there; the line formula
            # gave 0 for every point, which threw away every shape bigger than a sliver ("No storms expected" for every town)
            d = abs(dy * (pts[k][0] - ax) - dx * (pts[k][1] - ay)) / L if L > 1e-6 else ((pts[k][0] - ax) ** 2 + (pts[k][1] - ay) ** 2) ** .5
            if d > dm: i, dm = k, d
        if dm > tol: keep[i] = True; stack += [(a, i), (i, b)]
    return [q for q, k in zip(pts, keep) if k]
def _rings(g):
    if not g: return []
    polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []
    out = []
    for poly in polys:
        for ring in poly:
            r = _simplify([[round(x, 2), round(y, 2)] for x, y, *_ in ring])
            xs, ys = [q[0] for q in r], [q[1] for q in r]
            if len(r) >= 4 and (max(xs) - min(xs)) + (max(ys) - min(ys)) > 0.1: out.append(r)   # tiny slivers can't change a town's answer
    return out
def outlook_shapes():
    out = {"at": now.strftime("%Y-%m-%dT%H:%MZ")}
    for d in (1, 2, 3):
        try:
            j = get(f"https://www.spc.noaa.gov/products/outlook/day{d}otlk_cat.lyr.geojson").json()
            out[f"spc{d}"] = [{"k": f["properties"].get("LABEL"), "n": f["properties"].get("LABEL2"), "c": f["properties"].get("fill"), "r": _rings(f["geometry"])} for f in j["features"] if f.get("geometry")]
        except Exception as e: print("spc", d, e)
        try:                                                      # fire weather: wind and dry air areas, and dry thunderstorm areas (days 1 and 2)
            fw = []
            for u in ([f"fire_wx/day{d}fw_windrh", f"fire_wx/day{d}fw_dryt"] if d < 3 else ["exper/fire_wx/day3fw_windrhcat"]):
                j = get(f"https://www.spc.noaa.gov/products/{u}.lyr.geojson").json()
                fw += [{"k": f["properties"].get("LABEL"), "n": f["properties"].get("LABEL2"), "r": _rings(f["geometry"])} for f in j["features"] if f.get("geometry") and f["properties"].get("DN")]
            out[f"fire{d}"] = fw
        except Exception as e: print("fire", d, e)
        try:
            j = get(f"https://www.wpc.ncep.noaa.gov/exper/eromap/geojson/Day{d}_Latest.geojson").json()
            out[f"ero{d}"] = [{"k": f["properties"].get("OUTLOOK"), "r": _rings(f["geometry"])} for f in j["features"] if f.get("geometry") and f["geometry"]["type"] != "Point"]
        except Exception as e: print("ero", d, e)
    for svc, key in (("cpc_6_10_day_outlk", "c610"), ("cpc_8_14_day_outlk", "c814")):
        for lay, var in ((0, "t"), (1, "p")):
            try:
                j = get(f"https://mapservices.weather.noaa.gov/vector/rest/services/outlooks/{svc}/MapServer/{lay}/query?where=1%3D1&outFields=cat,prob,start_date,end_date&maxAllowableOffset=0.05&geometryPrecision=2&f=geojson").json()
                out[key + var] = [{"k": f["properties"].get("cat"), "p": f["properties"].get("prob"), "s": f["properties"].get("start_date"), "e": f["properties"].get("end_date"), "r": _rings(f["geometry"])} for f in j["features"] if f.get("geometry")]
            except Exception as e: print("cpc", key, var, e)
    print("outlook shapes by product (KB):", {k: len(json.dumps(v, separators=(",", ":"))) // 1024 for k, v in out.items() if k != "at"})
    (OUT / "ol.json").write_text(json.dumps(out, separators=(",", ":")))
    print("outlook shapes:", (OUT / "ol.json").stat().st_size // 1024, "KB")
try: outlook_shapes()
except Exception as e: print("outlook shapes:", e)
try:                                                          # hurricane model tracks for the Tropical page (NHC ATCF a-decks)
    sys.path.insert(0, str(ROOT / "scripts")); import tracks as _tracks
    print("hurricane tracks:", _tracks.write_all(OUT / "tracks", json.loads((OUT / "tropics.json").read_text())))
except Exception as e: print("hurricane tracks:", type(e).__name__, str(e)[:120])
# Watches, warnings and advisories issued by county or zone (winter storms, floods, tornado/severe watches...).
# IEM's feed has the shapes but is ~4 MB, so it is slimmed here once per build for the radar's alert layer:
# marine zones dropped, each event's counties merged into one feature, coordinates rounded.
def keep_feed(name, txt=None, hours=6):
    """Station and alert feeds from IEM: save each good copy to storage, and when IEM is down reuse the last one if it is
    recent. Pages show its time. Returns True if a saved copy was used."""
    if txt is not None:
        (ROOT / "packs" / "site").mkdir(parents=True, exist_ok=True); (ROOT / "packs" / "site" / name).write_text(txt); return False
    try:
        sys.path.insert(0, str(ROOT / "scripts")); import r2read
        j = r2read.get_json(f"site/{name}") or {}; s = j.get("t") or j.get("at") or ""
        at = dt.datetime.strptime(s[:16].replace("T", " "), "%Y-%m-%d %H:%M")
        if (now.replace(tzinfo=None) - at).total_seconds() < hours * 3600:
            (OUT / name).write_text(json.dumps(j, separators=(",", ":"))); print(f"{name}: IEM is down, using the copy from {s}"); return True
    except Exception as e: print(f"{name}: no saved copy:", type(e).__name__, str(e)[:100])
    return False
# Today's normal and record temperatures at the ~600 towns with a daily climate report, for the Right now card. Last year's reports
# for the same dates have every normal and record in them (this year's come out only after the day is under way); last year's own
# high or low counts too, in case it set the record. Made once a day, saved copy reused by the day's other builds.
def station_name(n):
    """Iowa State's all-caps station names, as people write them: no "(Awos)", "McAllen" not "Mcallen", "Air Force Base" short as AFB."""
    n = re.sub(r"\s*\(was \w+\)|\s*\((asos|awos|amos|aw|aut|amo|ramos|cdot|gom)\b\)?|\s+(awos|asos)$", "", (n or "").replace("_", " "), flags=re.I)
    n = re.sub(r"[A-Za-z']+", lambda m: m[0].capitalize(), n).strip(" -/")
    n = re.sub(r"\bMc ?([a-z]|(?<= )[A-Z])", lambda m: "Mc" + m[1].upper(), n)
    n = re.sub(r"\b(Afb|Nas|Mcas|McAs|Af|Ii|Iii|Usaf|Aaf|Ang|Mcaf|McAf)\b", lambda m: m[0].upper(), n)
    for a, b in (("Intl|Intnl|Internatio", "International"), ("Arpt|Airpor|Apt|Ap", "Airport"), ("Rgnl", "Regional"), ("Muni", "Municipal"), ("Fld", "Field"), ("Cnty", "County"), ("Ohare|O Hare", "O'Hare")):
        n = re.sub(rf"\b({a})\b\.?", b, n)
    return re.sub(r" {2,}", " ", n)

def climate():
    day = now.strftime("%Y-%m-%d")
    try:
        sys.path.insert(0, str(ROOT / "scripts")); import r2read
        j = r2read.get_json("site/clim.json") or {}
        if j.get("at") == day: (OUT / "clim.json").write_text(json.dumps(j, separators=(",", ":"))); return
    except Exception as e: print("clim.json: no saved copy:", type(e).__name__, str(e)[:100])
    days, st = [], {}; I = lambda v: v if isinstance(v, int) else None
    for k in (-1, 0, 1):
        d = now + dt.timedelta(days=k); days.append(d.strftime("%m-%d"))
        ly = f"{d.year - 1}-{d.strftime('%m-%d')}" if d.strftime("%m-%d") != "02-29" else f"{d.year - 1}-02-28"
        for f in get(f"https://iem.weather.im/geojson/cli.py?dt={ly}").json()["features"]:
            p = f["properties"]; nh, nl, rh, rl, hi, lo = (I(p.get(x)) for x in ("high_normal", "low_normal", "high_record", "low_record", "high", "low"))
            if nh is None or nl is None: continue
            ry, wy = ((p.get(x) or [None])[-1] for x in ("high_record_years", "low_record_years"))
            if rh is not None and hi is not None and hi >= rh: rh, ry = hi, d.year - 1
            if rl is not None and lo is not None and lo <= rl: rl, wy = lo, d.year - 1
            s = st.setdefault(p["station"], [station_name(p["name"]), round(p["lat"], 3), round(p["lon"], 3), [None] * 3]); s[3][k + 1] = [nh, nl, rh, ry, rl, wy]
    if len(st) < 200: raise RuntimeError(f"only {len(st)} climate stations")
    keep_feed("clim.json", json.dumps({"at": day, "days": days, "st": list(st.values())}, separators=(",", ":")))
    (OUT / "clim.json").write_text((ROOT / "packs" / "site" / "clim.json").read_text()); print("climate normals:", len(st), "towns")
# Normal high, low, rain and snow for yesterday to two weeks out, at the same towns, for the phone app's week (ios/week.js).
# Its own file, so a slow night at IEM can't cost the Right now card its numbers.
def normals14():
    day = now.strftime("%Y-%m-%d")
    try:
        sys.path.insert(0, str(ROOT / "scripts")); import r2read
        j = r2read.get_json("site/norm14.json") or {}
        if j.get("at") == day: (OUT / "norm14.json").write_text(json.dumps(j, separators=(",", ":"))); return
    except Exception as e: print("norm14.json: no saved copy:", type(e).__name__, str(e)[:100])
    N, days, st = 17, [], {}; num = lambda v: v if isinstance(v, (int, float)) else 0 if v == "T" else None
    for k in range(N):
        d = now + dt.timedelta(days=k - 1); days.append(d.strftime("%Y-%m-%d"))
        ly = f"{d.year - 1}-{d.strftime('%m-%d')}" if d.strftime("%m-%d") != "02-29" else f"{d.year - 1}-02-28"
        for f in get(f"https://iem.weather.im/geojson/cli.py?dt={ly}").json()["features"]:
            p = f["properties"]; v = [num(p.get(x)) for x in ("high_normal", "low_normal", "precip_normal", "snow_normal")]
            if any(x is not None for x in v):
                st.setdefault(p["station"], [station_name(p["name"]), round(p["lat"], 2), round(p["lon"], 2), [[None] * 4 for _ in range(N)]])[3][k] = v
    if len(st) < 200: raise RuntimeError(f"only {len(st)} climate stations")
    for s in st.values():                                     # a day with no report takes the closest day's normal, up to 3 days away
        have = [list(v) for v in s[3]]
        for k in range(N):
            for i in range(4):
                if have[k][i] is None:
                    near = [q for q in sorted(range(N), key=lambda q: abs(q - k)) if have[q][i] is not None and abs(q - k) <= 3]
                    if near: s[3][k][i] = have[near[0]][i]
    keep_feed("norm14.json", json.dumps({"at": day, "days": days, "st": list(st.values())}, separators=(",", ":")))
    (OUT / "norm14.json").write_text((ROOT / "packs" / "site" / "norm14.json").read_text()); print("two weeks of normals:", len(st), "towns")
def air():
    """AirNow's newest readings and forecasts for about 850 areas, for the app: [name, lat, lon, hour (epoch), [[day, AQI, category], ...], AQI, what]."""
    r = requests.get("https://s3-us-west-1.amazonaws.com//files.airnowtech.org/airnow/today/reportingarea.dat", timeout=60); r.raise_for_status(); A = {}
    H = {"EST": 5, "EDT": 4, "CST": 6, "CDT": 5, "MST": 7, "MDT": 6, "PST": 8, "PDT": 7, "AKST": 9, "AKDT": 8, "AKS": 9, "AKD": 8, "HST": 10, "AST": 4, "ADT": 3}; WHAT = {"PM2.5": "p", "OZONE": "o", "PM10": "d", "NO2": "n", "CO": "c"}; CAT = ["Good", "Moderate", "Unhealthy for Sensitive Groups", "Unhealthy", "Very Unhealthy", "Hazardous"]
    for x in (l.split("|") for l in r.content.decode("latin-1").splitlines()):
        if len(x) < 14 or x[5] not in "OF" or x[6] != "Y" or not x[9] or x[11] not in WHAT: continue      # Y: the pollutant that sets the area's number
        a = A.setdefault((x[7], x[8]), [x[7], round(float(x[9]), 2), round(float(x[10]), 2), 0, [], None, None]); v = int(x[12]) if x[12].isdigit() else None; d = dt.datetime.strptime(x[1], "%m/%d/%y")
        if x[5] == "F": a[4].append([d.strftime("%Y-%m-%d"), v, CAT.index(x[13]) + 1 if x[13] in CAT else 0])
        elif v is not None and x[3] in H: a[3] = int((d.replace(tzinfo=dt.timezone.utc) + dt.timedelta(hours=int(x[2].split(":")[0]) + H[x[3]])).timestamp()); a[5:] = [v, WHAT[x[11]]]
    L = [a for a in A.values() if a[3] or any(f[1] is not None or f[2] for f in a[4])]
    if len(L) < 200: raise RuntimeError(f"only {len(L)} areas")
    for a in L: a[4] = sorted(f for f in a[4] if f[1] is not None or f[2])[:6]
    txt = json.dumps({"at": now.strftime("%Y-%m-%dT%H:%MZ"), "a": L}, separators=(",", ":")); (OUT / "air.json").write_text(txt); keep_feed("air.json", txt); print("air quality:", len(L), "areas")
MARINE = {"SC", "GL", "SE", "SR", "HF", "MH", "UP", "BW", "SI", "LO", "MF", "MS", "RB", "SW"}
try: climate()
except Exception as e: print("climate normals:", type(e).__name__, str(e)[:120])
try: normals14()
except Exception as e: print("two weeks of normals:", type(e).__name__, str(e)[:120])
try: air()
except Exception as e: print("air quality:", type(e).__name__, str(e)[:120]); keep_feed("air.json")
try:                                                           # the app's forecast report card
    sys.path.insert(0, str(ROOT / "scripts")); import r2read, report
    t = report.make(get, r2read.get_json, keep_feed, now)
    if t: (OUT / "report.json").write_text(t)
    print("report card:", "made" if t else "not enough days yet")
except Exception as e: print("report card:", type(e).__name__, str(e)[:120])
try:
    import requests
    r = requests.get("https://iem.weather.im/api/1/vtec/county_zone.geojson", timeout=60); r.raise_for_status()
    ev, raw = {}, []
    def rnd(c, d, tol=0.0):                                  # round a ring/polygon, drop repeated and too-close points
        if isinstance(c[0][0], list): return [q for q in (rnd(x, d, tol) for x in c) if q]
        out = []
        for x, y in c:
            pt = [round(x, d), round(y, d)]
            if not out or (pt != out[-1] and (tol == 0 or abs(pt[0] - out[-1][0]) + abs(pt[1] - out[-1][1]) >= tol)): out.append(pt)
        if len(out) >= 3 and out[-1] != out[0]: out.append(out[0])
        return out if len(out) >= 4 else []
    for f in r.json().get("features", []):
        p, g = f.get("properties") or {}, f.get("geometry")
        if not g or p.get("phenomena") in MARINE or p.get("significance") not in ("W", "A", "Y"): continue
        ugc = p.get("ugc") or ""
        if not ugc[:2].isalpha() or ugc[:2] in ("AM", "AN", "GM", "PZ", "PK", "PH", "PM", "PS", "LM", "LS", "LH", "LE", "LO", "LC", "SL"): continue
        k = (p.get("wfo"), p.get("ph_sig"), p.get("eventid"))
        e = ev.setdefault(k, {"type": "Feature", "properties": {"e": p.get("event_label"), "c": p.get("nws_color"), "ps": p.get("ph_sig"),
                                                                "wfo": p.get("wfo"), "id": p.get("eventid"), "x": p.get("utc_expire"), "u": []}, "geometry": {"type": "MultiPolygon", "coordinates": []}})
        e["properties"]["u"].append(ugc)
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        raw.append((e, polys))
    for d, tol in ((3, 0), (2, 0), (2, 0.03), (2, 0.06)):
        for e in ev.values(): e["geometry"]["coordinates"] = []
        for e, polys in raw: e["geometry"]["coordinates"].extend(q for q in rnd(polys, d, tol) if q)
        txt = json.dumps({"type": "FeatureCollection", "t": stamp, "features": list(ev.values())}, separators=(",", ":"))
        if len(txt) < 6e5: break
    (OUT / "wawa.json").write_text(txt); keep_feed("wawa.json", txt)
    print("alerts by county/zone:", len(ev), "events,", round((OUT / "wawa.json").stat().st_size / 1e6, 2), "MB")
except Exception as e:
    print("county/zone alerts:", e)
    if not keep_feed("wawa.json"): (OUT / "wawa.json").write_text('{"type":"FeatureCollection","down":1,"features":[]}')   # "down": the radar says it can't check, not "no warnings"
# Live station observations for the Observations page (IEM's ~3 MB feed, slimmed to what the page shows)
try:
    import requests
    r = requests.get("https://iem.weather.im/api/1/currents.json", params={"networkclass": "ASOS", "country": "US", "minutes": 120}, timeout=60); r.raise_for_status()
    big = {a.get("id", "")[1:] if len(a.get("id", "")) == 4 and a.get("id", "").startswith("K") else a.get("id") for st_ in AP.values() for a in st_.get("airports", []) if a.get("big")}
    rows = []
    for o in r.json().get("data", []):
        if o.get("lat") is None or o.get("tmpf") is None and o.get("sknt") is None: continue
        g = lambda k, d=1: (round(o[k], d) if isinstance(o.get(k), (int, float)) else None)
        rows.append({"id": o["station"], "name": station_name(o.get("name")), "state": o.get("state"), "lat": round(o["lat"], 3), "lon": round(o["lon"], 3), "t": o.get("utc_valid"),
                     "tmpf": g("tmpf"), "dwpf": g("dwpf"), "feel": g("feel"), "sknt": g("sknt", 0), "gust": g("gust", 0), "drct": g("drct", 0),
                     "max_tmpf": g("max_tmpf"), "min_tmpf": g("min_tmpf"), "pday": g("pday", 2), "snow": g("snow"), "max_gust": g("max_gust", 0),
                     "mslp": g("mslp"), "vsby": g("vsby"), **({"big": 1} if o["station"] in big else {})})
    import obs_check; gone = obs_check.drop_bad(rows)
    if gone: print("observations: broken gauges left out:", ", ".join(gone[:12]))
    rows = [{k: v for k, v in x.items() if v is not None} for x in rows]
    if not rows: raise ValueError("no stations in the feed")
    txt = json.dumps({"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "st": rows}, separators=(",", ":"))
    (OUT / "obs.json").write_text(txt); keep_feed("obs.json", txt)
    print("observations:", len(rows), "stations,", round((OUT / "obs.json").stat().st_size / 1e3), "KB")
except Exception as e: print("observations:", type(e).__name__, str(e)[:120]); keep_feed("obs.json")
# NBM point forecasts for the Meteograms page's Short-range tab (data/nbm/{ST}.json, same layout as the map server's meteo files): the
# National Weather Service's hourly text guidance for each airport for a day, then every 3 hours to day 3.
def nbm_points():
    import requests
    from concurrent.futures import ThreadPoolExecutor
    B = "https://noaa-nbm-grib2-pds.s3.amazonaws.com"; run = None
    for k in range(1, 7):
        r = (now - dt.timedelta(hours=k)).replace(minute=0, second=0, microsecond=0, tzinfo=None); u = f"{B}/blend.{r:%Y%m%d}/{r:%H}/text/blend_%s.t{r:%H}z"
        if all(requests.head(u % p, timeout=20).status_code == 200 for p in ("nbhtx", "nbstx")): run = r; break
    if not run: raise ValueError("no recent run")
    AP_ = {a["id"]: st for st, s in AP.items() for a in s["airports"]}     # the airports the Meteograms page lists
    def read(p):
        out = {}; cur = None; r = requests.get(u % p, timeout=120); r.raise_for_status()
        for ln in r.text.splitlines():
            if " GUIDANCE " in ln: cur = out.setdefault(ln.split()[0], {}) if ln.split()[0] in AP_ else None
            elif cur is not None and ln[1:4] in WANT: cur[ln[1:4]] = [None if not x.strip() or x.strip() == "-99" else int(x) for x in (ln[i:i + 3] for i in range(5, len(ln.rstrip()), 3))]
        return out
    WANT = {"FHR", "TMP", "DPT", "SKY", "WDR", "WSP", "GST", "Q01", "S01", "Q06", "S06", "PZR", "PSN", "PPL", "PRA"}
    with ThreadPoolExecutor(2) as ex: H, S = ex.map(read, ("nbhtx", "nbstx"))
    by = {}; hrs = None
    for icao, h in H.items():
        s = S.get(icao) or {}; n = len(h.get("TMP") or [])
        if n < 20 or not s.get("FHR"): continue
        far = [i for i, f in enumerate(s["FHR"]) if f and f > n]; HR = list(range(1, n + 1)) + [s["FHR"][i] for i in far]
        if hrs is None: hrs = HR
        if HR != hrs: continue
        at = lambda d, k, i: (lambda L: L[i] if i < len(L) else None)(d.get(k) or [])
        both = lambda k, m=1: [None if x is None else round(x * m, 1) for x in [at(h, k, i) for i in range(n)] + [at(s, k, i) for i in far]]
        def total(k1, k6, m1, m6):                          # running total: hour by hour, then the 6-hour amounts (null in between)
            c = 0.0; T = []; one = [(at(h, k1, i) or 0) * m1 for i in range(n)]
            for x in one: c += x; T.append(round(c, 2))
            for i in far:
                x = at(s, k6, i); f = s["FHR"][i]
                if x is None: T.append(None); continue
                over = sum(one[max(0, f - 6):n]) if f - 6 < n else 0
                c += max(0, x * m6 - over); T.append(round(c, 2))
            return T
        kinds = [both(k) for k in ("PRA", "PSN", "PPL", "PZR")]
        v = {"t2m": both("TMP"), "d2m": both("DPT"), "tcc": both("SKY"), "wind": both("WSP", 1.15078), "gust": both("GST", 1.15078), "wdir": [None if x is None else x * 10 for x in both("WDR")],
             "qpft": total("Q01", "Q06", .01, .01), "snow": total("S01", "S06", .1, .1),
             "ty": [(lambda q: None if max(q) < 1 else q.index(max(q)))([x or 0 for x in z]) for z in zip(*kinds)]}
        by.setdefault(AP_[icao], {})[icao] = {"v": v}
    if sum(map(len, by.values())) < 500: raise ValueError(f"only {sum(map(len, by.values()))} airports")
    d = OUT / "nbm"; d.mkdir(parents=True, exist_ok=True)
    for st, aps in by.items(): (d / f"{st}.json").write_text(json.dumps({"model": "nbm", "run": run.isoformat(), "hours": hrs, "airports": aps}, separators=(",", ":")))
    print("NBM points:", run, sum(map(len, by.values())), "airports", len(hrs), "hours")
try: nbm_points()
except Exception as e: print("NBM points:", type(e).__name__, str(e)[:120])
# Town landing pages for Google ("Richmond, VA weather forecast"): one page per bigger airport town, from the
# My Forecast page with that airport preset, plus their addresses in sitemap.xml.
try:
    import html as _h, re as _re
    sys.path.insert(0, str(ROOT / "scripts")); import models, seo
    if not getattr(models, "AIRPORTS", None): models.load_airports()
    tpl = (ROOT / "site" / "forecast.html").read_text()
    seen, towns = set(), []
    for a in sorted(models.AIRPORTS, key=lambda a: (a["st"], a["city"], a["name"])):
        if not a.get("big") or not a.get("city") or a["st"] not in models.STATES: continue
        slug = _re.sub(r"[^a-z0-9]+", "-", f"{a['city']} {a['st']}".lower()).strip("-")
        if slug in seen: continue
        seen.add(slug); towns.append((slug, {**a, "city": _re.sub(r"(?<=\S)\(", " (", _re.sub(r"\bMc (?=[A-Z])", "Mc", a["city"]))}))   # the address stays; only the name is tidied
    for f in (ROOT / "site").glob("forecast-*.html"): f.unlink()
    nbm_ = {}                                              # this build's NBM numbers by state, for the words on each page
    for slug, a in towns:
        if a["st"] not in nbm_:
            f_ = OUT / "nbm" / f"{a['st']}.json"; nbm_[a["st"]] = json.loads(f_.read_text()) if f_.exists() else None
        town = f"{a['city']}, {a['st']}"; t = _h.escape(town)
        desc = _h.escape(f"{town} weather forecast: 7-day forecast, chance of rain and snow, snowfall totals and hour-by-hour temperatures from the GFS, Euro, Canadian and AI models. Free, no ads.")
        p_ = _re.sub(r"<title>[^<]*</title>", lambda m: f"<title>{t} Weather Forecast: Rain, Snow &amp; Models | CommunicateWeather</title>", tpl, count=1)
        p_ = _re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{desc}">', p_)
        p_ = _re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{t} Weather Forecast | CommunicateWeather">', p_)
        p_ = _re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{desc}">', p_)
        p_ = p_.replace("https://communicatewx.com/forecast.html", f"https://communicatewx.com/forecast-{slug}.html")
        p_ = _re.sub(r'<body([^>]*)data-page="forecast"', lambda m: f'<body{m.group(1)}data-page="forecast" data-ap="{a["id"]}" data-town="{t}"', p_, count=1)
        p_ = p_.replace("</head>", seo.crumbs(("Home", ""), ("Town forecasts", "towns.html"), (town, f"forecast-{slug}.html")) + "\n</head>", 1)
        p_ = p_.replace("</main>", "</main>\n" + seo.town_block(a, towns, models.STATES[a["st"]], nbm_[a["st"]]), 1)
        (ROOT / "site" / f"forecast-{slug}.html").write_text(p_)
    sm = ROOT / "site" / "sitemap.xml"; x = sm.read_text()
    x = _re.sub(r"\s*<url><loc>https://communicatewx.com/forecast-[^<]+</loc>.*?</url>", "", x)
    day = now.strftime("%Y-%m-%d")
    x = x.replace("</urlset>", "".join(f'\n  <url><loc>https://communicatewx.com/forecast-{s_}.html</loc><lastmod>{day}</lastmod><changefreq>daily</changefreq><priority>0.6</priority></url>' for s_, _ in towns) + "\n</urlset>")
    sm.write_text(x)
    # an index page with every town, by state (static links, so search engines find each page)
    gt = (ROOT / "site" / "tropical.html").read_text().split("</head>")[0] + "</head>"
    gt = _re.sub(r"<title>[^<]*</title>", "<title>Town Forecasts: Every State | CommunicateWeather</title>", gt, count=1).replace("https://communicatewx.com/tropical.html", "https://communicatewx.com/towns.html")
    gt = _re.sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="Free 7-day weather forecasts with rain and snow chances for towns in every US state, built from every major weather model.">', gt)
    gt = _re.sub(r'<meta property="og:title" content="[^"]*">', '<meta property="og:title" content="Town Forecasts: Every State | CommunicateWeather">', gt)
    gt = _re.sub(r'<meta property="og:description" content="[^"]*">', '<meta property="og:description" content="Free 7-day weather forecasts with rain and snow chances for towns in every US state, built from every major weather model.">', gt)
    gt = gt.replace('<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>', "")
    bys = {}
    for s_, a in towns: bys.setdefault(a["st"], []).append((s_, a["city"]))
    body = "".join(f'<section class="tw-st"><h2>{_h.escape(models.STATES[st])}</h2><ul>' + "".join(f'<li><a href="forecast-{s_}.html">{_h.escape(c)}</a></li>' for s_, c in L_) + "</ul></section>" for st, L_ in sorted(bys.items(), key=lambda x: models.STATES[x[0]]))
    (ROOT / "site" / "towns.html").write_text(gt + '\n<body data-page="towns" data-title="Town Forecasts">\n<main id="app"><h1>Town Forecasts</h1><p class="lede tl-lede">Pick a town for its 7-day forecast from every model: rain and snow chances, amounts, and hour by hour.</p><div class="tw-grid">' + body + '</div></main>\n<script src="learn.js"></script><script src="app.js"></script></body></html>\n')
    if "towns.html" not in x: sm.write_text(sm.read_text().replace("</urlset>", f'  <url><loc>https://communicatewx.com/towns.html</loc><lastmod>{day}</lastmod><changefreq>weekly</changefreq><priority>0.7</priority></url>\n</urlset>'))
    (OUT / "towns.json").write_text(json.dumps([[s_, a["city"], a["st"], a["id"]] for s_, a in towns], separators=(",", ":")))
    print("town pages:", len(towns))
except Exception as e: print("town pages:", type(e).__name__, str(e)[:150]); traceback.print_exc()
# One snow page per state ("Is it going to snow in Ohio?"), from snow.html, plus their addresses in sitemap.xml
try:
    import re as _re
    import models, seo
    tpl = (ROOT / "site" / "snow.html").read_text(); sm = ROOT / "site" / "sitemap.xml"; x = sm.read_text(); n = 0
    for st, nm in models.STATES.items():
        if st in ("AK", "HI", "PR"): continue          # not in the ensemble snow numbers
        u = seo.snow_url(st, nm); nm = "Washington, DC" if st == "DC" else nm
        t_ = f"Is It Going to Snow in {nm}? Chances by Town"; d_ = f"The chance of snow in {nm} in the next 7 days, town by town: 1 inch, 3 inches, the most likely amount and the high end, from about 150 model runs. Updated every hour."
        p_ = _re.sub(r"<title>[^<]*</title>", f"<title>{t_} | CommunicateWeather</title>", tpl)
        for k_, v_ in (('name="description"', d_), ('property="og:title"', t_ + " | CommunicateWeather"), ('property="og:description"', d_)):
            p_ = _re.sub(f'<meta {k_} content="[^"]*">', f'<meta {k_} content="{v_}">', p_)
        p_ = p_.replace("https://communicatewx.com/snow.html", f"https://communicatewx.com/{u}")
        p_ = p_.replace('data-title="Is your state getting snow?"', f'data-st="{st}" data-title="Is it going to snow in {nm}?"')
        try: p_ = p_.replace("</main>", "</main>\n" + seo.state_block(st, nm, towns), 1)
        except Exception as e: print("state towns:", st, type(e).__name__)       # no town list this build
        (ROOT / "site" / u).write_text(p_); n += 1
        if f"/{u}<" not in x: x = x.replace("</urlset>", f"  <url><loc>https://communicatewx.com/{u}</loc><lastmod>{now:%Y-%m-%d}</lastmod><changefreq>daily</changefreq><priority>0.7</priority></url>\n</urlset>")
    sm.write_text(x); print("state snow pages:", n)
except Exception as e: print("state snow pages:", type(e).__name__, str(e)[:150])
# Home without JavaScript (search engines, link previews): the newest What's new items written into index.html
try:
    import html as _hh, re as _re
    _ix = ROOT / "site" / "index.html"
    _wn = json.loads((ROOT / "site" / "whatsnew.json").read_text())
    _it = [(d["date"], k, t) for d in _wn for k, t in d["items"]][:4]
    _li = "".join(f'<li><span class="hn-tag hn-{k if k != "fix" else "fixed"}">{ {"new": "New", "improved": "Improved"}.get(k, "Fixed")}</span><span class="hn-t">{_hh.escape(t)}</span><time class="hn-d" datetime="{d}">{_hh.escape(d)}</time></li>' for d, k, t in _it)
    _new = f'<!--WN--><ul class="hn-list hn-static">{_li}</ul><p class="hn-static"><a href="whatsnew.html">Every update to the site →</a></p><!--/WN-->'
    _src = _ix.read_text()
    if "<!--WN-->" in _src: _ix.write_text(_re.sub(r"<!--WN-->.*?<!--/WN-->", lambda _m: _new, _src, flags=_re.S))
except Exception as _e:
    print("home what's new:", _e)

# Share previews: a small page per popular map (map-gfs-snow_tot.html) whose preview image is that map of the
# newest run (preview.py), so a shared link shows the map on X, Facebook, iMessage... The page sends visitors on to the Models page.
try:
    import re; sys.path.insert(0, str(ROOT / "scripts")); import grids, preview, r2read
    OGM = ["gfs", "ifs", "aigfs", "aifs", "gdps", "hrrr", "rrfs", "gefs", "nam", "icon", "rgem", "nbm"]
    OGP = ["t2m", "ptype", "refc", "snow_tot", "snow_kuch", "qpf_tot", "z500_anom", "vort500", "mslp", "wind10", "t2m_anom"]
    ogd = ROOT / "site" / "og"; ogd.mkdir(exist_ok=True); made = []
    head = (ROOT / "site" / "tropical.html").read_text().split("</head>")[0]
    c = r2read._client(); SRV = {m["id"]: m for m in (r2read.get_json("live/models.json") or {}).get("models", [])}      # (the server makes the GFS, Euro and Canadian US numbers)
    for m in [SRV.get(x.get("id"), x) for x in MODELS]:
        if m.get("id") not in OGM or not m.get("tag") or not m.get("base"): continue
        try:
            for m in [{**m, **p} for p in [{}] + (m.get("prev") or [])[:2]]:      # (a run this very build starts isn't in storage yet: the one before it)
                X = r2read.get_json(r2read.key_of(f'{m["base"]}/h/{m["id"]}/{m["tag"]}/index.json'))
                if X: break
            if not X: continue
            for pid in OGP:
                ki = [X["keys"].index(k) if k in X["keys"] else None for k in ("grid/" + g for g in grids.names(pid))]
                if None in ki or pid not in KEYS: continue
                hrs = sorted((int(h_), v) for h_, v in X["h"].items() if all(len(v[1]) > i and v[1][i] for i in ki))
                if not hrs or not c: continue
                tot = pid in ("snow_tot", "snow_kuch", "qpf_tot")
                h_, (name, lens) = hrs[-1] if tot else min(hrs, key=lambda x: abs(x[0] - 24)); pk = r2read.key_of(f'{m["base"]}/h/{m["id"]}/{m["tag"]}/{name}.pk')
                part = lambda i: c.get_object(Bucket=os.environ["R2_BUCKET"], Key=pk, Range=f"bytes={sum(lens[:i])}-{sum(lens[:i + 1]) - 1}")["Body"].read()
                lab = next((p_["label"] for p_ in m.get("params", []) if p_["id"] == pid), pid)
                t = f"{m['name']} {lab} · {m.get('init', '')}"; on_ = dt.datetime.fromisoformat(m["run"]) + dt.timedelta(hours=h_)
                (ogd / f"{m['id']}-{pid}.webp").write_bytes(preview.draw(pid, {g: part(i) for g, i in zip(grids.names(pid), ki)}, KEYS, f"{m['name']} {lab}", f"{m.get('init', '')[:3]} run, {'through' if tot else 'for'} {on_:%HZ %A}, {on_:%B} {on_.day}"))
                import html as _h
                pg = re.sub(r"<title>[^<]*</title>", lambda _: f"<title>{_h.escape(t)} | CommunicateWeather</title>", head, count=1)
                pg = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{_h.escape(t)}">', pg)
                pg = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{_h.escape(m["name"] + " " + lab)} for the US, hour {h_}. Free model maps on CommunicateWeather.">', pg)
                pg = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{_h.escape(m["name"] + " " + lab)} for the US. Free model maps on CommunicateWeather.">', pg)
                pg = pg.replace("https://communicatewx.com/og-image.png", f"https://communicatewx.com/og/{m['id']}-{pid}.webp?v={m['tag']}{h_}")
                pg = re.sub(r'<meta property="og:image:(width|height)" content="\d+">', "", pg).replace("https://communicatewx.com/tropical.html", f"https://communicatewx.com/map-{m['id']}-{pid}.html")
                pg = pg.replace('<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>', "")
                (ROOT / "site" / f"map-{m['id']}-{pid}.html").write_text(pg + f'</head>\n<body data-go="models.html#{m["id"]}/conus/{pid}"><p><a href="models.html#{m["id"]}/conus/{pid}">Open the {_h.escape(m["name"] + " " + lab)} map</a></p><script src="go.js"></script></body></html>\n')
                made.append(f"{m['id']}-{pid}")
        except Exception as e: print("share preview", m.get("id"), type(e).__name__, str(e)[:100])
    (OUT / "og.json").write_text(json.dumps(made)); print("share previews:", len(made))
except Exception as e: print("share previews:", type(e).__name__, str(e)[:120])
(OUT / "manifest.json").write_text(json.dumps({"generated": stamp, "panels": panels, "models": MODELS, "ap": AP, "keys": KEYS, "style": STYLE, "links": CFG["links"], "latest": latest, "errors": errors, "code": [CODE_H, CODE_V]}, separators=(",", ":")))
try:                                                          # a copy in storage, which the next build reads (the website robot-checks GitHub)
    (ROOT / "packs" / "site").mkdir(parents=True, exist_ok=True); _sh.copyfile(OUT / "manifest.json", ROOT / "packs" / "site" / "manifest.json")
except Exception as e: print("manifest copy:", e)
print(f"{len(panels)} panels, {len(errors)} errors"); [print(" -", e) for e in errors]

# Cache-bust the page code so visitors get the new app.js/style.css right after each deploy
import re as _re
_v = CODE_V
for _f in (ROOT / "site").glob("*.html"):
    _t = _f.read_text()
    _t2 = _re.sub(r'(src="(?:app|airport|sounding|meteo|radar|smooth|nexrad|learn|forecast|tools|outlooks|tropical|phone|getapp|social-lib|stats|growth|plan|scoreboard|testing|proof|scores|mjo-ai|tele)\.js|href="(?:style|newlook|phone|getapp|stats|scoreboard|testing)\.css)(\?v=\d+)?"', lambda m: f'{m.group(1)}?v={_v}"', _t)
    if _t2 != _t: _f.write_text(_t2)
