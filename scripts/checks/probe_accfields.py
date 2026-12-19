"""Run-total precipitation and snow records in the HRRR and RRFS files (exact .idx wording at 6, 24 and 30 hours)."""
import requests, datetime as dt, re
now = dt.datetime.utcnow()
h = (now - dt.timedelta(hours=3)).replace(minute=0, second=0, microsecond=0); h = h.replace(hour=h.hour // 6 * 6)
r = (now - dt.timedelta(hours=4)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=r.hour // 6 * 6)
pat = re.compile(r":(APCP|WEASD|ASNOW|SNOD|FRZR|FROZR|GUST|SNOWC|CSNOW|TSNOWP|SSRUN)")
for f in (6, 24, 30):
    urls = {f"HRRR {h:%HZ} sfc f{f:02d}": f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{h:%Y%m%d}/conus/hrrr.t{h:%H}z.wrfsfcf{f:02d}.grib2.idx",
            f"RRFS {r:%HZ} 2dfld f{f:03d}": f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.{r:%Y%m%d}/{r:%H}/rrfs.t{r:%H}z.2dfld.3km.f{f:03d}.conus.grib2.idx"}
    for name, u in urls.items():
        try:
            q = requests.get(u, timeout=40); t = q.text if q.ok else ""
            print(f"== {name} (HTTP {q.status_code}, {len(t.splitlines())} records)")
            for l in t.splitlines():
                if pat.search(l): print("  ", ":".join(l.split(":")[3:7]))
        except Exception as e: print(name, type(e).__name__, e)
