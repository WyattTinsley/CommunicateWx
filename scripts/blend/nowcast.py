"""Live radar in the first hours of our short-range model: the last hour of rain NOAA's radars measured, moved along with the wind 10,000 ft up.

Trees (data/nowcast.txt.gz) weigh it against the HRRR's own rain. Learned from 109 runs across 2026 on a 0.1 degree grid, NOAA's radar and gauge
totals (MRMS, public domain) as the truth. 26 other runs, whole map, overlap of 0.01 in or more in an hour at hours 2 to 6: HRRR 0.231 / 0.218 / 0.226 / 0.22 / 0.217,
the same rain with the radar mixed in 0.38 / 0.3 / 0.27 / 0.246 / 0.231. After hour 6 it adds next to nothing, so it stops there."""
import functools, gzip, os, warnings, numpy as np, eccodes
from datetime import timedelta
from scipy.ndimage import uniform_filter, map_coordinates
import feeds, extra
MRMS = "https://noaa-mrms-pds.s3.amazonaws.com/CONUS"; SEEN = 104      # minutes after the HRRR's start that the radar is from, as in training
SAY = {2: 1, 3: .9, 4: .75, 5: .5, 6: .3}                              # how much it says at each hour of the HRRR
N, M = 350, 700; KX = np.cos(np.deg2rad(55 - (np.arange(N) + .5) * .1))[:, None] * 11.13; I, J = np.mgrid[0:N, 0:M]
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "nowcast.txt.gz")
@functools.lru_cache(None)
def trees():
    import lightgbm as lgb
    with gzip.open(_f, "rt") as f: return lgb.Booster(model_str=f.read())
def sm(a, n): return uniform_filter(np.nan_to_num(a), n, mode="nearest")
def seen(t):
    """An hour of rain (mm) the radars saw, ending at t, on the 0.1 degree grid."""
    n = "RadarOnly_QPE_01H_00.00"; b = feeds.get(f"{MRMS}/{n}/{t:%Y%m%d}/MRMS_{n}_{t:%Y%m%d-%H%M%S}.grib2.gz", None, 3, 40)
    if b is None: raise IOError(f"no radar at {t}")
    v = feeds.values(gzip.decompress(b))[0].astype("f4"); v[v < 0] = np.nan
    with warnings.catch_warnings(): warnings.simplefilter("ignore"); return np.nanmean(v.reshape(N, 10, M, 10), (1, 3))
def cells(la, lo): i = np.floor((55 - la) * 10).astype(int); j = np.floor((lo + 130) * 10).astype(int); ok = (i >= 0) & (i < N) & (j >= 0) & (j < M); return ok, (i * M + j)[ok]
def coarse(v, c):
    ok, k = c
    with np.errstate(all="ignore"): return (np.bincount(k, v[ok], minlength=N * M) / np.bincount(k, minlength=N * M)).reshape(N, M).astype("f4")
def hrrr(d):
    """{h1..h6: an hour of rain, U, V: wind at 700 mb} of the HRRR started at d."""
    o = {}; c = None
    for h in range(1, 7):
        u = extra.url("hrrr", d, h); L = extra.index(u); want = [(f"h{h}", "APCP", "surface", f"{h - 1}-{h} hour acc fcst")] + ([(k, k + "GRD", "700 mb") for k in "UV"] if h == 3 else [])
        for k, *a in want:
            m = eccodes.codes_new_from_message(extra.piece(u, L, *a)); v = eccodes.codes_get_values(m)
            if c is None: c = cells(eccodes.codes_get_array(m, "latitudes"), (eccodes.codes_get_array(m, "longitudes") + 180) % 360 - 180)
            eccodes.codes_release(m); o[k] = coarse(v, c)
    return o
def features(z, h):
    """What the trees look at for hour h, and the radar's rain moved there. z: hrrr() with r0 (radar an hour before r2) and r2. The same in training."""
    u, v = sm(z["U"], 15), sm(z["V"], 15); adv = lambda a, dt: map_coordinates(np.nan_to_num(a), [I + v * 3.6 * dt / 11.13, J - u * 3.6 * dt / KX], order=1, mode="constant")
    p = z[f"h{h}"]; dt = h - .5 - 1.23; a = adv(z["r2"], dt); had = z["h2"] * .73 + z["h1"] * .27
    return np.stack([np.nan_to_num(p), sm(p, 5), sm(p, 15), sm(p, 41), adv(z["h1"], h - 1.), np.full(p.shape, h), I, J, a, sm(a, 5), sm(a, 15), sm(a, 41), sm(adv(z["r0"], dt + 1), 9), adv(sm(np.nan_to_num(z["r2"]) - np.nan_to_num(had), 9), dt)], -1).astype("f4"), a
class Radar:
    """Radar(start of the HRRR run used). mix(h, p) -> hour h of our rain with the radar in it. If anything is missing, p comes back as it was."""
    def __init__(s, start, lat, lon, threads=2):
        s.ok = False
        try:
            t = start + timedelta(minutes=SEEN); z = hrrr(start); z["r0"], z["r2"] = seen(t - timedelta(hours=1)), seen(t); s.there = np.isfinite(z["r2"]); s.map = {}; s.at = [(55 - np.asarray(lat, "f8")) * 10 - .5, (np.asarray(lon, "f8") + 130) * 10 - .5]; s.cells = cells(np.asarray(lat), np.asarray(lon))
            T = np.load(_f.replace("nowcast.txt.gz", "nowcast-amounts.npz"))
            for h in SAY:
                X, a = features(z, h); q = np.maximum(trees().predict(X.reshape(-1, X.shape[-1]), num_threads=threads), 0).reshape(N, M) ** 2; q = np.where((X[..., 1] > .02) | (a > .02), q, 0)      # nothing out of nowhere: the trees learned where the HRRR or the radar has rain
                c = T["cut"][h - 2]; x = np.log1p(np.r_[0, c, c[-1] * 3]); o = np.expm1(np.interp(np.log1p(q), x, np.log1p(np.r_[0, T["mm"], T["mm"][-1] * 3]))).astype("f4")      # amounts as often as they really fall (data/nowcast-amounts.npz)
                s.map[h] = o, a
            s.ok = True; print("radar of", t.strftime("%H:%MZ"), "in the first hours", flush=True)
        except Exception as e: print("no radar in this run:", type(e).__name__, str(e)[:150], flush=True)
    def mix(s, h, p):
        """h: hours after the start of that HRRR run. p: mm in the hour at every point."""
        if not s.ok or h not in SAY: return p
        q, a = s.map[h]; up = lambda x: map_coordinates(x, s.at, order=1, mode="nearest"); w = SAY[h] * up(sm(np.where(s.there, 1., 0), 9)).clip(0, 1); w = np.where(w < .05, 0, w)
        c = np.nan_to_num(coarse(np.asarray(p, "f8"), s.cells)); want = (1 - .999) * c + .999 * q; k = up(np.clip(want / np.maximum(c, .05), 0, 4)); left = up(np.maximum(want - 4 * np.maximum(c, .05), 0) + np.where(c < .05, want, 0))      # keep our own fine detail where we have rain, add the radar's rain where we have none
        return ((1 - w) * p + w * np.maximum(p * k, left)).astype("f4")
