"""Model soundings: GFS temperature, dew point and wind from the ground up to 100 mb at every airport, every 3 to 6
hours to 5 days. Runs on its own (soundings.yml) after each GFS run, reads only the upper-air messages it needs (HTTP byte
ranges from the GFS .idx on AWS), and writes one small JSON per state to R2: snd/gfs/{run}/{ST}.json + snd/gfs/latest.json."""
import os, sys, re, json, gzip, tempfile, time, datetime as dt, concurrent.futures as cf
import numpy as np, requests
sys.path.insert(0, os.path.dirname(__file__))
import models, ens

B = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
LEVELS = [1000, 975, 950, 925, 900, 850, 800, 750, 700, 650, 600, 550, 500, 450, 400, 350, 300, 250, 200, 150, 100]
VARS = {"TMP": "t", "RH": "r", "UGRD": "u", "VGRD": "v", "HGT": "z"}
HOURS = list(range(0, 72, 3)) + list(range(72, 121, 6))      # every 3 hours for 3 days (the "Why rain, and not snow?" card), then every 6

def url(run, f): return f"{B}/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{f:03d}"

def ask(u, tries=5, **k):
    """One download, tried again when the line drops or the server errors (one dropped line lost the whole 18Z set on Dec 31 2026)."""
    for n in range(tries):
        try:
            r = requests.get(u, **k); r.raise_for_status(); return r
        except requests.RequestException as e:
            if n == tries - 1: raise
            print("trying again:", type(e).__name__, flush=True); time.sleep(5 * 2 ** n)

def latest_run(now):
    t = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=4); t = t.replace(hour=t.hour // 6 * 6)
    for k in range(6):
        c = t - dt.timedelta(hours=6 * k)
        if requests.head(url(c, HOURS[-1]) + ".idx", timeout=30).status_code == 200: return c
    raise SystemExit("no complete GFS run")

def fetch_hour(run, f):
    """Byte ranges for TMP/RH/UGRD/VGRD/HGT on our levels, plus surface pressure, 2 m temp/dew point and 10 m wind."""
    idx = ask(url(run, f) + ".idx", timeout=60).text.splitlines()
    rows = [l.split(":") for l in idx]
    want = []
    for i, r in enumerate(rows):
        var, lev = r[3], r[4]
        m = re.fullmatch(r"(\d+) mb", lev)
        ok = (var in VARS and m and int(m.group(1)) in LEVELS) or (var == "PRES" and lev == "surface") or \
             (var in ("TMP", "DPT") and lev == "2 m above ground") or (var in ("UGRD", "VGRD") and lev == "10 m above ground")
        if ok:
            a = int(r[1]); b = int(rows[i + 1][1]) - 1 if i + 1 < len(rows) else ""
            want.append((a, b))
    # merge neighbouring ranges into few requests
    want.sort(); merged = []
    for a, b in want:
        if merged and merged[-1][1] != "" and a <= merged[-1][1] + 1: merged[-1] = (merged[-1][0], b)
        else: merged.append((a, b))
    def get(rg): return ask(url(run, f), headers={"Range": f"bytes={rg[0]}-{rg[1]}"}, timeout=120).content
    with cf.ThreadPoolExecutor(8) as pool: blob = b"".join(pool.map(get, merged))
    import xarray as xr
    fd, fn = tempfile.mkstemp(suffix=".grib2"); os.write(fd, blob); os.close(fd)
    try:
        def ds(**flt): return xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": "", "filter_by_keys": flt})
        P = ds(typeOfLevel="isobaricInhPa").load()
        sfc = ds(typeOfLevel="surface", shortName="sp").load()
        t2 = ds(typeOfLevel="heightAboveGround", level=2).load()
        w10 = ds(typeOfLevel="heightAboveGround", level=10).load()
    finally: os.remove(fn)
    return P, sfc, t2, w10

def dewpoint(tc, rh):
    rh = np.clip(rh, 1, 100); a, b = 17.625, 243.04
    g = np.log(rh / 100) + a * tc / (b + tc); return b * g / (a - g)

def main():
    models.load_airports(); A = models.AIRPORTS
    run = latest_run(dt.datetime.utcnow()); tag = f"{run:%Y%m%d%H}"
    print("GFS run", run, "airports", len(A), flush=True)
    lat = np.array([a["lat"] for a in A]); lon = np.array([a["lon"] for a in A])
    out = {a["id"]: {"t": [], "d": [], "u": [], "v": [], "z": [], "s": []} for a in A}
    iy = ix = None; levs = None
    for f in HOURS:
        P, sfc, t2, w10 = fetch_hour(run, f)
        if iy is None:
            la, lo = P.latitude.values, P.longitude.values
            iy, ix = ens.land_ix(float(la[0]), float(la[1] - la[0]), len(la), float(lo[0]), float(lo[1] - lo[0]), len(lo), lat, lon)
        P = P.sel(isobaricInhPa=[l for l in LEVELS if l in P.isobaricInhPa.values]); levs = [int(x) for x in P.isobaricInhPa.values]
        T = P["t"].values[:, iy, ix] - 273.15; R = P["r"].values[:, iy, ix]; U = P["u"].values[:, iy, ix] * 1.944; V = P["v"].values[:, iy, ix] * 1.944
        Z = P["gh"].values[:, iy, ix]; D = dewpoint(T, R)
        sp = sfc["sp"].values[iy, ix] / 100; st = t2["t2m"].values[iy, ix] - 273.15; sd = t2["d2m"].values[iy, ix] - 273.15
        su = w10["u10"].values[iy, ix] * 1.944; sv = w10["v10"].values[iy, ix] * 1.944
        for k, a in enumerate(A):
            o = out[a["id"]]
            o["t"].append([round(float(x), 1) for x in T[:, k]]); o["d"].append([round(float(x), 1) for x in D[:, k]])
            o["u"].append([int(round(float(x))) for x in U[:, k]]); o["v"].append([int(round(float(x))) for x in V[:, k]])
            o["z"].append([int(round(float(x))) for x in Z[:, k]])
            o["s"].append([round(float(sp[k]), 1), round(float(st[k]), 1), round(float(sd[k]), 1), int(round(float(su[k]))), int(round(float(sv[k])))])
        print("hour", f, "done", flush=True)
    import boto3
    from botocore.config import Config
    s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], region_name="auto", config=Config(request_checksum_calculation="when_required"))
    bk = os.environ["R2_BUCKET"]
    by = {}
    for a in A: by.setdefault(a["st"], []).append(a["id"])
    for stt, ids in by.items():
        body = json.dumps({"run": run.isoformat(), "levels": levs, "hours": HOURS, "ap": {i: out[i] for i in ids}}, separators=(",", ":")).encode()
        s3.put_object(Bucket=bk, Key=f"snd/gfs/{tag}/{stt}.json", Body=gzip.compress(body), ContentType="application/json", ContentEncoding="gzip", CacheControl="public, max-age=3600")
    s3.put_object(Bucket=bk, Key="snd/gfs/latest.json", Body=json.dumps({"tag": tag, "run": run.isoformat(), "base": os.environ.get("R2_PUBLIC_URL", "") + f"/snd/gfs/{tag}"}).encode(),
                  ContentType="application/json", CacheControl="public, max-age=300")
    # keep two days of runs (under 20 MB each): the balloon page compares each launch with the run from before it
    keep = {f"{run - dt.timedelta(hours=6 * k):%Y%m%d%H}" for k in range(9)}
    keys = [o["Key"] for pg in s3.get_paginator("list_objects_v2").paginate(Bucket=bk, Prefix="snd/gfs/") for o in pg.get("Contents", [])
            if re.match(r"snd/gfs/\d{10}/", o["Key"]) and o["Key"].split("/")[2] not in keep]
    for i in range(0, len(keys), 900): s3.delete_objects(Bucket=bk, Delete={"Objects": [{"Key": k} for k in keys[i:i + 900]]})
    print("published", tag, len(by), "states", flush=True)

if __name__ == "__main__": main()
