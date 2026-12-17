"""Which gust / CAPE / height fields does each ensemble publish? Prints matching index rows."""
import json, datetime as dt, requests
now = dt.datetime.utcnow() - dt.timedelta(hours=10)
run = now.replace(hour=(now.hour // 12) * 12, minute=0, second=0, microsecond=0)
G = "https://storage.googleapis.com/ecmwf-open-data"
for path, kind in (("ifs", "ef"), ("aifs-ens", "pf")):
    u = f"{G}/{run:%Y%m%d}/{run:%H}z/{path}/0p25/enfo/{run:%Y%m%d%H}0000-24h-enfo-{kind}.index"
    r = requests.get(u, timeout=60); s = set()
    for l in r.text.splitlines():
        try: j = json.loads(l)
        except Exception: continue
        if j.get("levtype") != "pl" or j.get("levelist") in ("500", "850"): s.add((j["param"], j.get("levtype"), j.get("levelist")))
    print(path, r.status_code, sorted(s, key=str))
N = "https://nomads.ncep.noaa.gov/pub/data/nccf/com"
for u in (f"{N}/naefs/prod/cmce.{run:%Y%m%d}/{run:%H}/pgrb2ap5/cmc_gep01.t{run:%H}z.pgrb2a.0p50.f024.idx",
          f"{N}/aigefs/prod/aigefs.{run:%Y%m%d}/{run:%H}/mem001/model/atmos/grib2/aigefs.t{run:%H}z.sfc.f024.grib2.idx",
          f"{N}/aigefs/prod/aigefs.{run:%Y%m%d}/{run:%H}/mem001/model/atmos/grib2/aigefs.t{run:%H}z.pres.f024.grib2.idx",
          f"{N}/gens/prod/gefs.{run:%Y%m%d}/{run:%H}/atmos/pgrb2ap5/gep01.t{run:%H}z.pgrb2a.0p50.f024.idx",
          f"{N}/gens/prod/gefs.{run:%Y%m%d}/{run:%H}/atmos/pgrb2bp5/gep01.t{run:%H}z.pgrb2b.0p50.f024.idx"):
    r = requests.get(u, timeout=60)
    rows = [":".join(x.split(":")[3:5]) for x in r.text.splitlines()]
    print(u.split("/")[-1], r.status_code, len(rows), [x for x in rows if any(k in x for k in ("GUST", "CAPE", "TCDC", "PWAT", "TMAX", "TMIN", "HGT:500", "TMP:850"))])
