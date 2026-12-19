"""Fourth look: REFS grids/units, REPS from the two Canadian servers (short output)."""
import datetime as dt, re, requests, tempfile, time
import numpy as np
now = dt.datetime.utcnow()
def idxrows(u):
    r = requests.get(u, timeout=60)
    if r.status_code != 200: print("idx", r.status_code, u[-80:]); return []
    rows = [x.split(":") for x in r.text.strip().splitlines()]
    return [(int(a[1]), int(b[1]) - 1 if b else None, ":".join(a[3:])) for a, b in zip(rows, rows[1:] + [None])]
def msg(url, a, b, tag=""):
    import xarray as xr
    rr = requests.get(url, headers={"Range": f"bytes={a}-{b}" if b is not None else f"bytes={a}-"}, timeout=180); fn = tempfile.mktemp(suffix=".grib2"); open(fn, "wb").write(rr.content)
    ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""}); da = ds[list(ds.data_vars)[0]]
    la, lo = da.latitude.values, da.longitude.values; v = da.values
    print(f"   {tag} {da.name} shape {v.shape} lat {la.min():.3f}..{la.max():.3f} ({la.ndim}D) lon {lo.min():.3f}..{lo.max():.3f} | min {np.nanmin(v):.4g} max {np.nanmax(v):.4g} mean {np.nanmean(v):.4g} nan {int(np.isnan(v).sum())} units {da.attrs.get('units')} grid {da.attrs.get('GRIB_gridType')}")
N = "https://nomads.ncep.noaa.gov/pub/data/nccf/com"
try:
    print("######## REFS")
    t = now - dt.timedelta(hours=5); t = t.replace(hour=(t.hour // 6) * 6); B = f"{N}/refs/prod/refs.{t:%Y%m%d}/{t:%H}/ensprod/refs.t{t:%H}z"
    for kind, pats in (("mean", ["TMP:2 m above ground", "APCP:surface:23-24", "CSNOW:surface", "MSLET", "TCDC", "HGT:500 mb", "ASNOW:surface:0-1 day"]), ("pmmn", ["REFC", "MXUPHL", "APCP:surface:23-24"]),
                       ("prob", ["REFC:entire atmosphere (considered as a single layer):24 hour fcst:prob >40", "APCP:surface:18-24 hour acc fcst:prob >12.7", "ASNOW:surface:0-1 day acc fcst:prob >0.025", "LTNG", "TMP:2 m above ground", "WIND:10 m above ground:24 hour fcst:prob >15.4", "MXUPHL:5000-2000 m above ground:24 hour fcst:prob >75"]), ("sprd", ["TMP:2 m above ground"])):
        R = idxrows(f"{B}.{kind}.f24.conus.grib2.idx")
        for p in pats:
            x = next((x for x in R if x[2].startswith(p)), None)
            if not x: print("   no", kind, p); continue
            try: msg(f"{B}.{kind}.f24.conus.grib2", x[0], x[1], kind + " | " + x[2][:60] + " |")
            except Exception as e: print("   ", kind, p, type(e).__name__, str(e)[:150])
    for fh in (25, 30, 36, 60):
        R = idxrows(f"{B}.prob.f{fh:02d}.conus.grib2.idx"); print("  f%02d windows:" % fh, sorted({x[2].split(":")[2] for x in R if x[2].startswith("APCP")}))
    h = requests.head(f"{B}.mean.f01.conus.grib2.idx", timeout=30); h2 = requests.head(f"{B}.mean.f60.conus.grib2.idx", timeout=30); print("  f01 posted", h.headers.get("Last-Modified"), "f60", h2.headers.get("Last-Modified"))
except Exception as e: print("REFS failed", type(e).__name__, e)
print("######## REPS")
import eccodes
for host in ("https://hpfx.collab.science.gc.ca", "https://dd.weather.gc.ca", "https://dd.meteo.gc.ca"):
    try:
        for d in (now, now - dt.timedelta(days=1)):
            r = requests.get(f"{host}/{d:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/", timeout=(10, 30)); print(host, d.strftime("%Y%m%d"), r.status_code, re.findall(r'href="(\d\d)/"', r.text))
        t = now - dt.timedelta(hours=5); t = t.replace(hour=(t.hour // 6) * 6); base = f"{host}/{t:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/{t:%H}/024/"; pre = f"{t:%Y%m%d}T{t:%H}Z_MSC_REPS_"
        r = requests.get(base, timeout=(10, 30)); print("  ", base[-40:], r.status_code, len(re.findall(r'href="[^"]+grib2"', r.text)), "files; modified:", re.findall(r"TMP_AGL-2m[^<]*</a>\s*([0-9A-Za-z: -]+)", r.text)[:1])
        for want in ("APCP_SFC", "ASNOW_SFC", "TCDC_SFC", "WIND_AGL-10m", "HGT_ISBL-0500", "TMP_AGL-2m"):
            t0 = time.time(); rr = requests.get(base + pre + want + "_RLatLon0.09x0.09_PT024H.grib2", timeout=(10, 120)); fn = tempfile.mktemp(suffix=".grib2"); open(fn, "wb").write(rr.content)
            with open(fn, "rb") as fh:
                g = eccodes.codes_grib_new_from_file(fh); v = eccodes.codes_get_values(g)
                print("    ", want, rr.status_code, len(rr.content) // 1024, "KB in %.1f s" % (time.time() - t0), "units", eccodes.codes_get(g, "units"), "| min %.4g max %.4g mean %.4g" % (v.min(), v.max(), v.mean()), "missing", eccodes.codes_get(g, "numberOfMissing"), "bitmap", eccodes.codes_get(g, "bitmapPresent"), "jScansPositively", eccodes.codes_get(g, "jScansPositively"))
                if want == "TMP_AGL-2m":
                    la = eccodes.codes_get_array(g, "latitudes"); lo = eccodes.codes_get_array(g, "longitudes"); print("       lat", la.min(), la.max(), la[:2], la[-2:], "lon", lo.min(), lo.max(), lo[:2], lo[-2:], "n", la.size, {k: eccodes.codes_get(g, k) for k in ("Ni", "Nj", "latitudeOfSouthernPoleInDegrees", "longitudeOfSouthernPoleInDegrees")})
                eccodes.codes_release(g)
    except Exception as e: print(host, "failed", type(e).__name__, str(e)[:160])
