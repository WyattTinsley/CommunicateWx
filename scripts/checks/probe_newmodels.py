"""Where the five candidate models live and what their files hold (HAFS, HREF, UKMO global, GFS-Wave, REPS)."""
import datetime as dt, re, requests
now = dt.datetime.utcnow()
def get(u, n=3000, **kw):
    try:
        r = requests.get(u, timeout=40, **kw); print(f"\n== {r.status_code} {u} ({len(r.content)} bytes)"); return r if r.status_code == 200 else None
    except Exception as e: print(f"\n== FAIL {u}: {type(e).__name__} {e}"); return None
def show(u, n=3000):
    r = get(u)
    if r is not None: print(r.text[:n])
    return r
def links(u, pat=r'href="([^"?/][^"]*)"'):
    r = get(u)
    if r is None: return []
    L = re.findall(pat, r.text); print(len(L), "entries:", L[:60], "..." if len(L) > 60 else ""); return L
def s3ls(bucket, prefix, delim="/", n=60):
    r = get(f"https://{bucket}.s3.amazonaws.com/?list-type=2&prefix={prefix}&delimiter={delim}&max-keys=1000")
    if r is None: return [], []
    cp = re.findall(r"<Prefix>([^<]+)</Prefix>", r.text)[1:]; ks = re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified><ETag>[^<]+</ETag>(?:<ChecksumAlgorithm>[^<]+</ChecksumAlgorithm>)*(?:<ChecksumType>[^<]+</ChecksumType>)*<Size>(\d+)</Size>", r.text)
    print(len(cp), "prefixes:", cp[:n]); print(len(ks), "keys:"); [print("  ", k) for k in ks[:n]]
    return cp, ks
N = "https://nomads.ncep.noaa.gov/pub/data/nccf/com"
print("################ HAFS")
for fam in ("hfsa", "hfsb"):
    for d in (now, now - dt.timedelta(days=1)):
        L = links(f"{N}/hafs/prod/{fam}.{d:%Y%m%d}/")
        for cyc in L[-2:]:
            F = links(f"{N}/hafs/prod/{fam}.{d:%Y%m%d}/{cyc}")
            idx = [x for x in F if x.endswith(".idx") and "f024" in x]
            for x in idx[:4]: show(f"{N}/hafs/prod/{fam}.{d:%Y%m%d}/{cyc}{x}", 6000)
            break
links(f"{N}/hafs/prod/")
s3ls("noaa-nws-hafs-pds", "")
s3ls("noaa-nws-hafs-pds", f"hfsa/{now:%Y%m%d}/")
s3ls("noaa-nws-hafs-pds", f"hfsa/{now - dt.timedelta(days=1):%Y%m%d}/")
print("################ HREF")
for d in (now, now - dt.timedelta(days=1)):
    L = links(f"{N}/href/prod/href.{d:%Y%m%d}/ensprod/")
    if L:
        cyc = sorted({re.search(r"\.t(\d\d)z\.", x).group(1) for x in L if ".conus." in x and re.search(r"\.t(\d\d)z\.", x)})
        print("cycles", cyc, "kinds", sorted({x.split(".")[3] for x in L if ".conus." in x}))
        c = cyc[-1]
        print("hours of newest cycle:", sorted({x.split(".")[4] for x in L if f".t{c}z.conus.mean." in x and not x.endswith(".idx")}))
        for kind in ("mean", "pmmn", "prob", "sprd", "lpmm", "avrg"):
            for fh in ("f06", "f24"):
                show(f"{N}/href/prod/href.{d:%Y%m%d}/ensprod/href.t{c}z.conus.{kind}.{fh}.grib2.idx", 12000)
        r = requests.head(f"{N}/href/prod/href.{d:%Y%m%d}/ensprod/href.t{c}z.conus.prob.f24.grib2", timeout=30); print("prob f24 size", r.headers.get("Content-Length"), r.headers.get("Last-Modified"))
        for fh in ("f01", "f48"):
            r = requests.head(f"{N}/href/prod/href.{d:%Y%m%d}/ensprod/href.t{c}z.conus.mean.{fh}.grib2", timeout=30); print(c, fh, r.status_code, r.headers.get("Last-Modified"))
        break
print("################ UKMO")
B = "met-office-atmospheric-model-data"
s3ls(B, "")
cp, _ = s3ls(B, "global-deterministic-10km/")
for d in (now, now - dt.timedelta(days=1), now - dt.timedelta(days=2)):
    cp2, _ = s3ls(B, f"global-deterministic-10km/{d:%Y%m%d}T")
    for p in cp2[-2:]:
        r = get(f"https://{B}.s3.amazonaws.com/?list-type=2&prefix={p}&max-keys=1000")
        if r is None: continue
        ks = re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>.*?<Size>(\d+)</Size>", r.text)
        print(p, len(ks), "keys (first page); truncated:", "<IsTruncated>true" in r.text)
        names = sorted({k.split("-PT")[1].split("-", 1)[1] for k, _, _ in ks if "-PT" in k}); print("variables:", names)
        steps = sorted({k.split("-PT")[1].split("-")[0] for k, _, _ in ks if "-PT" in k}); print("steps:", steps[:80])
        for k in ks[:12]: print("  ", k)
        lm = sorted(x[1] for x in ks); print("modified", lm[0], "...", lm[-1])
print("################ GFS-Wave")
for d in (now, now - dt.timedelta(hours=8)):
    c = f"{(d.hour // 6) * 6:02d}"
    _, ks = s3ls("noaa-gfs-bdp-pds", f"gfs.{d:%Y%m%d}/{c}/wave/gridded/", n=30)
    if ks:
        print("grids:", sorted({k.split(".")[3] + "." + k.split(".")[4] for k, _, _ in ks if k.endswith("grib2")}))
        for g in ("global.0p25", "atlocn.0p16", "wcoast.0p16", "epacif.0p16", "arctic.9km"):
            show(f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d:%Y%m%d}/{c}/wave/gridded/gfswave.t{c}z.{g}.f024.grib2.idx", 2500)
        break
L = links(f"{N}/glwu/prod/")
if L:
    F = links(f"{N}/glwu/prod/{L[-1]}")
    for x in [x for x in F if x.endswith(".idx")][:3]: show(f"{N}/glwu/prod/{L[-1]}{x}", 2500)
print("################ REPS")
for d in (now, now - dt.timedelta(days=1)):
    for base in (f"https://dd.weather.gc.ca/{d:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/", f"https://dd.weather.gc.ca/ensemble/reps/10km/grib2/"):
        L = links(base)
        if not L: continue
        c = [x for x in L if re.fullmatch(r"\d\d/", x)]
        if not c: continue
        H = links(base + c[-1]); print("hours:", H[:80])
        for h in ("000/", "024/", "072/"):
            if h in H: links(base + c[-1] + h)
        r0 = requests.head(base + c[-1] + "024/", timeout=30)
        break
    else: continue
    break
links("https://dd.weather.gc.ca/ensemble/")
links(f"https://dd.weather.gc.ca/{now:%Y%m%d}/WXO-DD/ensemble/")
