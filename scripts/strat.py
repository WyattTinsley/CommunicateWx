"""The Stratosphere tab of mjo.html (site/strat.js): polar vortex and sudden stratospheric warming maps and charts.
Maps (10, 50 and 500 mb, 20N to the pole) from the GFS, Euro, Euro AI and the averages of their ensembles; the 10 mb wind around 60N and the
polar cap temperature of every ensemble member; the vortex in 3D from the GFS; the polar cap from the ground to 10 mb from the GEFS average.
Sources: NOAA's open copy on Amazon and ECMWF's on Google. Normal = 2000 to 2019, NOAA's GEFS reanalysis (strat-clim.npz, made by strat_clim.py).
Output in storage: strat/live.json (all the charts, and which maps exist) and strat/{model}/{run}/{field}.bin (gzip, one byte per point).
python scripts/strat.py              every model with a newer finished run
python scripts/strat.py out/ gfs,eps the same into a folder, for a test"""
import concurrent.futures as cf, datetime as dt, gzip, json, os, pathlib, sys, time
import eccodes, numpy as np, requests
from scipy.ndimage import gaussian_filter, map_coordinates

N = 181                                              # points across the polar map; 20N touches the middle of each side, 95W points down
LEV = [1000, 925, 850, 700, 500, 250, 200, 100, 50, 10]
TOP = [100, 70, 50, 40, 30, 20, 15, 10, 7, 5]        # levels the 3D vortex is built from
PAST, NORM = 60, 46                                  # days of measured past, days of normals after the run
# field: lowest value, step. One byte per point: value = lowest + step * byte
SCALE = {"t10": (-100, .6), "ta10": (-76.5, .6), "z10": (2620, 2.4), "w10": (0, 1), "z50": (1840, 1), "za50": (-102, .8), "z500": (460, .6), "za500": (-64, .5)}
EC = "https://storage.googleapis.com/ecmwf-open-data"
MODELS = {"gfs": "GFS", "ifs": "Euro", "aifs": "Euro AI", "gefs": "GFS Ensemble", "eps": "Euro Ensemble", "aifsens": "Euro AI Ensemble", "gefsx": "GFS Ensemble, 35 days"}
CLIM = pathlib.Path(__file__).with_name("strat-clim.npz")
SES = None


def get(u, a=None, b=None):
    global SES
    SES = SES or requests.Session()
    for k in range(6):
        try:
            r = SES.get(u, headers={"Range": f"bytes={a}-{b if b else ''}"} if a is not None else {}, timeout=40)
            if r.status_code in (403, 404): return None
            if r.ok: return r.content
        except requests.RequestException: pass
        time.sleep(1 + k)
    return None


def _points():
    x = (np.arange(N) / (N - 1) * 2 - 1) * np.tan(np.radians(35)); X, Y = np.meshgrid(x, x)
    return 90 - 2 * np.degrees(np.arctan(np.hypot(X, Y))), (np.degrees(np.arctan2(X, Y)) - 95) % 360
LAT, LON = _points()


def read(job):
    """One message: (job's key, {"p": polar map, "u": average around 60N, "c": average north of 65N})."""
    key, u, a, b = job; raw = get(u, a, b)
    if not raw: return key, None
    g = eccodes.codes_new_from_message(raw)
    try:
        v = eccodes.codes_get_values(g).reshape(eccodes.codes_get(g, "Nj"), eccodes.codes_get(g, "Ni")); d = eccodes.codes_get(g, "iDirectionIncrementInDegrees")
        x0, y0 = eccodes.codes_get(g, "longitudeOfFirstGridPointInDegrees"), eccodes.codes_get(g, "latitudeOfFirstGridPointInDegrees")
    finally: eccodes.codes_release(g)
    assert y0 == 90, "the map starts at the south"
    n = round(25 / d); w = np.cos(np.radians(90 - d * np.arange(n + 1))); w[0] = 0
    out = {"u": float(v[round(30 / d)].mean()), "c": float((v[:n + 1].mean(1) * w).sum() / w.sum())}
    if key[-1]: out["p"] = map_coordinates(np.concatenate([v, v[:, :1]], 1), [(90 - LAT) / d, ((LON - x0) % 360) / d], order=1, mode="nearest").astype("f4")
    return key, out


def noaa(u, want):
    """{(name, level): (first byte, last)} for the wanted messages of a NOAA file."""
    L = (get(u + ".idx") or b"").decode().splitlines(); o = {}
    for i, l in enumerate(L):
        p = l.split(":")
        if p[4].endswith(" mb") and (k := (p[3], int(float(p[4][:-3])) if "-" not in p[4] else -1)) in want and p[4][:-3] == str(k[1]): o[k] = (int(p[1]), int(L[i + 1].split(":")[1]) - 1 if i + 1 < len(L) else None)
    return o


def ecmwf(u, want):
    """{(name, level, member): (first byte, last)}. Member 0 = not an ensemble member."""
    o = {}
    for l in (get(u[:-5] + "index") or b"").decode().splitlines():
        q = json.loads(l)
        if q.get("levtype") == "pl" and (q["param"], int(q["levelist"])) in want: o[q["param"], int(q["levelist"]), int(q.get("number") or 0)] = (q["_offset"], q["_offset"] + q["_length"] - 1)
    return o


def files(m, d, h):
    a, z = d[:8], d[8:]
    if m == "gfs": return f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{a}/{z}/atmos/gfs.t{z}z.pgrb2.0p50.f{h:03d}"
    if m in ("gefs", "gefsx"): return f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{a}/{z}/atmos/pgrb2ap5/{{}}.t{z}z.pgrb2a.0p50.f{h:03d}"
    return f"{EC}/{a}/{z}z/" + {"ifs": "ifs/0p25/oper/{}0000-{}h-oper-fc", "aifs": "aifs-single/0p25/oper/{}0000-{}h-oper-fc", "eps": "ifs/0p25/enfo/{}0000-{}h-enfo-ef", "aifsens": "aifs-ens/0p25/enfo/{}0000-{}h-enfo-pf"}[m].format(d, h) + ".grib2"


HOURS = {"gfs": range(0, 385, 12), "ifs": range(0, 361, 12), "aifs": range(0, 361, 12), "gefs": range(0, 385, 24), "eps": range(0, 361, 24), "aifsens": range(0, 361, 24), "gefsx": range(0, 841, 24)}
GMEM = ["gec00"] + [f"gep{i:02d}" for i in range(1, 31)]


def ready(m, d):
    u = files(m, d, HOURS[m][-1]); u = u.format("gep30") + ".idx" if m[:4] == "gefs" else u + ".idx" if m == "gfs" else u[:-5] + "index"
    try: return requests.head(u, timeout=20).ok
    except requests.RequestException: return False


_C = {}
def clim(day, k):
    """The normal for a day: the year's average and its first three waves (strat_clim.py)."""
    if not _C: _C.update(np.load(CLIM))
    t = 2 * np.pi * ((day - dt.datetime(day.year, 1, 1)).total_seconds() / 86400) / 365.25
    return np.tensordot(np.array([1] + [f(i * t) for i in (1, 2, 3) for f in (np.cos, np.sin)]), _C[k].astype("f8"), 1)
def climmap(day, k):
    v = clim(day, k); return map_coordinates(np.concatenate([v, v[:, :1]], 1), [(90 - LAT) / 2.5, LON / 5], order=1, mode="nearest")


def pack(k, maps):
    lo, st = SCALE[k]; q = np.clip(np.round((np.stack(maps) - lo) / st), 0, 255).astype("u1")
    return gzip.compress(np.diff(q, axis=2, prepend=np.uint8(0)).astype("u1").tobytes(), 9, mtime=0)        # each row as steps from the point to its left: packs smaller


def vortex(D):
    """The 3D vortex for one time. Its edge at a level is the height line with the strongest wind along it (as in the research papers, which use
    potential vorticity). Returned: the outlines of 56 thin slices from 100 up to 5 mb, in tenths of a grid step."""
    import contourpy
    inside = (LAT > 25); area = np.cos(np.radians(90 - LAT) / 2) ** 4; full = area[LAT >= 20].sum(); S = []
    for l in TOP:
        z, w = gaussian_filter(D["HGT", l], 1.2), np.hypot(D["UGRD", l], D["VGRD", l]); q = np.sort(z[inside]); best = (0, None)
        for c in np.linspace(q[0], np.percentile(q, 75), 60)[3:]:
            a = area[inside & (z < c)].sum() / full                  # share of everything north of 20N: .09 is a circle at 70N, .36 one at 50N (sphere)
            if not .035 < a < .42: continue
            gz = np.hypot(*np.gradient(z)); band = inside & (np.abs(z - c) < np.maximum(gz, 1) * .7)
            if band.sum() > 20 and (s := w[band].mean()) > best[0]: best = (s, c)
        S.append(None if best[1] is None else (best[1] - z) / 300)
    p = np.log(np.array(TOP, float)); out = []
    for y in np.linspace(p[0], p[-1], 56):
        i = min(max(int(np.searchsorted(-p, -y, "right")) - 1, 0), len(p) - 2); f = (p[i] - y) / (p[i] - p[i + 1]); a, b = S[i], S[i + 1]
        if a is None or b is None: out.append([]); continue
        L = contourpy.contour_generator(z=np.where(inside, a * (1 - f) + b * f, -9)).lines(0.0); R = []
        for q in L:
            if len(q) < 14: continue
            q = np.round(q[::3] * 10).astype(int); R.append(q.ravel().tolist())
        out.append(R)
    return out


def run(m, d, X, maps=True):
    """Everything of one model's run: ({field: packed maps}, the part for live.json)."""
    t0 = time.time(); H = list(HOURS[m]); day = dt.datetime.strptime(d, "%Y%m%d%H"); E = m in ("gefs", "eps", "aifsens", "gefsx"); noaas = m[0] == "g"; J = []
    zname = "HGT" if noaas else "z" if m in ("aifs", "aifsens") else "gh"; T_, U_, V_ = ("TMP", "UGRD", "VGRD") if noaas else ("t", "u", "v")
    F = {(T_, 10), (U_, 10), (V_, 10), (zname, 10), (zname, 50), (zname, 500)}
    with cf.ThreadPoolExecutor(24) as y:
        if m == "gfs":
            for h, o in zip(H, y.map(lambda h: noaa(files(m, d, h), F | ({(n, l) for n in ("HGT", U_, V_) for l in TOP} if h % 24 == 0 else set())), H)): J += [((h, 0, *k, 1), files(m, d, h), *r) for k, r in o.items()]
        elif m[:4] == "gefs":
            A = [(h, g) for h in H for g in GMEM]
            for (h, g), o in zip(A, y.map(lambda q: noaa(files(m, d, q[0]).format(q[1]), {(U_, 10), (T_, 10)}), A)): J += [((h, g, *k, 0), files(m, d, h).format(g), *r) for k, r in o.items()]
            if m == "gefs":
                W = F | {("HGT", l) for l in LEV}
                for h, o in zip(H, y.map(lambda h: noaa(files(m, d, h).format("geavg"), W), H)): J += [((h, "avg", *k, int(k in F)), files(m, d, h).format("geavg"), *r) for k, r in o.items()]
        else:
            if not maps: F = {(U_, 10)}
            for h, o in zip(H, y.map(lambda h: ecmwf(files(m, d, h), F), H)): J += [((h, k[2], *k[:2], int(maps)), files(m, d, h), *r) for k, r in o.items()]
    if not J: raise RuntimeError("nothing found")
    G, S, C = {}, {}, {}
    for k, r in X.map(read, J, chunksize=4):
        if r is None: continue
        h, who, n, l, _ = k; f = 1 / 9.80665 if n == "z" else 1; S[h, who, n, l] = r["u"] * f; C[h, who, n, l] = r["c"] * f
        if "p" in r: a = G.setdefault((h, n, l), [0, 0]); a[0] = a[0] + r["p"] * f; a[1] += 1
    miss = len(J) - len(S); who = sorted({k[1] for k in S if k[1] != "avg"}, key=str); print(m, d, len(J), "messages,", miss, "missing,", len(who), "members,", round(time.time() - t0), "s", flush=True)
    if miss > len(J) * .01: raise RuntimeError(f"{miss} messages missing")
    num = lambda T, n, g, off=0: [None if (v := T.get((h, g, n, 10))) is None else round(v + off, 1) for h in H]
    e = {"run": d, "hours": H, "u": [num(S, U_, g) for g in who]}
    if (H[-1], who[0], T_, 10) in C: e["t"] = [num(C, T_, g, -273.15) for g in who]
    if m == "gefs":
        e["cap"] = [[round(float((C[h, "avg", "HGT", l] - clim(day + dt.timedelta(hours=h), "capm")[i]) / max(clim(day + dt.timedelta(hours=h), "caps")[i], 1)), 2) for i, l in enumerate(LEV)] for h in H]
    B = {}
    if maps and m != "gefsx":
        M = {k: [] for k in SCALE}; top = {}
        for h in H:
            v = lambda n, l: G[h, n, l][0] / G[h, n, l][1]; t = day + dt.timedelta(hours=h); z10, z50, z5 = (v(zname, l) / 10 for l in (10, 50, 500)); c = v(T_, 10) - 273.15
            for k, x in (("t10", c), ("ta10", c - (climmap(t, "t10") - 273.15)), ("z10", z10), ("w10", np.hypot(v(U_, 10), v(V_, 10)) * 2.23694), ("z50", z50), ("za50", z50 - climmap(t, "z50") / 10), ("z500", z5), ("za500", z5 - climmap(t, "z500") / 10)): M[k].append(x)
        B = {k: pack(k, x) for k, x in M.items()}; e["maps"] = {k: list(SCALE[k]) for k in SCALE}
        if m == "gfs": B["vortex"] = gzip.compress(json.dumps({"hours": [h for h in H if h % 24 == 0], "v": [vortex({(n, l): G[h, n, l][0] for n in ("HGT", U_, V_) for l in TOP}) for h in H if h % 24 == 0]}, separators=(",", ":")).encode(), 9, mtime=0)
    return B, e


def measured(old, X):
    """What happened: the GFS's own starting point at 00Z of each of the last days. Days already known are not read again."""
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None); J = []; W = {("UGRD", 10), ("TMP", 10)} | {("HGT", l) for l in LEV}; o = {k: v for k, v in (old or {}).items() if k >= f"{now - dt.timedelta(days=PAST):%Y%m%d}"}
    for i in range(PAST + 1):
        d = f"{now - dt.timedelta(days=i):%Y%m%d}"
        if d not in o: u = files("gfs", d + "00", 0); J += [((d, 0, *k, 0), u, *r) for k, r in noaa(u, W).items()]
    G = {}
    for k, r in X.map(read, J, chunksize=2):
        if r: G.setdefault(k[0], {})[k[2:4]] = r
    for d, g in G.items():
        if len(g) < len(W): continue
        t = dt.datetime.strptime(d, "%Y%m%d"); m, s = clim(t, "capm"), clim(t, "caps")
        o[d] = {"u": round(g["UGRD", 10]["u"], 1), "t": round(g["TMP", 10]["c"] - 273.15, 1), "cap": [round(float((g["HGT", l]["c"] - m[i]) / max(s[i], 1)), 2) for i, l in enumerate(LEV)]}
    return dict(sorted(o.items()))


def turned(e, last=360):
    """Share of an ensemble's members whose wind turns to the east on any day of the run (to day 15, the same for every ensemble)."""
    n = [i for i, h in enumerate(e["hours"]) if h <= last]; return round(100 * float(np.mean([min((m[i] for i in n if m[i] is not None), default=9) < 0 for m in e["u"]])))


class Store:
    def __init__(s, folder):
        s.f = folder and pathlib.Path(folder)
        if not s.f: import boto3; s.b = os.environ["R2_BUCKET"]; s.c = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"])
    def get(s, k):
        if s.f: p = s.f / k; return p.read_bytes() if p.exists() else None
        try: return s.c.get_object(Bucket=s.b, Key="strat/" + k)["Body"].read()
        except s.c.exceptions.NoSuchKey: return None
    def put(s, k, b, kind="application/json", keep=False, gz=False):
        if s.f: p = s.f / k; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b); return
        s.c.put_object(Bucket=s.b, Key="strat/" + k, Body=b, ContentType=kind, CacheControl="public, max-age=604800, immutable" if keep else "no-store", **({"ContentEncoding": "gzip"} if gz else {}))
    def tidy(s, live):
        """Maps of runs the page no longer shows; the newest old run stays a while for pages that are still open."""
        if s.f: return
        for m in MODELS:
            K = [o["Key"] for o in s.c.list_objects_v2(Bucket=s.b, Prefix=f"strat/{m}/").get("Contents", [])]; runs = sorted({k.split("/")[2] for k in K})
            for k in K:
                if k.split("/")[2] not in runs[-2:] and k.split("/")[2] != live.get(m, {}).get("run"): s.c.delete_object(Bucket=s.b, Key=k)


def main(folder=None, only=None):
    st = Store(folder); L = json.loads(st.get("live.json") or b"{}"); M = L.get("models", {}); now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None); new = []; bad = []
    runs = [f"{(now.replace(hour=now.hour // 12 * 12) - dt.timedelta(hours=12 * k)):%Y%m%d%H}" for k in range(5)]
    odds = L.get("odds", {})
    with cf.ProcessPoolExecutor(max(8, (os.cpu_count() or 2) * 4)) as X:
        for m in only or MODELS:
            d = next((d for d in runs if (m != "gefsx" or d[8:] == "00") and ready(m, d)), None)
            if not d or d <= M.get(m, {}).get("run", ""): continue
            try:
                B, e = run(m, d, X)
                for k, b in B.items(): st.put(f"{m}/{d}/{k}.bin", b, "application/json" if k == "vortex" else "application/octet-stream", True, True)
                M[m] = e; new.append(m)
            except Exception as x: bad.append(f"{m} {d}: {type(x).__name__}: {x}"); print("FAILED", bad[-1], flush=True)
        for m in ("gefs", "eps", "aifsens"):                                   # how the chance changed from run to run; the first time, the last 8 days are made afterwards
            o = odds.setdefault(m, {})
            if m in new: o[M[m]["run"]] = turned(M[m])
            if len(o) == 1 and m in new:
                for i in range(1, 9):
                    d = f"{dt.datetime.strptime(M[m]['run'], '%Y%m%d%H') - dt.timedelta(days=i):%Y%m%d%H}"
                    try: o[d] = turned(run(m, d, X, False)[1])
                    except Exception as x: print("no odds for", m, d, x, flush=True)
            odds[m] = dict(sorted(o.items())[-40:])
        if not new: print("nothing new"); return bad
        past = measured(L.get("past"), X)
    d0 = now.replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(days=PAST); D = [d0 + dt.timedelta(days=i) for i in range(PAST + NORM + 1)]
    norm = {"from": f"{d0:%Y%m%d}", **{k: [[round(float(v), 1) for v in clim(t, k)] for t in D] for k in ("uq", "tq")}}
    out = {"made": f"{now:%Y-%m-%dT%H:%MZ}", "n": N, "lev": LEV, "names": MODELS, "models": M, "odds": odds, "past": past, "norm": norm}
    st.put("live.json", json.dumps(out, separators=(",", ":")).encode()); st.tidy(M); print("made", new, flush=True); return bad


if __name__ == "__main__":
    b = main(sys.argv[1] if len(sys.argv) > 1 else None, sys.argv[2].split(",") if len(sys.argv) > 2 else None)
    if b: sys.exit("; ".join(b))
