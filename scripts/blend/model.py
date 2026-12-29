"""Our AI: corrects and combines the GFS, AI GFS, Euro and Euro AI (LightGBM, trained on 2025-2026 runs against NOAA's measured
temperature and precipitation maps). Trained once for each set of models that can be there at one time.
data/ holds what was learned; how it was trained is in PROJECT_NOTES.md."""
import os, gzip, numpy as np, lightgbm as lgb
from functools import lru_cache
from scipy.ndimage import uniform_filter
from feeds import LAT, LON, IN
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data") + "/"
SETS = [s.split("-") for s in ("gfs-ifs-aifs", "gfs-aifs", "gfs-aigfs", "gfs")]        # each trained on its own; the first one whose models are all there is used
sm = lambda a, n: uniform_filter(a, n, mode="nearest")
_g = np.load(D + "grid.npz"); DOY = _g["doy"]; ORO = _g["oro"].astype("f4"); _n = _g["normal"]      # normals 1990-2019: (day, 00/06/12/18Z, lat, lon)
la, lo = [a.ravel() for a in np.meshgrid(LAT[IN[0]], LON[IN[1]], indexing="ij")]
_y, _x = np.meshgrid(np.arange(121), np.arange(253), indexing="ij"); EDGE = np.zeros((len(LAT), len(LON)), "f4"); EDGE[IN] = np.clip((np.minimum.reduce([_y, _x, 120 - _y, 252 - _x]) + 1) / 8, 0, 1)
def out(a, like): b = like.copy(); b[IN] = a; return EDGE * b + (1 - EDGE) * like               # what was learned, easing into the plain models outside its area

@lru_cache(None)
def learned(n):
    """What was learned for one set of models: the two temperature/precipitation models, usual temperature misses, weights."""
    z = np.load(f"{D}fix-{n}.npz"); trees = {k: lgb.Booster(model_str=gzip.open(f, "rt").read()) for k in ("t2", "pr") if os.path.exists(f := f"{D}{k}-{n}.txt.gz")}
    return trees, {h: z[f"b{h}"].astype("f4") / 100 for h in (0, 6, 12, 18)}, {k: [z[f"{k}{b}"] for b in range(8)] for k in ("msl", "z5")}
def bias(m, hour):
    """Model m's usual temperature miss at this hour of the day, from the first set it is in."""
    s = next(s for s in SETS if m in s); b = np.zeros(EDGE.shape, "f4"); b[IN] = learned("-".join(s))[1][hour][s.index(m)]; return b * EDGE

def normal(v):
    """Normal temperature at this place, day and hour, in K."""
    d = v.timetuple().tm_yday; i = np.searchsorted(DOY, d, side="right") - 1; a = DOY[i]; b = DOY[(i + 1) % len(DOY)]; w = (d - a) / ((b - a) % 365 or 1); q = v.hour // 6
    return (1 - w) * (_n[i, q] / 10 + 273.15) + w * (_n[(i + 1) % len(DOY), q] / 10 + 273.15)

def feats(k, F, h, v, B):
    y = v.timetuple().tm_yday * 2 * np.pi / 365.25; X = [la, lo, ORO[IN].ravel()] + [np.full(la.size, q, "f4") for q in (h // 24, v.hour, np.sin(y), np.cos(y))]
    if k == "t2":
        c = normal(v); G = [f + b for f, b in zip(F, B[v.hour])]; base = np.mean(G, 0)
        X += [g - base for g in G] + [g - c for g in G] + [c, base - c, sm(base - c, 17), np.std(G, 0)] + [f - base for f in F] + [base - sm(base, 9)]
    else:
        base = np.mean(F, 0); X += list(F) + [sm(f, 5) for f in F] + [sm(f, 17) for f in F] + [base, np.min(F, 0), np.max(F, 0)]
    return np.stack([np.asarray(x, "f4").ravel() for x in X], 1), base

def pmm(b, F):
    """Keep b's placement, give it the models' own mix of light and heavy amounts."""
    n = len(F); p = np.sort(np.concatenate([f.ravel() for f in F]))[n // 2::n]; o = np.empty(b.size, "f4"); o[np.argsort(b.ravel(), kind="stable")] = p
    return o.reshape(b.shape)

def corrected(M, R, h, v):
    """Temperature and precipitation from LightGBM, inside the trained area."""
    trees, B, _ = learned("-".join(M)); o = {}
    for k in trees:
        F = [R[m][k][IN] for m in M]; X, base = feats(k, F, h, v, B); p = trees[k].predict(X, num_threads=1).reshape(base.shape); o[k] = base + p if k == "t2" else sm(pmm(sm(np.maximum(p, 0), 3), F), 3)
    return o

def blend(R, h, v):
    """R: {model: fields}. The best estimate at hour h (valid time v) from whichever models are there."""
    M = next(s for s in SETS if all(q in R for q in s)); W = learned("-".join(M))[2]; o = {}
    for k in ("msl", "z5"):
        x = h / 48 - .5; a = x - np.floor(x); w = [W[k][int(np.clip(np.floor(x) + q, 0, 7))] for q in (0, 1)]; o[k] = sum(((1 - a) * p + a * q) * R[m][k] for p, q, m in zip(*w, M))
    o["t85"] = np.mean([R[m]["t85"] for m in M], 0); t = np.mean([R[m]["t2"] for m in M], 0)
    if M == ["gfs", "aigfs"]:        # the AI GFS archive starts in April 2026: too short to train on, and this did better in the Sep-Dec 2026 test
        o["t2"] = out((corrected(["gfs"], R, h, v)["t2"] + (R["aigfs"]["t2"] + bias("aigfs", v.hour))[IN]) / 2, t); o["pr"] = sm(pmm(sm(.3 * R["gfs"]["pr"] + .7 * R["aigfs"]["pr"], 3), [R["gfs"]["pr"], R["aigfs"]["pr"]]), 3)
    else: c = corrected(M, R, h, v); o["t2"] = out(c["t2"], t); o["pr"] = out(c["pr"], np.mean([R[m]["pr"] for m in M], 0))
    return {k: a.astype("f4") for k, a in o.items()}

def kind(t2, t85):
    """(snow, ice) masks: a simple temperature rule. Over high ground 850 mb is under the ground, so the surface decides."""
    T = (t2 - 273.15) * 1.8 + 32; hi = ORO > 1200; s = np.where(hi, T <= 34, (t85 <= 273.15) & (T <= 35)); return s, ~hi & ~s & (T <= 32)
