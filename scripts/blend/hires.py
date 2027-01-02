"""Our short-range model: every hour to 48 h on a 2-mile grid. It corrects and combines the HRRR (3 km) with the GFS and
Euro AI from the same run time. Trained on past runs against NOAA's 2.5 km maps of what was measured (URMA) and measured
24 h snowfall. It looks for what the global version can't see: valleys and ridges, how dry the air is before the
precipitation starts (that is what cools it), and one model with much more precipitation than the others.

python hires.py [YYYYMMDDHH] [test/ folder prefix]      what it learned is in data/hr-*.txt.gz; how: PROJECT_NOTES.md"""
import os, sys, json, gzip, time, shutil, numpy as np, eccodes
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool, get_context
from scipy.ndimage import uniform_filter as uf, maximum_filter as mf, minimum_filter as nf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feeds, extra, lock, towns, quicktrees, nowcast, hires_abroad, hires_rain, hires_temp, hires_feat as feat, hires_more as more
from feeds import get, gfs_url, ec_url
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data") + "/"
LAT = np.arange(24, 50.01, .03); LON = np.arange(-126, -64.99, .03); LAST = 48; SHOW = [*range(1, 25), *range(27, 49, 3)]      # the lower 48 states. reach() sets the hours
S = {("TMP", "2 m above ground"): "t2", ("DPT", "2 m above ground"): "d2", ("UGRD", "10 m above ground"): "u", ("VGRD", "10 m above ground"): "v", ("GUST", "surface"): "gu", ("CAPE", "surface"): "cape", ("TCDC", "entire atmosphere"): "cl", ("HPBL", "surface"): "pbl", ("REFC", "entire atmosphere"): "refc", ("MSLMA", "mean sea level"): "msl", ("HGT", "500 mb"): "z5", ("HGT", "1000 mb"): "z10"}
A = {("TMP", "925 mb"): "t925", ("DPT", "925 mb"): "d925", ("TMP", "850 mb"): "t850", ("DPT", "850 mb"): "d850", ("TMP", "700 mb"): "t700", ("DPT", "700 mb"): "d700", ("UGRD", "850 mb"): "u850", ("VGRD", "850 mb"): "v850", ("DZDT", "700 mb"): "w700"}
G = {("TMP", "2 m above ground"): "t2", ("DPT", "2 m above ground"): "d2", ("GUST", "surface"): "gu", ("TMP", "925 mb"): "t925", ("RH", "925 mb"): "r925", ("TMP", "850 mb"): "t850", ("RH", "850 mb"): "r850", ("TMP", "700 mb"): "t700", ("RH", "700 mb"): "r700"}
E = {("TMP", "surface"): "skin", ("MSTAV", "0 m underground"): "wet", ("SNOD", "surface"): "snod", ("SNOWC", "surface"): "snowc", ("VEG", "surface"): "veg", ("DSWRF", "surface"): "sun", ("DLWRF", "surface"): "dlw", ("LCDC", "low cloud layer"): "lc", ("MCDC", "middle cloud layer"): "mc", ("HCDC", "high cloud layer"): "hc", ("VIS", "surface"): "vis"}   # the ground and the sky, for temperature, dew point and gusts
TO = {"h": 48, "r": 84, "e": 60}      # how far each of NOAA's 2-mile models goes; the RRFS carries our run on from hour 49
HACC = {"APCP": "tp", "WEASD": "we", "FRZR": "fz", "ASNOW": "as"}

def grid(b):
    """A 3 km field as it comes, NaN where it has none."""
    h = eccodes.codes_new_from_message(b)
    try:
        eccodes.codes_set(h, "missingValue", 9.999e20); v = eccodes.codes_get_values(h).reshape(eccodes.codes_get(h, "Nj"), -1); v[v > 9e20] = np.nan; return v.astype("f4")
    finally: eccodes.codes_release(h)
def pieces(u, h, want, acc):
    """{field: message} of one NOAA file. Pieces next to each other are read together."""
    L = extra.index(u); W = {}; o = {}; R = []; total = f"0-{h // 24} day acc fcst" if h % 24 == 0 else f"0-{h} hour acc fcst"
    for a, l in enumerate(L):
        k = acc.get(l[3]) if l[4] == "surface" and l[5] == total else "cs" if acc is not HACC and l[3] == "CSNOW" and "ave" in l[5] else want.get((l[3], l[4]))
        if k: W.setdefault(k, a)
    for k, a in sorted(W.items(), key=lambda x: x[1]):
        s = int(L[a][1]); e = int(L[a + 1][1]) if a + 1 < len(L) else s + 8000000
        if R and s - R[-1][1] < 200000: R[-1][1] = e; R[-1][2].append((k, s, e))
        else: R.append([s, e, [(k, s, e)]])
    for s, e, ks in R:
        b = get(u, (s, e - 1))
        if b is None: continue
        for k, x, y in ks: o[k] = b[x - s:y - s]
    return o
def reach(set_):
    """How far this version goes, and the hours that get maps."""
    global SET, LAST, SHOW
    SET = set_; LAST = 84 if "r" in SET else 48; SHOW = [*range(1, 25), *range(27, LAST + 1, 3)]
def euro_ai(d, h):
    u = ec_url(d, h, "aifs-single", "fc"); ix = get(u + ".index"); o = {}
    for l in (ix or b"").decode().strip().split("\n") if ix else []:
        q = json.loads(l); p = q["param"]; lv = str(q.get("levelist", "")); k = p if p in ("tp", "sf") else {"2t": "t2", "2d": "d2"}.get(p) or (p + lv if p in ("t", "q") and q["levtype"] == "pl" and lv in ("925", "850", "700") else None)
        if k and k not in o: o[k] = get(u + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1))
    return o
EURO = False      # is the regular Euro (IFS) in this version? It's out 6 h 30 min after 06Z and 18Z, in time for "now", and 7 h 35 min after 00Z and 12Z: too late
def euro(d, h):
    """The Euro's temperature, dew point, wind, gust and pressure, or nothing when it can't be read: our forecast stands without it."""
    try:
        u = ec_url(d, h, "ifs", "fc"); o = {}; K_ = {"2t": "t2", "2d": "d2", "10u": "u", "10v": "v", "10fg": "gu", "msl": "msl"}
        for q in map(json.loads, get(u + ".index").decode().strip().split("\n")):
            k = K_.get(q["param"])
            if k and q["levtype"] == "sfc" and k not in o: o[k] = where.coarse(get(u + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1)))
        return {"n_" + k: v - 273.15 if k in ("t2", "d2") else v / 100 - 1000 if k == "msl" else v for k, v in o.items()} if {"t2", "d2", "u", "v", "msl"} <= set(o) else {}
    except Exception as e: print("  no Euro for hour", h, type(e).__name__, str(e)[:80], flush=True); return {}
WITH = dict(hgre=("ic",), hgrea=("ic", "ca"))      # the RDPS is out 4 hours after the run time, ICON after 3
ABROAD = None      # ICON and Canada's regional model (hires_abroad.Abroad) when they are in this version: hgrea and now
def nudge3(own, F, h):
    """Our temperature, dew point, wind and gust moved by what ICON and Canada's regional model (RDPS) still add, and the Euro when it's there: small trees on what our
    own had wrong, from how far each model is from us and from the models' mean. 204 runs since October 3 2026, dates left out, miss smaller on day 1 / day 2 / days 3
    and 4: temperature 1.4 / 2.1 / 3.6%, dew point 2.6 / 3.2 / 3.7%, wind 1.3 / 2.2 / 3.4%, gusts 1.1 / 2.0 / 3.2%; with the Euro 4.3, 4.5, 3.7 and 4.0% on days 3 and 4.
    The 4-hour version with ICON alone: temperature 2.2 / 3.5 / 7.6%, dew point 4.2 / 4.8 / 7.7%, wind 1.4 / 2.5 / 4.7%, gusts 1.1 / 2.4 / 5.0%.
    Returns how much the strong side of wind (half of it, else 25 mph is drawn a third too often) and gusts moves: gusts of 30 mph and more then overlap .371 instead of
    .345 on days 3 and 4, .435 / .420 on day 2."""
    M = ABROAD.surface(h)
    if EURO and value("n_t2", h) is not None: g = value("n_gu", h); M["eu"] = dict(t2=value("n_t2", h), d2=value("n_d2", h), ws=np.hypot(value("n_u", h), value("n_v", h)), gu=np.full(where.lat.size, np.nan, "f4") if g is None else g)
    Q = (("t2", "t", "t2"), ("d2", "d", "d2"), ("ws", "s", "ws"), ("gust", "g", "gu")); G = {f"{m}_{v}": M[m][v] - F[q + "m"] for m in M for _, q, v in Q}; G.update(lead=np.full(where.lat.size, h, "f4"), **{k: F[k] for k in ("oro", "land", "gx", "gy", "cy")}); up = {}
    for k, q, v in Q:
        n = ("me" if "eu" in M else "mx" if "ca" in M else "ix") + k; up[k] = ask(n, {**G, "add": own[k] - F[q + "m"], "own": own[k], **{m + "_own": M[m][v] - own[k] for m in M}}, learned(n).feature_name()); own[k] = own[k] + up[k]
    e = np.clip((h - 18) / 12, 0, 1); return {"ws": .5 * e * up["ws"], "gust": e * up["gust"]}
def nudge(own, F, h, get=None):
    """Our temperature, dew point, wind and gust moved by what the Euro still adds (small trees on what our own had wrong). 282 runs since August 13 2026, dates left
    out, miss smaller on days 3 and 4: temperature 2.2%, dew point 2.5%, wind 1.6%, gusts 2.3%. Days 1 and 2: 0.4 to 1.5%. Rain didn't gain.
    Returns how much the strong side of the gusts moves too: gusts of 30 mph and more then overlap .356 instead of .340 on days 3 and 4, .418 / .409 on day 2, nothing on day 1. Strong wind didn't gain."""
    z = get or value
    if z("n_t2", h) is None: return 0
    n = {"t2": z("n_t2", h), "d2": z("n_d2", h), "ws": np.hypot(z("n_u", h), z("n_v", h)), "gust": z("n_gu", h)}; n["gust"] = np.full_like(n["t2"], np.nan) if n["gust"] is None else n["gust"]
    G = dict(n_t2=n["t2"], n_d2=n["d2"], n_ws=n["ws"], n_gu=n["gust"], n_msl=z("n_msl", h), lead=np.full_like(n["t2"], h), **{k: F[k] for k in ("oro", "land", "gx", "gy", "cy")})
    for k, q in (("t2", "t"), ("d2", "d"), ("ws", "s"), ("gust", "g")):
        m = F[q + "m"]; X = {**G, "n_own": n[k] - own[k], "n_mean": n[k] - m, "add": own[k] - m, "own": own[k]}; add = ask("eu" + k, X, learned("eu" + k).feature_name()); own[k] = own[k] + add
    return add * np.clip((h - 18) / 12, 0, 1)

class Place:
    """Where our grid's points are on the other grids, and what the ground is like there."""
    def __init__(s, run):
        from scipy.spatial import cKDTree
        u = extra.url("hrrr", run, 6); L = extra.index(u); b = extra.piece(u, L, "HGT", "surface"); oro = grid(b); land = grid(extra.piece(u, L, "LAND", "surface"))
        h = eccodes.codes_new_from_message(b); la, lo = eccodes.codes_get_array(h, "latitudes"), (eccodes.codes_get_array(h, "longitudes") + 180) % 360 - 180; eccodes.codes_release(h)
        LA, LO = np.meshgrid(LAT, LON, indexing="ij"); s.shape = LA.shape; s.oro = oro; c = np.cos(np.deg2rad(39)); far, i = cKDTree(np.c_[la, lo * c]).query(np.c_[LA.ravel(), LO.ravel() * c], workers=-1); s.none = far > .06
        s.i, s.j = np.unravel_index(i, oro.shape); s.lat, s.lon = la[i], lo[i]; a = lambda v: v[s.i, s.j].astype("f4"); gy, gx = np.gradient(uf(oro, 9), 3000.)
        s.P = dict(oro=a(oro), oromax=a(mf(oro, 21)), oromin=a(nf(oro, 21)), land=a(uf(land, 9)), gx=a(gx), gy=a(gy), lat=s.lat.astype("f4"), lon=s.lon.astype("f4"), **{f"oro{n}": a(uf(oro, n)) for n in (5, 15, 41)})
    def fine(s, b, wide=False):
        v = grid(b); a = lambda x: x[s.i, s.j].astype("f4")
        if not wide: return a(v)
        z = np.nan_to_num(v); return a(v), a(uf(z, 9)), a(uf(z, 41)), a(mf(z, 9))
    def coarse(s, b):
        v, l0 = feeds.values(b); y = (90 - s.lat) * 4; x = ((s.lon - l0) % 360) * 4; i = y.astype(int); j = x.astype(int); a = y - i; c = x - j; n = v.shape[1]
        return (v[i, j % n] * (1 - a) * (1 - c) + v[i + 1, j % n] * a * (1 - c) + v[i, (j + 1) % n] * (1 - a) * c + v[i + 1, (j + 1) % n] * a * c).astype("f4")

run = where = None; SPOT = {}; Z = {}; SET = "hga"; DIR = ""
def read(h):
    """NOAA puts HRRR hours online out of order, so an early hour can come after the last one: wait up to 10 minutes for it."""
    for i in range(21):
        try: return read1(h)
        except Exception as e:
            if i == 20: raise
            print("  hour", h, "not there yet:", type(e).__name__, str(e)[:80], flush=True); time.sleep(30)
def read1(h):
    """Everything about one hour, on our grid. The HRRR has to be there; the others when they are out."""
    f = f"{DIR}/in{h}.npz"
    if os.path.exists(f): return
    if "r" in SET: return read2(h, f)
    o = {}; full = h % 6 == 0; H = pieces(extra.url("hrrr", run, h), h, {**S, **(A if full else {}), **(E if h % 3 == 0 else {})}, HACC)
    if "t2" not in H or "tp" not in H: raise IOError(f"HRRR hour {h} isn't complete")
    for k, b in H.items():
        if k in ("t2", "tp", "as", "refc") and h % 3 == 0: o[f"h_{k}"], o[f"h_{k}m"], o[f"h_{k}w"], x = where.fine(b, True); o.update({"h_tpx": x} if k == "tp" else {})
        else: o[f"h_{k}"] = where.fine(b)
    if "g" in SET:
        for k, b in pieces(gfs_url(run, h), h, (G if full else {q: n for q, n in G.items() if n in ("t2", "d2", "gu")}) if h % 3 == 0 else {}, {"APCP": "tp"}).items(): o[f"g_{k}"] = where.coarse(b)
    if "a" in SET and full:
        for k, b in euro_ai(run, h).items(): o[f"a_{k}"] = where.coarse(b)
    np.savez(f + ".t.npz", **o); os.replace(f + ".t.npz", f)
_uses = {}
def uses():
    """What the versions with the RRFS and REFS need of each field: "all" points, or only every "second" one. Nothing else is kept: a run would take 30 GB."""
    if not _uses:
        P = {k: v[:1] for k, v in where.P.items()}; one = np.ones(1, "f4"); ask_ = lambda how: lambda k, h: _uses.setdefault(k, how) and one
        for F in (more.surface, more.rain): F(ask_("all"), P, 12, 0, 1)
        for m in "hr": [ask_("all")(f"{m}_{k}", 0) for k in ("t2", "d2", "u", "v", "gu", "tp", "refc", "msl", "z5", "z10", "us6", "vs6")]
        [ask_("all")(k, 0) for k in ("g_z5", "g_z10")]; [F(ask_("second"), P, 12, 0, 1) for F in (more.sky, more.storm)]
    return _uses
def second():
    """Every second point each way."""
    a = np.zeros(where.shape, bool); a[::2, ::2] = True; return np.flatnonzero(a.ravel())
def read2(h, f):
    """The same for the versions with the RRFS and REFS: their fields are read by hires_more.py, with the names the trees learned."""
    U = uses(); half = second()
    o = {}; some = h % 3 == 0
    for m in SET:
        if h > TO.get(m, 999) or (m in "eg" and not some) or (m == "a" and h % 6) or (m == "r" and h < 48 and not some): continue
        B = more.fields(m, run, h)
        if m == ("h" if h <= 48 else "r") and not {"t2", "tp", "u", "v", "refc", "gu"} <= set(B): raise IOError(f"{m} hour {h} isn't complete")
        for k, b in B.items():
            if not b: continue
            for q, v in (more.around(m, k, grid(b), lambda x: x[where.i, where.j].astype("f4"), where.oro) if m in "hre" else {k: where.coarse(b)}).items():
                u = U.get(f"{m}_{q}")
                if u: o[f"{m}_{q}"] = more.small(f"{m}_{q}", v if u == "all" else v[half])
    if EURO and some: o.update(euro(run, h))
    np.savez(f + ".t.npz", **o); os.replace(f + ".t.npz", f)
def value(k, h):
    if h not in Z: Z[h] = {"": np.load(f"{DIR}/in{h}.npz")}
    z = Z[h]
    if k not in z: v = z[""]; v = v[k] if k in v.files else None; z[k] = more.big(k, v) if v is not None and v.dtype == "f2" else v
    return z[k]
def base(k, h):
    """The 2-mile model our own numbers are drawn on: the HRRR to hour 48, the RRFS after it. Pressure heights come from the GFS then."""
    if h <= 48: return value("h_" + k, h)
    return value(("g_" if k in ("z5", "z10") else "r_") + k, h)
def ours(C, k, h, last):
    """How far our k is from the base model's at hour h, between our two nearest looks."""
    a, b, f = around(h, last); m = "h" if h <= 48 else "r"; g = lambda c: c.get(f"c_{m}_{k}", c.get("c_" + k)); return g(C[a]) if f == 0 else (1 - f) * g(C[a]) + f * g(C[b])

_m = {}; TREES = ("t2", "d2", "gust", "gusthi", "ws", "wshi", "pr", "type", "snow", *("o" + k for k in feat.ODDS)); SPECIAL = ("prfar", "snowbig", "ceil", "vis", *more.STORM, *more.ICE)      # SPECIAL: only the versions with the RRFS and REFS have these
def learned(k):
    if k not in _m:
        f = f"{DATA}hr-{k}-{SET}.txt.gz"
        try: _m[k] = quicktrees.Trees(f)
        except Exception:
            import lightgbm as lgb
            _m[k] = lgb.Booster(model_str=gzip.open(f, "rt").read())
    return _m[k]
def network(k):
    """The small neural network that our trees for k are mixed with (hires_more.Network), or None when this version has none. PROJECT_NOTES.md, "A network next to the trees"."""
    f = f"{DATA}hr-net-{k}-{SET}.npz"
    if "net-" + k not in _m: _m["net-" + k] = more.Network(f) if os.path.exists(f) else None
    return _m["net-" + k]
def ask(k, F, names, at=None, fill=0., n=2):
    """What a set of trees says. at: only these points matter, the others get fill (saves a third of the work)."""
    m = learned(k)
    if at is not None:
        j = np.flatnonzero(at); a = ask(k, {q: F[q][j] for q in names}, names, None, fill, n) if j.size else np.zeros((0, m.num_model_per_iteration())).squeeze(); o = np.full((at.size, *a.shape[1:]), fill, "f8"); o[j] = a; return o
    return np.concatenate([m.predict(np.stack([F[q][i:i + 250000] for q in names], 1), num_threads=n) for i in range(0, len(F[names[0]]), 250000)])
def lean(a, hi, h, lo, wide, top, u=2.237):
    """The best guess misses strong wind: from lo mph up it leans to the high side (the 75th percentile). Past day 2 that is still too low for the strongest
    wind, so it gets up to a fifth more of what is above top mph. 260 runs, five stretches left out: PROJECT_NOTES.md, "Stronger wind". Gusts lean fully from 38 mph up, not from 32: 30 mph was drawn on 1.2 times the real area."""
    e = np.clip((h - 48) / 15, 0, 1); hi = hi + .2 * e * np.maximum(hi - top / u, 0); r = np.clip((hi * u - lo) / (wide - 2 * e), 0, 1); return a * (1 - r) + np.maximum(hi, a) * r
def netted(h, T, t):
    """The trees' precipitation types (T) mixed with the network's that reads the GFS's whole maps (icenet.py), where something falls. Without the network or a GFS field the trees' stay.
    647,901 airport reports since November 2024 that neither had seen, trees / mixed: right within 4 C of freezing .867 / .868, overlap snow .901 / .903, freezing rain .229 / .248
    (called 1.39 / 1.22 times as often as seen), sleet .074 / .115. Plain half and half was worse for rain and snow."""
    try:
        import icenet
        if SET not in more.TYPE or not icenet.J or not os.path.exists(icenet.file()): return T
        from scipy.ndimage import map_coordinates
        n = icenet.chances(icenet.fields(run, h)); j = np.flatnonzero(np.isfinite(T).all(1)); y, x = (52 - where.lat[j]) * 4, (where.lon[j] + 128) * 4; w = np.clip((np.minimum(np.minimum(y, 120 - y), np.minimum(x, 252 - x)) + 1) / 9, 0, 1)[:, None]      # eases into the trees' own at the network's edge
        if not np.isfinite(n).all(): raise ValueError("gaps")
        o = T.copy(); o[j] = (1 - w) * T[j] / T[j].sum(1, keepdims=True) + w * more.types(T[j], np.stack([map_coordinates(a, (y, x), order=1, mode="nearest") for a in n], 1), t[j], SET); return o
    except Exception as e: print("  precipitation type network left out at hour", h, type(e).__name__, str(e)[:100], flush=True); return T
def step2(h):
    """Every 3 hours with all five models: temperature, dew point, wind, gusts, cloud ceiling, visibility and storm fuel; every 6 the precipitation."""
    v = run + timedelta(hours=h); when = (h, v.hour, v.timetuple().tm_yday); o = {}; F = more.surface(value, where.P, *when); nm = lambda k: learned(k).feature_name()
    for m in ("h", "r"):
        if value(m + "_t2", h) is None or (m == "r" and h < 48): continue
        o.update({f"c_{m}_{k}": -F[m + q] for k, q in (("t2", "t"), ("d2", "d"), ("ws", "s"), ("gust", "g"))})
    own = {k: F[q + "m"] + ask(k, F, nm(k)) for k, q in (("t2", "t"), ("d2", "d"), ("ws", "s"), ("gust", "g"))}
    if N := network("surface"):
        for (k, q, w), v in zip((("t2", "t", .65), ("d2", "d", .65), ("ws", "s", 0), ("gust", "g", .5)), N(F).T): own[k] = (1 - w) * own[k] + w * (F[q + "m"] + v)
    up = nudge3(own, F, h) if ABROAD else {"gust": nudge(own, F, h) if EURO else 0}
    if "a" in SET: own["t2"] = own["t2"] + hires_temp.move(run, h, own["t2"], F, where.lat, where.lon, ask)
    own["d2"] = own["d2"] - more.drier(own["t2"], own["d2"], when[1], where, F["land"])
    b = more.windy(where, F["land"]); own["ws"] = np.maximum(own["ws"] + b, 0); b = np.where(b > 0, b / 2, b); up["ws"] = up.get("ws", 0) + b      # the strong side goes up half as far
    for k, q, *w in (("ws", "s", 10, 10, 18), ("gust", "g", 20, 18, 30)): own[k] = lean(own[k], F[q + "m"] + ask(k + "hi", F, nm(k + "hi"), own[k] > (2.5 if k == "ws" else 4)) + up.get(k, 0), h, *w)
    for k in o: o[k] = (o[k] + own[k.split("_")[2]]).astype("f4")
    del F; o.update(special(h, when))
    if h % 6 == 0:
        F = more.rain(value, where.P, *when); old = more.rain(lambda k, x: None if k[0] in "re" else value(k, x), where.P, *when)      # without the RRFS and REFS: they made freezing rain worse, and heavy rain after hour 60
        k, G = ("pr", F) if h <= 60 else ("prfar", old); q = ask(k, G, nm(k))
        if N := network(k): j = np.flatnonzero((q > .03) | (np.nan_to_num(G["px3"]) > .02)); q[j] = .5 * q[j] + .5 * N({x: G[x][j] for x in {*N.names, *N.minus.values()}})[:, 0]      # dry places (six in ten) stay the trees': same score, far less work
        if ABROAD: q = hires_abroad.rain(ABROAD, q, h)
        q = np.maximum(q, 0) ** 2; o["q"] = q.astype("f4"); o["parts"] = np.stack([F[m + "p"] for m in "hrga" if np.isfinite(F[m + "p"]).any()]); o["sum"] = {k: F[k].astype("f2") for k in more.SUM}
        for n, m in (("dp", "h"), ("dpr", "r")):      # sea level pressure: what the GFS and the Euro AI add to the 2-mile model each hour is drawn on
            if (h <= 48 if m == "h" else h >= 48) and (b := value(m + "_msl", h)) is not None and (b := more.pressure(run, h, b, where, "a" in SET)) is not None: o[n] = b
        if "a" in SET and (p := hires_rain.chances(run, h, where.lat, where.lon)) is not None: o["heavy"] = p
        o["type"] = ask("type", old, nm("type"), (q > .02) | (np.nan_to_num(F["px3"]) > .1), np.nan).astype("f4"); o["type"] = netted(h, o["type"], F["tm3"])
        if "r" in SET: at = (np.nan_to_num(F["px3"]) > .1) & (F["tm3"] > -14) & (F["tm3"] < 6); o.update({k: ask(k, F, nm(k), at).astype("f4") for k in more.ICE})
    Z.clear(); return h, o
def step(h):
    """Our own temperature, dew point and gust every 3 hours, and the 6 hours' precipitation and snowfall."""
    if "r" in SET: return step2(h)
    v = run + timedelta(hours=h); doy = v.timetuple().tm_yday; o = {}; F = feat.step(value, where.P, h, v.hour, doy, False)
    for k in E.values(): e = value("h_" + k, h); F["e_" + k] = np.full(where.lat.size, np.nan, "f4") if e is None else e - value("h_t2", h) if k == "skin" else np.minimum(e, 2e4) if k == "vis" else e
    mean = lambda q: np.nanmean(np.stack([F[m + q] for m in "hgai"]), 0)
    for k, base, own in (("t2", F["tm"], "ht"), ("d2", mean("d"), "hd"), ("gust", np.nanmean(np.stack([F["hg"], F["gg"]]), 0), "hg")): o["c_" + k] = (base + ask(k, F, learned(k).feature_name()) - F[own]).astype("f4")
    o["c_d2"] = o["c_d2"] - more.drier(F["ht"] + o["c_t2"], F["hd"] + o["c_d2"], v.hour, where, where.P["land"])
    windy = F["hg"] + o["c_gust"] > 5
    hi = base + ask("gusthi", F, learned("gusthi").feature_name(), windy); r = np.clip((hi * 2.237 - 25) / 15, 0, 1) * windy; o["c_gust"] = (o["c_gust"] * (1 - r) + (hi - F["hg"]) * r).astype("f4")      # the best guess alone misses 7 in 10 strong gusts: lean to the high side from 25 mph up
    F["ws"] = np.hypot(F["hu"], F["hv"]); a = F["ws"] + ask("ws", F, learned("ws").feature_name()); windy = np.maximum(a, F["ws"]) > 4      # wind speed the same way: high side from 14 mph up
    hi = np.maximum(F["ws"] + ask("wshi", F, learned("wshi").feature_name(), windy), a); r = np.clip((hi * 2.237 - 14) / 8, 0, 1) * windy; o["c_ws"] = (a * (1 - r) + hi * r - F["ws"]).astype("f4")
    if h % 6 == 0:
        F = feat.step(value, where.P, h, v.hour, doy, True); N = list(F); q = np.maximum(ask("pr", F, N), 0) ** 2; o["q"] = q.astype("f4"); o["parts"] = np.stack([F[m + "p"] for m in "hga" if np.isfinite(F[m + "p"]).any()])
        o["type"] = ask("type", F, learned("type").feature_name(), (q > .02) | (np.nan_to_num(F["px"]) > .1), np.nan).astype("f4")       # odds of rain, snow, freezing rain, sleet, from airports' reports
        o["sum"] = {k: F[k] for k in feat.SUM}
    Z.clear(); return h, o
def snowfall(a):
    """Inches in the 6 hours ending at h. S: the four steps of its 24 hours."""
    h, S = a; v = run + timedelta(hours=h); S = [{k: x.astype("f4") for k, x in s.items()} for s in S]
    if "r" in SET:
        F = more.near(more.rain(value, where.P, h, v.hour, v.timetuple().tm_yday), S, (h - 6) // 6 % 4); px = np.nan_to_num(F["px3"]); Z.clear()
        return h, (np.clip(ask("snow", F, learned("snow").feature_name(), px > 0), 0, 40) * px / 25.4).astype("f4")
    F = feat.near(feat.step(value, where.P, h, v.hour, v.timetuple().tm_yday, True), S, (h - 6) // 6 % 4); px = np.nan_to_num(F["px"]); Z.clear()
    return h, (np.clip(ask("snow", F, learned("snow").feature_name(), px > 0), 0, 40) * px / 25.4).astype("f4")
def snow_all(C, last):
    """Adds the snowfall to every 6-hour step up to hour last."""
    J = []; N_ = more.NEAR if "r" in SET else feat.NEAR
    for h in range(6, last + 1, 6): e = min((h + 23) // 24 * 24, max(last, 24)); W = [x for x in range(e - 18, e + 1, 6)]; J.append((h, [{k: C[x]["sum"][k] if x in C else np.full(where.lat.size, np.nan, "f4") for k in N_} for x in W]))
    with Pool(2) as P: [C[h].update(snow=s) for h, s in P.map(snowfall, J, chunksize=1)]
    raw = {x: C[x]["snow"] for x in C if "snow" in C[x]}; ends = [*range(24, last + 1, 24), *([last] if last % 24 else [])]; less = lambda v: more.dust(v, where.P["oro41"] - where.P["oro"], where.lon) / np.maximum(v, 1e-6)
    if "e" not in SET:
        for e in ends if "g" in SET and last >= 24 else ():          # the odds keep the trees' own total ("snow0")
            g = less(sum(raw[x] for x in range(e - 18, e + 1, 6)))
            for x in range(e - 18, e + 1, 6):
                if x > (e - 1) // 24 * 24: C[x]["snow0"] = raw[x]; C[x]["snow"] = (raw[x] * g).astype("f4")
        return
    with Pool(2) as P: A = P.map(snowy, [(e, [C[x]["sum"] for x in range(e - 18, e + 1, 6)], sum(raw[x] for x in range(e - 18, e + 1, 6))) for e in ends], chunksize=1)
    big, second = ({a[0]: a[i] for a in A} for i in (1, 2))
    for e in range(24, last + 24, 24):          # the odds were learned from a day's total that leans to the REFS: that one stays theirs ("snow0")
        W = [x for x in range(e - 18, e + 1, 6) if x in C and np.isfinite(C[x]["sum"]["eas"]).any()]
        if not W: continue
        R = [np.nan_to_num(C[x]["sum"]["eas"].astype("f4")) / 25.4 for x in W]; o, r = sum(raw[x] for x in W), sum(R); v = more.lean(o, r); k = np.where(np.abs(r - o) > .01, (v - o) / np.where(np.abs(r - o) > .01, r - o, 1), 0)      # v = o + k (r - o)
        for x, q in zip(W, R): C[x]["snow0"] = (raw[x] * (1 - k) + k * q).astype("f4")
    for e in ends:          # what the maps show. The last, short day takes its lift from the 24 hours before the end
        W = list(range(e - 18, e + 1, 6)); mine = [x for x in W if x > (e - 1) // 24 * 24]; o = sum(raw[x] for x in W); R = [C[x]["sum"]["eas"].astype("f4") / 25.4 for x in W]; ok = np.isfinite(np.stack(R)).all(0); r = np.where(ok, sum(np.nan_to_num(q) for q in R), o); v = more.day(o, big[e], r, e)
        k = np.where(o < .1, 1, 0) * (r > .1)          # shares of the four steps: ours, or the REFS's where we have next to nothing
        if ABROAD: new, T = hires_abroad.snow(ABROAD, v, W); t = sum(T.values())
        t24 = new if ABROAD else v; g = less(t24) * more.foot(t24, second[e])
        for x, q in zip(W, R):
            if x not in mine: continue
            s = np.where(k, np.nan_to_num(q) / np.maximum(r, .1), raw[x] / np.maximum(o, 1e-6)); C[x]["snow"] = np.where(np.abs(v - o) > 1e-3, v * s, raw[x]).astype("f4")
            if ABROAD: C[x].setdefault("snow0", C[x]["snow"]); C[x]["snow"] = np.where(np.abs(new - v) > 1e-3, new * np.where((o < .1) & (r <= .1), T[x] / np.maximum(t, 1e-6), s), C[x]["snow"]).astype("f4")      # the odds keep what they learned from; where neither we nor the REFS have snow, theirs say when
            C[x].setdefault("snow0", C[x]["snow"]); C[x]["snow"] = (C[x]["snow"] * g).astype("f4")
def snowy(a):
    """Inches in the 24 hours ending at e, from trees trained only on days with 2 in or more around. ours: the 6-hour trees' total."""
    e, S, ours = a; F = more.odds(lambda k: np.stack([s[k].astype("f4") for s in S], 1), ours, where.P["oro"], where.P["oro"] - where.P["oro41"], e, [m for m in "hga" if m in SET])
    b = ask("snowbig", F, learned("snowbig").feature_name(), (F["mx"] >= 2) | (ours >= 1.5), np.nan); two = np.sort(np.nan_to_num(np.stack([F[k] for k in ("hr", "gf", "ai", "rr", "er") if k in F])), 0)[-2]
    return e, np.where(np.isfinite(b), np.maximum(b, 0), ours).astype("f4"), two.astype("f4")
OFTEN = {}      # what falls as often as our trees say this much (data/hr-often.json)
CUTS = {}      # ceiling and visibility: how likely "below this" has to be before the map says so (data/hr-sky.json)
def height(k, p):
    """The ceiling (ft) or visibility (mi) from the odds of being below each step. p: (spots, steps). NaN: none, or 7 miles and more."""
    if not CUTS: CUTS.update(json.load(open(f"{DATA}hr-sky.json")))
    t = np.log(np.array(CUTS[k]["steps"], "f8")); d = np.maximum.accumulate(p - np.array(CUTS[k]["cuts"]), 1); i = (d >= 0).argmax(1); j = np.maximum(i - 1, 0); n = np.arange(len(p)); f = np.where(i > 0, -d[n, j] / np.maximum(d[n, i] - d[n, j], 1e-6), 0)
    return np.where(d[:, -1] < 0, np.nan, np.exp(np.where(i > 0, t[j] + (t[i] - t[j]) * np.clip(f, 0, 1), t[0]))).astype("f4")
def special(h, when):
    """Ceiling, visibility, CAPE, shear and helicity, on every second point (they need the most trees)."""
    sub = second(); P = {k: v[sub] for k, v in where.P.items()}; get = lambda k, x: (lambda v: v if v is None or v.size == sub.size else v[sub])(value(k, x)); o = {}
    F = more.sky(get, P, *when)
    N = network("sky"); N = N(F) if N else None
    for j, k in enumerate(("ceil", "vis")): p = np.cumsum(ask(k, F, learned(k).feature_name()), 1)[:, :-1]; o["x_" + k] = height(k, p if N is None else .5 * p + .5 * N[:, 7 * j:7 * j + 7])
    if h % 6 == 0:
        F = more.storm(get, P, *when)
        N = network("storm"); N = N(F) if N else None
        for j, (k, b) in enumerate(more.STORM.items()):
            a = F[b] + ask(k, F, learned(k).feature_name()); cap = k in ("ml", "mu", "sb"); a = np.where(np.fmax(F[b], a) < 25, 0, np.maximum(a, 0)) if cap else a
            if N is not None:      # half the network, but for CAPE nothing of it from 2,500 up: it draws the extremes too low
                v = F[b] + N[:, j]; v = np.maximum(v, 0) if cap else v; m = a + (.5 * np.clip((2500 - np.maximum(a, v)) / 1500, 0, 1) if cap else .5) * (v - a); a = np.where(np.maximum(a, m) < 25, 0, m) if cap else m
            o["x_" + k] = storms(k, a, h).astype("f4")
    return o
def full(v):
    """From every second point to all of them."""
    a = v.reshape(-(-where.shape[0] // 2), -1); i = np.arange(where.shape[0]) / 2; j = np.arange(where.shape[1]) / 2; y = np.minimum(i.astype(int), a.shape[0] - 1); x = np.minimum(j.astype(int), a.shape[1] - 1); y1 = np.minimum(y + 1, a.shape[0] - 1); x1 = np.minimum(x + 1, a.shape[1] - 1); fy = (i - y)[:, None]; fx = j - x
    return ((a[y][:, x] * (1 - fx) + a[y][:, x1] * fx) * (1 - fy) + (a[y1][:, x] * (1 - fx) + a[y1][:, x1] * fx) * fy).ravel().astype("f4")
def shown(C, h):
    """The special fields at hour h, between the two nearest looks."""
    o = {}; a, b, f = around(h, LAST); e, g = max(h // 6 * 6, 6), min(max(-(-h // 6) * 6, 6), LAST); w = 0 if e == g else (h - e) / 6; far = {"ceil": 3e4, "vis": 10.}
    for k in far: x, y = (np.log(np.nan_to_num(C[q]["x_" + k], nan=far[k])) for q in (a, b)); v = np.exp((1 - f) * full(x) + f * full(y)); o[k] = np.where(v < far[k] * (.5 if k == "ceil" else .75), v, far[k])
    x = {k: full((1 - w) * C[e]["x_" + k] + w * C[g]["x_" + k]) for k in more.STORM}; u, v = value(("h" if h <= 48 else "r") + "_us6", h), value(("h" if h <= 48 else "r") + "_vs6", h)
    o.update(cape=x["sb"], mlcape=x["ml"], mucape=x["mu"], hlcy1=x["srh1"], hlcy3=x["srh3"])
    if u is not None: s = np.maximum(np.hypot(u, v), .5); o.update(ushr6=u / s * x["s6"], vshr6=v / s * x["s6"])
    return o
def odds(a):
    """The high end (1 in 10 chance of more, inches) and the chance of 3, 6 and 12 inches in the 24 hours ending at e, from past storms where the models looked like this."""
    e, S, ours = a; have = [m for m in "hga" if m in SET]; F = (more if "r" in SET else feat).odds(lambda k: np.stack([s[k].astype("f4") for s in S], 1), ours, where.P["oro"], where.P["oro"] - where.P["oro41"], e, have); N = list(F)
    dry = np.maximum(ours, F["mx"]) < .05; o = {k: ask("o" + k, F, N, ~dry).astype("f4") for k in feat.ODDS}
    j = np.flatnonzero(~dry)
    if SET == "hgrea" and j.size and (M := more.ensemble(DIR, e, where.lat[j], where.lon[j])):      # the chance of 6 inches also from 25 Euro AI ensemble members. Totals and the other odds didn't gain from them
        G = {k: v[j] for k, v in F.items()} | M; o["p6"][j] = ask("op6e", G, learned("op6e").feature_name())
    for k in o: o[k] = np.where(dry, 0, np.maximum(o[k], ours) if k == "hi" else np.clip(o[k], 0, 1))
    if ABROAD and "ca" in ABROAD.models: o["p3"] = hires_abroad.odds3(ABROAD, o["p3"], ours, e)
    o["p6"] = np.minimum(o["p6"], o["p3"]); o["p12"] = np.minimum(o["p12"], o["p6"]); return e, o

def spread(q, parts):
    """The amounts single forecasts have, laid out where ours puts the precipitation: an average is too flat."""
    s = np.sort(parts.ravel())[::-1]; n = len(parts); a = s[n // 2::n][:q.size]; o = np.argsort(-(q + 1e-6 * parts.mean(0)), kind="stable"); r = np.empty(q.size, "f4"); r[o] = a; return .5 * r + .5 * q * float(a.mean() / max(q.mean(), 1e-6))
def halves(q, parts):
    """The same for the East and the West on their own, eased together over the Plains: mountain precipitation has other amounts."""
    lon = where.lon; e, w = lon >= -103, lon <= -97; o = np.zeros(q.size, "f4"); f = np.clip((lon + 103) / 6, 0, 1); o[e] += f[e] * spread(q[e], parts[:, e]); o[w] += (1 - f[w]) * spread(q[w], parts[:, w]); return o
def often(k, v, h):
    """Our amount turned into the one that falls as often, by hours ahead (data/hr-often.json, from left-out predictions): averaging draws strong things on too
    little of the map and weak ones on too much. None: no curve for this map or version. Learn them again whenever those trees change."""
    if not OFTEN: OFTEN.update(json.load(open(f"{DATA}hr-often.json")))
    if not (r := OFTEN.get(SET, {}).get(k)): return None
    i = np.interp(h, r["hours"], range(len(r["hours"]))); a = int(i); b = min(a + 1, len(r["hours"]) - 1); x = np.array(r["ours"]); y = (1 - i + a) * np.array(r["falls"][a]) + (i - a) * np.array(r["falls"][b])
    if k == "rain": x, y = np.r_[0, x], np.r_[0, y]
    return np.where(v > x[-1], v + y[-1] - x[-1], np.interp(v, x, y)).astype("f4")
def amounts(q, parts, h, heavy=None):
    """The precipitation of the 6 hours ending at h, halfway between halves() and often(). halves() alone drew 1 inch on 5 to 6 tenths of the area where it
    fell. PROJECT_NOTES.md, "Heavier rain"."""
    o = halves(q, parts); n = often("rain", q, h); o = more.downpours(o if n is None else .5 * o + .5 * n, parts, where.lon); o = o if heavy is None else hires_rain.steer(o, heavy, where.lon, h); return more.gauged(o, where, run + timedelta(hours=h))
def storms(k, v, h):
    """CAPE as often as at the balloons; for helicity half of the way and only the strong end."""
    n = often(k, v, h); return v if n is None else n if k in ("ml", "mu", "sb") else v if k == "s6" else v + .5 * (n - v) * np.clip((v - 50) / 50, 0, 1)
def keep(h, F):
    """An hour's finished fields go to disk: all of them don't fit in memory. Hours without maps keep what the grading needs."""
    o = {}
    for k, v in F.items():
        if v is None or not (h in SHOW or k[:2] in ("g_", "s_")): continue
        f = f"{DIR}/{k}-{h}.npy"; np.save(f, v.reshape(where.shape) if k == "s_k" else np.where(where.none, np.nan, v).reshape(where.shape).astype("f2" if k in ("s_p", "s_g") else "f4")); o[k] = np.load(f, mmap_mode="r")
    return o
def kind(a, b, f, t):
    """0 rain, 1 snow, 2 freezing rain, 3 sleet, for an hour a share f of the way between two 6-hourly looks. t: our 2 m temperature (K)."""
    if a is not None: a, b = np.where(np.isnan(a), b, a), np.where(np.isnan(b), a, b)      # a dry look has none: the other one counts
    c = np.nan_to_num((b if a is None else (1 - f) * a + f * b) * np.array([1, 1, 1.5, 1.5], "f4")).argmax(1)
    return np.where((c == 2) & (t > 273.65), 0, np.where((c == 0) & (t < 272.6), 2, c))      # freezing rain needs freezing air, and rain at 31 F and below freezes
rtma = lambda h: (lambda v: f"{extra.RTMA}/rtma2p5.{v:%Y%m%d}/rtma2p5.t{v:%H}z.2dvaranl_ndfd.grb2_wexp")(run + timedelta(hours=h))
def newest():
    """(hours from our run to the newest HRRR run with its first 18 hours out, hours to the newest map of measured temperatures), 0 for none.
    New data into the run that's online, never old data into a new one."""
    from run import now
    n = min(int((now() - run).total_seconds() // 3600), 12); two = lambda u: (u + ".idx", u); first = lambda ks, U: next((k for k in ks if feeds.there([x for u in U(k) for x in two(u)])), 0)
    return first(range(n, 1, -1), lambda k: [extra.url("hrrr", run + timedelta(hours=k), h) for h in (1, 6, 12, 18)]), first(range(n, 0, -1), lambda k: [rtma(k)])
class Fresh:
    """The next hours of a run that's a few hours old, brought up to date: mixed with what the newest HRRR alone gives, and moved by how far
    our temperature and dew point are off the newest measured ones (NOAA's RTMA). Tested on 28 left-out days with an HRRR 3 hours newer:
    temperature miss 1.55 to 1.28 F after 3 hours, 1.82 to 1.70 after 6, dew point 1.67 to 1.38 and 2.07 to 1.79, rain of 1 mm+ overlap
    .495 to .532 in the first 6 hours. The new HRRR alone was no better than the older run with the GFS and Euro AI."""
    def __init__(s, off):
        s.off = off or None; s.gap = None
        if off: s.new = run + timedelta(hours=off); s.read_new()
    def read_new(s):
        global run, SET, DIR
        old = run, SET, DIR; run, SET, DIR = s.new, "h", DIR + "/new"; os.makedirs(DIR, exist_ok=True)
        try:
            with Pool(4, feeds.fresh) as P: P.map(read, range(1, 19), chunksize=1)
            with Pool(2) as P: C = dict(P.map(step, range(3, 19, 3), chunksize=1))
            snow_all(C, 18)
            z = value
            for e in (6, 12, 18):
                P6 = amounts(C[e]["q"], C[e]["parts"], e, C[e].get("heavy")); hrs = range(e - 5, e + 1); H = {h: fell(z, h) for h in hrs}; w = {h: x + 1e-6 for h, x in zip(hrs, hourly(list(H.values()), P6))}; q = sum(w.values())
                for h in hrs:
                    if h + s.off > LAST: continue
                    a, b, f = around(h, 18); cor = lambda k: (1 - f) * C[a]["c_" + k] + f * C[b]["c_" + k]
                    u, v = wind(z("h_u", h), z("h_v", h), cor("ws")); np.savez(f"{old[2]}/new{h + s.off}.npz", t2=z("h_t2", h) + cor("t2"), d2=z("h_d2", h) + cor("d2"), gust=z("h_gu", h) + cor("gust"), u=u, v=v, refc=z("h_refc", h), H=H[h], p=P6 * w[h] / q, sn=C[e]["snow"] * w[h] / q, type=C[e]["type"])
                for h in hrs: Z.pop(h - 1, None)
        finally: run, SET, DIR = old; Z.clear(); shutil.rmtree(f"{DIR}/new", ignore_errors=True)
    def measure(s, h, ours):
        """ours(h) -> our temperature and dew point at hour h."""
        from scipy.spatial import cKDTree
        u = rtma(h); L = extra.index(u); b = [extra.piece(u, L, k, "2 m above ground") for k in ("TMP", "DPT")]; m = eccodes.codes_new_from_message(b[0]); la, lo = eccodes.codes_get_array(m, "latitudes"), (eccodes.codes_get_array(m, "longitudes") + 180) % 360 - 180; eccodes.codes_release(m)
        c = np.cos(np.deg2rad(39)); far, i = cKDTree(np.c_[la, lo * c]).query(np.c_[where.lat, where.lon * c], workers=-1); s.gap = h, *[np.where(far < .06, np.clip(np.nan_to_num(grid(x).ravel()[i] - o), -8, 8), 0).astype("f4") for x, o in zip(b, ours(h))]
        print("measured temperatures from hour", h, "average gap", round(float(np.abs(s.gap[1]).mean()) * 1.8, 2), "F", flush=True)
    def mix(s, h, t, d, g, u, v, r, p, sn, ty, H):
        """H: the hour's precipitation from the HRRR the echoes r are from."""
        f = f"{DIR}/new{h}.npz"
        if s.off is not None and os.path.exists(f):
            with np.load(f) as q: q = {k: q[k] for k in q.files}
            x = h - s.off; w = (.3 if "a" in SET else .4) * min(1, (19 - x) / 4); wet = .5 * float(np.clip((12 - x) / 6, 0, 1)); m = lambda a, b, w: np.where(np.isfinite(b), (1 - w) * a + w * b, a)
            t = m(t, q["t2"], w); d = m(d, q["d2"], w); half = .5 * min(1, (19 - x) / 4); g = m(g, q["gust"], half); u = m(u, q["u"], half); v = m(v, q["v"], half); r = np.where(np.isfinite(q["refc"]), q["refc"], r); H = np.where(np.isfinite(q["refc"]) & np.isfinite(q["H"]), q["H"], H); p = m(p, q["p"], wet); sn = m(sn, q["sn"], wet)
            ty = np.where(np.isnan(ty), q["type"], ty); os.remove(f)
        if s.gap:
            k = abs(h - s.gap[0]); t = t + .7 * np.exp(-k / 6.5) * s.gap[1]; d = d + .55 * np.exp(-k / 14) * s.gap[2]
        return t, d, g, u, v, r, p, sn, ty, H
def wind(u, v, c):
    """The HRRR's wind with our speed. c: how much ours differs (m/s). The direction stays."""
    s = np.hypot(u, v); k = np.clip((s + c) / np.maximum(s, .3), 0, 3); return u * k, v * k
def around(h, last): a = min(max(h, 3), last) // 3 * 3; b = min(a + 3, last); return a, b, 0 if a == b else np.clip((h - a) / 3, 0, 1)
def fell(z, h): m = "h_tp" if h <= 48 else "r_tp"; return np.maximum(z(m, h) - (z(m, h - 1) if h > 1 else 0), 0)      # the HRRR's (after hour 48 the RRFS's) precipitation of one hour
def hourly(H, P6):
    """Our 6 hours of precipitation as hours. H: the HRRR's own hours, kept sharp and scaled to our total (at most tripled); only what is left after
    that goes where the HRRR has something nearby. The 6 hours stay exactly ours. Until Dec 30 2026 every hour was a blurred share, which
    left the heaviest hourly rain 40% as strong as measured (PROJECT_NOTES.md, "Looks like real weather")."""
    k = np.minimum(P6 / np.maximum(sum(H), 1e-3), 3); p = [x * k for x in H]; left = np.maximum(P6 - sum(p), 0); w = [uf(x.reshape(where.shape), 5).ravel() + .15 * P6 / 6 + 1e-4 for x in H]; s = sum(w); return [a + left * b / s for a, b in zip(p, w)]
def radar(r, p, H):
    """The HRRR's echoes, made to go with our precipitation: stronger or weaker where ours is, the strongest toned down (it draws 40 dBZ
    two to three times too often), and an echo where we have 0.04 in or more in the hour and it has none. H: that HRRR's precipitation."""
    near = lambda x: uf(x.reshape(where.shape), 7).ravel(); k = np.clip(16 * np.log10(np.maximum(near(p), .02) / np.maximum(near(H), .02)), -8, 8); o = np.where(r > 5, r + k, r); o = np.where(o > 20, 20 + (o - 20) * .85, o)
    return np.where((p > 1) & (o < 15), np.maximum(10 * np.log10(200 * np.maximum(p, 1) ** 1.6) - 5, 15), o).astype("f4")
def make(new=0, seen=0):
    """({hour: fields} for hours 1 to 48, hours to the newer HRRR run in it or 0). new, seen: from newest()."""
    global ABROAD
    b = time.time(); say = lambda x: print(f"  {x} {time.time() - b:.0f} s", flush=True)
    done = f"{DIR}/trees"; W = get_context("fork").Process(target=lambda: open(done, "w").write(str(quicktrees.translate([f"{DATA}hr-{k}-{s}.txt.gz" for s in {SET, *(["h"] if new else [])} for k in TREES + SPECIAL * ("r" in s) + ("op6e",) * (s == "hgrea") + tuple((("me" if EURO else "mx" if "ca" in ABROAD.models else "ix") if ABROAD else "eu") + k for k in ("t2", "d2", "ws", "gust")) * bool(EURO or ABROAD) * (s == SET)], 2)))); W.start(); came = f"{DIR}/abroad"
    if ABROAD: A = get_context("fork").Process(target=lambda: ABROAD.fetch() and open(came, "w").close()); A.start()
    with Pool(4, feeds.fresh) as P: P.map(read, range(1, LAST + 1), chunksize=1)
    if ABROAD:
        A.join(420); A.terminate() if A.is_alive() else None      # never holds up a forecast
        ABROAD = ABROAD if os.path.exists(came) else None
    say("read"); W.join(); say(f"trees ready, {open(done).read() if os.path.exists(done) else 'none'} translated")
    with Pool(2) as P: C = dict(P.map(step, range(3, LAST + 1, 3), chunksize=1))
    say("steps"); snow_all(C, LAST); say("snowfall")
    if SET == "hgrea": print("  Euro AI ensemble,", more.members(run, LAST, DIR), "hours", flush=True); say("members")
    ends = [e for e in range(24, LAST + 1, 6)]; w4 = lambda e: range(e - 18, e + 1, 6)
    with Pool(2) as P: O = dict(P.map(odds, [(e, [C[x]["sum"] for x in w4(e)], sum(C[x].get("snow0", C[x]["snow"]) for x in w4(e))) for e in ends], chunksize=1))
    say("odds")
    T = {}; tot = snow = ice = 0; z = lambda k, h: value(k, h); S6 = {}
    def own(k, h): return base({"gust": "gu"}.get(k, k), h) + ours(C, k, h, LAST)
    def blow(h): return wind(base("u", h), base("v", h), ours(C, "ws", h, LAST))
    try: F = Fresh(new)
    except Exception as x: print("not freshened:", type(x).__name__, str(x)[:200], flush=True); new, F = 0, Fresh(0)
    try: seen and F.measure(seen, lambda h: (own("t2", h), np.minimum(own("t2", h), own("d2", h))))
    except Exception as x: print("no measured temperatures:", type(x).__name__, str(x)[:200], flush=True)
    say("brought up to date"); seen_rain = nowcast.Radar(run + timedelta(hours=new or 0), where.lat, where.lon); say("live radar")
    DP = [{x: C[x][n] for x in range(6, LAST + 1, 6) if n in C.get(x, {})} for n in ("dp", "dpr")]
    for e in range(6, LAST + 1, 6):
        P6 = amounts(C[e]["q"], C[e]["parts"], e, C[e].get("heavy")); SPOT[e] = more.spot(P6, C[e]["q"]); hrs = range(e - 5, e + 1); H = [fell(z, h) for h in hrs]; w = {h: x + 1e-6 for h, x in zip(hrs, hourly(H, P6))}; s = sum(w.values()); S6[e] = 0; M = {}
        for h, x in zip(hrs, H):
            t, (u, v), p = own("t2", h), blow(h), P6 * w[h] / s; plain = dict(g_t=t, g_u=u, g_v=v, g_p=p)      # graded like every other model: only what the run knew from its own time
            M[h] = plain, *F.mix(h, t, own("d2", h), own("gust", h), u, v, base("refc", h), p, C[e]["snow"] * w[h] / s, C[e]["type"], x)
        Q, N6 = sum(M[h][7] for h in hrs), sum(M[h][8] for h in hrs); w = {h: x + 1e-6 for h, x in zip(hrs, hourly([M[h][10] for h in hrs], Q))}; s = sum(w.values())      # two HRRR runs averaged hour by hour would blur again: the newest one says when, our mix how much
        for h in hrs:
            plain, t, d, g, u, v, r, p, sn, ty, x = M.pop(h); p, sn = Q * w[h] / s, N6 * w[h] / s; q = seen_rain.mix(h - (new or 0), p); sn = sn if q is p else sn * np.clip(q / np.maximum(p, .02), 0, 4); p = q; r = radar(r, p, x); d = np.minimum(d, t); g = np.maximum(g, np.hypot(u, v)); S6[e] = S6[e] + sn
            c = kind(C[e - 6]["type"] if e > 6 else None, ty, (h - e + 6) / 6, t); frz = c == 2; wetp = p > .1; tot = tot + p; snow = snow + sn * 2.54; ice = ice + p * frz
            T[h] = keep(h, dict(t2m=t, d2m=d, gust=g, u10=u, v10=v, msl=base("msl", h) + more.between(DP[h > 48], h), refc=r, z500=base("z5", h), z1000=base("z10", h), **(shown(C, h) if "r" in SET else {"cape": z("h_cape", h)}), apcp=6 * p, apcp1=p, crain=(c == 0) & wetp, csnow=(c == 1) & wetp, cfrzr=(c == 2) & wetp, cicep=(c == 3) & wetp, qpf_tot=tot, snow_ai=snow, frzr_tot=ice, s_p=p, s_k=c.astype("u1"), s_m=None if h in SHOW else base("msl", h) + more.between(DP[h > 48], h), s_g=g, **plain))      # s_: for the maps made beside the run (side.py, side_hr.py)
        if e in O:
            day = sum(S6[x] for x in w4(e)); T[e].update(keep(e, dict(snow24_ai=day * 2.54, snow_hi24=np.maximum(O[e]["hi"], day) * 2.54, **{f"ps{n}_24": O[e][f"p{n}"] for n in (3, 6, 12)}, **({f"p{k[1:]}_24": more.ice(k, np.stack([C[x][k] for x in w4(e)]), where.lon) for k in more.ICE} if "r" in SET else {}))))
        for h in hrs:
            Z.pop(h - 1, None)
            if h > 1: os.remove(f"{DIR}/in{h - 1}.npz")
    return T, new

def share(st, T, stage):
    """Leaves this run on the 16-day model's quarter-degree grid, every 6 hours, for its first 84 hours (solo.py, "trial")."""
    import io; la, lo = np.meshgrid(LAT, LON, indexing="ij"); o = {}; b = time.time()
    for h in range(6, LAST + 1, 6):
        six = [T[x] for x in range(h - 5, h + 1)]; A = lambda v: extra.mean(la, lo, np.asarray(v, "f4")); p = sum(np.asarray(x["g_p"], "f4") for x in six); a = A(p); o[f"pr_{h}"] = a
        for k in ("t2m", "d2m", "gust", "msl", "z500", "cape", "ushr6", "vshr6", "hlcy3"):
            if k in T[h]: o[f"{k}_{h}"] = A(T[h][k])
        u, v = (np.asarray(T[h][k], "f4") for k in ("u10", "v10")); x, y = A(u), A(v); s = np.clip(A(np.hypot(u, v)) / np.maximum(np.hypot(x, y), .1), 1, 3); o[f"u10_{h}"], o[f"v10_{h}"] = x * s, y * s      # a square's average speed
        kind_ = [T[x if "crain" in T[x] else -(-x // 3) * 3] for x in range(h - 5, h + 1)]      # after hour 48 only every third hour has its kind of precipitation
        o[f"p_{h}"] = np.stack([A(sum(np.asarray(x["g_p"], "f4") * np.asarray(y[k], "f4") for x, y in zip(six, kind_))) for k in ("crain", "csnow", "cfrzr", "cicep")]) / np.maximum(a, .02)
        o[f"snow_{h}"] = A(np.asarray(T[h]["snow_ai"], "f4") - (np.asarray(T[h - 6]["snow_ai"], "f4") if h > 6 else 0))
    f = io.BytesIO(); np.savez_compressed(f, **{k: v.astype("f4") for k, v in o.items()}); st.put(lock.name(f"{st.p}pack/{run:%Y%m%d%H}-{stage}.npz")[len(st.p):], f.getvalue(), "application/octet-stream")
    st.drop([k for k in st.keys("pack/") if k.split("/")[1][:10] < f"{run - timedelta(hours=18):%Y%m%d%H}"]); print(f"left for the 16-day run, {len(f.getvalue()) / 1e6:.0f} MB, {time.time() - b:.0f} s", flush=True)

# ---- maps, drawn with the site's own map code, and putting them online (aimodel-hr/ in the map storage)
WEST = {"nwest": ("North West", [-125, -110, 41.5, 49.5]), "calnev": ("California and Nevada", [-125, -113.5, 32, 42.5]), "swest": ("South West", [-117, -102, 30.5, 42]), "rockies": ("Rockies", [-115, -102, 36.5, 49.5])}      # only this model has these
REG = ["conus", "east", "neast", "seast", "glakes", "central", *WEST]; KEEP = 3
_cut, _pt = {}, {}
def quick(M):
    """Two shortcuts for this model's maps, which have four times the points of the others: every region gets only what's inside its map
    (the site cuts wide for all kinds of models), and the two precipitation-type maps share their work."""
    if hasattr(M, "wide_window"): return
    M.wide_window, M.slow_ptype = M.window, M.ptype_fields; WIDE = {"apcp", "crain", "csnow", "cicep", "cfrzr", "msl", "z500", "z1000"}      # finding the highs and lows needs the surroundings
    def box(region):
        if region not in _cut:
            import cartopy.crs as ccrs; R = M.REGIONS[region]; pc = ccrs.PlateCarree(); pj = M._proj(R); fig = M.plt.figure(figsize=R["size"], dpi=100); ax = fig.add_axes([0.012, 0.115, 0.976, 0.815], projection=pj); M._set_extent(ax, R, pj, pc); ax.apply_aspect()
            x, y = np.meshgrid(np.linspace(*ax.get_xlim(), 60), np.linspace(*ax.get_ylim(), 60)); g = pc.transform_points(pj, x, y); M.plt.close(fig); _cut[region] = (g[..., 0].min() - .2, g[..., 0].max() + .2, g[..., 1].min() - .2, g[..., 1].max() + .2)
        return _cut[region]
    def window(d, region):
        if d.name in WIDE or M.REGIONS[region]["proj"] != "lcc": return M.wide_window(d, region)
        x0, x1, y0, y1 = box(region); d = d.sel(latitude=slice(y0, y1), longitude=slice(x0 + 360, x1 + 360)); return d.values, d.longitude.values, d.latitude.values
    def ptype_fields(A, lon, lat, R):
        k = (tuple(R["ext"]), len(lon), float(np.nansum(A["msl"])), float(np.nansum(A["apcp"])))
        if k in _pt: return _pt.pop(k)
        if len(_pt) > 20: _pt.clear()
        _pt[k] = o = M.slow_ptype(A, lon, lat, R); return o
    M.window, M.ptype_fields = window, ptype_fields
def source(T):
    import maps
    quick(maps.models)
    class HR:
        id, name, res, ai, ens, meteo, short, hours = "cwxhr", "CommunicateWeather One Short Range", "2 mi", True, False, False, True, sorted(T); extras = True
        params_only = ["refc", "t2m", "d2m", "ptype", "ptype_d", "precip1", "wind10", "gust", "mslp", "wchill", "qpf_tot", "snow_ai", "snow24_ai", "snow_hi24", "ps3_24", "ps6_24", "ps12_24", "pfz_24", "ppl_24", "frzr_tot", "ceil", "vis", "cape", "mlcape", "mucape", "shear6", "srh1", "srh3", "stp"]; regions_only = REG
        fields = {k: 1 for k in ("t2m", "d2m", "gust", "u10", "v10", "msl", "refc", "z500", "z1000", "apcp", "apcp1", "crain", "csnow", "cfrzr", "cicep", "qpf_tot", "snow_ai", "snow24_ai", "snow_hi24", "ps3_24", "ps6_24", "ps12_24", "pfz_24", "ppl_24", "frzr_tot", "ceil", "vis", "cape", "mlcape", "mucape", "ushr6", "vshr6", "hlcy1", "hlcy3")}
        @classmethod
        def load(cls, r, f, need):
            import xarray as xr
            return {k: xr.DataArray(v, coords={"latitude": LAT, "longitude": LON + 360}, dims=("latitude", "longitude"), name=k) for k, v in T[f].items() if k in cls.fields}
    maps.models.REGION_PARAMS.extend(p for p in HR.params_only if p not in maps.models.REGION_PARAMS)      # the regions show all of them
    maps.models.SOURCES["cwxhr"] = HR; return HR
def draw(T, stage, st=None, parts=(), part=0):
    import maps, team; parts = list(parts)
    from pathlib import Path
    class J: pass
    J.run, J.dir, J.stage, J.hours = run, DIR, stage, sorted(T); maps.J = J; maps.SKIP0 = {k for k in maps.models.BASE_REGIONS if k not in REG}
    if not hasattr(maps.models, "plain_regions"):
        maps.models.plain_regions = maps.models.build_regions
        def more(): maps.models.plain_regions(); maps.models.REGIONS.update({k: dict(label=l, group="US Regions", ext=x, proj="lcc", size=(9, 6.9), params=maps.models.REGION_PARAMS, maxh=maps.models.REGION_MAXH) for k, (l, x) in WEST.items()})
        maps.models.build_regions = more
    S = source(T); S.hours = J.hours; work = maps.Path(DIR) / "maps"; key = f"team/{run:%Y%m%d%H}-{stage}/"
    halves_ = lambda p: (J.hours[p::N][:4], J.hours[p::N][4:])
    if part:                                                        # delivers in two halves, so that nothing gets drawn twice
        sent = set()
        for i, H in enumerate(halves_(part)):
            maps.draw(S, H, states=False); F = [f for f in work.rglob("*") if f.is_file() and f.name != "run.txt" and (f, f.stat().st_mtime_ns) not in sent]; sent.update((f, f.stat().st_mtime_ns) for f in F); st.put(f"{key}{part}{i}.tar", team.pack(F, work), "application/x-tar")
        return None
    if parts: maps.draw(S, J.hours[0::N], states=False)
    left = {(p, i) for p in parts for i in (0, 1)}; patience = time.time() + 210
    while left:                                                     # a slow helper's hours get drawn here too, last ones first, until it delivers
        for p, i in [x for x in left if st.keys(f"{key}{x[0]}{x[1]}.tar")]: team.unpack(st.get(f"{key}{p}{i}.tar"), work); left.remove((p, i)); print("got part", p, "half", i + 1, flush=True)
        if left and time.time() < patience: time.sleep(5); continue
        if left: p, i = max(left, key=lambda x: (sum(y[0] == x[0] for y in left), x[1])); print("drawing for part", p, "half", i + 1, flush=True); maps.draw(S, halves_(p)[i], states=False); left.discard((p, i))
    if st: st.drop(st.keys("team/"))
    return maps.make(S, J.hours, states=False)
N = 4                                                           # machines that draw one run, when GitHub has room
def ask_help(st, prefix, stage, fresh):
    """Three more machines make the same forecast and draw a quarter of the hours each."""
    try:
        import team
        if "GH_TOKEN" not in os.environ: return []
        busy = sum(team.api(f"actions/runs?status={s}&per_page=1")["total_count"] for s in ("queued", "requested")); print("runs waiting for a machine:", busy, flush=True)
        if busy: return []
        st.drop(st.keys("team/")); [team.api("actions/workflows/aimodel-hr.yml/dispatches", ref=os.environ.get("GITHUB_REF_NAME", "main"), inputs=dict(set=stage, fresh=",".join(map(str, fresh)), run=f"{run:%Y%m%d%H}", prefix=prefix, part=str(p))) for p in range(1, N)]; return list(range(1, N))
    except Exception as e: print("drawing alone:", type(e).__name__, str(e)[:150], flush=True); return []
def online(st): return (json.loads(st.get("live.json") or b'{"models":[]}')["models"] + [None])[0]
def publish(st, e, stage):
    """Upload the new maps, point the page at them, then delete runs nobody can open any more."""
    from run import now; order = SETS; cur = online(st)
    if cur and (cur["tag"], order.index(cur["stage"])) > (e["tag"], order.index(stage)): print("something newer is online already", flush=True); return
    root = f"{DIR}/out"; F = [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs if f.endswith(".pk")]
    with ThreadPoolExecutor(8) as X: list(X.map(lambda f: st.put(lock.place(st, f, "cwxhr"), open(f"{root}/{f}", "rb").read(), "application/octet-stream", "public, max-age=31536000, immutable"), F))
    k = f"h/cwxhr/{e['tag']}/"; body = open(f"{root}/{k}index.json", "rb").read(); st.put(k + "index.json", lock.index(body, "cwxhr"), cache="public, max-age=60"); e["locked"] = lock.free("cwxhr"); e["base"] = f"{os.environ.get('R2_PUBLIC_URL', 'https://maps.communicatewx.com')}/{st.p[:-1]}"
    back = [{q: cur.get(q) for q in ("tag", "run", "init", "v", "nh", "base")}] + cur.get("prev", []) if cur else []; e["prev"] = [p for p in back if p["tag"] != e["tag"]][:KEEP - 1]; towns.carry(e, cur)
    st.put("live.json", json.dumps({"generated": f"{now():%Y-%m-%dT%H:%M:%SZ}", "models": [e]}, separators=(",", ":"))); gone = lock.old(st, k, body); tags = {e["tag"], *(p["tag"] for p in e["prev"])}
    st.drop([x for x in st.keys("h/") if x.split("/")[2] not in tags or x in gone]); print(f"{now():%H:%M:%S}Z online: {e['tag']} {stage}", flush=True)
SETS = ("h", "hg", "hgre", "hga", "hgrea", "now")               # what a version is made from: h HRRR, g GFS, r RRFS, e REFS, a Euro AI; now: the same once more with the HRRR from 6 hours later
trees = lambda s: "hgrea" if s == "now" else s
def ready(r, s):
    if s == "now": s = "hgrea"; q = r + timedelta(hours=6); late = [extra.url("hrrr", q, h) + ".idx" for h in (1, 6, 12, 18)]
    else: late = []
    U = late + [extra.url("hrrr", r, 48) + ".idx"]; far = 84 if "r" in s else 48
    if "r" in s: U += [more.rrfs_url(r, 84) + ".idx"] + [more.refs_url(r, TO["e"], k) + ".idx" for k in ("mean", "sprd", "prob", "lpmm")]
    U += ([gfs_url(r, far) + ".idx"] if "g" in s else []) + ([ec_url(r, far, "aifs-single", "fc") + ".index"] if "a" in s else []); return feeds.there(U)
def wanted(name, r, t):
    """The versions a start by name stands for. The ones without the RRFS and REFS are only for when those are missing."""
    late = (t - r).total_seconds() / 3600; return {"hg": ["hgre"] + ["hg"] * (late > 4.4), "hga": ["hgrea"] + ["hga"] * (late > 5.9), "": [s for s in SETS if (s != "hg" or late > 4.4) and (s != "hga" or late > 5.9)]}.get(name, [name])
def main():
    global run, where, SET, DIR, EURO, ABROAD
    from run import Store, now
    a = sys.argv[1:] + ["", "", ""]; st = None
    if os.environ.get("R2_ENDPOINT"): st = Store(a[1]); st.p = a[1] + "aimodel-hr/"
    cur = online(st) if st else None; t = now(); c = t.replace(minute=0, second=0, microsecond=0); c -= timedelta(hours=c.hour % 6); todo = None
    if os.environ.get("PART"): todo = datetime.strptime(a[0], "%Y%m%d%H"), a[2]
    else:
      for r in [datetime.strptime(a[0], "%Y%m%d%H")] if a[0] else (c, c - timedelta(hours=6)):
        have = -1 if not cur or cur["tag"] < f"{r:%Y%m%d%H}" else 9 if cur["tag"] > f"{r:%Y%m%d%H}" else SETS.index(cur["stage"]); S_ = [s for i, s in enumerate(SETS) if i > have and os.path.exists(f"{DATA}hr-op12-{trees(s)}.txt.gz") and s in wanted(a[2], r, t) and ready(r, s)]
        if S_: todo = r, S_[-1]; break
    if not todo: return False
    run, stage = todo; reach(trees(stage)); DIR = os.environ.get("BLEND_DIR") or f"/tmp/aimodel/{run:%Y%m%d%H}-hr-{stage}"; os.makedirs(f"{DIR}/out", exist_ok=True); b = time.time(); print("making", run, stage, flush=True); where = Place(run)
    if stage != "h":
        import icenet; from types import SimpleNamespace; icenet.J = SimpleNamespace(dir=DIR, run=run); icenet.fetch()
    if SET == "hgrea": hires_rain.J = hires_temp.J = DIR; hires_rain.fetch(); hires_temp.fetch()
    part = int(os.environ.get("PART") or 0); fresh = [int(x) for x in os.environ["FRESH"].split(",")] if os.environ.get("FRESH") else [*newest(), int(trees(stage) == "hgrea" and bool(feeds.there([ec_url(run, h, "ifs", "fc") + ".index" for h in (3, 84)]))), int(hires_abroad.out(run, WITH[trees(stage)])) if trees(stage) in WITH else 0]; EURO = len(fresh) > 2 and bool(fresh[2]); ABROAD = hires_abroad.Abroad(run, where.lat, where.lon, DIR, WITH[trees(stage)]) if len(fresh) > 3 and fresh[3] else None; print("newest HRRR and readings, hours after the run:", *fresh[:2], "with the regular Euro" if EURO else "without the regular Euro", "with " + " and ".join({"ic": "ICON", "ca": "Canada"}[m] for m in ABROAD.models) if ABROAD else "without ICON", flush=True); parts = ask_help(st, a[1], stage, fresh) if st and not part else []
    T, new = make(*fresh[:2]); print("made", round(time.time() - b), "s", flush=True)
    if st and not part and stage != "now":
        try: share(st, T, stage)
        except Exception as e: print("not left for the 16-day run:", type(e).__name__, str(e)[:150], flush=True)
    if st and not part and not parts: parts = ask_help(st, a[1], stage, fresh)                          # GitHub was busy at the start: maybe not any more
    e = draw({h: T[h] for h in SHOW}, stage, st, parts, part); print("drawn", round(time.time() - b), "s", flush=True)
    if st and not part:
        if new: e["fresh"] = f"{run + timedelta(hours=new):%Y%m%d%H}"      # the page says which HRRR the next hours come from
        publish(st, e, stage); import maps; towns.short(st, maps.models.SOURCES["cwxhr"], run, stage, SETS, SHOW, maps.models, DIR, lambda la, lo: {e: v.reshape(where.shape)[np.abs(la[:, None] - LAT).argmin(1), np.abs(lo[:, None] - LON).argmin(1)].astype(float) for e, v in SPOT.items()}); import grade; p6 = lambda h: sum(T[x]["g_p"] for x in range(h - 5, h + 1)) if h % 6 == 0 else None
        grade.save(st, "cwxhr", run, stage, sorted(T), LAT, LON, lambda h: {"t": T[h]["g_t"], "u": T[h]["g_u"], "v": T[h]["g_v"], "p": p6(h)})
        import mapscore; mapscore.save(st, "cwxhr", run, mapscore.oursHR(T, LAT, LON))
        try: import side; side.short(st, T, run, stage, LAT, LON)
        except Exception as x: print("no 1 and 3 hour maps:", type(x).__name__, str(x)[:200], flush=True)
        try: import side_hr; side_hr.short(st, T, run, stage, LAT, LON, where, pieces, DIR)
        except Exception as x: print("no high-detail maps:", type(x).__name__, str(x)[:200], flush=True)
        if not a[1]: hires_abroad.ask(run)
    return True
if __name__ == "__main__" and os.environ.get("PART") == "icon": hires_abroad.keep(datetime.strptime(sys.argv[1], "%Y%m%d%H"))
elif __name__ == "__main__":
    end = time.time() + (2400 if len(sys.argv) > 3 and sys.argv[3] else 0)      # a version asked for by name waits up to 40 minutes for its data; by then one without the RRFS and REFS will do
    while not main():
        if time.time() > end: print("nothing new"); break
        time.sleep(45)
