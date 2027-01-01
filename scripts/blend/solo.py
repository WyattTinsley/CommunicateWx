"""One storm track instead of an average, for the 16-day maps after day 5.

Our best estimate mixes in more and more of the ensembles with time. That is closest to what happens, but storms that sit in different
places in every forecast smear out into one wide, weak one. So the maps follow a single forecast, the Euro AI ensemble member that stays
closest to our best estimate through the whole run, with its wide pattern (over about 3.5 degrees) moved 80% of the way to our best estimate.
Past hour 360, where the Euro's members stop, it is the GFS that gets moved. To hour 114 the maps are the best estimate itself.
Town forecasts and town grades keep the best estimate (show(maps, None)). Test: PROJECT_NOTES.md, "One storm track"."""
import io, json, os, time, numpy as np
from datetime import datetime, timedelta, timezone
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
import feeds, icenet, lock, more, ptype
from feeds import FAM, KEYS, unpack
START, FULL = 114, 192                                          # hours: the member takes over in between
J = None                                                        # set by run.py
# The trial (Wyatt, Dec 31 2026: "just have it run just like the gfs", the short range for the first 84 hours and then the model on its own).
# run.py's stage "trial" goes with the GFS and AI GFS as they post, and never waits for the Euro AI. TRIAL = False ends it: then the
# full run's maps go online again, as before.
TRIAL = True; FIRST = "2027010100"                             # the first run made this way
NEAR = 84; EASE = {90: .6, 96: .35, 102: .15}                 # the short range's last hour, and how much of its difference stays after it
def begin(job):
    global J, START, FULL
    J = job; START, FULL = (NEAR, 144) if job.stage == "trial" else (114, 192)
class Near:
    """Our short-range run on this grid (hires.share). It covers the lower 48; the 16-day model's own mix is around it."""
    def __init__(s, st): s.st, s.name, s.z, s.last, s.asked = st, None, {}, 0, 0.
    def look(s):
        """Takes the newest version of the short range that is there. Returns its last hour."""
        for v, last in (("hgrea", 84), ("hgre", 84), ("hga", 48), ("hg", 48), ("h", 48)):
            if v == s.name: break
            try: b = s.st.c.get_object(Bucket=s.st.b, Key=lock.name(f"{s.st.p[:-1]}-hr/pack/{J.run:%Y%m%d%H}-{v}.npz"))["Body"].read()
            except s.st.c.exceptions.NoSuchKey: b = None
            if b:
                with np.load(io.BytesIO(b)) as z: s.z = {q: z[q] for q in z.files}
                s.name, s.last = v, last; print("short range:", v, "to hour", last, flush=True); break
        if s.last < NEAR: s.call()
        return s.last
    def call(s):
        """Starts the short range's 84-hour version the minute its data is there. The site's builds start it too (update.yml), but only when one of them comes by."""
        t = datetime.now(timezone.utc).replace(tzinfo=None); late = (t - J.run).total_seconds() / 3600
        if s.asked < 0 or time.time() - s.asked < 60 or not 3.7 < late < 5 or s.st.p != "aimodel/" or "GH_TOKEN" not in os.environ: return
        s.asked = time.time()
        try:
            import hires, team
            if not hires.ready(J.run, "hgre"): return
            W = team.api(f"actions/workflows/aimodel-hr.yml/runs?per_page=20&created=%3E{t - timedelta(minutes=90):%Y-%m-%dT%H:%M:%SZ}")["workflow_runs"]; s.asked = -1
            if any(w["display_title"].endswith((": hg", ": hgre")) and w["conclusion"] in (None, "success") for w in W): return
            team.api("actions/workflows/aimodel-hr.yml/dispatches", ref="main", inputs=dict(set="hg")); print(f"{t:%H:%M:%S}Z started the short range's 84-hour version", flush=True)
        except Exception as e: print("short range not started from here:", type(e).__name__, str(e)[:120], flush=True)
    def at(s, h): return {k.rsplit("_", 1)[0]: v for k, v in s.z.items() if k.endswith(f"_{h}")}
def saved(h, shown=False):
    """The other maps' fields at hour h: the mix, or (shown) what one() made of it."""
    with np.load(f"{J.dir}/d/{'show' if shown else 'more'}{h}.npz") as z: return {k: z[k] for k in z.files}
NAMES = {"t2m": "t2", "msl": "msl", "z500": "z5", "pr": "pr"}
def near(h, B, N, D=None):
    """Hour h with the short range N in it, eased into B over 1.5 degrees at its edge. D: {name: what's left of the difference at hour 84}, for the
    hours after it. Returns the main fields; the others go next to more.py's. Also saves the rain, snow and ice the short range has."""
    G = saved(h, not N); F = dict(B)
    if N:
        ok = np.isfinite(N["t2m"]) & np.isfinite(N["pr"]); w = np.clip(distance_transform_edt(np.pad(ok, 1))[1:-1, 1:-1] / 6, 0, 1).astype("f4"); mix = lambda n, b: np.where(w > 0, w * np.nan_to_num(n) + (1 - w) * b, b).astype("f4")
        for k, v in N.items():
            if k in NAMES: F[NAMES[k]] = mix(np.where(np.isfinite(v), v, B[NAMES[k]]), B[NAMES[k]])
            elif k in G: G[k] = mix(np.where(np.isfinite(v), v, G[k]), G[k])
        q = ptype.shares(h, B["t2"], B["t85"]); s = N["p"]; good = np.isfinite(s).all(0) & (s.sum(0) > .5); f = f"{J.dir}/d/type{h}.npz"; old = {}
        if os.path.exists(f):
            with np.load(f) as z: old = {k: z[k] for k in z.files}
        old["p"] = np.where(good & (w > .5), s / np.maximum(s.sum(0), 1e-6), q).astype("f4"); np.savez(f, **old); G["sn6"] = np.where(ok & (w > .5), N["snow"], np.nan).astype("f4")
    elif D and h in EASE:
        for k, d in D.items():
            if k in NAMES: F[NAMES[k]] = (F[NAMES[k]] + EASE[h] * d).astype("f4")
            elif k in G: G[k] = (G[k] + EASE[h] * d).astype("f4")
    if "d2m" in G: G["d2m"] = np.minimum(G["d2m"], F["t2"])
    if "gust" in G and "u10" in G: G["gust"] = np.maximum(G["gust"], np.hypot(G["u10"], G["v10"]))
    if "u500" in G and "u10" in G and "ushr6" in G: G["ushr6"] = G["u500"] - G["u10"]; G["vshr6"] = G["v500"] - G["v10"]
    np.savez(f"{J.dir}/d/show{h}.npz", **G); return F
def left(B, N):
    """How far the short range is from B at its last hour, only the wide pattern of it: that is what fades out over the next day."""
    G = saved(NEAR); o = {}
    for k in ("t2m", "msl", "z500", "d2m", "u10", "v10"):
        b = B.get(NAMES.get(k)) if k in NAMES else G.get(k)
        if k in N and b is not None: o[k] = gaussian_filter(np.where(np.isfinite(N[k]), N[k] - b, 0), 6).astype("f4")
    return o
def trial(a):
    """The trial's maps at one hour. a: (hour, our mix, the short range there or {}, left() or None)."""
    h, B, N, D = a
    if h <= START: return h, near(h, B, N) if N else B
    if (r := one((h, None, B))[1]) is None: raise IOError(f"hour {h}: no single storm track")
    if D and h in EASE: r = near(h, r, None, D)
    icenet.after(h, r["t2"], r["t85"]); return h, r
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
FINER = dict(d2m=.45, u10=.45, v10=.45, u500=.7, v500=.7, u250=.7, v250=.7)      # the GFS's dew point and wind come closer to ours over smaller areas. 19 past runs, days 5, 7 and 10: dew point miss 3 to 5% smaller, 10 m wind 2 to 3%, 500 and 250 mb wind 2 to 6%, as much detail as in the analyses. Not at 850 mb: the strongest wind got too weak
def moved(A, B, h, cell=.25, own=False, finer={}):
    """The single forecast A with its wide pattern moved toward B, our best estimate. Fields only B has stay B's.
    own: A is the GFS, not an ensemble member. Its rain then takes our amounts in full and over smaller areas (35 past runs: 0.5 inch overlap .41 to .44 on days 4-5, .24 to .28 on days 6-8)."""
    x = float(np.clip((h - START) / (FULL - START), 0, 1)); s = (1.5 + 12.5 * x) * .25 / cell; c = 1 - .2 * x; g = lambda a, s: gaussian_filter(np.asarray(a, "f4"), s, mode="nearest"); o = dict(B)
    if x == 0: return o
    for k in B:
        if k not in A: continue
        if k in ("pr", "apcp"):                                # rain: the member's own storms without its specks of drizzle, their amounts partly brought to ours
            q = s * (.45 if own else .7); r = np.asarray(A[k], "f4"); r = r * np.clip(g(r, .5 / cell) / .25 - .4, 0, 1); a, b = g(r, q), g(B[k], q); f = 1. if own else .6; w = min(2 * x, 1); r = r * np.clip((f * b + (1 - f) * a) / np.maximum(a, .02), .3, 2.5); r = r * float(np.clip(B[k].mean() / max(r.mean(), 1e-6), .8, 1.6)); o[k] = w * r + (1 - w) * B[k]      # and as much over the whole map as ours
        elif k in ("t2", "t85"): o[k] = A[k] + g(B[k] - A[k], .45 * s)      # temperatures come closer to ours: 4 to 7% smaller misses, fronts 97% as sharp
        elif k in finer: o[k] = A[k] + g(B[k] - A[k], finer[k] * s)
        else: o[k] = A[k] + c * g(B[k] - A[k], s)
    for k in ("pwat", "gust", "cape"):
        if k in o: o[k] = np.maximum(o[k], 0)
    if "tcc" in o: o["tcc"] = np.clip(o["tcc"], 0, 100)
    return {k: np.asarray(v, "f4") for k, v in o.items()}
def warp(a, D): y, x = np.mgrid[:a.shape[0], :a.shape[1]]; return map_coordinates(np.asarray(a, "f4"), [y - D[0], x - D[1]], order=1, mode="nearest")
def slide(A, B, win=5, most=24):
    """How far, in grid cells, each place of the single forecast A has to slide for its pressure, 500 mb height and rain to lie where our best estimate B has them
    (Lucas-Kanade: wide features first, then finer; at most 6 degrees)."""
    g = lambda a, q: gaussian_filter(a, q, mode="nearest"); hi = lambda a: a - g(np.asarray(a, "f4"), 30); rain = lambda p: np.sqrt(np.clip(p, 0, 40)) / 2
    P = [(rain(A["pr"]), rain(B["pr"])), (hi(A["msl"]) / 800, hi(B["msl"]) / 800), (hi(A["z5"]) / 90, hi(B["z5"]) / 90)]; D = np.zeros((2,) + B["pr"].shape, "f4")
    for q, n in ((8, 4), (5, 4), (3, 3)):
        Q = [(g(np.asarray(a, "f4"), q), g(np.asarray(b, "f4"), q)) for a, b in P]
        for _ in range(n):
            s = [0] * 5
            for a, b in Q:
                m = warp(a, D); gy, gx = np.gradient(m); e = m - b
                for i, v in enumerate((gy * gy, gx * gx, gy * gx, gy * e, gx * e)): s[i] = s[i] + v
            yy, xx, yx, ye, xe = (g(v, win) for v in s); r = .02 * float(np.mean(yy + xx)) + 1e-12; yy = yy + r; xx = xx + r; d = yy * xx - yx ** 2
            D = D + np.stack([(xx * ye - yx * xe) / d, (yy * xe - yx * ye) / d]); D = np.stack([g(c, win / 3) for c in D]); D = D * np.minimum(1, most / np.maximum(np.hypot(*D), 1e-6))
    return D
def ranked(a, b):
    """The pattern of a with exactly the values of b: sliding and smoothing must not weaken the heavy rain."""
    o = np.empty(a.size, "f4"); o[np.argsort(a, axis=None, kind="stable")] = np.sort(b, axis=None); return o.reshape(a.shape)
def placed(A, B, h):
    """moved() for the GFS, with its rain slid toward where our best estimate has it. Grows from hour 120 to 168: no gain before. 35 past runs, before / after: 0.1 in overlap
    .58 / .59 (day 6), .46 / .47 (7), .40 / .44 (8), .31 / .33 (10), .29 / .33 (12), .27 / .31 (14); 0.5 in .36 / .36, .24 / .23, .22 / .21, .17 / .17, .12 / .14, .13 / .16."""
    o = moved(A, B, h, own=True); w = float(np.clip((h - 120) / 48, 0, 1))
    if w: o["pr"] = ranked(moved({"pr": ranked(warp(A["pr"], w * slide(A, B)), A["pr"])}, {"pr": B["pr"]}, h, own=True)["pr"], o["pr"])
    return o
def one(a):
    """Our maps' fields at one hour: the main ones are returned, the rest saved next to more.py's."""
    h, b, B = a
    if h <= START: return h, B
    try:
        ens = b is not None and h <= 360; more.read((h, who := b if ens else "gfs")); X = more.saved(h, who); G = saved(h)
        if ens:
            with np.load(f"{J.dir}/d/ens{h}.npz") as e: A = {k: unpack(k, e[k][b]) for k in KEYS}
        else: A = J.single(h)["gfs"]
        F = moved(A, B, h) if ens else placed(A, B, h); M = moved({k: v for k, v in X.items() if k in G}, G, h, finer={} if ens else FINER)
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
    maps.R = R if S is None else S; more.SHOW = S is not None; ptype.PLAIN = START + 36 if S is not None else 999; maps.TOT.clear(); maps._K.clear(); maps._I.clear(); maps._N.clear(); maps.totals()
