"""Each town's usual miss on its high and low, taken out of our 16-day run's airport numbers.

Every run leaves its highs and lows as they were before this correction (R2 aimodel/daily/{run}.json). The Weather Service's daily climate
reports (about 500 airports, by way of Iowa State University) say what happened. A new run gets, for each airport, the average miss of the
last 30 days taken out: the sum of the misses / (days + 5), so a few days count for little. The 114 scoreboard towns start from what six
months of past runs got wrong there (data/daily-start.json), which counts as 5 days. The forecast itself still uses only its own run's data.
Tested on 180 evenings, July to December 2026, only with reports that were in by then: day 1 high 2.36 to 1.87 F, low 2.39 to 2.02; day 2
2.58 to 2.06 and 2.47 to 2.13. As good in Nov and Dec as in Aug to Oct. A day is 06 to 06 UTC, the same as on the scoreboard."""
import json, os, numpy as np
from datetime import datetime, timedelta
DAYS, FEW, LEADS = 30, 5, 3; T, D = "%Y%m%d%H", "%Y-%m-%d"
_c = {}
def days(P, run, ids):
    """{airport: [[highs], [lows]]} for the first LEADS whole days of the run, and the first of those days."""
    a = (6 - run.hour) % 24; first = (run + timedelta(hours=a)).strftime(D); hi, lo = [], []
    for s in range(a, a + 24 * LEADS, 24):
        S = range(s + 6, s + 25, 6)
        if any(h not in P or "tmax" not in P[h] or "tmin" not in P[h] for h in S): break
        t = [P[h]["t2m"] for h in range(s, s + 25, 6) if h in P]; hi.append(np.maximum.reduce(t + [P[h]["tmax"] for h in S])); lo.append(np.minimum.reduce(t + [P[h]["tmin"] for h in S]))
    if not hi: return first, {}
    H = np.round(np.stack([hi, lo]), 1); return first, {i: H[:, :, n].tolist() for n, i in enumerate(ids) if np.isfinite(H[:, :, n]).all()}
def reports(day):
    import requests
    n = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    return {p["station"]: [n(p.get("high")), n(p.get("low"))] for p in (f["properties"] for f in requests.get("https://mesonet.agron.iastate.edu/geojson/cli.py", params={"dt": day}, timeout=40).json()["features"]) if p.get("station")}
def prepare(st, run, ids):
    """What to add to each airport's high and low, [high or low, lead day, airport] in F, from what was known at the time of the run."""
    _c.clear()
    try:
        M = json.loads(st.get("daily/misses.json") or b"{}"); s = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "daily-start.json")))
        tot, n = np.zeros((2, LEADS, len(ids))), np.zeros((2, LEADS, len(ids))); at = {i: k for k, i in enumerate(ids)}
        for d, m in M.items():
            if not run - timedelta(days=DAYS + 2) < datetime.strptime(d, D) <= run - timedelta(hours=30): continue
            for i, v in m.items():
                if i in at: v = np.array(v, float); ok = np.isfinite(v); tot[:, :, at[i]] += np.where(ok, np.clip(np.nan_to_num(v), -12, 12), 0); n[:, :, at[i]] += ok
        for i, v in s.items():
            if i in at: tot[:, :, at[i]] += FEW * np.array(v)
        _c["c"] = -tot / (n + FEW); print("town highs and lows:", len(M), "days known, average change", np.abs(_c["c"][:, 0]).mean(1).round(2), "F", flush=True)
    except Exception as e: _c.clear(); print("town highs and lows not used:", type(e).__name__, str(e)[:100], flush=True)
def shift(run, h, lon):
    """What to add to the temperature, the 6 hours' high and their low at hour h: the high's part counts in the afternoon, the low's at dawn;
    the third day's miss holds to day 5 and fades out by day 10."""
    if "c" not in _c: return 0, 0, 0
    k = max((h - (6 - run.hour) % 24 - 1) // 24, 0); C = _c["c"][:, min(k, LEADS - 1)] * float(np.clip((240 - h) / 120, 0, 1))
    w = lambda x: np.interp((run.hour + x + lon / 15) % 24, [0, 4, 5, 7, 11, 12.5, 18, 21, 24], [.35, .05, 0, 0, .8, 1, 1, .6, .35]); f = lambda q: q * C[0] + (1 - q) * C[1]
    W = np.stack([w(h - x) for x in range(7)]); return f(W[0]), f(W.max(0)), f(W.min(0))
def apply(P, run, lon):
    for h, p in P.items():
        a, b, c = shift(run, h, lon); p["t2m"] = p["t2m"] + a
        if "d2m" in p: p["d2m"] = np.minimum(p["d2m"], p["t2m"])
        if "tmax" in p: p["tmax"] = np.maximum(p["tmax"] + b, p["t2m"])
        if "tmin" in p: p["tmin"] = np.minimum(p["tmin"] + c, p["t2m"])
def keep(st, run, H, now=None):
    """Leaves this run's own numbers and works out the misses of the days that are over. Never stops a run from going out."""
    try:
        now = now or datetime.utcnow(); st.put(f"daily/{run:{T}}.json", json.dumps({"first": H[0], "f": H[1]}, separators=(",", ":")), "application/json")
        M = json.loads(st.get("daily/misses.json") or b"{}"); K = {k: datetime.strptime(k[6:16], T) for k in st.keys("daily/") if k[6:8] == "20"}; F = {}; new = 0
        for n in range(1, 5):                                   # late and corrected reports: each day is looked at again for 4 days
            d = (now - timedelta(days=n)).strftime(D); v = datetime.strptime(d, D)
            if now - v < timedelta(hours=38): continue          # over at 06 UTC, reported by the next morning
            got = {}
            for k, r in K.items():
                a = (6 - r.hour) % 24; l = (v - datetime.strptime((r + timedelta(hours=a)).strftime(D), D)).days
                if not 0 <= l < LEADS: continue
                F[k] = F.get(k) or json.loads(st.get(k))["f"]
                for i, x in F[k].items():
                    if len(x[0]) > l: got.setdefault(i, [[[] for _ in range(LEADS)] for _ in "hl"]); [got[i][q][l].append(x[q][l]) for q in (0, 1)]
            if not got: continue
            R = reports(d); m = {i: [[round(float(np.mean(x)) - R[i][q], 1) if x and R[i][q] is not None else None for x in got[i][q]] for q in (0, 1)] for i in got if i in R}
            if m: M[d] = {**M.get(d, {}), **m}; new += 1
        M = {d: m for d, m in sorted(M.items()) if now - datetime.strptime(d, D) < timedelta(days=DAYS + 3)}
        if new: st.put("daily/misses.json", json.dumps(M, separators=(",", ":")), "application/json")
        st.drop([k for k, r in K.items() if now - r > timedelta(days=8)]); print("town highs and lows:", new, "days checked,", len(M), "kept", flush=True)
    except Exception as e: print("town highs and lows not kept:", type(e).__name__, str(e)[:150], flush=True)
