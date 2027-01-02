"""Reads the newest GFS, Euro, Euro AI and ensemble forecasts (public NOAA and ECMWF files), cut to our US map.

Only the pieces we need are downloaded (byte ranges from each file's index). A piece that should be there but isn't
raises an error, so a run is never made from half of its data."""
import fcntl, json, os, tempfile, time, threading, numpy as np, requests, eccodes
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"; GEFS = "https://noaa-gefs-pds.s3.amazonaws.com"; EC = "https://storage.googleapis.com/ecmwf-open-data"
NOMADS = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs/prod"         # NOAA's own server, for GFS hours the cloud copy is late with
def fresh():
    """New connections (each worker process needs its own)."""
    global S
    S = requests.Session(); S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=32))
fresh()
LAT = np.arange(56, 17.9, -.25); LON = np.arange(-140, -54.9, .25)      # 153 x 341, a little more than the maps show
SOUTH = os.environ.get("CWX_AREA") == "sh"                      # hemi.py's second part, the southern hemisphere: the world is read upside down and with v turned around, so a low there looks like one up here and everything we do to a run fits
if os.environ.get("CWX_AREA") in ("nh", "sh"): LAT = np.arange(90, -.1, -.5); LON = np.arange(-180, 180.1, .5)      # hemi.py: the northern hemisphere, 181 x 721
IN = (slice(16, 137), slice(48, 301))                                  # the part our AI was trained on: 52 to 22 N, 128 to 65 W
KEYS = ("t2", "msl", "z5", "t85", "pr")
DET = {"ifs": "ifs", "aifs": "aifs-single"}

AI_NOW = ("https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod", "https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod"); KEPT = os.path.join(tempfile.gettempdir(), "nomads-kept")
def kept(u, rng):
    """NOMADS shuts a machine out for a while after too many requests, however small. Its AI GFS files are each fetched once, whole (90 MB, 3 seconds), and all
    readers on this machine take their pieces from that copy. The last 5 GB stay. None: not out yet. False: no copy, ask the server for the piece itself."""
    p = os.path.join(KEPT, u.split("/prod/")[1].replace("/", "_"))
    try:
        os.makedirs(KEPT, exist_ok=True)
        with open(p + ".lock", "w") as l:
            fcntl.flock(l, fcntl.LOCK_EX)
            if not os.path.exists(p):
                with S.get(u, timeout=60) as r:
                    if r.status_code == 404: return None
                    if r.status_code != 200 or len(r.content) != int(r.headers.get("Content-Length", len(r.content))): return False
                    with open(p + ".part", "wb") as o: o.write(r.content)
                    os.replace(p + ".part", p)
                F = sorted((e for e in os.scandir(KEPT) if e.name.endswith("grib2")), key=lambda e: e.stat().st_mtime, reverse=True); n = 0
                for e in F:
                    n += e.stat().st_size
                    if n > 5e9: os.remove(e.path)
            with open(p, "rb") as o:
                if not rng: return o.read()
                o.seek(int(rng[0])); return o.read() if rng[1] in ("", None) else o.read(int(rng[1]) - int(rng[0]) + 1)
    except (OSError, requests.RequestException): return False

def get(u, rng=None, tries=6, most=90):
    """The bytes, or None if the file isn't out. most: seconds for one try, because a server can also drip a file for an hour."""
    if u.startswith(AI_NOW) and (rng or u.endswith(".idx")) and (b := kept(u, rng)) is not False: return b
    for k in range(tries):
        try:
            with S.get(u, headers={"Range": "bytes=%s-%s" % rng} if rng else {}, timeout=min(60, most), stream=True) as r:
                if r.status_code == 404: return None
                if r.status_code in (200, 206):
                    t = time.time(); B = []
                    for x in r.iter_content(1 << 18):
                        B.append(x)
                        if time.time() - t > most: raise requests.Timeout("too slow")
                    return b"".join(B)
        except requests.RequestException: pass
        time.sleep(2 ** k)
    raise IOError(f"could not read {u}")

def values(b):
    h = eccodes.codes_new_from_message(b)
    try: v = eccodes.codes_get_values(h).reshape(eccodes.codes_get(h, "Nj"), eccodes.codes_get(h, "Ni")); return v[::-1] if SOUTH else v, eccodes.codes_get(h, "longitudeOfFirstGridPointInDegrees")
    finally: eccodes.codes_release(h)

def crop(b, seen=None):
    v, l0 = values(b); seen and seen(v, l0); i = ((90 - LAT) * 4).round().astype(int); j = (((LON - l0) % 360) * 4).round().astype(int) % v.shape[1]
    return v[np.ix_(i, j)].astype("f4")

def half(b, seen=None):
    """The GFS ensemble's half-degree grid, brought to the quarter-degree map."""
    v, l0 = values(b); seen and seen(v, l0); i = np.arange(int((90 - LAT[0]) * 2), int((90 - LAT[-1]) * 2) + 1); j = np.arange(int((LON[0] + 360 - l0) * 2), int((LON[-1] + 360 - l0) * 2) + 1)
    a = v[np.ix_(i, j)]; o = np.empty((len(LAT), len(LON)), "f4"); o[::2, ::2] = a; o[1::2, ::2] = (a[1:] + a[:-1]) / 2; o[:, 1::2] = (o[:, :-1:2] + o[:, 2::2]) / 2
    return o

NOAA = {("TMP", "2 m above ground"): "t2", ("PRMSL", "mean sea level"): "msl", ("HGT", "500 mb"): "z5", ("TMP", "850 mb"): "t85"}
def noaa(u, h, cut, keys=KEYS, seen=None):
    ix = get(u + ".idx")
    if not ix: return {}
    L = [l.split(":") for l in ix.decode().strip().split("\n")]; o = {}
    for a, l in enumerate(L):
        k = "pr" if l[3] == "APCP" and l[5].startswith(f"{h-6}-{h} hour acc") else NOAA.get((l[3], l[4]))
        if k in keys and k not in o:
            b = get(u, (l[1], int(L[a + 1][1]) - 1 if a + 1 < len(L) else ""))
            if b: o[k] = cut(b, (lambda v, l0, k=k: seen(k, v, l0)) if seen else None)
    return o
def gfs_url(d, h, src=0): return f"{(GFS, NOMADS)[src]}/gfs.{d:%Y%m%d}/{d:%H}/atmos/gfs.t{d:%H}z.pgrb2.0p25.f{h:03d}"
def gefs_url(d, h, n): return f"{GEFS}/gefs.{d:%Y%m%d}/{d:%H}/atmos/pgrb2ap5/gep{n:02d}.t{d:%H}z.pgrb2a.0p50.f{h:03d}"
def ec_url(d, h, m, kind): return f"{EC}/{d:%Y%m%d}/{d:%H}z/{m}/0p25/{'oper' if kind == 'fc' else 'enfo'}/{d:%Y%m%d%H}0000-{h}h-{'oper' if kind == 'fc' else 'enfo'}-{kind}"

def ec_list(d, h, m, kind):
    """[(field, member, url, byte range, scale)]; 'tp' is the total since the start of the run."""
    u = ec_url(d, h, m, kind); ix = get(u + ".index"); J = []
    if not ix: return J
    for l in ix.decode().strip().split("\n"):
        q = json.loads(l); p = q["param"]; lv = str(q.get("levelist", ""))
        if kind != "fc" and q["type"] != "pf": continue
        k = {"2t": "t2", "msl": "msl", "tp": "tp"}.get(p) if q["levtype"] == "sfc" else "z5" if lv == "500" and p in ("gh", "z") else "t85" if lv == "850" and p == "t" else None
        if k: J.append((k, int(q.get("number", 0) or 0), u + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1), 1 / 9.80665 if p == "z" else 1000 if p == "tp" and m == "ifs" else 1))
    return J

def listed(u):
    """Is this NOMADS file out? One look at its folder answers for every hour, and all readers on this machine share it for 20 seconds."""
    d, n = u.rsplit("/", 1); p = os.path.join(KEPT, d.split("/prod/")[1].replace("/", "_") + ".list")
    try:
        os.makedirs(KEPT, exist_ok=True)
        with open(p + ".lock", "w") as l:
            fcntl.flock(l, fcntl.LOCK_EX); L = open(p).read() if os.path.exists(p) else ""
            if f'"{n}"' not in L and (not L or time.time() - os.path.getmtime(p) > 20):      # a file that was there stays there
                r = S.get(d + "/", timeout=30)
                if r.status_code == 200: L = r.text
                with open(p, "w") as o: o.write(L or " ")                                 # refused: nobody asks again for 20 seconds
    except OSError: return S.head(u, timeout=30).status_code == 200
    return f'"{n}"' in L
def there(urls):
    """Are all of these out? A dropped connection counts as "not yet": whoever asks will ask again."""
    try: return all(listed(u) if u.startswith(AI_NOW) else S.head(u, timeout=30).status_code == 200 for u in urls)
    except requests.RequestException: return False
def out(d, h, m):
    """Is this model's hour h out? Index and data, because the index can land first."""
    if m == "gfs": return any(there([gfs_url(d, h, s) + x for x in (".idx", "")]) for s in (0, 1))
    if m == "aicon": import aicon; return aicon.out(d, h)
    if m == "aigfs": return there([aig_url(d, h, k) + x for k in ("sfc", "pres") for x in (".idx", "")]) or there([aig_url(d, h, k, 1) + x for k in ("sfc", "pres") for x in (".idx", "")])
    return there([ec_url(d, h, DET[m], "fc") + x for x in (".index", ".grib2")])

def need(o, what):
    miss = [k for k in KEYS if k not in o or not np.isfinite(o[k]).all()]
    if miss: raise IOError(f"{what}: missing {miss}")
    return o

AIG = ("https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod", "https://noaa-nws-graphcastgfs-pds.s3.amazonaws.com")      # newest runs, then NOAA's archive
def aig_url(d, h, kind, src=0): return f"{AIG[src]}/aigfs.{d:%Y%m%d}/{d:%H}/model/atmos/grib2/aigfs.t{d:%H}z.{kind}.f{h:03d}.grib2"
def mean_url(d, h, kind): return f"{AIG[0].replace('aigfs', 'aigefs')}/aigefs.{d:%Y%m%d}/{d:%H}/ensstat/products/atmos/grib2/aigefs.t{d:%H}z.{kind}.avg.f{h:03d}.grib2"      # the average of NOAA's AI ensemble (31 forecasts)
def aigfs(d, h):
    """NOAA's AI GFS. NOMADS counts requests, so neighbouring fields are read in one go."""
    o = {}; old = (datetime.now(timezone.utc).replace(tzinfo=None) - d.replace(tzinfo=None)).days > 2      # practice runs: only the archive has it, and NOMADS makes them wait
    for kind in ("sfc", "pres"):
        src, ix = next(((s, x) for s in ((1, 0) if old else (0, 1)) if (x := get(aig_url(d, h, kind, s) + ".idx"))), (0, None))
        if not ix: return {}
        L = [l.split(":") for l in ix.decode().strip().split("\n")]; W = {}; end = lambda a: int(L[a + 1][1]) - 1 if a + 1 < len(L) else ""
        for a, l in enumerate(L):
            k = "pr" if l[3] == "APCP" and l[5].startswith(f"{h-6}-{h} hour acc") else NOAA.get((l[3], l[4]))
            if k and k not in W: W[k] = a
        for g in ([sorted(W, key=W.get)] if kind == "sfc" else [[k] for k in W]):
            lo = int(L[W[g[0]]][1]); b = get(aig_url(d, h, kind, src), (lo, end(W[g[-1]])))
            for k in g: a = int(L[W[k]][1]) - lo; e = end(W[k]); o[k] = crop(b[a:e - lo + 1 if e != "" else None])
    return o

def single(d, h, m):
    """One model's fields at hour h. pr = rain and melted snow of the last 6 hours, in mm."""
    if m == "aicon": import aicon; return need({k: a for k, a in aicon.hour(d, h).items() if k in KEYS}, f"aicon {h}")
    if m == "aigfs": return need(aigfs(d, h), f"aigfs {h}")
    if m == "gfs": return need(noaa(gfs_url(d, h), h, crop) or noaa(gfs_url(d, h, 1), h, crop), f"gfs {h}")
    def read(hh, only=None): return {k: crop(get(u, r)) * s for k, _, u, r, s in ec_list(d, hh, DET[m], "fc") if not only or k == only}
    o = read(h)
    if "tp" in o:
        p = read(h - 6, "tp") if h > 6 else {"tp": 0 * o["tp"]}
        if "tp" in p: o["pr"] = np.maximum(o.pop("tp") - p["tp"], 0)
    return need(o, f"{m} {h}")

# members 0-49 Euro, 50-99 Euro AI, 100-129 GFS ensemble; FAM: 0 GFS, 1 Euro, 2 Euro AI
N = 130; FAM = np.r_[np.full(50, 1), np.full(50, 2), np.zeros(30, int)]
SC = {"t2": (100, 273.15), "msl": (5, 1e5), "z5": (10, 5500.), "pr": (20, 0.), "t85": (100, 273.15)}
def pack(k, a): s, o = SC[k]; return np.clip(np.round((a - o) * s), -32767, 32767).astype("i2")
def unpack(k, a): s, o = SC[k]; return a.astype("f4") / s + o

class Half:
    """The ensembles over the whole northern hemisphere (hemi.py), picked up while members() has each world map open anyway: per family the
    average, how strong single members' highs and lows are, and their mix of light and heavy rain."""
    def __init__(s): s.l = threading.Lock(); s.t = {}
    def add(s, k, f, i, v, l0, c=1):
        r = v.shape[1] // 720; j = (((np.arange(-180, 180.1, .5) - l0) % 360) * 2 * r).round().astype(int) % v.shape[1]; a = v[:180 * r + 1:r][:, j].astype("f4") * c; x = {f"m_{k}_{f}": a}
        if i % 7 == 0 and k in ("msl", "z5"): from scipy.ndimage import uniform_filter; x[f"d_{k}"] = np.float32((a - uniform_filter(a, 31, mode="nearest"))[40:141].std())
        if i % 7 == 0 and k in ("pr", "tp", "tp0"): x[f"a_{k}_{i}"] = a
        with s.l:
            for q, a in x.items(): n, t = s.t.get(q, (0, 0)); s.t[q] = n + 1, t + a
    def done(s, h):
        t = {k: a / n for k, (n, a) in s.t.items()}; o = {f"nh_{k[2:]}": a for k, a in t.items() if k[0] == "m" and k.split("_")[1] not in ("tp", "tp0")}; o.update({f"nh_{k}": a for k, a in t.items() if k[0] == "d"}); Q = []
        for f in (1, 2):
            if f"m_tp_{f}" in t and (h == 6 or f"m_tp0_{f}" in t): o[f"nh_pr_{f}"] = np.maximum(t[f"m_tp_{f}"] - (t[f"m_tp0_{f}"] if h > 6 else 0), 0)
        for k, a in t.items():
            if k.startswith("a_pr_"): Q.append(a)
            if k.startswith("a_tp_") and (h == 6 or "a_tp0_" + k[5:] in t): Q.append(np.maximum(a - (t["a_tp0_" + k[5:]] if h > 6 else 0), 0))
        if Q: o["nh_mix"] = np.stack([np.stack([np.sort(q[b].ravel()) for q in Q]).mean(0) for b in (slice(0, 131),)] + [np.resize(np.stack([np.sort(q[130:].ravel()) for q in Q]).mean(0), 131 * 721)]).astype("f4")
        return o

def members(d, h, fam):
    """Every member at hour h as {field: (130, lat, lon)} packed, plus which members are complete. fam: families to read."""
    X = {k: np.full((N, len(LAT), len(LON)), np.nan, "f4") for k in KEYS}; tot = {}; W = Half()
    with ThreadPoolExecutor(24) as T:
        J = [(k if hh == h else "tp0", b + n - 1, u, r, s) for b, m, kind, f in ((0, "ifs", "ef", 1), (50, "aifs-ens", "pf", 2)) if f in fam
             for hh in ((h, h - 6) if h > 6 else (h,)) for k, n, u, r, s in ec_list(d, hh, m, kind) if hh == h or k == "tp"]
        def one(j):
            k, i, u, r, s = j; b = get(u, r)
            if b is None: return
            a = crop(b, lambda v, l0: W.add(k, 1 + i // 50, i, v, l0, s)) * s
            if k in ("tp", "tp0"): tot[k, i] = a
            else: X[k][i] = a
        list(T.map(one, J))
        if 0 in fam:
            for n, o in enumerate(T.map(lambda n: noaa(gefs_url(d, h, n + 1), h, half, seen=lambda k, v, l0: W.add(k, 0, 100 + n, v, l0)), range(30))):
                for k, v in o.items(): X[k][100 + n] = v
    for (k, i), v in tot.items():
        if k == "tp" and (h == 6 or ("tp0", i) in tot): X["pr"][i] = np.maximum(v - (tot["tp0", i] if h > 6 else 0), 0)
    ok = np.isfinite(sum(X[k].mean((1, 2)) for k in KEYS))
    return {k: pack(k, np.nan_to_num(X[k], nan=SC[k][1])) for k in KEYS} | {"ok": ok} | W.done(h)
