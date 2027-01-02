"""Numbers for every airport from our own models, for the Meteograms page: one file per state, laid out like the other models' (models.write_meteo).

They go online after the maps and never hold them up: a run that can't be read here only misses its charts."""
import gzip, json, os, time, numpy as np
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import daily, lock
from feeds import FAM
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
def windy(models, v):
    """(a, b) for each airport: its wind in mph is usually a + b times the wind of our 17-mile map square, by time of day. Learned from two years of
    1,138 airports against NOAA's analysis (data/airports-wind.json); 0 and 1 for the rest. Test: PROJECT_NOTES.md, "Wind at the towns"."""
    if "wind" not in _t: t = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "airports-wind.json"))); _t["wind"] = np.array([t.get(a["id"], [[0, 1]] * 4) for a in models.AIRPORTS], float)
    q = (v.hour + v.minute / 60) / 6; i = int(q); return (_t["wind"][:, i] * (i + 1 - q) + _t["wind"][:, (i + 1) % 4] * (q - i)).T
def at_airports(models, p, v, which):
    """values() with the airports' usual gap put in. The 6 hours' high and low get the average gap of both ends. The wind's only for the 16-day grid (which 0)."""
    if which == 0 and "wind" in p:
        a, b = windy(models, v); p["wind"] = np.maximum(a + b * p["wind"], 0)
        if "gust" in p: p["gust"] = np.maximum(p["gust"], p["wind"])
    g = fix(models, v, which); p["t2m"] = p["t2m"] + g
    if "d2m" in p: p["d2m"] = np.minimum(p["d2m"], p["t2m"])
    for k in ("tmax", "tmin"):
        if k in p: p[k] = p[k] + (g + fix(models, v - timedelta(hours=6), which)) / 2; p[k] = (np.maximum if k == "tmax" else np.minimum)(p[k], p["t2m"])
    return p
DRY = (0, 3, 7, 12, 20, 30, 45), np.array([[0] * 8, [0] * 8, [.5, .5, .5, .5, .6, .6, .5, .5], [.8, .5, .3, .8, 1.4, 1.6, 1, .6], [1, .6, .3, 1.1, 2, 2.4, 1.1, .5], [1.1, .7, .4, 1.3, 2.2, 2.6, 1.4, .8], [1.1, .9, .8, 1.2, 1.6, 1.8, 1.6, 1.3]])
def drier(t, d, lon, v, h):
    """What comes off the 16-day run's dew points (F): in dry air they run too high, most around midday, because they were learned from NOAA's analysis, which does too. By the
    gap to the temperature and the sun's time (0, 3, ... 21), half of it west of the Rockies, all to day 9, none from day 11. The short range's table (hires_more.drier).
    Nine past runs, first two days: average miss at the airports 7% smaller. PROJECT_NOTES.md, "Dew points at the towns"."""
    k, T = DRY; a = np.interp(np.nan_to_num(t - d), k, np.arange(7)); i = np.minimum(a.astype(int), 5); a = a - i
    q = ((v.hour + v.minute / 60 + lon / 15) % 24) / 3; j = q.astype(int) % 8; q = q - np.floor(q); e = (j + 1) % 8
    return ((1 - a) * ((1 - q) * T[i, j] + q * T[i, e]) + a * ((1 - q) * T[i + 1, j] + q * T[i + 1, e])) * np.interp(lon, (-104, -102), (.5, 1)) * np.interp(h, (216, 264), (1, 0))
def values(models, F):
    p = models.point_values(F)
    if "snow_ai" in F: p["snowai"] = models._point_totals({"qpf_tot": F["snow_ai"], "snow_tot": F["snow_ai"]}, *(np.array([a[k] for a in models.AIRPORTS]) for k in ("lat", "lon")))["snow"]
    return {k: v for k, v in p.items() if np.isfinite(v).any()}
def squares(models, la, lo):
    import maps; iy, ix, _, _ = models._grid_idx(maps.da(maps.ORO), la, lo); return iy, ix
def shares(models):
    """What an airport gets of its map square (17 miles wide, so mountains next door count too): [share of the water, usual gap of the snow, the same for
    the ensemble's rule], and its own height and the square's in meters. Learned from four winters of gauges and snow reports (data/airports-water.json;
    airports without reports get their side of the Rockies' average). Test: PROJECT_NOTES.md, "Rain and snow at the towns"."""
    if "water" not in _t:
        import maps
        t = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "airports-water.json"))); A = models.AIRPORTS; la, lo = (np.array([a[k] for a in A], float) for k in ("lat", "lon")); q = np.asarray(maps.ORO, float)[squares(models, la, lo)]
        el = np.array([np.nan if a.get("elev") is None else a["elev"] * .3048 for a in A]); _t["water"] = np.array([t.get(a["id"], t["side"][0 if a["lon"] < -103 else 1]) for a in A]).T, np.where(np.isfinite(el), el, q), q
    return _t["water"]
def cold(v):
    """The shares were learned from November to mid-April: all of them then, none from mid-May to October."""
    d = v.timetuple().tm_yday; return float(np.interp(d, (105, 135, 274, 305), (1, 0, 0, 1)))
def depth(t2, t925, t850, t700, pr, o, v):
    """Inches of snow for each inch of water (ptype.inches) at points of height o. Temperatures in C, pr in mm."""
    import gzip, lightgbm as lgb, terrain
    if "tree" not in _t: _t["tree"] = lgb.Booster(model_str=gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "snow.txt.gz"), "rt").read())
    T = {"t925": t925, "t850": t850, "t700": t700}; n = len(t2); f = t2 * 1.8 + 32; s = np.where(o > 1200, f <= 34, (t850 <= 0) & (f <= 35)).astype("f4"); no = np.full(n, np.nan); d = v.timetuple().tm_yday
    warm = np.max([t2] + [np.where(o > terrain.LEVEL[l], -99, T[l]) for l in T], 0); k = np.clip(_t["tree"].predict(np.stack([t2, t925, t850, t700, warm, o, np.zeros(n), s, s, no, np.log1p(pr), np.full(n, d if d < 200 else d - 365)], 1).astype("f4"), num_threads=1), 0, 40); return np.where((k < .5) | (t2 > 6), 0, k)
def wet(models, P, T, run):
    """P, {hour: values()}, with each airport's own share of the rain and snow. T: {hour: 2 m temperature (F) on the map}, before the usual gaps were put in."""
    (w, k, _), el, q = shares(models); C = lambda f: (f - 32) / 1.8; old, new, P = {}, {}, {h: dict(p) for h, p in P.items()}
    for h in sorted(P):
        p = P[h]; v = run + timedelta(hours=h); c = cold(v); r = 1 + c * (w - 1); pr = p["apcp"] * 25.4; m = {"qpft": r, "sn6": r, "snow": r, "snowk": r, "zr": r, "ip": r}
        if "snowai" in p and all(x in p for x in ("t925", "t850", "t700")):
            a = [C(p[x]) for x in ("t925", "t850", "t700")]; t2 = C(T[h]); x, y = depth(t2, *a, pr, q, v), depth(t2 + np.clip(q - el, -600, 600) * .0065, *a, pr * w, el, v)
            m["snowai"] = 1 + c * (np.where(x > 0, np.clip(y / np.maximum(x, .5), 0, 2), (y > 0) * 1.) * w * k - 1)
        p["apcp"] = p["apcp"] * r
        for n, f in m.items():
            if n in p and n != "sn6": b = old.get(n, 0); old[n] = p[n]; new[n] = new.get(n, 0) + np.maximum(p[n] - b, 0) * f; p[n] = new[n]
        if "sn6" in p: p["sn6"] = p["sn6"] * r
    return P
def put(st, models, mid, run, stage, order, points, where, usual=None):
    """points: {hour: values()}. usual: daily.usual(), goes in as "usual". Writes the files, uploads them and tells the page (live.json) where they are."""
    b = time.time(); tag = f"{run:%Y%m%d%H}"; d = Path(where) / "towns"; idx = models.write_meteo(mid, run, d / "maps", points); F = sorted((d / "meteo" / mid).glob("*.json"))
    if not idx or not st: print("town files:", len(F), round(sum(f.stat().st_size for f in F) / 1e6, 1), "MB", flush=True); return
    for f in F if usual else ():
        D = json.loads(f.read_bytes()); [a.update(usual=usual[i]) for i, a in D["airports"].items() if i in usual]; f.write_text(json.dumps(D, separators=(",", ":")))
    entry = lambda: (lambda L: (L, next((e for e in L["models"] if e["id"] == mid), None)))(json.loads(st.get("live.json") or b'{"models":[]}'))
    better = lambda e: (e.get("mst") or {}).get(tag, -1) > order.index(stage)      # a version with more models behind it got here first
    L, e = entry()
    if not e or better(e): return
    with ThreadPoolExecutor(8) as X: list(X.map(lambda f: [st.put(n, z, cache="public, max-age=300") for n, z in lock.towns(st, f"meteo/{mid}/{tag}/{f.name}", f.read_bytes(), mid)], F))
    L, e = entry(); runs = sorted({tag, *(e.get("mruns") or [])}, reverse=True)[:KEEP]
    if better(e): return
    e.update(mruns=runs, mst={**{t: s for t, s in (e.get("mst") or {}).items() if t in runs}, tag: order.index(stage)}, mbase=f"{e['base']}/meteo/{mid}/{runs[0]}"); e["meteo" if mid == "cwxai" else "hourly"] = [s["st"] for s in idx]
    st.put("live.json", json.dumps(L, separators=(",", ":"))); st.drop([k for k in st.keys(f"meteo/{mid}/") if k.split("/")[2] not in runs]); print("town files online,", len(F), "states,", round(time.time() - b), "s", flush=True)
def carry(new, old):
    """A new live.json entry keeps pointing at the newest town files until its own are ready."""
    for k in ("mruns", "mst", "mbase", "meteo", "hourly", "ensmeteo"):
        if old and k in old: new[k] = old[k]
LAST = 84                                                       # the short range's last hour: until then the towns are its own, after it the 16-day run's
SAME = ("t2m", "d2m", "wind", "wdir", "gust", "cape", "msl")
def nearby(st, m, run):
    """The short range's numbers at the airports for this run time, {hour: {name: array}} every 6 hours, from its own town files (practice runs: theirs first, then the real ones).
    Only from a version that goes to hour 84. {} if there is none."""
    if not st: return {}
    tag = f"{run:%Y%m%d%H}"; at = {a["id"]: n for n, a in enumerate(m.AIRPORTS)}; S = sorted({a["st"] for a in m.AIRPORTS}); raw = lambda k: st.c.get_object(Bucket=st.b, Key=k)["Body"].read()
    def one(base, s):
        k = f"{base}meteo/cwxhr/{tag}/{s}.json"
        for n in ((lock.name(k),) if lock.on() else ()) + (k,):
            try: return json.loads(raw(n))
            except st.c.exceptions.NoSuchKey: pass
    for base in dict.fromkeys((st.p.replace("aimodel/", "aimodel-hr/"), "aimodel-hr/")):
        with ThreadPoolExecutor(8) as X: D = [d for d in X.map(lambda s: one(base, s), S) if d]
        if len(D) > 40 and min(d["hours"][-1] for d in D) >= LAST: break
    else: return {}
    H = D[0]["hours"]; V = {k: np.full((len(H), len(at)), np.nan) for k in (*SAME, "qpft", "snowai", "zr")}
    for d in D:
        for i, a in d["airports"].items():
            if i in at and d["hours"] == H:
                for k in V:
                    if k in a["v"]: V[k][:, at[i]] = np.array(a["v"][k], float)
    out = {}
    for h in range(6, LAST + 1, 6):
        j = H.index(h); b = H.index(h - 6) if h > 6 else None; p = {k: V[k][j] for k in SAME}; w = [n for n, x in enumerate(H) if h - 6 <= x <= h]
        p.update(tmax=np.max(V["t2m"][w], 0), tmin=np.min(V["t2m"][w], 0), **{k: np.maximum(V[n][j] - (V[n][b] if h > 6 else 0), 0) for k, n in (("apcp", "qpft"), ("new", "snowai"), ("ice", "zr"))}); out[h] = p
    return out
def joined(P, N):
    """P, our 16-day run's numbers by hour, with the short range's (N) to hour 84. What falls after that is added to the short range's totals, so they go on without a jump."""
    P = {h: dict(p) for h, p in P.items()}; T, was = {}, {}
    for h in sorted(P):
        p, n = P[h], N.get(h); ok = np.isfinite(n["t2m"]) & np.isfinite(n["apcp"]) if n else None; inc = {k: np.maximum(p[k] - was.get(k, 0), 0) for k in ("qpft", "zr", "snowai", "snow", "snowk", "ip") if k in p}; was.update({k: p[k] for k in inc})
        if n:
            s = inc.get("snowai"); r = {k: np.where(s > .05, np.clip(inc[k] / np.maximum(s, .05), .4, 2), 1) for k in ("snow", "snowk") if k in inc and s is not None}      # the other ways to count snow keep their share of it
            new = {"qpft": n["apcp"], "zr": n["ice"], "snowai": n["new"], **{k: n["new"] * r[k] for k in r}}
            if "ip" in inc: new["ip"] = np.minimum(inc["ip"], n["apcp"])
            for k, v in new.items():
                if k in inc: inc[k] = np.where(ok & np.isfinite(v), v, inc[k])
            for k in (*SAME, "apcp", "tmax", "tmin"):
                if k in p or k in ("gust", "cape"): p[k] = np.where(ok & np.isfinite(n[k]), n[k], p.get(k, np.nan))      # the 16-day run's own gusts and CAPE stop at hour 72
            if "sn6" in p and "snow" in inc: p["sn6"] = np.where(ok, inc["snow"], p["sn6"])
        for k, v in inc.items(): T[k] = T.get(k, 0) + v; p[k] = T[k]
    return P
def world(st, J, R, maps, more, order):
    """Our 16-day run."""
    m = maps.models
    try:
        airports(m); t = {h: R[h]["t2"] for h in R}; need = set(ALL); P, T = {}, {}
        for h in sorted(R): F = maps.Run.load(J.run, h, need); F.update({k: maps.da(v) for k, v in highs(J, more, h, t).items()}); p = values(m, F); T[h] = p["t2m"]; P[h] = at_airports(m, p, J.run + timedelta(hours=h), 0)
        try:
            for h, p in P.items():
                if "d2m" in p: p["d2m"] = p["d2m"] - drier(p["t2m"], p["d2m"], np.array([a["lon"] for a in m.AIRPORTS]), J.run + timedelta(hours=h), h)
        except Exception as e: print("towns keep the learned dew points:", type(e).__name__, str(e)[:200], flush=True)
        try: P = wet(m, P, T, J.run)
        except Exception as e: print("towns keep the map's rain and snow:", type(e).__name__, str(e)[:200], flush=True)
        ids, lon = [a["id"] for a in m.AIRPORTS], np.array([a["lon"] for a in m.AIRPORTS]); H = daily.days(P, J.run, ids)
        if st: daily.prepare(st, J.run, ids); daily.trained(st, J.run, ids, m.AIRPORTS, P)
        try:
            if N := nearby(st, m, J.run): np.savez_compressed(f"{J.dir}/d/towns-both.npz", ids=np.array(ids), **{f"{w}_{k}_{h}": v.astype("f4") for w, Q in (("own", P), ("near", N)) for h, p in Q.items() if h <= LAST for k, v in p.items()}); P = joined(P, N); daily.again(P, J.run, ids); print("towns: the short range to hour", max(N), flush=True)
            else: print("towns: no short range to hour 84 for this run, all from the 16-day run", flush=True)
        except Exception as e: print("towns keep the 16-day run's own first hours:", type(e).__name__, str(e)[:200], flush=True)
        if st: daily.apply(P, J.run, lon)
        put(st, m, "cwxai", J.run, J.stage, order, P, J.dir, daily.usual(ids))
        if st: daily.keep(st, J.run, H)
    except Exception as e: print("no town files:", type(e).__name__, str(e)[:200], flush=True)
def members(st, J, maps):
    """Every member of our ensemble at the airports: one squeezed file per state and variable, laid out like the other ensembles' (ens.write_points).
    To hour 360, where the Euro's members stop."""
    m = maps.models; b = time.time()
    try:
        import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import ens as E; airports(m); la, lo = (np.array([a[k] for a in m.AIRPORTS]) for k in ("lat", "lon")); names = np.array([f"{'GEA'[f]}{(FAM[:i] == f).sum() + 1}" for i, f in enumerate(FAM)]); P = {}
        for h in (h for h in J.hours if h <= 360):
            o, ok = J.ens(h); iy, ix, _, _ = m._grid_idx(maps.da(o["t2"][0]), la, lo); g = {k: v[ok][:, iy, ix].astype("f4") for k, v in o.items()}; gap = (fix(m, J.run + timedelta(hours=h), 0) + daily.shift(J.run, h, lo)[0]) / 1.8
            P[h] = {"_members": names[ok], "t2m": g["t2"] + gap, "t850": g["t85"], "z500": g["z5"], "apcp": g["pr"], "snow": g["pr"] * maps.settled(o["t2"][ok], o["t85"][ok])[:, iy, ix] * maps.late(h)}
            try:                                                # each airport's own share, like wet()
                (w, _, k), el, q = shares(m); c = cold(J.run + timedelta(hours=h)); pr = g["pr"] * w; P[h].update(apcp=g["pr"] * (1 + c * (w - 1)), snow=P[h]["snow"] * (1 - c) + c * pr * k * maps.settled(g["t2"] + np.clip(q - el, -600, 600) * .0065, g["t85"], el) * maps.late(h))
            except Exception as e: print("members keep the map's rain and snow:", type(e).__name__, str(e)[:200], flush=True)
        d = Path(J.dir) / "towns-ens"; e = E.write_points("cwxaiens", J.run, d, P, m.AIRPORTS); tag = e["tag"]; F = [f for f in d.rglob("*.json")]; print("members at the airports:", len(F), "files,", round(time.time() - b), "s", flush=True)
        if not st: return
        def up(f): z = gzip.compress(f.read_bytes(), 6); st.c.put_object(Bucket=st.b, Key=lock.name(f"{st.p}ens/{f.relative_to(d)}") if lock.on() and f.name != "index.json" else f"{st.p}ens/{f.relative_to(d)}", Body=z, ContentType="application/json", ContentEncoding="gzip", CacheControl="public, max-age=300"); return len(z)
        with ThreadPoolExecutor(8) as X: n = sum(X.map(up, F))
        L = json.loads(st.get("live.json") or b'{"models":[]}'); x = next((x for x in L["models"] if x["id"] == "cwxaiens"), None)
        if not x or (x.get("ensmeteo") or {}).get("tag", "") > tag: return
        runs = sorted({tag, *((x.get("ensmeteo") or {}).get("runs") or [])}, reverse=True)[:3]; x["ensmeteo"] = {**e, "runs": runs}; st.put("live.json", json.dumps(L, separators=(",", ":")))
        st.drop([k for k in st.keys("ens/") if k.split("/")[2] not in runs]); print("members at the airports online,", round(n / 1e6), "MB,", round(time.time() - b), "s", flush=True)
    except Exception as e: print("no member files:", type(e).__name__, str(e)[:200], flush=True)
def one_place(P, share):
    """The short range's hours with each 6 hours' rain at the share one place should expect ({6, 12, ...: share}, hires_more.spot()). Snow stays the map's."""
    P = {h: dict(p) for h, p in P.items()}; was, T = {}, {}
    for h in sorted(P):
        p = P[h]; r = share.get(-(-h // 6) * 6)
        if r is None: r = 1
        for k in ("qpft", "zr", "ip"):
            if k in p: inc = np.maximum(p[k] - was.get(k, 0), 0); was[k] = p[k]; T[k] = T.get(k, 0) + inc * r; p[k] = T[k]
        for k in ("apcp", "p1"):
            if k in p: p[k] = p[k] * r
    print("town rain:", round(float(100 * np.nansum(T["qpft"]) / max(np.nansum(was["qpft"]), 1e-6))), "% of the map's in all, at least", round(100 * min(float(np.min(v)) for v in share.values())), "%", flush=True) if "qpft" in T else None; return P
def short(st, S, run, stage, order, hours, m, where, share=None):
    """The short-range run, hour by hour, each day's high and low as highlow.early() has them."""
    try:
        airports(m); P = {h: at_airports(m, values(m, S.load(run, h, None)), run + timedelta(hours=h), 1) for h in hours}
        try:
            import copy, highlow
            if st:
                q = copy.copy(st); q.p = "aimodel/"; A = m.AIRPORTS; la, lo, el = (np.array([np.nan if a[k] is None else a[k] for a in A], float) for k in ("lat", "lon", "elev")); b = time.time()
                G = highlow.early(q, run, [a["id"] for a in A], la, lo, el * .3048, "h" if stage == "h" else "agh" if "a" in stage or stage == "now" else "gh"); old = np.stack([P[h]["t2m"] for h in hours]); N = daily.near({h: dict(p) for h, p in P.items()}, run, G); d = np.stack([N[h]["t2m"] for h in hours]) - old; x = np.nanmean(abs(d)); P = N if x < 5 else P
                print("short range highs and lows:", np.isfinite(G).sum(-1).tolist(), "airports by day; the hours moved", x.round(2), "F, on average", np.nanmean(d).round(2), "" if x < 5 else "(too much, not used)", round(time.time() - b), "s", flush=True)
        except Exception as e: print("the short range keeps its own highs and lows:", type(e).__name__, str(e)[:200], flush=True)
        try: P = one_place(P, share(*(np.array([a[k] for a in m.AIRPORTS], float) for k in ("lat", "lon")))) if share else P
        except Exception as e: print("towns keep the map's rain:", type(e).__name__, str(e)[:200], flush=True)
        put(st, m, "cwxhr", run, stage, order, P, where)
    except Exception as e: print("no town files:", type(e).__name__, str(e)[:200], flush=True)
