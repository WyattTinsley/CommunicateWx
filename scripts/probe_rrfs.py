import requests, re
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod/rrfs.20261216/"
for h in ("00", "06"):
    r = requests.get(B + h + "/", timeout=30); fs = re.findall(r'href="([^"?/]+)"', r.text)
    pats = sorted({re.sub(r"f\d{3}", "fXXX", f) for f in fs if not f.endswith(".idx")})
    print(h, len(fs)); print("\n".join(pats))
    mx = max([int(m) for m in re.findall(r"prslev\.3km\.f(\d{3})\.conus", " ".join(fs))] or [0]); print("max prslev conus hour", mx)
    c = [f for f in fs if "prslev" in f and "f012" in f and "conus" in f and f.endswith(".idx")]
    if c:
        t = requests.get(B + h + "/" + c[0], timeout=30).text
        print(c[0]); want = ["TMP:2 m", "DPT:2 m", "MSLET", "PRMSL", "UGRD:10 m", "GUST", "APCP", "CAPE:surface", "PWAT", "TCDC:entire", "CRAIN", "CSNOW", "CICEP", "CFRZR", "HGT:500 mb", "HGT:1000 mb", "TMP:850 mb", "REFC"]
        print({w: (w in t) for w in want}); print([l for l in t.splitlines() if "APCP" in l or "sea level" in l][:6])
