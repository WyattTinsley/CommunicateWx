import datetime as dt, traceback, requests, re
def sec(x): print(f"\n===== {x}", flush=True)
def ls(u, n=40):
    try:
        r = requests.get(u, timeout=40); names = re.findall(r'href="([^"]+)"', r.text); print(u, r.status_code, len(names), names[:n]); return names
    except Exception as e: print(u, e); return []
sec("DWD crawl")
for u in ["https://opendata.dwd.de/weather/nwp/v1/", "https://opendata.dwd.de/weather/nwp/v1/m/", "https://opendata.dwd.de/weather/nwp/v1/m/icon/", "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/", "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/00/"]:
    ls(u, 30)
sec("DWD deeper")
base = "https://opendata.dwd.de/weather/nwp/v1/"
top = ls(base, 5)
for d in [x for x in top if x.endswith("/") and not x.startswith("..")][:6]:
    sub = ls(base + d, 12)
    for d2 in [x for x in sub if x.endswith("/") and not x.startswith("..")][:3]:
        ls(base + d + d2, 12)
sec("GEFS hours (0p5 a, 0p25 s) HEAD")
for f in (0, 120, 240, 246, 300, 384):
    for prod, fn in (("pgrb2ap5", "geavg.t00z.pgrb2a.0p50"), ("pgrb2sp25", "geavg.t00z.pgrb2s.0p25"), ("pgrb2bp5", "geavg.t00z.pgrb2b.0p50")):
        u = f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.20261215/00/atmos/{prod}/{fn}.f{f:03d}"
        print(prod, f, requests.head(u, timeout=30).status_code)
sec("GEFS a inventory (full) + spread")
from herbie import Herbie
H = Herbie(dt.datetime(2026,12,15,0), model="gefs", product="atmos.5", member="avg", fxx=120, verbose=False, save_dir="/tmp/herbie")
inv = H.inventory(); print(inv[~inv.level.str.contains("mb")][["variable","level"]].to_string()[:3000])
H = Herbie(dt.datetime(2026,12,15,0), model="gefs", product="atmos.5", member="spr", fxx=120, verbose=False, save_dir="/tmp/herbie"); print("spr", H.grib)
sec("IFS/AIFS surface params")
for mdl in ("ifs", "aifs"):
    H = Herbie(dt.datetime(2026,12,15,0), model=mdl, product="oper", fxx=120, verbose=False, save_dir="/tmp/herbie")
    inv = H.inventory(); print(mdl, H.grib); print(sorted(set(inv[inv.levtype=="sfc"].param)))
    print(sorted(set(f"{p}{l}" for p, l in zip(inv[inv.levtype=="pl"].param, inv[inv.levtype=="pl"].levelist) if str(l) in ("500","850","250","1000"))))
sec("IFS max hour / steps")
for f in (240, 246, 360):
    u = f"https://storage.googleapis.com/ecmwf-open-data/20261215/00z/ifs/0p25/oper/20261215000000-{f}h-oper-fc.grib2"; print("ifs", f, requests.head(u).status_code)
for f in (240, 360, 372):
    u = f"https://storage.googleapis.com/ecmwf-open-data/20261215/00z/aifs-single/0p25/oper/20261215000000-{f}h-oper-fc.grib2"; print("aifs", f, requests.head(u).status_code)
sec("RRFS / HRRR / RAP via herbie")
import herbie, pkgutil, herbie.models as hm
for mdl, prods in (("rrfs", [None, "prs", "nat", "natlev", "prslev"]), ("hrrr", ["sfc"]), ("rap", ["awp130pgrb"])):
    for prod in prods:
        for back in range(0, 12, 3):
            t = dt.datetime.utcnow().replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=back + 3)
            try:
                kw = dict(model=mdl, fxx=3, verbose=False, save_dir="/tmp/herbie")
                if prod: kw["product"] = prod
                H = Herbie(t, **kw); print(mdl, prod, t, H.grib); 
                if H.grib: break
            except Exception as e: print(mdl, prod, type(e).__name__, str(e)[:160]); break
sec("RRFS NOMADS listing")
ls("https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/", 10)
ls("https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/v1.0/", 10)
