"""Makes strat-clim.npz, the normals of scripts/strat.py (2000 to 2019). Input: what was read from NOAA's GEFS reanalysis, the 00Z starts of its
reforecasts on Amazon (noaa-gefs-retrospective), by the scripts in project files, stratosphere/. Each number is a year's average and its first 3 waves.
python scripts/strat_clim.py c2000.pkl low.pkl"""
import datetime as dt, pathlib, pickle, sys
import numpy as np
LEV = [1000, 925, 850, 700, 500, 250, 200, 100, 50, 10]
R, low = (pickle.load(open(p, "rb")) for p in sys.argv[1:3])
R = {d: o for d, o in sorted(R.items()) if isinstance(o, dict)}
def waves(days):
    t = 2 * np.pi * np.array([d.timetuple().tm_yday - 1 for d in days]) / 365.25
    return np.stack([np.ones_like(t)] + [f(i * t) for i in (1, 2, 3) for f in (np.cos, np.sin)], 1)
def fit(days, y):
    y = np.asarray(y, "f8"); return np.linalg.lstsq(waves(days), y.reshape(len(y), -1), rcond=None)[0].reshape(7, *y.shape[1:]).astype("f4")
out = {}; F = [d for d in R if "z10" in R[d]]; print(len(R), "days,", len(F), "with maps")
for k in ("t10", "z10", "z50", "z500"): out[k] = fit(F, np.stack([R[d][k] for d in F]))
C = np.array([[{**R[d]["cap"], **low[d]}[f"z{l}"] for l in LEV] for d in F]); out["capm"] = fit(F, C)
A = C - np.tensordot(waves(F), out["capm"], 1); out["caps"] = fit(F, A ** 2)
year = [dt.date(2001, 1, 1) + dt.timedelta(i) for i in range(365)]
s = np.sqrt(np.maximum(np.tensordot(waves(year), out["caps"], 1), 1)); out["caps"] = fit(year, s)
def spread(days, v, half):
    n = np.array([d.timetuple().tm_yday for d in days]); v = np.array(v); Q = []
    for d in year:
        x = v[np.abs((n - d.timetuple().tm_yday + 182) % 365 - 182) <= half]; Q.append([x.min(), np.percentile(x, 10), x.mean(), np.percentile(x, 90), x.max()])
    return fit(year, Q)
out["uq"] = spread(list(R), [R[d]["u"] for d in R], 7); out["tq"] = spread(F, [R[d]["cap"]["t10"] - 273.15 for d in F], 12)
np.savez_compressed(pathlib.Path(__file__).with_name("strat-clim.npz"), **out)
for k in ("uq", "tq", "capm", "caps"): print(k, np.round(np.tensordot(waves([dt.date(2001, 1, 15)]), out[k], 1)[0], 1))
for y in range(2000, 2020): print(y, [str(d) for d in R if d.year == y and d.month in (11, 12, 1, 2, 3) and R[d]["u"] < 0][:1], end=" ")
