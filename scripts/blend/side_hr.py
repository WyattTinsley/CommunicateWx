"""Part "hr" of side.py: the short range's high-detail maps. Storm and snow-on-the-ground fields come from NOAA's HRRR (hourly to 48), on our grid; radar with rain,
snow and ice, the strongest gust and the 0-1 km energy helicity index are made of our own numbers and go to hour 84.
T (from hires.make) also has s_g, every hour's gust (m/s)."""
import os, time
import numpy as np
import extra, feeds, sidemaps
W = {("SNOD", "surface"): "snod", ("SBT124", "top of atmosphere"): "simir", ("SBT123", "top of atmosphere"): "wvsat", ("CAPE", "0-3000 m above ground"): "cape3", ("RETOP", "cloud top"): "etop", ("VIL", "entire atmosphere"): "vil",
     ("LTNG", "entire atmosphere"): "ltg", ("MXUPHL", "3000-0 m above ground"): "uh3", ("MXUPHL", "5000-2000 m above ground"): "uh", ("HAIL", "surface"): "hail", ("MAXREF", "1000 m above ground"): "ref", ("MAXUVV", "100-1000 mb above ground"): "updraft", ("REFD", "263 K level"): "ref10"}
GOOD = {"snod": lambda v: v * 39.37, "simir": lambda v: v - 273.15, "wvsat": lambda v: v - 273.15, "etop": lambda v: np.where(v > 0, v, 0) * 3.28084 / 1000, "hail": lambda v: v * 39.37, "updraft": lambda v: v * 2.23694, "ref10": lambda v: np.clip(v, 0, None), "ref": lambda v: np.clip(v, 0, None)}
SO_FAR = {"uh": "uhrun", "hail": "hailrun", "ref": "refrun"}
def pack(k, v, kind=None):
    import grids
    s = sidemaps.step(k); v = np.asarray(v, "f4")[::-1]; return grids.pack(v, _S[2], _S[1][::-1], -32000 * s if np.nanmin(v, initial=0) < 0 else 0, s, kind)
def read(h):
    """{field: values on our grid, south first} of one HRRR hour."""
    w = _S[3]; u = extra.url("hrrr", _S[4], h); o = {}
    for k, b in _S[5](u, h, W if h else {("SNOD", "surface"): "snod"}, {}).items(): v = w.fine(b); o[k] = np.where(w.none, np.nan, GOOD.get(k, lambda x: x)(v)).reshape(w.shape).astype("f4")
    return o
def _hour(h):
    import side
    T, lat, lon, w, run, _, d = _S; o = {}; t = T[h]
    if h <= 48:
        for n in range(3):
            try: F = read(h); break
            except Exception as e: F = {}; print("  hour", h, "missed:", type(e).__name__, str(e)[:120], flush=True); time.sleep(4)
        for k, v in F.items():
            if k in SO_FAR: np.save(f"{d}/so-{k}-{h}.npy", v)
            if k != "ref": o["x_" + k] = pack(k, v)
        if "snod" in F and os.path.exists(f"{d}/so-snod-0.npy"): o["x_snodp"] = pack("snodp", np.maximum(F["snod"] - np.load(f"{d}/so-snod-0.npy"), 0))
    if "refc" in t:
        r = np.nan_to_num(np.asarray(t["refc"], "f4")); none = w.none.reshape(w.shape); k = side.KIND[np.asarray(t["s_k"])]; o["x_refpt"] = pack("refpt", np.where(none, np.nan, np.clip(r, 0, None)), np.where(r < 1, 1, k)[::-1].astype("u1"))
        if "cape" in t and "hlcy1" in t: o["x_ehi1"] = pack("ehi1", np.asarray(t["cape"]) * np.maximum(np.asarray(t["hlcy1"]), 0) / 160000)
    return h, o
def _far(a):
    """One map that keeps the strongest value since the start, all its hours."""
    n, k, H = a; d = _S[6]; m = None; o = {}
    for h in H:
        v = np.asarray(_S[0][h]["s_g"], "f4") * 2.23694 if n == "gust" else np.load(f"{d}/so-{n}-{h}.npy") if os.path.exists(f"{d}/so-{n}-{h}.npy") else None
        if v is None: break                                                # with an hour missing it would no longer be the strongest so far
        m = v if m is None else np.fmax(m, v)
        if h <= 24 or h % 3 == 0: o[h] = pack(k, m)
    return k, o
def short(st, T, run, stage, lat, lon, where, pieces, d):
    """pieces: hires.pieces, d: a folder for this run's files."""
    import side
    from multiprocessing import get_context
    global _S; b = time.time(); _S = (T, lat, lon, where, run, pieces, d); C = get_context("fork")
    with C.Pool(4, feeds.fresh) as P: P.apply(_start)
    with C.Pool(4, feeds.fresh) as P: H = dict(P.map(_hour, sorted(T), chunksize=1))
    with C.Pool(4) as P:
        for k, o in P.map(_far, [("gust", "gustrun", sorted(T)), *((n, k, range(1, 49)) for n, k in SO_FAR.items())], chunksize=1):
            for h, x in o.items(): H[h]["x_" + k] = x
    H = {h: o for h, o in H.items() if o}; print(f"high-detail maps made, {len(H)} hours, {time.time() - b:.0f} s", flush=True)
    side.put(st, "hr", "cwxhr", run, H, sidemaps.page("hr", lambda k: ["x_" + k]), stage)
def _start():
    v = read(0).get("snod")
    if v is not None: np.save(f"{_S[6]}/so-snod-0.npy", v)
