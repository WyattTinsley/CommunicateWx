"""Probe where the ensembles live and how their files are laid out (prints only; used by the probe workflow)."""
import re, json, datetime as dt, requests
now = dt.datetime.utcnow()
def get(u, **k):
    try: return requests.get(u, timeout=60, **k)
    except Exception as e: print("  ERR", u, type(e).__name__); return None
def head(u):
    try: r = requests.head(u, timeout=30, allow_redirects=True); return r.status_code, r.headers.get("content-length")
    except Exception as e: return type(e).__name__, None

print("=== ECMWF open data (ifs enfo, aifs-ens enfo)")
for back in range(0, 3):
    d = (now - dt.timedelta(days=back)).strftime("%Y%m%d")
    for hh in ("00", "12"):
        for path in ("ifs/0p25/enfo", "aifs-ens/0p25/enfo"):
            r = get(f"https://storage.googleapis.com/ecmwf-open-data?prefix={d}/{hh}z/{path}/&max-keys=12")
            if r is None: continue
            keys = re.findall(r"<Key>([^<]+)</Key>", r.text)
            print(path, d, hh, len(keys), keys[:6])
            idxs = [k for k in keys if k.endswith(".index")]
            if idxs:
                base = "https://storage.googleapis.com/ecmwf-open-data/" + idxs[0].rsplit("-", 2)[0]
                print("  base", base, "first", idxs[0])
                for step in ("24h", "360h"):
                    cand = [k for k in re.findall(r"<Key>([^<]+)</Key>", get(f"https://storage.googleapis.com/ecmwf-open-data?prefix={idxs[0].rsplit('-',2)[0]}-{step}")).text)]
                    print("  step", step, cand)
                    for c in cand:
                        if c.endswith(".index"):
                            rows = [json.loads(x) for x in get("https://storage.googleapis.com/ecmwf-open-data/" + c).text.splitlines()]
                            from collections import Counter
                            print("   rows", len(rows), "params", Counter((x["param"], x.get("levtype"), x.get("levelist")) for x in rows).most_common(60))
                            print("   numbers", sorted({x.get("number") for x in rows}, key=lambda s: int(s or -1))[:60], "types", Counter(x.get("type") for x in rows))
                            print("   sample", rows[:2])
                        else: print("   size", c, head("https://storage.googleapis.com/ecmwf-open-data/" + c))
    
print("=== GEPS")
for u in ["https://dd.weather.gc.ca/today/ensemble/geps/grib2/raw/00/024/", f"https://dd.weather.gc.ca/{now:%Y%m%d}/WXO-DD/ensemble/geps/grib2/raw/00/024/",
          f"https://dd.weather.gc.ca/{now:%Y%m%d}/WXO-DD/ensemble/geps/", f"https://dd.weather.gc.ca/{now:%Y%m%d}/WXO-DD/ensemble/geps/grib2/", "https://dd.weather.gc.ca/today/ensemble/geps/"]:
    r = get(u); 
    if r is None: continue
    names = re.findall(r'href="([^"?/][^"]*)"', r.text)
    print(u, r.status_code, len(names), names[:40])
    gr = [n for n in names if n.endswith(".grib2")]
    for n in gr[:3]: print("  size", n, head(u + n))

print("=== AIGEFS / GEFS dirs on NOMADS")
for root in ("https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/", "https://nomads.ncep.noaa.gov/pub/data/nccf/com/"):
    r = get(root)
    if r is None: continue
    names = re.findall(r'href="([^"?]+)"', r.text); print(root, r.status_code, [n for n in names if "ai" in n.lower() or "gefs" in n.lower()][:40])
r = get("https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/")
if r is not None and r.status_code == 200:
    d = re.findall(r'aigefs\.\d{8}', r.text)[-1]; u = f"https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/{d}/"
    def walk(u, depth=0):
        t = get(u).text; ns = [n for n in re.findall(r'href="([^"?]+)"', t) if not n.startswith("/") and not n.startswith("http")]
        print("  " * depth, u, len(ns), ns[:25])
        if depth < 4:
            for n in [x for x in ns if x.endswith("/")][:2]: walk(u + n, depth + 1)
        ix = [n for n in ns if n.endswith(".idx")]
        if ix: print("  IDX", ix[0]); print(get(u + ix[0]).text[:2500])
        for n in [x for x in ns if x.endswith(".grib2")][:2]: print("  size", n, head(u + n))
    walk(u)
print("=== S3 noaa-aigefs?")
for b in ("noaa-nws-aigefs-pds", "noaa-aigefs-pds", "noaa-gefs-pds"):
    r = get(f"https://{b}.s3.amazonaws.com/?list-type=2&delimiter=/&max-keys=10")
    print(b, r.status_code if r is not None else None, (r.text[:600] if r is not None else ""))
