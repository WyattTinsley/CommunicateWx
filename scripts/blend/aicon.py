"""Germany's AI model AICON (DWD, CC BY 4.0). Its whole run lands at once about 3 h after the run time, half an hour before
the first GFS hour, so it gives our run its head start. To hour 180 at 00Z and 12Z, 120 at 06Z and 18Z.

It comes on its own triangle grid and 13 model levels, so fields are brought to our map (data/aicon.npz: the five nearest
cells of each point, their weights, and the height of the ground) and to pressure levels here."""
import time, os, tempfile, numpy as np, eccodes
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import feeds
from feeds import get, LAT, LON
from model import D
URL = "https://opendata.dwd.de/weather/nwp/v1/m/aicon/p"; LEV = range(4, 14); G, RD = 9.80665, 287.05
SFC = {"T_2M": "t2", "PMSL": "msl", "PS": "ps", "U_10M": "u10", "V_10M": "v10", "RELHUM_2M": "rh", "TOT_PREC": "tp"}
def last(run): return 180 if run.hour in (0, 12) else 120
def url(d, h, v, l=None): return f"{URL}/{v}/" + (f"lvt1/150/lv1/{l}/" if l else "") + f"r/{d:%Y-%m-%dT%H}:00/s/PT{h:03d}H00M.grib2"
def out(d, h): return feeds.there([url(d, h, v) for v in ("T_2M", "PMSL", "TOT_PREC", "RELHUM_2M")] + [url(d, h, v, l) for v, l in (("T", 4), ("QV", 13), ("P", 13), ("V", 13))])
@lru_cache(1)
def grid(): z = np.load(D + ("aicon.npz" if len(LAT) == 153 else "aicon-nh.npz")); w = z["w"].astype("f4"); return z["k"], w / w.sum(1, keepdims=True), z["z"].reshape(len(LAT), len(LON))
def ours(b):
    h = eccodes.codes_new_from_message(b)
    try: v = eccodes.codes_get_values(h)
    finally: eccodes.codes_release(h)
    k, w, _ = grid(); return (v[k] * w).sum(1).reshape(len(LAT), len(LON)).astype("f4")
DOWN = os.path.join(tempfile.gettempdir(), "aicon-down")       # when files failed, one time a line. After three in 5 minutes nobody asks for 4 minutes: a bad quarter of an hour at DWD once made a run 3 times as slow. One failure is just a slow moment (12Z Jan 1 2027 lost AICON on most hours to that)
def down():
    try: t = [float(x) for x in open(DOWN).read().split()][-3:]
    except (OSError, ValueError): return False
    return len(t) == 3 and time.time() - t[0] < 540 and t[2] - t[0] < 300 and time.time() - t[2] < 240
def field(a):
    if down(): raise IOError("aicon left out, its server is failing")
    try: b = get(url(*a), None, 3, 20)                         # DWD's server is sometimes very slow, and nothing may wait for it
    except IOError:
        with open(DOWN, "a") as f: f.write(f"{time.time():.0f}\n")
        raise
    if b is None: raise IOError(f"aicon {a[1:]} isn't there")
    return ours(b)

def levels(X, ps, t2):
    """Model levels to pressure levels: temperature, wind and height (built up from the ground). Below the ground the air is made up the usual way."""
    p, T, U, V, q = (np.stack([X[v, l] for l in LEV][::-1]) for v in ("P", "T", "U", "V", "QV")); _, _, zs = grid(); Tv = T * (1 + .608 * q); lp = np.log(p); ls = np.log(ps)
    z = [zs + RD / G * (Tv[0] + t2) / 2 * (ls - lp[0])]
    for i in range(1, len(p)): z.append(z[-1] + RD / G * (Tv[i] + Tv[i - 1]) / 2 * (lp[i - 1] - lp[i]))
    z = np.stack(z); o = {}
    def at(P):
        x = np.log(P * 100.); i = np.clip((lp > x).sum(0), 1, len(p) - 1)[None]; g = lambda a, j: np.take_along_axis(a, j, 0)[0]; a = (g(lp, i - 1) - x) / (g(lp, i - 1) - g(lp, i)); low = np.minimum(a, 0) != 0; c = np.clip(a, 0, 1)
        f = lambda A: (1 - c) * g(A, i - 1) + c * g(A, i); t = f(T); tv = f(Tv); dz = 0
        zz = g(z, i - 1) + RD / G * (g(Tv, i - 1) + tv) / 2 * (g(lp, i - 1) - np.where(low, g(lp, i - 1), x))
        if low.any(): dl = np.maximum(x - lp[0], 0); tb = Tv[0] * np.exp(RD * .0065 / G * dl); dz = np.where(low, RD / G * (Tv[0] + tb) / 2 * dl, 0); t = np.where(low, T[0] * tb / Tv[0], t)
        return zz - dz, t, f(U), f(V)
    for P, ks in ((250, "uv"), (500, "ztuv"), (700, "ztuv"), (850, "ztuv"), (925, "t"), (1000, "z")):
        for k, a in zip("ztuv", at(P)):
            if k in ks: o[f"{k}{P}"] = a
    P_ = np.concatenate([ps[None], p]); Q = np.concatenate([q[:1], q]); o["pwat"] = ((Q[1:] + Q[:-1]) / 2 * (P_[:-1] - P_[1:])).sum(0).clip(0) / G
    return o

def hour(d, h):
    """Everything at one hour: the forecast's own fields and the ones behind the other maps. Kept on disk, because both readers ask."""
    f = os.path.join(tempfile.gettempdir(), f"aicon{len(LAT)}-{d:%Y%m%d%H}-{h}.npz")
    if os.path.exists(f):
        with np.load(f) as z: return {k: z[k] for k in z.files}
    A = {n: (d, h, v) for v, n in SFC.items()}; A.update({(v, l): (d, h, v, l) for v in ("P", "T", "U", "V", "QV") for l in LEV})
    if h > 6: A["tp0"] = (d, h - 6, "TOT_PREC")
    with ThreadPoolExecutor(12) as T: X = dict(zip(A, T.map(field, A.values())))
    o = {k: X[k] for k in ("t2", "msl", "u10", "v10", "rh")}; o["pr"] = np.maximum(X["tp"] - X.get("tp0", 0), 0); L = levels(X, X["ps"], X["t2"]); o["z5"] = L.pop("z500"); o["t85"] = L.pop("t850"); o.update(L)
    np.savez(f + ".part.npz", **{k: v.astype("f4") for k, v in o.items()}); os.replace(f + ".part.npz", f); return o

def icon(d, h):
    """ICON, Germany's own physics model, on the same triangle grid: pressure, 500 mb height, temperature at 850 mb and the ground, 6 hours of precipitation. For the trial (model.joined) and the town temperatures (run.estimate)."""
    u = lambda v, x, l=None: f"{URL.replace('/aicon/', '/icon/')}/{v}/" + (f"lvt1/100/lv1/{l}/" if l else "") + f"r/{d:%Y-%m-%dT%H}:00/s/PT{x:03d}H00M.grib2"
    W = {"t2": u("T_2M", h), "msl": u("PMSL", h), "pr": u("TOT_PREC", h), "tp0": u("TOT_PREC", h - 6), "z500": u("FI", h, 50000), "t850": u("T", h, 85000)}
    def one(x): b = get(x, None, 3, 30); return None if b is None else ours(b)
    with ThreadPoolExecutor(6) as T: X = dict(zip(W, T.map(one, W.values())))
    if any(a is None for a in X.values()): raise IOError(f"icon {h}: missing {[k for k, a in X.items() if a is None]}")
    X["pr"] = np.maximum(X["pr"] - X.pop("tp0"), 0); X["z500"] = X["z500"] / G; return X
