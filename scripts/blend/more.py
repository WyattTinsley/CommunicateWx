"""The fields behind the maps our AI wasn't trained on: wind, dew point, moisture, clouds, jet stream, vorticity and more.

They come from the same runs as the forecast itself and nothing older: the average of the models, with the wind's average speed. Gusts, CAPE and storm rotation aren't in the AI models, so those maps stop at hour 72 (CAPE and rotation: day 10, storm.py).
A field that can't be read only costs its own maps."""
import json, os, time, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import feeds
from feeds import get, crop, half, there, gfs_url, gefs_url, ec_url, aig_url, DET
J = None                                                        # set by run.py
SHOW = False                                                    # solo.show()
LV = {("UGRD", "u"): (250, 500, 700, 850), ("VGRD", "v"): (250, 500, 700, 850), ("HGT", "z"): (700, 850, 1000), ("TMP", "t"): (500, 700, 925)}
PL = {(n, f"{l} mb"): f"{c}{l}" for (n, c), ls in LV.items() for l in ls}
NCEP = {("DPT", "2 m above ground"): "d2m", ("RH", "2 m above ground"): "rh", ("UGRD", "10 m above ground"): "u10", ("VGRD", "10 m above ground"): "v10",
        ("GUST", "surface"): "gust", ("CAPE", "surface"): "cape", ("HLCY", "3000-0 m above ground"): "hlcy3", ("TCDC", "entire atmosphere"): "tcc", ("TMAX", "2 m above ground"): "tmax", ("TMIN", "2 m above ground"): "tmin",
        ("LCDC", "low cloud layer"): "lcc", ("MCDC", "middle cloud layer"): "mcc", ("HCDC", "high cloud layer"): "hcc", ("RH", "700 mb"): "rh700", ("RH", "850 mb"): "rh850", ("MSLET", "mean sea level"): "emsl", **PL}
EC_SFC = {"2d": "d2m", "10u": "u10", "10v": "v10", "10fg": "gust", "10fg3": "gust", "10fg6": "gust", "mucape": "cape", "tcc": "tcc", "lcc": "lcc", "mcc": "mcc", "hcc": "hcc", "2t": "t2m"}
EC_PL = {("u", "u"): LV["UGRD", "u"], ("v", "v"): LV["VGRD", "v"], ("gh", "z"): LV["HGT", "z"], ("z", "z"): LV["HGT", "z"], ("t", "t"): LV["TMP", "t"]}
EC_PL = {(p, str(l)): f"{c}{l}" for (p, c), ls in EC_PL.items() for l in ls}
# Upper air, pressure, moisture and clouds have weights of their own by lead time (upper(), data/ua-weights.npz). They also need the GFS ensemble's
# average ("gem") and ten members of the Euro AI ensemble ("ae"): only these fields, z500, t850 and msl among them.
UA = {"z500": ("z500",), "t850": ("t850",), "msl": ("msl",), "pwat": ("pwat",), "tcc": ("tcc",), "wind250": ("u250", "v250"), "wind500": ("u500", "v500"), "wind850": ("u850", "v850")}
UA_K = {k for ks in UA.values() for k in ks}; UA_N = {("HGT", "500 mb"): "z500", ("TMP", "850 mb"): "t850", ("PRMSL", "mean sea level"): "msl"}; UA_E = {("gh", "500"): "z500", ("z", "500"): "z500", ("t", "850"): "t850"}
CLOUDS = ("lcc", "mcc", "hcc", "rh700", "rh850", "t2m", "tcc_s", "emsl")      # only for our own cloud cover (clouds()) and pressure (solo.eta()), never a map of their own
AG_K = ("z500", "z1000", "t850", "u250", "v250", "u500", "v500", "u850", "v850")
PAIRS = [("u10", "v10")] + [(f"u{l}", f"v{l}") for l in LV["UGRD", "u"]]
SHORT = ("gust", "cape", "hlcy3")                              # only to hour 72

def ncep(u, h, cut, skip=(), only=None):
    ix = get(u + ".idx"); W = {}
    if not ix: return {}
    L = [l.split(":") for l in ix.decode().strip().split("\n")]
    for a, l in enumerate(L):
        k = "pwat" if l[3] == "PWAT" and l[4].startswith("entire atmosphere") else NCEP.get((l[3], l[4])) or (only and UA_N.get((l[3], l[4])))
        if k and k not in skip and (not only or k in only) and (l[5] == f"{h} hour fcst" or (k in ("tmax", "tmin") and l[5].startswith(f"{h - 6}-{h} hour")) or (k == "tcc" and k not in W)): W[k] = (int(l[1]), int(L[a + 1][1]) - 1 if a + 1 < len(L) else "")
    return fetch({k: (u, r, 1) for k, r in W.items()}, cut)

def fetch(W, cut, n=6):
    def one(k): b = get(*W[k][:2]); return k, None if b is None else cut(b) * W[k][2]
    with ThreadPoolExecutor(n) as T: return {k: v for k, v in T.map(one, W) if v is not None and np.isfinite(v).all()}

def ecmwf(d, h, m, kind, num=None, only=None, skip=()):
    u = ec_url(d, h, m, kind); ix = get(u + ".index"); W = {}
    for l in (ix or b"").decode().strip().split("\n") if ix else []:
        q = json.loads(l); p = q["param"]
        if num and (q["type"] != "pf" or int(q.get("number", 0) or 0) != num): continue
        k = ("pwat" if p == ("tcwv" if m == "ifs" else "tcw") else EC_SFC.get(p) or (only and p == "msl" and p)) if q["levtype"] == "sfc" else EC_PL.get(x := (p, str(q.get("levelist", "")))) or (only and UA_E.get(x)) if q["levtype"] == "pl" else None
        if k and k not in skip and (not only or k in only) and (k not in W or p == "gh"): W[k] = (u + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1), 1 / 9.80665 if p == "z" else 1)
    return fetch(W, crop)

AG_N = {("2t", 2): "t2", ("prmsl", 0): "msl", ("tp", 0): "pr", ("gh", 500): "z500", ("gh", 1000): "z1000", ("t", 850): "t850", **{(c, l): f"{c}{l}" for c in "uv" for l in (250, 500, 850)}}
def whole(u, want):
    """The fields of a whole file (65 MB, 3 seconds). NOMADS slows us down by the number of requests, not by their size."""
    import eccodes; b = get(u, None, 3, 60); o = {}; i = 0
    if b is None: raise IOError(f"not there: {u[-40:]}")
    while b[i:i + 4] == b"GRIB":
        n = int.from_bytes(b[i + 8:i + 16], "big"); g = eccodes.codes_new_from_message(b[i:i + n])
        try: k = AG_N.get((eccodes.codes_get(g, "shortName"), eccodes.codes_get(g, "level")))
        finally: eccodes.codes_release(g)
        if k in want: o[k] = crop(b[i:i + n])
        i += n
    return o

def water(d, h, s):
    """The AI GFS's PWAT in mm and 2 m dew point. It comes with neither, but with humidity at 13 levels: their sum above the ground, and the one at the
    ground. That one is .9 C drier than the GFS's dew point, in spring, summer and winter alike. Test: PROJECT_NOTES.md, "Dew point of the early maps"."""
    import model; Q = {}; W = {}
    for kind, K in (("sfc", {("PRMSL", "mean sea level"): "p", ("TMP", "2 m above ground"): "t"}), ("pres", None)):
        u = aig_url(d, h, kind, s); L = [l.split(":") for l in get(u + ".idx").decode().strip().split("\n")]
        for a, l in enumerate(L):
            k = K.get((l[3], l[4])) if K else int(l[4].split()[0]) if l[3] == "SPFH" and l[4].endswith(" mb") else None
            if k and k not in W: W[k] = (u, (int(l[1]), int(L[a + 1][1]) - 1 if a + 1 < len(L) else ""), 1)
    Q = fetch(W, crop); O = model.ORO
    if Q["p"].shape != O.shape: O = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", f"oro-{'sh' if feeds.SOUTH else 'nh'}.npz"))["z"].astype("f4")      # the hemisphere's grid
    z = .0065 * O; t = Q.pop("t"); ps = Q.pop("p") / 100 * (1 - z / (t + z)) ** 5.257; L = sorted(Q); o = 0; g = Q[L[-1]]
    if len(L) < 13: raise IOError(f"only levels {L}")
    for a, b in zip(L, L[1:]): b_ = np.minimum(b, ps); q = Q[a] + (Q[b] - Q[a]) * np.clip((b_ - a) / (b - a), 0, 1); o = o + np.maximum(b_ - a, 0) * (Q[a] + q) / 2
    for a, b in zip(L[-5:], L[-4:]): g = np.where((ps >= a) & (ps < b), Q[a] + (Q[b] - Q[a]) * np.clip((ps - a) / (b - a), 0, 1), g)
    e = np.log(np.maximum(g, 1e-6) * ps / (.622 + .378 * g) / 6.112)
    return {"pwat": ((o + np.maximum(ps - L[-1], 0) * Q[L[-1]]) * 100 / 9.80665).astype("f4"), "d2m": np.minimum(243.5 * e / (17.67 - e) + 274.05, t).astype("f4")}

def one(d, h, who, skip=CLOUDS):
    """The extra fields of one forecast: a model's name, or an ensemble member's number (0-49 Euro, 50-99 Euro AI, 100-129 GFS)."""
    if who == "aicon": import aicon; o = {k: a for k, a in aicon.hour(d, h).items() if k not in feeds.KEYS}
    elif who == "gfs":
        s = 0 if there([gfs_url(d, h) + x for x in (".idx", "")]) else 1; o = ncep(gfs_url(d, h, s), h, crop, (() if h <= 72 else SHORT) + tuple(skip))
    elif who == "aigfs":
        o = {}
        for kind in ("sfc", "pres"): s = 0 if there([aig_url(d, h, kind) + ".idx"]) else 1; o.update(ncep(aig_url(d, h, kind, s), h, crop, skip))
        try: o.update(water(d, h, s))
        except Exception as e: print("no moisture from the AI GFS:", h, type(e).__name__, str(e)[:100], flush=True)
    elif who == "gem": o = ncep(f"{feeds.GEFS}/gefs.{d:%Y%m%d}/{d:%H}/atmos/pgrb2ap5/geavg.t{d:%H}z.pgrb2a.0p50.f{h:03d}", h, half, only=UA_K)
    elif who == "icon": import aicon; o = aicon.icon(d, h)
    elif who == "canada": import extra; o = extra.canada(d, h)
    elif who == "ag":                                          # the average of NOAA's AI ensemble, for the trial (model.joined)
        o = {k: a for q, K in (("sfc", ("t2", "msl", "pr")), ("pres", AG_K)) for k, a in whole(feeds.mean_url(d, h, q), K).items()}
        if len(o) < 12: raise IOError(f"only {sorted(o)}")
    elif who == "ae":
        A = [ecmwf(d, h, "aifs-ens", "pf", n, UA_K) for n in range(1, 51, 5)]
        if min(map(len, A)) < len(UA_K): raise IOError("a member isn't complete")
        o = {k: np.mean([a[k] for a in A], 0) for k in UA_K}; o["tcc_s"] = np.std([a["tcc"] for a in A], 0, ddof=1)
    elif isinstance(who, str): o = ecmwf(d, h, DET[who], "fc", skip=skip)
    elif who > 99: o = ncep(gefs_url(d, h, who - 99), h, half, SHORT + tuple(skip))
    else: o = ecmwf(d, h, "ifs" if who < 50 else "aifs-ens", "ef" if who < 50 else "pf", who % 50 + 1, skip=skip)
    if "tcc" in o and o["tcc"].max() <= 1.5: o.update({k: o[k] * 100 for k in ("tcc", "tcc_s", "lcc", "mcc", "hcc") if k in o})      # a share, not percent
    if feeds.SOUTH: o.update({v: -o[v] for _, v in PAIRS if v in o})
    return o

def read(a):
    """Download one forecast's extra fields for one hour and keep them. Never raises: these maps must not hold up the run."""
    h, who = a; f = f"{J.dir}/d/more-{who}-{h}.npz"
    for k in range(3):
        if os.path.exists(f): return
        try:
            o = one(J.run, h, who, ())
            if len(o) >= (5 if who in ("icon", "canada") else 8): np.savez(f, **o); return
            why = f"only {len(o)} fields"
        except Exception as e: why = f"{type(e).__name__} {str(e)[:100]}"
        print("more", who, h, why, flush=True); time.sleep(5 * (k + 1))
def saved(h, who):
    try:
        with np.load(f"{J.dir}/d/more-{who}-{h}.npz") as z: return {k: z[k] for k in z.files}
    except FileNotFoundError: return {}

def final(h):
    """What combine() saved for our run at one hour. SHOW: for the maps, after day 5 those of one storm track (solo.py)."""
    f = f"{J.dir}/d/show{h}.npz"
    try:
        with np.load(f if SHOW and os.path.exists(f) else f"{J.dir}/d/more{h}.npz") as z: return {k: z[k] for k in z.files}
    except FileNotFoundError: return {}

def mix(P):
    """Weighted average of [(weight, fields)], for the fields all of them have. Wind keeps its average speed (averaging arrows makes calm)."""
    P = [(w, f) for w, f in P if w > 0]; W = sum(w for w, _ in P); K = set.intersection(*(set(f) for _, f in P)) if P else set(); o = {k: sum(w * f[k] for w, f in P) / W for k in K}
    for u, v in PAIRS:
        if u in K and v in K and len(P) > 1: s = sum(w * np.hypot(f[u], f[v]) for w, f in P) / W; r = np.clip(s / np.maximum(np.hypot(o[u], o[v]), .1), 1, 3); o[u] = o[u] * r; o[v] = o[v] * r
    return o

_W = {}
def upper(h, S=None, M={}):
    """Our upper air, pressure, moisture and clouds at one hour: weights by lead time for the GFS, its ensemble's average, the Euro AI and its ensemble's
    average. That mix is closest to what happens but flat, so each size of feature gets a part of its usual strength back. S: the single
    forecasts, for z5, t85 and msl (run.py), M: those three averaged over all 50 members of the Euro AI ensemble (ten otherwise); without S wind, moisture and clouds (combine()). What can't be made is left out. How it was tested: PROJECT_NOTES.md, "Upper air"."""
    from scipy.ndimage import gaussian_filter
    if not _W: _W.update(np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ua-weights.npz")))
    F = {m: dict(saved(h, m)) for m in ("gfs", "gem", "aifs", "ae")}; o = {}; v = (J.run + timedelta(hours=h)).hour // 6
    N = {"z500": "z5", "t850": "t85", "msl": "msl"}
    for m in F.keys() & (S or {}).keys(): F[m].update({n: S[m][k] for n, k in N.items()})
    if M and F["ae"]: F["ae"].update(M)
    x = np.log(min(h, 360) + 24.); X = np.log(_W["h"] + 24.); at = lambda a: np.array([np.interp(x, X, c) for c in a.T]); fade = float(np.clip((366 - h) / 36, 0, 1))      # the Euro AI ends at 360
    for n, ks in UA.items():
        if (n in N) != (S is not None): continue
        w = dict(zip(F, at(_W[f"{n}_w"]) * (1, 1, fade, fade))); w["gem"] += 1 - sum(w.values()); w = {m: a for m, a in w.items() if a > .005}; w = {m: a / sum(w.values()) for m, a in w.items()}
        if any(k not in F[m] for m in w for k in ks): continue
        for k in ks:
            a = sum(c * F[m][k] for m, c in w.items())
            if n == "tcc":                                     # clouds: each model's usual miss against NOAA's cloud analysis comes out, then trees that also see the layers
                b = sum(c * _W["tcc_b"][list(F).index(m), v, 0 if h <= 60 else 1 if h <= 130 else 2] for m, c in w.items()); a = np.clip(a - np.repeat(np.repeat(b, 2, 0), 2, 1)[:a.shape[0], :a.shape[1]], 0, 100)
                try: a = a if not fade else a + fade * (clouds(h, F, a) - a)
                except Exception as e: print("clouds stay the weighted mix:", h, type(e).__name__, str(e)[:100], flush=True)
            else:
                L = [a] + [gaussian_filter(a, q, mode="nearest") for q in (2, 4, 8, 16)]; a = L[4] + sum(c * (p - q) for c, p, q in zip(at(_W[f"{n}_a"]), L, L[1:]))
            o[k] = np.maximum(a, 0) if k == "pwat" else a
    if "u500" in o and h < 168 and all("u500" in f and "v500" in f for f in F.values()): o["u500"], o["v500"] = spin(o["u500"], o["v500"], F, h)
    return {N.get(k, k): a.astype("f4") for k, a in o.items()}

def curl(u, v):
    """Relative vorticity, 1e-5 per second, on our map's grid."""
    c = np.deg2rad(feeds.LAT)[:, None]; d = 6.371e6 * np.deg2rad(.25); return ((np.gradient(v, axis=1) / np.cos(c) + np.gradient(u, axis=0)) / d + u * np.tan(c) / 6.371e6) * 1e5

def spin(u, v, F, h):
    """The 500 mb wind with our own vorticity in it. Each model's vorticity is split by size of feature and every size has weights of its own, fitted to be closest.
    Then the strong centers, which any average flattens, get part of their strength back. The wind changes by just what gives that vorticity. Fades out from day 5 to 7."""
    from scipy.ndimage import gaussian_filter
    X = np.log(_W["v_h"] + 24.); at = lambda a: np.interp(np.log(h + 24.), X, a); w = [at(c) for c in _W["v_w"].T]; z = 0
    for m, f in enumerate(F.values()):
        a = curl(f["u500"], f["v500"]); L = [a] + [gaussian_filter(a, q, mode="nearest") for q in (2, 4, 8, 16)] + [0]; z = z + sum(c * (p - q) for c, p, q in zip(w[5 * m:5 * m + 5], L, L[1:]))
    z = z + at(_W["v_k"]) * np.maximum(z - at(_W["v_t"]), 0); z0 = curl(u, v); z = z0 + float(np.clip((168 - h) / 48, 0, 1)) * (z - z0)
    d = z - z0; z -= gaussian_filter(d, 8, mode="nearest")    # only sizes up to about 4 degrees: wider changes made the wind itself worse
    for _ in range(2): a, b = turn(z - curl(u, v)); u, v = u + a, v + b
    return u, v

def turn(z):
    """The wind (u, v) that has this vorticity without spreading or gathering air, from its stream function (zero at the map's edge)."""
    from scipy.fft import dst, idst
    from scipy.linalg import solve_banded
    k = np.deg2rad(feeds.LAT); r = 6.371e6; d = np.deg2rad(.25); n = z.shape[1] - 2; q = dst(z[1:-1, 1:-1] * 1e-5 * r * r, type=1, axis=1); s = np.zeros(z.shape); t = np.tan(k[1:-1]) / (2 * d); c = np.cos(k[1:-1])
    for j in range(n):                                         # one wave along the rows at a time; rows go south
        A = np.zeros((3, len(c))); A[0, 1:] = (1 / d ** 2 + t)[:-1]; A[1] = -2 / d ** 2 + (2 * np.cos(np.pi * (j + 1) / (n + 1)) - 2) / (d * c) ** 2; A[2, :-1] = (1 / d ** 2 - t)[1:]; s[1:-1, j + 1] = solve_banded((1, 1), A, q[:, j])
    s[1:-1, 1:-1] = idst(s[1:-1, 1:-1], type=1, axis=1); return np.gradient(s, axis=0) / (r * d), np.gradient(s, axis=1) / (r * d * np.cos(k)[:, None])

def clouds(h, F, a):
    """Cloud cover from trees (data/ua-tcc.txt.gz) learned against NOAA's cloud analysis, worked out every half degree. a: the weighted mix."""
    import gzip, lightgbm as lgb, model
    from scipy.ndimage import zoom
    if "trees" not in _W: _W["trees"] = lgb.Booster(model_str=gzip.open(model.D + "ua-tcc.txt.gz", "rt").read())
    g, e, x = F["gfs"], {**F["aifs"], **{n: J.single(h)["aifs"][k] for n, k in (("z500", "z5"), ("t850", "t85"), ("msl", "msl"))}}, F["ae"]; sm = model.sm; v = J.run + timedelta(hours=h); q = lambda z: z[::2, ::2]; m = q(a); y = v.timetuple().tm_yday * 2 * np.pi / 365.25
    es = lambda t: 17.67 * (t - 273.15) / (t - 29.65); X = {"mix": m, "spread": q(x["tcc_s"]), "mix9": sm(m, 9), "mix31": sm(m, 31), "gfs9": sm(q(g["tcc"]), 9), "ae9": sm(q(x["tcc"]), 9), **{n: q(F[n]["tcc"]) for n in F}, **{k: q(e[k] + x[k]) / 2 for k in ("pwat", "t850", "u850", "v850", "msl", "z500")}}
    X.update({f"{n}_{k}": q(f[k]) for n, f in (("g", g), ("a", e)) for k in ("lcc", "mcc", "hcc")}, g_rh700=q(g["rh700"]), g_rh850=q(g["rh850"]), g_rh2=q(g["rh"]), a_rh2=q(100 * np.exp(es(e["d2m"]) - es(e["t2m"]))))
    X.update(msl15=X["msl"] - sm(X["msl"], 15), z500a=X["z500"] - sm(X["z500"], 15), g_lcc9=sm(X["g_lcc"], 9), a_lcc9=sm(X["a_lcc"], 9), lat=feeds.LAT[::2, None], lon=feeds.LON[::2], oro=q(model.ORO), h=h, hour=v.hour, sin=np.sin(y), cos=np.cos(y))
    t = _W["trees"]; p = m + t.predict(np.stack([np.broadcast_to(X[n], m.shape).ravel() for n in t.feature_name()], 1).astype("f4"), num_threads=1).reshape(m.shape); c = sm(p, 31)
    p = np.clip(c + (p - c) * (1.5 + .3 * np.clip((h - 120) / 48, 0, 1)), 0, 100)      # the best guess is flat: stretched, it finds overcast and clear skies better at little cost
    return np.clip(a + zoom((p - m) * _W["tcc_in"], (a.shape[0] / m.shape[0], a.shape[1] / m.shape[1]), order=1, grid_mode=False), 0, 100)

def ours(o, h, t2):
    """Wind, gust and dew point as our AI learned them (air.py), in place of the plain mix. From day 5 on it keeps a part of the mix: 30% by day 10."""
    import air, model
    v = J.run + timedelta(hours=h); C = air.corrected(h, v); w = 1 - .3 * float(np.clip((h - 120) / 120, 0, 1)); put = lambda new, old: model.out(w * new + (1 - w) * old[feeds.IN], old).astype("f4")
    if "d2" in C and "d2m" in o: o["d2m"] = put(C["d2"] + 273.15, o["d2m"])
    if "ws" in C and "u10" in o: s = np.hypot(o["u10"], o["v10"]); r = np.clip(put(C["ws"], s) / np.maximum(s, .3), 0, 3); o["u10"] = o["u10"] * r; o["v10"] = o["v10"] * r
    if "gu" in C and "gust" in o: o["gust"] = put(C["gu"], o["gust"])

def combine(a):
    """The extra fields of our run at one hour, saved for the maps. t2: our temperature (the dew point can't be above it)."""
    h, t2 = a; D = [saved(h, m) for m, e in J.last.items() if h <= e]; o = {}
    for g in PAIRS + [(k,) for k in sorted({k for x in D for k in x} - {k for p in PAIRS for k in p} - set(CLOUDS))]: o.update(mix([(1, {k: x[k] for k in g}) for x in D if all(k in x for k in g)]))
    if h > 336 and "aigfs" not in J.last: o = mix([(max(366 - h, 0) / 36, o), (min(h - 330, 36) / 36, saved(h, "gfs"))])      # the Euro models stop at 360
    try: ours(o, h, t2)
    except Exception as e: print("wind and dew point stay the plain mix:", h, type(e).__name__, str(e)[:100], flush=True)
    try: o.update(upper(h))
    except Exception as e: print("upper air stays the plain mix:", h, type(e).__name__, str(e)[:100], flush=True)
    if J.stage == "trial" and (A := saved(h, "ag")):
        w = float(np.clip((h - 60) / 24, 0, 1)) * .66; K = [k for k in AG_K if k in o]; o.update(mix([(1 - w, {k: o[k] for k in K}), (w, {k: A[k] for k in K})]))
    if "rh" in o:
        e = np.clip(o.pop("rh"), 1, 100) / 100 * np.exp(17.67 * (t2 - 273.15) / (t2 - 29.65)); g = np.log(e); o.setdefault("d2m", 243.5 * g / (17.67 - g) + 273.15)
    if "d2m" in o: o["d2m"] = np.minimum(o["d2m"], t2)
    for k in SHORT:
        if h > 72: o.pop(k, None)
    if "gust" in o and "u10" in o: o["gust"] = np.maximum(o["gust"], np.hypot(o["u10"], o["v10"]))
    if "u500" in o and "u10" in o: o["ushr6"] = o["u500"] - o["u10"]; o["vshr6"] = o["v500"] - o["v10"]
    for k in ("tmax", "tmin"): o.pop(k, None)                  # the GFS's own: towns.py puts them on our run
    np.savez(f"{J.dir}/d/more{h}.npz", **{k: v.astype("f4") for k, v in o.items() if k not in CLOUDS})
