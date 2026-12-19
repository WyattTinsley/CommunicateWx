"""Third look at the candidate model sources (short output)."""
import datetime as dt, re, requests, subprocess, sys, os, tempfile, collections, time
import numpy as np
now = dt.datetime.utcnow()
def get(u, **kw):
    try:
        r = requests.get(u, timeout=90, **kw); print(f"== {r.status_code} ...{u[-90:]} ({len(r.content)} b)"); return r if r.status_code in (200, 206) else None
    except Exception as e: print(f"== FAIL {u}: {type(e).__name__} {e}"); return None
def links(u):
    r = get(u); return re.findall(r'href="([^"?/][^"]*)"', r.text) if r is not None else []
def idxrows(u):
    r = get(u)
    if r is None: return []
    rows = [x.split(":") for x in r.text.strip().splitlines()]
    return [(int(a[1]), int(b[1]) - 1 if b else None, ":".join(a[3:])) for a, b in zip(rows, rows[1:] + [None])]
def msg(url, a, b):
    import xarray as xr
    rr = requests.get(url, headers={"Range": f"bytes={a}-{b}" if b is not None else f"bytes={a}-"}, timeout=180); fn = tempfile.mktemp(suffix=".grib2"); open(fn, "wb").write(rr.content)
    ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""}); da = ds[list(ds.data_vars)[0]]
    la, lo = da.latitude.values, da.longitude.values; v = da.values
    print(f"     {da.name} shape {v.shape} lat {la.min():.3f}..{la.max():.3f} ({la.ndim}D, first {la.ravel()[0]:.3f} step {abs(la.ravel()[1]-la.ravel()[0]) if la.ndim==1 else 0:.4f}) lon {lo.min():.3f}..{lo.max():.3f} step {abs(lo.ravel()[1]-lo.ravel()[0]):.4f} | min {np.nanmin(v):.4g} max {np.nanmax(v):.4g} mean {np.nanmean(v):.4g} nan {int(np.isnan(v).sum())} units {da.attrs.get('units')} grid {da.attrs.get('GRIB_gridType')}")
N = "https://nomads.ncep.noaa.gov/pub/data/nccf/com"
try:
    print("######## REFS")
    D = links(f"{N}/refs/prod/"); print(D)
    for d in D[-2:]:
        for c in links(f"{N}/refs/prod/{d}"):
            F = links(f"{N}/refs/prod/{d}{c}ensprod/"); cn = [x for x in F if ".conus.grib2" in x and not x.endswith(".idx")]
            hrs = sorted({int(re.search(r"\.f(\d+)\.", x).group(1)) for x in cn if ".mean." in x}); kinds = sorted({x.split(".")[2] for x in cn})
            print(d, c, "mean hours", hrs[:3], "..", hrs[-3:], len(hrs), "kinds", kinds)
    d = D[-1]; C = links(f"{N}/refs/prod/{d}"); c = C[0]; B = f"{N}/refs/prod/{d}{c}ensprod/refs.t{c[:2]}z"
    for fh in (1, 6, 24, 48):
        R = idxrows(f"{B}.prob.f{fh:02d}.conus.grib2.idx")
        for a, b, t in R:
            if re.match(r"(APCP|ASNOW|MXUPHL|REFC|WIND:10 m|LTNG|TMP:2|GUST|MAXREF|WEASD)", t) and (fh == 24 or t.startswith(("APCP", "ASNOW"))): print("   prob f%02d" % fh, t[:150], (b - a) // 1024, "KB")
    for kind in ("mean", "pmmn", "ffri", "eas", "lpmm"):
        R = idxrows(f"{B}.{kind}.f24.conus.grib2.idx")
        for a, b, t in R:
            if kind in ("ffri",) or re.match(r"(APCP|ASNOW|WEASD|REFC|TMP:2 m|MSLET|CAPE:surface|TCDC|GUST|MXUPHL|var)", t): print("  ", kind, "f24", t[:150], (b - a) // 1024, "KB")
    R = idxrows(f"{B}.mean.f24.conus.grib2.idx")
    for pat in ("TMP:2 m above ground", "APCP:surface:23-24"):
        a, b, t = next(x for x in R if pat in x[2]); msg(f"{B}.mean.f24.conus.grib2", a, b)
    R = idxrows(f"{B}.prob.f24.conus.grib2.idx"); a, b, t = next(x for x in R if x[2].startswith("REFC") and ">40" in x[2]); print(t); msg(f"{B}.prob.f24.conus.grib2", a, b)
except Exception as e: print("REFS failed", type(e).__name__, e)
try:
    print("######## HAFS")
    D = [x for x in links(f"{N}/hafs/prod/") if x.startswith("hfsa.")]; d = D[-1]; C = links(f"{N}/hafs/prod/{d}"); c = C[-1]; F = links(f"{N}/hafs/prod/{d}{c}")
    st = sorted({x.split(".")[0] for x in F if re.match(r"\d\d[a-z]\.", x)})[0]; tag = d[5:13] + c[:2]; B = f"{N}/hafs/prod/{d}{c}{st}.{tag}.hfsa"
    hrs = sorted({int(re.search(r"\.f(\d+)\.", x).group(1)) for x in F if ".parent.atm.f" in x and x.startswith(st) and not x.endswith(".idx")}); print("hours", hrs[:4], "..", hrs[-3:], len(hrs))
    for part in ("parent", "storm"):
        R = idxrows(f"{B}.{part}.atm.f024.grb2.idx")
        print(part, "non-pressure-level fields:"); [print("    ", t[:110], (b - a) // 1024 if b else "?", "KB") for a, b, t in R if not re.search(r":\d+ mb:", t)]
        for pat in ("PRMSL", "UGRD:10 m above ground", "APCP"):
            x = next((x for x in R if x[2].startswith(pat)), None)
            if x: msg(f"{B}.{part}.atm.f024.grb2", x[0], x[1])
    R = idxrows(f"{B}.parent.swath.grb2.idx"); cc = collections.Counter(t.split(":")[0] + ":" + t.split(":")[1] for a, b, t in R); print("swath", dict(cc)); print("   last rows", [t[:70] for a, b, t in R[-8:]])
    for nm in ("storm_info", "grib.stats.short"):
        r = get(f"{B}.{nm}"); print(r.text[:500] if r is not None else "")
    r = get(f"{B}.trak.atcfunix"); L = r.text.splitlines(); print(len(L), "track lines; last:", L[-1][:120])
    r = get(f"https://noaa-nws-hafs-pds.s3.amazonaws.com/?list-type=2&prefix=hfsa/{tag[:8]}/{tag[8:]}/&max-keys=40"); print(re.findall(r"<Key>([^<]+)</Key>", r.text)[:12] if r is not None else "")
    r = get(f"https://noaa-nws-hafs-pds.s3.amazonaws.com/?list-type=2&prefix=hfsa/{tag[:8]}/&delimiter=/&max-keys=40"); print(re.findall(r"<Prefix>([^<]+)</Prefix>", r.text) if r is not None else "")
except Exception as e: print("HAFS failed", type(e).__name__, e)
try:
    print("######## UKMO")
    B = "https://met-office-atmospheric-model-data.s3.amazonaws.com"
    def keys_of(t):
        pfx = f"global-deterministic-10km/{t:%Y%m%dT%H%M}Z/"; keys = []; tok = None
        while True:
            r = requests.get(f"{B}/?list-type=2&prefix={pfx}&max-keys=1000" + (f"&continuation-token={requests.utils.quote(tok, safe='')}" if tok else ""), timeout=60)
            keys += re.findall(r"<Key>([^<]+)</Key><LastModified>([^<]+)</LastModified>.*?<Size>(\d+)</Size>", r.text)
            m = re.search(r"<NextContinuationToken>([^<]+)<", r.text)
            if not m: return keys
            tok = m.group(1)
    for back in range(0, 30, 6):
        t = now - dt.timedelta(hours=back); t = t.replace(hour=(t.hour // 6) * 6, minute=0, second=0, microsecond=0); K = keys_of(t)
        st = sorted({int(re.search(r"-PT(\d+)H", k).group(1)) for k, _, _ in K if "temperature_at_screen_level.nc" in k}); lm = sorted(x[1] for x in K)
        print(f"{t:%d %HZ}", len(K), "keys; t2m steps", st[:2], "..", st[-4:], len(st), "| modified", lm[0][11:16] if lm else "", "..", lm[-1][11:16] if lm else "")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "h5netcdf", "h5py", "aiohttp"], check=False)
    import xarray as xr, fsspec
    t = now - dt.timedelta(hours=12); t = t.replace(hour=(t.hour // 12) * 12, minute=0, second=0, microsecond=0); vt = t + dt.timedelta(hours=24); pre = f"{B}/global-deterministic-10km/{t:%Y%m%dT%H%M}Z/{vt:%Y%m%dT%H%M}Z-PT0024H00M-"
    for name, lev in (("geopotential_height_on_pressure_levels.nc", 50000), ("temperature_on_pressure_levels.nc", 85000), ("wind_speed_on_pressure_levels.nc", 25000)):
        t0 = time.time()
        try:
            with fsspec.open(pre + name, block_size=1 << 20).open() as fh:
                ds = xr.open_dataset(fh, engine="h5netcdf"); v = [x for x in ds.data_vars if ds[x].ndim == 3][0]; da = ds[v]
                print("  ", name, "chunks", da.encoding.get("chunksizes"), "compression", da.encoding.get("zlib"), da.encoding.get("complevel"), "levels", [int(p) for p in ds.pressure.values[:40]])
                a = da.sel(pressure=lev).values; print("   level", lev, a.shape, float(np.nanmin(a)), float(np.nanmax(a)), "in %.1f s" % (time.time() - t0), "bytes read ~", getattr(fh, "cache", None) and getattr(fh.cache, "total_requested_bytes", None))
        except Exception as e: print("   range read failed:", type(e).__name__, str(e)[:200])
    for name in ("cloud_amount_of_total_cloud.nc", "CAPE_surface.nc", "CAPE_most_unstable_below_500hPa.nc", "rainfall_accumulation-PT01H.nc", "wind_gust_at_10m.nc", "temperature_of_dew_point_at_screen_level.nc"):
        rr = requests.get(pre + name, timeout=120); fn = tempfile.mktemp(suffix=".nc"); open(fn, "wb").write(rr.content)
        ds = xr.open_dataset(fn, engine="h5netcdf"); v = [x for x in ds.data_vars if ds[x].ndim == 2][0]; a = ds[v].values; print("  ", name, rr.status_code, v, ds[v].attrs.get("units"), float(np.nanmin(a)), float(np.nanmax(a)), float(np.nanmean(a)), "nan", int(np.isnan(a).sum()))
except Exception as e: print("UKMO failed", type(e).__name__, e)
try:
    print("######## REPS")
    for d in (now, now - dt.timedelta(days=1)):
        print(d.strftime("%Y%m%d"), links(f"https://dd.weather.gc.ca/{d:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/"))
    base = f"https://dd.weather.gc.ca/{now:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/00/024/"; pre = f"{now:%Y%m%d}T00Z_MSC_REPS_"
    import eccodes
    for want in ("APCP_SFC", "ASNOW_SFC", "TCDC_SFC", "WIND_AGL-10m", "HGT_ISBL-0500", "TMP_AGL-2m"):
        t0 = time.time(); rr = requests.get(base + pre + want + "_RLatLon0.09x0.09_PT024H.grib2", timeout=300); fn = tempfile.mktemp(suffix=".grib2"); open(fn, "wb").write(rr.content)
        with open(fn, "rb") as fh:
            g = eccodes.codes_grib_new_from_file(fh); v = eccodes.codes_get_values(g)
            print("  ", want, rr.status_code, len(rr.content) // 1024, "KB in %.1f s" % (time.time() - t0), "units", eccodes.codes_get(g, "units"), "name", eccodes.codes_get(g, "name"), "min %.4g max %.4g mean %.4g" % (v.min(), v.max(), v.mean()), "missing", eccodes.codes_get(g, "numberOfMissing"), "scan", eccodes.codes_get(g, "jScansPositively"), eccodes.codes_get(g, "iScansNegatively"))
            if want == "TMP_AGL-2m":
                la = eccodes.codes_get_array(g, "latitudes"); lo = eccodes.codes_get_array(g, "longitudes"); print("     lat", la.min(), la.max(), la[:3], "lon", lo.min(), lo.max(), lo[:3], "n", la.size, {k: eccodes.codes_get(g, k) for k in ("Ni", "Nj", "latitudeOfSouthernPoleInDegrees", "longitudeOfSouthernPoleInDegrees", "angleOfRotationInDegrees", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees", "latitudeOfLastGridPointInDegrees", "longitudeOfLastGridPointInDegrees")})
            eccodes.codes_release(g)
except Exception as e: print("REPS failed", type(e).__name__, e)
try:
    print("######## WAVE")
    for back in (6, 12):
        t = now - dt.timedelta(hours=back); t = t.replace(hour=(t.hour // 6) * 6); W = f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{t:%Y%m%d}/{t:%H}/wave/gridded/gfswave.t{t:%H}z"
        r = requests.get(f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/?list-type=2&prefix=gfs.{t:%Y%m%d}/{t:%H}/wave/gridded/gfswave.t{t:%H}z.global.0p25&max-keys=1000", timeout=60)
        K = re.findall(r"<Key>([^<]+grib2)</Key><LastModified>([^<]+)</LastModified>", r.text); hh = sorted(int(re.search(r"\.f(\d+)\.", k).group(1)) for k, _ in K)
        print(f"{t:%d %HZ}", len(K), "global files; hours", hh[:3], "..", [h for h in hh if 115 < h < 130], "..", hh[-3:], "| modified", min(x[1] for x in K)[11:16] if K else "", max(x[1] for x in K)[11:16] if K else "")
        h = requests.head(f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{t:%Y%m%d}/{t:%H}/atmos/gfs.t{t:%H}z.pgrb2.0p25.f384", timeout=30); print("   atmos f384 modified", h.headers.get("Last-Modified"))
        if K:
            for g in ("global.0p25", "atlocn.0p16"):
                R = idxrows(f"{W}.{g}.f024.grib2.idx")
                for pat in ("HTSGW", "PERPW", "DIRPW"):
                    x = next(x for x in R if x[2].startswith(pat)); msg(f"{W}.{g}.f024.grib2", x[0], x[1])
            break
    D = links(f"{N}/glwu/prod/"); F = links(f"{N}/glwu/prod/{D[-1]}"); print([x for x in F if x.endswith(".grib2")])
    fx = [x for x in F if re.match(r"glwu\.grlc_2p5km\.t\d\dz\.grib2$", x)][-1]; R = idxrows(f"{N}/glwu/prod/{D[-1]}{fx}.idx"); print(fx, len(R), "messages; last", R[-1][2])
    x = next(x for x in R if x[2].startswith("HTSGW") and "24 hour" in x[2]); msg(f"{N}/glwu/prod/{D[-1]}{fx}", x[0], x[1])
except Exception as e: print("WAVE failed", type(e).__name__, e)
