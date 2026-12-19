"""Second look at the candidate model sources (short output)."""
import datetime as dt, re, requests, subprocess, sys, os, tempfile, collections
now = dt.datetime.utcnow()
def get(u, **kw):
    try:
        r = requests.get(u, timeout=60, **kw); print(f"\n== {r.status_code} {u[-110:]} ({len(r.content)} bytes)"); return r if r.status_code in (200, 206) else None
    except Exception as e: print(f"\n== FAIL {u}: {type(e).__name__} {e}"); return None
def links(u):
    r = get(u); return re.findall(r'href="([^"?/][^"]*)"', r.text) if r is not None else []
def idxvars(u, n=400):
    r = get(u)
    if r is None: return
    rows = [x.split(":") for x in r.text.strip().splitlines()]
    seen = collections.OrderedDict()
    for x in rows: seen.setdefault(":".join(x[3:5]), []).append(":".join(x[5:]))
    print(len(rows), "messages;", len(seen), "var:level")
    for k, v in list(seen.items())[:n]: print("  ", k, "|", " ; ".join(v[:4])[:150])
N = "https://nomads.ncep.noaa.gov/pub/data/nccf/com"
print("######## NOMADS com/"); L = links(N + "/"); print([x for x in L if re.search(r"href|refs|rrfs|hafs|wave|hiresw|sref|nam|glwu|estofs|rtofs", x)])
print("######## REFS / HREF")
for fam in ("refs", "href", "rrfs"):
    P = links(f"{N}/{fam}/"); print(fam, P[:10])
    for prod in P[:3]:
        D = links(f"{N}/{fam}/{prod}"); print(fam, prod, D[-6:])
        if fam == "rrfs": continue
        for d in D[-1:]:
            C = links(f"{N}/{fam}/{prod}{d}"); print("  ", d, C[:30])
            for c in C[-3:]:
                F = links(f"{N}/{fam}/{prod}{d}{c}"); print("    ", c, len(F), F[:25])
                for sub in [x for x in F if x.endswith("/")][:6]:
                    G = links(f"{N}/{fam}/{prod}{d}{c}{sub}"); print("      ", sub, len(G), G[:8], G[-4:])
                    kinds = collections.Counter(re.sub(r"f\d+", "fNN", re.sub(r"t\d\dz", "tHHz", x)) for x in G); print("       kinds:", dict(kinds))
                    for want in ("mean", "prob", "pmmn", "sprd", "lpmm", "avrg", "eas"):
                        ix = [x for x in G if x.endswith(".idx") and f".{want}." in x and ("f24" in x or "f024" in x) and ("conus" in x)]
                        if ix: idxvars(f"{N}/{fam}/{prod}{d}{c}{sub}{ix[0]}")
                        hd = [x for x in G if not x.endswith(".idx") and f".{want}." in x and ("f24" in x or "f024" in x) and ("conus" in x)]
                        if hd:
                            h = requests.head(f"{N}/{fam}/{prod}{d}{c}{sub}{hd[0]}", timeout=30); print("       ", hd[0], h.headers.get("Content-Length"), h.headers.get("Last-Modified"))
print("######## HAFS")
for fam in ("hfsa",):
    D = links(f"{N}/hafs/prod/"); dd = [x for x in D if x.startswith(fam + ".")]
    for d in dd[-1:]:
        C = links(f"{N}/hafs/prod/{d}"); print(d, C)
        for c in C[-1:]:
            F = links(f"{N}/hafs/prod/{d}{c}"); print(len(F), "files")
            kinds = collections.Counter(re.sub(r"\.f\d+\.", ".fNNN.", x.split(".", 2)[-1] if x.count(".") > 2 else x) for x in F); [print("   ", k, v) for k, v in sorted(kinds.items())[:60]]
            storms = sorted({x.split(".")[0] for x in F if re.match(r"\d\d[a-z]\.", x)}); print("storms:", storms)
            for pat in (".parent.atm.f024.grb2.idx", ".storm.atm.f024.grb2.idx", ".parent.sat.f024.grb2.idx", ".parent.swath.grb2.idx", ".storm.swath.grb2.idx"):
                ix = [x for x in F if x.endswith(pat)]
                if ix: idxvars(f"{N}/hafs/prod/{d}{c}{ix[0]}", 90)
            for x in [x for x in F if "f024.grb2" in x and not x.endswith(".idx")][:6]:
                h = requests.head(f"{N}/hafs/prod/{d}{c}{x}", timeout=30); print("   ", x, h.headers.get("Content-Length"), h.headers.get("Last-Modified"))
            for x in [x for x in F if x.endswith(".atcfunix") or "trak" in x][:3]:
                r = get(f"{N}/hafs/prod/{d}{c}{x}"); print(r.text[:600] if r is not None else "")
r = get("https://noaa-nws-hafs-pds.s3.amazonaws.com/?list-type=2&prefix=hfsa/&delimiter=/&max-keys=1000")
if r is not None: p = re.findall(r"<Prefix>([^<]+)</Prefix>", r.text); print(len(p), p[-8:])
print("######## UKMO")
B = "https://met-office-atmospheric-model-data.s3.amazonaws.com"
for back in (6, 12, 18):
    t = now - dt.timedelta(hours=back); t = t.replace(hour=(t.hour // 6) * 6, minute=0, second=0, microsecond=0)
    pfx = f"global-deterministic-10km/{t:%Y%m%dT%H%M}Z/"; keys = []; tok = None
    while True:
        r = requests.get(f"{B}/?list-type=2&prefix={pfx}&max-keys=1000" + (f"&continuation-token={requests.utils.quote(tok, safe='')}" if tok else ""), timeout=60)
        keys += re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>.*?<Size>(\d+)</Size>", r.text)
        m = re.search(r"<NextContinuationToken>([^<]+)<", r.text)
        if not m: break
        tok = m.group(1)
    print(pfx, len(keys), "keys")
    if not keys: continue
    V = collections.defaultdict(list)
    for k, lm, sz in keys:
        m = re.match(r".*-PT(\d+)H(\d+)M-(.+)$", k)
        if m: V[m.group(3)].append((int(m.group(1)), int(sz), lm))
    for v, L in sorted(V.items()):
        st = sorted(x[0] for x in L); print(f"  {v:70s} n={len(L):3d} steps {st[0]}..{st[-1]} e.g. {st[:3]} ... {st[-3:]}  ~{sum(x[1] for x in L)//len(L)//1024} KB")
    lm = sorted((x[2], x[0]) for L in V.values() for x in L); print("  first", lm[0], "last", lm[-1])
    by = collections.defaultdict(list)
    for L in V.values():
        for st, sz, m_ in L: by[st].append(m_)
    print("  step -> last modified:", [(s, max(by[s])[11:16]) for s in sorted(by) if s % 12 == 0])
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "h5netcdf", "h5py"], check=False)
    import xarray as xr
    for name in ("temperature_at_screen_level.nc", "geopotential_height_on_pressure_levels.nc", "precipitation_accumulation-PT06H.nc", "precipitation_accumulation-PT01H.nc", "wind_speed_at_10m.nc", "wind_direction_at_10m.nc", "snowfall_rate.nc", "pressure_at_mean_sea_level.nc"):
        k = next((k for k, _, _ in keys if k.endswith("-PT0024H00M-" + name)), None) or next((k for k, _, _ in keys if k.endswith(name) and "PT0024H" in k), None)
        if not k: print("  no key for", name, [x for x in V if x.startswith(name.split(".")[0].split("-")[0])]); continue
        rr = requests.get(f"{B}/{k}", timeout=120); fn = tempfile.mktemp(suffix=".nc"); open(fn, "wb").write(rr.content)
        try:
            ds = xr.open_dataset(fn, engine="h5netcdf"); print("  ---", k.split("/")[-1], len(rr.content) // 1024, "KB"); print("   dims", dict(ds.sizes)); 
            for vn, da in ds.data_vars.items(): print("   var", vn, da.dims, da.dtype, {a: str(b)[:60] for a, b in da.attrs.items() if a in ("units", "standard_name", "grid_mapping", "cell_methods")})
            for cn, c in ds.coords.items(): print("   coord", cn, c.dims, str(c.values.ravel()[:4]), "...", str(c.values.ravel()[-2:]), c.attrs.get("units", ""))
            mv = [v for v in ds.data_vars if ds[v].ndim >= 2][0]; a = ds[mv].values; import numpy as np; print("   stats", float(np.nanmin(a)), float(np.nanmax(a)), float(np.nanmean(a)))
        except Exception as e: print("   open failed", type(e).__name__, str(e)[:200])
    break
print("######## REPS")
base = f"https://dd.weather.gc.ca/{now:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/"
C = links(base); print(C)
for c in C[-1:]:
    F = links(base + c + "024/"); print(sorted({re.sub(r"^\d+T\d\dZ_MSC_REPS_", "", x).replace("_RLatLon0.09x0.09_PT024H.grib2", "") for x in F}))
    for want in ("TMP_AGL-2m", "APCP_SFC", "ASNOW_SFC", "PRMSL_MSL", "APCP-Accum24h-Prob", "TMP_ISBL-0850"):
        fx = [x for x in F if f"_REPS_{want}" in x]
        if not fx: print("none for", want); continue
        h = requests.head(base + c + "024/" + fx[0], timeout=30); print(fx[0], h.headers.get("Content-Length"), h.headers.get("Last-Modified"))
        if want in ("TMP_AGL-2m", "APCP_SFC", "APCP-Accum24h-Prob"):
            rr = requests.get(base + c + "024/" + fx[0], timeout=180); fn = tempfile.mktemp(suffix=".grib2"); open(fn, "wb").write(rr.content)
            import eccodes
            with open(fn, "rb") as fh:
                n = 0; rows = []
                while True:
                    g = eccodes.codes_grib_new_from_file(fh)
                    if g is None: break
                    n += 1
                    def K(k):
                        try: return eccodes.codes_get(g, k)
                        except Exception: return None
                    if n <= 3 or n % 7 == 0: rows.append({k: K(k) for k in ("shortName", "typeOfLevel", "level", "perturbationNumber", "typeOfEnsembleForecast", "numberOfForecastsInEnsemble", "derivedForecast", "productDefinitionTemplateNumber", "gridType", "Ni", "Nj", "stepRange", "units", "probabilityType", "scaledValueOfUpperLimit", "scaledValueOfLowerLimit", "min", "max")})
                    eccodes.codes_release(g)
            print("  messages:", n); [print("   ", r) for r in rows[:8]]
            if want == "TMP_AGL-2m":
                import xarray as xr
                try:
                    ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""}); print(ds)
                except Exception as e: print("cfgrib:", type(e).__name__, str(e)[:300])
    for hh in ("000/", "072/"):
        F2 = links(base + c + hh); fx = [x for x in F2 if "_REPS_TMP_AGL-2m" in x]
        if fx: h = requests.head(base + c + hh + fx[0], timeout=30); print(hh, h.headers.get("Last-Modified"))
