"""What the short-range specialists look at: the HRRR, GFS and Euro AI as before (hires_feat.py), plus NOAA's RRFS (r, to 84 h) and its
2-mile ensemble REFS (e, to 60 h). The same code for training and live. get(name, h): values, temperatures in K, or None."""
import json, os, re, time, warnings, numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import uniform_filter as uf, maximum_filter as mf
import extra, feeds, hires_feat as feat
from feeds import get as load, gfs_url, ec_url
from hires_feat import wet, dew, dewq
warnings.filterwarnings("ignore", "Mean of empty slice|All-NaN|Degrees of freedom|invalid value")
K = 273.15; MODELS = "hrega"
PROB = {"vis": ("400", "800", "1600", "4829", "8049"), "hgt": ("152.4", "305", "610", "915", "1830"), "cape": ("500", "1000", "2000"), "hlcy": ("100", "200", "400"), "vwsh": ("15.4", "20.6"), "wind": ("10.3", "15.4")}

def tools(get, P, h):
    nan = np.full(len(P["lat"]), np.nan, "f4"); g = lambda k, hh=h: (lambda v: nan if v is None else v)(get(k, hh))
    d6 = lambda k: nan if get(k, h) is None or (h > 6 and get(k, h - 6) is None) else np.maximum(get(k, h) - (get(k, h - 6) if h > 6 else 0), 0)
    return nan, g, d6
mean = lambda *a: np.nanmean(np.stack(a), 0)
def ground(P, h, hour, doy=None):
    """The place and the time of day. Only the long-trained trees get the season (doy)."""
    F = {k: P[k] for k in feat.STAT if k not in ("lat", "lon")}; n = len(P["lat"]); f = lambda x: np.full(n, x, "f4")
    F.update(v5=P["oro"] - P["oro15"], v41=P["oro"] - P["oro41"], lead=f(h), sh=f(np.sin(np.pi * hour / 12)), ch=f(np.cos(np.pi * hour / 12))); return F
def surface(get, P, h, hour, doy):
    """Temperature, dew point, wind and gusts, every 3 hours."""
    nan, g, _ = tools(get, P, h); F = ground(P, h, hour)
    for m in MODELS: t, d = g(m + "_t2") - K, g(m + "_d2") - K; F[m + "t"], F[m + "d"], F[m + "w"] = t, d, wet(t, d); F[m + "s"] = np.hypot(g(m + "_u"), g(m + "_v"))
    for q in "tdws": A = np.stack([F[m + q] for m in MODELS]); F[q + "m"] = np.nanmean(A, 0); F[q + "sd"] = np.nanstd(A, 0)
    F["es"] = np.fmax(F["es"], g("e_ws"))
    for m in "hrg": F[m + "g"] = g(m + "_gu")
    F["gm"] = mean(F["hg"], F["rg"], F["gg"])
    for m in "hr": F[m + "t_m"] = g(m + "_t2") - g(m + "_t2m"); F[m + "t_w"] = g(m + "_t2") - g(m + "_t2w"); F[m + "pbl"] = g(m + "_pbl"); F[m + "refm"] = g(m + "_refcm")
    for m in "hregaa"[:5]: F[m + "cl"] = g(m + "_cl"); F[m + "lc"] = g(m + "_lc"); F[m + "vis"] = np.minimum(g(m + "_vis"), 2e4)
    F["hu"], F["hv"] = g("h_u"), g("h_v"); F["st2"] = g("e_st2"); F["sws"] = g("e_sws"); F["w10"] = g("e_qwind10.3"); F["w15"] = g("e_qwind15.4"); F["skin"] = g("h_skin") - g("h_t2"); F["rskin"] = g("r_skin") - g("r_t2")
    for k in ("wet", "snod", "snowc", "veg", "sun", "dlw", "mc", "hc"): F["e_" + k] = g("h_" + k)
    F["cy"] = np.full(len(nan), np.cos(2 * np.pi * (doy - 15) / 365), "f4"); return out(F)
def rain(get, P, h, hour, doy):
    """The 6 hours ending at h: how much, what kind, how much snow."""
    nan, g, d6 = tools(get, P, h); F = feat.step(lambda k, x: None if k[0] == "i" else get(k, x), P, h, hour, doy, True)
    F.update(rt=g("r_t2") - K, rd=g("r_d2") - K, et=g("e_t2") - K, ed=g("e_d2") - K); F["rw"], F["ew"] = wet(F["rt"], F["rd"]), wet(F["et"], F["ed"])
    F.update(rp=d6("r_tp"), rpm=d6("r_tpm"), rpw=d6("r_tpw"), rpx=d6("r_tpx"), r_as=d6("r_as") * 1000, ep=g("e_p6"), elp=g("e_lp6"), esp=g("e_sp6"), eas=g("e_as6") * 1000, esas=g("e_sas6") * 1000)
    for k in ("apcp12.7", "apcp25.4", "asnow0.025", "asnow0.076", "asnow0.152", "cs", "cz", "ci", "cr"): F["q" + k] = g("e_q" + k)
    for m in "hr":
        for k in ("cs", "cz", "ci", "cr"): F[f"{m}_{k}"] = g(f"{m}_{k}")
    for k in ("cz", "ci"): F["g" + k] = g("g_" + k)
    for l in (925, 850, 700): F[f"rt{l}"] = g(f"r_t{l}") - K; F[f"et{l}"] = g(f"e_t{l}") - K
    F["wbz"] = g("r_wbz") - P["oro"]
    old = [F["hp"], F["gp"], F["ap"], F["rp"]]; F["pm3"] = np.nanmean(np.stack(old + [F["ep"]]), 0); F["px3"] = np.nanmax(np.stack(old + [F["ep"], F["elp"]]), 0); F["pn3"] = np.nanmin(np.stack(old + [F["ep"]]), 0)
    F["tm3"] = mean(F["ht"], F["gt"], F["at"], F["rt"], F["et"]); F["wm3"] = mean(F["hw"], F["gw"], F["aw"], F["rw"], F["ew"]); return out(F)
def sky(get, P, h, hour, doy):
    """Cloud ceiling (height above the ground) and visibility."""
    F = surface(get, P, h, hour, doy); nan, g, _ = tools(get, P, h); base = P["oro"]
    for m in "hreg":
        c = g(m + "_ceil"); F[m + "ceil"] = np.log(np.clip(np.where(np.isfinite(c), c - (base if m != "g" else base * 0), 2e4), 15, 2e4)) if get(m + "_ceil", h) is not None else nan; F[m + "vis"] = np.log(np.clip(g(m + "_vis"), 50, 3e4)); F[m + "dep"] = F[m + "t"] - F[m + "d"]
    for m in "hr":
        for k in ("lowm", "loww", "fogm", "fogw"): F[m + k] = g(f"{m}_{k}")
        b = g(m + "_base"); F[m + "base"] = np.where(np.isfinite(b), b - base, nan)
    for k in ("vis", "hgt"):
        for t in PROB[k]: F[f"q{k}{t}"] = g(f"e_q{k}{t}")
    for m in "hga":
        for l in (925, 850): F[f"{m}rh{l}"] = relh(m, l, g)
    F["ha925"] = (g("h_t925") - g("h_t2")); return out(F)
def relh(m, l, g):
    if m == "g": return g(f"g_r{l}")
    t = g(f"{m}_t{l}") - K; d = g(f"h_d{l}") - K if m == "h" else dewq(g(f"a_q{l}"), float(l)); return 100 * np.exp(17.625 * d / (243.04 + d) - 17.625 * t / (243.04 + t))
def storm(get, P, h, hour, doy):
    """CAPE, wind shear and helicity."""
    nan, g, _ = tools(get, P, h); F = ground(P, h, hour)
    for m in MODELS:
        t, d = g(m + "_t2") - K, g(m + "_d2") - K; F[m + "t"], F[m + "d"] = t, d
        for k in ("cape", "ml", "mu", "mlcin", "cin", "srh3", "srh1", "c03", "pbl", "mlm", "mlw", "mum", "muw", "srh3m", "srh3w"):
            if (m in "hr") or (m in "eg" and k in ("cape", "ml", "mu", "mlcin", "cin", "srh3")): F[m + k] = g(f"{m}_{k}")
    for m in "hga":
        for l in (925, 850, 700, 500):
            t = g(f"{m}_t{l}") - K; F[f"{m}t{l}"] = t; F[f"{m}d{l}"] = dew(t, g(f"g_r{l}")) if m == "g" else dewq(g(f"a_q{l}"), float(l)) if m == "a" else g(f"h_d{l}") - K
            F[f"{m}s{l}"] = np.hypot(g(f"{m}_u{l}") - g(f"{m}_u"), g(f"{m}_v{l}") - g(f"{m}_v"))
        F[m + "lap"] = F[m + "t700"] - F[m + "t500"]
    F["hs6"] = np.hypot(g("h_us6"), g("h_vs6")); F["rs6"] = np.hypot(g("r_us6"), g("r_vs6")); F["hs1"] = np.hypot(g("h_us1"), g("h_vs1")); F["es6"] = g("e_s6")
    for k in ("sml", "ssrh3", "ss6"): F["e" + k] = g("e_" + k)
    for k in ("cape", "hlcy", "vwsh"):
        for t in PROB[k]: F[f"q{k}{t}"] = g(f"e_q{k}{t}")
    for q in ("cape", "ml", "mu", "srh3"): F[q + "_"] = mean(*[F[m + q] for m in "hreg"])
    F["s6_"] = mean(F["hs6"], F["rs6"], F["es6"], F["gs500"], F["as500"]); F["srh1_"] = mean(F["hsrh1"], F["rsrh1"]); return out(F)
STORM = {"sb": "cape_", "ml": "ml_", "mu": "mu_", "srh1": "srh1_", "srh3": "srh3_", "s6": "s6_"}      # what storm() is for, and the average it starts from
def out(F): return {k: np.asarray(v, "f4") for k, v in F.items()}

# ---- reading the models. Names: h HRRR, r RRFS, e REFS, g GFS, a Euro AI, then the field
OPS = "https://noaa-rrfs-ops-pds.s3.amazonaws.com"; AG = "2 m above ground"; AT = "entire atmosphere"; AS = AT + " (considered as a single layer)"
TQ = {("TMP", AG): "t2", ("DPT", AG): "d2", ("UGRD", "10 m above ground"): "u", ("VGRD", "10 m above ground"): "v", ("GUST", "surface"): "gu", ("VIS", "surface"): "vis", ("HGT", "cloud ceiling"): "ceil", ("HGT", "cloud base"): "base", ("CAPE", "surface"): "cape", ("CIN", "surface"): "cin", ("LCDC", "low cloud layer"): "lc", ("HPBL", "surface"): "pbl"}
SV = {("CAPE", "180-0 mb above ground"): "mu", ("CAPE", "90-0 mb above ground"): "ml", ("CIN", "90-0 mb above ground"): "mlcin", ("CAPE", "0-3000 m above ground"): "c03", ("HLCY", "3000-0 m above ground"): "srh3", ("HLCY", "1000-0 m above ground"): "srh1", ("VUCSH", "0-6000 m above ground"): "us6", ("VVCSH", "0-6000 m above ground"): "vs6", ("VUCSH", "0-1000 m above ground"): "us1", ("VVCSH", "0-1000 m above ground"): "vs1"}
PT = {("CSNOW", "surface"): "cs", ("CICEP", "surface"): "ci", ("CFRZR", "surface"): "cz", ("CRAIN", "surface"): "cr"}
GR = {("TMP", "surface"): "skin", ("MSTAV", "0 m underground"): "wet", ("SNOD", "surface"): "snod", ("SNOWC", "surface"): "snowc", ("VEG", "surface"): "veg", ("DSWRF", "surface"): "sun", ("DLWRF", "surface"): "dlw", ("MCDC", "middle cloud layer"): "mc", ("HCDC", "high cloud layer"): "hc", ("TCDC", AT): "cl", ("REFC", AT): "refc"}
LV = [(n, l, k) for l in (925, 850, 700, 500) for n, k in (("TMP", "t"), ("DPT", "d"), ("RH", "r"), ("UGRD", "u"), ("VGRD", "v"))]
UP = {(n, f"{l} mb"): f"{k}{l}" for n, l, k in LV if k != "r"} | {("DZDT", "700 mb"): "w700"}; UG = {(n, f"{l} mb"): f"{k}{l}" for n, l, k in LV if k != "d"}
RR = {("TMP", "914 m above mean sea level"): "t925", ("TMP", "1524 m above mean sea level"): "t850", ("TMP", "2743 m above mean sea level"): "t700", ("REFC", AS): "refc", ("TCDC", AS): "cl", ("HGT", "lowest level of the wet bulb zero"): "wbz"}
EM = {**{k: v for k, v in TQ.items() if v not in ("base", "pbl", "gu")}, **{k: v for k, v in SV.items() if v in ("mu", "ml", "mlcin", "srh3")}, ("VWSH", "0-6000 m above ground"): "s6", ("TMP", "925 mb"): "t925", ("TMP", "850 mb"): "t850", ("TMP", "700 mb"): "t700", ("DPT", "850 mb"): "d850", **PT, ("WIND", "10 m above ground"): "ws", ("TCDC", AS): "cl"}
ES = {k: k for k in ("t2", "ml", "srh3", "s6", "ws")}
EP = {"VIS": ("surface", PROB["vis"]), "HGT": ("cloud ceiling", PROB["hgt"]), "CAPE": ("90-0 mb above ground", PROB["cape"]), "HLCY": ("3000-0 m above ground", PROB["hlcy"]), "VWSH": ("0-6000 m above ground", PROB["vwsh"]), "APCP": ("6", ("12.7", "25.4")), "ASNOW": ("6", ("0.025", "0.076", "0.152")), "WIND": ("10 m above ground", PROB["wind"])}
G1 = {**{k: v for k, v in TQ.items() if v not in ("base", "pbl")}, **{k: v for k, v in SV.items() if v in ("mu", "ml", "mlcin", "srh3")}}
HA = {"APCP": "tp", "WEASD": "we", "FRZR": "fz", "ASNOW": "as"}; WIDE = {"t2", "tp", "as", "refc", "ml", "mu", "srh3"}
CORE = {"t2", "d2", "u", "v", "gu", "cape", "refc", "msl", "z5", "z10"}      # every hour; the rest every 3 or 6
MAPS = {("MSLMA", "mean sea level"): "msl", ("MSLET", "mean sea level"): "msl", ("HGT", "500 mb"): "z5", ("HGT", "1000 mb"): "z10"}
total = lambda h: f"0-{h // 24} day acc fcst" if h % 24 == 0 else f"0-{h} hour acc fcst"
six = lambda h: f"{h - 6}-{h} hour acc fcst"
inst = lambda l: not any(x in l[5] for x in ("ave", "acc", "max", "min"))
def pull(u, pick):
    """{name: message} of one NOAA file. pick(index line) -> name or None. Neighbours are read together."""
    L = extra.index(u); W = {}; R = []; o = {}
    for a, l in enumerate(L):
        k = pick(l)
        if k: W.setdefault(k, a)
    for k, a in sorted(W.items(), key=lambda x: x[1]):
        s = int(L[a][1]); e = int(L[a + 1][1]) if a + 1 < len(L) else s + 9000000
        if R and s - R[-1][1] < 300000: R[-1][1] = e; R[-1][2].append((k, s, e))
        else: R.append([s, e, [(k, s, e)]])
    for s, e, ks in R:
        b = load(u, (s, e - 1))
        for k, x, y in ks if b else (): o[k] = b[x - s:y - s]
    return o
def rrfs_url(d, h): return f"{OPS}/rrfs.{d:%Y%m%d}/{d:%H}/rrfs.t{d:%H}z.2dfld.3km.f{h:03d}.conus.grib2"
def refs_url(d, h, k): return f"{OPS}/refs.{d:%Y%m%d}/{d:%H}/ensprod/refs.t{d:%H}z.{k}.f{h:02d}.conus.grib2"
def fields(m, d, h):
    """One model's hour h."""
    full = h % 6 == 0; some = h % 3 == 0
    if m in "hr":
        W = {**MAPS, **TQ, **SV, **(GR if m == "h" else RR), **(PT if full else {}), **(UP if full and m == "h" else {})}; W = W if some else {k: v for k, v in W.items() if v in CORE or v in ("us6", "vs6")}
        return pull(extra.url("hrrr", d, h) if m == "h" else rrfs_url(d, h), lambda l: HA.get(l[3]) if (full or l[3] == "APCP") and l[4] == "surface" and l[5] == total(h) else W.get((l[3], l[4])) if inst(l) else None)
    if m == "g":
        W = {**G1, **(UG if full else {}), **({k: v for k, v in MAPS.items() if v != "msl"} if h > 48 else {})}
        return pull(gfs_url(d, h), lambda l: "tp" if full and l[3] == "APCP" and l[5] == total(h) else PT.get((l[3], l[4])) if full and "ave" in l[5] and l[3] in ("CSNOW", "CICEP", "CFRZR", "CRAIN") else W.get((l[3], l[4])) if inst(l) and (l[3], l[4]) not in PT else None)
    if m == "a":
        u = ec_url(d, h, "aifs-single", "fc"); ix = load(u + ".index"); o = {}
        for l in (ix or b"").decode().strip().split("\n") if ix else []:
            q = json.loads(l); p = q["param"]; lv = str(q.get("levelist", "")); k = p if p in ("tp", "sf") else {"2t": "t2", "2d": "d2", "10u": "u", "10v": "v", "lcc": "lc", "tcc": "cl"}.get(p) or (p + lv if p in "tquv" and q["levtype"] == "pl" and lv in ("925", "850", "700", "500") else None)
            if k and k not in o: o[k] = (q["_offset"], q["_offset"] + q["_length"] - 1)
        return {k: load(u + ".grib2", r) for k, r in o.items()}
    s = six(h); u = lambda k: refs_url(d, h, k); acc = lambda l: {"APCP": "p6", "ASNOW": "as6"}.get(l[3]) if l[5] == s else None
    def odds(l):
        if l[3] in ("CSNOW", "CFRZR", "CICEP", "CRAIN"): return "q" + PT[l[3], "surface"]
        q = EP.get(l[3])
        if not q or (l[5] != s if q[0] == "6" else l[4] != q[0] or not inst(l)): return None
        t = l[6].split()[-1].lstrip("<>="); return f"q{l[3].lower()}{t}" if t in q[1] else None
    o = pull(u("mean"), lambda l: acc(l) or (EM.get((l[3], l[4])) if inst(l) else None)); o.update({"s" + k: v for k, v in pull(u("sprd"), lambda l: acc(l) or (ES.get(EM.get((l[3], l[4]))) if inst(l) else None)).items()}); o.update(pull(u("prob"), odds))
    if full: o.update({"l" + k: v for k, v in pull(u("lpmm"), lambda l: "p6" if l[5] == s else None).items()})
    return o
def around(m, k, v, at, oro):
    """A field at our points, and for some what is near it (fractions of low cloud and fog, averages, the largest)."""
    o = {k: at(v)}
    if m not in "hr": return o
    if k in WIDE:
        z = np.nan_to_num(v); o[k + "m"] = at(uf(z, 9)); o[k + "w"] = at(uf(z, 41))
        if k == "tp": o["tpx"] = at(mf(z, 9))
    if k == "ceil": z = (np.nan_to_num(v, nan=3e4) < oro + 1000).astype("f4"); o["lowm"] = at(uf(z, 9)); o["loww"] = at(uf(z, 41))
    if k == "vis": z = (v < 5000).astype("f4"); o["fogm"] = at(uf(z, 9)); o["fogw"] = at(uf(z, 41))
    return o
HOT = re.compile(r"(t|d)(2|2m|2w|925|850|700|500)$|skin$"); MOIST = re.compile(r"a_q\d")
def small(k, v):
    """Half the space on disk. Temperatures in C, moisture in g/kg."""
    n = k[2:]
    if n in ("msl", "z5", "z10"): return v
    return np.clip(v - 273.15 if HOT.match(n) else v * 1000 if MOIST.match(k) else v, -6e4, 6e4).astype("f2")
def big(k, v): v = v.astype("f4"); return v + 273.15 if HOT.match(k[2:]) else v / 1000 if MOIST.match(k) else v

def blas(n):
    """numpy's math library on n threads from here on; returns how many it had (0: not found, nothing changed). Our workers run side by side, and each one starting
    four threads for small products made them 3.6 times slower. It reads the setting only when numpy starts, so it's asked directly."""
    import ctypes, glob
    for f in glob.glob(os.path.join(os.path.dirname(np.__file__), "..", "numpy.libs", "*openblas*")):
        try: L = ctypes.CDLL(f)
        except OSError: continue
        for a, b in (("scipy_openblas_", "64_"), ("openblas_", "64_"), ("scipy_openblas_", ""), ("openblas_", "")):
            if hasattr(L, f"{a}set_num_threads{b}"): o = getattr(L, f"{a}get_num_threads{b}")(); getattr(L, f"{a}set_num_threads{b}")(n); return o
    return 0
class Network:
    """Small neural networks that see what the trees see (data/hr-net-*.npz, three trained from different starts and averaged). Models go in as their distance from
    the models' mean, rain as its square root, and what is missing as 0 with a flag."""
    def __init__(s, f):
        with np.load(f) as z: s.z = {k: z[k].astype("f4") if z[k].dtype == "f2" else z[k] for k in z.files}
        s.names = [str(k) for k in s.z["names"]]; s.minus = dict(s.z["minus"].tolist()); s.minus.update({k: "oro" for k in ("oro5", "oro15", "oro41", "oromax", "oromin") if k in s.names}); s.root = set(s.z["root"].tolist())
        s.nets = [[(s.z[f"W{a}_{b}"], s.z[f"b{a}_{b}"]) for b in range(9) if f"W{a}_{b}" in s.z] for a in range(9) if f"W{a}_0" in s.z]
    def __call__(s, F, step=2500):
        n = len(F[s.names[0]]); o = blas(1)
        try:
            if not n: return np.zeros((0, len(s.nets[0][-1][1])))
            with ThreadPoolExecutor(2) as T: return np.concatenate(list(T.map(lambda i: s.part(F, slice(i, i + step)), range(0, n, step))))      # two workers on four cores: two threads each
        finally: o and blas(o)
    def part(s, F, j):
        X = np.stack([(lambda v: np.sqrt(np.maximum(v, 0)) if i in s.root else v - F[s.minus[k]][j] if k in s.minus else v)(F[k][j]) for i, k in enumerate(s.names)], 1).astype("f4"); hole = ~np.isfinite(X)
        X = np.clip((X - s.z["mu"]) / s.z["sd"], -6, 6); X[hole] = 0; X = np.concatenate([X, hole[:, s.z["holes"]].astype("f4")], 1) if s.z["holes"].size else X; out = 0
        for L in s.nets:
            h = X
            for W, b in L[:-1]: h = h @ W; h += b; np.maximum(h, .05 * h, out=h)
            h = h @ L[-1][0] + L[-1][1]; out = out + (1 / (1 + np.exp(-h)) if "odds" in s.z else h) / len(s.nets)
        return out * s.z["scale"]
# ---- snowfall: the steps before and after, and the odds of a big one
NEAR = ("px3", "wm3", "tm3", "gp", "asf", "tm925", "r_as", "eas")
def near(F, S, j):
    """Like hires_feat.near(), with all five models. S: the 24 hours' four steps {name: values}; j: which one F is."""
    nan = np.full(len(F["px3"]), np.nan, "f4"); Z = [np.nan_to_num(s["px3"]) for s in S]; r = lambda p, s: np.where(np.nan_to_num(p) > .5, s / np.maximum(p, .5), np.nan).astype("f4")
    for a, i in (("b_", j - 1), ("n_", j + 1)):
        for k in NEAR: F[a + k] = S[i][k] if 0 <= i < 4 else nan
    F["px24"] = sum(Z); F["px0"] = sum(Z[:j], 0 * Z[0]); F["g_r"] = np.where(np.nan_to_num(F["gp"]) > .5, F["gcs"], np.nan); F["a_r"] = r(F["ap"], F["asf"]); F["h_r"] = r(F["hp"], F["h_as"]); F["r_r"] = r(F["rp"], F["r_as"]); F["e_r"] = r(F["ep"], F["eas"])
    F["ga_r"] = np.fmax(F["g_r"], F["a_r"]); return F
def lean(ours, refs):
    """24 hours of snow (inches), up to 40% of the way to the REFS average where either has more than 2 in: our own average is too low for the big ones."""
    r = .4 * np.clip((np.maximum(ours, refs) - 2) / 4, 0, 1); return (1 - r) * ours + r * refs
LIGHT = ((27, 42, 57, 75), (5.5, 5.7, 5., 4.9))      # hours ahead, and the inches on our map that were as rare as 6 in really was: an average draws the big ones too light
def day(first, snowy, refs, e):
    """24 hours of snow (inches) ending at hour e. first: the 6-hour trees' total; snowy: what the trees trained on snowy days only say; refs: the REFS average (first where there is none).
    Half way to the snowy days' trees, 30% of the way to the REFS, then the big amounts are lifted so that 6 in shows up as often as it falls."""
    f = np.clip((first - 10) / 10, 0, 1); snowy = (1 - f) * snowy + f * np.maximum(snowy, first)      # trees can't go far past what they learned from: from 10 to 20 in they stop holding the biggest totals down
    r = lambda a, b: np.clip((np.maximum(a, b) - 1.5) / 2, 0, 1); k = .5 * r(first, snowy); v = (1 - k) * first + k * snowy; k = .3 * r(v, refs); v = (1 - k) * v + k * refs
    u = np.interp(e, *LIGHT); return v + (6 - u) * np.clip((v / u - .6) / .4, 0, 2)
def foot(v, second):
    """24 hours of snow (inches), as a factor on ours: from 7 to 12 in (ours or the second snowiest model's, second) 30% of the way up to that model. 12 in was drawn on .59 of the area where
    it fell. 2,350 reports of 12 in, storms left out, before / now: overlap .279 / .315 (fall 2026 alone .090 / .130), 6 and 8 in and the average miss the same. PROJECT_NOTES.md, "A foot of snow"."""
    f = np.clip((np.maximum(v, second) - 7) / 5, 0, 1); return np.where(v > .1, 1 + .3 * f * np.maximum(second - v, 0) / np.maximum(v, .1), 1)
DRY = (0, 3, 7, 12, 20, 30, 45), np.array([(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), (0.5, 0.5, 0.5, 0.5, 0.6, 0.6, 0.5, 0.5), (0.8, 0.5, 0.3, 0.8, 1.4, 1.6, 1.0, 0.6), (1.0, 0.6, 0.3, 1.1, 2.0, 2.4, 1.1, 0.5), (1.1, 0.7, 0.4, 1.3, 2.2, 2.6, 1.4, 0.8), (1.1, 0.9, 0.8, 1.2, 1.6, 1.8, 1.6, 1.3)])      # F below the dew point we'd give, by how far it is under the temperature (F) and the sun's time (0, 3, ... 21)
def drier(t, d, hour, where, land):
    """Dew points run too high in dry air, most around midday: our trees learned from NOAA's analysis, which has the same flaw against the airports' own reports. Four fifths
    of the typical gap comes off. 126,000 forecasts of three seasons; learned on earlier dates only, 99,245 forecasts: average miss 6% smaller, 13% from 10 AM to 6 PM. PROJECT_NOTES.md, "Dew points in dry air"."""
    k, T = DRY; a = np.interp(np.nan_to_num(t - d) * 1.8, k, np.arange(len(k))); i = np.minimum(a.astype(int), len(k) - 2); a = a - i; h = ((hour + where.lon / 15) % 24) / 3; j = h.astype(int) % 8; h = h - np.floor(h); e = (j + 1) % 8
    return (((1 - a) * ((1 - h) * T[i, j] + h * T[i, e]) + a * ((1 - h) * T[i + 1, j] + h * T[i + 1, e])) * np.clip(land, 0, 1) / 1.8).astype("f4")
def windy(where, land):
    """Places whose wind we miss the same way run after run, in m/s: our average miss against NOAA's analysis around each place (within about 25 km, held back where there are few),
    423,000 forecasts for 89 days of fall 2026. Dates left out: 1.4% smaller miss at the airports' own reports. Gusts did not gain there. PROJECT_NOTES.md, "Places that always run too windy"."""
    from scipy.ndimage import map_coordinates
    with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "hr-windmap.npz")) as z: return (map_coordinates(z["ws"] / 100, ((where.lat - z["lat0"]) / z["step"], (where.lon - z["lon0"]) / z["step"]), order=1, mode="constant") * np.clip(land, 0, 1)).astype("f4")
PRESSURE = {True: ((.29, .67), (.22, .74)), False: ((.6, 0), (.6, 0))}      # with the Euro AI or without: how much of the GFS and the Euro AI, to hour 48 and after
def pressure(run, h, base, where, ai):
    """What to add to the 2-mile model's sea level pressure (Pa): its wide pattern moves to the GFS's and the Euro AI's, its own detail stays. None when they can't be read.
    1,129 airports, 43 runs since October 4 2026, average miss before / now (mb): day 1 .94 / .61, day 2 1.37 / .70, days 3 and 4 1.88 / 1.03; above 2,000 ft 2.6 / 1.6."""
    try:
        from scipy.ndimage import map_coordinates, uniform_filter
        import more as wide, feeds
        own = uniform_filter(base.reshape(where.shape), 15, mode="nearest").ravel(); o = 0
        for m, w in zip(("gfs", "aifs"), PRESSURE[ai][h > 48]):
            if not w: continue
            f = (wide.ncep(feeds.gfs_url(run, h), h, feeds.crop, only=("msl",)) if m == "gfs" else wide.ecmwf(run, h, feeds.DET[m], "fc", only=("msl",)))["msl"][feeds.IN]
            o = o + w * (map_coordinates(f, ((52 - where.lat) * 4, (where.lon + 128) * 4), order=1, mode="nearest") - own)
        if not np.isfinite(o).all() or abs(o).max() > 6000: raise ValueError("gaps or a jump")
        return o.astype("f4")
    except Exception as e: print("  pressure stays the 2-mile model's at hour", h, type(e).__name__, str(e)[:100], flush=True)
def between(D, h):
    """The same at any hour, between the nearest two of {hour: what to add}."""
    a = max((x for x in D if x <= h), default=None); b = min((x for x in D if x >= h), default=None)
    if a is None or b is None or a == b: return 0 if a is None and b is None else D[b if a is None else a]
    return D[a] + (h - a) / (b - a) * (D[b] - D[a])
def spot(v, q):
    """The share of the map's 6 hours of precipitation v (mm) that one place should expect. The map draws heavy rain as strong and as wide as it really falls, but where exactly is
    never sure, so at one place it ran too heavy. From 2 mm up (fully from 6) half of the way to the trees' own q, above 20 mm up to .8 of it. 219,532 cases since October 2026 left
    out, at one place: miss 3 / 4 / 5% smaller on day 1 / day 2 / days 3 and 4, in every resampled spell."""
    k = np.clip((v - 2) / 4, 0, 1) * .5 + np.clip((v - 20) / 20, 0, 1) * .3; return (1 - k * np.maximum(v - q, 0) / np.maximum(v, 1e-3)).astype("f2")
def downpours(q, parts, lon):
    """6 hours of precipitation (mm): where ours or the second largest model has an inch or so, half way up to the average of the two largest models. An average of forecasts keeps too little
    of a downpour: 2 in fell on twice the area we drew. 592 reports of 2 in, storms left out, before / now: overlap 1 in .241 / .243, 1.5 in .143 / .147, 2 in .075 / .082, average miss the
    same. East of the Rockies only, no gain in the West. PROJECT_NOTES.md, "Downpours"."""
    if len(parts) < 2: return q
    t = np.sort(np.nan_to_num(parts), 0)[-2:]; f = np.clip((np.maximum(q, t[0]) - 20) / 20, 0, 1) * np.clip((lon + 103) / 6, 0, 1)
    return q + .5 * f * np.maximum(t.mean(0) - q, 0)
def gauged(q, where, when):
    """6 hours of precipitation (mm), less of it between Denver, Wyoming and western Nebraska: NOAA's map our trees learned from runs about 50% too wet there against 1.2 million rain gauge
    readings (airports' own gauges: 40%). Up to 30% off light amounts, nothing from 0.2 in up, mid-September to mid-March (in summer our total is right). Dates and gauges left out,
    188,572 readings: total 1.20 / 1.08 times what fell, average miss 6% smaller, 0.1 in overlap .519 / .532. PROJECT_NOTES.md, "Too wet near Denver"."""
    d = when.timetuple().tm_yday; s = float(np.clip(max((d - 227) / 30, (105 - d) / 30), 0, 1))
    if not s: return q
    from scipy.ndimage import map_coordinates
    with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "hr-gauge.npz")) as z: m = map_coordinates(z["m"] / 250., ((where.lat - z["lat0"]) / z["step"], (where.lon - z["lon0"]) / z["step"]), order=1, mode="constant")
    return (q * (1 - .3 * s * m * np.clip((.2 - q / 25.4) / .15, 0, 1))).astype("f4")
def dust(v, low, lon):
    """24 hours of snow (inches) with less dusting: an average of many forecasts lays a little snow on far too much of the map. A tenth of an inch off up to a quarter inch, nothing from half an
    inch up. In western valleys (low: meters below the land around) a tenth off any amount. 475,645 measured days of two winters, before / now: 0.1 in on 1.29 / 1.14 times the area where it fell,
    overlap .726 / .750, miss 2% smaller; western valleys' total 1.19 / 1.08 times what fell, miss 6% smaller. PROJECT_NOTES.md, "Less dusting"."""
    return np.maximum(v - .1 * np.maximum(np.clip((.5 - v) / .25, 0, 1), np.clip((low - 150) / 50, 0, 1) * np.clip((-101 - lon) / 2, 0, 1)), 0)
SUM = tuple(dict.fromkeys((*feat.SUM, *NEAR, "pm3", "rp", "ep", "esas", "qasnow0.025", "qasnow0.076", "qasnow0.152")))
def odds(g, ours, oro, v41, lead, have):
    """What the odds of 3, 6 and 12 inches in 24 hours are worked out from. g(name) -> (spots, 4 steps)."""
    s = lambda k: np.nan_to_num(g(k)); gone = lambda k: ~np.isfinite(g(k)).any(1); F = feat.odds(g, ours, oro, v41, lead, have)
    for n, k in (("rr", "r_as"), ("er", "eas"), ("ers", "esas")): F[n] = np.where(gone(k), np.nan, s(k).sum(1) / 25.4)
    for k in ("px3", "pm3", "rp", "ep"): F[k] = s(k).sum(1)
    for k in ("qasnow0.025", "qasnow0.076", "qasnow0.152"): F[k + "x"] = np.where(gone(k), np.nan, s(k).max(1)); F[k + "s"] = np.where(gone(k), np.nan, s(k).sum(1))
    W = s("px3") + 1e-3
    for k in ("wm3", "tm3"): F[k] = (s(k) * W).sum(1) / W.sum(1)
    M = np.stack([F["hr"], F["gf"], F["ai"], F["rr"], F["er"]]); F["mx"] = np.nanmax(M, 0); F["mn"] = np.nanmin(M, 0); F["md"] = np.nanmean(M, 0); return out(F)
TYPE = dict(hgre=np.array([[0.002, 0.793, -0.163, -0.325, -0.200, 0.169, -0.091, -0.018, -0.058, -0.121, 0.059], [-0.386, -0.206, 0.509, -0.177, -0.249, -0.038, 0.233, -0.084, -0.076, -0.031, -0.004], [0.005, -0.287, -0.093, 0.499, -0.185, -0.078, -0.049, 0.464, -0.204, 0.098, -0.032], [0.380, -0.300, -0.253, 0.003, 0.633, -0.054, -0.094, -0.362, 0.339, 0.055, -0.024]], "f4"),
            hgrea=np.array([[-0.067, 0.850, -0.232, -0.287, -0.203, 0.110, -0.029, -0.032, -0.080, -0.133, 0.073], [-0.398, -0.207, 0.583, -0.176, -0.236, -0.026, 0.194, -0.082, -0.100, -0.020, 0.009], [0.077, -0.247, -0.110, 0.513, -0.191, -0.088, -0.019, 0.442, -0.195, 0.089, -0.023], [0.387, -0.396, -0.242, -0.049, 0.630, 0.004, -0.145, -0.328, 0.374, 0.064, -0.059]], "f4"))
def types(T, N, t, set_):
    """Chances of rain, snow, freezing rain and sleet from the trees' (T) and the precipitation type network's (N, icenet.py), both (points, 4), and the models' average
    2 m temperature t (C). TYPE learned when to trust which: a constant, the logs of both, the temperature. Divided by the weights kind() puts on ice."""
    a = [np.log(np.clip(x / x.sum(1, keepdims=True), 1e-4, 1)) for x in (T, N)]; t = np.clip(t, -8, 8)[:, None]; z = np.concatenate([np.ones_like(t), *a, t, t * t / 8], 1) @ TYPE[set_].T
    p = np.exp(z - z.max(1, keepdims=True)); p = p / p.sum(1, keepdims=True) / [1, 1, 1.5, 1.5]; return p / p.sum(1, keepdims=True)
AWS = "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"; MEM = 25
ICE = "ifz", "ipl"      # the trees for the chance of freezing rain (or drizzle) and of sleet in 6 hours, hr-ifz-* and hr-ipl-*
DAY = {"ifz": (-.892, .034, .813), "ipl": (.126, .6, .465)}; EVEN = {"ifz": ((0, .25, .4, .6, .75, 1), (0, .25, .345, .47, .68, .9)), "ipl": ((0, .15, .25, .4, .6, 1), (0, .14, .28, .44, .6, .65))}
def ice(k, P, lon):
    """The chance of any freezing rain, or of any sleet, in 24 hours from the chances in its four 6-hour steps (P: steps, points). Learned at the airports that can report
    it, two winters, dates left out: PROJECT_NOTES.md, "Chance of freezing rain and of sleet". Sleet only east of 103 W: some airports farther west call small snow pellets sleet."""
    lg = lambda p: np.log(np.clip(p, 1e-4, .9999) / (1 - np.clip(p, 1e-4, .9999))); P = np.nan_to_num(P); a, b, c = DAY[k]; q = 1 / (1 + np.exp(-(a + b * lg(1 - np.prod(1 - P, 0)) + c * lg(P.max(0))))); q = np.where(P.max(0) <= 0, 0, np.interp(q, *EVEN[k])); return np.where((k == "ipl") & (lon < -103), np.nan, q).astype("f4")
def often(u, rng=None, tries=30):
    """Amazon's copy of the Euro turns down two in three requests, whatever the pace, and takes the next one a second later. None: the file isn't out."""
    for k in range(tries):
        try: return load(u, rng, tries=1)
        except OSError:
            if k == tries - 1: raise
def members(run, last, folder, wait=270):
    """Snow of 25 Euro AI ensemble members since the run's start, every 6 hours, on the quarter-degree map. Amazon's copy is out about 5 h 50 after the run time, the other 5 minutes to 2 hours
    later, so a run that gets here first waits up to four and a half minutes (00Z Jan 2 2027: the last hours came after 3 min 50). Returns how many hours came."""
    def one(h):
        g = ec_url(run, h, "aifs-ens", "pf"); U = [g.replace(feeds.EC, AWS), g]; f = f"{folder}/ens{h}.npy"
        for u in U:
            try:
                ix = often(u + ".index"); L = sorted((int(q["number"]), q["_offset"], q["_length"]) for q in map(json.loads, ix.decode().strip().split("\n")) if q["param"] == "sf" and int(q["number"]) <= MEM) if ix else []
                if len(L) < MEM: continue
                with ThreadPoolExecutor(4) as T: A = np.stack(list(T.map(lambda q: feeds.crop(often(u + ".grib2", (q[1], q[1] + q[2] - 1))), L)))
                np.save(f, A.astype("f4")); return 1
            except Exception as e: print("  Euro AI ensemble hour", h, type(e).__name__, str(e)[:80], flush=True)
        return 0
    end = time.time() + wait
    while not feeds.there([ec_url(run, last, "aifs-ens", "pf").replace(feeds.EC, AWS) + ".index"]) and not feeds.there([ec_url(run, last, "aifs-ens", "pf") + ".index"]):
        if time.time() > end: return 0
        time.sleep(15)
    with ThreadPoolExecutor(4) as T: return sum(T.map(one, range(6, last + 1, 6)))
def ensemble(folder, e, lat, lon):
    """What the members say for the 24 hours ending at e, at some points: average, largest, 1 in 5, spread (inches, 10 to 1) and the share with 1, 3 and 6 inches. None without the files."""
    f = lambda h: f"{folder}/ens{h}.npy"
    if not all(os.path.exists(f(h)) for h in {e, max(e - 24, 0) or e}): return None
    A = np.load(f(e)); A = np.maximum(A - np.load(f(e - 24)), 0) if e > 24 else np.maximum(A, 0); A = A / 2.54
    y = np.clip((feeds.LAT[0] - lat) * 4, 0, len(feeds.LAT) - 1.001); x = np.clip((lon - feeds.LON[0]) * 4, 0, len(feeds.LON) - 1.001); i, j = y.astype(int), x.astype(int); a, c = (y - i).astype("f4"), (x - j).astype("f4"); O = []
    for s in range(0, len(lat), 200000):
        k = slice(s, s + 200000); I, J, p, q = i[k], j[k], a[k], c[k]; M = np.sort(A[:, I, J] * (1 - p) * (1 - q) + A[:, I + 1, J] * p * (1 - q) + A[:, I, J + 1] * (1 - p) * q + A[:, I + 1, J + 1] * p * q, 0)
        O.append(np.stack([M.mean(0), M[-1], M[int(len(M) * .8)], M.std(0), (M >= 1).mean(0), (M >= 3).mean(0), (M >= 6).mean(0)]))
    return dict(zip(("aem", "aex", "ae80", "aes", "ae1", "ae3", "ae6"), np.concatenate(O, 1).astype("f4"))) if O else None
