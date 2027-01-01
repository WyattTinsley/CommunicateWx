"""Two more models the short-range specialists listen to from 5 h 37 min after the run time on: Germany's ICON (DWD, its own 13 km mesh) and Canada's regional
RDPS (Environment Canada, 10 km, to 84 h). ICON comes from DWD's own server (hour 84 is there 3 h 5 min after the run time), the RDPS from Open-Meteo's open archive
(CC BY 4.0, 4 h). GitHub's machines need up to half an hour for ICON, so one start of its own (keep(), asked for when the first version is done) gets it once and leaves
our part of it in the map storage for every later version. The training runs of both came from that archive; ICON there is the same to rounding, but often hours later (Jan 1 2027). PROJECT_NOTES.md,
"ICON and Canada's regional model". The same code for training and live; best effort: without them the forecast stands as it was."""
import io, os, subprocess, tempfile, threading, time, numpy as np, requests, eccodes
from concurrent.futures import ThreadPoolExecutor
import extra
NAME = {"ic": "ICON", "ca": "cmc_gem_rdps_10km"}; DWD = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"; LOCK = threading.Lock()
VARS = {"ic": dict(t2=("T_2M",), rh=("RELHUM_2M",), u=("U_10M",), v=("V_10M",), gu=("VMAX_10M",), pr=("TOT_PREC",), sn=("SNOW_GSP", "SNOW_CON")),
        "ca": dict(t2="temperature_2m", rh="relative_humidity_2m", ws="wind_speed_10m", gu="wind_gusts_10m", pr="precipitation", sn="snowfall_water_equivalent")}
MESH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "hr-icon-mesh.npz")      # ICON's points from 23 to 51 N, 128 to 63 W: their number in the file, latitude, longitude
POLE = -31.758286, 87.596985; ENDS = (-3.771976, -124.61325), (50.039913, 32.107147); SIZE = 1045, 1140      # the RDPS's turned grid: its pole, first and last point, rows and columns (from the archive's own description)
def turned(la, lo):
    r = np.radians; f, l, p = r(la), r(lo - POLE[1]), r(POLE[0]); return np.degrees(np.arcsin(np.sin(p) * np.sin(f) - np.cos(p) * np.cos(f) * np.cos(l))), np.degrees(np.arctan2(np.cos(f) * np.sin(l), np.sin(p) * np.cos(f) * np.cos(l) + np.cos(p) * np.sin(f)))
base = lambda run: f"{extra.OM}/{NAME['ca']}/{run:%Y/%m/%d/%H}00Z/"
def hours(run):
    """The hours of the RDPS's run that are in the archive, [] when it isn't there. The list is written last."""
    try: return [int(h) for h in (np.array([np.datetime64(x[:16]) for x in requests.get(base(run) + "meta.json", timeout=30).json()["valid_times"]]) - np.datetime64(f"{run:%Y-%m-%dT%H}")) / np.timedelta64(1, "h")]
    except Exception: return []
def store():
    """Where ICON waits for the forecasts. Practice runs use the same one."""
    from run import Store
    s = Store(""); s.p = "aimodel-hr/icon/"; return s
def kept(run):
    try: return "R2_ENDPOINT" in os.environ and f"{run:%Y%m%d%H}.npz" in store().keys()
    except Exception as e: print("ICON's storage:", type(e).__name__, str(e)[:120], flush=True); return False
def keep(run, patience=5400):
    """Gets ICON's run as its hours come out, and leaves our part of it in the storage."""
    if kept(run): print("ICON is here already", flush=True); return
    b = time.time(); I = np.load(MESH)["id"]; H = range(0, 85, 3); K = [(v, h) for h in H for V in VARS["ic"].values() for v in V if h or v == "T_2M"]
    def part(v, h):
        x = icon(run, v, h, b + patience)[I]; done.append(h)
        if len(done) % 25 == 0: print(f"  {len(done)} of {len(K)}, {time.time() - b:.0f} s", flush=True)
        return x
    done = []
    try:
        with ThreadPoolExecutor(16) as T: F = dict(zip(K, T.map(lambda a: part(*a), K)))
    except IOError as e: print("ICON didn't come:", e, flush=True); return
    print(f"ICON {run:%Y%m%d%H}: {len(K)} fields, {time.time() - b:.0f} s", flush=True)
    o = io.BytesIO(); np.savez_compressed(o, **{v: np.stack([F.get((v, h), np.zeros(len(I), "f4")) for h in H], -1) for v in {k[0] for k in K}}); s = store(); s.put(f"{run:%Y%m%d%H}.npz", o.getvalue(), "application/octet-stream")
    s.drop(sorted(s.keys())[:-3]); print(f"kept, {len(o.getvalue()) / 1e6:.0f} MB, {time.time() - b:.0f} s", flush=True)
def ask(run):
    """Starts keep() on a machine of its own."""
    try:
        import team
        if not kept(run): team.api("actions/workflows/aimodel-hr.yml/dispatches", ref=os.environ.get("GITHUB_REF_NAME", "main"), inputs=dict(set="icon", run=f"{run:%Y%m%d%H}", part="icon")); print("asked for ICON", flush=True)
    except Exception as e: print("ICON not asked for:", type(e).__name__, str(e)[:120], flush=True)
def out(run, models=("ic", "ca"), last=84):
    """Are they there?"""
    return ("ca" not in models or {*range(0, last + 1, 3)} <= set(hours(run))) and kept(run)
def icon(run, v, h, end=0):
    """One ICON field for the whole world, as its own points, straight from the German weather service. end: how long to wait for it to come out."""
    t, got, all_ = 0, b"", -1; u = f"{DWD}{v}/r/{run:%Y-%m-%dT%H}%3A00/s/PT{h:03d}H00M.grib2"
    while len(got) != all_ and (t < 6 or time.time() < end):           # a connection that crawls is dropped after 12 seconds, and the next one goes on where it stopped
        b = time.time(); n = len(got)
        try:
            with requests.get(u, headers={"Range": f"bytes={n}-"}, timeout=15, stream=True) as x:
                if x.status_code == 206:
                    all_ = int(x.headers["Content-Range"].split("/")[1])
                    for c in x.iter_content(65536):
                        got += c
                        if time.time() - b > 12: break
        except requests.RequestException: pass
        if len(got) == n: t += 1; time.sleep(min(2 * t, 30))
    if len(got) != all_: raise IOError(f"no ICON {v} hour {h}")
    with LOCK:
        m = eccodes.codes_new_from_message(got)
        try: return eccodes.codes_get_values(m).astype("f4")
        finally: eccodes.codes_release(m)
def three(a, h):
    """Every third hour to 84 of hourly fields (places, hours): a file without hour 0 is one short."""
    n = a.shape[-1]; h = h[-n:] if n < len(h) else h; o = np.full((*a.shape[:-1], 29), np.nan, "f4")
    for i, x in enumerate(range(0, 85, 3)):
        if x in h: o[..., i] = a[..., h.index(x)]
    return o
class Abroad:
    """Their fields at our points. lat, lon: our points. The 4-hour version starts before the RDPS is there: ICON alone."""
    def __init__(s, run, lat, lon, folder, models=("ic", "ca")):
        from scipy.spatial import cKDTree
        s.run, s.dir, s.models = run, folder, models; M = np.load(MESH); s.id = M["id"]; la, lo = M["lat"], M["lon"]; r = np.radians; u = lambda a, o: np.c_[np.cos(r(a)) * np.cos(r(o)), np.cos(r(a)) * np.sin(r(o)), np.sin(r(a))]
        d, s.i = cKDTree(u(la, lo)).query(u(lat, lon), k=3, workers=-1); w = 1 / (d + 1e-5); s.w = (w / w.sum(1, keepdims=True)).astype("f4")
        (y0, x0), (y1, x1), (y, x) = turned(*ENDS[0]), turned(*ENDS[1]), turned(lat, lon); y = (y - y0) / (y1 - y0) * (SIZE[0] - 1); x = ((x0 - x) % 360) / (x0 - x1) * (SIZE[1] - 1); Y, X = y.astype(int), x.astype(int); s.r0, s.c0 = Y.min(), X.min(); s.shape = Y.max() + 2 - s.r0, X.max() + 2 - s.c0; s.y, s.x, s.fy, s.fx = Y - s.r0, X - s.c0, (y - Y).astype("f4"), (x - X).astype("f4")
    def canada(s, a):
        import omfiles
        k, h = a
        with tempfile.TemporaryDirectory(dir=s.dir) as t: subprocess.run(["curl", "-sfm", "90", "--speed-limit", "300000", "--speed-time", "10", "--retry", "3", "-o", t + "/f.om", base(s.run) + VARS["ca"][k] + ".om"], check=True); v = omfiles.OmFileReader(t + "/f.om")[slice(int(s.r0), int(s.r0 + s.shape[0])), slice(int(s.c0), int(s.c0 + s.shape[1])), :]
        return three(np.cumsum(np.nan_to_num(v), -1) if k in ("pr", "sn") else v, h)
    def save(s, m, k, v):
        if k in ("pr", "sn"): v[..., 0] = 0
        if not np.isfinite(v[..., 1:]).all(): raise IOError(f"gaps in {m} {k}")
        np.save(f"{s.dir}/{m}-{k}.npy", v)
    def fetch(s):
        """True when all of it came."""
        b = time.time()
        try:
            with ThreadPoolExecutor(2) as U:
                C = U.map(s.canada, [(k, hours(s.run)) for k in VARS["ca"] if "ca" in s.models]); Z = np.load(io.BytesIO(store().get(f"{s.run:%Y%m%d%H}.npz"))); I = {k: sum(Z[v] for v in V) - 273.15 * (k == "t2") for k, V in VARS["ic"].items()}
                print(f"  ICON {time.time() - b:.0f} s", flush=True)
                for k, v in zip(VARS["ca"], C): s.save("ca", k, v)
            t = I["t2"]; d = np.diff(I["sn"], axis=-1); d[(t[:, 1:] + t[:, :-1]) / 2 > 2.5] = 0; I["sn"][:, 1:] = np.cumsum(np.maximum(d, 0), -1)      # the archive we learned from drops snow that falls into air this warm
            for k, v in I.items(): s.save("ic", k, v)
            print(f"  ICON{' and Canada' * ('ca' in s.models)} read, {time.time() - b:.0f} s", flush=True); return True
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
        for m in s.models:
            g = lambda k: s.get(m, k, h); t = g("t2"); e = np.log(np.clip(g("rh"), 1, 100) / 100) + 17.625 * t / (243.04 + t); o[m] = dict(t2=t, d2=243.04 * e / (17.625 - e), ws=np.hypot(g("u"), g("v")) if m == "ic" else g("ws"), gu=g("gu"))
        return o
def rain(a, q, h):
    """The root of our 6 hours of rain (q) moved a little toward theirs. a: an Abroad. 204 runs since October 3 2026, dates left out: miss 1.5 to 2% smaller (squared, on the root: 1.6 to 2.2%) at every range. With ICON alone in the 4-hour version: 2, 3, 4 and 5% on days 1 to 4, half an inch on day 4 .252 / .291."""
    f = np.clip((h - 24) / 36, 0, 1); q = np.maximum(q, 0); d = lambda m: np.nan_to_num(np.sqrt(np.maximum(a.get(m, "p6", h), 0)) - q)
    if "ca" not in a.models: return q + (.193 + .142 * f) * d("ic")
    return q + (.095 - .012 * f) * d("ic") + (.078 + .023 * f) * d("ca")
def snow(a, v, hrs):
    """(our inches of snow in 24 hours (v) with their say in it, {hour: their snow in the 6 hours before}). The root moves 20% toward ICON's and 20% toward the RDPS's
    (10 inches to 1 of water), less from 3 inches of ours up and not at all from 6: they'd draw big storms too small. 199 runs October to December 2026, 167,319 measured
    days, before / now: miss 5.7% smaller (4.2 to 8.1), overlap 1 in+ .473 / .488, 3 in+ .370 / .395 (days 3 and 4 .297 / .347), 6 in+ .303 / .302, 12 in+ the same. The 4-hour version moves 30% toward ICON's: 7.9% smaller, 3 in+ .338 / .361 (days 3 and 4 .235 / .287)."""
    S = {m: {x: np.maximum(a.get(m, "s6", x), 0) / 2.54 for x in hrs} for m in a.models}; q = np.sqrt(np.maximum(v, 0)); w = (.2 if len(S) > 1 else .3) * np.clip((6 - v) / 3, 0, 1)
    return (q + w * sum(np.nan_to_num(np.sqrt(sum(S[m].values())) - q) for m in S)) ** 2, {x: np.nan_to_num(sum(S[m][x] for m in S)) for x in hrs}
def odds3(a, p, ours, e):
    """The chance of 3 inches in the 24 hours ending at e, with their snow in it. p: our chance, ours: our inches (the ones the odds learned from). Same runs as snow():
    skill .398 / .421 on days 1 and 2, .282 / .328 on days 3 and 4. 6 and 12 inches didn't gain."""
    S = [sum(np.maximum(a.get(m, "s6", x), 0) for x in range(e - 18, e + 1, 6)) / 2.54 for m in NAME]; S = [np.nan_to_num(v) for v in S]; c = np.clip(p, 1e-4, 1 - 1e-4); z = -4.483 + .266 * np.log(c / (1 - c)) + .293 * np.sqrt(S[0]) + .454 * np.sqrt(S[1]) + 1.629 * np.sqrt(np.maximum(ours, 0))
    return np.where(np.maximum(ours, np.maximum(*S)) < .05, p, 1 / (1 + np.exp(-z))).astype("f4")
