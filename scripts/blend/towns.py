"""Numbers for every airport from our own models, for the Meteograms page: one file per state, laid out like the other models' (models.write_meteo).

They go online after the maps and never hold them up: a run that can't be read here only misses its charts."""
import json, os, time, numpy as np
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
KEEP = 4                                                        # runs kept, for the charts that compare runs
ALL = ("d2m", "u10", "v10", "gust", "cape", "pwat", "tcc", "t700", "t925")
def highs(J, more, h, t):
    """Warmest and coldest of the last 6 hours. Our run has a temperature every 6 hours, which misses most afternoons: the GFS keeps the
    highest and lowest in between, moved here by how much warmer or colder our run is at both ends. t = {hour: our temperature}."""
    g = more.saved(h, "gfs")
    if "tmax" not in g or "tmin" not in g: return {}
    E = [x for x in (h - 6, h) if x in t]; d = sum(t[x] - J.single(x)["gfs"]["t2"] for x in E) / len(E); ours = [t[x] for x in E]
    return {"tmax": np.maximum.reduce([g["tmax"] + d, *ours]), "tmin": np.minimum.reduce([g["tmin"] + d, *ours])}
def airports(m): _t.clear(); m.load_airports(); m.AIRPORTS = [a for a in m.AIRPORTS if a["st"] not in ("AK", "HI")]      # past the edge of our maps
def fix(models, v, which):
    """How much warmer (F) each airport's thermometer usually is than our map there at time v (UTC), by time of day and season; 0 for an airport
    without 60 readings. Learned from 22 months of 2,481 airports against NOAA's measured map (data/airports-fix.json; which: 0 the 16-day
    grid, 1 the 2-mile one). On July to December 2026 runs left out of it, the 16-day run's miss went from 2.26 to 2.00 F on day 1."""
    if "fix" not in _t: t = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "airports-fix.json"))); no = [[[0] * 3] * 4] * 2; _t["fix"] = np.array([t.get(a["id"], no) for a in models.AIRPORTS])
    a = v.timetuple().tm_yday * 2 * np.pi / 365.25; T = _t["fix"][:, which] @ np.array([1, np.sin(a), np.cos(a)]); q = (v.hour + v.minute / 60) / 6; i = int(q); return T[:, i] * (i + 1 - q) + T[:, (i + 1) % 4] * (q - i)
_t = {}
def at_airports(models, p, v, which):
    """values() with the airports' usual gap put in. The 6 hours' high and low get the average gap of both ends."""
    g = fix(models, v, which); p["t2m"] = p["t2m"] + g
    if "d2m" in p: p["d2m"] = np.minimum(p["d2m"], p["t2m"])
    for k in ("tmax", "tmin"):
        if k in p: p[k] = p[k] + (g + fix(models, v - timedelta(hours=6), which)) / 2; p[k] = (np.maximum if k == "tmax" else np.minimum)(p[k], p["t2m"])
    return p
def values(models, F):
    p = models.point_values(F)
    if "snow_ai" in F: p["snowai"] = models._point_totals({"qpf_tot": F["snow_ai"], "snow_tot": F["snow_ai"]}, *(np.array([a[k] for a in models.AIRPORTS]) for k in ("lat", "lon")))["snow"]
    return {k: v for k, v in p.items() if np.isfinite(v).any()}
def put(st, models, mid, run, stage, order, points, where):
    """points: {hour: values()}. Writes the files, uploads them and tells the page (live.json) where they are."""
    b = time.time(); tag = f"{run:%Y%m%d%H}"; d = Path(where) / "towns"; idx = models.write_meteo(mid, run, d / "maps", points); F = sorted((d / "meteo" / mid).glob("*.json"))
    if not idx or not st: print("town files:", len(F), round(sum(f.stat().st_size for f in F) / 1e6, 1), "MB", flush=True); return
    entry = lambda: (lambda L: (L, next((e for e in L["models"] if e["id"] == mid), None)))(json.loads(st.get("live.json") or b'{"models":[]}'))
    better = lambda e: (e.get("mst") or {}).get(tag, -1) > order.index(stage)      # a version with more models behind it got here first
    L, e = entry()
    if not e or better(e): return
    with ThreadPoolExecutor(8) as X: list(X.map(lambda f: st.put(f"meteo/{mid}/{tag}/{f.name}", f.read_bytes(), cache="public, max-age=300"), F))
    L, e = entry(); runs = sorted({tag, *(e.get("mruns") or [])}, reverse=True)[:KEEP]
    if better(e): return
    e.update(mruns=runs, mst={**{t: s for t, s in (e.get("mst") or {}).items() if t in runs}, tag: order.index(stage)}, mbase=f"{e['base']}/meteo/{mid}/{runs[0]}"); e["meteo" if mid == "cwxai" else "hourly"] = [s["st"] for s in idx]
    st.put("live.json", json.dumps(L, separators=(",", ":"))); st.drop([k for k in st.keys(f"meteo/{mid}/") if k.split("/")[2] not in runs]); print("town files online,", len(F), "states,", round(time.time() - b), "s", flush=True)
def carry(new, old):
    """A new live.json entry keeps pointing at the newest town files until its own are ready."""
    for k in ("mruns", "mst", "mbase", "meteo", "hourly"):
        if old and k in old: new[k] = old[k]
def world(st, J, R, maps, more, order):
    """Our 16-day run."""
    m = maps.models
    try:
        airports(m); t = {h: R[h]["t2"] for h in R}; need = set(ALL); P = {}
        for h in sorted(R): F = maps.Run.load(J.run, h, need); F.update({k: maps.da(v) for k, v in highs(J, more, h, t).items()}); P[h] = at_airports(m, values(m, F), J.run + timedelta(hours=h), 0)
        put(st, m, "cwxai", J.run, J.stage, order, P, J.dir)
    except Exception as e: print("no town files:", type(e).__name__, str(e)[:200], flush=True)
def short(st, S, run, stage, order, hours, m, where):
    """The short-range run, hour by hour."""
    try: airports(m); put(st, m, "cwxhr", run, stage, order, {h: at_airports(m, values(m, S.load(run, h, None)), run + timedelta(hours=h), 1) for h in hours}, where)
    except Exception as e: print("no town files:", type(e).__name__, str(e)[:200], flush=True)
