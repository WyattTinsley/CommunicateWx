"""Maps made beside a run, after its normal maps are online: they can come late or not at all and nothing else waits for them (Jan 2 2027, Wyatt:
"just do 1 hour and 3 hour ptype maps just like weather bell has it", "add it all").
Online: {model folder}side/{part}/live.json {"runs": {run: {"v", "params"}}} and side/{part}/h/{model}/{run}/, laid out like every other run.
The Interactive map adds them to the run it has open (sideRuns in site/imap.js).

Part "pt", rain, snow or ice that fell in 1 and in 3 hours:
- the short range (hires.py hands over its own hours): every hour, and every third, to hour 84.
- the 16-day run (python side.py RUN STAGE [prefix], started by run.py at its very end): every hour to 120 and every third to 384, like the GFS has them. Every 6 hours stay
  exactly the run's own precipitation map; when inside those hours it falls comes from our short range to hour 84 and otherwise from the GFS.
Part "up", the 16-day run's maps of the layers between its own: side_up.py."""
import hashlib, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import lock

KEEP = 3
RANK = ("h", "hg", "hgre", "hga", "hgrea", "now", "trial", "full")      # a later version of a run replaces an earlier one, never the other way round
KIND = np.array([1, 2, 4, 3], "u1")                              # ours: 0 rain, 1 snow, 2 freezing rain, 3 sleet. In the files: 1 rain, 2 snow, 3 sleet, 4 freezing rain (grids.TYPES)
PT = [dict(id=f"ptype{n}", group="Surface · Precipitation", label=f"Precipitation Type, {n} hr Total", units="in") for n in (1, 3)]

def put(st, part, mid, run, H, params, stage=""):
    """H: {hour: {name of the numbers: file}}. Uploads one run of one part, points the page at it and deletes runs that are too old."""
    tag = f"{run:%Y%m%d%H}"; d = f"side/{part}/"; k = f"{d}h/{mid}/{tag}/"; keys = sorted({g for o in H.values() for g in o}); X = {"run": f"{run:%Y-%m-%dT%H:%M:%S}", "tag": tag, "keys": ["grid/" + g for g in keys], "h": {}}; up = []
    for h in sorted(H):
        b = [H[h].get(g, b"") for g in keys]; body = b"".join(b); n = f"{h:03d}-{hashlib.md5(tag.encode() + body).hexdigest()[:8]}"; X["h"][str(h)] = [n, [len(x) for x in b]]; up.append((f"{k}{n}.pk", body))
    with ThreadPoolExecutor(8) as P: list(P.map(lambda a: st.put(lock.place(st, a[0], mid), a[1], "application/octet-stream", "public, max-age=31536000, immutable"), up))
    body = json.dumps(X, separators=(",", ":")).encode(); st.put(k + "index.json", lock.index(body, mid), cache="public, max-age=60")
    R = json.loads(st.get(d + "live.json") or b'{"runs":{}}')["runs"]; have = lambda p: sorted(h for h in H if all(g in H[h] for g in p["needs"]))
    if stage in RANK and RANK.index(R.get(tag, {}).get("stage") or RANK[0]) > RANK.index(stage): print("newer side maps are online already", flush=True); return
    R[tag] = {"v": hashlib.md5(body).hexdigest()[:8], "stage": stage, "params": [{**{a: b for a, b in p.items() if a != "needs"}, "regions": {"conus": have(p)}} for p in params if have(p)]}
    R = {t: R[t] for t in sorted(R)[-KEEP:]}; st.put(d + "live.json", json.dumps({"runs": R}, separators=(",", ":")), cache="public, max-age=30")
    st.drop([x for x in st.keys(f"{d}h/{mid}/") if x.split("/")[4] not in R and x.split("/")[4] < max(R)] + (lock.old(st, k, body) if tag in R else []))
    print(f"side maps online: {part} {mid} {tag}, {len(H)} hours, {sum(len(b) for _, b in up) / 1e6:.0f} MB", flush=True)

def three(P, C):
    """Three hours of precipitation (mm) and the kind most of it fell as. P, C: each hour's amount and kind (ours)."""
    s = sum(P); return s, np.stack([sum(np.where(c == i, p, 0) for p, c in zip(P, C)) for i in range(4)]).argmax(0).astype("u1")
def file(p, c, lat, lon):
    import grids
    return grids.pack(np.clip(p, 0, None) / 25.4, lon, lat, 0, .002, np.where(np.nan_to_num(p) < .05, 1, KIND[c]).reshape(p.shape))
def pressure(msl, lat, lon):
    import grids, xarray as xr
    return grids.make("g_msl", {"msl": xr.DataArray(msl, coords={"latitude": lat, "longitude": lon % 360}, dims=("latitude", "longitude"), name="msl")})

# ---- the short range: hires.make leaves every hour's amount (s_p), kind (s_k) and, for hours without other maps, pressure (s_m)
def short(st, T, run, stage, lat, lon):
    from multiprocessing import Pool
    b = time.time(); global _S; _S = (T, lat, lon)
    with Pool(4) as P: H = dict(P.map(_hour, sorted(T), chunksize=1))
    print(f"1 and 3 hour maps made, {time.time() - b:.0f} s", flush=True); put(st, "pt", "cwxhr", run, H, [dict(p, needs=["x_" + p["id"]]) for p in PT], stage)
def _hour(h):
    T, lat, lon = _S; up = slice(None, None, -1); r = lambda k, x: np.asarray(T[x][k])[up]; lat = lat[up]      # north first, like all files
    o = {"x_ptype1": file(r("s_p", h).astype("f4"), r("s_k", h), lat, lon)}
    if h % 3 == 0: o["x_ptype3"] = file(*three([r("s_p", x).astype("f4") for x in (h - 2, h - 1, h)], [r("s_k", x) for x in (h - 2, h - 1, h)]), lat, lon)
    if "s_m" in T[h]: o["g_msl"] = pressure(np.asarray(T[h]["s_m"], "f4"), _S[1], _S[2])
    return h, o

# ---- the 16-day run: its own 6-hour maps, read back from where they are online, and the hours in between
class Online:
    """One model's numbers as they are online, this program's own storage key opening the hours that are in Plus."""
    def __init__(s, st, mid, run, d=""):
        s.st, s.mid, s.k = st, mid, f"{d}h/{mid}/{run:%Y%m%d%H}/"; b = st.get(s.k + "index.json"); X = json.loads(b) if b else {"keys": [], "h": {}}; s.keys = X["keys"]; s.h = {int(h): v for h, v in {**X["h"], **X.get("more", {})}.items()}; s.got = {}
    def fresh(s):
        """In a worker process: its own connections. Workers that share their parent's garble each other's answers."""
        import feeds; p = s.st.p; s.st = type(s.st)(""); s.st.p = p; feeds.fresh()
    def has(s, h, g): return h in s.h and "grid/" + g in s.keys[:len(s.h[h][1])] and s.h[h][1][s.keys.index("grid/" + g)] > 0
    def read(s, h, *G):
        """[(values, kinds or None)] and the grid's latitudes and longitudes."""
        if h not in s.got: s.got[h] = s.st.get(lock.place(s.st, f"{s.k}{s.h[h][0]}.pk", s.mid))
        L = s.h[h][1]; o = []
        for g in G: i = s.keys.index("grid/" + g); a = sum(L[:i]); v, lat, lon, k = unpack(s.got[h][a:a + L[i]]); o.append((v, k))
        return o, lat, lon
def unpack(b):
    import struct, zlib
    w, h = struct.unpack("<HH", b[4:8]); g = struct.unpack("<6f", b[8:32]); z = zlib.decompress(b[36:]); n = w * h; q = ((np.frombuffer(z[:n], "u1").astype("u2") << 8) | np.frombuffer(z[n:2 * n], "u1")).reshape(h, w).cumsum(1, dtype="u2")
    return np.where(q == 65535, np.nan, g[4] + q * g[5]).astype("f4"), g[1] - np.arange(h) * g[3], g[0] + np.arange(w) * g[2], np.frombuffer(z[2 * n:3 * n], "u1").reshape(h, w) if b[32] else None

def gfs(run, h, lat, lon):
    """{apcp: mm since the last 6-hour mark, msl, csnow, cicep, cfrzr} of one GFS hour on our grid, from single fields of NOAA's file."""
    import feeds
    u = feeds.gfs_url(run, h); s = (h - 1) // 6 * 6; W = {"apcp": ("APCP", "surface", f"{s}-{h} hour acc fcst"), "msl": ("PRMSL", "mean sea level", f"{h} hour fcst"), **{c.lower(): (c, "surface", f"{h} hour fcst") for c in ("CSNOW", "CICEP", "CFRZR")}}; o = {}
    L = [x.split(":") for x in feeds.get(u + ".idx").decode().strip().split("\n")]
    i, j = np.rint((90 - lat) * 4).astype(int), np.rint((lon % 360) * 4).astype(int) % 1440
    for k, (n, l, t) in W.items():
        m = next(x for x, r in enumerate(L) if r[3] == n and r[4] == l and r[5] == t); b = feeds.get(u, (int(L[m][1]), int(L[m + 1][1]) - 1)); v, l0 = feeds.values(b); o[k] = v[np.ix_(i, (j - round(l0 * 4)) % 1440)].astype("f4")
    return o
def split(P, H):
    """P, 6 hours of precipitation, as the shorter steps H the other model has: our amounts, moving the way its rain area moves. Its steps are
    smoothed over about 70 miles first (7 past runs, hours 24 to 84: miss 1 to 3% smaller than six equal hours and 6% more overlap; taken as sharp as they are
    they were 4 to 6% worse than equal hours, because small cells are rarely in the right place)."""
    from scipy.ndimage import gaussian_filter as gf
    s = gf(sum(H), 4) / len(H); w = [gf(x, 4) + .1 * s + 1e-4 for x in H]; t = sum(w); return [P * x / t for x in w]
def whole_run(run, prefix="", stage=""):
    import grids
    from run import Store
    from scipy.ndimage import gaussian_filter as gf
    st = Store(prefix); A = Online(st, "cwxai", run); hr = Store(prefix); hr.p = prefix + "aimodel-hr/"; S = Online(hr, "cwxhr", run, "side/pt/"); b = time.time(); N = sorted(h for h in A.h if h % 6 == 0 and A.has(h, "b_ptype")); print("run", run, len(N), "hours,", sum(S.has(h, "x_ptype1") for h in S.h), "from the short range", flush=True)
    if not N: return False
    _, lat, lon = A.read(N[0], "b_ptype"); steps = lambda e: range(e - 5, e + 1) if e <= 120 else (e - 3, e)
    with ThreadPoolExecutor(12) as P: F = {h: P.submit(gfs, run, h, lat, lon) for e in N for h in steps(e)}
    def near(h):
        """Our short range's hour on this grid (mm), nothing outside the lower 48."""
        (v, _), = S.read(h, "x_ptype1")[0]; _, la, lo = S.read(h, "x_ptype1"); i = np.rint((lat[0] - la) / (lat[0] - lat[1])).astype(int); j = np.rint((lo - lon[0]) / (lon[1] - lon[0])).astype(int); I = (i[:, None] * len(lon) + j[None]); ok = np.isfinite(v)
        n = np.bincount(I[ok], minlength=len(lat) * len(lon)); return np.where(n > 30, np.bincount(I[ok], v[ok], minlength=n.size) / np.maximum(n, 1), np.nan).reshape(len(lat), len(lon)) * 25.4
    def six(e):
        try: G = {h: F[h].result() for h in steps(e)}
        except Exception as x: print("  hour", e, "left out:", type(x).__name__, str(x)[:120], flush=True); return {}
        (now, kn), (pn, _) = A.read(e, "b_ptype", "g_msl")[0]; P6 = np.nan_to_num(now) * 6 * 25.4; before = e > 6 and A.has(e - 6, "b_ptype"); H = list(steps(e)); acc = [G[h]["apcp"] for h in H]; M = [np.maximum(x - (acc[i - 1] if i else 0), 0) for i, x in enumerate(acc)]; Q = split(P6, M)
        if before: (was, kw), (pw, _) = A.read(e - 6, "b_ptype", "g_msl")[0]
        else: was, kw, pw = np.zeros_like(now), kn, None
        if len(H) == 6 and all(S.has(h, "x_ptype1") for h in H):           # the lower 48 to hour 84: the hours our short range gives it, easing into the GFS's at the edge
            R = [near(h) for h in H]; inside = np.isfinite(R[0]); w = np.clip(gf(inside.astype("f4"), 4) * 2 - 1, 0, 1) * inside; R = [np.nan_to_num(x) for x in R]; t = sum(R); near_ = [np.where(t > .05, P6 * x / np.maximum(t, .05), q) for x, q in zip(R, Q)]; Q = [w * x + (1 - w) * q for x, q in zip(near_, Q)]; s = sum(Q); Q = [np.where(s > 0, x * P6 / np.maximum(s, 1e-6), 0) for x in Q]
        o, C = {}, []; dry_n, dry_w = now * 6 < .002, was * 6 < .002
        for i, h in enumerate(H):
            f = (h - e + 6) / 6; g = G[h]; flag = np.select([g["cfrzr"] > .5, g["cicep"] > .5, g["csnow"] > .5], [4, 3, 2], 1)
            k = np.where(dry_w | (kw == kn), kn, np.where(dry_n, kw, np.where((flag == kw) | (flag == kn), flag, kn if f >= .5 else kw))).astype("u1"); C.append(k); v = Q[i] / 25.4      # where our two 6-hour looks differ, the GFS says when it changes over
            put_ = lambda v, k: grids.pack(v, lon, lat, 0, .002, np.where(v < .002, 1, k)); o[h] = {} if e > 120 else {"x_ptype1": put_(v, k)}
            if e > 120: o[h]["x_ptype3"] = put_(v, k)
            elif h % 3 == 0: s = sum(Q[i - 2:i + 1]); kk = np.stack([sum(np.where(c == n, q, 0) for c, q in zip(C[i - 2:i + 1], Q[i - 2:i + 1])) for n in (1, 2, 3, 4)]).argmax(0) + 1; o[h]["x_ptype3"] = put_(s / 25.4, kk)
            if h == e: continue
            ours = (1 - f) * pw + f * pn + g["msl"] / 100 - (1 - f) * F[e - 6].result()["msl"] / 100 - f * G[e]["msl"] / 100 if pw is not None else pn + (g["msl"] - G[e]["msl"]) / 100      # between our two pressure maps, with what the GFS does in between
            o[h]["g_msl"] = grids.pack(ours, lon, lat, 850, .1)
        return o
    H = {}
    with ThreadPoolExecutor(4) as P:
        for o in P.map(six, N): H.update(o)
    print(f"1 and 3 hour maps made, {time.time() - b:.0f} s", flush=True); put(st, "pt", "cwxai", run, H, [dict(p, needs=["x_" + p["id"]]) for p in PT], stage); return True
if __name__ == "__main__":
    a = sys.argv[1:] + ["", "", ""]; r = datetime.strptime(a[0], "%Y%m%d%H"); import side_up, traceback; bad = []
    for n, f in (("pt", whole_run), ("up", side_up.whole_run)):
        try: f(r, a[2], a[1]) or bad.append(n)
        except Exception: traceback.print_exc(); bad.append(n)
    bad and sys.exit("not made: " + ", ".join(bad))
