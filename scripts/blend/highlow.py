"""Each airport's high and low for the first days of our 16-day run, from trees that learned on what the airports measured.

They see the GFS, the Euro AI and the HRRR of the same run time (never the Weather Service's forecast): each one's own high and low, the temperatures
through the day, dew point, clouds, sun, wind, snow on the ground, the air above, and each model's usual miss at the airport and around it over
the last 30 days. Learned from March 2025 to December 2026 at 1,147 airports, all four run times (data/hl-*.txt.gz; training: project files
ai-blend/highlow/). Days 1 and 2 also use both ensembles, Canada's regional model and Germany's ICON. Scores: PROJECT_NOTES.md, "Town highs and lows". daily.py puts the numbers into the airport files.

Hours are counted so that 18 is 06 UTC on the first whole day, whatever the run time. A day is 06 to 06 UTC; the HRRR also gets each airport's own
midnight to midnight, which is what the climate reports use."""
import functools, gzip, json, os, numpy as np
from datetime import timedelta
MODELS, CORE, DAYS, FEW = ("g", "a", "h"), ("a", "g", "h"), 30, 5      # GFS, Euro AI, HRRR
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
F_ = lambda k: (k - 273.15) * 1.8 + 32
FAR, MEMBERS = range(2, 7), range(1, 51, 5)                     # all seven days also see the GFS ensemble's average and ten of the Euro AI's 50 forecasts; days 3 to 7 have trees of their own
MORE = ("c", "i")                                               # every day also listens to Canada's model (days 1 and 2 the regional RDPS, then the global GDPS) and Germany's ICON, as far as they go
def first(run): return run + timedelta(hours=(6 - run.hour) % 24)
# ---- reading
T2, T10 = "2 m above ground", "10 m above ground"
GFS = {"t": ("TMP", T2, ""), "mx": ("TMAX", T2, ""), "mn": ("TMIN", T2, ""), "d": ("DPT", T2, ""), "c": ("TCDC", "entire atmosphere", "ave"), "u": ("UGRD", T10, ""), "v": ("VGRD", T10, ""), "s": ("DSWRF", "surface", "ave"),
       "t925": ("TMP", "925 mb", ""), "sn": ("SNOD", "surface", ""), "z": ("HGT", "surface", ""), "l": ("LAND", "surface", "")}
AI = {"2t": "t", "2d": "d", "tcc": "c", "10u": "u", "10v": "v", "t925": "t925"}
def jobs(run):
    s = 18 - (6 - run.hour) % 24
    return [("g", q, q - s) for q in range(18, 187, 6)] + [("a", q, q - s) for q in range(18, 187, 6)] + [("h", q, q - s) for q in range(18, 67) if q - s <= 48] + [("E", q, q - s) for q in range(24, 187, 6) if q > s] + [("N", q, q - s) for q in range(18, 187, 6)]
def wants(m, q): return ("t", "z") if m == "h" and q == 24 else ("t",) if m == "h" else ("t", *(("d", "c", "u", "v", "t925") if 18 < q <= 66 else ())) if m == "a" else ("t",) if q == 18 else ("mx", "mn", *(("t", "d", "c", "u", "v", "s", "t925") if q <= 66 else ()), *(("sn", "z", "l") if q == 24 else ()))
def fetch(run, la, lo, only=None):
    """{model_field_hour: value at every airport}. What can't be read is left out."""
    import feeds, eccodes; from extra import HRRR; from concurrent.futures import ThreadPoolExecutor; at = {}; O = {}
    def point(b, m):
        h = eccodes.codes_new_from_message(b)
        try:
            v = eccodes.codes_get_values(h)
            if m not in at: y = eccodes.codes_get_array(h, "latitudes"); x = (eccodes.codes_get_array(h, "longitudes") + 180) % 360 - 180; at[m] = np.array([np.argmin((y - a) ** 2 + ((x - o) * np.cos(np.deg2rad(a))) ** 2) for a, o in zip(la, lo)])
            return v[at[m]].astype("f4")
        finally: eccodes.codes_release(h)
    def noaa(u, W):
        ix = feeds.get(u + ".idx", tries=3); o = {}
        if not ix: return o
        L = [l.split(":") for l in ix.decode().strip().split("\n")]
        for a, l in enumerate(L):
            for k, (n, lv, st) in W.items():
                if k not in o and l[3] == n and l[4] == lv and st in l[5]: o[k] = feeds.get(u, (l[1], int(L[a + 1][1]) - 1 if a + 1 < len(L) else ""), tries=3)
        return o
    def read(j):
        m, q, h = j; W = wants(m, q) if m in MODELS else [str(n) for n in MEMBERS]
        try:
            if m == "g": return noaa(feeds.gfs_url(run, h), {k: GFS[k] for k in W})
            if m == "h": return noaa(f"{HRRR}/hrrr.{run:%Y%m%d}/conus/hrrr.t{run:%H}z.wrfsfcf{h:02d}.grib2", {k: GFS[k] for k in W})
            if m == "E": return noaa(f"{feeds.GEFS}/gefs.{run:%Y%m%d}/{run:%H}/atmos/pgrb2ap5/geavg.t{run:%H}z.pgrb2a.0p50.f{h:03d}", {k: GFS[k] for k in ("mx", "mn")})
            u = feeds.ec_url(run, h, *(("aifs-ens", "pf") if m == "N" else ("aifs-single", "fc"))); o = {}
            for l in (feeds.get(u + ".index", tries=3) or b"").decode().strip().split("\n"):
                if not l: continue
                r = json.loads(l); k = AI.get(r["param"] + (str(r.get("levelist", "")) if r["levtype"] == "pl" else "")) if m == "a" else str(r["number"]) if r["param"] == "2t" and int(r["number"]) in MEMBERS else None
                if k in W and k not in o: o[k] = feeds.get(u + ".grib2", (r["_offset"], r["_offset"] + r["_length"] - 1), tries=3)
            return o
        except Exception as e: print("highs and lows:", m, h, type(e).__name__, str(e)[:80], flush=True); return {}
    J = [j for j in jobs(run) if only is None or j[0] in only]
    with ThreadPoolExecutor(12) as X:
        for (m, q, _), o in zip(J, X.map(read, J)):
            for k, b in o.items():
                if b: O[f"{m}_{k}_{q}"] = point(b, m)
    return {**O, **(abroad(run, la, lo) if only is None else {})}
def abroad(run, la, lo):
    """Temperatures of Canada's and Germany's models in K: the RDPS (every hour, days 1 and 2), the GDPS (00Z and 12Z runs, days 3 to 7) and ICON (every third hour, to hour 180, 120 from 06Z and 18Z).
    Without one of them the forecast does without it."""
    import io, tempfile; O = {}; s = 18 - (6 - run.hour) % 24; la, lo = np.asarray(la, float), np.asarray(lo, float)
    try: import hires_abroad as ab
    except Exception as e: print("RDPS and ICON:", type(e).__name__, str(e)[:80], flush=True); return O
    def canada():
        import omfiles, requests
        H = ab.hours(run); b = requests.get(ab.base(run) + "temperature_2m.om", timeout=90); b.raise_for_status(); (y0, x0), (y1, x1), (y, x) = ab.turned(*ab.ENDS[0]), ab.turned(*ab.ENDS[1]), ab.turned(la, lo)
        y = (y - y0) / (y1 - y0) * (ab.SIZE[0] - 1); x = ((x0 - x) % 360) / (x0 - x1) * (ab.SIZE[1] - 1); ok = (y >= 0) & (y < ab.SIZE[0] - 1) & (x >= 0) & (x < ab.SIZE[1] - 1); y, x = (np.where(ok, v, 1) for v in (y, x)); Y, X = y.astype(int), x.astype(int); a, c = (y - Y)[:, None], (x - X)[:, None]; r, k = Y.min(), X.min()
        with tempfile.NamedTemporaryFile() as t: t.write(b.content); t.flush(); v = omfiles.OmFileReader(t.name)[slice(int(r), int(Y.max() + 2)), slice(int(k), int(X.max() + 2)), :]
        Y, X = Y - r, X - k; v = (v[Y, X] * (1 - c) + v[Y, X + 1] * c) * (1 - a) + (v[Y + 1, X] * (1 - c) + v[Y + 1, X + 1] * c) * a; v[~ok] = np.nan; H = H[-v.shape[1]:]
        return {f"c_t_{h + s}": (v[:, n] + 273.15).astype("f4") for n, h in enumerate(H) if 18 <= h + s <= 66}
    def world():                                               # the GDPS: one file with the whole run, from Open-Meteo's open archive (CC BY 4.0), out 5 h 50 min after the run time
        import extra, omfiles, requests
        if run.hour % 12: return {}
        b = f"{extra.OM}/cmc_gem_gdps_15km/{run:%Y/%m/%d/%H}00Z/"; H = [int((run.strptime(x[:16], "%Y-%m-%dT%H:%M") - run).total_seconds() // 3600) for x in requests.get(b + "meta.json", timeout=30).json()["valid_times"]]; w = requests.get(b + "temperature_2m.om", timeout=300); w.raise_for_status()
        with tempfile.NamedTemporaryFile() as t:
            t.write(w.content); t.flush(); f = omfiles.OmFileReader(t.name); ny, nx = f.shape[:2]; y = (la + 90) / (180 / (ny - 1)); x = (lo + 180) / (360 / nx); Y, X = y.astype(int), x.astype(int); a, c = (y - Y)[:, None], (x - X)[:, None]; r, k = Y.min(), X.min(); v = f[slice(int(r), int(Y.max() + 2)), slice(int(k), int(X.max() + 2)), :]
        Y, X = Y - r, X - k; v = (v[Y, X] * (1 - c) + v[Y, X + 1] * c) * (1 - a) + (v[Y + 1, X] * (1 - c) + v[Y + 1, X + 1] * c) * a; H = H[-v.shape[1]:]
        return {f"d_t_{h + s}": (v[:, n] + 273.15).astype("f4") for n, h in enumerate(H) if 66 <= h + s <= 186}
    def icon():
        from scipy.spatial import cKDTree; from concurrent.futures import ThreadPoolExecutor
        M = np.load(ab.MESH); r = np.radians; u = lambda a, o: np.c_[np.cos(r(a)) * np.cos(r(o)), np.cos(r(a)) * np.sin(r(o)), np.sin(r(a))]; d, i = cKDTree(u(M["lat"], M["lon"])).query(u(la, lo), k=3); w = 1 / (d + 1e-5); w /= w.sum(1, keepdims=True); H = [h for h in range(0, min(187 - s, 121 if run.hour % 12 else 181), 3) if h + s >= 18]; F = []
        if ab.kept(run): z = np.load(io.BytesIO(ab.store().get(f"{run:%Y%m%d%H}.npz")))["T_2M"]; F = [z[:, h // 3] for h in H if h <= 84]
        try:                                                   # the rest straight from the German weather service
            g = lambda h: ab.icon(run, "T_2M", h)[M["id"]]; n = len(F); F.append(g(H[n]))      # a server that's down is found out here, once
            with ThreadPoolExecutor(6) as X: F += X.map(g, H[n + 1:])
        except Exception as e:
            if not F: raise
            print("highs and lows: ICON only to hour", H[len(F) - 1], type(e).__name__, flush=True)
        return {f"i_t_{h + s}": np.where(d[:, 0] < .01, (f[i] * w).sum(1), np.nan).astype("f4") for h, f in zip(H, F)}
    for n, f in (("RDPS", canada), ("GDPS", world), ("ICON", icon)):
        try: O.update(f())
        except Exception as e: print("highs and lows:", n, type(e).__name__, str(e)[:80], flush=True)
    return O
# ---- one run's numbers by day
def zone(lo): return np.select([lo > -85.5, lo > -101.5, lo > -114.1], [5, 6, 7], 8)
def by_day(z, lo):
    """{name: value at every airport} from what fetch() gives: highs and lows in F for days 0 to 6, and what the days look like."""
    o = {}; q = z.get; TZ = zone(lo)
    def put(k, A, f): A = [q(x) for x in A]; o.update({k: f(A).astype("f4")} if all(a is not None for a in A) else {})
    for l in range(7):
        H = range(24 + 24 * l, 43 + 24 * l, 6)
        put(f"g_hi{l}", [f"g_mx_{h}" for h in H], lambda A: F_(np.max(A, 0))); put(f"g_lo{l}", [f"g_mn_{h}" for h in H], lambda A: F_(np.min(A, 0)))
        H = range(18 + 24 * l, 43 + 24 * l, 6)
        for v, f in (("hi", np.max), ("lo", np.min)):
            put(f"i_{v}{l}", [f"i_t_{h}" for h in range(18 + 24 * l, 43 + 24 * l, 3)], lambda A: F_(f(A, 0)))
            if l > 1: put(f"c_{v}{l}", [f"d_t_{h}" for h in range(18 + 24 * l, 43 + 24 * l) if h % 3 == 0 or f"d_t_{h}" in z], lambda A: F_(f(A, 0)))
        put(f"a_hs{l}", [f"a_t_{h}" for h in H], lambda A: F_(np.max(A, 0))); put(f"a_ls{l}", [f"a_t_{h}" for h in H], lambda A: F_(np.min(A, 0)))
    for l in (0, 1):
        E = [[z[f"a_t_{h}"] - z[f"g_t_{h}"] for h in (b - 6, b)] + [z[f"a_t_{b}"], z[f"a_t_{b - 6}"], z[f"g_mx_{b}"], z[f"g_mn_{b}"]] for b in range(24 + 24 * l, 43 + 24 * l, 6) if all(f"{m}_t_{h}" in z for m in "ag" for h in (b - 6, b)) and f"g_mx_{b}" in z and f"g_mn_{b}" in z]
        if len(E) == 4:                                        # the Euro AI has a temperature every 6 hours: the GFS's own peak in between, moved by how far apart the two are
            o[f"a_hi{l}"] = F_(np.max([np.maximum.reduce([e[2], e[3], e[4] + (e[0] + e[1]) / 2]) for e in E], 0)).astype("f4"); o[f"a_lo{l}"] = F_(np.min([np.minimum.reduce([e[2], e[3], e[5] + (e[0] + e[1]) / 2]) for e in E], 0)).astype("f4")
        put(f"g_lo{l}b", [f"g_mn_{36 + 24 * l}", f"g_mn_{42 + 24 * l}"], lambda A: F_(np.min(A, 0)))
        put(f"h_hi{l}", [f"h_t_{h}" for h in range(18 + 24 * l, 43 + 24 * l)], lambda A: F_(np.max(A, 0))); put(f"h_lo{l}", [f"h_t_{h}" for h in range(18 + 24 * l, 43 + 24 * l)], lambda A: F_(np.min(A, 0)))
        put(f"h_lo{l}b", [f"h_t_{h}" for h in range(32 + 24 * l, 43 + 24 * l)], lambda A: F_(np.min(A, 0)))
        for v, f in (("hi", np.max), ("lo", np.min)): put(f"c_{v}{l}", [f"c_t_{h}" for h in range(18 + 24 * l, 43 + 24 * l)], lambda A: F_(f(A, 0)))
        W = {t: [f"h_t_{h}" for h in range(12 + t + 24 * l, 37 + t + 24 * l) if h >= 18] for t in (5, 6, 7, 8)}
        if all(k in z for w in W.values() for k in w):
            for n, f in (("hi", np.max), ("lo", np.min)): o[f"hL_{n}{l}"] = F_(np.select([TZ == t for t in W], [f([z[k] for k in w], 0) for w in W.values()])).astype("f4")
        for m in "ga":
            for h in (18, 24, 30, 36, 42): put(f"{m}_t{h - 18:02d}_{l}", [f"{m}_t_{h + 24 * l}"], lambda A: F_(A[0]))
            for n, H in (("nt", (24, 30)), ("dy", (36, 42))):
                for k in ("d", "c", "s", "t925"): put(f"{m}_{k}{n}_{l}", [f"{m}_{k}_{h + 24 * l}" for h in H], lambda A: F_(np.mean(A, 0)) if k in ("d", "t925") else np.mean(A, 0))
                put(f"{m}_w{n}_{l}", [f"{m}_{k}_{h + 24 * l}" for h in H for k in "uv"], lambda A: (np.hypot(A[0], A[1]) + np.hypot(A[2], A[3])) / 2)
                for k in "uv": put(f"{m}_{k}{n}_{l}", [f"{m}_{k}_{h + 24 * l}" for h in H], lambda A: np.mean(A, 0))
    put("h_hi1p", [f"h_t_{h}" for h in range(42, 61)], lambda A: F_(np.max(A, 0))); put("h_lo1p", [f"h_t_{h}" for h in range(42, 55)], lambda A: F_(np.min(A, 0))); put("snow", ["g_sn_24"], lambda A: A[0])
    return {**o, **many(z)}
def many(z):
    """The two ensembles: the GFS's average (E), and the mean (N) and spread (Ns) of the Euro AI members' own highs and lows."""
    o = {}
    for l in range(7):
        for v, k, f in (("hi", "mx", np.max), ("lo", "mn", np.min)):
            A = [z.get(f"E_{k}_{h}") for h in range(24 + 24 * l, 43 + 24 * l, 6)]
            if all(a is not None for a in A): o[f"E_{v}{l}"] = F_(f(A, 0)).astype("f4")
            A = [[z.get(f"N_{n}_{h}") for h in range(18 + 24 * l, 43 + 24 * l, 6)] for n in MEMBERS]; A = [f(a, 0) for a in A if all(x is not None for x in a)]
            if len(A) >= 8: o[f"N_{v}{l}"] = F_(np.mean(A, 0)).astype("f4"); o[f"Ns_{v}{l}"] = (np.std(A, 0, ddof=1) * 1.8).astype("f4")
    return o
@functools.lru_cache(None)
def weights():
    with np.load(f"{HERE}/hl-far.npz") as z: return z["w"]
def blend(o, v, l, w=None):
    """Fixed weights on the GFS, its ensemble's average, the Euro AI and its members' mean; None when one of them is missing."""
    A = [o.get(k) for k in (name("g", v, l), f"E_{v}{l}", name("a", v, l), f"N_{v}{l}")]; w = weights()[int(v == "lo"), l] if w is None else w
    return None if any(a is None for a in A) else (np.stack(A, -1) @ w[:4] + w[4]).astype("f4")
def less(p, s, k, sn, kn):
    """That blend less its usual miss at the airport, or at its neighbors where nothing is measured."""
    return p - np.where(k > 0, s / (k + FEW), sn / (kn + 10))
PULL = ((((.08, .12), .125, .165), ((.10, .12), .15, .185), ((.11, .18), .16, .23), ((.08, .14), .11, .18), ((.11, .08), .13, .16), ((.13, .11), .15, .14), ((.15, .11), .22, .16)),
        (((.135, .055), .145, .095), ((.14, .085), .155, .12), ((.25, .17), .27, .23), ((.22, .15), .23, .19), ((.21, .19), .23, .21), ((.21, .11), .22, .14), ((.19, .13), .22, .19)))      # [high, low][day]: (Canada's model, ICON) when both are in, Canada's alone, ICON alone
def nudge(D, q, l):
    """How far Canada's model and ICON (both less their usual miss) pull a high (q 0) or low (1) of day l + 1. D: how far each is from ours. One of them missing: the other one counts for more."""
    a, b = (np.clip(d, -15, 15) for d in D); both, c, i = PULL[q][l]; A, B = np.isfinite(a), np.isfinite(b); return np.where(A & B, both[0] * np.nan_to_num(a) + both[1] * np.nan_to_num(b), np.where(A, c * np.nan_to_num(a), np.where(B, i * np.nan_to_num(b), 0)))
def further(o, X, h, own, v, l): return np.concatenate([X, np.stack([o[f"E_{v}{l}"] - h, o[f"N_{v}{l}"] - h, o[f"Ns_{v}{l}"], own - h], -1).astype("f4")], -1)
def name(m, v, l): return f"{m}_{v}{l}" if l < 2 or m != "a" else f"a_{v[0]}s{l}"
# ---- what the trees see
def near(la, lo):
    """The 8 closest of these airports, [airport, 8]."""
    c = np.cos(np.deg2rad(la)); P = np.stack([c * np.cos(np.deg2rad(lo)), c * np.sin(np.deg2rad(lo)), np.sin(np.deg2rad(la))], -1); return np.stack([np.argsort(-(P @ p), kind="stable")[1:9] for p in P])
def columns(o, v, l, M, S, run, day):
    """([names], [airport, column], the plain mix the trees correct). o: by_day(). M[model] = (sum, count of the last 30 days' misses, sum, count of the last 8, sum, count at the neighbors). S: el, gz, hz, gl (heights and land), la, lo."""
    n = len(S["la"]); no = np.full(n, np.nan, "f4"); X = {}; R = {}; G = {}
    for m in MODELS:
        f = o.get(name(m, v, l)); s, k, s8, k8, sn, kn = M.get(m, (np.zeros(n),) * 6)
        b = s / (k + FEW); R[m] = no if f is None else f; G[m] = R[m] - .8 * b; X[m + "_b"] = np.where(k > 0, b, np.nan); X[m + "_b8"] = np.where(k > 0, (s8 + 2 * b) / (k8 + 2) - b, np.nan); X[m + "_nb"] = np.where(kn > 0, sn / (kn + FEW), np.nan)
    C = np.stack([G[m] for m in CORE]); ok = np.isfinite(C); h = np.where(ok, C, 0).sum(0) / np.maximum(ok.sum(0), 1); h = np.where(ok.any(0), h, np.nan)
    for m in MODELS: X[m + "_c"] = R[m] - h; X[m + "_k"] = G[m] - h
    X["sd"] = np.sqrt(np.where(ok, (C - h) ** 2, 0).sum(0) / np.maximum(ok.sum(0), 1)); X["h"] = h; a = 2 * np.pi * (day.timetuple().tm_yday - 21) / 365.25
    X.update(dy=np.full(n, np.cos(a)), dys=np.full(n, np.sin(a)), la=S["la"], lo=S["lo"], el=S["el"], up=S["el"] - S["gz"], uph=S["el"] - S["hz"], land=S["gl"], run=np.full(n, (6 - run.hour) % 24), snow=o.get("snow", no))
    if l > 1: X["lead"] = np.full(n, l)
    else:
        for m in "ga":
            for h_ in (0, 6, 12, 18, 24): X[f"{m}_t{h_:02d}"] = o.get(f"{m}_t{h_:02d}_{l}", no) - h
            for k in ("d", "c", "s", "t925", "w", "u", "v"):
                if k == "s" and m == "a": continue
                for p in ("nt", "dy"): x = o.get(f"{m}_{k}{p}_{l}", no); X[f"{m}_{k}{p}"] = x - h if k in ("d", "t925") else x
        for k in ("g_lo%db", "h_lo%db", "hL_" + v + "%d"): X[k.replace("%d", "")] = o.get(k % l, no) - h
        if l: X["h_p"] = o.get(f"h_{v}1p", no) - h
    return list(X), np.stack([np.asarray(x, "f4") for x in X.values()], -1), h
# ---- live
@functools.lru_cache(None)
def trees(n):
    import lightgbm as lgb
    with gzip.open(f"{HERE}/hl-{n}.txt.gz", "rt") as f: return lgb.Booster(model_str=f.read())
@functools.lru_cache(None)
def start():
    """What the last 30 days of past runs got wrong at the 1,147 airports it learned from: counts less every day and is gone after 30."""
    with np.load(f"{HERE}/hl-start.npz") as z: return {k: z[k] for k in z.files}
def pack(o, n):
    """[model, high or low, day, airport]: MODELS, blend(), MORE."""
    no = np.full(n, np.nan); B = [[blend(o, v, l) for l in range(7)] for v in ("hi", "lo")]
    return np.stack([[[o.get(name(m, v, l), no) for l in range(7)] for v in ("hi", "lo")] for m in MODELS] + [[[no if b is None else b for b in x] for x in B]] + [[[o.get(f"{m}_{v}{l}", no) for l in range(7)] for v in ("hi", "lo")] for m in MORE])
def ghcn(year, ids, since):
    """{day: {airport: [high, low]}} F from NOAA's daily station file, for the airports that have no climate report (public domain; two or three days behind)."""
    import requests, zlib
    W = {u: i for i, u in ids.items()}; O = {}; d = zlib.decompressobj(31); rest = b""
    with requests.get(f"https://noaa-ghcn-pds.s3.amazonaws.com/csv.gz/by_year/{year}.csv.gz", stream=True, timeout=60) as r:
        if r.status_code != 200: return O
        for c in r.iter_content(1 << 20):
            *L, rest = (rest + d.decompress(c)).split(b"\n")
            for x in L:
                if x[:3] != b"USW" or x[21:25] not in (b"TMAX", b"TMIN"): continue
                q = x.decode().split(","); i = W.get(q[0])
                if i and not q[5] and q[7] in ("", "2400") and (t := f"{q[1][:4]}-{q[1][4:6]}-{q[1][6:]}") >= since: O.setdefault(t, {}).setdefault(i, [None, None])[q[2] == "TMIN"] = round(int(q[3]) * .18 + 32)
    return O
def hours(st, now, lon):
    """([warmest, coldest, reports], airport, hour) of the last three days in F from the airports' own reports, and the first hour. The Weather Service keeps the last 24 hours of
    every airport's reports; each call adds them to R2 daily/hours.npz. lon: {airport: longitude}, in the order of sorted(lon)."""
    import io, re, requests; from concurrent.futures import ThreadPoolExecutor; from datetime import datetime
    get = lambda h: requests.get(f"https://tgftp.nws.noaa.gov/data/observations/metar/cycles/{h:02d}Z.TXT", timeout=40).text
    def safe(h):
        try: return get(h)
        except Exception: return ""
    H = 72; t0 = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=H - 1); ids = sorted(lon); at = {i: k for k, i in enumerate(ids)}; A = np.full((3, len(ids), H), np.nan); A[2] = 0
    with ThreadPoolExecutor(6) as X: L = [m for x in X.map(safe, range(24)) for m in re.findall(r"(?m)^(\d{4}/\d\d/\d\d \d\d:\d\d)\n(?:METAR |SPECI )?(K\w{3}) (.*)", x)]
    for d, i, x in L:
        k = at.get(i); m = re.search(r" T([01])(\d{3})[01]\d{3}\b", x) or re.search(r" (M?)(\d\d)/(?:M?\d\d)? ", x.split(" RMK")[0] + " ")
        if k is None or not m: continue
        h = int((datetime.strptime(d, "%Y/%m/%d %H:%M") - t0).total_seconds() // 3600); c = int(m[2]) / (10 if len(m[2]) == 3 else 1) * (-1 if m[1] in ("1", "M") else 1)
        if 0 <= h < H and -50 < c < 55: f = c * 1.8 + 32; A[0, k, h] = np.fmax(A[0, k, h], f); A[1, k, h] = np.fmin(A[1, k, h], f); A[2, k, h] += 1
    if b := st.get("daily/hours.npz"):
        with np.load(io.BytesIO(b)) as z:
            g = int((datetime.strptime(str(z["t0"]), "%Y%m%d%H") - t0).total_seconds() // 3600); P = z["a"].astype(float); P[:2] = np.where(P[:2] < -9000, np.nan, P[:2] / 10); n = P.shape[2]; J = [(j, at[i]) for j, i in enumerate(z["ids"]) if i in at]; u, w = max(g, 0), min(g + n, H)
        if J and u < w: j, k = np.array(J).T; Q = P[:, j, u - g:w - g]; A[0][k, u:w] = np.fmax(A[0][k, u:w], Q[0]); A[1][k, u:w] = np.fmin(A[1][k, u:w], Q[1]); A[2][k, u:w] = np.maximum(A[2][k, u:w], Q[2])
    b = io.BytesIO(); np.savez_compressed(b, t0=np.array(f"{t0:%Y%m%d%H}"), ids=np.array(ids), a=np.stack([*np.nan_to_num(np.round(A[:2] * 10), nan=-9999), A[2]]).astype("i2")); st.put("daily/hours.npz", b.getvalue(), "application/octet-stream")
    return A, t0
def readings(st, now, lon):
    """{day: {airport: [high, low]}} F from hours(), for the days that are over: most small airports have no daily report. Reports miss the very top and bottom, by 0.7
    and 0.4 F when there is one an hour (measured at 1,147 airports), so that is put back, half of it where they come every 20 minutes."""
    A, t0 = hours(st, now, lon); ids = sorted(lon); H = A.shape[2]
    O = {}; z0 = np.round(-np.array([lon[i] for i in ids]) / 15).astype(int)
    for n in range(4):
        d = (now - timedelta(days=n)).replace(hour=0, minute=0, second=0, microsecond=0); o = {}
        for k, i in enumerate(ids):
            a = int((d - t0).total_seconds() // 3600) + int(z0[k])
            if a < 0 or a + 24 > H - 1: continue                # not whole, or not over yet
            x = A[:, k, a:a + 24]; c = np.isfinite(x[0]).sum()
            if c >= 22: e = .5 if x[2].sum() > 1.6 * c else 1.; o[i] = [round(float(np.nanmax(x[0]) + .66 * e), 1), round(float(np.nanmin(x[1]) - .38 * e), 1)]
        if o: O[d.strftime("%Y-%m-%d")] = o
    return O
def measured(st, day, reports, now, lon=None):
    """{day: {airport: [high, low]}} of the last 40 days up to `day`, kept in R2 daily/obs.json: climate reports first, NOAA's station file next, then the airport's own readings ("s": kept apart, so a report always wins)."""
    K = json.loads(st.get("daily/obs.json") or b'{"d":{}}'); D = K["d"]; iso = lambda x: x.strftime("%Y-%m-%d"); ids = json.load(open(f"{HERE}/hl-ids.json"))
    if K.get("g") != iso(now):
        try:
            since = iso(now - timedelta(days=12))
            for y in sorted({(now - timedelta(days=12)).year, now.year}):
                for t, o in ghcn(y, ids, since).items(): D[t] = {**o, **{i: v for i, v in D.get(t, {}).items() if None not in v}}
            K["g"] = iso(now)
        except Exception as e: print("highs and lows: no station file:", type(e).__name__, str(e)[:80], flush=True)
    for n in range(4):
        t = iso(day - timedelta(days=n))
        try: D[t] = {**D.get(t, {}), **{i: v for i, v in reports(t).items() if None not in v}}
        except Exception as e: print("highs and lows: no reports for", t, type(e).__name__, flush=True)
    old = iso(now - timedelta(days=42)); K["d"] = {t: o for t, o in sorted(D.items()) if t > old}; s = K.setdefault("s", {})
    try:
        for t, o in (O := readings(st, now, lon) if lon else {}).items(): s[t] = {**s.get(t, {}), **o}
        print("highs and lows: from the airports' own reports:", {t: len(o) for t, o in sorted(O.items())}, flush=True)
    except Exception as e: print("highs and lows: no airport reports:", type(e).__name__, str(e)[:80], flush=True)
    K["s"] = {t: o for t, o in sorted(s.items()) if t > old}; st.put("daily/obs.json", json.dumps(K, separators=(",", ":"))); return {t: {**K["s"].get(t, {}), **{i: v for i, v in K["d"].get(t, {}).items() if None not in v}} for t in {*K["s"], *K["d"]}}
def misses(st, run, ids, obs):
    """M for columns(), by [high or low][lead][model]: the same run time's misses on the days that were over and reported when the run was made."""
    import io
    d0 = first(run).replace(hour=0); at = {i: k for k, i in enumerate(ids)}; n = len(ids); A = np.zeros((4, 4 + len(MORE), 2, 7, n)); z = start(); c = run.hour // 6; end = z["end"].item()
    F = {k: run.strptime(k[9:19], "%Y%m%d%H") for k in st.keys("daily/hl/")}; F = {k: first(r).replace(hour=0) for k, r in F.items() if r.hour == run.hour and r < run}
    for k, s0 in F.items():
        if (d0 - s0).days > 39: continue
        with np.load(io.BytesIO(st.get(k))) as q: f, I = q["f"] / 10., [at.get(i, -1) for i in q["ids"]]
        f = np.where(f < -3000, np.nan, f); f = np.concatenate([f, np.full((A.shape[1] - len(f), *f.shape[1:]), np.nan)]); J = np.array([j for j in I if j >= 0]); f = f[..., [j >= 0 for j in I]]
        for l in range(7):
            old = (d0 - s0).days - l - 2; o = obs.get((s0 + timedelta(days=l)).strftime("%Y-%m-%d"))
            if not 0 <= old < 30 or not o: continue
            t = np.array([o.get(ids[j]) or [None, None] for j in J], float).T; e = np.clip(f[:, :, l] - t, -15, 15); ok = np.isfinite(e); e = np.where(ok, e, 0)
            A[0][:, :, l, J] += e; A[1][:, :, l, J] += ok
            if old < 8: A[2][:, :, l, J] += e; A[3][:, :, l, J] += ok
    I = [(at[i], j) for j, i in enumerate(z["ids"]) if i in at]; a, b = np.array(I).T; gone = (d0 - run.strptime(end, "%Y-%m-%d")).days
    for q, w in ((0, 30), (1, 30), (2, 8), (3, 8)):
        if 0 <= gone < w: A[q][..., a] += z["a"][c, q][..., b] * (1 - gone / w)
    return A
def forecast(st, run, ids, la, lo, el, reports, now, days=7):
    """[high or low, day, airport] in F; NaN where there is none; and usual(). Also keeps this run's own numbers for the misses to come."""
    import io
    raw = fetch(run, la, lo); z = by_day(raw, lo); f = pack(z, len(ids))
    if not all(np.isfinite(f[m]).any(-1).all() for m in (0, 1)): raise IOError("the GFS or the Euro AI isn't whole")
    A = misses(st, run, ids, measured(st, first(run) - timedelta(days=2), reports, now, dict(zip(ids, map(float, lo)))))
    b = io.BytesIO(); np.savez_compressed(b, f=np.nan_to_num(np.round(f * 10), nan=-32000).astype("i2"), ids=np.array(ids)); st.put(f"daily/hl/{run:%Y%m%d%H}.npz", b.getvalue(), "application/octet-stream"); st.drop([k for k in st.keys("daily/hl/") if k[9:19] < f"{run - timedelta(days=42):%Y%m%d%H}"])
    S = S_(raw, la, lo, el); G = predict(z, A, run, S, days)
    try: b = io.BytesIO(); np.savez_compressed(b, g=np.nan_to_num(np.round(G * 10), nan=-32000).astype("i2"), ids=np.array(ids)); st.put(f"daily/aim/{run:%Y%m%d%H}.npz", b.getvalue(), "application/octet-stream"); st.drop([k for k in st.keys("daily/aim/") if k[10:20] < f"{run - timedelta(days=3):%Y%m%d%H}"])      # for the short range (early())
    except Exception as e: print("highs and lows not left for the short range:", type(e).__name__, str(e)[:80], flush=True)
    return G, usual(A, S)
def early(st, run, ids, la, lo, el, models):
    """[high or low, day, airport] in F for the short range, whose versions come out before the 16-day run: that run's own numbers when they are in, else from the same run's models that are
    (models: "h" HRRR alone, day 1, from 06Z also day 2; "gh" with the GFS, "agh" with the Euro AI too, days 1 to 3). st: the 16-day run's storage, only read. NaN where there is none."""
    import io
    if b := st.get(f"daily/aim/{run:%Y%m%d%H}.npz"):
        with np.load(io.BytesIO(b)) as z: g = np.where(z["g"] < -3000, np.nan, z["g"] / 10.); at = {i: k for k, i in enumerate(z["ids"])}; k = np.array([at.get(i, -1) for i in ids]); print("short range highs and lows: the 16-day run's", flush=True); return np.where(k >= 0, g[..., k], np.nan)
    K = json.loads(st.get("daily/obs.json") or b'{"d":{}}'); obs = {t: {**K.get("s", {}).get(t, {}), **{i: v for i, v in K["d"].get(t, {}).items() if None not in v}} for t in {*K.get("s", {}), *K["d"]}}
    raw = fetch(run, la, lo, models); z = by_day(raw, lo); S = S_(raw, la, lo, el); s, k, s8, k8 = misses(st, run, ids, obs); had = np.flatnonzero(k[2, 0, 0] > 0); n = len(ids); out = np.full((2, 3, n), np.nan)
    if len(had) <= 20: return out
    NB = circle(S, had)
    for q, v in enumerate(("hi", "lo")):
        for l in range(3):
            M = {m: (s[j, q, l], k[j, q, l], s8[j, q, l], k8[j, q, l], s[j, q, l][NB].sum(-1), k[j, q, l][NB].sum(-1)) for j, m in enumerate(MODELS) if name(m, v, l) in z}
            if not {*models} - ({"h"} if len(models) > 1 else {""}) <= {*M}: continue      # the HRRR stops at hour 48: it's in when it reaches
            names, X, h = columns(z, v, l, M, S, run, first(run) + timedelta(days=l)); t = trees(f"{v}{l}" if "a" in models else f"{models}-{v}")
            if "a" not in models:
                X = np.concatenate([X, np.full((n, 1), l, "f4")], -1) if "lead" not in names else X; names = names + ["lead"] * ("lead" not in names); at = {x: i for i, x in enumerate(names)}; X = np.stack([X[:, at[x]] if x in at else np.full(n, np.nan, "f4") for x in t.feature_name()], -1)
            out[q, l] = h + np.clip(t.predict(X, num_threads=2), -15, 15)
    return out
def S_(z, la, lo, el):
    """Where the airports are, and how high and how much land the two models think they have there."""
    no = np.full(len(la), np.nan, "f4"); gz, hz = z.get("g_z_24", no), z.get("h_z_24", no); return dict(la=np.asarray(la, "f4"), lo=np.asarray(lo, "f4"), el=np.where(np.isfinite(el), el, hz).astype("f4"), gz=gz, hz=hz, gl=z.get("g_l_24", no))
def circle(S, had):
    """For every airport the 8 closest ones with measurements, [airport, 8]."""
    c = np.cos(np.deg2rad(S["la"])); P = np.stack([c * np.cos(np.deg2rad(S["lo"])), c * np.sin(np.deg2rad(S["lo"])), np.sin(np.deg2rad(S["la"]))], -1).astype("f8"); NB = []
    for i in range(len(P)): o = had[np.argsort(-(P[had] @ P[i]), kind="stable")[:9]]; NB.append(o[o != i][:8])
    return np.stack(NB)
def usual(A, S):
    """{high or low: F} at every airport: how far the GFS and the Euro AI usually are from the day after tomorrow's high and low there (its neighbors' where nothing is
    measured). My Forecast takes it out of the middle of the global models (FC.days in site/app.js). July to December 2026, 1,147 airports: day 2 high 2.84 to 2.32 F, low
    3.37 to 2.66, day 6 3.98 to 3.58 and 4.18 to 3.53."""
    s, k = (A[q][:2, :, 1].sum(0) for q in (0, 1)); had = np.flatnonzero(k[0] > 0)
    if len(had) <= 20: return None
    NB = circle(S, had); return np.where(k > 0, s / (k + 10), s[:, NB].sum(-1) / (k[:, NB].sum(-1) + 10))
def predict(z, A, run, S, days=7):
    s, k, s8, k8 = A; n = len(S["la"]); had = np.flatnonzero(k[0, 0, 0] > 0); out = np.full((2, days, n), np.nan); NB = None
    if len(had) > 20: NB = circle(S, had)
    for q, v in enumerate(("hi", "lo")):
        for l in range(days):
            M = {m: [s[j, q, l], k[j, q, l], s8[j, q, l], k8[j, q, l], *((s[j, q, l][NB].sum(-1), k[j, q, l][NB].sum(-1)) if NB is not None else (0 * s[j, q, l],) * 2)] for j, m in enumerate(MODELS)}
            _, X, h = columns(z, v, l, M, S, run, first(run) + timedelta(days=l)); p = blend(z, v, l); usual = lambda p, j: less(p, s[j, q, l], k[j, q, l], *((s[j, q, l][NB].sum(-1), k[j, q, l][NB].sum(-1)) if NB is not None else (0 * p, 0 * p)))
            if l not in FAR:
                t = [h + np.clip(trees(f"{v}{l}").predict(X, num_threads=2), -15, 15)]
                if p is not None: own = usual(p, 3); Y = further(z, X if l else np.pad(X, ((0, 0), (0, 1)), constant_values=np.nan), h, own, v, l); t += [h + np.clip(trees(f"near{i}-{v}").predict(Y, num_threads=2), -15, 15) for i in ("", "2")]
                out[q, l] = np.mean(t, 0)
            elif p is not None:                                   # halfway between the trees and the blend less its usual miss did best in the test; where nothing is measured the trees count for more
                own = usual(p, 3); g = np.where(k[3, q, l] > 0, .5, .25); out[q, l] = g * own + (1 - g) * (h + np.clip(trees(f"far-{v}").predict(further(z, X, h, own, v, l), num_threads=2), -15, 15))
            elif l < 3: out[q, l] = h + np.clip(trees(f"{v}{l}").predict(X, num_threads=2), -15, 15); continue
            out[q, l] += nudge([usual(z[f"{m}_{v}{l}"], j) - out[q, l] if f"{m}_{v}{l}" in z else np.full(n, np.nan) for j, m in enumerate(MORE, 4)], q, l)
    return out
