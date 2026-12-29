"""Past WeatherNext 3 runs (2026; data older than an hour is CC BY 4.0) averaged onto our AI model's grid, to test whether it helps.
Reads Google's free summary files. Writes probe-out/wn_{run}.npz. Never prints the key."""
import json, os, sys, time, numpy as np, zarr, gcsfs
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
FS = gcsfs.GCSFileSystem(token=json.loads(os.environ["WEATHERNEXT_KEY"]), access="read_only", asynchronous=True)
S = zarr.open_group(zarr.storage.FsspecStore(FS, path="weathernext_3_0_0_statistics/zarr/predictions.zarr", read_only=True), mode="r", use_consolidated=False)
LAT = np.arange(52, 21.9, -.25); LON = np.arange(-128, -64.9, .25); LE = (6, 12, 18, 24, 36, 48, 60, 78, 84, 96, 114, 120, 144, 180, 240)
G = {g: S[g] for g in ("res_0p1", "res_0p05")}; T = {g: np.asarray(z["init_time"][:]) for g, z in G.items()}; at = dict(G["res_0p1"]["init_time"].attrs); L = {g: np.asarray(z["lead_time"][:]) for g, z in G.items()}
print("init", at, T["res_0p1"][:3], "lead", dict(G["res_0p1"]["lead_time"].attrs), L["res_0p1"][:3], L["res_0p1"].size, sorted(G["res_0p1"].array_keys())[:4], flush=True)
print({k: (G["res_0p1"][k].shape, dict(G["res_0p1"][k].attrs)) for k in ("total_precipitation_1hr_mean", "temperature_2m_mean")}, flush=True)
def axes(g):
    z = G[g]; la = np.asarray(z["lat"][:]); lo = (np.asarray(z["lon"][:]) + 180) % 360 - 180; i = np.flatnonzero((la > 21.8) & (la < 52.2)); j = np.flatnonzero((lo > -128.2) & (lo < -64.8)); a, b = np.meshgrid(np.round((52 - la[i]) * 4).astype(int), np.round((lo[j] + 128) * 4).astype(int), indexing="ij")
    ok = (a >= 0) & (a < 121) & (b >= 0) & (b < 253); return slice(i[0], i[-1] + 1), slice(j[0], j[-1] + 1), np.where(ok, a * 253 + b, -1).ravel()
X = {g: axes(g) for g in G}
def box(g, v): c = X[g][2]; ok = (c >= 0) & np.isfinite(v.ravel()); k = np.bincount(c[ok], minlength=121 * 253); return (np.bincount(c[ok], v.ravel()[ok], minlength=121 * 253) / np.maximum(k, 1)).reshape(121, 253).astype("f4")
unit = at.get("units", ""); base = datetime.fromisoformat(unit.split("since ")[1].replace("T", " ").split("+")[0].strip()[:19]) if "since" in unit else datetime(1970, 1, 1); step = {"h": 3600, "d": 86400, "s": 1, "m": 60, "n": 1e-9}[unit[0]] if unit else 1e-9
def index(g, d): k = np.flatnonzero(T[g] == round((d - base).total_seconds() / step)); return int(k[0])
def run(d):
    f = f"probe-out/wn_{d:%Y%m%d%H}.npz"; t = time.time(); O = {}
    try:
        def job(a):
            n, v, g, hi = a; i, j, _ = X[g]; A = np.asarray(G[g][v][index(g, d), :hi, i, j]); o = {}
            for h in LE:
                if h > hi: continue
                w = A[h - 1] if n[0] == "t" else A[h - 6:h].sum(0) * 1000      # lead_time starts at hour 1; precipitation in m per hour
                o[f"wn_{n}_{h}"] = box(g, w)
            return o
        with ThreadPoolExecutor(5) as P:
            for o in P.map(job, [("t2", "temperature_2m_mean", "res_0p1", 240), ("ts", "station_head_temperature_2m_mean", "res_0p05", 144), ("pr", "total_precipitation_1hr_mean", "res_0p1", 240), ("px", "experimental_tp_1hr_mean", "res_0p1", 144), ("pi", "imerg_tp_1hr_mean", "res_0p1", 144)]): O.update(o)
        np.savez_compressed(f, **O); print(d, len(O), round(time.time() - t), "s", {k: round(float(np.nanmean(O[k])), 3) for k in ("wn_t2_24", "wn_ts_24", "wn_pr_24", "wn_px_24", "wn_pi_24")}, flush=True)
    except Exception as e: print("fail", d, type(e).__name__, str(e)[:200], flush=True)
os.makedirs("probe-out", exist_ok=True)
A = [datetime(2025, 3, 2) + timedelta(days=5 * i) for i in range(133)]; D = sorted([d for d in A if d >= datetime(2026, 1, 1)] + [d + timedelta(days=2, hours=12) for d in A if d >= datetime(2026, 1, 1)]); D = [d for d in D if d < datetime(2026, 12, 14)]
t0 = time.time()
with ThreadPoolExecutor(3) as P: list(P.map(run, D[::-1]))
print("all", round(time.time() - t0), "s", flush=True)
