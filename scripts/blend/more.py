"""The fields behind the maps our AI wasn't trained on: wind, dew point, moisture, clouds, jet stream, vorticity and more.

They come from the same runs as the forecast itself and nothing older: the average of the models, with the wind's average speed. Gusts, CAPE and storm rotation aren't in the AI models, so those maps stop at hour 72.
A field that can't be read only costs its own maps."""
import json, os, time, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import feeds
from feeds import get, crop, half, there, gfs_url, gefs_url, ec_url, aig_url, DET
J = None                                                        # set by run.py
LV = {("UGRD", "u"): (250, 500, 700, 850), ("VGRD", "v"): (250, 500, 700, 850), ("HGT", "z"): (700, 850, 1000), ("TMP", "t"): (500, 700, 925)}
PL = {(n, f"{l} mb"): f"{c}{l}" for (n, c), ls in LV.items() for l in ls}
NCEP = {("DPT", "2 m above ground"): "d2m", ("RH", "2 m above ground"): "rh", ("UGRD", "10 m above ground"): "u10", ("VGRD", "10 m above ground"): "v10",
        ("GUST", "surface"): "gust", ("CAPE", "surface"): "cape", ("HLCY", "3000-0 m above ground"): "hlcy3", ("TCDC", "entire atmosphere"): "tcc", ("TMAX", "2 m above ground"): "tmax", ("TMIN", "2 m above ground"): "tmin", **PL}
EC_SFC = {"2d": "d2m", "10u": "u10", "10v": "v10", "10fg": "gust", "10fg3": "gust", "10fg6": "gust", "mucape": "cape", "tcc": "tcc"}
EC_PL = {("u", "u"): LV["UGRD", "u"], ("v", "v"): LV["VGRD", "v"], ("gh", "z"): LV["HGT", "z"], ("z", "z"): LV["HGT", "z"], ("t", "t"): LV["TMP", "t"]}
EC_PL = {(p, str(l)): f"{c}{l}" for (p, c), ls in EC_PL.items() for l in ls}
PAIRS = [("u10", "v10")] + [(f"u{l}", f"v{l}") for l in LV["UGRD", "u"]]
SHORT = ("gust", "cape", "hlcy3")                              # only to hour 72

def ncep(u, h, cut, skip=()):
    ix = get(u + ".idx"); W = {}
    if not ix: return {}
    L = [l.split(":") for l in ix.decode().strip().split("\n")]
    for a, l in enumerate(L):
        k = "pwat" if l[3] == "PWAT" and l[4].startswith("entire atmosphere") else NCEP.get((l[3], l[4]))
        if k and k not in skip and (l[5] == f"{h} hour fcst" or (k in ("tmax", "tmin") and l[5].startswith(f"{h - 6}-{h} hour")) or (k == "tcc" and k not in W)): W[k] = (int(l[1]), int(L[a + 1][1]) - 1 if a + 1 < len(L) else "")
    return fetch({k: (u, r, 1) for k, r in W.items()}, cut)

def fetch(W, cut, n=6):
    def one(k): b = get(*W[k][:2]); return k, None if b is None else cut(b) * W[k][2]
    with ThreadPoolExecutor(n) as T: return {k: v for k, v in T.map(one, W) if v is not None and np.isfinite(v).all()}

def ecmwf(d, h, m, kind, num=None):
    u = ec_url(d, h, m, kind); ix = get(u + ".index"); W = {}
    for l in (ix or b"").decode().strip().split("\n") if ix else []:
        q = json.loads(l); p = q["param"]
        if num and (q["type"] != "pf" or int(q.get("number", 0) or 0) != num): continue
        k = ("pwat" if p == ("tcwv" if m == "ifs" else "tcw") else EC_SFC.get(p)) if q["levtype"] == "sfc" else EC_PL.get((p, str(q.get("levelist", "")))) if q["levtype"] == "pl" else None
        if k and (k not in W or p == "gh"): W[k] = (u + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1), 1 / 9.80665 if p == "z" else 1)
    return fetch(W, crop)

def one(d, h, who):
    """The extra fields of one forecast: a model's name, or an ensemble member's number (0-49 Euro, 50-99 Euro AI, 100-129 GFS)."""
    if who == "aicon": import aicon; o = {k: a for k, a in aicon.hour(d, h).items() if k not in feeds.KEYS}
    elif who == "gfs":
        s = 0 if there([gfs_url(d, h) + x for x in (".idx", "")]) else 1; o = ncep(gfs_url(d, h, s), h, crop, () if h <= 72 else SHORT)
    elif who == "aigfs":
        o = {}
        for kind in ("sfc", "pres"): s = 0 if there([aig_url(d, h, kind) + ".idx"]) else 1; o.update(ncep(aig_url(d, h, kind, s), h, crop))
    elif isinstance(who, str): o = ecmwf(d, h, DET[who], "fc")
    elif who > 99: o = ncep(gefs_url(d, h, who - 99), h, half, SHORT)
    else: o = ecmwf(d, h, "ifs" if who < 50 else "aifs-ens", "ef" if who < 50 else "pf", who % 50 + 1)
    if "tcc" in o and o["tcc"].max() <= 1.5: o["tcc"] = o["tcc"] * 100      # a share, not percent
    return o

def read(a):
    """Download one forecast's extra fields for one hour and keep them. Never raises: these maps must not hold up the run."""
    h, who = a; f = f"{J.dir}/d/more-{who}-{h}.npz"
    for k in range(3):
        if os.path.exists(f): return
        try:
            o = one(J.run, h, who)
            if len(o) >= 8: np.savez(f, **o); return
            why = f"only {len(o)} fields"
        except Exception as e: why = f"{type(e).__name__} {str(e)[:100]}"
        print("more", who, h, why, flush=True); time.sleep(5 * (k + 1))
def saved(h, who):
    try:
        with np.load(f"{J.dir}/d/more-{who}-{h}.npz") as z: return {k: z[k] for k in z.files}
    except FileNotFoundError: return {}

def final(h):
    """What combine() saved for our run at one hour."""
    try:
        with np.load(f"{J.dir}/d/more{h}.npz") as z: return {k: z[k] for k in z.files}
    except FileNotFoundError: return {}

def mix(P):
    """Weighted average of [(weight, fields)], for the fields all of them have. Wind keeps its average speed (averaging arrows makes calm)."""
    P = [(w, f) for w, f in P if w > 0]; W = sum(w for w, _ in P); K = set.intersection(*(set(f) for _, f in P)) if P else set(); o = {k: sum(w * f[k] for w, f in P) / W for k in K}
    for u, v in PAIRS:
        if u in K and v in K and len(P) > 1: s = sum(w * np.hypot(f[u], f[v]) for w, f in P) / W; r = np.clip(s / np.maximum(np.hypot(o[u], o[v]), .1), 1, 3); o[u] = o[u] * r; o[v] = o[v] * r
    return o

def ours(o, h, t2):
    """Wind, gust and dew point as our AI learned them (air.py), in place of the plain mix. From day 5 on it keeps a part of the mix: 30% by day 10."""
    import air, model
    v = J.run + timedelta(hours=h); C = air.corrected(h, v); w = 1 - .3 * float(np.clip((h - 120) / 120, 0, 1)); put = lambda new, old: model.out(w * new + (1 - w) * old[feeds.IN], old).astype("f4")
    if "d2" in C and "d2m" in o: o["d2m"] = put(C["d2"] + 273.15, o["d2m"])
    if "ws" in C and "u10" in o: s = np.hypot(o["u10"], o["v10"]); r = np.clip(put(C["ws"], s) / np.maximum(s, .3), 0, 3); o["u10"] = o["u10"] * r; o["v10"] = o["v10"] * r
    if "gu" in C and "gust" in o: o["gust"] = put(C["gu"], o["gust"])

def combine(a):
    """The extra fields of our run at one hour, saved for the maps. t2: our temperature (the dew point can't be above it)."""
    h, t2 = a; D = [saved(h, m) for m, e in J.last.items() if h <= e]; o = {}
    for g in PAIRS + [(k,) for k in sorted({k for x in D for k in x} - {k for p in PAIRS for k in p})]: o.update(mix([(1, {k: x[k] for k in g}) for x in D if all(k in x for k in g)]))
    if h > 336 and "aigfs" not in J.last: o = mix([(max(366 - h, 0) / 36, o), (min(h - 330, 36) / 36, saved(h, "gfs"))])      # the Euro models stop at 360
    try: ours(o, h, t2)
    except Exception as e: print("wind and dew point stay the plain mix:", h, type(e).__name__, str(e)[:100], flush=True)
    if "rh" in o:
        e = np.clip(o.pop("rh"), 1, 100) / 100 * np.exp(17.67 * (t2 - 273.15) / (t2 - 29.65)); g = np.log(e); o.setdefault("d2m", 243.5 * g / (17.67 - g) + 273.15)
    if "d2m" in o: o["d2m"] = np.minimum(o["d2m"], t2)
    for k in SHORT:
        if h > 72: o.pop(k, None)
    if "gust" in o and "u10" in o: o["gust"] = np.maximum(o["gust"], np.hypot(o["u10"], o["v10"]))
    if "u500" in o and "u10" in o: o["ushr6"] = o["u500"] - o["u10"]; o["vshr6"] = o["v500"] - o["v10"]
    for k in ("tmax", "tmin"): o.pop(k, None)                  # the GFS's own: towns.py puts them on our run
    np.savez(f"{J.dir}/d/more{h}.npz", **{k: v.astype("f4") for k, v in o.items()})
