"""Each airport's high and low in our 16-day run's airport numbers: highlow.py's trees for the first 7 days (3 when the ensembles aren't in), or, when those can't be made, the run's own less its usual miss.

The usual miss: Every run leaves its highs and lows as they were before this correction (R2 aimodel/daily/{run}.json). The Weather Service's daily climate
reports (about 500 airports, by way of Iowa State University) say what happened. A new run gets, for each airport, the average miss of the
last 30 days taken out: the sum of the misses / (days + 5), so a few days count for little. The 114 scoreboard towns start from what six
months of past runs got wrong there (data/daily-start.json), which counts as 5 days. The forecast itself still uses only its own run's data.
Tested on 180 evenings, July to December 2026, only with reports that were in by then: day 1 high 2.36 to 1.87 F, low 2.39 to 2.02; day 2
2.58 to 2.06 and 2.47 to 2.13. As good in Nov and Dec as in Aug to Oct. A day is 06 to 06 UTC, the same as on the scoreboard."""
import json, os, numpy as np
from datetime import datetime, timedelta
DAYS, FEW, LEADS, FAR = 30, 5, 3, 7; T, D = "%Y%m%d%H", "%Y-%m-%d"
_c = {}
def days(P, run, ids, n=LEADS):
    """{airport: [[highs], [lows]]} for the first n whole days of the run, and the first of those days."""
    a = (6 - run.hour) % 24; first = (run + timedelta(hours=a)).strftime(D); hi, lo = [], []
    for s in range(a, a + 24 * n, 24):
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
def trained(st, run, ids, airports, P):
    """Aims the first days at highlow.py's high and low: all 7 when the two ensembles are in, else 3 (the third halfway between them and the run less its usual miss).
    Later days stay as they were. P: the airport numbers by hour. Never stops a run from going out."""
    try:
        import highlow; la, lo, el = (np.array([np.nan if a[k] is None else a[k] for a in airports], float) for k in ("lat", "lon", "elev")); at = {i: n for n, i in enumerate(ids)}; raw = np.full((2, FAR, len(ids)), np.nan)
        for i, v in days(P, run, ids, FAR)[1].items(): raw[:, :len(v[0]), at[i]] = v
        old = _c.get("c", np.zeros((2, LEADS, len(ids)))); G, _c["usual"] = highlow.forecast(st, run, ids, la, lo, el * .3048, reports, datetime.utcnow(), FAR); far = np.isfinite(G[:, LEADS:]).any(-1).all() and np.isfinite(raw[:, LEADS:]).any(-1).all()
        if not far: G[:, 2] = (G[:, 2] + raw[:, 2] + old[:, 2]) / 2; G, raw = G[:, :LEADS], raw[:, :LEADS]
        G[1] = np.minimum(G[1], G[0]); d = G - raw; ok = np.isfinite(d).all((0, 1)); off = float(np.median(abs(d[..., ok]))) if ok.any() else 99
        if ok.mean() < .9 or off > 6: raise ValueError(f"look wrong: {ok.mean():.2f} of the airports, {off:.1f} F from the run")
        ok &= (abs(d) < 25).all((0, 1)); n = d.shape[1]; e = np.concatenate([old, np.repeat(old[:, 2:], n - LEADS, 1)], 1); _c["c"] = np.concatenate([np.where(ok, d, e), old[:, 2:]], 1); _c["aim"] = np.where(ok, G, np.nan); print("town highs and lows: trained,", ok.sum(), "airports,", n, "days,", abs(d[..., ok]).mean(2).round(1).tolist(), "F from the run's own", flush=True)
    except Exception as e: print("trained highs and lows not used:", type(e).__name__, str(e)[:150], flush=True)
def again(P, run, ids):
    """P was changed after trained(): how far its days are now from the highs and lows aimed at."""
    if "aim" not in _c: return
    n = _c["aim"].shape[1]; raw = np.full((2, n, len(ids)), np.nan); at = {i: k for k, i in enumerate(ids)}
    for i, v in days(P, run, ids, n)[1].items(): raw[:, :len(v[0]), at[i]] = v
    d = _c["aim"] - raw; c = _c["c"].copy(); c[:, :n] = np.where(np.isfinite(d) & (abs(d) < 25), d, c[:, :n]); _c["c"] = c
def usual(ids):
    """{airport: [high, low]}: highlow.usual(), for the airport files."""
    u = _c.get("usual"); return {} if u is None else {i: [round(float(x), 1) for x in u[:, k]] for k, i in enumerate(ids) if np.isfinite(u[:, k]).all()}
HOURLY = .35    # how much of it the temperature at the hour itself gets: a day's high is mostly above our 6-hourly numbers because it falls between them. PROJECT_NOTES.md, "Hours between the high and the low"
def shift(run, h, lon):
    """What to add to the temperature, the 6 hours' high and their low at hour h: the high's part counts in the afternoon, the low's at dawn;
    the third day's usual miss holds to day 5 and fades out by day 10. Days aimed at a trained number don't fade."""
    if "c" not in _c: return 0, 0, 0
    k = max((h - (6 - run.hour) % 24 - 1) // 24, 0); n = _c["aim"].shape[1] if "aim" in _c else 0; C = _c["c"][:, min(k, _c["c"].shape[1] - 1)] * (1. if k < n else float(np.clip((240 - h) / 120, 0, 1)))
    w = lambda x: np.interp((run.hour + x + lon / 15) % 24, [0, 4, 5, 7, 11, 12.5, 18, 21, 24], [.35, .05, 0, 0, .8, 1, 1, .6, .35]); f = lambda q: q * C[0] + (1 - q) * C[1]
    W = np.stack([w(h - x) for x in range(7)]); return HOURLY * f(W[0]), f(W.max(0)), f(W.min(0))
def apply(P, run, lon):
    for h, p in P.items():
        a, b, c = shift(run, h, lon); p["t2m"] = p["t2m"] + a
        if "d2m" in p: p["d2m"] = np.minimum(p["d2m"], p["t2m"])
        if "tmax" in p: p["tmax"] = np.maximum(p["tmax"] + b, p["t2m"])
        if "tmin" in p: p["tmin"] = np.minimum(p["tmin"] + c, p["t2m"])
    if "aim" not in _c: return
    L = _c["aim"].shape[1]; a = (6 - run.hour) % 24; top = lambda l, n: np.fmax(_c["aim"][0][l], _c["aim"][0][l + 1]) if n == 24 and l + 1 < L else np.fmax(_c["aim"][0][l], _c["aim"][0][l - 1]) if n == 0 and l else _c["aim"][0][l]
    low = lambda l, n: np.fmin(_c["aim"][1][l], _c["aim"][1][l + 1]) if n == 24 and l + 1 < L else np.fmin(_c["aim"][1][l], _c["aim"][1][l - 1]) if n == 0 and l else _c["aim"][1][l]
    for l in range(L):                                       # the day's warmest and coldest come out as the trees say: cut what goes past them, then move the peak there
        s = a + 24 * l; S = [h for h in range(s + 6, s + 25, 6) if h in P and "tmax" in P[h] and "tmin" in P[h]]
        if len(S) < 4: break
        for h in [s] * (s in P) + S:
            P[h]["t2m"] = np.fmax(np.fmin(P[h]["t2m"], top(l, h - s)), low(l, h - s))
            if "d2m" in P[h]: P[h]["d2m"] = np.minimum(P[h]["d2m"], P[h]["t2m"])
        for k, q, best, cut in (("tmax", 0, np.argmax, np.fmin), ("tmin", 1, np.argmin, np.fmax)):
            G = _c["aim"][q][l]; V = np.stack([P[h][k] for h in S]); n = best(V, 0); V = cut(V, G); V[n, np.arange(V.shape[1])] = np.where(np.isfinite(G), G, V[n, np.arange(V.shape[1])])
            for h, x in zip(S, V): P[h][k] = (np.maximum if k == "tmax" else np.minimum)(x, P[h]["t2m"])
LATER = .7      # days after the last trained one keep this much of its change
def near(P, run, G):
    """P, the short range's hourly airport numbers, with each day's (06 to 06 UTC) warmest and coldest hour moved to the trained high and low, G [high or low, day, airport] (highlow.early()).
    Hours in between get a straight line between the two changes, the first hours grow into it, and nothing goes past the day's high or low."""
    H = np.array(sorted(P)); T = np.stack([P[h]["t2m"] for h in H]).astype(float); n = T.shape[1]; a = (6 - run.hour) % 24; J = np.arange(n); X, V, old = [], [], np.zeros((2, n)); lim = []
    for l in range((H[-1] - a) // 24 + 1):
        s = a + 24 * l; w = np.flatnonzero((H >= s) & (H <= s + 24))
        if len(w) < 4: break
        whole = H[w[-1]] == s + 24; W = T[w]; g = G[:, l] if l < G.shape[1] and whole else np.full((2, n), np.nan); ok = np.isfinite(g).all(0) & np.isfinite(W).all(0); hi, lo = np.nanargmax(np.nan_to_num(W, nan=-99), 0), np.nanargmin(np.nan_to_num(W, nan=199), 0)
        d = np.stack([g[0] - W[hi, J], g[1] - W[lo, J]]); ok &= (abs(d) < 25).all(0); d = np.where(ok, d, LATER * old); old = np.where(ok, d, old); lim.append((w, np.where(ok, g, np.nan)))
        X += [H[w][hi], H[w][lo]]; V += [d[0], d[1]]
    if not X: return P
    X, V = np.array(X, float), np.array(V); o = np.argsort(X, 0, kind="stable"); X, V = np.take_along_axis(X, o, 0), np.take_along_axis(V, o, 0); D = np.stack([np.interp(H, np.r_[0, X[:, j]] if X[0, j] > 0 else X[:, j], np.r_[0, V[:, j]] if X[0, j] > 0 else V[:, j]) for j in range(n)], 1); N = T + D
    for w, g in lim: N[w] = np.fmax(np.fmin(N[w], np.fmax(g[0], g[1])), g[1])
    for w, g in lim:
        for x, best in ((g[0], np.argmax), (g[1], np.argmin)): k = w[1:-1][best(N[w[1:-1]], 0)]; N[k, J] = np.where(np.isfinite(x), x, N[k, J])
    for k, h in enumerate(H):
        P[h]["t2m"] = np.where(np.isfinite(N[k]), N[k], P[h]["t2m"])
        if "d2m" in P[h]: P[h]["d2m"] = np.minimum(P[h]["d2m"], P[h]["t2m"])
    return P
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
