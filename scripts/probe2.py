import requests, re, traceback
def ls(u, n=30, flt=None):
    r = requests.get(u, timeout=40); names = re.findall(r'href="([^"]+)"', r.text)
    if flt: names = [x for x in names if re.search(flt, x)]
    print(u, r.status_code, len(names), names[:n]); return names
B = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
for v in ("T", "FI", "U", "CLAT", "CLON", "HSURF", "ELAT"):
    try:
        d = ls(B + v + "/", 8)
        for x in [y for y in d if y.endswith("/") and not y.startswith("..")][:2]:
            d2 = ls(B + v + "/" + x, 8)
            for y in [z for z in d2 if z.endswith("/") and not z.startswith("..")][-1:]:
                d3 = ls(B + v + "/" + x + y, 8)
                for w in [z for z in d3 if z.endswith("/") and not z.startswith("..")][:2]:
                    ls(B + v + "/" + x + y + w, 14)
    except Exception: traceback.print_exc()
import xarray as xr, numpy as np
for v in ("CLAT", "CLON"):
    try:
        d = ls(B + v + "/", 5)
    except Exception: pass
