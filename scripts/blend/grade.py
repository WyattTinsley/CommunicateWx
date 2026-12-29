"""Hands our own forecasts to the public accuracy scorecard (scripts/verify.py): the same 114 airports as every other model.

Every version of a run writes the same file, verif/own/<model>/<run>.json, so the last one counts, like the finished run of the other models."""
import json, os, numpy as np
P = [tuple(x[:3]) for x in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "towns.json")))]
def save(st, mid, run, stage, H, lat, lon, field):
    """field(h) -> {"t": K, "u": m/s, "v": m/s, "p": mm in the 6 hours ending at h}, on the grid lat x lon. What's missing stays empty."""
    at = [(n, int(np.abs(lat - a).argmin()), int(np.abs(lon - o).argmin())) for n, a, o in P if min(lat) <= a <= max(lat) and min(lon) <= o <= max(lon)]
    A = {n: {"t": [], "w": [], "p": []} for n, _, _ in at}; num = lambda x, d: None if x is None or not np.isfinite(x) else round(float(x), d)
    for h in H:
        F = field(h); g = lambda k, i, j: None if F.get(k) is None else F[k][i, j]
        for n, i, j in at:
            t, u, v, p = (g(k, i, j) for k in "tuvp"); A[n]["t"].append(None if t is None else num((t - 273.15) * 1.8 + 32, 1)); A[n]["w"].append(None if u is None or v is None else num(np.hypot(u, v) * 2.23694, 1)); A[n]["p"].append(None if p is None else num(p / 25.4, 3))
    A = {n: a for n, a in A.items() if any(x is not None for x in a["t"])}
    root = st.p[:-len("aimodel-hr/")] if st.p.endswith("aimodel-hr/") else st.p[:-len("aimodel/")]
    st.c.put_object(Bucket=st.b, Key=f"{root}verif/own/{mid}/{run:%Y%m%d%H}.json", ContentType="application/json", Body=json.dumps({"model": mid, "tag": f"{run:%Y%m%d%H}", "run": run.isoformat(), "stage": stage, "p6": True, "hours": list(H), "ap": A}, separators=(",", ":")).encode())
