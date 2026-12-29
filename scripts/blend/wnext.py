"""Google DeepMind's WeatherNext 3, for the full version only: the average of its 64 members, out about 7 h 45 min after the run time.

Read with our service account (GitHub secret WEATHERNEXT_KEY; never printed) from Google's free summary files. The big member files
cost money per download: never read those. Terms: https://storage.googleapis.com/weathernext-public/terms-of-use.pdf. Our maps may
only show it mixed with other models, need Google's credit line under them, and must not be offered in some countries (site/app.js, NO_AI)."""
import json, os, time, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from feeds import LAT, LON
STORE = "weathernext_3_0_0_statistics/zarr/predictions.zarr"; T0 = datetime(2024, 1, 1); LAST = 360
VARS = {"t2": ("res_0p05", "station_head_temperature_2m_mean"), "px": ("res_0p1", "experimental_tp_1hr_mean"), "pi": ("res_0p1", "imerg_tp_1hr_mean")}      # px and pi: its precipitation learned from rain gauges and radar, and from satellites
_s = {}
def on(): return bool(os.environ.get("WEATHERNEXT_KEY"))
def apart(f, *a):
    """In a process of its own: Google's reader leaves threads behind that would hang the ones started later."""
    from multiprocessing import Pool
    with Pool(1) as P: return P.apply(f, a)
def group(g):
    if g not in _s:
        import gcsfs, zarr
        fs = gcsfs.GCSFileSystem(token=json.loads(os.environ["WEATHERNEXT_KEY"]), access="read_only", asynchronous=True, skip_instance_cache=True)
        z = zarr.open_group(zarr.storage.FsspecStore(fs, path=STORE, read_only=True), mode="r", use_consolidated=False)[g]; la = np.asarray(z["lat"][:]); lo = (np.asarray(z["lon"][:]) + 180) % 360 - 180
        i = np.flatnonzero((la > LAT[-1] - .13) & (la < LAT[0] + .13)); j = np.flatnonzero((lo > LON[0] - .13) & (lo < LON[-1] + .13)); assert len(i) == i[-1] - i[0] + 1 and len(j) == j[-1] - j[0] + 1
        a, b = np.meshgrid(np.round((LAT[0] - la[i]) * 4).astype(int), np.round((lo[j] - LON[0]) * 4).astype(int), indexing="ij"); ok = (a >= 0) & (a < len(LAT)) & (b >= 0) & (b < len(LON))
        _s[g] = z, np.asarray(z["init_time"][:]), slice(i[0], i[-1] + 1), slice(j[0], j[-1] + 1), np.where(ok, a * len(LON) + b, -1).ravel()
    return _s[g]
def box(c, v):
    """A finer grid's average in each of our squares."""
    n = len(LAT) * len(LON); v = v.ravel(); ok = (c >= 0) & np.isfinite(v); return (np.bincount(c[ok], v[ok], minlength=n) / np.maximum(np.bincount(c[ok], minlength=n), 1)).reshape(len(LAT), len(LON)).astype("f4")
def where(run, k):
    z, T, i, j, c = group(VARS[k][0]); n = np.flatnonzero(T == round((run - T0).total_seconds() / 3600)); return (z[VARS[k][1]], int(n[0]), i, j, c) if len(n) else None
def out(run):
    """Is the whole run there? Its last hour has numbers in every field."""
    try:
        _s.clear(); A = [where(run, k) for k in VARS]; return all(a and np.isfinite(np.asarray(a[0][a[1], LAST - 1, a[2].start:a[2].start + 4, a[3].start:a[3].start + 4])).all() for a in A)
    except Exception as e: print("WeatherNext not readable:", type(e).__name__, flush=True); return False
def read(run, folder, hours):
    """Saves x-wn-{h}.npz (t2 in K, px and pi in mm in 6 hours) for our hours up to 360. True if it all worked. Never raises."""
    t = time.time(); O = {h: {} for h in hours if h <= LAST}
    try:
        def one(k):
            z, n, i, j, c = where(run, k)
            for s in range(0, LAST, 48):                       # lead_time starts at hour 1 and is stored 48 hours at a time
                A = np.asarray(z[n, s:min(s + 48, LAST), i, j])
                for h in O:
                    if not s < h <= s + 48: continue
                    a = A[h - s - 1] if k == "t2" else A[h - s - 6:h - s].sum(0) * 1000
                    if not np.isfinite(a).mean() > .99: raise IOError(f"{k} {h} has holes")
                    O[h][k] = box(c, a)
        [group(g) for g, _ in VARS.values()]
        with ThreadPoolExecutor(3) as X: list(X.map(one, VARS))
        for h, o in O.items(): np.savez(f"{folder}/x-wn-{h}.npz", **o)
        print("WeatherNext read", round(time.time() - t), "s", flush=True); return True
    except Exception as e: print("going on without WeatherNext:", type(e).__name__, str(e)[:120], flush=True); return False
