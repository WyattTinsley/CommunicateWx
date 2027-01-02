"""The Euro AI's own forecast carried on from hour 360 to 384, for the full version's maps.

The Euro AI stops at hour 360. Until Jan 2 2027 our maps slid from its storms to the GFS's between hours 336 and 366, and by then those are different storms: one low faded
out while another came up somewhere else (Wyatt: "the global model still does funny stuff towards the end"). Now one of the ArchesWeather networks (net.py, the one trained further
on our PC) makes one more day from the Euro AI's maps of hours 336 and 360, two others the hours in between and the rain. Only the storm track of the maps uses it (solo.one).
Takes about a minute and 6 GB. If anything fails the maps do what they did before. Test: PROJECT_NOTES.md, "The end of the run"."""
import os, time, numpy as np
from datetime import timedelta
import feeds
NET = "arches-ec-orig.onnx"; HOURS = (366, 372, 378, 384); LAST = 420      # LAST: for solo.second(), so the storms stay the Euro AI's to the end
NH = np.arange(90, -.1, -.5), np.arange(-180, 180.1, .5)          # hemi.py's grid
def file(J, h, nh=False): return f"{J.dir}/d/on{h}{'-nh' * nh}.npz"
def there(J): return all(os.path.exists(file(J, h, x)) for h in HOURS for x in (False, True))
def saved(J, h, nh=False):
    """(main fields, the other maps' fields), or ({}, {}). nh: for the northern hemisphere."""
    if h not in HOURS or not there(J): return {}, {}
    with np.load(file(J, h, nh)) as z: return ({k[2:]: z[k] for k in z.files if k[0] == "a"}, {k[2:]: z[k] for k in z.files if k[0] == "b"})
def ours(a, to, k=1):
    """A field on the 1.5 degree grid (from the pole, 0 E) on another one (latitudes, longitudes), with smooth curves. k=.5: through its square root, for rain."""
    from scipy.ndimage import map_coordinates
    b = np.concatenate([a[:, -6:], a, a[:, :6]], 1).astype("f8") ** k; o = map_coordinates(b, np.meshgrid((90 - to[0]) / 1.5, (to[1] % 360) / 1.5 + 6, indexing="ij"), order=3, mode="nearest")
    return (o if k == 1 else np.maximum(o, 0) ** (1 / k)).astype("f4")
def wet(X):
    """How the day's rain is shared out over its four 6-hour parts: where moist air flows together, from the five maps X (6 hours apart)."""
    import net
    from scipy.ndimage import gaussian_filter
    la = np.radians(90 - 1.5 * np.arange(61))[:, None]; d = 6.371e6 * np.radians(1.5); c = np.maximum(np.cos(la), .02); R = []
    for x in X:
        g = lambda p, l: x[4 + 13 * net.PL.index(p) + net.LV.index(l)]; s = 0
        for l, w in ((925, 1), (850, 1.5), (700, 1.5)):
            u, v = g("u", l) * g("q", l), g("v", l) * g("q", l) * c; s = s - w * ((np.roll(u, -1, 1) - np.roll(u, 1, 1)) / 2 - np.gradient(v, axis=0)) / (d * c)
        R.append(np.maximum(gaussian_filter(s, 1, mode=("nearest", "wrap")), 0))
    P = np.stack([(a + b) / 2 for a, b in zip(R, R[1:])]); P = P + .25 * P.mean(0) + 1e-12; return P / P.sum(0)
def make(J, folder=None):
    """Writes the four hours' files. folder: where the networks are (else they come from storage)."""
    import net, r2read; from pathlib import Path
    t = time.time(); net.DIR = Path(folder or "/tmp/net"); net.DIR.mkdir(parents=True, exist_ok=True); F = [net.DIR / f for f in (NET, net.RAIN, net.MID)]
    for f in F:
        if not f.exists():
            if not (b := r2read.get_bytes(f"model/{f.name}")): raise IOError(f"{f.name} isn't in storage")
            f.write_bytes(b)
    p, x = net.start(J.run, 336), net.start(J.run, 360)
    if p is None or x is None: raise IOError("the Euro AI's last maps aren't out")
    d = J.run + timedelta(hours=360); net.DAYS = 1; a = net.forecast(d, x, p, {F[0]: 1}); M = {h + 360: y for h, y in net.between(d, x, a, F[2]).items()}; M[384] = a[0, :, :61]
    w = net.rain(d, x, a, F[1], 9)[0][0] * wet([x[0, :, :61]] + [M[h] for h in HOURS])
    for i, h in enumerate(HOURS):
        f = net.fields(M[h]); m = net.more(M[h]); q = M[h][4 + 13 * net.PL.index("q") + 12].clip(1e-5); e = q * 1000 / (.622 + .378 * q) / 6.112; l = np.log(e); td = 243.5 * l / (17.67 - l) + 273.15
        A = {"msl": f["msl"], "z5": f["z500"], "t85": f["t850"], "t2": f["t2m"]}; B = {k: v for k, v in f.items() if k not in ("msl", "z500", "t850", "t2m")} | {k: m[k] for k in ("u10", "v10", "pwat", "t500", "t700")} | {"d2m": np.minimum(td, f["t2m"])}
        for nh, to in ((False, (feeds.LAT, feeds.LON)), (True, NH)): np.savez(file(J, h, nh), **{f"a_{k}": ours(v, to) for k, v in A.items()}, a_pr=ours(w[i], to, .5), **{f"b_{k}": ours(v, to) for k, v in B.items()})
    print(f"the Euro AI carried on to hour 384 in {time.time() - t:.0f} s", flush=True)
def carry(J, seconds=420):
    """make() in a program of its own, so its memory is given back. Never raises."""
    import subprocess, sys
    try:
        r = subprocess.run([sys.executable, "-u", os.path.abspath(__file__), J.stage, f"{J.run:%Y%m%d%H}", J.dir], timeout=seconds, env={**os.environ, "OMP_NUM_THREADS": "4"})
        if r.returncode or not there(J): raise IOError(f"ended with {r.returncode}")
    except Exception as e: print("the Euro AI's storms end at hour 360:", type(e).__name__, str(e)[:100], flush=True)
if __name__ == "__main__":
    import sys, types; from datetime import datetime
    make(types.SimpleNamespace(stage=sys.argv[1], run=datetime.strptime(sys.argv[2], "%Y%m%d%H"), dir=sys.argv[3]), os.environ.get("NETS"))
