import requests, re
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.20261216/06/"
for f in ("rrfs.t06z.2dfld.3km.f012.conus.grib2.idx", "rrfs.t06z.prslev.3km.f012.conus.grib2.idx", "rrfs.t06z.2dfld.3km.f000.conus.grib2.idx"):
    t = requests.get(B + f, timeout=30).text
    want = ["TMP:2 m", "DPT:2 m", "MSLET", "PRMSL", "MSLMA", "UGRD:10 m", "GUST", "APCP", "CAPE:surface", "PWAT", "TCDC:entire", "CRAIN", "CSNOW", "CICEP", "CFRZR", "HGT:500 mb", "HGT:1000 mb", "TMP:850 mb", "REFC", "ASNOW"]
    print(f, len(t.splitlines())); print({w: (w in t) for w in want})
    print([l for l in t.splitlines() if any(k in l for k in ("APCP", "sea level", "REFC", "TCDC"))][:12])
