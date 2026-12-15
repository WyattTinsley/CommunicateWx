"""Probe model data sources from a runner (prints what exists)."""
import datetime as dt, sys, traceback, requests, re
now = dt.datetime.utcnow()
def run_candidates(step, n=6):
    t = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=3)
    t = t.replace(hour=(t.hour // step) * step)
    return [t - dt.timedelta(hours=step * k) for k in range(n)]
def sec(x): print(f"\n===== {x}", flush=True)

def herbie(label, step, **kw):
    sec(label)
    try:
        from herbie import Herbie
        for c in run_candidates(step):
            try:
                H = Herbie(c, verbose=False, save_dir="/tmp/herbie", **kw)
                if H.grib:
                    print("run found", c, "grib:", H.grib, flush=True)
                    idx = H.inventory()
                    print("inventory rows:", len(idx))
                    print(idx[["variable", "level"]].drop_duplicates().head(60).to_string()[:3500])
                    return H
            except Exception as e:
                print("  cand", c, type(e).__name__, str(e)[:100])
    except Exception:
        traceback.print_exc()

for label, step, kw in [
    ("GEFS avg 0p25", 6, dict(model="gefs", product="atmos.25", member="avg", fxx=24)),
    ("GEFS avg 0p5", 6, dict(model="gefs", product="atmos.5", member="avg", fxx=24)),
    ("GEFS c00 0p25", 6, dict(model="gefs", product="atmos.25", member="c00", fxx=24)),
    ("HRRR sfc", 1, dict(model="hrrr", product="sfc", fxx=6)),
    ("NAM conusnest", 6, dict(model="nam", product="conusnest.hiresnest", fxx=6)),
    ("NAM awphys", 6, dict(model="nam", product="awphys", fxx=6)),
    ("IFS oper", 12, dict(model="ifs", product="oper", fxx=24)),
    ("AIFS", 12, dict(model="aifs", product="oper", fxx=24)),
    ("CMC gdps", 12, dict(model="gdps", fxx=24)),
]:
    herbie(label, step, **kw)

sec("herbie model list")
try:
    import herbie, pkgutil, herbie.models as hm
    print([m.name for m in pkgutil.iter_modules(hm.__path__)])
except Exception as e: print(e)

sec("ecmwf-opendata")
try:
    import subprocess; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ecmwf-opendata"], check=False)
    from ecmwf.opendata import Client
    for src in ("ecmwf", "aws"):
        for model in ("ifs", "aifs-single", "aifs-ens"):
            try:
                c = Client(source=src, model=model)
                print(src, model, "latest:", c.latest(type="fc", step=24, param="2t", stream="oper" if model != "aifs-ens" else "enfo"))
            except Exception as e: print(src, model, type(e).__name__, str(e)[:120])
except Exception: traceback.print_exc()

sec("CMC GDPS dd.weather.gc.ca")
for hh in ("12", "00"):
    try:
        r = requests.get(f"https://dd.weather.gc.ca/today/model_gem_global/15km/grib2/lat_lon/{hh}/024/", timeout=30)
        print(hh, r.status_code, re.findall(r'href="([^"]+)"', r.text)[:12])
    except Exception as e: print(hh, e)

sec("DWD ICON")
for u in ["https://opendata.dwd.de/weather/nwp/icon/grib/00/t_2m/", "https://opendata.dwd.de/weather/nwp/icon/grib/12/t_2m/",
          "https://opendata.dwd.de/weather/nwp/icon/grib/12/"]:
    try:
        r = requests.get(u, timeout=30); print(u, r.status_code, re.findall(r'href="([^"]+)"', r.text)[:10])
    except Exception as e: print(u, e)

sec("NAM aws layout")
for u in ["https://noaa-nam-pds.s3.amazonaws.com/?list-type=2&prefix=nam.&delimiter=/&max-keys=5",
          "https://noaa-gefs-pds.s3.amazonaws.com/?list-type=2&prefix=gefs.&delimiter=/&max-keys=3"]:
    try: r = requests.get(u, timeout=30); print(u, r.status_code, r.text[:500])
    except Exception as e: print(u, e)
