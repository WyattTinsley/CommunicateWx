import requests, re
def ls(u, n=30):
    try:
        r = requests.get(u, timeout=40); names = re.findall(r'href="([^"]+)"', r.text); print(u, r.status_code, len(names), names[:n]); return names
    except Exception as e: print(u, e); return []
b = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/T_2M/r/"
d = ls(b, 20)
for x in [y for y in d if y.endswith("/") and not y.startswith("..")][-2:]:
    d2 = ls(b + x, 20)
    for y in [z for z in d2 if z.endswith("/") and not z.startswith("..")][:2]:
        d3 = ls(b + x + y, 12)
        for z in [w for w in d3 if w.endswith("/") and not w.startswith("..")][:1]:
            ls(b + x + y + z, 12)
for v in ("PMSL", "TOT_PREC", "CLCT", "U_10M"):
    ls(f"https://opendata.dwd.de/weather/nwp/v1/m/icon/p/{v}/r/", 6)
