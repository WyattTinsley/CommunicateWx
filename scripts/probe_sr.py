"""Which short-range models can Herbie reach right now, and what fields do they carry?"""
import datetime as dt, traceback
from herbie import Herbie
now = dt.datetime.utcnow().replace(minute=0, second=0, microsecond=0)
def tryit(label, **kw):
    for back in range(2, 12):
        run = now - dt.timedelta(hours=back)
        if kw.pop("_6h", False) or label.startswith(("nam", "rrfs")): run = run.replace(hour=(run.hour // 6) * 6)
        try:
            H = Herbie(run, verbose=False, **kw)
            if H.grib:
                print(f"OK {label} run {run:%Y%m%d%H} src={H.grib}", flush=True)
                try:
                    idx = H.inventory()
                    want = ["TMP:2 m", "DPT:2 m", "MSLMA", "PRMSL", "UGRD:10 m", "GUST", "APCP", "CAPE:surface", "PWAT", "TCDC:entire", "CRAIN", "CSNOW", "CICEP", "CFRZR", "HGT:500 mb", "HGT:1000 mb", "TMP:850 mb", "TMP:925 mb", "TMP:700 mb", "REFC", "ASNOW", "WEASD"]
                    s = "\n".join(idx["search_this"].astype(str))
                    print("   has:", {w: (w in s) for w in want})
                    print("   APCP lines:", [l for l in s.splitlines() if "APCP" in l][:4])
                    print("   MSL lines:", [l for l in s.splitlines() if "mean sea level" in l][:4])
                except Exception as e: print("   inventory failed", e)
                return
        except Exception as e:
            pass
    print("NO", label)
tryit("hrrr f018", model="hrrr", product="sfc", fxx=18)
tryit("hrrr f048", model="hrrr", product="sfc", fxx=48, _6h=True)
tryit("nam nest", model="nam", product="conusnest.hiresf", fxx=24)
tryit("rrfs prslev", model="rrfs", product="prslev", fxx=24, member="control", domain="conus")
tryit("rrfs natlev", model="rrfs", product="natlev", fxx=24)
tryit("hrdps", model="hrdps", product="continental/2.5km", fxx=24)
