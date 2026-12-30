"""Measured rain and snow for "Forecast or real" on the Models page (site/implus.js): what fell in each 6 hours, on a grid.
Rain and melted snow: NOAA's MRMS (radar and gauges, second pass) from its open copy on Amazon. Snow depth that fell: NOAA NOHRSC's
snowfall analysis. Output: obs/{rain,snow}/{end of the 6 hours}.bin in the map's own number format (scripts/grids.py), 14 days of them.
The newest day is made again each time, because both get corrected as more reports come in.
python scripts/measured.py                       everything that is new
python scripts/measured.py rain 2026122918 out.bin    one period into a file"""
import datetime as dt, gzip, io, os, sys
import numpy as np, requests
from grids import pack

UTC = dt.timezone.utc


def rain(t):
    r = requests.get(f"https://noaa-mrms-pds.s3.amazonaws.com/CONUS/MultiSensor_QPE_06H_Pass2_00.00/{t:%Y%m%d}/MRMS_MultiSensor_QPE_06H_Pass2_00.00_{t:%Y%m%d-%H}0000.grib2.gz", timeout=60)
    if r.status_code in (403, 404): return None
    r.raise_for_status(); import eccodes
    g = eccodes.codes_new_from_message(gzip.decompress(r.content)); v = eccodes.codes_get_values(g).reshape(3500, 7000); eccodes.codes_release(g)      # 0.01 degrees from 54.995N, 129.995W
    v = np.where(v < 0, np.nan, v).reshape(700, 5, 1400, 5); ok = np.isfinite(v).sum((1, 3))
    v = np.where(ok >= 13, np.nansum(v, (1, 3)) / np.maximum(ok, 1), np.nan) / 25.4
    return pack(v, -129.975 + .05 * np.arange(1400), 54.975 - .05 * np.arange(700), 0, .01)


def snow(t):
    r = requests.get(f"https://www.nohrsc.noaa.gov/snowfall/data/{t:%Y%m}/sfav2_CONUS_6h_{t:%Y%m%d%H}.nc", timeout=60)
    if r.status_code == 404: return None
    r.raise_for_status(); import tempfile, xarray as xr
    with tempfile.NamedTemporaryFile(suffix=".nc") as fh:
        fh.write(r.content); fh.flush()
        with xr.open_dataset(fh.name) as ds: a = next(v for v in (ds[n].squeeze(drop=True) for n in ds.data_vars) if v.ndim == 2 and v.dims[0] in ("lat", "latitude") and v.dims[1] in ("lon", "longitude")).load()      # like obs_snow.py
    la, lo = a.dims; a = a.sortby(la, ascending=False).sortby(lo); u = str(a.attrs.get("units", "")).lower()
    v = np.asarray(a.values, "float64"); v = np.where(np.isfinite(v) & (v >= 0), v, np.nan) * (1 if u.startswith("in") else 1 / 25.4 if u.startswith("mm") else 39.37)
    if np.nanmax(v, initial=0) > 150: raise ValueError(f"snow up to {np.nanmax(v):.0f} in 6 hours: wrong units?")
    return pack(v, a[lo].values.astype(float), a[la].values.astype(float), 0, .05)


if __name__ == "__main__":
    if len(sys.argv) > 3:
        b = {"rain": rain, "snow": snow}[sys.argv[1]](dt.datetime.strptime(sys.argv[2], "%Y%m%d%H").replace(tzinfo=UTC)); print(len(b or b"")); open(sys.argv[3], "wb").write(b or b""); sys.exit()
    import boto3
    c, b = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"]), os.environ["R2_BUCKET"]
    have = {o["Key"]: o["LastModified"] for k in ("rain", "snow") for o in c.list_objects_v2(Bucket=b, Prefix=f"obs/{k}/").get("Contents", [])}
    now = dt.datetime.now(UTC); t0 = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=now.hour % 6); made = 0
    for n in range(24):
        t = t0 - dt.timedelta(hours=6 * n)
        for kind, fn in (("rain", rain), ("snow", snow)):
            k = f"obs/{kind}/{t:%Y%m%d%H}.bin"; old = have.get(k)
            if old and (old - t > dt.timedelta(hours=30) or now - old < dt.timedelta(hours=5) or n > 6): continue
            try: x = fn(t)
            except Exception as e: print(k, "failed:", repr(e)[:200], flush=True); continue
            if x: c.put_object(Bucket=b, Key=k, Body=x, ContentType="application/octet-stream", CacheControl="public, max-age=3600"); made += 1; print(k, len(x), flush=True)
    end = f"{now - dt.timedelta(days=14):%Y%m%d%H}"
    for k in have:
        if k.rsplit("/", 1)[1][:10] < end: c.delete_object(Bucket=b, Key=k)
    print("made", made)
