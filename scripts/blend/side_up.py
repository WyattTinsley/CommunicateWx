"""Part "up" of side.py: maps of the layers between the ones our 16-day run makes itself. Its own numbers come from its maps; the layers between are the GFS's,
moved by how far the two are apart at the levels both have (925, 850, 700, 500 and 250 mb and the ground), so a front or low sits where our maps have it.
Each hour reads about 115 single fields of the GFS file. What was checked: PROJECT_NOTES.md, "Maps from the layers in between"."""
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import gaussian_filter
from derive import theta_e, wet_bulb, es
import feeds, sidemaps

PL = [1000, 975, 950, 925, 900, 850, 800, 750, 700, 650, 600, 550, 500, 450, 400, 350, 300, 250, 200, 150, 100]; AT = {p: i for i, p in enumerate(PL)}
KT, G, KA = 1 / 1.94384, 9.80665, 287.05 / 1005; PV = "PV=2e-06 (Km^2/kg/s) surface"
ONE = {"t2": ("TMP", "2 m above ground"), "d2": ("DPT", "2 m above ground"), "u10": ("UGRD", "10 m above ground"), "v10": ("VGRD", "10 m above ground"), "ps": ("PRES", "surface"), "zs": ("HGT", "surface"),
       "lc": ("LCDC", "low cloud layer"), "mc": ("MCDC", "middle cloud layer"), "hc": ("HCDC", "high cloud layer"), "soil": ("SOILW", "0-0.1 m below ground")}
def read(run, h, lat, lon):
    u = feeds.gfs_url(run, h); W = {**ONE, **{f"{k}{p}": (n, f"{p} mb") for p in PL for k, n in (("t", "TMP"), ("r", "RH"), ("u", "UGRD"), ("v", "VGRD"), ("z", "HGT"), ("w", "VVEL")) if k != "w" or 300 <= p <= 925}}
    L = [x.split(":") for x in feeds.get(u + ".idx").decode().strip().split("\n")]; i, j = np.rint((90 - lat) * 4).astype(int), np.rint((lon % 360) * 4).astype(int) % 1440
    def one(a):
        k, (n, l) = a; m = [x for x, r in enumerate(L) if r[3] == n and r[4] == l and r[5] == f"{h} hour fcst"]
        if not m: m = [x for x, r in enumerate(L) if r[3] == n and r[4] == l]                # clouds come as averages in some hours
        b = feeds.get(u, (int(L[m[0]][1]), int(L[m[0] + 1][1]) - 1)); return k, b
    with ThreadPoolExecutor(12) as P: B = list(P.map(one, W.items()))
    o = {}
    for k, b in B: v, l0 = feeds.values(b); o[k] = np.where(v > 9e19, np.nan, v)[np.ix_(i, (j - round(l0 * 4)) % 1440)].astype("f4")
    return o

def sm(a, s): return gaussian_filter(np.asarray(a, "f8"), s, mode="nearest")
def grad(A, lat, lon):
    r = 6.371e6; return np.gradient(A, np.radians(lon), axis=-1) / (r * np.cos(np.radians(lat))[:, None]), np.gradient(A, np.radians(lat), axis=-2) / r
def moved(F, D):
    """F (levels first) moved by D [(mb, difference)], in between and below by straight lines in the logarithm of pressure. None: no difference known."""
    D = sorted((p, d) for p, d in D if d is not None); L = np.log([p for p, _ in D]); X = [d for _, d in D]; o = F.copy()
    for i, p in enumerate(PL): x = np.log(p); j = int(np.clip(np.searchsorted(L, x) - 1, 0, len(L) - 2)); w = float(np.clip((x - L[j]) / (L[j + 1] - L[j]), 0, 1)); o[i] += X[j] * (1 - w) + X[j + 1] * w
    return o
def dew(T, rh): x = np.log(es(T) * np.clip(rh, 1, 100) / 100 / 6.112); return 243.5 * x / (17.67 - x) + 273.15
def warm_at(p, the):
    """Temperature (K) of rising, saturated air with this theta-e at pressure p."""
    a, b = np.full(the.shape, 180.), np.full(the.shape, 340.)
    for _ in range(20): m = (a + b) / 2; w = theta_e(p, m, m - 1e-3) > the; b = np.where(w, m, b); a = np.where(w, a, m)
    return (a + b) / 2
def at_height(Z, F, z):
    """F at z m above the ground. Z: each level's height above the ground, always rising."""
    i = np.clip((Z <= z).sum(0) - 1, 0, len(Z) - 2)[None]; (za, zb), (a, b) = (([np.take_along_axis(X, i + j, 0)[0] for j in (0, 1)]) for X in (Z, F)); return a + (b - a) * np.clip((z - za) / np.maximum(zb - za, 1), 0, 1)
def frontogenesis(T, u, v, p, lat, lon):
    """K per 100 km in 3 hours (Petterssen), of slightly smoothed fields."""
    a, u, v = (sm(x, 2) for x in (T * (1000 / p) ** KA, u, v)); ax, ay = grad(a, lat, lon); ux, uy = grad(u, lat, lon); vx, vy = grad(v, lat, lon)
    return (-ax * (ux * ax + vx * ay) - ay * (uy * ax + vy * ay)) / np.maximum(np.hypot(ax, ay), 1e-12) * 1e5 * 10800
def vorticity(T, U, V, lat, lon):
    """Potential vorticity (PVU) on the pressure levels, and potential temperature."""
    p = np.array(PL) * 100.; th = T * (1000 / np.array(PL)[:, None, None]) ** KA; a, u, v = (np.stack([sm(x, 1.5) for x in F]) for F in (th, U, V)); c = np.cos(np.radians(lat))[:, None]
    z = grad(v, lat, lon)[0] - grad(u * c, lat, lon)[1] / c + 2 * 7.292e-5 * np.sin(np.radians(lat))[:, None]; ax, ay = grad(a, lat, lon); at, ut, vt = (np.gradient(F, p, axis=0) for F in (a, u, v)); return -G * (z * at - vt * ax + ut * ay) * 1e6, th
def crossing(hit, F, X):
    """The fields X where hit() first holds, coming down from the top: hit(i) gives (is it between level i and i - 1, how far down from i)."""
    done = np.zeros(F.shape[1:], bool); o = [np.full(F.shape[1:], np.nan) for _ in X]
    for i in range(len(PL) - 1, 0, -1):
        c, w = hit(i); c = c & ~done; done |= c
        for k, x in enumerate(X): o[k] = np.where(c, x[i] * (1 - w) + x[i - 1] * w, o[k])
    return o, done

def build(g, C, lat, lon):
    """g: the GFS's fields, C: our run's own (K, m/s, m; None where it has none at this hour). Returns ({map: values in its units}, {name: (u, v) in m/s}, {name: heights in dam})."""
    from accum import kuchera
    S = lambda c: np.stack([g[f"{c}{p}"] for p in PL]).astype("f8"); T, RH, U, V, Z = map(S, "truvz"); ps, zs = g["ps"] / 100., g["zs"].astype("f8"); L = lambda F, p: F[AT[p]]; d = lambda a, b: None if a is None else a - b; nil = 0 * ps
    t2, u10, v10 = C["t2"], C["u10"], C["v10"]; d2 = np.minimum(C["d2"], t2 - .01); t9 = d(C["t925"], L(T, 925))
    T = moved(T, [(1000, t9), (925, t9), (850, d(C["t850"], L(T, 850))), (700, nil), (100, nil)]); W = {"U": U, "V": V}
    for n, k, s in (("U", "u", u10 - g["u10"]), ("V", "v", v10 - g["v10"])): W[n] = moved(W[n], [(1000, s)] + [(p, d(C[f"{k}{p}"], L(W[n], p))) for p in (850, 700, 500, 250)] + [(100, nil)])
    U, V = W["U"], W["V"]; z8 = d(C["z850"], L(Z, 850)); Z = moved(Z, [(1000, z8), (850, z8), (700, d(C["z700"], L(Z, 700))), (500, d(C["z500"], L(Z, 500))), (100, nil)])
    pw = np.array(PL, "f8")[:, None, None]; Td = dew(T, RH); up = Z > zs + 10; real = lambda F, p: np.where(p < ps, F, np.nan); o, wind, high = {}, {}, {}
    o["soilw"] = np.where(g["soil"] <= 1, g["soil"] * 100, np.nan)                           # water comes as 9999
    warm = np.where(up, T, -1e9); o["tmaxc"] = np.maximum(np.where(pw >= 500, warm, -1e9).max(0), t2) - 273.15
    low = np.maximum(np.where(pw >= 700, warm, -1e9).max(0), np.where(ps < 925, t2, -1e9)); o["kratio"] = np.where(o["tmaxc"] < 1.5, np.clip(kuchera(np.where(low < 0, t2, low)), 0, 30), np.nan)
    Tg, Zg = np.where(up, T, t2), np.maximum(Z, zs); fz = np.where(t2 > 273.15, np.nan, zs); done = np.isfinite(fz); below, zb = t2, zs       # the lowest height where it drops under freezing
    for i in range(len(PL)): c = ~done & up[i] & (below > 273.15) & (T[i] <= 273.15); fz = np.where(c, zb + (Z[i] - zb) * (below - 273.15) / np.maximum(below - T[i], .01), fz); done |= c; below, zb = np.where(up[i], T[i], below), np.where(up[i], Z[i], zb)
    o["frzl"] = fz * 3.28084
    w = np.stack([g[f"w{p}"] if f"w{p}" in g else nil for p in PL]); o["dgzw"] = np.where((T > 255.15) & (T < 261.15) & up & (RH > 80), -w * 10, 0).max(0)
    zz = np.maximum(Z - zs, 10.) + np.arange(len(PL))[:, None, None] * 1e-3; lay = up & (Z - zs < 2000); n = lay.sum(0).clip(1); r2, s2 = np.where(lay, RH, 0).sum(0) / n, np.where(lay, np.hypot(U, V), 0).sum(0) / n; the = theta_e(pw, T, Td); ground = theta_e(ps, t2, d2); rise = at_height(zz, the, 2000) - ground
    o["sqp"] = np.where((r2 >= 60) & (rise < 4) & (wet_bulb(ps, t2, d2) < 274.15), (r2 - 60) / 15 * (4 - rise) / 4 * s2 / 9, 0)       # Banacos and others 2014
    for a, b in (("lcc", "lc"), ("mcc", "mc"), ("hcc", "hc")): o[a] = np.clip(g[b], 0, 100) if C["cloud"] is None else np.minimum(np.clip(g[b], 0, 100), np.maximum(C["cloud"], 0))      # no layer has more than our whole sky
    for p in (200, 300, 925): o[f"wind{p}"] = real(np.hypot(L(U, p), L(V, p)) / KT, p); wind[str(p)] = (L(U, p), L(V, p)); high[f"n_z{p}"] = sm(L(Z, p), 3 if p == 925 else 1) / 10
    for p in (500, 700): o[f"t{p}n"] = real(L(T, p) - 273.15, p)
    for p in (925, 850, 700, 500, 300, 200): o[f"rh{p}"] = real(np.clip(L(RH, p), 0, 100), p)
    for p in (925, 850): o[f"td{p}"] = real(L(Td, p) - 273.15, p)
    for p in (850, 700, 500): o[f"omg{p}"] = real(-sm(g[f"w{p}"], 1) * 10, p)
    tx, ty = grad(sm(L(T, 700), 2), lat, lon); o["tadv700"] = np.where(ps > 710, -(sm(L(U, 700), 2) * tx + sm(L(V, 700), 2) * ty) * 3600, np.nan); o["fgen850"] = np.where(ps > 860, frontogenesis(L(T, 850), L(U, 850), L(V, 850), 850, lat, lon), np.nan)
    pv, th = vorticity(T, U, V, lat, lon); part = lambda a, b, x: np.clip((a - x) / np.where(np.abs(a - b) < 1e-6, 1e-6, a - b), 0, 1); lp = np.broadcast_to(np.log(pw), T.shape)
    (p2, t, u, v), got = crossing(lambda i: ((pv[i] >= 2) & (pv[i - 1] < 2) & (PL[i - 1] <= 700), part(pv[i], pv[i - 1], 2)), pv, (lp, th, U, V)); o["pv2p"] = np.where(got, np.exp(p2), 100); o["pv2t"] = np.where(got, t, th[-1]); wind["pv"] = (np.where(got, u, U[-1]), np.where(got, v, V[-1]))
    for x in (330, 300, 290):
        (q, a, u, v), _ = crossing(lambda i: ((th[i] >= x) & (th[i - 1] < x), part(th[i], th[i - 1], x)), th, (pv, lp, U, V)); wind[f"is{x}"] = (u, v); a = np.exp(a)                # not "300": that is the 300 mb wind
        if x == 330: o["pv330"] = q
        else: o[f"isen{x}"] = np.where(a < ps, a, np.nan)
    u, v = sm(L(U, 850), 2), sm(L(V, 850), 2); ux, uy = grad(u, lat, lon); vx, vy = grad(v, lat, lon); o["okubo"] = np.where(ps > 860, ((ux - vy) ** 2 + (vx + uy) ** 2 - (vx - uy) ** 2) * 1e10, np.nan)
    e = es(Td); q = np.where((pw < ps) & (pw >= 300), .622 * e / (pw - .378 * e), 0); dp = -np.gradient(np.array(PL) * 100.)[:, None, None]; u, v = (q * U * dp).sum(0) / G, (q * V * dp).sum(0) / G; o["ivt"] = np.hypot(u, v); wind["ivt"] = (u / 25, v / 25)
    k = [AT[p] for p in (200, 250, 300, 350, 400)]; c = np.cos(np.radians(lat))[:, None]; o["qdiv"] = (grad(sm(U[k].mean(0), 2), lat, lon)[0] + grad(sm(V[k].mean(0), 2) * c, lat, lon)[1] / c) * 1e5
    o["li"] = np.where(ps > 700, L(T, 500) - warm_at(500., ground), np.nan); o["lap03"] = (t2 - at_height(zz, Tg, 3000)) / 3
    if C["cape"] is not None:
        a = np.arctan2(L(V, 500), L(U, 500)) - np.arctan2(L(V, 850), L(U, 850)); o["cross"] = np.where((C["cape"] > 100) & (ps > 860), np.degrees(np.abs((a + np.pi) % (2 * np.pi) - np.pi)), np.nan)
        if C["srh3"] is not None: o["ehi3"] = C["cape"] * np.maximum(C["srh3"], 0) / 160000
    return o, wind, high

NEED = {"t2": ("a_t2m", 1 / 1.8, 255.372), "d2": ("x_d2m", 1 / 1.8, 255.372), "u10": ("i_u", .44704, 0), "v10": ("j_v", .44704, 0), "t925": ("x_t925", 1, 273.15), "t850": ("x_t850", 1, 273.15), "z850": ("m_z850", 10, 0), "z700": ("l_z700", 10, 0), "z500": ("h_z500", 10, 0),
        **{f"{k}{p}": (f"w_{k}{p}", KT, 0) for k in "uv" for p in (850, 700, 500, 250)}, "cloud": ("x_cloud", 1, 0), "cape": ("x_cape", 1, 0), "srh3": ("x_srh3", 1, 0)}
def hour(A, run, h):
    """{name of the numbers: file} for one hour. A: our run as it is online (side.Online)."""
    import grids
    C = {}
    for k, (g, a, b) in NEED.items(): C[k] = A.read(h, g)[0][0][0].astype("f8") * a + b if A.has(h, g) else None
    if any(C[k] is None for k in ("t2", "d2", "u10", "v10", "z500")): raise RuntimeError("our own maps of this hour are incomplete")
    _, lat, lon = A.read(h, "a_t2m"); o, wind, high = build(read(run, h, lat, lon), C, lat, lon); F = {}
    for k, v in o.items():
        if k.startswith("wind"): continue                                            # the page makes these from u and v
        s = sidemaps.step(k); F["x_" + k] = grids.pack(np.asarray(v, "f8"), lon, lat, -32000 * s if np.nanmin(v, initial=0) < 0 else 0, s)
    for k, (u, v) in wind.items(): F[f"w_u{k}"], F[f"w_v{k}"] = (grids.pack(np.nan_to_num(x) / KT, lon, lat, -250, .5) for x in (u, v))
    for k, v in high.items(): F[k] = grids.pack(v, lon, lat, 0, .2)
    return F

def names(k):
    """The files one map needs."""
    w = {"pv2p": "pv", "pv330": "is330", "isen290": "is290", "isen300": "is300", "ivt": "ivt"}.get(k) or (k[4:] if k.startswith("wind") else ""); n = ["x_" + k] if not k.startswith("wind") else []
    return n + [f"w_{c}{w}" for c in "uv" if w] + ([f"n_z{k[-3:]}"] if k[-3:] in ("200", "300", "925") else [])
def _one(h):
    import time
    for n in range(3):
        try: return h, hour(_A, _R, h)
        except Exception as e: print("  hour", h, "missed:", type(e).__name__, str(e)[:120], flush=True); time.sleep(5 * n)
    return h, None
def whole_run(run, prefix="", stage=""):
    import time, side
    from run import Store
    from multiprocessing import get_context
    global _A, _R
    b = time.time(); st = Store(prefix); _A, _R = side.Online(st, "cwxai", run), run; N = sorted(h for h in _A.h if h and h % 6 == 0 and _A.has(h, "h_z500"))
    if not N: return False
    with get_context("fork").Pool(4, maxtasksperchild=16) as P: H = {h: o for h, o in P.imap_unordered(_one, N, chunksize=1) if o}
    print(f"maps of the layers in between made, {len(H)} of {len(N)} hours, {time.time() - b:.0f} s", flush=True); H and side.put(st, "up", "cwxai", run, H, sidemaps.page("up", names), stage); return bool(H)
