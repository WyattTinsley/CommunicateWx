"""Grades every run against NOAA's measured temperature and precipitation maps (URMA) once the day has passed.
Kept in R2: aimodel/score/{run}-{stage}.{ending}.npz (what was forecast; the ending is lock.py's, because this is most of a run) and aimodel/scores.json (the grades)."""
import io, json, time, numpy as np, eccodes, extra
from datetime import datetime, timedelta
from feeds import get, LAT, LON
HOURS = (24, 48, 72, 120, 168, 240, 336); URMA = "https://noaa-urma-pds.s3.amazonaws.com"; WHO = ("ours", "ens", "gfs", "aigfs", "ifs", "aifs", "aicon")
_cell = {}
def pack(J, R):
    """Our run, our ensemble's average, and the raw models it was made from, at a few hours."""
    o = {}
    for h in HOURS:
        if h not in R: continue                                # the early version stops at 180
        F = {"ours": R[h], **J.single(h)}; H = extra.saved(h).get("hrrr", {})
        if "pr" in H: F["hrrr"] = {k: np.where(np.isfinite(H["t2"]) & np.isfinite(H["pr"]), H[k], -300.) for k in ("t2", "pr")}      # -300 and below: outside its area
        if J.fam: e, ok = J.ens(h); F["ens"] = {k: e[k][ok].mean(0) for k in ("t2", "pr")}
        for w, f in F.items(): o[f"{w}_{h}_t2"] = np.round((f["t2"] - 273.15) * 50).astype("i2"); o[f"{w}_{h}_pr"] = np.round(np.minimum(f["pr"], 600) * 50).astype("i2")
    b = io.BytesIO(); np.savez_compressed(b, **o); return b.getvalue()
def field(b, name):
    """URMA's 2.5 km grid averaged onto ours."""
    h = eccodes.codes_new_from_message(b); eccodes.codes_set(h, "missingValue", 9.999e20); v = eccodes.codes_get_values(h); n = len(LAT) * len(LON)
    if name not in _cell:
        la, lo = eccodes.codes_get_array(h, "latitudes"), (eccodes.codes_get_array(h, "longitudes") + 180) % 360 - 180; i = np.round((LAT[0] - la) * 4).astype(int); j = np.round((lo - LON[0]) * 4).astype(int)
        _cell[name] = np.where((i >= 0) & (i < len(LAT)) & (j >= 0) & (j < len(LON)), i * len(LON) + j, -1)
    eccodes.codes_release(h); c = _cell[name]; ok = (v < 9e20) & (c >= 0); k = np.bincount(c[ok], minlength=n); return np.where(k >= 20, np.bincount(c[ok], v[ok], minlength=n) / np.maximum(k, 1), np.nan).reshape(len(LAT), len(LON))
def truth(v):
    u = f"{URMA}/urma2p5.{v:%Y%m%d}/urma2p5.t{v:%H}z.2dvaranl_ndfd.grb2_wexp"; ix = get(u + ".idx"); p = get(f"{URMA}/urma2p5.{v:%Y%m%d}/urma2p5.{v:%Y%m%d%H}.pcp_06h.wexp.grb2")
    if not ix or not p: return None
    L = [l.split(":") for l in ix.decode().split("\n") if l]; a = next(i for i, l in enumerate(L) if l[3] == "TMP"); t = get(u, (L[a][1], int(L[a + 1][1]) - 1))
    return {"t2": field(t, "t") - 273.15, "pr": field(p, "p")}
def grade(z, h, T):
    """{who: [average temperature miss in F, places both had 0.05 in+ of precipitation in 6 h, places either did]}"""
    w = np.cos(np.deg2rad(LAT))[:, None] * np.ones(len(LON)); o = {}
    for m in WHO:
        if f"{m}_{h}_t2" not in z.files: continue
        a = np.isfinite(T["t2"]); e = abs(z[f"{m}_{h}_t2"] / 50 - np.nan_to_num(T["t2"])); q = np.isfinite(T["pr"]); f = z[f"{m}_{h}_pr"] / 50 >= 1.27; t = np.nan_to_num(T["pr"]) >= 1.27
        o[m] = [round(float((e * w)[a].sum() / w[a].sum() * 1.8), 2), int((f & t & q).sum()), int(((f | t) & q).sum())]
    return o
def update(st, minutes=8):
    """Grade whatever can be graded now. Never stops a run from going out."""
    try:
        end = time.time() + minutes * 60; S = json.loads(st.get("scores.json") or b"{}"); now = datetime.utcnow(); seen = {}; old = []; have = set(st.keys("score/")); full = {k[6:16] for k in have if "-full." in k}
        for k in sorted(have):
            tag = k[6:].split(".")[0]; run = datetime.strptime(tag[:10], "%Y%m%d%H"); z = None
            if now - run > timedelta(days=17):           # graded; learn.py uses the fullest version of each run until day 45
                if now - run > timedelta(days=45) or tag.endswith(("live", "early", "trial")) or (tag.endswith("first") and tag[:10] in full): old.append(k)
                continue
            for h in HOURS:
                v = run + timedelta(hours=h)
                if str(h) in S.get(tag, {}) or now - v < timedelta(hours=9) or time.time() > end: continue
                if v not in seen: seen[v] = truth(v)
                if seen[v] is None: continue
                z = z if z is not None else np.load(io.BytesIO(st.get(k))); S.setdefault(tag, {})[str(h)] = grade(z, h, seen[v])
        S = dict(sorted(S.items())[-1400:])                     # about four months
        if seen: st.put("scores.json", json.dumps(S, separators=(",", ":")))
        st.drop(old); print("graded", len(seen), "new times", flush=True)
    except Exception as e: print("scoring skipped:", type(e).__name__, e, flush=True)
