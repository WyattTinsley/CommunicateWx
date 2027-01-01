"""Four AI networks (ArchesWeather, INRIA, BSD 3-Clause) in the updated version's best estimate: pressure, 500 mb height, 850 mb temperature and the
250, 500 and 850 mb wind, from day 2 to day 10. They start from the Euro's own map and make one map a day on a 1.5 degree grid, so only
our wide pattern moves toward theirs: the difference at 24-hour steps, carried to the hours between. Details stay ours.

Test on 49 past 00Z runs (Dec 2025 to Feb 2026, Aug to Dec 2026), change in our mix's miss with a share of .2 to .3: PROJECT_NOTES.md, "Four networks".
The networks' average comes from R2, aimodel-net/avg/RUN.npz (net.py). Without it nothing changes."""
import io, os, sys, numpy as np
from scipy.ndimage import convolve1d, map_coordinates
import feeds
ON = False      # not yet tried in a practice run with a real file; turn on after one
SHARE = ((48, 72, 120, 168, 216, 240, 264), (0, .15, .2, .25, .25, .2, 0)); WIND = .7          # wind gains less
OURS = {"msl": "msl", "z5": "z500", "t85": "t850"}; WINDS = tuple(f"{c}{l}" for l in (250, 500, 850) for c in "uv")
W = np.array([.5, 1, 1, 1, 1, 1, .5]) / 6; I = slice(2, None, 6)                               # our quarter-degree grid at the networks' points
NJ = np.round((90 - feeds.LAT[I]) / 1.5).astype(int); NI = np.round((feeds.LON[I] % 360) / 1.5).astype(int)
def wide(a): return convolve1d(convolve1d(a.astype("f8"), W, 0, mode="nearest"), W, 1, mode="nearest")[I, I]
def fine(d):
    """A difference at the networks' points, on our grid."""
    j, i = ((np.arange(n) - 2) / 6 for n in (len(feeds.LAT), len(feeds.LON))); return map_coordinates(d, np.meshgrid(j, i, indexing="ij"), order=3, mode="nearest")
def load(st, run):
    """{field: days x our points}, or None."""
    if not ON: return None
    b = st.p                                                   # the real folder, in a practice run too
    try:
        st.p = "aimodel-net/"; raw = st.get(f"avg/{run:%Y%m%d%H}.npz"); st.p = b
        if not raw: print("no networks for this run", flush=True); return None
        with np.load(io.BytesIO(raw)) as z: N = {k: z[k][:, NJ][:, :, NI].astype("f8") for k in (*OURS.values(), *WINDS)}
        if not all(np.isfinite(a).all() and len(a) >= 10 for a in N.values()): raise ValueError("incomplete")
        return N
    except Exception as e: st.p = b; print("without the networks:", type(e).__name__, str(e)[:100], flush=True); return None
def differences(N, ours):
    """{day: the networks' wide pattern minus ours}. ours(h): one of our fields at hour h."""
    return {0: 0 * N[0], **{k + 1: N[k] - wide(ours(24 * (k + 1))) for k in range(len(N))}}
def add(D, a, h, k=1):
    """Our field a at hour h, moved toward the networks by their share."""
    s = k * float(np.interp(h, *SHARE, right=0)); d = min(h // 24, max(D)); e = min(d + 1, max(D)); f = h / 24 - d if e > d else 0
    return a if s < .005 else (a + s * fine((1 - f) * D[d] + f * D[e])).astype("f4")
def apply(N, R):
    """Pressure, height and temperature of our best estimate {hour: fields}, in place."""
    for k, n in OURS.items():
        D = differences(N[n], lambda h: R[h][k])
        for h in R: R[h][k] = add(D, R[h][k], h)
def winds(N, H, file):
    """The same for the wind aloft, in the files more.combine() saved."""
    M = {h: dict(np.load(file(h))) for h in H if h <= 264}; done = set()
    for k in WINDS:
        if not all(k in M.get(24 * d, {}) for d in range(1, len(N[k]) + 1)): continue
        D = differences(N[k], lambda h: M[h][k])
        for h in M:
            if k in M[h]: M[h][k] = add(D, M[h][k], h, WIND); done.add(h)
    for h in done:
        if "ushr6" in M[h]: M[h]["ushr6"] = M[h]["u500"] - M[h]["u10"]; M[h]["vshr6"] = M[h]["v500"] - M[h]["v10"]
        np.savez(file(h), **M[h])
