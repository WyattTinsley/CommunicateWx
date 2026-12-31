"""One storm track instead of an average, for the 16-day maps after day 5.

Our best estimate mixes in more and more of the ensembles with time. That is closest to what happens, but storms that sit in different
places in every forecast smear out into one wide, weak one. So the maps follow a single forecast, the Euro AI ensemble member that stays
closest to our best estimate through the whole run, with its wide pattern (over about 3.5 degrees) moved 80% of the way to our best estimate.
Past hour 360, where the Euro's members stop, it is the GFS that gets moved. To hour 114 the maps are the best estimate itself.
Town forecasts and town grades keep the best estimate (show(maps, None)). Test: PROJECT_NOTES.md, "One storm track"."""
import json, os, numpy as np
from scipy.ndimage import gaussian_filter
import feeds, more, ptype
from feeds import FAM, KEYS, unpack
START, FULL = 114, 192                                          # hours: the member takes over in between
J = None                                                        # set by run.py
def closest(H):
    """The number of the Euro AI ensemble member closest to our best estimate over the hours H. H: {hour: fields}."""
    D = 0; ok = FAM == 2
    for h, B in H.items():
        with np.load(f"{J.dir}/d/ens{h}.npz") as e: ok = ok & e["ok"]; d = sum(w * ((unpack(k, e[k][FAM == 2]) - B[k]) ** 2).mean((1, 2)) for k, w in (("msl", 1), ("z5", 100)))
        D = D + d / max(float(np.nanmin(d)), 1e-6)
    D = np.where(ok[FAM == 2], np.nan_to_num(D, nan=np.inf), np.inf)
    if not np.isfinite(D).any(): raise ValueError("no complete member")
    return int(np.flatnonzero(FAM == 2)[np.argmin(D)])
def forecast(d, h, b):
    """One member's main fields straight from the Euro's files, on feeds.py's grid (hemi.py)."""
    L = [(k if x == h else "tp0", u, r, s) for x in (h, h - 6) for k, n, u, r, s in feeds.ec_list(d, x, "aifs-ens", "pf") if n == b % 50 + 1 and (x == h or k == "tp")]
    o = more.fetch({k: (u, r, s) for k, u, r, s in L}, feeds.crop); o["pr"] = np.maximum(o.pop("tp") - o.pop("tp0"), 0)
    if any(k not in o for k in KEYS): raise IOError("the member isn't complete")
    return o
def moved(A, B, h, cell=.25):
    """The single forecast A with its wide pattern moved toward B, our best estimate. Fields only B has stay B's."""
    x = float(np.clip((h - START) / (FULL - START), 0, 1)); s = (1.5 + 12.5 * x) * .25 / cell; c = 1 - .2 * x; g = lambda a, s: gaussian_filter(np.asarray(a, "f4"), s, mode="nearest"); o = dict(B)
    if x == 0: return o
    for k in B:
        if k not in A: continue
        if k in ("pr", "apcp"):                                # rain: the member's own storms without its specks of drizzle, their amounts partly brought to ours
            q = s * .7; r = np.asarray(A[k], "f4"); r = r * np.clip(g(r, .5 / cell) / .25 - .4, 0, 1); a, b = g(r, q), g(B[k], q); f = .6; w = min(2 * x, 1); r = r * np.clip((f * b + (1 - f) * a) / np.maximum(a, .02), .3, 2.5); r = r * float(np.clip(B[k].mean() / max(r.mean(), 1e-6), .8, 1.6)); o[k] = w * r + (1 - w) * B[k]      # and as much over the whole map as ours
        else: o[k] = A[k] + c * g(B[k] - A[k], s)
    for k in ("pwat", "gust", "cape"):
        if k in o: o[k] = np.maximum(o[k], 0)
    if "tcc" in o: o["tcc"] = np.clip(o["tcc"], 0, 100)
    return {k: np.asarray(v, "f4") for k, v in o.items()}
def one(a):
    """Our maps' fields at one hour: the main ones are returned, the rest saved next to more.py's."""
    h, b, B = a
    if h <= START: return h, B
    try:
        more.read((h, who := b if h <= 360 else "gfs")); X = more.saved(h, who); G = more.final(h)
        if h <= 360:
            with np.load(f"{J.dir}/d/ens{h}.npz") as e: A = {k: unpack(k, e[k][b]) for k in KEYS}
        else: A = J.single(h)["gfs"]
        F = moved(A, B, h); M = moved({k: v for k, v in X.items() if k in G}, G, h)
        if "d2m" in M: M["d2m"] = np.minimum(M["d2m"], F["t2"])
        if "u500" in M and "u10" in M: M["ushr6"] = M["u500"] - M["u10"]; M["vshr6"] = M["v500"] - M["v10"]
        np.savez(f"{J.dir}/d/show{h}.npz", **M); return h, F
    except Exception as e: print("one storm track:", h, type(e).__name__, str(e)[:120], flush=True); return h, None
def make(P, R):
    """The maps' version of the run, or None if it can't be made for every hour (then the maps stay the best estimate). P: a pool."""
    try:
        H = [h for h in R if h > START]
        if not J.fam or 2 not in J.fam or not H: return None
        b = closest({h: R[h] for h in H if h % 24 == 0 and h <= 360}); S = dict(P.map(one, [(h, b, R[h]) for h in R], chunksize=1)); bad = [h for h in S if S[h] is None]
        if bad: print("one storm track left out, hours missing:", bad, flush=True); return None
        json.dump(b, open(f"{J.dir}/d/member.json", "w")); t = lambda Q: sum(float(Q[h]["pr"].mean()) for h in H) / 25.4; print(f"maps after hour {START} follow Euro AI member {b % 50 + 1}; average total there {t(S):.2f} in, best estimate {t(R):.2f} in", flush=True); return S
    except Exception as e: print("no single storm track:", type(e).__name__, str(e)[:150], flush=True); return None
def show(maps, S, R=None):
    """What the maps are drawn from: S, or with None the best estimate R."""
    maps.R = R if S is None else S; more.SHOW = S is not None; ptype.PLAIN = START + 36 if S is not None else 999; maps.TOT.clear(); maps._K.clear(); maps._I.clear(); maps.totals()
