"""After a practice run: how wet every step of our run is next to the GFS, the Euro AI and, for past dates, what was measured (NOAA's URMA). Prints a table by days:
water, the area with .01, .1, .5 and 1 inch in 6 hours, and how well they overlap. Lower 48. Run by aimodel.yml when a prefix is given."""
import glob, os, re, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import extra, solo
from feeds import LAT, LON, IN, get
C = (.254, 2.54, 12.7, 25.4); BLOCKS = ((6, 48), (54, 84), (90, 120), (126, 168), (174, 240), (246, 312), (318, 384))
def truth(v):
    try: b = get(f"https://noaa-urma-pds.s3.amazonaws.com/urma2p5.{v:%Y%m%d}/urma2p5.{v:%Y%m%d%H}.pcp_06h.wexp.grb2"); return np.nan_to_num(extra.fine(b), nan=-9) if b else None
    except Exception: return None
def main(d):
    run = datetime.strptime(os.path.basename(d)[:10], "%Y%m%d%H"); H = sorted(int(re.findall(r"best(\d+)", f)[0]) for f in glob.glob(f"{d}/d/best*.npz")); T = {}
    with ThreadPoolExecutor(8) as P: T = dict(zip(H, P.map(lambda h: truth(run + timedelta(hours=h)) if run + timedelta(hours=h) < datetime.utcnow() - timedelta(hours=12) else None, H)))
    w = np.cos(np.deg2rad(LAT))[:, None] * np.ones(len(LON)); IN_ = np.zeros(w.shape, bool); IN_[IN] = True; print("raincheck", run, "| water in | % of area with .01 .1 .5 1 in | overlap with measured | miss mm")
    for a, b in BLOCKS:
        S = {}
        for h in [h for h in H if a <= h <= b]:
            z = np.load(f"{d}/d/det{h}.npz"); X = {k[:-3]: z[k] for k in z.files if k.endswith("_pr")}; X["our mix"] = np.load(f"{d}/d/best{h}.npz")["pr"]
            X["our towns"] = solo.dried(X["our mix"], X["gfs"], h)
            if os.path.exists(f"{d}/d/maps{h}.npz"): X["our maps"] = np.load(f"{d}/d/maps{h}.npz")["pr"]
            t = T[h]; ok = IN_ & (t >= 0) if t is not None else IN_; W = w * ok / (w * ok).sum()
            if t is not None: X["measured"] = np.maximum(t, 0)
            for n, x in X.items():
                o = [1, (x * W).sum()]
                for c in C: p = x >= c; q = t >= c if t is not None else p; o += [(p * W).sum(), ((p & q) * W).sum(), ((p | q) * W).sum()]
                S[n] = S.get(n, 0) + np.array(o + [(abs(x - t) * W).sum() if t is not None else 0], float)
        for n, s in S.items(): q = s[2:-1].reshape(4, 3); print(f"{a:3d}-{b:3d} {n:9s}{int(s[0]):3d} h {s[1] / 25.4:5.2f} | " + " ".join(f"{100 * x[0] / s[0]:6.2f}" for x in q) + " | " + " ".join(f"{x[1] / max(x[2], 1e-9):.3f}" for x in q) + f" | {s[-1] / s[0]:.3f}", flush=True)
if __name__ == "__main__":
    for d in sys.argv[1:] or glob.glob("/tmp/aimodel/*"): main(d)
