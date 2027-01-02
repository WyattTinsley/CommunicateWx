"""Part "ens" of side.py: more maps of our ensemble, from the members the full run has on disk (run.Job.ens, maps.member_totals): ranges, chances, 5-day averages.
Wind, storm fuel, jet, moisture and clouds come from the 30 GFS members (ours don't carry them); the wind members are moved so that their middle is our own wind map."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import numpy as np
import feeds, sidemaps
from feeds import LAT, LON
WET = .254                                                       # mm in 6 hours: what an airport would measure
def gefs(run, h):
    """{"u", "v", "cape": (members, lat, lon)} and {"ju", "jv", "pw", "cl"}: the average of all of them."""
    def some(n, want):
        u = feeds.gefs_url(run, h, 1).replace("gep01", n); L = [x.split(":") for x in feeds.get(u + ".idx").decode().strip().split("\n")]; o = {}
        for k, (v, l) in want.items():
            a = next(i for i, x in enumerate(L) if x[3] == v and x[4] == l); o[k] = feeds.half(feeds.get(u, (int(L[a][1]), int(L[a + 1][1]) - 1 if a + 1 < len(L) else int(L[a][1]) + 2000000)))
        return o
    def one(n):
        for _ in range(2):
            try: return some(f"gep{n:02d}", {"u": ("UGRD", "10 m above ground"), "v": ("VGRD", "10 m above ground"), "cape": ("CAPE", "180-0 mb above ground")})
            except Exception as e: bad = type(e).__name__
        print("  member", n, h, bad, flush=True)
    with ThreadPoolExecutor(10) as P: a = P.submit(some, "geavg", {"ju": ("UGRD", "250 mb"), "jv": ("VGRD", "250 mb"), "pw": ("PWAT", "entire atmosphere (considered as a single layer)"), "cl": ("TCDC", "entire atmosphere")}); M = [m for m in P.map(one, range(1, 31)) if m]
    if len(M) < 20: raise RuntimeError(f"only {len(M)} GFS members")
    return {k: np.stack([m[k] for m in M]) for k in ("u", "v", "cape")}, a.result()
def matched(x):
    """Probability-matched mean: the average's pattern with the members' own amounts (Ebert 2001), so that heavy rain isn't washed out."""
    n = len(x); m = x.mean(0); a = np.sort(x.ravel())[::-1][n // 2::n]; r = np.empty(m.size, "f4"); r[np.argsort(-m.ravel(), kind="stable")] = a[:m.size]; return r.reshape(m.shape)
def normal7(day):
    """Normal precipitation (mm) of the 7 days around a day of the year: ERA5 1990 to 2019, data/rainnorm.npz."""
    from scipy.interpolate import RegularGridInterpolator as RGI
    with np.load(Path(__file__).parent / "data" / "rainnorm.npz") as q: z = {k: q[k] for k in q.files}
    n = len(z["day"]); i = int(np.searchsorted(z["day"], day, "right")) - 1; a, b = z["day"][i], z["day"][(i + 1) % n] + (365 if i + 1 == n else 0); w = min((day - a) / (b - a), 1.)
    return RGI((z["lat"], z["lon"]), (1 - w) * (z["q7"][i] / 20.) ** 2 + w * (z["q7"][(i + 1) % n] / 20.) ** 2)(np.stack(np.meshgrid(LAT, LON, indexing="ij"), -1))
def members(J, h):
    """The maps that our own members make."""
    from maps import sm
    import model
    o, ok = J.ens(h); t2, t8, pr = (o[k][ok] for k in ("t2", "t85", "pr")); F = (t2 - 273.15) * 1.8 + 32; say = lambda hit: sm(100 * hit.mean(0).astype("f4"), 3); R = {}
    R["t2p10"], R["t2p90"] = np.percentile(F, [10, 90], axis=0); R.update(p_frz=say(F <= 32), p_zero=say(F <= 0), p_hot=say(F >= 90)); s, ice = model.kind(t2, t8); wet = pr >= WET; R.update(p_tys=say(s & wet), p_tyi=say(ice & wet), p_tyr=say(~s & ~ice & wet))
    tot = lambda f: np.load(f"{J.dir}/d/tot{f}.npz"); before = lambda k, f: tot(f)[k][ok].astype("f4") if f else 0
    if h >= 24:
        z = tot(h); q = np.maximum(z["q"][ok].astype("f4") - before("q", h - 24), 0) / 25.4; n = np.maximum(z["n"][ok].astype("f4") - before("n", h - 24), 0) / 2.54
        R["q24p10"], R["q24p50"], R["q24p90"] = np.percentile(q, [10, 50, 90], axis=0); R["snop10"], R["snop50"], R["snop90"] = np.percentile(n, [10, 50, 90], axis=0); R["snomax"] = n.max(0); R["q24pmm"] = matched(q); R["snopmm"] = matched(n)
        R.update({f"p_q{k}": say(q >= v) for k, v in (("05", .5), ("1", 1), ("2", 2))}, **{f"p_sn{k}": say(n >= k) for k in (1, 3, 6, 12)})
    if h >= 168 and h % 24 == 0: R["q7an"] = ((tot(h)["q"][ok].astype("f4") - before("q", h - 168)).mean(0) - normal7(min((J.run + timedelta(hours=h - 84)).timetuple().tm_yday, 365))) / 25.4
    return R
def others(J, h, ours):
    from maps import sm
    M, A = gefs(J.run, h); w = np.hypot(M["u"], M["v"]); say = lambda hit: sm(100 * hit.mean(0).astype("f4"), 3)
    if ours is not None: w = np.maximum(w - w.mean(0) + ours, 0)
    return dict(p_w25=say(w * 2.23694 >= 25), p_c500=say(M["cape"] >= 500), ej250=np.hypot(A["ju"], A["jv"]) * 1.94384, epw=A["pw"] / 25.4, ecl=np.clip(A["cl"], 0, 100)), {"w_uej": A["ju"] * 1.94384, "w_vej": A["jv"] * 1.94384}
def _one(h):
    import grids, more
    J, E = _S; R, W = {}, {}; up = lambda v: np.asarray(v, "f8") if LAT[0] > LAT[-1] else np.asarray(v, "f8")[::-1]; la = np.sort(LAT)[::-1]
    try: R.update(members(J, h))
    except Exception as e: print("  ensemble hour", h, "members:", type(e).__name__, str(e)[:150], flush=True)
    try: m = more.final(h); u = m.get("u10"); r, W = others(J, h, None if u is None else np.hypot(u, m["v10"])); R.update(r)
    except Exception as e: print("  ensemble hour", h, "wind and the rest:", type(e).__name__, str(e)[:150], flush=True)
    if h >= 120 and h % 12 == 0:                                            # the 5 days that end here, from the anomaly maps the ensemble has online
        try:
          for k, g in (("z5d", "x_z500_anom"), ("t85d", "x_t850_anom"), ("msl5d", "x_mslp_anom")):
            H = range(h - 114, h + 1, 6)
            if all(E.has(x, g) for x in H): v = [E.read(x, g) for x in H]; a = np.mean([x[0][0][0] for x in v], 0); s = sidemaps.step(k); W["x_" + k] = grids.pack(a, v[0][2], v[0][1], -32000 * s, s)
            for x in list(E.got): x < h - 126 and E.got.pop(x)
        except Exception as e: print("  ensemble hour", h, "5 day averages:", type(e).__name__, str(e)[:150], flush=True)
    F = {}
    for k, v in R.items(): s = sidemaps.step(k); F["x_" + k] = grids.pack(up(v), LON, la, -32000 * s if np.nanmin(v) < 0 else 0, s)
    for k, v in W.items(): F[k] = v if isinstance(v, bytes) else grids.pack(up(v), LON, la, -250, .5)
    return h, F
def whole_run(st, J, stage):
    """In the full run itself, because only it has the members."""
    import side
    from multiprocessing import get_context
    global _S; b = time.time(); _S = J, side.Online(st, "cwxaiens", J.run)
    with get_context("fork").Pool(4, lambda: _S[1].fresh(), maxtasksperchild=8) as P: H = {h: o for h, o in P.imap_unordered(_one, J.hours, chunksize=1) if o}
    print(f"more ensemble maps made, {len(H)} hours, {time.time() - b:.0f} s", flush=True); side.put(st, "ens", "cwxaiens", J.run, H, sidemaps.page("ens", lambda k: ["x_" + k] + (["w_uej", "w_vej"] if k == "ej250" else [])), stage)
