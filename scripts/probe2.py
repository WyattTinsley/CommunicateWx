import re, requests
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/"
r = requests.get(B, timeout=60); d = re.findall(r'aigfs\.\d{8}', r.text)[-1]
for hh in ("12", "06"):
    g = f"{B}{d}/{hh}/model/atmos/grib2/"; t = requests.get(g, timeout=60).text
    print("URL", g, len(t)); print(t[:1500])
    names = sorted(set(re.findall(r'aigfs\.t\d\dz\.[a-z0-9]+\.f\d{3}\.grib2(?:\.idx)?', t)))
    print(len(names), names[:6], names[-4:])
    for nm in [n for n in names if n.endswith(".idx") and ".f012." in n][:3]:
        print("== IDX", nm); print(requests.get(g + nm, timeout=60).text[:3000])
    for nm in [n for n in names if n.endswith(".f012.grib2")][:3]:
        print("SIZE", nm, requests.head(g + nm, timeout=60).headers.get("content-length"))
    if names: break
