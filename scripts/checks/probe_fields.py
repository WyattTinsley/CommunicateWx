"""Which severe/winter fields the GFS and HRRR files carry (from their .idx inventories)."""
import requests, datetime as dt, re
now = dt.datetime.utcnow()
g = (now - dt.timedelta(hours=6)).replace(minute=0, second=0, microsecond=0); g = g.replace(hour=g.hour // 6 * 6)
h = (now - dt.timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
urls = {"GFS f024": f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{g:%Y%m%d}/{g:%H}/atmos/gfs.t{g:%H}z.pgrb2.0p25.f024.idx",
        "HRRR sfc f06": f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{h:%Y%m%d}/conus/hrrr.t{h:%H}z.wrfsfcf06.grib2.idx"}
pat = re.compile(r":(HLCY|VUCSH|VVCSH|MXUPHL|UPHL|SNOD|WEASD|TMAX|TMIN|USTM|VSTM|HGT:cloud base|CAPE|CIN|LCL|HPBL|UGRD:500 mb|VGRD:500 mb|UGRD:10 m|MXUPHL|LTNG|REFD|RETOP|MAXUVV|MAXREF|HAIL)")
for name, u in urls.items():
    try:
        t = requests.get(u, timeout=30).text
        lines = [":".join(l.split(":")[3:6]) for l in t.splitlines() if pat.search(l)]
        print(f"== {name} ({len(t.splitlines())} records)"); [print("  ", l) for l in sorted(set(lines))]
    except Exception as e: print(name, e)
