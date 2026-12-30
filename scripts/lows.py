"""Low tracks for the Models page (site/implus.js): every ensemble member's low pressure centers, every 6 hours to day 10.
Reads only the sea level pressure of each member (byte ranges, NOAA's open copy on Amazon, ECMWF's on Google), finds the lows and links
them into tracks. Output: lows/{gefs,eps}/{run}.json = {"hours": [...], "n": members, "m": [[track, ...] per member]},
track = [index of its first hour, lat*10, lon*10, mb, lat*10, lon*10, mb, ...].
python scripts/lows.py            runs that are complete and not made yet
python scripts/lows.py gefs 2026122918 out.json      one run into a file"""
import concurrent.futures as cf, datetime as dt, json, os, sys, time
import eccodes, numpy as np, requests
from scipy.ndimage import gaussian_filter, minimum_filter, uniform_filter

W, E, S, N = -145, -50, 15, 65                       # the US window of the map (LIM in imap.js)
SES = requests.Session()
SES.mount("https://", requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=16))


def get(u, a=None, b=None):
    for k in range(4):
        try:
            r = SES.get(u, headers={"Range": f"bytes={a}-{b if b is not None else ''}"} if a is not None else {}, timeout=25)
            if r.status_code in (403, 404): return None
            r.raise_for_status(); return r.content
        except requests.RequestException:
            time.sleep(1 + k)
    return None


def window(msg):
    g = eccodes.codes_new_from_message(msg)
    try:
        v = eccodes.codes_get_values(g).reshape(eccodes.codes_get(g, "Nj"), eccodes.codes_get(g, "Ni"))
        x0, y0, d = eccodes.codes_get(g, "longitudeOfFirstGridPointInDegrees"), eccodes.codes_get(g, "latitudeOfFirstGridPointInDegrees"), eccodes.codes_get(g, "iDirectionIncrementInDegrees")
    finally: eccodes.codes_release(g)
    a, i = round((y0 - N) / d), round(((W - x0) % 360) / d)
    return np.take(v[a:a + round((N - S) / d) + 1], range(i, i + round((E - W) / d) + 1), axis=1, mode="wrap") / 100


def centers(p):
    """Lows: the lowest point within 2 degrees on a smoothed map (raw sea level pressure is ragged over mountains, the Euro's most of all),
    at least 1.5 mb under the average of the 10 degrees around it. The pressure written is the model's own, barely smoothed."""
    q = gaussian_filter(p, 3.5); m = uniform_filter(q, 41); v = gaussian_filter(p, 1)
    low = (q == minimum_filter(q, 17)) & (m - q > 1.5); low[:4] = low[-4:] = False; low[:, :4] = low[:, -4:] = False
    return [(N - y / 4, W + x / 4, float(v[max(0, y - 2):y + 3, max(0, x - 2):x + 3].min()), float(m[y, x] - q[y, x])) for y, x in zip(*np.nonzero(low))]


def gefs(job):
    d, m, h = job; u = f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d[:8]}/{d[8:]}/atmos/pgrb2sp25/{m}.t{d[8:]}z.pgrb2s.0p25.f{h:03d}"; L = (get(u + ".idx") or b"").decode().splitlines()
    for i, l in enumerate(L):
        if ":PRMSL:" in l:
            b = get(u, int(l.split(":")[1]), int(L[i + 1].split(":")[1]) - 1 if i + 1 < len(L) else None)
            return job, centers(window(b)) if b else None
    return job, None


def eps(job):
    u, m, h, a, n = job; b = get(u, a, a + n - 1); return job, centers(window(b)) if b else None


def link(steps):
    """Tracks of one member: each low goes to the nearest one 6 hours later, closest pairs first."""
    done, live = [], []
    for i, L in enumerate(steps):
        pairs = sorted((np.hypot((q[1] - t[-1][1]) * np.cos(np.radians(q[0])), q[0] - t[-1][0]), a, b) for a, t in enumerate(live) for b, q in enumerate(L or []))
        ua, ub, nxt = set(), set(), []
        for r, a, b in pairs:
            if r > 5.4 or a in ua or b in ub: continue      # 5.4 degrees of latitude in 6 hours is about 60 mph
            ua.add(a); ub.add(b); live[a].append(L[b]); nxt.append(live[a])
        done += [t for a, t in enumerate(live) if a not in ua]
        live = nxt + [[i, q] for b, q in enumerate(L or []) if b not in ub]
    # a real storm lasts at least 12 hours and is at least 4 mb deep at some point; the rest is noise over mountains and in flat patterns
    return [[t[0], *(round(v) for q in t[1:] for v in (q[0] * 10, q[1] * 10, q[2]))] for t in done + live if len(t) >= 4 and max(q[3] for q in t[1:]) >= 4]


def make(model, d):
    hours = list(range(0 if model == "eps" else 6, (145 if model == "eps" and d[8:] in ("06", "18") else 241), 6))
    with cf.ProcessPoolExecutor(max(4, (os.cpu_count() or 2) * 5)) as x:
        if model == "gefs":
            names = ["gec00"] + [f"gep{i:02d}" for i in range(1, 31)]; jobs, fn = [(d, m, h) for h in hours for m in names], gefs
        else:
            jobs, fn = [], eps; base = f"https://storage.googleapis.com/ecmwf-open-data/{d[:8]}/{d[8:]}z/ifs/0p25/enfo/{d}0000-"
            with cf.ThreadPoolExecutor(8) as y: idx = list(y.map(lambda h: get(f"{base}{h}h-enfo-ef.index"), hours))
            for h, t in zip(hours, idx):
                for l in (t or b"").decode().splitlines():
                    if '"msl"' in l:
                        q = json.loads(l)
                        if q["param"] == "msl" and q["type"] in ("cf", "pf"): jobs.append((f"{base}{h}h-enfo-ef.grib2", int(q.get("number") or 0), h, q["_offset"], q["_length"]))
        got = {(j[1], j[2]): c for j, c in x.map(fn, jobs, chunksize=4)}
    if model == "eps": names = sorted({j[1] for j in jobs}) or [0]      # 50 members; the unperturbed run is the Euro itself and isn't in these files
    miss = sum(got.get((m, h)) is None for m in names for h in hours)
    if miss > len(names) * len(hours) * .02: raise SystemExit(f"{model} {d}: {miss} maps missing, not saved")
    out = {"hours": hours, "n": len(names), "m": [link([got.get((m, h)) for h in hours]) for m in names]}
    print(model, d, "missing", miss, "tracks", sum(map(len, out["m"])), flush=True); return json.dumps(out, separators=(",", ":"))


def ready(model, d):
    if model == "gefs": return requests.head(f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d[:8]}/{d[8:]}/atmos/pgrb2sp25/gep30.t{d[8:]}z.pgrb2s.0p25.f240.idx", timeout=20).ok
    return requests.head(f"https://storage.googleapis.com/ecmwf-open-data/{d[:8]}/{d[8:]}z/ifs/0p25/enfo/{d}0000-{144 if d[8:] in ('06', '18') else 240}h-enfo-ef.index", timeout=20).ok


if __name__ == "__main__":
    if len(sys.argv) > 3:
        open(sys.argv[3], "w").write(make(sys.argv[1], sys.argv[2])); sys.exit()
    import boto3
    c, b = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"]), os.environ["R2_BUCKET"]
    have = {o["Key"] for m in ("gefs", "eps") for o in c.list_objects_v2(Bucket=b, Prefix=f"lows/{m}/").get("Contents", [])}
    now = dt.datetime.now(dt.timezone.utc); runs = [(now - dt.timedelta(hours=now.hour % 6 + 6 * k)).strftime("%Y%m%d%H") for k in range(6)]
    for m in ("gefs", "eps"):
        for d in runs:
            k = f"lows/{m}/{d}.json"
            if k not in have and ready(m, d):
                try: c.put_object(Bucket=b, Key=k, Body=make(m, d).encode(), ContentType="application/json", CacheControl="public, max-age=86400")
                except (SystemExit, Exception) as e: print(m, d, "failed:", e, flush=True)
    old = (now - dt.timedelta(days=4)).strftime("%Y%m%d%H")                    # the map keeps fewer runs than this
    for k in have:
        if k.rsplit("/", 1)[1][:10] < old: c.delete_object(Bucket=b, Key=k)
