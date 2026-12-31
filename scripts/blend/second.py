"""The second training step of the full version: what our first trees say, next to two ensembles, gives the final temperature and rain.

REFS (NOAA, 14 forecasts at 3 km, to hour 60, public domain; x-refs-{h}.npz from extra.py) and the Euro AI ensemble (50 forecasts, CC BY 4.0).
Trees: data/mix-{t2,pr}-near (with REFS) and -far (without), learned from past runs Jul to Dec 2026 on forecasts the first trees had not seen.
It took the place of Google's WeatherNext on Dec 31, 2026 (Wyatt's ask). Scores: PROJECT_NOTES.md."""
import functools, gzip, numpy as np, lightgbm as lgb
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
def apply(B, h, v, e, r=None):
    """B: our fields so far. e: spread(), r: REFS or None. Returns B with the final temperature and rain."""
    if e is None: return B
    t, p = B["t2"][IN], B["pr"][IN]; e = {k: a[IN] for k, a in e.items()}; E = [e["t2"] - t, e["sd"], e["pr"], sm(e["pr"], 9), e["w5"]]; d, q = say("far", row(t, p, h, v, *E))
    if h <= 60 and r and all(k in r for k in ("t2", "pr", "sd", "lp", "ps")):
        r = {k: a[IN] for k, a in r.items()}; ok = np.isfinite(sum(r.values())); g = ease(ok); a, b = say("near", row(t, p, h, v, r["t2"] - t, r["sd"], r["pr"], sm(np.nan_to_num(r["pr"]), 9), r["lp"], r["ps"], *E)); d, q = g * a + (1 - g) * d, g * b + (1 - g) * q
    f = float(np.clip((336 - h) / (336 - LAST), 0, 1)); B = dict(B); T, P = B["t2"].copy(), B["pr"].copy(); k = EDGE[IN] * f
    T[IN] += k * d; P[IN] = (1 - k) * p + k * q; B["t2"], B["pr"] = T, pmm(P, [B["pr"]]); return B
