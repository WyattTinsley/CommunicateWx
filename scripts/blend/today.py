"""Today's high, tonight's low and tomorrow's high at every airport, made again through the day (today.yml, about once an hour).

Starts from the trained numbers of the newest 16-day run that has the day (highlow.py, R2 aimodel/daily/aim/) and moves them by what came in since: the newest HRRR
(what it still has for the rest of the day, and how far off it is right now at the airport) and the airport's own readings (the warmest and coldest since midnight).
Small trees (data/today-*.txt.gz) learned how far to go, from October to December 2026 at 1,147 airports; an airport without readings gets the HRRR's part.
Writes R2 aimodel/today.json, {"t": when, "a": {airport: [day, high, low, next high, next low]}}: days are midnight to midnight on the airport's winter clock, like the
climate reports. My Forecast, Home and the weather box use it (FC in site/app.js). Scores: PROJECT_NOTES.md, "Town highs and lows, trained"."""
import functools, gzip, io, json, os, sys, numpy as np
from datetime import datetime, timedelta
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import highlow
def column(q, tom, o, h, age, n, tz, la, b, b0):
    """What the trees see. q: 0 high, 1 low. o: readings [hour 5 to n after 00 UTC of the day, airport]; h: the HRRR by hour of its run, which started age hours before n; b: the number to move; b0: this morning's high and low."""
    f, g = ((np.nanmax, np.fmax), (np.nanmin, np.fmin))[q]; N = len(tz); hr = np.arange(5, n + 1)[:, None]; so = np.where(hr >= tz[None], o, np.nan); now = o[-1]; T = np.arange(n - age, n - age + len(h))[:, None]; end = 24 + tz; full = lambda v: np.full(N, v, float)
    c = now - h[age]; c3 = np.nanmean([o[-1 - j] - h[age - j] for j in range(3) if age >= j and len(o) > j], 0)
    if not tom:
        far = f(so, 0); r = f(np.where((T > n) & (T <= end[None]), h, np.nan), 0); r = np.where(T.max() >= end, r, np.nan)
        X = [far - b, r - b, c, c3, now - b, g(far, r + c3) - b, far - r, end - n, tz, la, full(n), np.isfinite(so).sum(0) / np.maximum(n - tz + 1, 1)]
    else:
        r = np.where(T.max() >= end + (15 if q else 21), f(np.where((T >= end[None]) & (T <= end[None] + 24), h, np.nan), 0), np.nan); X = [r - b, c, c3, now - b, np.nanmax(so, 0) - b0[0], np.nanmin(so, 0) - b0[1], full(n), tz, la, full(age)]
    return np.stack(X, -1).astype("f4")
@functools.lru_cache(None)
def trees(n):
    import lightgbm as lgb
    with gzip.open(f"{highlow.HERE}/today-{n}.txt.gz", "rt") as f: return lgb.Booster(model_str=f.read())
def hrrr(run, last, la, lo):
    """The HRRR's 2 m temperature in F, [hour 0 to last, airport]."""
    import eccodes, feeds; from extra import HRRR; from concurrent.futures import ThreadPoolExecutor; at = {}
    def one(h):
        u = f"{HRRR}/hrrr.{run:%Y%m%d}/conus/hrrr.t{run:%H}z.wrfsfcf{h:02d}.grib2"; L = [l.split(":") for l in (feeds.get(u + ".idx", tries=3) or b"").decode().strip().split("\n")]
        k = next((k for k, l in enumerate(L) if len(l) > 4 and l[3] == "TMP" and l[4] == "2 m above ground"), None); return None if k is None else feeds.get(u, (L[k][1], int(L[k + 1][1]) - 1), tries=3)
    def point(b):
        if not b: return np.full(len(la), np.nan)
        g = eccodes.codes_new_from_message(b)
        try:
            v = eccodes.codes_get_values(g)
            if not at: y = eccodes.codes_get_array(g, "latitudes"); x = (eccodes.codes_get_array(g, "longitudes") + 180) % 360 - 180; at["i"] = np.array([np.argmin((y - a) ** 2 + ((x - o) * np.cos(np.deg2rad(a))) ** 2) for a, o in zip(la, lo)])
            return highlow.F_(v[at["i"]])
        finally: eccodes.codes_release(g)
    with ThreadPoolExecutor(12) as X: B = list(X.map(one, range(last + 1)))
    return np.stack([point(b) for b in B])
def there(run, last):
    import feeds; from extra import HRRR
    return feeds.there([f"{HRRR}/hrrr.{run:%Y%m%d}/conus/hrrr.t{run:%H}z.wrfsfcf{last:02d}.grib2.idx"])
def aims(st):
    """{first day: [high or low, day, airport]} of the runs in storage, newest last, and their airports."""
    out = []
    for k in sorted(st.keys("daily/aim/"))[-5:]:
        with np.load(io.BytesIO(st.get(k))) as z: r = datetime.strptime(k[10:20], "%Y%m%d%H"); out.append((highlow.first(r).replace(hour=0), np.where(z["g"] < -3000, np.nan, z["g"] / 10.), z["ids"].tolist()))
    return out
def make(st, now, A):
    """{airport: [day, high, low, next high, next low]}"""
    import warnings; warnings.simplefilter("ignore", RuntimeWarning); ids = [a["id"] for a in A]; la, lo = (np.array([a[k] for a in A], float) for k in ("lat", "lon")); tz = highlow.zone(lo)
    R = aims(st); R = [(d, g, {i: k for k, i in enumerate(I)}) for d, g, I in R]
    if not R: raise IOError("no trained highs and lows in storage")
    W = {}                                                     # the two HRRR runs: the newest of any 3 hours for today, the newest that goes to hour 48 for tomorrow
    for name_, step, last in (("today", 3, 18), ("tomorrow", 6, 48)):
        r = now.replace(minute=0, second=0, microsecond=0); r -= timedelta(hours=r.hour % step)
        for _ in range(3):
            e = 48 if r.hour % 6 == 0 else 18
            if there(r, e): W[name_] = r, W["today"][1] if name_ == "tomorrow" and W.get("today", (0,))[0] == r else hrrr(r, e, la, lo); break
            r -= timedelta(hours=step)
    if len(W) < 2: raise IOError("no HRRR")
    A_, t0 = highlow.hours(st, now, dict(zip(ids, lo))); at = {i: k for k, i in enumerate(sorted(ids))}; O = A_[:2][:, [at[i] for i in ids]]; mid = O.mean(0); last = now.replace(minute=0, second=0, microsecond=0); out = {}
    # a report from 2:53 counts for 3 o'clock, as in the training: o starts at 4 UTC
    for day in sorted({(now - timedelta(hours=int(z))).replace(hour=0, minute=0, second=0, microsecond=0) for z in (5, 8)}):
        here = np.array([(now - timedelta(hours=int(z))).date() == day.date() for z in tz]); n = int((last - day).total_seconds() // 3600)
        if n < 6 or not here.any(): continue
        def base(q, d):                                        # the newest run that has the whole day
            b = np.full(len(ids), np.nan)
            for f, g, where in R:
                l = (d - f).days
                if 0 <= l < g.shape[1]: k = np.array([where.get(i, -1) for i in ids]); v = np.where(k >= 0, g[q, l, k], np.nan); b = np.where(np.isfinite(v), v, b)
            return b
        b0 = [base(q, day) for q in (0, 1)]; i0 = int((day + timedelta(hours=4) - t0).total_seconds() // 3600); o = [O[q][:, i0:i0 + n - 4].T for q in (0, 1)]; cols = []
        for tom in (0, 1):
            r, h = W["tomorrow" if tom else "today"]; age = int((last - r).total_seconds() // 3600)
            if not tom and (len(h) - 1 + int((r - day).total_seconds() // 3600)) < 24 + 8: r, h = W["tomorrow"]; age = int((last - r).total_seconds() // 3600)
            for q in (0, 1):
                b = base(q, day + timedelta(days=tom)); X = column(q, tom, o[q] if not tom else mid[:, i0:i0 + n - 4].T, h, age, n, tz, la, b, b0); m = np.clip(trees(f"{('today', 'tomorrow')[tom]}-{('hi', 'lo')[q]}").predict(X, num_threads=2), -15, 15); v = b + m
                if not tom: far = (np.nanmax, np.nanmin)[q](np.where(np.arange(5, n + 1)[:, None] > tz[None], o[q], np.nan), 0); v = (np.fmax, np.fmin)[q](v, far)      # what has been measured stays
                cols.append(v); print(day.date(), ("today", "tomorrow")[tom], ("high", "low")[q], "HRRR", r, "moved", np.nanmean(abs(m[here])).round(2), "F, on average", np.nanmean(m[here]).round(2), flush=True)
        for k in np.flatnonzero(here):
            x = [round(float(c[k]), 1) if np.isfinite(c[k]) else None for c in cols]
            if x[2] is not None and x[3] is not None: out[ids[k]] = [f"{day:%Y-%m-%d}", *x]
    return out
if __name__ == "__main__":
    import run, models, towns; prefix = sys.argv[1] if len(sys.argv) > 1 else ""; st = run.Store(""); towns.airports(models); now = run.now(); D = make(st, now, models.AIRPORTS)
    if len(D) < 2500: raise SystemExit(f"only {len(D)} airports: left as it was")
    run.Store(prefix).put("today.json", json.dumps({"t": f"{now:%Y-%m-%dT%H:%MZ}", "a": D}, separators=(",", ":")), cache="public, max-age=300"); print("online:", len(D), "airports")
