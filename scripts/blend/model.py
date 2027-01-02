"""Our AI: corrects and combines the GFS, AI GFS, Euro and Euro AI (LightGBM, trained on 2025-2026 runs against NOAA's measured
temperature and precipitation maps). Trained once for each set of models that can be there at one time.
data/ holds what was learned; how it was trained is in PROJECT_NOTES.md."""
import os, gzip, numpy as np, lightgbm as lgb
from datetime import timedelta
from functools import lru_cache
from scipy.ndimage import uniform_filter
from feeds import LAT, LON, IN
from air import WARM, END as AIR
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data") + "/"
SETS = [s.split("-") for s in ("gfs-ifs-aifs", "gfs-aifs", "gfs-aigfs", "gfs", "aicon")]        # each trained on its own; the first one whose models are all there is used
# To hour 48 there is a set with the HRRR in it too (gfs-hrrr when the AI GFS is the second model).
HR = ("gfs-ifs-aifs-hrrr", "gfs-aifs-hrrr", "gfs-hrrr"); AG = (.35, .4)       # AG: the AI GFS's part of temperature and precipitation next to gfs-hrrr
sm = lambda a, n: uniform_filter(a, n, mode="nearest")
_g = np.load(D + "grid.npz"); DOY = _g["doy"]; ORO = _g["oro"].astype("f4"); _n = _g["normal"]      # normals 1990-2019: (day, 00/06/12/18Z, lat, lon)
la, lo = [a.ravel() for a in np.meshgrid(LAT[IN[0]], LON[IN[1]], indexing="ij")]
_y, _x = np.meshgrid(np.arange(121), np.arange(253), indexing="ij"); EDGE = np.zeros((len(LAT), len(LON)), "f4"); EDGE[IN] = np.clip((np.minimum.reduce([_y, _x, 120 - _y, 252 - _x]) + 1) / 8, 0, 1)
def out(a, like): b = like.copy(); b[IN] = a; return EDGE * b + (1 - EDGE) * like               # what was learned, easing into the plain models outside its area

NEW = None                                                      # folder with models retrained since (learn.py); the repo's data/ where it has none
@lru_cache(None)
def learned(n):
    """What was learned for one set of models: the two temperature/precipitation models, usual temperature misses, weights."""
    z = np.load(f"{D}fix-{n}.npz"); trees = {k: lgb.Booster(model_str=gzip.open(f, "rt").read()) for k in ("t2", "pr") if os.path.exists(f := f"{NEW}{k}-{n}.txt.gz") or os.path.exists(f := f"{D}{k}-{n}.txt.gz")}
    return trees, {h: z[f"b{h}"].astype("f4") / 100 for h in (0, 6, 12, 18)}, {k: [z[f"{k}{b}"] for b in range(8)] for k in ("msl", "z5") if f"{k}0" in z}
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
        X += [np.full(la.size, a[i * 40:(i + 1) * 40 + 1, j * 63:(j + 1) * 63].mean(), "f4") for a in (base - c, G[0] - G[-1]) for i in range(3) for j in range(4)]      # the weather pattern: how warm each twelfth of the map is, and how far apart the first and last model are there
    else:
        base = np.mean(F, 0); X += list(F) + [sm(f, 5) for f in F] + [sm(f, 17) for f in F] + [base, np.min(F, 0), np.max(F, 0)]
    return np.stack([np.asarray(x, "f4").ravel() for x in X], 1), base

def guess(g, X): return g.predict(X[:, :g.num_feature()], num_threads=1)      # trees trained without the pattern leave it out

def pmm(b, F):
    """Keep b's placement, give it the models' own mix of light and heavy amounts."""
    n = len(F); p = np.sort(np.concatenate([f.ravel() for f in F]))[n // 2::n]; o = np.empty(b.size, "f4"); o[np.argsort(b.ravel(), kind="stable")] = p
    return o.reshape(b.shape)

def alive(p, q, F):
    """An averaged 6 h precipitation map made to look more like one real forecast: the fine detail inside each 1.25 degree box comes from one model's map q,
    as far as q has precipitation there too (else its noise shows up as streaks) and not where we have more than 0.25 to 0.5 in (that placement was learned).
    It is as wide as single forecasts F are, because an average spreads drizzle over half the country late in the run. What falls on every 5 degree
    box stays the same, so the totals of the run do too. Test: PROJECT_NOTES.md, "Looks like real weather"."""
    a, b = sm(p, 5), sm(q, 5); k = .7 * np.clip(2 - p / 6.35, 0, 1) * sm(np.clip(b / np.maximum(a, .02), 0, 1), 5); x = pmm((1 - k) * p + k * q * np.clip(a / np.maximum(b, .02), 0, 4), [p])
    c = float(np.quantile(x, 1 - float(np.mean([(f >= .254).mean() for f in F])))); x = x if c <= .254 else np.where(x < 3 * c, np.interp(x, [0, c, 3 * c], [0, .254, 3 * c]), x)
    for _ in range(3): x = x * sm(np.clip(sm(p, 21) / np.maximum(sm(x, 21), 1e-3), .5, 2), 9)
    return (x * float(p.sum() / max(x.sum(), 1e-6))).astype("f4")

@lru_cache(None)
def second(n):
    """The second temperature trees for one set of models, looking at everything else the GFS and Euro AI say (air.py). None if there are none."""
    f = f"{D}t2x-{n}.txt.gz"; return lgb.Booster(model_str=gzip.open(f, "rt").read()) if os.path.exists(f) else None
def closer(n, X, p, base, h, W):
    """What the first trees still miss, in degrees. p: their correction to base. 0 without the extra fields."""
    g = second(n) if W and h < AIR else None
    if g is None: return 0
    N = g.feature_name(); n0 = sum(q[0] == "c" and q[1:].isdigit() for q in N); E = N[n0:-1]      # the first trees' own inputs, then air.py's, then p
    if any(q not in W for q in E): return 0
    A = [(W[q] - (base - 273.15 if q[2:] in WARM else 0)).ravel() for q in E]; return g.predict(np.concatenate([X[:, :n0], np.stack(A + [p], 1).astype("f4")], 1), num_threads=1) * float(np.clip((AIR - h) / 24, 0, 1))

def corrected(M, R, h, v, W=None):
    """Temperature and precipitation from LightGBM, inside the trained area. W: everything else (air.saved)."""
    trees, B, _ = learned("-".join(M)); o = {}
    for k in trees:
        F = [R[m][k][IN] for m in M]; X, base = feats(k, F, h, v, B); p = guess(trees[k], X); p = (p + closer("-".join(M), X, p, base, h, W) if k == "t2" else p).reshape(base.shape); o[k] = base + p if k == "t2" else sm(pmm(sm(np.maximum(p, 0), 3), F), 3)
    return o

def ease(ok):
    """1 well inside an area, 0 outside it."""
    return np.clip(sm(np.minimum(sm(ok.astype("f4"), 7) * 2 - 1, 1).clip(0), 5), 0, 1) * ok
def other(X, b, v):
    """The models our AI wasn't trained with, their usual misses taken out, averaged in: (2 of them count 40%)."""
    x = np.load(D + "fix-extra.npz") if not hasattr(other, "x") else other.x; other.x = x; n = 0; t = 0
    for m, f in X.items():
        if m in ("hrrr", "refs") or f"{m}{v.hour}" not in x: continue
        a = f["t2"].copy(); a[IN] += x[f"{m}{v.hour}"] / 100; k = ease(np.isfinite(a)); t = t + k * np.where(np.isfinite(a), a, 0); n = n + k
    return b if isinstance(n, int) else (3 * b + t) / (3 + n)
NOW = {6: (.34, .16, -.2), 12: (.19, .02, 0), 18: (.15, .02, 0), 24: (.11, 0, 0)}
def now_fix(E, h, v):
    """What the first hours' measured temperatures say about the rest of the day: the GFS and HRRR miss beyond their usual one, fading by hour 24."""
    e, at = E; _, B, _ = learned("gfs-hrrr"); q = (v - timedelta(hours=h) + timedelta(hours=at)).hour; a, w = q // 6 * 6, q % 6 / 6; u = np.full(e.shape, np.nan, "f4"); u[IN] = ((1 - w) * B[a] + w * B[(a + 6) % 24]).mean(0)
    d = e - u; k = ease(np.isfinite(d)); d = np.clip(np.where(np.isfinite(d), d, 0), -8, 8); return k * sum(c * (sm(d, n) if n > 1 else d) for c, n in zip(NOW[h], (1, 5, 21)))

def blend(R, h, v, X={}, E=None, A=None):
    """R: {model: fields}. The best estimate at hour h (valid time v) from whichever models are there. X: extra models (extra.py), E: readings from the first hours. A: what else the GFS and Euro AI say (air.py)."""
    M = next(s for s in SETS if all(q in R for q in s)); W = learned("-".join(M))[2]; o = {}
    for k in ("msl", "z5"):
        x = h / 48 - .5; a = x - np.floor(x); w = [W[k][int(np.clip(np.floor(x) + q, 0, 7))] for q in (0, 1)]; o[k] = sum(((1 - a) * p + a * q) * R[m][k] for p, q, m in zip(*w, M))
    o["t85"] = np.mean([R[m]["t85"] for m in M], 0); t = np.mean([R[m]["t2"] for m in M], 0)
    if M == ["gfs", "aigfs"]:        # the AI GFS archive starts in April 2026: too short to train on, and this did better in the Sep-Dec 2026 test
        o["t2"] = out((corrected(["gfs"], R, h, v, A)["t2"] + (R["aigfs"]["t2"] + bias("aigfs", v.hour))[IN]) / 2, t); o["pr"] = sm(pmm(sm(.3 * R["gfs"]["pr"] + .7 * R["aigfs"]["pr"], 3), [R["gfs"]["pr"], R["aigfs"]["pr"]]), 3)
    elif M == ["aicon"]:             # before the GFS is out: Germany's AI model and the HRRR, their usual misses taken out (AICON's archive starts Oct 20, 2026: too short to train on)
        a = R["aicon"]; H = X.get("hrrr", {}); o["t2"] = a["t2"] + bias("aicon", v.hour); o["pr"] = a["pr"]; X = {m: f for m, f in X.items() if m != "aicon"}
        if h <= 48 and "pr" in H:
            ok = np.isfinite(H["t2"]) & np.isfinite(H["pr"]); g = ease(ok); b = np.zeros(EDGE.shape, "f4"); b[IN] = learned("gfs-hrrr")[1][v.hour][1]; q = np.where(ok, H["pr"], a["pr"])
            o["t2"] = o["t2"] + g / 2 * (np.where(ok, H["t2"], o["t2"]) + b * ok - o["t2"]); o["pr"] = sm(pmm(sm((a["pr"] + q) / 2, 3), [a["pr"], q]), 3)
    else: c = corrected(M, R, h, v, A); o["t2"] = out(c["t2"], t); p = np.mean([R[m]["pr"] for m in M], 0); o["pr"] = out(c["pr"], p) if "pr" in c else p      # the GFS alone: only its temperature was trained
    H = X.get("hrrr", {}); T = ["gfs", "hrrr"] if M == ["gfs", "aigfs"] else M + ["hrrr"]
    if h <= 48 and "pr" in H and "-".join(T) in HR:
        ok = np.isfinite(H["t2"]) & np.isfinite(H["pr"]); f = {k: np.where(ok, H[k], R["gfs"][k]) for k in ("t2", "pr")}; c = corrected(T, {**R, "hrrr": f}, h, v, A); g = ease(ok)[IN]
        if M == ["gfs", "aigfs"]: c["t2"] = (1 - AG[0]) * c["t2"] + AG[0] * (R["aigfs"]["t2"] + bias("aigfs", v.hour))[IN]; a = R["aigfs"]["pr"][IN]; c["pr"] = sm(pmm(sm((1 - AG[1]) * c["pr"] + AG[1] * a, 3), [R["gfs"]["pr"][IN], f["pr"][IN], a]), 3)
        for k in ("t2", "pr"): b = o[k].copy(); b[IN] = g * c[k] + (1 - g) * b[IN]; o[k] = out(b[IN], o[k])
    if X:
        o["t2"] = other(X, o["t2"], v); W = [X[m]["pr"] for m in ("gdps", "aicon") if "pr" in X.get(m, {})]
        if W: o["pr"] = pmm(.8 * o["pr"] + .2 * np.mean([np.nan_to_num(w) for w in W], 0), [o["pr"]])
    if E is not None and h in NOW: o["t2"] = o["t2"] + now_fix(E, h, v)
    return {k: a.astype("f4") for k, a in o.items()}

def settled(t2, t85, oro=ORO):
    """Inches of snow on the ground for each tenth of an inch of water, for one ensemble member: how likely snow is, how fluffy, and how much melts.
    10:1 whenever it's cold enough made the ensemble's snow about half again too much in November and December 2026 (12 runs against 7 AM snow reports).
    This one is right on average there and in January to March 2026 (7 runs, where 10:1 was fine too)."""
    t, a = t2 - 273.15, t85 - 273.15; hi = oro > 1200; e = lambda x: 1 / (1 + np.exp(x)); p = e((t * 1.8 - 2.3) / .9) * np.where(hi, 1, e(a / .7)); w = np.where(hi, t, np.maximum(t, a))
    return (p * np.clip(8 - .3 * w, 3, 16) * np.clip((1.5 - t) / 1.5, .2, 1) / 10).astype("f4")

def late(h):
    """What's taken off each ensemble member's snow late in the run: nothing to day 7, .7 on day 9, .6 from day 11. Uncorrected, the members' average had 1.6 times the snow that
    fell on days 8 to 10 and 2.1 times on days 11 to 14, while the rain was right. PROJECT_NOTES.md, "Too much snow late in the ensemble"."""
    return float(np.interp(h, (168, 216, 264), (1, .7, .6)))

def joined(B, S, G, h, v, I=None, last=180, C=None):
    """The trial's mix B with G, the average of NOAA's AI ensemble (out with the AI GFS). It counts most late in the run. Test: PROJECT_NOTES.md, "The
    global run along with the GFS". S: the single forecasts, whose mix of light and heavy amounts the precipitation keeps.
    I: Germany's ICON, to its last hour. C: the Canadian model, which fades out from day 7 to day 9 (past that it made the mix worse)."""
    r = float(np.clip((h - 60) / 24, 0, 1)); w, t, p = (r * float(np.interp(h, (96, 192, 336), q)) for q in ((.62, .68, .74), (.3, .6, .6), (.5, .7, .75))); o = {k: (1 - w) * B[k] + w * G[n] for k, n in (("msl", "msl"), ("z5", "z500"), ("t85", "t850"))}
    o["t2"] = (1 - t) * B["t2"] + t * G["t2"]; q = (1 - p) * B["pr"] + p * G["pr"]
    for X, c, e, d in ((I, .3, last + 6, 30), (C, .3, 222, 48)):
        if not X: continue
        c = r * c * float(np.clip((e - h) / d, 0, 1)); z = c * (.8 if X is C else 1); g = c * (.55 if X is C else 1); q = (1 - g) * q + g * X["pr"]      # the Canadian model is less good at temperature and rain
        for k, n in (("msl", "msl"), ("z5", "z500"), ("t85", "t850")): o[k] = (1 - c) * o[k] + c * X[n]
        o["t2"] = (1 - z) * o["t2"] + z * X["t2"]
    o["pr"] = sm(pmm(sm(q, 3), [S[m]["pr"] for m in ("gfs", "aigfs")]), 3) if p else B["pr"]
    return {k: a.astype("f4") for k, a in o.items()}

def kind(t2, t85):
    """(snow, ice) masks: a simple temperature rule. Over high ground 850 mb is under the ground, so the surface decides."""
    T = (t2 - 273.15) * 1.8 + 32; hi = ORO > 1200; s = np.where(hi, T <= 34, (t85 <= 273.15) & (T <= 35)); return s, ~hi & ~s & (T <= 32)
