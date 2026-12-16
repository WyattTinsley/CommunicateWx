"""Second ensemble probe: index contents, hour coverage, GEPS location, AIGEFS file names."""
import re, json, datetime as dt, requests
from collections import Counter
now = dt.datetime.utcnow()
def get(u, **k):
    try: return requests.get(u, timeout=60, **k)
    except Exception as e: print("  ERR", u, type(e).__name__); return None
def size(u):
    try: return requests.head(u, timeout=30).headers.get("content-length")
    except Exception as e: return type(e).__name__
G = "https://storage.googleapis.com/ecmwf-open-data"
d = (now - dt.timedelta(days=1)).strftime("%Y%m%d")
for path, kinds in (("ifs/0p25/enfo", ["ef"]), ("aifs-ens/0p25/enfo", ["cf", "pf"])):
    keys = []; tok = None
    while True:
        r = get(f"{G}?prefix={d}/00z/{path}/&max-keys=1000" + (f"&marker={keys[-1]}" if keys else ""))
        k = re.findall(r"<Key>([^<]+)</Key>", r.text); keys += k
        if "<IsTruncated>true" not in r.text or not k: break
    steps = sorted({int(m) for m in re.findall(r"-(\d+)h-enfo", " ".join(keys))})
    print("===", path, d, "files", len(keys), "steps", steps)
    for kind in kinds:
        for st in (24, 240, 360):
            b = f"{G}/{d}/00z/{path}/{d}000000-{st}h-enfo-{kind}"
            r = get(b + ".index")
            if r is None or r.status_code != 200: print(kind, st, "no index", r.status_code if r else None); continue
            rows = [json.loads(x) for x in r.text.splitlines()]
            print(f"-- {kind} {st}h rows {len(rows)} grib size {size(b + '.grib2')}")
            print("   params", sorted(Counter((x['param'], x.get('levtype'), x.get('levelist')) for x in rows).items())[:80])
            print("   numbers", sorted({int(x.get('number') or 0) for x in rows})[:5], "...", len({x.get('number') for x in rows}), "types", Counter(x.get('type') for x in rows))
            tp = [x for x in rows if x['param'] == 'tp'][:2]; print("   tp rows", tp)
print("=== GEPS search")
for u in (f"https://dd.weather.gc.ca/{now:%Y%m%d}/WXO-DD/", f"https://dd.weather.gc.ca/{(now - dt.timedelta(days=1)):%Y%m%d}/WXO-DD/"):
    r = get(u); ns = re.findall(r'href="([^"?/][^"]*)"', r.text) if r is not None else []
    print(u, r.status_code if r is not None else None, ns[:80])
    for n in [x for x in ns if "geps" in x.lower() or "ens" in x.lower()][:6]:
        def walk(v, depth):
            t = get(v); nn = re.findall(r'href="([^"?/][^"]*)"', t.text) if t is not None else []
            print("  " * depth, v, len(nn), nn[:30])
            if depth < 5 and nn and all(x.endswith("/") for x in nn[:3]):
                for x in nn[:2] + ([y for y in nn if y in ("00/", "024/", "raw/", "grib2/")][:2]): walk(v + x, depth + 1)
            gr = [x for x in nn if x.endswith(".grib2")]
            for x in gr[:4]: print("  " * depth, " size", x, size(v + x))
            if gr: print("  " * depth, " ALL", len(gr), gr[:60])
        walk(u + n, 1)
    if r is not None and r.status_code == 200: break
print("=== AIGEFS files")
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod/"
day = re.findall(r'aigefs\.\d{8}', get(B).text)[-1]
for sub in ("00/mem001/model/atmos/grib2/", "00/ensstat/products/atmos/grib2/", "00/mem000/model/atmos/grib2/"):
    u = f"{B}{day}/{sub}"; t = get(u).text; ns = sorted(set(re.findall(r'href="([^"?/][^"]*)"', t)))
    print(u, len(ns), ns[:12], "...", ns[-6:])
    for n in [x for x in ns if x.endswith(".idx") and ("f024" in x or "f240" in x)][:4]:
        print(" IDX", n, size(u + n[:-4])); print(get(u + n).text[:1800])
    print(" hours", sorted({int(m) for m in re.findall(r"\.f(\d{3})\.grib2", " ".join(ns))})[:5], "...", sorted({int(m) for m in re.findall(r"\.f(\d{3})\.grib2", " ".join(ns))})[-5:])
print("=== GEFS member file (S3) idx f024")
r = get(f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d}/00/atmos/pgrb2ap5/gep01.t00z.pgrb2a.0p50.f024.idx"); print(r.status_code, r.text[:1200] if r is not None else "")
