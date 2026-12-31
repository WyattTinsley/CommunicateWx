"""The second training step of the full version: what our first trees say, next to two ensembles, gives the final temperature and rain.

REFS (NOAA, 14 forecasts at 3 km, to hour 60, public domain; x-refs-{h}.npz from extra.py) and the Euro AI ensemble (50 forecasts, CC BY 4.0).
Trees: data/mix-{t2,pr}-near (with REFS) and -far (without), learned from past runs Jul to Dec 2026 on forecasts the first trees had not seen.
It took the place of Google's WeatherNext on Dec 31, 2026 (Wyatt's ask). Scores: PROJECT_NOTES.md."""
import functools, gzip, json, os, numpy as np, lightgbm as lgb, rainnet
from feeds import LAT, LON, FAM
from model import D, EDGE, IN, ORO, bias, ease, pmm, sm
LA, LO = np.meshgrid(LAT[IN[0]], LON[IN[1]], indexing="ij")
LAST = 240                                                      # learned to here; its say fades out by 336
@functools.lru_cache(None)
def trees(n):
    with gzip.open(f"{D}mix-{n}.txt.gz", "rt") as f: return lgb.Booster(model_str=f.read())
def spread(o, ok, v):
    """The Euro AI ensemble's average, how far its members are apart, and how many have half an inch or more. o: run.py's members."""
    w = (FAM == 2) & ok
    if w.sum() < 25: return None
    t, p = o["t2"][w], o["pr"][w]; return {"t2": t.mean(0) - bias("aifs", v.hour), "sd": t.std(0), "pr": p.mean(0), "w5": (p >= 12.7).mean(0)}
def row(t, p, h, v, *more): return [t, p, sm(p, 5), sm(p, 15), np.full(t.shape, h), np.full(t.shape, v.hour), LA, LO, ORO[IN], *more]
def say(z, F):
    X = np.stack(F, -1).reshape(-1, len(F)).astype("f4"); s = F[0].shape
    return trees("t2-" + z).predict(X, num_threads=1).reshape(s), np.maximum(trees("pr-" + z).predict(X, num_threads=1).reshape(s), 0) ** 2
def apply(B, h, v, e, r=None, S=None, ex=None):
    """B: our fields so far. e: spread(), r: REFS or None. Returns B with the final temperature and rain; "net": how much of the rain is the network's (rainnet.py, to hour 60), if any. S, ex: what the network needs."""
    if e is None: return B
    t, p = B["t2"][IN], B["pr"][IN]; e = {k: a[IN] for k, a in e.items()}; E = [e["t2"] - t, e["sd"], e["pr"], sm(e["pr"], 9), e["w5"]]; d, q = say("far", row(t, p, h, v, *E))
    if h <= 60 and r and all(k in r for k in ("t2", "pr", "sd", "lp", "ps")):
        r = {k: r[k][IN] for k in ("t2", "pr", "sd", "lp", "ps")}; ok = np.isfinite(sum(r.values())); g = ease(ok); a, b = say("near", row(t, p, h, v, r["t2"] - t, r["sd"], r["pr"], sm(np.nan_to_num(r["pr"]), 9), r["lp"], r["ps"], *E)); d, q = g * a + (1 - g) * d, g * b + (1 - g) * q
    f = float(np.clip((336 - h) / (336 - LAST), 0, 1)); B = dict(B); T, P = B["t2"].copy(), B["pr"].copy(); k = EDGE[IN] * f
    T[IN] += k * d; P[IN] = (1 - k) * p + k * q; B["t2"], B["pr"] = T, lift(pmm(P, [B["pr"]]), h)
    if S and r and (n := rainnet.rain(h, S, ex, q, e)) is not None:
        g = EDGE[IN] * ease(np.isfinite(n)); N = np.zeros(P.shape, "f4"); N[IN] = g; P = B["pr"].copy(); P[IN] = (1 - g) * P[IN] + g * np.nan_to_num(n); B["pr"], B["net"] = P, N
    return B
def lift(p, h):
    """Heavy rain drawn as wide as it really is: on 100 past runs our map had only 58 to 74% of the area with half an inch. Amounts over 0.1 in rise, by a quarter from half an inch on.
    To hour 48; later the ensembles' own amounts do this (run.py)."""
    if h > 48: return p
    f = 12.7 / float(np.interp(h, (6, 12, 24), (10, 10.75, 10.5))); return (p * (1 + (f - 1) * np.interp(np.log(np.maximum(p, .01)), np.log([2.54, 12.7 / f]), [0, 1]) * np.where(EDGE > 0, EDGE, 0))).astype("f4")

J = None                                                        # set by run.py
def member(d, h, i):
    """One Euro AI ensemble member's 10 m wind and dew point."""
    import feeds, more
    u = feeds.ec_url(d, h, "aifs-ens", "pf"); ix = feeds.get(u + ".index"); W = {}
    for l in ix.decode().strip().split("\n") if ix else []:
        q = json.loads(l); k = {"10u": "u", "10v": "v", "2d": "d"}.get(q["param"]) if q["levtype"] == "sfc" and int(q.get("number", 0) or 0) == i else None
        if k: W[k] = (u + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1), 1)
    return more.fetch(W, feeds.crop)
def path(h): return f"{J.dir}/d/x-aiwind-{h}.npz"
def read(h):
    """Average and spread of ten Euro AI ensemble members' wind speed and dew point (C). Never raises."""
    if h > LAST + 90 or os.path.exists(path(h)): return
    try:
        A = [m for i in range(2, 51, 5) if len(m := member(J.run, h, i)) == 3]
        if len(A) < 8: print("second", h, len(A), "members", flush=True); return
        w = np.stack([np.hypot(m["u"], m["v"])[IN] for m in A]); d = np.stack([m["d"][IN] for m in A]) - 273.15
        np.savez(path(h) + ".part.npz", ws=w.mean(0), wsd=w.std(0), d2=d.mean(0), d2d=d.std(0)); os.replace(path(h) + ".part.npz", path(h))
    except Exception as e: print("second", h, type(e).__name__, str(e)[:100], flush=True)
def winds(h):
    """{'a': Euro AI ensemble, 'r': REFS} at one hour, each [wind, spread, dew point, spread], whichever are there."""
    import extra; o = {}
    if J and os.path.exists(path(h)):
        with np.load(path(h)) as z: o["a"] = [z[k] for k in ("ws", "wsd", "d2", "d2d")]
    r = extra.saved(h).get("refs") or {}
    if h <= 60 and all(k in r for k in ("wsm", "wss", "d2m", "d2s")): o["r"] = [r["wsm"][IN], r["wss"][IN], r["d2m"][IN] - (273.15 if np.nanmean(r["d2m"]) > 150 else 0), r["d2s"][IN]]
    return o
def wind(k, h, F, base, p, w0, d0, E):
    """What to add to our own wind speed (ws), gust (gu) or dew point (d2), p. base: the plain average it came from. w0, d0: what the ensembles' wind and dew point are held against."""
    out = np.zeros(ORO[IN].shape); s = out.shape; f = float(np.clip((336 - h) / (336 - LAST), 0, 1)); less = lambda e: [e[0] - w0, e[1], e[2] - d0, e[3]]
    H = [np.broadcast_to(np.asarray(F[q], "f4").reshape(s) if np.size(F[q]) > 1 else F[q], s) for q in ("lat", "lon", "oro", "hi", "hw", "lead", "hour", "g_gust")] + [p, base - p]; none = [np.full(s, np.nan)] * 4
    def ask(z, C): X = np.stack(H + C, -1).reshape(-1, len(H) + len(C)).astype("f4"); return trees(f"{k}-{z}").predict(X, num_threads=1).reshape(s)
    try:
        a = less(E["a"]) if "a" in E else none
        if "a" in E: out = ask("far", a)
        if "r" in E: r = less(E["r"]); ok = np.isfinite(sum(r)); g = ease(ok); out = g * np.where(ok, ask("near", [np.nan_to_num(x) for x in r] + a), 0) + (1 - g) * out
    except FileNotFoundError: return 0
    return out * f
