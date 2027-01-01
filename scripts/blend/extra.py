"""The other models our AI listens to, and what the weather is doing right now.

HRRR and RRFS (NOAA, 3 km, hours 6 to 48 and 6 to 84), NOAA's 3 km ensemble REFS (to 60, for second.py), Canada's GDPS (to 240, read from
Open-Meteo's open archive, CC BY 4.0), all and Germany's AI model AICON (to 180, aicon.py), all from the same run time as ours. Readings: NOAA's hourly map of measured temperatures (RTMA)
from the first hours after the run time. All of it is best effort: what isn't out in time is left out and the run goes on."""
import json, os, subprocess, tempfile, time, numpy as np, eccodes
from datetime import datetime, timedelta
import feeds
from feeds import get, gfs_url, crop, LAT, LON
from model import D
J = None                                                        # set by run.py
HRRR = "https://noaa-hrrr-bdp-pds.s3.amazonaws.com"; RRFS = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod"; OM = "https://openmeteo.s3.amazonaws.com/data_run"; RTMA = "https://noaa-rtma-pds.s3.amazonaws.com"
REFS = "https://noaa-rrfs-ops-pds.s3.amazonaws.com"; LAST = {"hrrr": 48, "rrfs": 84, "aicon": 180, "refs": 60}; WORLD = {"gdps": ("cmc_gem_gdps_15km", .15, .15)}
_c = {}
def mean(la, lo, v):
    """Average of a finer grid's points in each of our quarter-degree squares; NaN where it has none."""
    k = (v.size, float(la.flat[0]), float(la.flat[-1])); n = len(LAT) * len(LON)
    if k not in _c:
        lo = (lo + 180) % 360 - 180; i = np.round((LAT[0] - la) * 4).astype(int); j = np.round((lo - LON[0]) * 4).astype(int)
        c = np.where((i >= 0) & (i < len(LAT)) & (j >= 0) & (j < len(LON)), i * len(LON) + j, -1).ravel(); _c[k] = c, np.bincount(c[c >= 0], minlength=n)
    c, all_ = _c[k]; v = v.ravel(); ok = (c >= 0) & np.isfinite(v); m = np.bincount(c[ok], minlength=n); full = m >= np.maximum(1, .6 * np.median(all_[all_ > 0]))
    return np.where(full, np.bincount(c[ok], v[ok], minlength=n) / np.maximum(m, 1), np.nan).reshape(len(LAT), len(LON)).astype("f4")
def fine(b):
    h = eccodes.codes_new_from_message(b)
    try:
        eccodes.codes_set(h, "missingValue", 9.999e20); v = eccodes.codes_get_values(h); k = ("ll", v.size)
        if k not in _c: _c[k] = eccodes.codes_get_array(h, "latitudes"), eccodes.codes_get_array(h, "longitudes")
        return mean(*_c[k], np.where(v > 9e20, np.nan, v))
    finally: eccodes.codes_release(h)
def index(u): ix = get(u + ".idx"); return [l.split(":") for l in ix.decode().strip().split("\n")] if ix else []
def piece(u, L, name, level, label=None):
    for a, l in enumerate(L):
        if l[3] == name and l[4] == level and (label is None or l[5] == label): return get(u, (l[1], int(L[a + 1][1]) - 1 if a + 1 < len(L) else ""))
def url(m, d, h): return f"{HRRR}/hrrr.{d:%Y%m%d}/conus/hrrr.t{d:%H}z.wrfsfcf{h:02d}.grib2" if m == "hrrr" else f"{RRFS}/rrfs.{d:%Y%m%d}/{d:%H}/rrfs.t{d:%H}z.2dfld.3km.f{h:03d}.conus.grib2"
def total(m, d, h):
    u = url(m, d, h); b = piece(u, index(u), "APCP", "surface", f"0-{h // 24} day acc fcst" if h % 24 == 0 else f"0-{h} hour acc fcst"); return None if b is None else fine(b)
def refs(d, h):
    """NOAA's 14-forecast ensemble at 3 km: average and spread of temperature and of 6 hours of rain, and its rain with single forecasts' amounts (lp)."""
    o = {}
    for q in ("mean", "sprd", "lpmm"):
        u = f"{REFS}/refs.{d:%Y%m%d}/{d:%H}/ensprod/refs.t{d:%H}z.{q}.f{h:02d}.conus.grib2"; L = index(u); lab = next((l[5] for l in L if l[3] == "APCP" and l[5].startswith(f"{h - 6}-{h} hour acc")), None)
        for k, a in ((None if q == "lpmm" else {"mean": "t2", "sprd": "sd"}[q], ("TMP", "2 m above ground")), ({"mean": "pr", "sprd": "ps", "lpmm": "lp"}[q], ("APCP", "surface", lab))):
            b = piece(u, L, *a) if k and L and a[-1] else None
            if b is not None: o[k] = fine(b)
        for k, *a in (("ws", "WIND", "10 m above ground"), ("d2", "DPT", "2 m above ground")) if q != "lpmm" and L else ():      # wind and dew point, for second.wind
            b = piece(u, L, *a)
            if b is not None: o[k + q[0]] = fine(b)
    return o
def noaa(m, d, h):
    if m == "refs": return refs(d, h)
    if m == "aicon": import aicon; return {k: a for k, a in aicon.hour(d, h).items() if k in ("t2", "pr")} if h <= aicon.last(d) and aicon.out(d, h) else {}
    u = url(m, d, h); L = index(u); b = piece(u, L, "TMP", "2 m above ground") if L else None; o = {}
    if b is None: return o
    o["t2"] = fine(b); a = total(m, d, h); p = 0 if h == 6 else total(m, d, h - 6)
    if a is not None and p is not None: o["pr"] = np.maximum(a - p, 0)
    return o

def canada(d, h):
    """The Canadian GDPS straight from its own server, file by file as it is made (00Z and 12Z; hour 240 about 5 h 4 min after the run time), for the trial (model.joined)."""
    from scipy.ndimage import map_coordinates; import maps; M = maps.models.GDPS; o = {}
    for k, n in (("t2", "AirTemp_AGL-2m"), ("msl", "Pressure_MSL"), ("z500", "GeopotentialHeight_IsbL-0500"), ("t850", "AirTemp_IsbL-0850"), ("pr", "Precip-Accum6h_Sfc")):
        f = M._file(d, h, n)
        if f is None: raise IOError(f"canada {h}: no {n}")
        g = eccodes.codes_new_from_message(f.read_bytes())
        try:
            a = eccodes.codes_get_values(g).reshape(eccodes.codes_get(g, "Nj"), eccodes.codes_get(g, "Ni")); p = [eccodes.codes_get(g, x) for x in ("latitudeOfFirstGridPointInDegrees", "latitudeOfLastGridPointInDegrees", "longitudeOfFirstGridPointInDegrees")]
        finally: eccodes.codes_release(g)
        y = (LAT - p[0]) / (p[1] - p[0]) * (a.shape[0] - 1); x = ((LON - p[2]) % 360) / (360 / a.shape[1]); o[k] = map_coordinates(a, np.meshgrid(y, x, indexing="ij"), order=1, mode="grid-wrap").astype("f4")
    M.tidy(d, h); o["z500"] *= 10 if o["z500"].mean() < 1000 else 1; o["msl"] *= 100 if o["msl"].mean() < 2000 else 1; print(f"canada {h}:", {k: round(float(x.mean()), 1) for k, x in o.items()}, flush=True); return o
def path(m, h): return f"{J.dir}/d/x-{m}-{h}.npz"
def read(a):
    """HRRR or RRFS at one hour. Never raises."""
    h, m = a
    if h > LAST[m] or os.path.exists(path(m, h)): return
    try: o = noaa(m, J.run, h)
    except Exception as e: print("extra", m, h, type(e).__name__, str(e)[:100], flush=True); return
    if "t2" in o: np.savez(path(m, h), **o)
def world(m):
    """The Canadian run, all hours at once. True if it's there. Never raises."""
    if os.path.exists(f"{J.dir}/d/x-{m}.ok"): return True
    try:
        import omfiles
        name, dy, dx = WORLD[m]; b = f"{OM}/{name}/{J.run:%Y/%m/%d/%H}00Z/"; meta = get(b + "meta.json")
        if not meta: return False
        T = [round((datetime.strptime(x, "%Y-%m-%dT%H:%MZ") - J.run).total_seconds() / 3600) for x in json.loads(meta)["valid_times"]]; O = {}
        i = slice(int((LAT[-1] - .2 + 90) / dy), int((LAT[0] + .2 + 90) / dy) + 2); j = slice(int((LON[0] - .2 + 180) / dx), int((LON[-1] + .2 + 180) / dx) + 2); la, lo = np.meshgrid(-90 + dy * np.arange(i.start, i.stop), -180 + dx * np.arange(j.start, j.stop), indexing="ij")
        for k, f in (("t2", "temperature_2m"), ("pr", "precipitation")):
            with tempfile.TemporaryDirectory() as t:
                subprocess.run(["curl", "-sfm", "240", "--retry", "3", "-o", t + "/f.om", b + f + ".om"], check=True); A = omfiles.OmFileReader(t + "/f.om")[i, j, :]
            s = len(T) - A.shape[-1]                             # precipitation can start one step later
            for h in J.hours:
                if h not in T: continue
                q = [n - s for n, x in enumerate(T) if h - 6 < x <= h] if k == "pr" else [T.index(h) - s]
                O.setdefault(h, {})[k] = mean(la, lo, A[..., q].sum(-1)) + (273.15 if k == "t2" else 0)
        for h, o in O.items(): np.savez(path(m, h), **o)
        open(f"{J.dir}/d/x-{m}.ok", "w").close(); print("extra", m, len(O), "hours, to", max(O), flush=True); return True
    except Exception as e: print("extra", m, type(e).__name__, str(e)[:120], flush=True); return False
def saved(h):
    o = {}
    for m in (*LAST, *WORLD):
        if os.path.exists(path(m, h)):
            with np.load(path(m, h)) as z: o[m] = {k: z[k] for k in z.files}
    return o

def readings():
    """How far the GFS and HRRR are off right now: measured temperature minus their average, 3 (or 2) hours into the run. Never raises."""
    f = f"{J.dir}/d/now.npz"
    if os.path.exists(f): return True
    for h in (3, 2):
        try:
            v = J.run + timedelta(hours=h); u = f"{RTMA}/rtma2p5.{v:%Y%m%d}/rtma2p5.t{v:%H}z.2dvaranl_ndfd.grb2_wexp"; b = piece(u, index(u), "TMP", "2 m above ground")
            if b is None: continue
            t = fine(b); g = gfs_url(J.run, h) if feeds.there([gfs_url(J.run, h) + ".idx"]) else gfs_url(J.run, h, 1); a = crop(piece(g, index(g), "TMP", "2 m above ground")); q = url("hrrr", J.run, h); c = fine(piece(q, index(q), "TMP", "2 m above ground"))
            np.savez(f, e=t - (a + c) / 2, h=h); print("readings from hour", h, flush=True); return True
        except Exception as e: print("readings", h, type(e).__name__, str(e)[:100], flush=True)
    return False
def now():
    f = f"{J.dir}/d/now.npz"
    if not os.path.exists(f): return None
    with np.load(f) as z: return z["e"], int(z["h"])
