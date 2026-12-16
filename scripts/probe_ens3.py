"""Third ensemble probe: GEPS (MSC + NAEFS mirror on NOMADS) and AIGEFS raw listings."""
import re, datetime as dt, requests
now = dt.datetime.utcnow()
def get(u):
    try: return requests.get(u, timeout=60)
    except Exception as e: print("  ERR", u, type(e).__name__); return None
def ls(u, show=40):
    r = get(u)
    if r is None: return []
    ns = [n for n in re.findall(r'href="([^"]+)"', r.text) if not n.startswith(("?", "/", "http"))]
    print(u, r.status_code, len(r.text), len(ns), ns[:show]); return ns
def size(u):
    try: return requests.head(u, timeout=30).headers.get("content-length")
    except Exception as e: return type(e).__name__
for u in ("https://dd.weather.gc.ca/ensemble/geps/grib2/raw/00/024/", "https://dd.weather.gc.ca/ensemble/geps/grib2/raw/", "https://dd.weather.gc.ca/ensemble/", "https://dd.weather.gc.ca/"):
    ls(u, 60)
N = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/"
top = ls(N, 200)
ls(N + "naefs/prod/", 60)
for d in sorted([x for x in ls(N + "naefs/prod/", 0) if x.startswith("cmce.")])[-1:]:
    hh = ls(N + f"naefs/prod/{d}", 10)
    for h in hh[:1]:
        sub = ls(N + f"naefs/prod/{d}{h}", 10)
        for s in sub:
            ns = ls(N + f"naefs/prod/{d}{h}{s}", 15)
            for x in [n for n in ns if n.endswith(".idx") and "f024" in n][:1]:
                print("IDX", x, size(N + f"naefs/prod/{d}{h}{s}" + x[:-4])); print(get(N + f"naefs/prod/{d}{h}{s}" + x).text[:2500])
            hrs = sorted({int(m) for m in re.findall(r"\.f(\d{3})", " ".join(ns))}); print(" hours", hrs[:4], hrs[-4:], "members", sorted({m for m in re.findall(r"cmc_ge(p\d\d|c00)", " ".join(ns))})[:30])
A = N + "aigefs/prod/"
days = sorted(x for x in ls(A, 10) if x.startswith("aigefs."))
for d in days[-1:]:
    for hh in ls(A + d, 10)[:1]:
        for p in ("mem001/model/atmos/grib2/", "ensstat/products/atmos/grib2/"):
            r = get(A + d + hh + p); print("RAW", A + d + hh + p, r.status_code if r else None, (r.text[:1500] if r is not None else ""))
