"""Observed snowfall maps for the Observations page: NOAA NOHRSC's National Gridded Snowfall Analysis drawn with the same
snowfall colours as the model maps (its own pictures use another scale). Writes data/obs-snow-{24h,48h,72h,season}.webp and
data/obs-snow.json; for a period missing there the page shows NOAA's own picture."""
import datetime as dt, json, os, tempfile
import numpy as np

BASE = "https://www.nohrsc.noaa.gov/snowfall/data"
PERIODS = {"24h": "Last 24 Hours", "48h": "Last 48 Hours", "72h": "Last 72 Hours", "season": "Season to Date"}

def grid(per, now):
    """Newest analysis of one period: (inches, lon, lat, valid time)."""
    import requests, xarray as xr
    t0 = now.replace(hour=now.hour // 6 * 6, minute=0, second=0, microsecond=0)
    for k in range(6):
        t = t0 - dt.timedelta(hours=6 * k); y = t.year if t.month >= 10 else t.year - 1
        what = f"{y}093012_to_{t:%Y%m%d%H}" if per == "season" else f"{per}_{t:%Y%m%d%H}"
        r = requests.get(f"{BASE}/{t:%Y%m}/sfav2_CONUS_{what}.nc", timeout=40)
        if r.status_code != 200: continue
        with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as fh: fh.write(r.content)
        try:
            with xr.open_dataset(fh.name) as ds:
                ll = ({"lat", "latitude"}, {"lon", "longitude"})             # the file also holds the grid boxes' corners: take the lat x lon field
                v = next(v for v in (ds[n].squeeze(drop=True) for n in ds.data_vars) if v.ndim == 2 and v.dims[0] in ll[0] and v.dims[1] in ll[1]).load()
        finally: os.remove(fh.name)
        la, lo = v[v.dims[0]].values, v[v.dims[1]].values; a = np.asarray(v.values, "float32")
        if la[0] > la[-1]: a, la = a[::-1], la[::-1]
        unit = str(v.attrs.get("units", "")).lower()
        a = np.where(np.isfinite(a) & (a >= 0), a, np.nan) * (1 if unit.startswith("in") else 1 / 25.4 if unit.startswith("mm") else 39.37)
        if not np.isfinite(a).any() or np.nanmedian(a) > 100: raise ValueError(f"unlikely amounts in {v.name} ({unit})")
        return a, lo, la, t
    return None

def draw(out, now=None):
    import models
    models.build_regions(); now = now or dt.datetime.utcnow(); got = {}
    P = dict(models.PBYID["snow_tot"])
    for per, lab in PERIODS.items():
        try:
            g = grid(per, now)
            if g is None: print("observed snow", per, "no file"); continue
            a, lo, la, t = g; fn = f"obs-snow-{per}.webp"
            models.draw_map(P, "conus", a, None, None, lo, la, f"Observed Snowfall, {lab} (in) \u2022 NOAA NOHRSC", f"Ending {t:%HZ %a %d %b %Y}", os.path.join(out, fn))
            got[per] = {"file": fn, "valid": f"{t:%Y-%m-%dT%H:00:00Z}"}; print("observed snow", per, t, a.shape, "max", round(float(np.nanmax(a)), 1), flush=True)
        except Exception as e: print("observed snow", per, type(e).__name__, str(e)[:120], flush=True)
    with open(os.path.join(out, "obs-snow.json"), "w") as fh: json.dump(got, fh)
    return got
