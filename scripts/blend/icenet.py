"""The precipitation type network: chance of rain, snow, freezing rain and sleet from the GFS's whole maps of temperature and humidity at six
levels, not square by square. Trained on Wyatt's PC (RTX 4070), Jan 1, 2027, on ERA5 maps and airport reports, winters 2000-01 to 2022-23.

Alone it's worse than the trees (ptype.py), half and half it's better than either. 10,596 airport reports since November 2025 it had not seen, trees / both:
right .852 / .855, within 4 C of freezing .825 / .830, freezing rain overlap .265 / .304 (447 reports), snow .773 / .781, rain .788 / .788. The weights
(26 MB) are in R2, model/ptype-net-1.onnx. Without them, or a GFS field, the trees' answer stays."""
import os, numpy as np
from concurrent.futures import ThreadPoolExecutor
import extra
from feeds import IN, crop, get, gfs_url, there
J = None                                                        # set by run.py
KEY = "model/ptype-net-1.onnx"; SIZE = 25813234; _s = None
LV = (500, 600, 700, 850, 925, 1000); ICE = np.array([1, 1, 1.5, 3])[:, None, None]
WANT = [(n, f"{l} mb") for n in ("TMP", "RH") for l in LV] + [("TMP", "2 m above ground"), ("DPT", "2 m above ground"), ("UGRD", "10 m above ground"), ("VGRD", "10 m above ground")]
def file(): return f"{J.dir}/ptype-net.onnx"
def fetch():
    """Get the weights once a run. Never raises."""
    try:
        import sys; sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import onnxruntime, r2read
        if not os.path.exists(file()):
            b = r2read.get_bytes(KEY)
            if not b or len(b) != SIZE: raise IOError(f"{len(b or b'')} bytes")
            with open(file(), "wb") as f: f.write(b)
        print("precipitation type network ready", flush=True)
    except Exception as e: print("no precipitation type network, the trees' types stay:", type(e).__name__, str(e)[:100], flush=True)
def fields(d, h):
    u = gfs_url(d, h, 0 if there([gfs_url(d, h) + ".idx"]) else 1); L = extra.index(u); W = {}
    for a, l in enumerate(L):
        if (l[3], l[4]) in WANT and l[5] == f"{h} hour fcst": W.setdefault((l[3], l[4]), (int(l[1]), int(L[a + 1][1]) - 1 if a + 1 < len(L) else ""))
    with ThreadPoolExecutor(6) as T: return np.stack(list(T.map(lambda w: crop(get(u, W[w]))[IN], WANT))).astype("f4")
def chances(x):
    """x: fields(). (4, 121, 253): rain, snow, freezing rain, sleet."""
    global _s
    if _s is None: import onnxruntime as ort; o = ort.SessionOptions(); o.intra_op_num_threads = 1; _s = ort.InferenceSession(file(), o, providers=["CPUExecutionProvider"])
    return _s.run(None, {"T": x[None, :6], "R": x[None, 6:12], "sfc": x[None, 12:]})[0][0]
def mixed(P, h):
    """P: the trees' chances before ptype.ICE. Returns them mixed half and half with the network's and with the ice weights on, easing into the trees' own at the network's edge, or None."""
    from ptype import ICE as OLD
    if not J or not 6 <= h <= 48 or not os.path.exists(file()): return None
    try:
        n = chances(fields(J.run, h))
        if not np.isfinite(n).all(): raise ValueError("gaps")
        ny, nx = n.shape[1:]; e = np.minimum(np.minimum(*np.ogrid[:ny, :nx]), np.minimum(*np.ogrid[ny - 1:-1:-1, nx - 1:-1:-1])); w = np.zeros(P.shape[1:], "f4"); w[IN] = np.clip((e + 1) / 9, 0, 1)
        N = np.zeros_like(P); N[(slice(None), *IN)] = n / n.sum(0); new = (P / P.sum(0) + N) * ICE; old = P * OLD; return (1 - w) * old / old.sum(0) + w * new / new.sum(0)
    except Exception as x: print("precipitation type network left out at hour", h, type(x).__name__, str(x)[:100], flush=True); return None
