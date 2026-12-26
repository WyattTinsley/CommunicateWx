"""Change maps: the newest run minus the run before it (snowfall, precipitation, 500 mb heights, pressure, temperature).

Every hour of a run leaves a small record of five fields (lower 48 only, about 100 KB) on R2 (acc/{model}c/{run}/{hour}.npz).
The next run reads the record for the same moment, so nothing has to be downloaded from NOAA or ECMWF again. A total can't be
compared hour for hour, because the older run started adding up earlier: what fell in the older run before the newer one
started is taken off first. If a record is missing, the change map for that hour is simply left out.
"""
import datetime as dt, io, os, numpy as np
import accum

MODELS = {"gfs", "ifs", "aifs", "aigfs", "gdps"}
LAT, LON = (20.0, 53.0), (230.0, 297.0)
FIELDS = {"snow_tot": 20.0, "qpf_tot": 10.0, "z500": 10.0, "msl": .1, "t2m": 20.0}      # field: steps kept per unit (mm, m, Pa, K)
KEYS = tuple("d_" + k for k in FIELDS) + ("n_z500", "n_msl")                           # d_: the change; n_: the new run's own field, for its lines
KEEP = 3                    # runs whose records stay: the Euro's 00Z and 12Z runs go further than the 06Z and 18Z ones, so they need the run before that


def prefix(mid, tag): return f"acc/{mid}c/{tag}/"


def _crop(da):
    # Rounded, because the Canadian's 297.0 E arrives as 297.0000000000044 and fell off the edge: its heights, pressure and
    # temperature then were one column narrower than its totals and were left out.
    da = da.assign_coords(longitude=np.round(np.asarray(da.longitude, "float64") % 360, 3), latitude=np.round(np.asarray(da.latitude, "float64"), 3)).sortby("longitude").sortby("latitude")
    return da.sel(latitude=slice(*LAT), longitude=slice(*LON))


def save(mid, tag, f, F):
    """Keep this hour's fields for the next run."""
    rec = {}
    for k, s in FIELDS.items():
        if k not in F: continue
        g = _crop(F[k]); v = np.nan_to_num(np.asarray(g.values, "float64")) * s
        lat, lon = g.latitude.values.astype("float32"), g.longitude.values.astype("float32")
        if "lat" not in rec: rec["lat"], rec["lon"] = lat, lon
        if v.shape == (len(rec["lat"]), len(rec["lon"])): rec[k] = np.rint(v).astype("int32")
    if len(rec) < 3: return
    b = io.BytesIO(); np.savez_compressed(b, **rec); d = os.environ.get("CWX_CHG_DIR")         # (a folder for tests; otherwise R2 only)
    if d:
        from pathlib import Path
        p = Path(d) / prefix(mid, tag); p.mkdir(parents=True, exist_ok=True); (p / f"{f:03d}.npz").write_bytes(b.getvalue())
    else: accum._upload(prefix(mid, tag) + f"{f:03d}.npz", b.getvalue())


def load(mid, tag, f):
    name = prefix(mid, tag) + f"{f:03d}.npz"; d = os.environ.get("CWX_CHG_DIR")
    if d:
        from pathlib import Path
        b = (Path(d) / name).read_bytes() if (Path(d) / name).exists() else None
    elif not (os.environ.get("R2_ENDPOINT")): b = None
    else:
        import r2read
        b = r2read.get_bytes(os.environ.get("CWX_PREFIX", "") + name)
    if not b or b[:2] != b"PK": return None
    with np.load(io.BytesIO(b)) as z: return {k: (z[k] / FIELDS[k] if k in FIELDS else z[k]) for k in z.files}


def add(mid, run, f, F):
    """Put the change fields for hour f into F, against the newest earlier run that reaches this hour. Returns that run, or None."""
    import xarray as xr
    for back in (6, 12, 18, 24):
        old = run - dt.timedelta(hours=back); tag = f"{old:%Y%m%d%H}"
        a = load(mid, tag, f + back)
        if a is None: continue
        b = load(mid, tag, back) if f > 0 else None; ok = False
        for k in FIELDS:
            if k not in F or k not in a: continue
            tot = k.endswith("_tot")
            if tot and (b is None or k not in b): continue
            g = _crop(F[k])
            if not (np.array_equal(g.latitude.values.astype("float32"), a["lat"]) and np.array_equal(g.longitude.values.astype("float32"), a["lon"])): continue
            was = np.clip(a[k] - b[k], 0, None) if tot else a[k]
            F["d_" + k] = xr.DataArray((np.nan_to_num(g.values) - was).astype("float32"), coords=g.coords, dims=g.dims); ok = True
            if "n_" + k in KEYS: F["n_" + k] = g
        if ok: return old
    return None
