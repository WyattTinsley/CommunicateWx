"""What our 16-day model learned at 5,000 weather stations around the world: the temperature miss of the models' mix, for hemi.py.

Trained on past GFS, Euro, Euro AI and NOAA AI GFS runs (Mar 2025 to Dec 2026) against hourly station records (NOAA's GHCNh). A tree
model says how far the average of the models at hand is usually off, from how they differ, the hour, the sun, the coast and the mountains.
Files: data/world-{live,first,full}.txt.gz (one for each version of a run) and data/world-grid.npz (share of land)."""
import gzip, os, numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data") + "/"
NAMES = ("gfs", "ifs", "aifs", "aigfs"); HAVE = {}
def sun(v, la, lo):
    """How high the sun is at that moment, the hour by the sun, and the season."""
    d = 2 * np.pi * (v.timetuple().tm_yday - 81) / 365.25; dec = np.deg2rad(23.44) * np.sin(d); ha = np.deg2rad((v.hour + lo / 15 - 12) * 15); a = np.deg2rad(la)
    return np.sin(a) * np.sin(dec) + np.cos(a) * np.cos(dec) * np.cos(ha), ha, dec * np.sign(la)
def feats(t2, t85, msl, h, v, la, lo, oro, up, land, coast):
    """The table the trees read. t2, t85 (C) and msl (mb): [model in NAMES' order, place], missing ones NaN. up = how far a place is above the models' ground."""
    tm = np.nanmean(t2, 0); t8 = np.nanmean(t85, 0); cz, ha, dec = sun(v, la, lo); one = np.ones(len(tm), "f4")
    return np.stack([*(t2 - tm), np.nanstd(t2, 0), tm, t8, tm - t8, np.nanmean(msl, 0), one * min(h, 240), cz, np.sin(ha), np.cos(ha), dec, la, abs(la), lo, oro, up, land, coast, t85[0] - t8], 1).astype("f4")
def miss(R, h, v, la, lo, oro):
    """Degrees to add to the average of the models in R ({name: fields}) at hour h, on the half-degree map. None = nothing learned for these models."""
    s = {("aigfs", "gfs"): "live", ("aifs", "gfs"): "first", ("aifs", "gfs", "ifs"): "full"}.get(tuple(sorted(R)))
    if not s or not os.path.exists(f"{D}world-{s}.txt.gz"): return None
    if s not in HAVE:
        import lightgbm as lgb; HAVE[s] = lgb.Booster(model_str=gzip.open(f"{D}world-{s}.txt.gz", "rt").read())
        with np.load(D + "world-grid.npz") as z: HAVE["grid"] = [z[k].astype("f4").ravel() / 100 for k in ("land", "coast")]
    a = lambda k, m, c: (R[m][k].ravel().astype("f8") - c) if m in R else np.full(oro.size, np.nan); g = lambda k, c: np.stack([a(k, m, c) for m in NAMES])
    y, x = np.meshgrid(la, lo, indexing="ij"); X = feats(g("t2", 273.15), g("t85", 273.15), g("msl", 0) / 100, h, v, y.ravel(), x.ravel(), oro.ravel(), np.zeros(oro.size), *HAVE["grid"])
    a = np.clip(HAVE[s].predict(X, num_threads=1), -4, 4) * np.clip(HAVE["grid"][0] * 2, 0, 1)      # land only: island stations say little about open water
    a = a.reshape(oro.shape); ice = (y > 59) & (x > -74) & (x < -10) & (y < 84)      # no stations on Greenland's ice
    return np.where(ice, a * (1 - np.clip((oro - 600) / 800, 0, 1)), a).astype("f4")
