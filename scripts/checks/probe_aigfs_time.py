"""When does each AI GFS file appear, and is there a faster place to get it than NOMADS?
Prints the Last-Modified time of a spread of forecast hours for the last few runs on NOMADS and on NCEP's other
server (ftpprd), and checks a few possible NOAA cloud buckets."""
import datetime as dt, requests, re
now = dt.datetime.utcnow()
def head(u):
    try:
        r = requests.head(u, timeout=20, allow_redirects=True)
        return r.status_code, r.headers.get("Last-Modified", ""), r.headers.get("Content-Length", "")
    except Exception as e: return type(e).__name__, "", ""
t = now.replace(minute=0, second=0, microsecond=0); t = t.replace(hour=(t.hour // 6) * 6)
for host in ("https://nomads.ncep.noaa.gov/pub/data/nccf/com", "https://ftpprd.ncep.noaa.gov/data/nccf/com"):
    for k in range(0, 4):
        run = t - dt.timedelta(hours=6 * k)
        for mdl, path in (("aigfs", "aigfs/prod/aigfs.{d}/{h}/model/atmos/grib2/aigfs.t{h}z.{kind}.f{f:03d}.grib2"),):
            out = []
            for kind in ("sfc", "pres"):
                for f in (0, 6, 96, 192, 288, 384):
                    u = f"{host}/" + path.format(d=f"{run:%Y%m%d}", h=f"{run:%H}", kind=kind, f=f)
                    s, lm, n = head(u + ".idx"); s2, lm2, n2 = head(u)
                    out.append(f"{kind} f{f:03d} idx {s} {lm[17:25]} grib {s2} {lm2[17:25]} {int(n2 or 0) // 1048576}MB")
            print(host.split("/")[2], mdl, f"{run:%d %HZ}", " | ".join(out), flush=True)
        r = requests.get(f"{host}/aigefs/prod/aigefs.{run:%Y%m%d}/{run:%H}/mem000/model/atmos/grib2/", timeout=30) if k < 2 else None
        if r is not None and r.ok:
            ts = re.findall(r"aigefs\.t\d\dz\.(?:pres|sfc)\.f(\d{3})\.grib2</a>\s+(\S+ \S+)", r.text)
            print(host.split("/")[2], "aigefs mem000", f"{run:%d %HZ}", ts[:2], "...", ts[-2:], flush=True)
    r = requests.get(f"{host}/aigfs/prod/aigfs.{t:%Y%m%d}/{t:%H}/model/atmos/grib2/", timeout=30)
    print(host.split("/")[2], "listing", r.status_code, len(r.text))
for b in ("noaa-nws-aigfs-pds", "noaa-aigfs-pds", "noaa-nws-aigefs-pds", "noaa-nws-graphcastgfs-pds", "noaa-oar-mlwp-data", "noaa-nws-hgefs-pds", "noaa-aigefs-pds"):
    try:
        r = requests.get(f"https://{b}.s3.amazonaws.com/?list-type=2&max-keys=8&delimiter=/", timeout=20)
        print("bucket", b, r.status_code, re.findall(r"<Prefix>([^<]+)</Prefix>", r.text)[:12])
        if r.ok:
            for pre in (f"aigfs.{t:%Y%m%d}/", f"graphcastgfs.{t:%Y%m%d}/"):
                r2 = requests.get(f"https://{b}.s3.amazonaws.com/?list-type=2&max-keys=6&prefix={pre}", timeout=20)
                print("   ", pre, re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)", r2.text)[:6])
    except Exception as e: print("bucket", b, type(e).__name__)
