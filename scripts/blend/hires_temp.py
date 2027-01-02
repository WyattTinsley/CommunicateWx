"""Temperature in the short range also from three networks (U-Nets trained on Wyatt's PC on March 2025 to March 2026) that read the whole maps of the GFS, the Euro AI and the HRRR.
They know what whole maps look like when the models are wrong; our trees look at one place at a time. Small trees (data/hr-tnet-hgrea.txt.gz) say how much of it our own temperature
takes. 204 runs since October 3, 2026, dates left out: PROJECT_NOTES.md, "Temperature network". Weights in R2 (KEY). Without them, or a model, our temperature stays as it was."""
import math, os, sys, numpy as np
from datetime import timedelta
import hires_rain
KEY, SIZE = "model/hr-temp-1.onnx", 74690200; J = None; _s = []      # J: the run's folder, set by hires.py
X = ("gfs_t2", "aifs_t2", "hrrr_t2", *(f"gfs_{k}" for k in ("msl", "pw", "u850", "v850", "pr")), *(f"aifs_{k}" for k in ("msl", "pw", "u850", "v850", "pr")), "hrrr_pr")
NAMES = ("t_own", "t_gfs", "own_gfs", "lead", "land", "v41")      # as the small trees learned them
def file(): return f"{J}/temp.onnx"
def fetch():
    """Get the weights once a run. Never raises."""
    try:
        sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import onnxruntime, r2read
        if not os.path.exists(file()):
            b = r2read.get_bytes(KEY)
            if not b or len(b) != SIZE: raise IOError(f"{len(b or b'')} bytes")
            with open(file(), "wb") as f: f.write(b)
        print("temperature network ready", flush=True)
    except Exception as e: print("no temperature network:", type(e).__name__, str(e)[:100], flush=True)
def run(d, h, F):
    """Its temperature (C, 121 x 253) at hour h (6, 12, ... 84)."""
    if not _s: import onnxruntime as ort; q = ort.SessionOptions(); q.intra_op_num_threads = 1; _s.append(ort.InferenceSession(file(), q, providers=["CPUExecutionProvider"]))
    v = d + timedelta(hours=h); a, b = 2 * math.pi * v.hour / 24, 2 * math.pi * v.timetuple().tm_yday / 365.25
    return _s[0].run(["t2"], {"x": hires_rain.stack(F, X), "clk": np.array([[h / 72 - 1, math.log(h / 30), math.sin(a), math.cos(a), math.sin(b), math.cos(b)]], "f4"), "slot": np.array([(h // 6 - 1) * 4 + d.hour // 6], "i8")})[0][0, 0]
def apart(d, h):
    """How far it is from the GFS at hour h. Kept on disk: the hours in between need both neighbors'."""
    f = f"{J}/temp-{h}.npy"
    if not os.path.exists(f):
        F = hires_rain.fields(d, h); a = run(d, h, F) - (F["gfs_t2"] - 273.15)
        if not np.isfinite(a).all() or abs(a).max() > 30: raise ValueError("gaps or a jump")
        np.save(f"{f}.{os.getpid()}.npy", a.astype("f4")); os.replace(f"{f}.{os.getpid()}.npy", f)
    return np.load(f)
def move(d, h, own, F, lat, lon, ask):
    """What to add to our own temperature (C) at our points, 0 when it can't say. F: hires_more.surface()'s, ask: hires.ask."""
    if not J or not os.path.exists(file()) or not 6 <= h <= 84: return 0
    try:
        from scipy.ndimage import map_coordinates
        a = apart(d, h) if h % 6 == 0 else (apart(d, h - 3) + apart(d, h + 3)) / 2
        g = map_coordinates(a, ((52 - lat) * 4, (lon + 128) * 4), order=1, mode="nearest") + F["gt"]
        return ask("tnet", dict(zip(NAMES, (g - own, g - F["gt"], own - F["gt"], np.full(own.size, h, "f4"), F["land"], F["v41"]))), NAMES)
    except Exception as e: print("  temperature network left out at hour", h, type(e).__name__, str(e)[:100], flush=True); return 0
