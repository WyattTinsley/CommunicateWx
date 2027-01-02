"""Where the heaviest rain falls in the short range: two sets of three networks (U-Nets trained on Wyatt's PC on rain before July 1, 2026) read the whole maps of the GFS, the Euro AI
and the HRRR and give the chance of 1 and of 2 inches in 6 hours. Hours 6 to 60 and 66 to 84. Our amount goes up where that chance is higher than usual for it and down where it's lower.
259 runs since August 13, 2026, dates left out: PROJECT_NOTES.md, "Heavy rain networks". Weights in R2 (KEY). Without them, or a model, the rain stays as it was."""
import json, math, os, sys, numpy as np
from datetime import timedelta
import extra, feeds, more as global_more
from feeds import DET, IN, crop, gfs_url
KEY = {"6-60": ("model/hr-rain-near-1.onnx", 66724211), "66-84": ("model/hr-rain-far-1.onnx", 66648144)}; J = None; _s, _f = {}, {}      # J: the run's folder, set by hires.py
M = ("pw", "u850", "v850", "msl")
X = {"6-60": ("gfs_pr", "gfs_t2", "aifs_pr", "aifs_t2", None, None, "hrrr_pr", "hrrr_t2", *(f"gfs_{k}" for k in M), *(f"aifs_{k}" for k in M)), "66-84": tuple(f"{m}_{k}" for m in ("gfs", "aifs") for k in ("pr", "t2", *M))}; SC = {"t2": (5, 273.15), "msl": (.1, 1e5)}      # whole numbers in training
USUAL = {"6-60": [[[2.708, 2.944, 3.157, 3.35, 3.584, 3.829, 4.111], [-3.093, -2.633, -2.213, -1.843, -1.505, -1.214, -0.99]], [[2.708, 2.944, 3.157, 3.35, 3.584, 3.829, 4.111], [-4.285, -4.162, -4.007, -3.831, -3.619, -3.413, -3.138]]], "66-84": [[[2.708, 2.944, 3.157, 3.35, 3.584, 3.829], [-2.983, -2.485, -2.092, -1.67, -1.352, -1.126]], [[2.708, 2.944, 3.157, 3.35, 3.584, 3.829], [-4.327, -4.152, -3.95, -3.607, -3.315, -3.186]]]}      # by our amount (log of mm + 1): the usual log of the chance + .01, for 1 and 2 inches
def part(h): return "6-60" if 6 <= h <= 60 else "66-84" if 66 <= h <= 84 else None
def file(p): return f"{J}/rain-{p}.onnx"
def fetch():
    """Get the weights once a run. Never raises."""
    for p, (k, size) in KEY.items():
        try:
            sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import onnxruntime, r2read
            if not os.path.exists(file(p)):
                b = r2read.get_bytes(k)
                if not b or len(b) != size: raise IOError(f"{len(b or b'')} bytes")
                with open(file(p), "wb") as f: f.write(b)
            print("heavy rain network ready, hours", p, flush=True)
        except Exception as e: print("no heavy rain network for hours", p, type(e).__name__, str(e)[:100], flush=True)
def fields(d, h):
    """What the networks read, as in their training (rainfetch.py in the project files): {name: 121 x 253 in K, mm, m/s, Pa}."""
    if _f.get("at") == (d, h): return _f["F"]      # the temperature network reads the same
    F = {}; want = ("pwat", "u850", "v850", "msl")
    for m in ("gfs", "aifs"):
        b = feeds.single(d, h, m); u = global_more.ncep(gfs_url(d, h), h, crop, only=want) if m == "gfs" else global_more.ecmwf(d, h, DET[m], "fc", only=want)
        F.update({f"{m}_{n}": a[IN] for n, a in (("pr", b["pr"]), ("t2", b["t2"]), ("pw", u["pwat"]), ("u850", u["u850"]), ("v850", u["v850"]), ("msl", u["msl"]))})
    if h <= 48: r = extra.noaa("hrrr", d, h); F.update(hrrr_pr=r["pr"][IN], hrrr_t2=r["t2"][IN])
    _f.update(at=(d, h), F=F); return F
def stack(F, X):
    o = np.full((1, len(X), 121, 253), -9990, "f4")
    for i, n in enumerate(X):
        if n in F: s, z = SC.get(n.split("_")[1], (10, 0)); o[0, i] = np.nan_to_num(np.round((F[n] - z) * s), nan=-9990)
    return o
def run(x, v, h):
    """(2, 121, 253): the chances of 1 and of 2 inches in the 6 hours up to h."""
    p = part(h)
    if p not in _s: import onnxruntime as ort; q = ort.SessionOptions(); q.intra_op_num_threads = 1; _s[p] = ort.InferenceSession(file(p), q, providers=["CPUExecutionProvider"])
    a, b = 2 * math.pi * v.hour / 24, 2 * math.pi * v.timetuple().tm_yday / (365.25 if p == "6-60" else 365)
    c = [*((h / 72 - 1, math.log(h / 30)) if p == "6-60" else (h / 84,)), math.sin(a), math.cos(a), math.sin(b), math.cos(b)]
    return np.clip(_s[p].run(None, {"x": x, "clk": np.array([c], "f4")})[0][0][[5, 6]], 0, 1)      # of .25, 1.27, 2.54, 6.35, 12.7, 25.4 and 50.8 mm
def chances(d, h, lat, lon):
    """The same at our points (2, points), or None. Never raises."""
    if not J or not part(h) or not os.path.exists(file(part(h))): return None
    try:
        from scipy.ndimage import map_coordinates
        n = run(stack(fields(d, h), X[part(h)]), d + timedelta(hours=h), h)
        if not np.isfinite(n).all(): raise ValueError("gaps")
        return np.stack([map_coordinates(a, ((52 - lat) * 4, (lon + 128) * 4), order=1, mode="nearest") for a in n]).astype("f4")
    except Exception as e: print("  heavy rain network left out at hour", h, type(e).__name__, str(e)[:100], flush=True); return None
def steer(q, p, lon, h):
    """6 hours of precipitation (mm), from 15 mm up (fully from 30), east of the Rockies: a factor from how far the chances p are from what's usual for our amount.
    1 inch counts to 25 mm, 2 inches from 45 mm."""
    l = np.log(np.maximum(q, 0) + 1); f = [np.log(p[j] + .01) - np.interp(l, *USUAL[part(h)][j]) for j in (0, 1)]; m = np.clip((q - 25) / 20, 0, 1)
    k = .2 * np.clip((q - 15) / 15, 0, 1) * np.clip((lon + 103) / 6, 0, 1); return np.where(k > 0, (q + 1) * np.exp(k * np.clip((1 - m) * f[0] + m * f[1], -1.5, 1.5)) - 1, q).astype("f4")
