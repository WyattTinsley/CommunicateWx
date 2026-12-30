"""Our own misses of the last 20 days, taken out of the next run's temperatures.

Every run leaves its temperature at hours 6 to 48 as it was before this correction (R2 aimodel/recent/{run}.npz). Once NOAA has measured
those hours, the average miss of every measured time goes into aimodel/recent/misses.npz. A new run gets, for each place and time of day, 0.7 of
the average miss there, less when only a few days are known. The forecast itself still uses only its own run's data.
Tested on 135 runs, July to December 2026, never trained on: miss 1.15 to 1.08 F in hours 6 to 24, 1.32 to 1.26 to hour 48, 1.75 to 1.70 on days 3 to 5."""
import io, time, numpy as np
from datetime import datetime, timedelta
HOURS = range(6, 49, 6); DAYS = 20; T = "%Y%m%d%H"
_gap = {}
def load(b): z = np.load(io.BytesIO(b)) if b else None; return {k: z[k] for k in z.files} if b else {}
def pack(d): b = io.BytesIO(); np.savez_compressed(b, **d); return b.getvalue()
def prepare(st, run):
    """Reads what is known at the time of the run. Without it nothing is corrected."""
    _gap.clear()
    try:
        M = load(st.get("recent/misses.npz"))
        for q in (0, 6, 12, 18):
            L = [v for k, v in M.items() if int(k[8:]) == q and run - timedelta(days=DAYS) < datetime.strptime(k, T) <= run]
            if len(L) < 2: continue
            a = np.stack(L).astype("f4"); a[a == -32768] = np.nan; n = np.isfinite(a).sum(0); _gap[q] = np.clip(.7 * np.nansum(a, 0) / 100 / (n + 3), -6, 6) * (n > 1)
        print("own misses of the last days:", {q: f"{abs(g).mean() * 1.8:.2f} F" for q, g in _gap.items()}, flush=True)
    except Exception as e: _gap.clear(); print("own misses not used:", type(e).__name__, str(e)[:100], flush=True)
def gap(v, h):
    """What to add to our temperature (K) at time v, hour h of the run; fades out from day 5 to day 10."""
    g = _gap.get(v.hour); return 0 if g is None or h < 1 else g * float(np.clip((240 - h) / 120, 0, 1))
def keep(st, run, R, minutes=4):
    """Leaves this run's own numbers, and works out the misses that can be known by now. Never stops a run from going out."""
    try:
        import score
        end = time.time() + minutes * 60; now = datetime.utcnow(); st.put(f"recent/{run:{T}}.npz", pack({str(h): np.round((R[h]["t2"] - gap(run + timedelta(hours=h), h) - 273.15) * 100).astype("i2") for h in HOURS if h in R}), "application/octet-stream")
        M = load(st.get("recent/misses.npz")); K = [k for k in st.keys("recent/") if k[7:9] == "20"]; at = {k: datetime.strptime(k[7:17], T) for k in K}; F = {}; new = 0
        want = sorted({r + timedelta(hours=h) for r in at.values() for h in HOURS}, reverse=True)
        for v in want:                                          # a measured time is worked out once, when most of the runs that reach it are in
            if f"{v:{T}}" in M or now - v < timedelta(hours=9) or now - v > timedelta(days=DAYS) or time.time() > end: continue
            t = score.truth(v); A = []
            if t is None: continue
            for k, r in at.items():
                h = str(int((v - r).total_seconds() // 3600))
                if int(h) not in HOURS: continue
                F[k] = F.get(k) or load(st.get(k))
                if h in F[k]: A.append(t["t2"] - F[k][h] / 100)
            if A: a = np.mean(A, 0); M[f"{v:{T}}"] = np.where(np.isfinite(a), np.round(np.clip(np.nan_to_num(a), -30, 30) * 100), -32768).astype("i2"); new += 1
        M = {k: v for k, v in sorted(M.items()) if now - datetime.strptime(k, T) < timedelta(days=DAYS + 2)}
        if new: st.put("recent/misses.npz", pack(M), "application/octet-stream")
        st.drop([k for k in K if now - at[k] > timedelta(hours=72)]); print("own misses:", new, "new times,", len(M), "kept", flush=True)
    except Exception as e: print("own misses not kept:", type(e).__name__, str(e)[:150], flush=True)
