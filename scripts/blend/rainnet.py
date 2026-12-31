"""The rain network: 6-hour rain to hour 60 from the maps themselves, not square by square. Trained on Wyatt's PC (RTX 4070), Dec 31, 2026.

It sees the GFS, Euro AI, HRRR (to hour 48), REFS, the Euro AI ensemble and what our trees (second.py) make of them, and gives the chance of
seven amounts, which become one map. 100 past runs it had not seen, hours 6/12/24/36/48/60, overlap with the real area of half an inch, this and
the trees: .402 .366 .329 .321 .307 .282 / .386 .346 .322 .302 .299 .282; its average miss is smaller at every hour. The weights (71 MB) are in
R2, model/rain-net-1.onnx. If they, a model or an ensemble are missing, the trees' map stays."""
import math, os, numpy as np
from datetime import timedelta
from feeds import IN
J = None                                                        # set by run.py
KEY = "model/rain-net-1.onnx"; SIZE = 71321679; _s = None
X = ("gfs_pr", "gfs_t2", "aifs_pr", "aifs_t2", None, None, "hrrr_pr", "hrrr_t2", "gfs_pw", "gfs_u850", "gfs_v850", "gfs_msl", "aifs_pw", "aifs_u850", "aifs_v850", "aifs_msl")
E = ("trees_pr", "refs_pr", "refs_lp", "refs_sd", "aeens_pr", "aeens_w5"); SC = {"t2": (5, 0), "msl": (10, 1000), "w5": (1, 0)}      # stored as whole numbers in training
T = [0.25, 1.27, 2.54, 6.35, 12.7, 25.4, 50.8]; CUT = [0.46, 0.44, 0.42, 0.36, 0.3, 0.22, 0.16], [0.42, 0.4, 0.38, 0.34, 0.28, 0.18, 0.16]      # amounts in mm; the chance from which each is drawn, to hour 24 and after
def file(): return f"{J.dir}/rain-net.onnx"
def fetch():
    """Get the weights once a run. Never raises."""
    try:
        import sys; sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import onnxruntime, r2read
        if not os.path.exists(file()):
            b = r2read.get_bytes(KEY)
            if not b or len(b) != SIZE: raise IOError(f"{len(b or b'')} bytes")
            with open(file(), "wb") as f: f.write(b)
        print("rain network ready", flush=True)
    except Exception as e: print("no rain network, the trees' rain stays:", type(e).__name__, str(e)[:100], flush=True)
def stack(F, names):
    o = np.full((1, len(names), 121, 253), -9990, "f4")
    for i, n in enumerate(names):
        if n and F.get(n) is not None: s, z = SC.get(n.split("_")[1], (10, 0)); a = np.asarray(F[n], "f4"); o[0, i] = np.where(np.isfinite(a), np.round((a - z) * s), -9990)
    return o
def draw(F, v, h):
    """F: the 121 x 253 fields by name (mm, C, m/s, hPa, percent). v: the hour it's for, h hours into the run. Rain in mm."""
    global _s
    if _s is None: import onnxruntime as ort; o = ort.SessionOptions(); o.intra_op_num_threads = 1; _s = ort.InferenceSession(file(), o, providers=["CPUExecutionProvider"])
    a, b = 2 * math.pi * v.hour / 24, 2 * math.pi * v.timetuple().tm_yday / 365.25
    p = np.clip(_s.run(None, {"x": stack(F, X), "extra": stack(F, E), "clk": np.array([[h / 72 - 1, math.log(h / 30), math.sin(a), math.cos(a), math.sin(b), math.cos(b)]], "f4")})[0][0], 1e-5, 1 - 1e-5)
    c = np.array(CUT[h > 24])[:, None, None]; lg = lambda q: np.log(q / (1 - q)); g = np.minimum.accumulate(np.minimum.accumulate(lg(p), 0) - lg(c), 0); out = np.zeros(p.shape[1:], "f4")
    for k, t in enumerate(T):
        a = t * (T[k + 1] / t) ** np.clip(g[k] / np.maximum(g[k] - g[k + 1], 1e-4), 0, 1) if k + 1 < len(T) else t * np.exp(np.clip(g[k], 0, 1)); out = np.where(g[k] >= 0, a, out)
    return out
def rain(h, S, ex, trees, e):
    """Rain over the trained part of the map, or None. S: the single models' maps, ex: extra.saved(h), trees: second.py's rain, e: second.spread() there."""
    if not J or not 6 <= h <= 60 or not os.path.exists(file()): return None
    try:
        import more
        F = {"trees_pr": trees, "aeens_pr": e["pr"], "aeens_w5": 100 * e["w5"], **{f"refs_{k}": ex["refs"][k][IN] for k in ("pr", "lp", "sd")}}
        for m in ("gfs", "aifs"):
            u = more.saved(h, m); F.update({f"{m}_pr": S[m]["pr"][IN], f"{m}_t2": S[m]["t2"][IN] - 273.15, f"{m}_msl": S[m]["msl"][IN] / 100, f"{m}_pw": u["pwat"][IN], f"{m}_u850": u["u850"][IN], f"{m}_v850": u["v850"][IN]})
        if h <= 48: F.update(hrrr_pr=ex["hrrr"]["pr"][IN], hrrr_t2=ex["hrrr"]["t2"][IN] - 273.15)
        o = draw(F, J.run + timedelta(hours=h), h); ok = np.isfinite(F["refs_pr"]); return np.where(ok, o, np.nan)
    except Exception as x: print("rain network left out at hour", h, type(x).__name__, str(x)[:100], flush=True); return None
