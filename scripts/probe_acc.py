"""Probe: which accumulated precip / snow fields each source has (run totals vs 6 h buckets)."""
import re, datetime as dt, requests, json
now = dt.datetime.utcnow()
def get(u):
    try: return requests.get(u, timeout=60)
    except Exception as e: print("  ERR", u, type(e).__name__); return None
def grep(u, pat=r"APCP|ASNOW|WEASD|SNOD|ACPCP|SNOWC|FRZR|FROZR|CPOFP|TSNOWP|SNOWLR|SDWE"):
    r = get(u); print("==", u, r and r.status_code)
    if r is not None and r.ok:
        for l in r.text.splitlines():
            if re.search(pat, l): print("  ", l)
d = (now - dt.timedelta(hours=8)); d = d.replace(hour=(d.hour // 6) * 6)
N = "https://nomads.ncep.noaa.gov/pub/data/nccf/com"
for f in (6, 12, 252):
    grep(f"{N}/gfs/prod/gfs.{d:%Y%m%d}/{d:%H}/atmos/gfs.t{d:%H}z.pgrb2.0p25.f{f:03d}.idx")
for f in (12, 252):
    grep(f"{N}/gens/prod/gefs.{d:%Y%m%d}/{d:%H}/atmos/pgrb2ap5/geavg.t{d:%H}z.pgrb2a.0p50.f{f:03d}.idx")
for f in (12,):
    for kind in ("sfc", "pres"):
        grep(f"{N}/aigfs/prod/aigfs.{d:%Y%m%d}/{d:%H}/model/atmos/grib2/aigfs.t{d:%H}z.{kind}.f{f:03d}.grib2.idx")
# ECMWF open data index params
e = d.replace(hour=(d.hour // 12) * 12)
for path in ("ifs", "aifs-single"):
    r = get(f"https://storage.googleapis.com/ecmwf-open-data/{e:%Y%m%d}/{e:%H}z/{path}/0p25/oper/{e:%Y%m%d%H}0000-12h-oper-fc.index")
    if r is not None and r.ok:
        ps = sorted({json.loads(l).get("param") + ":" + json.loads(l).get("levtype") for l in r.text.splitlines() if l.strip()})
        print("==", path, ps)
# GDPS listing
g = d.replace(hour=(d.hour // 12) * 12)
for u in (f"https://dd.weather.gc.ca/today/model_gdps/15km/{g:%H}/012/", f"https://dd.weather.gc.ca/model_gdps/15km/{g:%H}/012/",
          f"https://dd.weather.gc.ca/{g:%Y%m%d}/WXO-DD/model_gdps/15km/{g:%H}/012/"):
    r = get(u); print("==", u, r and r.status_code)
    if r is not None and r.ok:
        ns = sorted(set(re.findall(r'MSC_GDPS_([A-Za-z0-9\-]+_[A-Za-z0-9\-]+)_', r.text)))
        print("  ", [n for n in ns if re.search("Precip|Snow|Rain|Frz|Ice|Pellet|Type|WEQ|Accum", n, re.I)])
        print("   all:", len(ns))
