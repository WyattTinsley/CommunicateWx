"""Rain, snow, freezing rain or sleet: learned from what 2,000 US airports reported (143 winter runs, 2025-2026).

It reads the air from the ground to 700 mb in each model (temperature and wet bulb), and the models' own guesses. Hours that
can't be read, and everything past hour 360, fall back on the temperature rule in model.py (kind)."""
import gzip, json, os, numpy as np
from concurrent.futures import ThreadPoolExecutor
import extra
from feeds import get, crop, there, gfs_url, ec_url, DET
from model import D, ORO, kind, sm
J = None                                                        # set by run.py
SETS = ("gfs-ifs-aifs-hrrr", "gfs-aifs-hrrr", "gfs-hrrr", "gfs-ifs-aifs", "gfs-aifs")      # the first one whose models are all there
NEED = {("TMP", "2 m above ground"): "t2", ("DPT", "2 m above ground"): "d2", ("HGT", "0C isotherm"): "z0", ("CSNOW", "surface"): "csn", ("CRAIN", "surface"): "cra", ("CFRZR", "surface"): "cfz", ("CICEP", "surface"): "cip",
        **{(n, f"{l} mb"): f"{c}{l}" for n, c in (("TMP", "t"), ("RH", "r"), ("DPT", "d")) for l in (925, 850, 700)}}
EC = {"2t": "t2", "2d": "d2", "ptype": "ptype"}
def wet(T, R):
    """Wet bulb (Stull) in C from K and percent."""
    t = T - 273.15; r = np.clip(R, 1, 100); return t * np.arctan(.151977 * np.sqrt(r + 8.313659)) + np.arctan(t + r) - np.arctan(r - 1.676331) + .00391838 * r ** 1.5 * np.arctan(.023101 * r) - 4.686035
es = lambda T: 6.112 * np.exp(17.67 * (T - 273.15) / (T - 29.65))

def fields(d, h, m):
    if m in ("gfs", "hrrr"):
        u = extra.url("hrrr", d, h) if m == "hrrr" else gfs_url(d, h, 0 if there([gfs_url(d, h) + ".idx"]) else 1); W = {}; L = extra.index(u)
        for a, l in enumerate(L):
            k = NEED.get((l[3], l[4])) or ("pr" if l[3] == "APCP" and l[5] == f"{h - (6 if m == 'gfs' else 1)}-{h} hour acc fcst" else None)
            if k and k not in W and (k == "pr" or l[5] == f"{h} hour fcst") and not (m == "gfs" and k[0] == "d" and k != "d2"): W[k] = (u, (int(l[1]), int(L[a + 1][1]) - 1 if a + 1 < len(L) else ""))
        cut = extra.fine if m == "hrrr" else crop
    else:
        cut = crop; W = {}
        def ls(hh): ix = get(ec_url(d, hh, DET[m], "fc") + ".index"); return [json.loads(l) for l in ix.decode().strip().split("\n")] if ix else []
        for hh, s in ((h, ""), (h - 6, "0")):
            if hh <= 0: continue
            for q in ls(hh):
                p, lv = q["param"], str(q.get("levelist", "")); k = p + s if p in ("tp", "sf") else None if s else EC.get(p) if q["levtype"] == "sfc" else p + lv if q["levtype"] == "pl" and p in ("t", "r" if m == "ifs" else "q") and lv in ("925", "850", "700") else None
                if k: W[k] = (ec_url(d, hh, DET[m], "fc") + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1))
    def one(k): b = get(*W[k]); return k, None if b is None else cut(b)
    with ThreadPoolExecutor(6) as T: return {k: v for k, v in T.map(one, W) if v is not None}

def feats(z, m, h):
    F = {"t2": z["t2"] - 273.15}; F["w2"] = wet(z["t2"], 100 * es(np.minimum(z["d2"], z["t2"])) / es(z["t2"])) if "d2" in z else np.nan
    for l in (925, 850, 700):
        t = z[f"t{l}"]; r = z.get(f"r{l}")
        if r is None and f"d{l}" in z: r = 100 * es(np.minimum(z[f"d{l}"], t)) / es(t)
        if r is None and f"q{l}" in z: r = 100 * z[f"q{l}"] * l / .622 / es(t)
        F[f"t{l}"] = t - 273.15; F[f"w{l}"] = wet(t, r) if r is not None else np.nan
    for k in ("csn", "cra", "cfz", "cip", "ptype"):
        if k in z: F[k] = z[k]
    if "pr" in z: F["pr"] = z["pr"]
    if "z0" in z: F["z0"] = z["z0"] - ORO
    if "tp" in z:
        s = 1000 if m == "ifs" else 1; p = (z["tp"] - z.get("tp0", 0)) * s; F["pr"] = p; F["sfr"] = np.where(p > .05, (z["sf"] - z.get("sf0", 0)) * s / np.maximum(p, .05), np.nan) if "sf" in z else np.nan
    return {f"{m}_{k}": v for k, v in F.items()}

_m = {}
def learned(n):
    import lightgbm as lgb
    if n not in _m: _m[n] = lgb.Booster(model_str=gzip.open(f"{D}type-{n}.txt.gz", "rt").read())
    return _m[n]
def read(h):
    """Saves the chance of rain, snow, freezing rain and sleet, if it falls, at one hour. Never raises."""
    f = f"{J.dir}/d/type{h}.npz"
    if os.path.exists(f) or h > 360: return
    try:
        M = [m for m, e in J.last.items() if h <= e and m != "aigfs"] + ["hrrr"] * (h <= 48); Z = {}; p = None
        for m in M:
            try: Z[m] = feats(fields(J.run, h, m), m, h)
            except Exception as e: print("type", m, h, type(e).__name__, str(e)[:80], flush=True)
        for n in [s for s in SETS if all(q in Z for q in s.split("-"))]:
            b = learned(n); F = {**{k: v for q in n.split("-") for k, v in Z[q].items()}, "ele": ORO}; no = np.full(ORO.shape, np.nan, "f4"); X = np.stack([np.broadcast_to(F.get(k, no), ORO.shape).ravel() for k in b.feature_name()], 1).astype("f4"); P = b.predict(X, num_threads=1).T.reshape(4, *ORO.shape)
            ok = np.ones(ORO.shape, bool)
            if "hrrr" in n: ok = np.isfinite(Z["hrrr"]["hrrr_t850"]) & np.isfinite(Z["hrrr"]["hrrr_t2"])
            P = np.where(ok, P, np.nan); p = P if p is None else np.where(np.isfinite(p), p, P)
            if np.isfinite(p).all(): break
        if p is not None: np.savez(f, p=p.astype("f4"))
    except Exception as e: print("type", h, type(e).__name__, str(e)[:120], flush=True)
def shares(h, t2, t85):
    """Share of the precipitation that is rain, snow, freezing rain and sleet, on our temperatures."""
    s, i = kind(t2, t85); o = np.stack([~s & ~i, s, i, np.zeros_like(s)]).astype("f4"); f = f"{J.dir}/d/type{h}.npz"
    if os.path.exists(f):
        with np.load(f) as z: p = z["p"]
        o = np.where(np.isfinite(p).all(0), p, o)
    F = (t2 - 273.15) * 1.8 + 32; o = np.stack([o[0] * (F > 27), o[1] * (F < 42), o[2] * (F < 35), o[3] * (F < 40)]) + 1e-6      # never against the temperature map
    o = np.stack([sm(a, 3) for a in o]); return o / o.sum(0)
