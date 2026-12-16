import re, requests
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/"
def ls(u):
    r = requests.get(u, timeout=60); print("GET", u, r.status_code)
    return re.findall(r'href="([^"?/][^"]*)"', r.text) if r.ok else []
days = ls(B + "aigfs/prod/"); d = days[-1]
for hh in ("12/", "18/"):
    g = B + f"aigfs/prod/{d}{hh}model/atmos/grib2/"; files = ls(g); print(len(files), files[:12], files[-6:])
    for f in [x for x in files if x.endswith(".idx")][:0]: pass
    for nm in [x for x in files if (".f006." in x or ".f012." in x) and x.endswith(".idx")][:4]:
        print("== IDX", nm); print(requests.get(g + nm, timeout=60).text[:2500])
    big = [x for x in files if x.endswith(".f006.grib2") or x.endswith(".f012.grib2")]
    for nm in big[:4]:
        h = requests.head(g + nm, timeout=60); print("SIZE", nm, h.headers.get("content-length"))
    hrs = sorted({int(m) for m in re.findall(r"\.f(\d{3})\.grib2$", " ".join(files).replace(" ", "\n"), re.M)})
    print("hours", hrs[:8], "...", hrs[-5:], len(hrs))
e = ls(B + f"aigefs/prod/{days[-1].replace('aigfs','aigefs')}18/ensstat/products/"); print(e)
for s in [x for x in e if x.endswith("/")][:3]:
    l = ls(B + f"aigefs/prod/{days[-1].replace('aigfs','aigefs')}18/ensstat/products/{s}"); print(s, l[:20])
    for s2 in [x for x in l if x.endswith("/")][:3]:
        l2 = ls(B + f"aigefs/prod/{days[-1].replace('aigfs','aigefs')}18/ensstat/products/{s}{s2}"); print(s2, l2[:16], len(l2))
