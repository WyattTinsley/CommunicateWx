"""What else the GFS and the Euro AI say about each place and hour: wind, humidity, clouds, sun, snow on the ground, soil, higher layers.

Our temperature comes from each model's own temperature first. A second set of trees (data/t2x-*) then looks at all of this and
corrects what the first ones usually still miss. (The same for rain didn't help.) It fades out from day 5 to day 6, where it no longer helped.
All of it is best effort: without these fields the run goes on as before."""
import json, os, numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import uniform_filter
from feeds import get, crop, values, gfs_url, ec_url, IN
J = None                                                        # set by run.py
END = 144                                                       # hours: the temperature trees stop here, wind and dew point go on
G = {("DPT", "2 m above ground"): "d2", ("UGRD", "10 m above ground"): "u", ("VGRD", "10 m above ground"): "v", ("TMP", "surface"): "skin", ("SNOD", "surface"): "snod", ("SOILW", "0-0.1 m below ground"): "soil", ("TMP", "925 mb"): "t925", ("TMP", "850 mb"): "t850", ("RH", "850 mb"): "r850", ("RH", "700 mb"): "r700", ("VVEL", "700 mb"): "w700", ("UGRD", "850 mb"): "u850", ("VGRD", "850 mb"): "v850", ("PWAT", "entire atmosphere (considered as a single layer)"): "pw", ("CAPE", "surface"): "cape", ("HPBL", "surface"): "pbl", ("GUST", "surface"): "gust"}
SIX = {("TCDC", "entire atmosphere"): "cl", ("LCDC", "low cloud layer"): "lc", ("HCDC", "high cloud layer"): "hc", ("DSWRF", "surface"): "sun", ("ACPCP", "surface"): "conv", ("TMAX", "2 m above ground"): "mx", ("TMIN", "2 m above ground"): "mn"}      # averages, sums and extremes of the last 6 hours
A = {("2d", ""): "d2", ("10u", ""): "u", ("10v", ""): "v", ("skt", ""): "skin", ("tcc", ""): "cl", ("lcc", ""): "lc", ("hcc", ""): "hc", ("tcw", ""): "pw", ("sot", "1"): "stl", ("vsw", "1"): "soil", ("t", "925"): "t925", ("t", "850"): "t850", ("q", "850"): "q850", ("q", "700"): "q700", ("w", "700"): "w700", ("u", "850"): "u850", ("v", "850"): "v850"}
WARM = ("d2", "skin", "mx", "mn", "t925", "t850", "stl"); WIDE = {"g": ("r700", "w700", "pw", "conv", "u850", "v850"), "a": ("q700", "w700", "pw")}      # WARM: temperatures. WIDE: also averaged over the surroundings
def gfs(d, h):
    for src in (0, 1):
        u = gfs_url(d, h, src); ix = get(u + ".idx")
        if ix: break
    else: return None, {}
    L = [l.split(":") for l in ix.decode().strip().split("\n")]; W = {}
    for a, l in enumerate(L):
        q = (l[3], l[4]); k = G.get(q) if "ave" not in l[5] else None
        if q in SIX and any(x in l[5] for x in ("ave", "acc", "max", "min")) and (f"{h-6}-{h} hour" in l[5] or (h % 24 == 0 and "day" in l[5] and "acc" not in l[5])): k = SIX[q]
        if k and k not in W: W[k] = (int(l[1]), int(L[a + 1][1]) if a + 1 < len(L) else int(l[1]) + 2000000)
    return u, W
def euro_ai(d, h):
    u = ec_url(d, h, "aifs-single", "fc"); ix = get(u + ".index"); W = {}
    for l in ix.decode().strip().split("\n") if ix else []:
        q = json.loads(l); k = A.get((q["param"], str(q.get("levelist", "")) if q["levtype"] != "sfc" else ""))
        if k and k not in W: W[k] = (q["_offset"], q["_offset"] + q["_length"])
    return u + ".grib2", W
def path(m, h): return f"{J.dir}/d/air-{m}-{h}.npz"
def read(a):
    """One hour of one model, in the area our AI learned from. Never raises."""
    h, m = a; f = path(m, h)
    if os.path.exists(f) or (m == "a" and h > 360): return
    try:
        u, W = (gfs if m == "g" else euro_ai)(J.run, h); R = []; o = {}
        for k, (s, e) in sorted(W.items(), key=lambda x: x[1]):   # pieces next to each other are read together
            if R and s - R[-1][1] < 300000: R[-1][1] = e; R[-1][2].append((k, s, e))
            else: R.append([s, e, [(k, s, e)]])
        with ThreadPoolExecutor(6) as T: B = list(T.map(lambda r: get(u, (r[0], r[1] - 1)), R))
        for b, (s, _, ks) in zip(B, R):
            for k, x, y in ks if b else ():
                v = crop(b[x - s:y - s]); v = np.where(v > 9e20, np.nan, v) - (273.15 if k in WARM else 0); o[k] = v[IN].astype("f4")
                if k in WIDE[m]: o[k + "s"] = uniform_filter(o[k], 9, mode="nearest")
        if len(W) == len(o) - sum(k in o for k in WIDE[m]) and len(W) >= (len(G) + len(SIX) if m == "g" else len(A)): np.savez(f + ".part.npz", **o); os.replace(f + ".part.npz", f)
        else: print("air", m, h, "not complete:", len(W), len(o), flush=True)
    except Exception as e: print("air", m, h, type(e).__name__, str(e)[:100], flush=True)
_t = {}
def trees(k, use):
    """Wind speed (ws), gust (gu), their high side (wshi, guhi) and dew point (d2), learned from the GFS alone (g) or with the Euro AI (ga)."""
    if (k, use) not in _t:
        import gzip, lightgbm as lgb
        f = f"{os.path.dirname(os.path.abspath(__file__))}/data/more-{k}-{use}.txt.gz"; _t[k, use] = lgb.Booster(model_str=gzip.open(f, "rt").read()) if os.path.exists(f) else None
    return _t[k, use]
def corrected(h, v):
    """Our own wind speed, gust (m/s) and dew point (C) in the trained area, or {} without the fields. They learned from NOAA's measured maps."""
    import model, second
    W = saved(h); use = "ga" if "a_u" in W else "g"
    if "g_u" not in W or any(trees(k, use) is None for k in ("ws", "wshi", "d2")): return {}
    O = model.ORO[IN]; y = v.timetuple().tm_yday * 2 * np.pi / 365.25; sp = lambda m, a, b: np.hypot(W[f"{m}_{a}"], W[f"{m}_{b}"]); near = lambda n: O - uniform_filter(O, n, mode="nearest")
    F = dict(W, lat=model.la, lon=model.lo, oro=O, hi=near(5), hw=near(21), lead=h, hour=v.hour, sd=np.sin(y), cd=np.cos(y), **{f"{m}_ws": sp(m, "u", "v") for m in use}, **{f"{m}_ws8": sp(m, "u850", "v850") for m in use})
    def ask(k): g = trees(k, use); return g.predict(np.stack([np.broadcast_to(np.ravel(F[q]), O.size) for q in g.feature_name()], 1).astype("f4"), num_threads=1).reshape(O.shape)
    mean = lambda q: sum(F[f"{m}_{q}"] for m in use) / len(use); p = {"ws": mean("ws") + ask("ws"), "d2": mean("d2") + ask("d2")}; E = second.winds(h) if use == "ga" else {}
    step = lambda k, base, q: q + second.wind(k, h, F, base, q, p["ws"] if k == "d2" else q, q if k == "d2" else mean("d2"), E); o = {"d2": step("d2", mean("d2"), p["d2"])}
    for k, base, lo, span, part in (("ws", mean("ws"), 14, 8, .5), ("gu", W["g_gust"], 25, 15, 1)):
        if k == "gu" and (h > 72 or trees("gu", use) is None): continue
        a = step(k, base, p["ws"] if k == "ws" else base + ask(k)); b = np.maximum(base + ask(k + "hi"), a); r = np.clip((b * 2.237 - lo) / span, 0, 1) * part; o[k] = np.maximum(a * (1 - r) + b * r, 0)      # the best guess alone misses strong wind: lean to the high side there
    return {k: a.astype("f4") for k, a in o.items()}
def wanted(stage): return {"early": "", "live": "g"}.get(stage, "ga")
def saved(h):
    """{'g_wind...': field} for one hour, both models together."""
    o = {}
    for m in "ga":
        if J and os.path.exists(path(m, h)):
            with np.load(path(m, h)) as z: o.update({f"{m}_{k}": z[k] for k in z.files})
    return o
