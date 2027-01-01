"""Storm fuel (CAPE), 0-6 km shear and 0-3 km rotation (helicity) of the 16-day maps, to day 10.

Trees learned from 99,000 weather balloons, March 2025 to December 2026, how the GFS's and the Euro AI's air becomes what a balloon measures. The Euro AI has no CAPE of its own,
but its heat, moisture and wind tell a lot about it. Before, CAPE and helicity were the GFS's and ended at hour 72, and shear was the 500 mb wind minus the 10 m wind.
Over the lower 48 our short range has these maps to hour 84 (solo.near). Test: PROJECT_NOTES.md, "Storm maps to day 10"."""
import gzip, json, os, time, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from scipy.ndimage import gaussian_filter
import feeds
LAST = 240; D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", ""); LV = (925, 850, 700, 500)
GFS = {("CAPE", "surface"): "cape", ("CIN", "surface"): "cin", ("CAPE", "180-0 mb above ground"): "ml", ("CAPE", "90-0 mb above ground"): "ml90", ("CAPE", "255-0 mb above ground"): "mu", ("HLCY", "3000-0 m above ground"): "srh3", ("PRES", "surface"): "ps", ("TMP", "2 m above ground"): "t2", ("DPT", "2 m above ground"): "d2",
       ("UGRD", "10 m above ground"): "u", ("VGRD", "10 m above ground"): "v", ("PWAT", "entire atmosphere (considered as a single layer)"): "pw", **{(n, f"{l} mb"): f"{k}{l}" for n, k in (("TMP", "t"), ("RH", "r"), ("UGRD", "u"), ("VGRD", "v")) for l in LV}}
EAI = {"2t": "t2", "2d": "d2", "10u": "u", "10v": "v", "tcw": "pw", "sp": "ps"}
es = lambda t: 6.112 * np.exp(17.67 * t / (t + 243.5)); theta_e = lambda t, r, p: (t + 273.15) * (1000 / p) ** .2854 * np.exp(2675 * r / (t + 273.15))

def features(G, A, h, day):
    """{name: values}. G, A: the fields of the GFS and the Euro AI (or None). The same code for training and live."""
    F = {f"g_{k}": v for k, v in G.items()} | {f"a_{k}": v for k, v in (A or {}).items()}
    for m in ("g_", "a_")[:1 + bool(A)]:
        f = lambda k: F[m + k]; su, sv = f("u500") - f("u"), f("v500") - f("v"); n = np.hypot(su, sv) + .1
        F[m + "s6"] = np.hypot(su, sv); F[m + "s3"] = np.hypot(f("u700") - f("u"), f("v700") - f("v")); F[m + "s1"] = np.hypot(f("u925") - f("u"), f("v925") - f("v")); F[m + "lr"] = f("t700") - f("t500"); F[m + "lr2"] = f("t850") - f("t500")
        t = f("t2") - 273.15; d = np.minimum(f("d2") - 273.15, t); p = f("ps") / 100; t5 = f("t500") - 273.15      # how buoyant the air at the ground is at 500 mb
        F[m + "the"] = theta_e(t, .622 * es(d) / np.maximum(p - es(d), 100), p); F[m + "li"] = F[m + "the"] - theta_e(t5, .622 * es(t5) / (500 - es(t5)), 500)
        cu, cv = (.3 * f(c + "850") + .4 * f(c + "700") + .3 * f(c + "500") for c in "uv"); cu, cv = cu + 7.5 * sv / n, cv - 7.5 * su / n      # a right-moving storm
        L = [(f("u" + x), f("v" + x)) for x in ("", "925", "850", "700")]; F[m + "srh"] = sum((b[0] - cu) * (a[1] - cv) - (a[0] - cu) * (b[1] - cv) for a, b in zip(L, L[1:]))
    return {**F, "lead": np.full(np.shape(G["t2"]), h, "f4"), "cy": np.full(np.shape(G["t2"]), np.cos(day / 58.13), "f4")}

def read(d, h, who, cut=feeds.crop):
    """The fields of "gfs" or "aifs" at hour h, {} if one is missing."""
    if who == "gfs":
        W = {}; u = feeds.gfs_url(d, h)                        # only from the cloud copy: NOMADS shuts out a machine that asks this often
        for k in range(4):                                      # about a minute: the early maps keep the GFS's pace
            if ix := feeds.get(u + ".idx"): break
            time.sleep(20)
        else: return {}
        L = [l.split(":") for l in ix.decode().strip().split("\n")]
        for a, l in enumerate(L[:-1]):
            if (l[3], l[4]) in GFS and "ave" not in l[5] and "max" not in l[5]: W[GFS[l[3], l[4]]] = (u, (int(l[1]), int(L[a + 1][1]) - 1))
        need = len(GFS)
    else:
        u = feeds.ec_url(d, h, feeds.DET["aifs"], "fc"); W = {}; need = len(EAI) + 16
        for q in map(json.loads, (feeds.get(u + ".index") or b"").decode().split("\n")[:-1]):
            k = EAI.get(q["param"]) if q["levtype"] == "sfc" else f"{q['param']}{q['levelist']}" if q["levtype"] == "pl" and q["param"] in "tquv" and int(q["levelist"]) in LV else None
            if k: W[k] = (u + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1))
    if len(W) < need: return {}
    with ThreadPoolExecutor(6) as T: return dict(T.map(lambda k: (k, np.asarray(cut(feeds.get(*W[k])), "f4")), W))

_T = {}; _O = {}
def trees(k, s):
    import lightgbm as lgb
    if (k, s) not in _T: _T[k, s] = lgb.Booster(model_str=gzip.open(f"{D}st-{k}-{s}.txt.gz", "rt").read())
    return _T[k, s]
def network(s):
    """The small neural networks that the trees are mixed with (data/st-net-*.npz), or None without the file. PROJECT_NOTES.md, "A network next to the trees"."""
    import hires_more; f = f"{D}st-net-{s}.npz"
    if ("net", s) not in _T: _T["net", s] = hires_more.Network(f) if os.path.exists(f) else None
    return _T["net", s]
def often(k, s, v, h):
    """Half of the way to the amount that the balloons have as often, by hours ahead (data/st-often.json, from left-out runs): the trees alone draw strong CAPE,
    shear and helicity on too little of the map, most of all late. Helicity only from 50 up. PROJECT_NOTES.md, "Storm maps to day 10"."""
    if not _O: _O.update(json.load(open(D + "st-often.json")))
    r = _O[s][k]; i = np.interp(h, r["hours"], range(len(r["hours"]))); a = int(i); b = min(a + 1, len(r["hours"]) - 1); x = np.array(r["ours"]); y = (1 - i + a) * np.array(r["falls"][a]) + (i - a) * np.array(r["falls"][b])
    n = np.where(v > x[-1], v + y[-1] - x[-1], np.interp(v, x, y)); return (v + .5 * (n - v) * (np.clip((v - 50) / 50, 0, 1) if k == "srh3" else 1)).astype("f4")
def maps(run, h, euro, shear):
    """{cape, hlcy3, ushr6, vshr6} at hour h, {} after day 10 or if the GFS can't be read. euro: is the Euro AI in this run? shear: the maps' own (u, v), which gives the direction."""
    if h > LAST: return {}
    G = read(run, h, "gfs")
    if not G: return {}
    A = read(run, h, "aifs") if euro else {}; s = "ga" if A else "g"; F = features(G, A or None, h, (run + timedelta(hours=h)).timetuple().tm_yday); o = {}
    N = network(s); N = N({k: F[k].ravel() for k in N.names}).reshape(*G["t2"].shape, 3) if N else None
    for j, k in enumerate(("sb", "srh3", "s6")):
        t = trees(k, s); p = t.predict(np.stack([F[n].ravel() for n in t.feature_name()], 1), num_threads=1).reshape(G["t2"].shape)
        if N is not None: q = N[..., j]; p, q = (p, q) if k == "srh3" else (np.maximum(p, 0), np.maximum(q, 0)); p = p + (.5 * np.clip((2500 - np.maximum(p, q)) / 1500, 0, 1) if k == "sb" else .5) * (q - p)      # half the network, but for CAPE nothing of it from 2,500 up: it draws the extremes too low
        o[k] = often(k, s, p, h)
    u, v = shear; b = np.hypot(u, v); near = lambda p, q: q + gaussian_filter(p - q, 3, mode="nearest")      # the trees are right about amounts but soft: the small shapes stay the GFS's and the maps' own. Costs next to nothing (day 7 overlap .60 both for shear, .29 / .28 for helicity) and has twice the detail
    r = np.clip(np.maximum(near(o["s6"], b), 0) / np.maximum(b, .2), 0, 20)
    w = np.load(D + "st-near.npy").astype("f4")                # 1 within about 300 km of a balloon station, 0 beyond 800: over the open sea the trees would only be guessing (too much CAPE off Baja California), so there it's the GFS
    if w.shape == b.shape: o["sb"] = w * np.maximum(o["sb"], 0) + (1 - w) * G["cape"]; o["srh3"] = w * o["srh3"] + (1 - w) * G["srh3"]; r = w * r + 1 - w
    return dict(cape=np.maximum(o["sb"], 0), hlcy3=near(o["srh3"], G["srh3"]).astype("f4"), ushr6=(u * r).astype("f4"), vshr6=(v * r).astype("f4"))
def put(J, h):
    """Adds them to what solo.one() left for the maps at hour h. Never raises: without them the maps stay as they were."""
    f = f"{J.dir}/d/show{h}.npz"
    try:
        with np.load(f) as z: G = {k: z[k] for k in z.files}
        if "ushr6" not in G: return
        o = maps(J.run, h, h <= J.last.get("aifs", 0), (G["ushr6"], G["vshr6"]))
        if o: np.savez(f, **{**G, **o})
        elif h <= LAST:                                        # the cloud copy is late: CAPE and helicity of 3 or 6 hours before, so the maps have no hole. Shear stays the storm track's
            for b in (h - 3, h - 6):
                if os.path.exists(q := f"{J.dir}/d/show{b}.npz"):
                    with np.load(q) as z: o = {k: z[k] for k in ("cape", "hlcy3") if k in z.files and k not in G}
                    if o: np.savez(f, **{**G, **o}); break
            print("storm maps left out at hour", h, f"filled from hour {b}" if o else "", flush=True)
    except Exception as e: print("storm maps left out at hour", h, type(e).__name__, str(e)[:120], flush=True)
