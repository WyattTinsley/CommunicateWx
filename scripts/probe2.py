import datetime as dt, traceback, requests, re
now = dt.datetime.utcnow()
def sec(x): print(f"\n===== {x}", flush=True)
def last(step, lag=4):
    t = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=lag); return t.replace(hour=(t.hour // step) * step)
from herbie import Herbie
sec("IFS inventory columns")
try:
    H = Herbie(dt.datetime(2026,12,15,0), model="ifs", product="oper", fxx=24, verbose=False, save_dir="/tmp/herbie")
    inv = H.inventory(); print(list(inv.columns)); print(inv.head(60).to_string()[:3500])
except Exception: traceback.print_exc()
sec("AIFS inventory")
try:
    H = Herbie(dt.datetime(2026,12,15,0), model="aifs", product="oper", fxx=24, verbose=False, save_dir="/tmp/herbie")
    inv = H.inventory(); print(list(inv.columns)); print(inv[[c for c in inv.columns if c in ("param","levtype","levelist","step")]].drop_duplicates().head(80).to_string()[:3500])
except Exception: traceback.print_exc()
sec("IFS hours available (HTTP HEAD)")
for f in (0, 6, 144, 240, 360):
    for res in ("0p25","0p1"):
        u = f"https://storage.googleapis.com/ecmwf-open-data/20261215/00z/ifs/{res}/oper/20261215000000-{f}h-oper-fc.grib2"
        r = requests.head(u, timeout=30); print(res, f, r.status_code, r.headers.get("content-length"))
sec("GDPS test")
try:
    from herbie import Herbie as HH
    for var, lev in (("AirTemp","AGL-2m"),("Pressure","MSL"),("PrecipType-Instant","Sfc"),("Precip-Accum6h","Sfc"),("GeopotentialHeight","IsbL-0500")):
        try:
            H = HH(dt.datetime(2026,12,15,0), model="gdps", variable=var, level=lev, fxx=24, verbose=False, save_dir="/tmp/herbie")
            print(var, lev, H.grib)
            ds = H.xarray(); print(ds)
        except Exception as e: print(var, lev, type(e).__name__, str(e)[:200])
except Exception: traceback.print_exc()
sec("GDPS dir listing")
for u in ["https://dd.weather.gc.ca/20261215/WXO-DD/model_gdps/15km/00/024/"]:
    r = requests.get(u, timeout=30); names = re.findall(r'href="([^"]+)"', r.text); print(u, r.status_code, len(names)); print([n for n in names if "RAIN" in n.upper() or "PRECIP" in n.upper() or "TEMP" in n.upper()][:30])
sec("NAM")
try:
    r = requests.get("https://noaa-nam-pds.s3.amazonaws.com/?list-type=2&prefix=nam.20261215/&max-keys=15", timeout=30); print(re.findall(r"<Key>([^<]+)", r.text))
    r = requests.get("https://noaa-nam-pds.s3.amazonaws.com/?list-type=2&prefix=nam.20261215/nam.t12z.awphys&max-keys=5", timeout=30); print(re.findall(r"<Key>([^<]+)", r.text))
    r = requests.get("https://noaa-nam-pds.s3.amazonaws.com/?list-type=2&delimiter=/&max-keys=5&start-after=nam.20261213", timeout=30); print(re.findall(r"<Prefix>([^<]+)", r.text))
except Exception: traceback.print_exc()
for prod in ("awphys", "conusnest.hiresf", "awip32"):
    try:
        H = Herbie(dt.datetime(2026,12,15,6), model="nam", product=prod, fxx=6, verbose=False, save_dir="/tmp/herbie"); print(prod, H.grib)
        if H.grib: print(H.inventory()[["variable","level"]].drop_duplicates().head(40).to_string()[:1500])
    except Exception as e: print(prod, type(e).__name__, str(e)[:200])
sec("DWD crawl")
for u in ["https://opendata.dwd.de/weather/nwp/", "https://opendata.dwd.de/weather/nwp/icon/", "https://opendata.dwd.de/weather/nwp/icon/grib/", "https://opendata.dwd.de/weather/nwp/icon-eu/grib/", "https://opendata.dwd.de/weather/nwp/icon/grib/00/"]:
    try:
        r = requests.get(u, timeout=30); print(u, r.status_code, re.findall(r'href="([^"]+)"', r.text)[:25])
    except Exception as e: print(u, e)
