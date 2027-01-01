"""Two more models the short-range specialists listen to from 5 h 37 min after the run time on: Germany's ICON (DWD, its own 13 km mesh) and Canada's regional
RDPS (Environment Canada, 10 km, to 84 h). Both read from Open-Meteo's open archive (CC BY 4.0), where our training runs came from too. PROJECT_NOTES.md,
"ICON and Canada's regional model". The same code for training and live; best effort: without them the forecast stands as it was."""
import json, os, subprocess, tempfile, threading, time, numpy as np, requests
from concurrent.futures import ThreadPoolExecutor
import extra
NAME = {"ic": "dwd_icon_global_native", "ca": "cmc_gem_rdps_10km"}
VARS = {"ic": dict(t2="temperature_2m", rh="relative_humidity_2m", u="wind_u_component_10m", v="wind_v_component_10m", gu="wind_gusts_10m", pr="precipitation", sn="snowfall_water_equivalent"),
        "ca": dict(t2="temperature_2m", rh="relative_humidity_2m", ws="wind_speed_10m", gu="wind_gusts_10m", pr="precipitation", sn="snowfall_water_equivalent")}
MESH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "hr-icon-mesh.npz")      # ICON's points from 23 to 51 N, 128 to 63 W: their number in the file, latitude, longitude
POLE = -31.758286, 87.596985; ENDS = (-3.771976, -124.61325), (50.039913, 32.107147); SIZE = 1045, 1140      # the RDPS's turned grid: its pole, first and last point, rows and columns (from the archive's own description)
def turned(la, lo):
    r = np.radians; f, l, p = r(la), r(lo - POLE[1]), r(POLE[0]); return np.degrees(np.arcsin(np.sin(p) * np.sin(f) - np.cos(p) * np.cos(f) * np.cos(l))), np.degrees(np.arctan2(np.cos(f) * np.sin(l), np.sin(p) * np.cos(f) * np.cos(l) + np.cos(p) * np.sin(f)))
base = lambda m, run: f"{extra.OM}/{NAME[m]}/{run:%Y/%m/%d/%H}00Z/"
def hours(m, run):
    """The hours of this run that are in the archive, [] when it isn't there. The list is written last."""
    try: return [int(h) for h in (np.array([np.datetime64(x[:16]) for x in requests.get(base(m, run) + "meta.json", timeout=30).json()["valid_times"]]) - np.datetime64(f"{run:%Y-%m-%dT%H}")) / np.timedelta64(1, "h")]
    except Exception: return []
def out(run, last=84): return all({*range(0, last + 1, 3)} <= set(hours(m, run)) for m in NAME)
class Web:
    """A file on the web that is only read where needed, in blocks of 256 KB: 50 MB of ICON's 850."""
    N = 1 << 18
    def __init__(s, u): s.path = s.full_name = u; s.fs = s; s.p = 0; s.K = {}; s.S = requests.Session(); r = s.S.head(u, timeout=30); r.raise_for_status(); s.length = int(r.headers["Content-Length"])
    def size(s, *a, **k): return s.length
    def block(s, j):
        for t in range(4):
            try:
                r = s.S.get(s.path, headers={"Range": f"bytes={j * s.N}-{(j + 1) * s.N - 1}"}, timeout=60)
                if r.status_code == 206: return r.content
            except requests.RequestException: pass
            time.sleep(1 + t)
        raise IOError(f"could not read {s.path}")
    def cat_file(s, path=None, start=0, end=None, **k):
        end = s.length if end is None else end; a = start // s.N; b = b""
        for j in range(a, (end - 1) // s.N + 1):
            if j not in s.K: s.K[j] = s.block(j)
            b += s.K[j]
        return b[start - a * s.N:end - a * s.N]
    _cat_file = cat_file
    def read(s, n=-1): b = s.cat_file(None, s.p, s.length if n < 0 else min(s.p + n, s.length)); s.p += len(b); return b
    def seek(s, o, w=0): s.p = [0, s.p, s.length][w] + o; return s.p
    def tell(s): return s.p
    def close(s): pass
def three(a, h):
    """Every third hour to 84 of hourly fields (places, hours): a file without hour 0 is one short."""
    n = a.shape[-1]; h = h[-n:] if n < len(h) else h; o = np.full((*a.shape[:-1], 29), np.nan, "f4")
    for i, x in enumerate(range(0, 85, 3)):
        if x in h: o[..., i] = a[..., h.index(x)]
    return o
class Abroad:
    """Their fields at our points. lat, lon: our points."""
    def __init__(s, run, lat, lon, folder):
        from scipy.spatial import cKDTree
        s.run, s.dir = run, folder; M = np.load(MESH); s.id = M["id"]; la, lo = M["lat"], M["lon"]; r = np.radians; u = lambda a, o: np.c_[np.cos(r(a)) * np.cos(r(o)), np.cos(r(a)) * np.sin(r(o)), np.sin(r(a))]
        d, s.i = cKDTree(u(la, lo)).query(u(lat, lon), k=3, workers=-1); w = 1 / (d + 1e-5); s.w = (w / w.sum(1, keepdims=True)).astype("f4")
        (y0, x0), (y1, x1), (y, x) = turned(*ENDS[0]), turned(*ENDS[1]), turned(lat, lon); y = (y - y0) / (y1 - y0) * (SIZE[0] - 1); x = ((x0 - x) % 360) / (x0 - x1) * (SIZE[1] - 1); Y, X = y.astype(int), x.astype(int); s.r0, s.c0 = Y.min(), X.min(); s.shape = Y.max() + 2 - s.r0, X.max() + 2 - s.c0; s.y, s.x, s.fy, s.fx = Y - s.r0, X - s.c0, (y - Y).astype("f4"), (x - X).astype("f4")
    def one(s, a):
        import omfiles
        m, k, h = a; u = base(m, s.run) + VARS[m][k] + ".om"
        if m == "ic":
            n = np.flatnonzero(np.diff(s.id) > 1100); R = omfiles.OmFileReader(Web(u)); v = np.empty((len(s.id), R.shape[2]), "f4")
            for p, q in zip(np.r_[0, n + 1], np.r_[n, len(s.id) - 1]): z = R[0, int(s.id[p]):int(s.id[q]) + 1, :]; v[p:q + 1] = z[s.id[p:q + 1] - s.id[p]]
        else:
            with tempfile.TemporaryDirectory(dir=s.dir) as t: subprocess.run(["curl", "-sfm", "240", "--retry", "3", "-o", t + "/f.om", u], check=True); v = omfiles.OmFileReader(t + "/f.om")[slice(int(s.r0), int(s.r0 + s.shape[0])), slice(int(s.c0), int(s.c0 + s.shape[1])), :]
        v = np.cumsum(np.nan_to_num(v), -1) if k in ("pr", "sn") else v; v = three(v, h)
        if k in ("pr", "sn"): v[..., 0] = 0
        elif not np.isfinite(v[..., 1:]).all(): raise IOError(f"gaps in {m} {k}")
        np.save(f"{s.dir}/{m}-{k}.npy", v)
    def fetch(s):
        """True when all of it came."""
        b = time.time()
        try:
            with ThreadPoolExecutor(4) as T: list(T.map(s.one, [(m, k, hours(m, s.run)) for m in NAME for k in VARS[m]]))
            print(f"  ICON and Canada's regional model read, {time.time() - b:.0f} s", flush=True); return True
        except Exception as e: print("  no ICON or Canadian model:", type(e).__name__, str(e)[:120], flush=True); return False
    def get(s, m, k, h):
        """One field at hour h on our points. p6, s6: the rain, and the snow as water, of the 6 hours before."""
        if k in ("p6", "s6"): f = np.load(f"{s.dir}/{m}-{dict(p6='pr', s6='sn')[k]}.npy", mmap_mode="r"); return s.put(m, f[..., h // 3] - f[..., h // 3 - 2])
        return s.put(m, np.load(f"{s.dir}/{m}-{k}.npy", mmap_mode="r")[..., h // 3])
    def put(s, m, v):
        v = np.ascontiguousarray(v)
        if m == "ic": return (v[s.i] * s.w).sum(1)
        y, x, a, c = s.y, s.x, s.fy, s.fx; return (v[y, x] * (1 - c) + v[y, x + 1] * c) * (1 - a) + (v[y + 1, x] * (1 - c) + v[y + 1, x + 1] * c) * a
    def surface(s, h):
        """{model: temperature and dew point (C), wind and gust (m/s)}"""
        o = {}
        for m in NAME:
            g = lambda k: s.get(m, k, h); t = g("t2"); e = np.log(np.clip(g("rh"), 1, 100) / 100) + 17.625 * t / (243.04 + t); o[m] = dict(t2=t, d2=243.04 * e / (17.625 - e), ws=np.hypot(g("u"), g("v")) if m == "ic" else g("ws"), gu=g("gu"))
        return o
def rain(a, q, h):
    """The root of our 6 hours of rain (q) moved a little toward theirs. a: an Abroad. 204 runs since October 3 2026, dates left out: miss 1.5 to 2% smaller (squared, on the root: 1.6 to 2.2%) at every range."""
    f = np.clip((h - 24) / 36, 0, 1); q = np.maximum(q, 0); d = lambda m: np.nan_to_num(np.sqrt(np.maximum(a.get(m, "p6", h), 0)) - q); return q + (.095 - .012 * f) * d("ic") + (.078 + .023 * f) * d("ca")
def snow(a, v, hrs):
    """(our inches of snow in 24 hours (v) with their say in it, {hour: their snow in the 6 hours before}). The root moves 20% toward ICON's and 20% toward the RDPS's
    (10 inches to 1 of water), less from 3 inches of ours up and not at all from 6: they'd draw big storms too small. 199 runs October to December 2026, 167,319 measured
    days, before / now: miss 5.7% smaller (4.2 to 8.1), overlap 1 in+ .473 / .488, 3 in+ .370 / .395 (days 3 and 4 .297 / .347), 6 in+ .303 / .302, 12 in+ the same."""
    S = {m: {x: np.maximum(a.get(m, "s6", x), 0) / 2.54 for x in hrs} for m in NAME}; q = np.sqrt(np.maximum(v, 0)); w = .2 * np.clip((6 - v) / 3, 0, 1)
    return (q + w * sum(np.nan_to_num(np.sqrt(sum(S[m].values())) - q) for m in NAME)) ** 2, {x: np.nan_to_num(S["ic"][x] + S["ca"][x]) for x in hrs}
def odds3(a, p, ours, e):
    """The chance of 3 inches in the 24 hours ending at e, with their snow in it. p: our chance, ours: our inches (the ones the odds learned from). Same runs as snow():
    skill .398 / .421 on days 1 and 2, .282 / .328 on days 3 and 4. 6 and 12 inches didn't gain."""
    S = [sum(np.maximum(a.get(m, "s6", x), 0) for x in range(e - 18, e + 1, 6)) / 2.54 for m in NAME]; S = [np.nan_to_num(v) for v in S]; c = np.clip(p, 1e-4, 1 - 1e-4); z = -4.483 + .266 * np.log(c / (1 - c)) + (.293 * np.sqrt(S[0]) + .454 * np.sqrt(S[1]) + 1.629 * np.sqrt(np.maximum(ours, 0))) / 3 ** .5
    return np.where(np.maximum(ours, np.maximum(*S)) < .05, p, 1 / (1 + np.exp(-z))).astype("f4")
