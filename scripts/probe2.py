import datetime as dt, traceback, requests, re, json
def sec(x): print(f"\n===== {x}", flush=True)
def ls(u, n=40, flt=None):
    try:
        r = requests.get(u, timeout=40); names = re.findall(r'href="([^"]+)"', r.text)
        if flt: names = [x for x in names if re.search(flt, x)]
        print(u, r.status_code, len(names), names[:n]); return names
    except Exception as e: print(u, e); return []
sec("ICON files")
b = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
for v in ("T_2M", "CLCT", "PMSL", "TOT_PREC"):
    ls(b + v + "/", 6)
n = ls(b + "T_2M/", 6)
sec("ICON var list")
print([x for x in ls(b, 200) if re.match(r"(T_2M|TD_2M|U_10M|V_10M|VMAX_10M|PMSL|TOT_PREC|CLCT|CAPE_ML|HSURF|T|FI|U|V|RELHUM|QV|PS)/", x)])
sec("AICON")
ls("https://opendata.dwd.de/weather/nwp/v1/m/aicon/p/", 100)
sec("GDPS files")
names = ls("https://dd.weather.gc.ca/20261215/WXO-DD/model_gdps/15km/00/024/", 400)
print(sorted({re.sub(r"^\d+T\d+Z_MSC_GDPS_|_LatLon.*$", "", x) for x in names}))
sec("GDPS max hour")
for f in (240, 243, 360):
    r = requests.head(f"https://dd.weather.gc.ca/20261215/WXO-DD/model_gdps/15km/00/{f:03d}/20261215T00Z_MSC_GDPS_AirTemp_AGL-2m_LatLon0.15_PT{f:03d}H.grib2"); print(f, r.status_code)
sec("IFS 0p25 index")
r = requests.get("https://storage.googleapis.com/ecmwf-open-data/20261215/00z/ifs/0p25/oper/20261215000000-24h-oper-fc.index", timeout=40)
rows = [json.loads(l) for l in r.text.splitlines()]
print(len(rows), rows[0])
print(sorted({(x["param"], x.get("levtype")) for x in rows if x.get("levtype") == "sfc"}))
print(sorted({x["param"] + x.get("levelist", "") for x in rows if x.get("levtype") == "pl" and x.get("levelist") in ("500", "850", "250", "1000")}))
sec("AIFS 0p25 index")
r = requests.get("https://storage.googleapis.com/ecmwf-open-data/20261215/00z/aifs-single/0p25/oper/20261215000000-24h-oper-fc.index", timeout=40)
rows = [json.loads(l) for l in r.text.splitlines()]; print(len(rows), sorted({(x["param"], x.get("levtype")) for x in rows if x.get("levtype") == "sfc"}))
sec("RRFS NOMADS")
d = ls("https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.20261215/", 30)
for x in d[1:3]:
    sub = ls("https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.20261215/" + x, 30)
    for y in sub[1:2]:
        ls("https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.20261215/" + x + y, 40)
sec("HRRR hours")
for f in (0, 18, 19, 48):
    print(f, requests.head(f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.20261215/conus/hrrr.t12z.wrfsfcf{f:02d}.grib2").status_code)
