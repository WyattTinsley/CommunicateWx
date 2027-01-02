"""One storm track instead of an average, for every hour of the 16-day maps.

Our best estimate mixes many forecasts. That is closest to what happens, but storms that sit in different places in every forecast smear out
into one wide, weak one, more so with every hour. So the maps are the GFS's own run, moved to our best estimate only over wide areas (wide()),
by the same rule from the first hour to the last. To hour 84 our short range goes on top over the lower 48 (near()). The fast version ("trial")
and the full one differ only in the best estimate: the full one has the Euro, the Euro AI and both ensembles in it.
Until Jan 1 2027 the average itself was shown to hour 84 or 114 and a storm track faded in after it: storms went flat, then came back (Wyatt:
compare how the GFS and the Euro run). 11 past runs, strength of 500 mb systems against what happened at hours 72, 84, 96, 108, 120: average
.87 .81 .75 .69 .67, this .97 .94 .95 .86 .89, GFS 1.00 1.00 1.04 .97 1.01; pressure miss at hour 84 1.50 mb, 1.55, GFS 1.97.
Town forecasts and town grades keep the best estimate (show(maps, None)). Test: PROJECT_NOTES.md, "One storm track"."""
import io, os, time, numpy as np
from datetime import datetime, timedelta, timezone
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, maximum_filter
import feeds, icenet, lock, model, more, onward, ptype, storm
J = None                                                        # set by run.py
# The trial (Wyatt, Dec 31 2026: "just have it run just like the gfs", the short range for the first 84 hours and then the model on its own).
# run.py's stage "trial" goes with the GFS and AI GFS as they post, and never waits for the Euro AI. TRIAL = False ends it: then the
# full run's maps go online again, as before.
TRIAL = True; FIRST = "2027010100"                             # the first run made this way
NEAR = 84; EASE = {90: .6, 96: .35, 102: .15}                 # the short range's last hour, and how much of its difference stays after it
def begin(job):
    global J
    J = job
class Near:
    """Our short-range run on this grid (hires.share). It covers the lower 48; the 16-day model's own mix is around it."""
    def __init__(s, st): s.st, s.name, s.z, s.last, s.asked = st, None, {}, 0, 0.
    def look(s):
        """Takes the newest version of the short range that is there. Returns its last hour."""
        for v, last in (("hgrea", 84), ("hgre", 84), ("hga", 48), ("hg", 48), ("h", 48)):
            if v == s.name: break
            try: b = s.st.c.get_object(Bucket=s.st.b, Key=lock.name(f"aimodel-hr/pack/{J.run:%Y%m%d%H}-{v}.npz"))["Body"].read()      # practice runs use the real one too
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
NAMES = {"t2m": "t2", "msl": "msl", "z500": "z5", "pr": "pr"}; TRACK = ("msl", "z500")
def eased(h, N, A):
    """The short range's rain N, which turns into one smooth ribbon on day 3, eased into the GFS's storm shapes A between hour 48 and 84, with N's amounts and wide placement.
    Else the rain changes its look at hour 90. 50 past runs, hour 60, overlap at 0.1 / 0.5 in, N / halfway: on the spot .445 .230 / .422 .207, within 50 miles .787 .509 / .811 .545 (GFS .323 .146, .731 .450)."""
    a = float(np.clip((h - 48) / 36, 0, 1)); p = N["pr"]; ok = np.isfinite(p)
    if a == 0: return N
    n = np.where(ok, np.maximum(p, 0), A); g = lambda x: gaussian_filter(x, 4, mode="nearest"); w = (1 - a) * np.sqrt(n) + a * np.sqrt(A * np.clip(g(n) / np.maximum(g(A), .05), .35, 2.5)); o = np.full(p.shape, np.nan, "f4")
    v = w[ok]; z = np.empty(v.size, "f4"); z[np.argsort(v, kind="stable")] = np.sort(n[ok]); o[ok] = z; k = np.nan_to_num(N["snow"]); g = lambda x: gaussian_filter(x, 2, mode="nearest")
    k = np.where(ok, o * np.clip(g(k) / np.maximum(g(np.where(ok, n, 0)), .02), 0, 4), 0)
    return {**N, "pr": o, "snow": np.where(ok, k * np.clip(np.nansum(N["snow"]) / max(k.sum(), 1e-3), .6, 1.6), np.nan).astype("f4")}      # as much snow in all as before
def near(h, F, N, D=None):
    """Hour h (F: what one() made of it) with the short range N on top, eased in over 1.5 degrees at its edge. Pressure and heights stay those of the one storm track, over land and sea alike.
    D: {name: what's left of the difference at hour 84}, for the hours after it. Returns the main fields; the others go next to more.py's. Also saves the rain, snow and ice the short range has."""
    G = saved(h, True); B = F; F = dict(F)
    if N:
        N = eased(h, N, F["pr"]); ok = np.isfinite(N["t2m"]) & np.isfinite(N["pr"]); w = np.clip(distance_transform_edt(np.pad(ok, 1))[1:-1, 1:-1] / 6, 0, 1).astype("f4"); mix = lambda n, b: np.where(w > 0, w * np.nan_to_num(n) + (1 - w) * b, b).astype("f4")
        for k, v in N.items():
            if k in TRACK: continue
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
    np.savez(f"{J.dir}/d/show{h}.npz", **G); return F
def left(B, N):
    """How far the short range is from B at its last hour, only the wide pattern of it: that is what fades out over the next day."""
    G = saved(NEAR); o = {}; G.update({"d2m": drier(B["t2"], G["d2m"], NEAR)} if "d2m" in G else {})
    for k in ("t2m", "d2m", "u10", "v10"):
        b = B.get(NAMES.get(k)) if k in NAMES else G.get(k)
        if k in N and b is not None: o[k] = gaussian_filter(np.where(np.isfinite(N[k]), N[k] - b, 0), 6).astype("f4")
    return o
def trial(a):
    """The maps at one hour. a: (hour, our best estimate, the short range there or {}, left() or None)."""
    h, B, N, D = a
    if (r := one((h, B))[1]) is None: raise IOError(f"hour {h}: no single storm track")
    storm.put(J, h)                                             # CAPE, shear and helicity to day 10
    if N or D and h in EASE: r = near(h, r, N, D)
    S = J.single(h); r["pr"] = capped(agreed(heavier(crisp(r["pr"], S["gfs"]["pr"]), r["t85"], h), B["pr"], S.get("aifs", B)["pr"] if "aifs" in J.last else None, r["t85"], h), h, [x["pr"] for n, x in S.items() if n in ("gfs", "aifs", "aigfs")] + [B["pr"]]); icenet.after(h, r["t2"], r["t85"]); overcast(h, r["pr"]); return h, r
def overcast(h, p):
    """Clouds wherever our finished rain is, mm in 6 hours. The clouds are mostly the GFS's: on Jan 2 2027 a fifth of our wet squares at hour 24 had under 40% cloud, along the Gulf Coast."""
    f = f"{J.dir}/d/show{h}.npz"
    with np.load(f) as z: M = {k: z[k] for k in z.files}
    if "tcc" in M: M["tcc"] = np.maximum(M["tcc"], 95 * np.clip(p / 1.5, 0, 1)).astype("f4"); np.savez(f, **M)
def crisp(r, A, S=(.5, 1, 2), top=1.6, n=3):
    """Rain as sharp as the GFS draws it (A), on every hour: our own small features, in bands of S grid cells, get the strength that size has in the GFS. Where
    the rain is and its amounts stay. AI models, averages and the short range laid on the coarser grid are all softer. Test: PROJECT_NOTES.md, "Sharper rain"."""
    g = lambda a, q: gaussian_filter(a, q, mode="nearest"); x, a = (np.sqrt(np.maximum(np.asarray(v, "f4"), 0)) for v in (r, A)); wa = g(a, 2) > .4; Q = [a] + [g(a, q) for q in S]
    if wa.sum() < 50 or (g(x, 2) > .4).sum() < 50: return r
    G = [float((Q[i] - Q[i + 1])[wa].std()) for i in range(len(S))]
    for _ in range(n):
        B = [x] + [g(x, q) for q in S]; e = g(x, 2); w = e > .4; c = np.clip(e / .8, 0, 1) ** 2; o = B[-1].copy()      # c: less in the lightest rain, which would break into specks
        for i in range(len(S)): b = B[i] - B[i + 1]; o += b * (1 + c * (float(np.clip(G[i] / max(float(b[w].std()), 1e-6), 1, top)) - 1))
        x = np.sqrt(np.maximum(rank(np.maximum(o, 0), r), 0))
    return (x * x).astype("f4")
HEAVY = ((5, 7.5, 10, 12.7, 16, 20, 25.4, 32, 40, 50, 65, 80), (1, 1.1, 1.2, 1.195, 1.18, 1.15, 1.125, 1.1, 1.075, 1.05, 1.02, 1))
def heavier(r, t85, h):
    """Heavy rain (over 5 mm in 6 hours) on as much of the map as is measured: ours covered 65% of the real area at half an inch, the GFS 60%. Most of the extra water comes
    from the lightest rain, which covered too much. Only where it's too warm for snow, and after the short range, which has its own. 162 maps of past runs, days 4-5,
    6-7 and 8-10: overlap at half an inch .173 .088 .050, now .184 .097 .056; area .65, now .89. Drizzle under
    a millimeter is thinned too, because 0.01 in covered too much of the map. Tests: PROJECT_NOTES.md, "Heavy rain as often" and "Too much rain"."""
    if h <= NEAR: return r
    w = np.clip((t85 - 272) / 4, 0, 1) * np.clip((feeds.LAT - 20) / 6, 0, 1)[:, None]; r = r * (1 - w * (1 - np.clip(r / DRY, 0, 1))); x = r * (1 + w * (np.interp(r, *HEAVY) - 1)); l = r * w * np.clip((8 - r) / 5, 0, 1)
    return (x - l * min(.75 * float((x - r).sum() / max(l.sum(), 1)), .25)).astype("f4")
def agreed(r, b, a, t85, h):
    """Where it rains after hour 84 goes half way to our best estimate b (70% by day 10), and on days 4 and 5 a quarter of the way to the Euro AI's own rain a. How much falls stays:
    our map's own amounts are handed out again in the new order, as crisp as before. 17 past runs, before / now: see PROJECT_NOTES.md, "Rain where more forecasts agree". Not for the early maps (no Euro AI): not tested."""
    if h <= NEAR or a is None: return r
    w = float(np.interp(h, *AGREE[0])); c = float(np.interp(h, *AGREE[1])); q = lambda x: np.sqrt(np.maximum(np.asarray(x, "f4") * float(r.mean() / max(x.mean(), 1e-6)), 0))
    m = (1 - w - c) * q(r) + w * q(b) + c * q(a); k = np.clip((273 - t85) / 4, 0, 1); o = np.zeros_like(r)
    for g, z in ((k, k > 0), (1 - k, k < 1)):                     # cold and warm air keep their own amounts, or snow would lose water to rain
        if z.any(): x = np.zeros_like(r); x[z] = put(m[z], np.sort(r[z])); o += g * x
    return crisp(o, r).astype("f4")
AGREE = ((168, 240, 312), (.5, .7, .4)), ((120, 168), (.25, 0))      # less again from day 10 to 13, so the rain stays with the lows that are drawn
DRY = 1.                                                         # mm in 6 hours: lighter rain than this is thinned
def capped(r, h, F, cell=.25):
    """No spot gets more than 1.3 times the heaviest rain any of the maps F (the GFS, the AI model, our best estimate) has within about 100 miles. Amounts are ranked over the whole map,
    so the extremes of a storm at sea could land on a front over land: 9 in in 6 hours on the 18Z run of Jan 1 2027. Test: PROJECT_NOTES.md, "Too much rain"."""
    if h <= 102: return r                                         # until then the short range has a say, and its storms are finer
    m = np.max([np.asarray(f, "f4") for f in F], 0); n = int(3 / cell) | 1; return np.minimum(r, np.maximum(1.3 * gaussian_filter(maximum_filter(m, n), .75 / cell, mode="nearest"), 1)).astype("f4")
def dried(p, g, h):
    """Our best estimate's rain p with less drizzle, for the town numbers after hour 84. An average of many forecasts is wet nearly everywhere late in the run: days 8 to 11
    had 0.01 in or more in 28% of the 6 hours, days 14 to 16 in 41%, and 14 to 18% is real. Now it's as wide as 8 tenths of the GFS's rain g, which is a bit too wide itself.
    The water taken away goes back to the rain nearby: only half of it did until Jan 2 2027, and the towns ran 25 to 45% too dry after day 7.
    Test: PROJECT_NOTES.md, "Drizzle at the towns"."""
    c = float(np.quantile(p, 1 - .8 * float((g >= .254).mean())))
    if h <= NEAR or c <= .254: return p
    x = np.where(p > 3 * c, p, np.interp(p, [0, .5 * c, c, 3 * c], [0, 0, .254, 3 * c])); return back(p, x)
def back(p, x):
    """x, which is p without its lightest rain, with as much water around every place as p had."""
    return (x * np.clip(model.sm(p, 21) / np.maximum(model.sm(x, 21), 1e-3), .5, 2.5)).astype("f4")
def wintry(d, p, m, t2, h):
    """d, the towns' rain (dried()), where it's cold enough for snow: half our map m and half our best estimate p, full to day 7, none from day 10. Most snow is light, so
    an average of many forecasts with the drizzle taken out left a quarter of it. Test: PROJECT_NOTES.md, "Snow at the towns after hour 84"."""
    c = float(np.interp(h, (NEAR, NEAR + 1, 168, 240), (0, 1, 1, 0)))
    if not c: return d
    y = .5 * m + .5 * p; c = c / (1 + np.exp((t2 - 274.15) / .6)); return ((1 - c) * d + c * back(y, np.where(y < .25, 0, y))).astype("f4")
FINER = dict(d2m=.45, u10=.45, v10=.45, u500=.7, v500=.7, u250=.7, v250=.7)      # the GFS's dew point and wind come closer to ours over smaller areas. 19 past runs, days 5, 7 and 10: dew point miss 3 to 5% smaller, 10 m wind 2 to 3%, 500 and 250 mb wind 2 to 6%, as much detail as in the analyses. Not at 850 mb: the strongest wind got too weak
SIZES = (2, 3, 5, 8, 14, 25); WET = ("pr", "apcp")
def rank(a, b):
    """a's pattern with b's amounts."""
    return zones(lambda a, b: put(a, np.sort(b, axis=None)), a, b)
def put(a, q): o = np.empty(a.size, "f4"); o[np.argsort(a, axis=None, kind="stable")] = q; return o.reshape(a.shape)
def zones(f, *F):
    """f over the whole map. On the hemisphere the tropics and the rest keep their own amounts."""
    if len(F[0]) != 181: return f(*F)
    k = np.clip((90 - np.arange(181) * .5 - 22) / 6, 0, 1)[:, None]; n, t = np.zeros_like(F[0]), np.zeros_like(F[0]); n[:137] = f(*(x[:137] for x in F)); t[110:] = f(*(x[110:] for x in F)); return (k * n + (1 - k) * t).astype("f4")
def poured(a, w, v):
    """a's pattern. Light amounts (under 2 mm in 6 hours) from w, heavy ones (over 8 mm) from v."""
    w, v = np.sort(w, axis=None), np.sort(v, axis=None); x = np.clip((v - 2) / 6, 0, 1); return put(a, np.maximum.accumulate(w * (1 - x) + v * x))
def second(h, last=384): return float(np.interp(h, (24, 72), (0, 1)) * np.clip((last + 6 - h) / 30, 0, 1))      # how much of the storms' track comes from the second model
def storms(A, I, h, cell=.25, last=384):
    """One set of storms from two runs: where the AI model I has them, as strong and as detailed as the GFS (A) makes them. AI models place storms better but
    draw them soft, so every size of feature in theirs gets the GFS's strength (up to 1.8 times), and the smallest are the GFS's own. Rain: 85% AI, 15% GFS, with the
    GFS's amounts. Before day 3 the two differ little and it eases in. Fields only the GFS has stay the GFS's. Why: with the GFS's own storms our maps looked like a
    copy of the GFS (Wyatt, Jan 1 2027). Test: PROJECT_NOTES.md, "Storms of our own"."""
    c = second(h, last); S = [max(q * .25 / cell, .5) for q in SIZES]; o = dict(A)
    if c < .01: return o
    for k in A:
        if k not in I or k in ("tmax", "tmin"): continue
        a, i = np.asarray(A[k], "f4"), np.asarray(I[k], "f4")
        if k in WET:
            a = np.maximum(a, 0); i = rank(np.maximum(i, 0), a * float(i.mean() / max(a.mean(), 1e-6))); o[k] = rank((1 - PART * c) * np.sqrt(a) + PART * c * np.sqrt(i), a); continue
        if k == "tcc": o[k] = rank((1 - .6 * c) * a + .6 * c * i, a); continue      # clouds: at .6 as broken up as the real ones, the GFS's alone are 30% too grainy
        if k not in STORMY: continue
        m = (1 - c) * a + c * i; w = np.cos(np.deg2rad(np.linspace(*((90, 0) if cell > .25 else (56, 18)), len(a))))[:, None]; M = [gaussian_filter(m, q, mode="nearest") for q in S]; G = [gaussian_filter(a, q, mode="nearest") for q in S]; r = M[-1]
        for x in range(len(S) - 1):
            b, g = M[x] - M[x + 1], G[x] - G[x + 1]; r = r + b * float(np.clip(np.sqrt((g * g * w).sum() / max((b * b * w).sum(), 1e-9)), 1, 1.8))
        o[k] = (r + a - G[0]).astype("f4")
    if "gust" in A and "u10" in I: n = lambda x: np.hypot(x["u10"], x["v10"]) + 1; o["gust"] = (A["gust"] * np.clip(n(o) / n(A), .4, 2) ** .6).astype("f4")      # only the GFS has gusts: they go with the new wind
    return o
PART = .85                                                        # the AI model's share in where the rain is
STORMY = {"msl", "z5", *(f"z{l}" for l in (500, 700, 850, 1000)), *(f"{c}{l}" for c in "uv" for l in (250, 500, 700, 850)),
          "t2", "t2m", "d2m", "u10", "v10", "pwat", "t85", *(f"t{l}" for l in (500, 700, 850, 925))}      # fronts, wind and moisture go with the same storms as the pressure. Test: PROJECT_NOTES.md, "Fronts of our own"
def wide(h):
    """How wide (in quarter degrees) a pattern has to be to come from our best estimate. What's smaller is the storm track's own. Much wider after day 10: by then our best
    estimate is so much of an average that it flattened the lows while the rain stayed strong (Wyatt, Jan 2 2027: "funny stuff towards the end"). Test: PROJECT_NOTES.md, "The end of the run"."""
    return float(np.interp(h, (24, 72, 168, 240, 312), (6, 10, 14, 14, 34)))
def moved(A, B, h, cell=.25, finer={}):
    """The GFS's fields A with their wide pattern moved to B, our best estimate. Fields only B has stay B's.
    Rain keeps its shape, only its amounts are brought to ours. 11 past runs, overlap at 0.1 and 0.5 in, average / this / GFS: hour 72 .78 .42 / .86 .66 / .83 .61, hour 96 .61 .21 / .72 .43 / .71 .43, hour 168 .42 .19 / .49 .24 / .46 .23.
    Sliding the rain toward our best estimate scored .03 better on days 7 and 8, but it folded the rain into hooks and red spots (Wyatt: "doing some weird shit")."""
    s = wide(h) * .25 / cell; t = float(np.interp(h, (24, 72, 168, 240, 312), (1.5, 4.5, 6.3, 6.3, 20))) * .25 / cell; g = lambda a, q: gaussian_filter(np.asarray(a, "f4"), q, mode="nearest"); o = dict(B)
    for k in B:
        if k not in A: continue
        if k in ("pr", "apcp"):
            a = np.maximum(np.asarray(A[k], "f4"), 0); q = lambda r: r * float(a.mean() * np.clip(B[k].mean() / max(a.mean(), 1e-6), .8, 1.6) / max(r.mean(), 1e-6)); to = lambda w: a * np.clip(g(B[k], w) / np.maximum(g(a, w), .05), .35, 2.5)
            o[k] = zones(poured, to(s / 3), q(to(s)), q(a ** (1 + .1 * float(np.interp(h, (24, 72), (0, 1))))))      # where: ours, down to a third of that width. How much: light rain and snow as over the whole map in ours, heavy as in the GFS and a little more. The total comes out as measured
        elif k in ("t2", "t85", "t2m", "t850"): o[k] = A[k] + g(B[k] - A[k], t)      # temperatures come closer to ours: 4 to 7% smaller misses, fronts 97% as sharp
        else: o[k] = A[k] + g(B[k] - A[k], finer.get(k, 1) * s)
    for k in ("pwat", "gust", "cape"):
        if k in o: o[k] = np.maximum(o[k], 0)
    if "tcc" in o: o["tcc"] = np.clip(o["tcc"], 0, 100)
    return {k: np.asarray(v, "f4") for k, v in o.items()}
ALSO = {"t2": "t2m", "t85": "t850", "z5": "z500"}; SAY = {}
def usual(k, t):
    """The 1990-2019 normal of field k at time t on this map's grid (ERA5, data/normals.npz), or None."""
    k = ALSO.get(k, k)
    if feeds.SOUTH: return None                                # the file ends at the equator
    if not SAY:
        with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "normals.npz")) as z:
            for n in z.files:
                if n + "_" in z.files: SAY[n] = np.cumsum(z[n].astype("f4"), -1) * float(z[n + "_"][1]) + float(z[n + "_"][0])
    if k not in SAY: return None
    b = SAY[k]; b = b[t.hour // 6 if len(b) > 1 else 0]; q = (t.timetuple().tm_yday - 1) * 24 / 365; i = int(q); a = b[i % 24] * (1 - q + i) + b[(i + 1) % 24] * (q - i)
    return map_coordinates(np.concatenate([a, a[:, :1]], 1), np.meshgrid((90 - feeds.LAT) / 1.5, (feeds.LON % 360) / 1.5, indexing="ij"), order=1).astype("f4")
def part(h, early, d3): return float(np.interp(h, *(((120, 216), (0, .75)) if early else ((48, 72, 120, 168), (0, .5, d3, .75)))))      # how much of what's lost to averaging the maps get back. The early maps hardly fade before day 7
def sized(O, A, h, t, early=False, cell=.25):
    """Highs, lows, ridges, troughs, cold and warm spells as big as the GFS (A) has them. Ours fade with each day, because their wide pattern is an average of many
    forecasts. The wide part of what differs from normal is stretched part of the way to the GFS's size, in place; small features keep theirs. 25 past runs, day 7, in
    the right place before / now: 500 mb 200 m above normal .386 .447, highs 12 mb above .238 .304, 850 mb 8 C below .197 .232; average miss 0 to 3% larger, still
    5 to 11% below the Euro AI's. Test: PROJECT_NOTES.md, "Full size"."""
    c = part(h, early, .5); y = np.where(feeds.LAT > 18, np.cos(np.deg2rad(feeds.LAT)), 0)[:, None]; m = lambda x: float((x * y).sum() / (y.sum() * x.shape[1]))
    for k in O:
        if not c or k not in A or (U := usual(k, t)) is None: continue
        a, g = (gaussian_filter(x[k] - U, wide(h) * .25 / cell, mode="nearest") for x in (O, A)); a = a - m(a); g = g - m(g); f = float(np.clip(np.sqrt(m(g * g) / max(m(a * a), 1e-9)), 1, 1.6)); O[k] = (O[k] + (min(c, .5) if k in ("t2", "t2m") else c) * (f - 1) * a).astype("f4")
    return O
def speeds(O, A, h, early=False):
    """Strong wind on as much of the map as the GFS (A) has it: our wind fades with each day, because its wide pattern is an average of many forecasts. Each
    speed moves part of the way to the one of the same rank in the GFS. Direction and places stay ours. 25 past runs, day 7, 10 m wind over 15 and 25 mph, area
    against the real one: before .68 .32, now .92 .77, in the right place .444 .152 and .491 .220. Test: PROJECT_NOTES.md, "Strong wind"."""
    c = part(h, early, .6)
    for v in [k for k in O if k[0] == "v" and k[1:].isdigit()]:
        u = "u" + v[1:]
        if c and all(k in X for k in (u, v) for X in (O, A)): s = np.hypot(O[u], O[v]); f = np.clip((s + c * (rank(s, np.hypot(A[u], A[v])) - s) + .3) / (s + .3), .4, 2.5); O[u], O[v] = (O[u] * f).astype("f4"), (O[v] * f).astype("f4")
    if c and "gust" in O and "gust" in A: O["gust"] = np.maximum(O["gust"] + c * (rank(O["gust"], A["gust"]) - O["gust"]), 0).astype("f4")      # gusts fade too. Day 7, over 35 mph: area .38, now .96, in the right place .131, now .165
    if "gust" in O and "u10" in O: O["gust"] = np.maximum(O["gust"], np.hypot(O["u10"], O["v10"])).astype("f4")
    return O
ALOFT = {"850": ((84, 120), (0, .5)), "500": ((84, 120, 144, 168), (0, .25, .25, 0)), "250": ((84, 120, 168), (0, .5, 0))}
def aloft(M, I, h):
    """The wind up there goes part of the way to the Euro AI's own (I), which was closer than ours past the short range. 15 past runs, days 5 / 7 / 10, before / now:
    850 mb wind miss 4.16 6.06 7.92 / 3.90 5.84 7.69 kt, 35 kt and more in the right place .397 .265 .165 / .429 .303 .178; 250 mb, day 5, 10.18 / 9.72 kt.
    Not for the early maps: the AI GFS wasn't tested. Test: PROJECT_NOTES.md, "Wind from the Euro AI"."""
    for l, x in ALOFT.items():
        w = float(np.interp(h, *x)); K = ("u" + l, "v" + l)
        if w and all(k in M and k in I for k in K):
            for k in K: M[k] = ((1 - w) * M[k] + w * I[k]).astype("f4")
    return M
def drier(t, d, h):
    """The maps' dew point without what it runs too high in dry air, over land (towns.drier; the short range takes its own off). Kelvin. Three past runs at the airports: average
    miss 4% smaller on days 3 to 7, 2% on days 8 to 10."""
    import towns; d = np.minimum(d, t); return (d - towns.drier(t * 1.8, d * 1.8, np.broadcast_to(feeds.LON, d.shape), J.run + timedelta(hours=h), h) / 1.8 * (model.ORO > 1)).astype("f4")
def eta(F, A, e, k="msl", cell=.25):
    """Our pressure map without the GFS's ragged pressure over mountains. The GFS brings its pressure down to sea level in two ways; the plain one (PRMSL, what our storms take their
    detail from) is all bumps over the Rockies, the other (MSLET, e) is smooth like the short range's. Only the bumps go: how high the
    pressure is over the whole range stays. F: our fields, A: the GFS's. Test: PROJECT_NOTES.md, "Pressure over the Rockies"."""
    if e is not None: d = e - A[k]; F[k] = (F[k] + d - gaussian_filter(d, .75 / cell, mode="nearest")).astype("f4")
    return F
def one(a):
    """Our maps' fields at one hour: the main ones are returned, the rest saved next to more.py's. a: (hour, our best estimate)."""
    h, B = a
    try:
        more.read((h, "gfs")); G = saved(h); S = J.single(h); n = "aifs" if "aifs" in J.last else "aigfs"; last = J.last.get(n, 384); I, X = S.get(n, {}), more.saved(h, n)
        if n == "aifs" and onward.there(J): last = onward.LAST; I, X = onward.saved(J, h) if h > 360 else (I, X)      # the Euro AI's storms to the end
        t = J.run + timedelta(hours=h); F = sized(moved(storms(S["gfs"], I, h, last=last), B, h), S["gfs"], h, t, n == "aigfs"); W = more.saved(h, "gfs"); F = eta(F, S["gfs"], W.get("emsl")); W = {k: v for k, v in W.items() if k in G}; M = speeds(sized(moved(storms(W, X, h, last=last), G, h, finer=FINER), W, h, t, n == "aigfs"), W, h, n == "aigfs")
        if n == "aifs": M = aloft(M, X, h)
        if "tcc" in M: M["tcc"] = np.maximum(M["tcc"], 95 * np.clip(F["pr"] / 1.5, 0, 1) * second(h, last)).astype("f4")      # the GFS's clouds, and clouds wherever our rain is
        if "d2m" in M: M["d2m"] = drier(F["t2"], M["d2m"], h)
        if "u500" in M and "u10" in M: M["ushr6"] = M["u500"] - M["u10"]; M["vshr6"] = M["v500"] - M["v10"]
        np.savez(f"{J.dir}/d/show{h}.npz", **M); return h, F
    except Exception as e: print("one storm track:", h, type(e).__name__, str(e)[:120], flush=True); return h, None
def make(P, R, st=None):
    """The maps' version of the full run, or None if it can't be made for every hour (then the maps stay the best estimate). P: a pool."""
    try:
        N = Near(st) if st else None; near_ = (N.look(), N.at) if N else (0, None); q = N.at(NEAR) if N else None; D = left(R[NEAR], q) if q else None
        S = {}
        for h, r in P.imap(attempt, [(h, R[h], near_[1](h) if h <= near_[0] else {}, D) for h in R]): S[h] = r
        bad = [h for h in S if S[h] is None]
        if bad: print("one storm track left out, hours missing:", bad, flush=True); return None
        t = lambda Q: sum(float(Q[h]["pr"].mean()) for h in Q) / 25.4; print(f"maps follow one storm track, short range to hour {near_[0]}; average total {t(S):.2f} in, best estimate {t(R):.2f} in", flush=True); return S
    except Exception as e: print("no single storm track:", type(e).__name__, str(e)[:150], flush=True); return None
def attempt(a):
    try: return trial(a)
    except Exception as e: print("hour", a[0], type(e).__name__, str(e)[:120], flush=True); return a[0], None
def show(maps, S, R=None):
    """What the maps are drawn from: S, or with None the best estimate R."""
    maps.R = R if S is None else S; more.SHOW = S is not None; ptype.PLAIN = NEAR + 6 if S is not None else 999; maps.TOT.clear(); maps._K.clear(); maps._I.clear(); maps._N.clear(); maps.totals()
