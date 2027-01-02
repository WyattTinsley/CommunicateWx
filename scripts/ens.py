"""Ensembles: ECMWF EPS, ECMWF AIFS ensemble, CMC GEPS (NAEFS copy on NOMADS) and NOAA AIGEFS.

For each forecast hour every member's fields are fetched with HTTP range requests (only the GRIB messages we need),
decoded with eccodes, folded into running sums for the ensemble mean / spread maps, and sampled at the airports for
the meteogram plumes. Memory stays small: no member field is kept once it has been added in.

Standard keys every source produces per member (any it cannot supply are left out):
  t2m K, msl Pa, z500 gpm, t850 K, apcp mm in the 6 h ending at the hour, snow mm water equivalent in that 6 h,
  tcc %, pwat mm.
"""
import datetime as dt, json, os, re, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np

WORLD = os.environ.get("CWX_AREA") == "wd"                     # the whole world's numbers (scripts/areas.py)
LAT_MIN = -90.0 if WORLD else 0.0   # every other map region and every airport is in the northern hemisphere
PT_VARS = ("t2m", "apcp", "snow", "tcc", "pwat", "z500", "t850", "gust", "wind", "cape", "tmax", "tmin")   # airport meteograms; a model leaves out what it lacks
_tls = threading.local()

def _session():
    s = getattr(_tls, "s", None)
    if s is None:
        import requests
        from requests.adapters import HTTPAdapter
        s = requests.Session(); s.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=16)); _tls.s = s
    return s

class _Throttle:
    """At most `per_min` requests a minute from this process (NOMADS blocks addresses that go much faster)."""
    def __init__(self, per_min, procs=None):
        procs = int(procs or os.environ.get("ENS_PROCS") or os.cpu_count() or 1)       # the hour workers run side by side
        self.gap = 60.0 * procs / per_min if per_min else 0; self.lock = threading.Lock(); self.t = 0.0
    def wait(self):
        if not self.gap: return
        with self.lock:
            now = time.monotonic(); t = max(now, self.t); self.t = t + self.gap
        if t > now: time.sleep(t - now)

def http(url, rng=None, throttle=None, tries=4, timeout=90):
    for k in range(tries):
        if throttle: throttle.wait()
        try:
            r = _session().get(url, headers={"Range": f"bytes={rng[0]}-{rng[1]}" if rng[1] is not None else f"bytes={rng[0]}-"} if rng else None, timeout=timeout)
            if r.status_code in (200, 206): return r.content
            if r.status_code in (403, 404): return None
        except Exception: pass
        time.sleep(2 + 3 * k)
    return None

# Whatever an hour should have but could not be downloaded is noted here. An hour with something missing is not called
# finished: it is drawn again in the next build, a few times at most. (Before Dec 23 2026 a failed download left a hole in
# the hour strip for good, and an hour whose members were still being uploaded was averaged from the 1 member there was.)
MISSED = []                     # emptied by models.work() before each hour
SHARE = .9                      # of the members must be in before an hour's mean, spread, chance and member maps are drawn

def missed(what):
    if what not in MISSED: MISSED.append(what)

# ----------------------------------------------------------------------------- GRIB decoding
class Grid:
    """Maps a decoded message onto a common grid: latitude ascending from LAT_MIN, longitude 0..360 ascending."""
    def __init__(self, h):
        import eccodes as ec
        ni, nj = ec.codes_get(h, "Ni"), ec.codes_get(h, "Nj")
        la0, la1 = ec.codes_get(h, "latitudeOfFirstGridPointInDegrees"), ec.codes_get(h, "latitudeOfLastGridPointInDegrees")
        lo0, dlo = ec.codes_get(h, "longitudeOfFirstGridPointInDegrees"), ec.codes_get(h, "iDirectionIncrementInDegrees")
        self.shape = (nj, ni)
        lat = np.linspace(la0, la1, nj); lon = (lo0 + dlo * np.arange(ni)) % 360
        self.flip = lat[0] > lat[-1]
        if self.flip: lat = lat[::-1]
        self.roll = int(np.argmin(lon)); lon = np.roll(lon, -self.roll)
        self.j0 = int(np.searchsorted(lat, LAT_MIN - 1e-6))
        self.lat = lat[self.j0:]; self.lon = lon
    def put(self, v):
        v = v.reshape(self.shape)
        if self.flip: v = v[::-1]
        return np.roll(v, -self.roll, axis=1)[self.j0:]

def decode(buf, grids):
    """GRIB2 message bytes -> (values on the common grid, units). Grids are cached per shape."""
    import eccodes as ec
    h = ec.codes_new_from_message(buf)
    try:
        key = (ec.codes_get(h, "Ni"), ec.codes_get(h, "Nj"), ec.codes_get(h, "latitudeOfFirstGridPointInDegrees"), ec.codes_get(h, "longitudeOfFirstGridPointInDegrees"))
        g = grids.get(key) or grids.setdefault(key, Grid(h))
        v = ec.codes_get_values(h).astype("float32")
        if ec.codes_get(h, "bitmapPresent"):
            v[v == ec.codes_get(h, "missingValue")] = np.nan
        try: units = ec.codes_get(h, "units")
        except Exception: units = ""
        return g.put(v), units, g
    finally:
        ec.codes_release(h)

# ----------------------------------------------------------------------------- sources
class _Ens:
    ens = True; spread = True; meteo = False; ensmeteo = True; ai = False
    skip_groups = ("States",)        # mean maps for the continent, CONUS and US regions; no per-state zooms
    res = "0.5°"; run_step = 12; throttle = None; threads = 12
    hours = list(range(0, 361, 6))
    fields = {}                      # standard keys this source can supply (drives which map products exist)

    @classmethod
    def members(cls, run): return []
    @classmethod
    def tasks(cls, run, f):
        """{member: {raw key: (url, (a, b))}} for this hour, or None when the hour is not published yet."""
        raise NotImplementedError
    @classmethod
    def derive(cls, raw, units, f):
        """Raw decoded arrays for one member -> standard keys."""
        raise NotImplementedError
    # load(run, f, need) is _load below

def _fetch_member(spec, throttle):
    out = {}
    for k, (url, rng) in spec.items():
        b = http(url, rng, throttle)
        if b: out[k] = b
    return out

AIRPORTS = None                 # set by models.py (the big airports only)
_AIX = {}

def land_ix(la0, dla, nla, lo0, dlo, nlo, lat, lon):
    """Grid indices for points: of the 4 grid points around each place, the nearest one that is on land
    (a coastal airport otherwise often gets a point over the ocean, with less snow and milder temperatures);
    the plain nearest point when none of the 4 is on land."""
    lat = np.asarray(lat, "float64"); lon = np.asarray(lon, "float64") % 360
    fy = (lat - la0) / dla; fx = (lon - lo0) / dlo
    iy = np.clip(np.rint(fy).astype(int), 0, nla - 1); ix = np.rint(fx).astype(int) % nlo
    try:
        import models, shapely
        land = models._land()
    except Exception: land = None
    if land is None: return iy, ix
    cy = np.stack([np.floor(fy), np.floor(fy), np.ceil(fy), np.ceil(fy)]).astype(int).clip(0, nla - 1)
    cx = np.stack([np.floor(fx), np.ceil(fx), np.floor(fx), np.ceil(fx)]).astype(int) % nlo
    clat = la0 + cy * dla; clon = lo0 + cx * dlo; clon = np.where(clon > 180, clon - 360, clon)
    on = shapely.contains_xy(land, clon, clat)
    d = (clat - lat) ** 2 + ((np.where(clon < 0, clon + 360, clon) - lon) * np.cos(np.deg2rad(lat))) ** 2
    d = np.where(on, d, np.inf); k = np.argmin(d, axis=0); has = np.isfinite(d.min(axis=0))
    n = np.arange(len(lat))
    return np.where(has, cy[k, n], iy), np.where(has, cx[k, n], ix)

def _airport_ix(G):
    key = (len(G.lat), len(G.lon), float(G.lat[0]), float(G.lon[1] - G.lon[0]))
    if key not in _AIX:
        lat = np.array([a["lat"] for a in AIRPORTS]); lon = np.array([a["lon"] for a in AIRPORTS])
        _AIX[key] = land_ix(float(G.lat[0]), float(G.lat[1] - G.lat[0]), len(G.lat), float(G.lon[0]), float(G.lon[1] - G.lon[0]), len(G.lon), lat, lon)
    return _AIX[key]

# Chance maps: (field, member running total in mm of water, threshold in mm). Snow at 10:1, so 1 inch of snow = 2.54 mm of water.
PROB = [("ps1", "sft", 2.54), ("ps3", "sft", 7.62), ("ps6", "sft", 15.24), ("pq05", "tpt", 12.7), ("pq1", "tpt", 25.4)]

# ---- Member snowfall maps: each member's total snow (10:1) once a day, over the CONUS map only.
# ECMWF and REPS give each member's running total ("sft"). GEFS, GEPS and AIGEFS only give 6-hour buckets ("snow"), so every
# hour's buckets are kept (locally and on R2, like accum.py) and the total for hour F is the sum of the buckets up to F.
# Shards draw hours in parallel, so a bucket another shard has not finished yet is fetched here (snow fields only).
MEM_EVERY, MEM_STEP = 24, 6

def _mem_box(G):
    """Row and column slices of the common grid (lat ascending, lon 0-360) that cover the CONUS map, Lambert corners included."""
    return (slice(int(np.searchsorted(G.lat, 12)), int(np.searchsorted(G.lat, 62))),
            slice(int(np.searchsorted(G.lon, 222)), int(np.searchsorted(G.lon, 304))))

def _mem_key(mid, tag, f): return f"memsnow/{mid}/{tag}/{f:03d}.npz"

def _mem_file(mid, tag, f):
    from pathlib import Path
    d = Path(os.environ.get("CWX_ACC_DIR", "/tmp/cwx-acc")) / "memsnow" / mid / tag; d.mkdir(parents=True, exist_ok=True)
    return d / f"{f:03d}.npz"

def _mem_save(mid, tag, f, B):
    import io
    names = sorted(B); buf = io.BytesIO()
    np.savez_compressed(buf, names=np.array(names), v=np.stack([B[k] for k in names]).astype("float16"))
    data = buf.getvalue(); _mem_file(mid, tag, f).write_bytes(data)
    try:
        import accum; accum._upload(_mem_key(mid, tag, f), data)
    except Exception as e: print(f"  [{mid} f{f:03d}] member snow upload: {type(e).__name__}: {str(e)[:80]}", flush=True)

def _mem_read(mid, tag, f):
    p = _mem_file(mid, tag, f)
    if not p.exists():
        try:
            import r2read
            b = r2read.get_bytes(os.environ.get("CWX_PREFIX", "") + _mem_key(mid, tag, f))
            if not (b and b[:2] == b"PK"): return None
            p.write_bytes(b)
        except Exception: return None
    try:
        with np.load(p) as z: return {str(k): z["v"][i].astype("float32") for i, k in enumerate(z["names"])}
    except Exception: p.unlink(missing_ok=True); return None

def _mem_bucket(cls, run, f):
    """One hour's 6-hour snow for every member (CONUS box), fetched with only the fields snow needs. Saved for reuse."""
    T = cls.tasks(run, f)
    if not T: return None
    keep = ("apcp", "csnow", "t2m", "t850")
    T = {m: {k: v for k, v in spec.items() if k in keep} for m, spec in T.items()}
    throttle = cls.throttle and _Throttle(cls.throttle, getattr(cls, "procs", None))
    grids, B = {}, {}
    with ThreadPoolExecutor(cls.threads) as pool:
        futs = {pool.submit(_fetch_member, spec, throttle): m for m, spec in T.items()}
        for fu in as_completed(futs):
            m = futs[fu]; raw, units, G = {}, {}, None
            for k, b in (fu.result() or {}).items():
                try: raw[k], units[k], G = decode(b, grids)
                except Exception: pass
            sn = cls.derive(raw, units, f).get("snow") if raw else None
            if sn is not None and G is not None:
                iy, ix = _mem_box(G); B[str(m)] = np.clip(np.nan_to_num(sn[iy, ix]), 0, None).astype("float32")
    if len(B) < 10: return None
    old = _mem_read(cls.id, f"{run:%Y%m%d%H}", f) or {}
    B = {**old, **B}                                                # never swap a fuller set for a thinner one
    _mem_save(cls.id, f"{run:%Y%m%d%H}", f, B)
    return B

def _mem_totals(cls, run, f, cur):
    """Each member's total snow (mm of water) at hour f: this hour's bucket plus every earlier one. {} when a bucket is missing."""
    tag = f"{run:%Y%m%d%H}"; tot = {k: v.astype("float32").copy() for k, v in cur.items()}
    for h in range(MEM_STEP, f, MEM_STEP):
        B = _mem_read(cls.id, tag, h)
        if B is None or any(k not in B for k in tot):               # not there yet, or saved while some members were still on their way
            try:
                B2 = _mem_bucket(cls, run, h)
                if B2 and (B is None or len(B2) > len(B)): B = B2
            except Exception as e: print(f"  [{cls.id} f{f:03d}] member snow bucket f{h:03d}: {type(e).__name__}: {str(e)[:80]}", flush=True); B = None
        if B is None:
            print(f"  [{cls.id} f{f:03d}] member snow: hour {h} missing, no member maps this hour", flush=True); return {}
        for k in list(tot):
            if k in B and B[k].shape == tot[k].shape: tot[k] += B[k]
            else: tot.pop(k)                                     # a member missing one bucket has no true total
    return tot

def _load(cls, run, f, need):
    T = cls.tasks(run, f)
    if not T: return None
    def items():
        """Each member as it finishes downloading: (member, its fields as standard keys, its grid)."""
        grids, G = {}, None
        throttle = cls.throttle and _Throttle(cls.throttle, getattr(cls, "procs", None))
        with ThreadPoolExecutor(cls.threads) as pool:
            futs = {pool.submit(_fetch_member, spec, throttle): m for m, spec in T.items()}
            for fu in as_completed(futs):
                m = futs[fu]; got = fu.result()
                if not got: continue
                raw, units = {}, {}
                for k, b in got.items():
                    try: raw[k], units[k], G = decode(b, grids)
                    except Exception as e: print(f"  [{cls.id} f{f:03d} {m}] decode {k}: {type(e).__name__}: {str(e)[:80]}", flush=True)
                yield m, cls.derive(raw, units, f), G
    return _fold(cls, f, items(), run)

def _fold(cls, f, items, run=None):
    """Fold the members into the ensemble mean, spread and chance maps and sample every member at the airports.
    items: (member, {standard key: array}, grid with .lat and .lon) one member at a time, so no member is kept."""
    import xarray as xr
    acc, sq, n, G = {}, {}, {}, None
    cnt, ncnt = {}, {}
    pts = {k: {} for k in PT_VARS}
    mem_on = run is not None and f > 0 and getattr(cls, "mem_snow", True) and not WORLD
    want_tot = mem_on and f % MEM_EVERY == 0
    memtot, membk = {}, {}                                         # member snow maps: running totals / this hour's 6 h buckets
    for m, std, g in items:
        if g is not None: G = g
        if mem_on and G is not None:
            iy, ix = _mem_box(G)
            if std.get("sft") is not None:
                if want_tot: memtot[str(m)] = np.clip(np.nan_to_num(std["sft"][iy, ix]), 0, None).astype("float32")
            elif std.get("snow") is not None:
                membk[str(m)] = np.clip(np.nan_to_num(std["snow"][iy, ix]), 0, None).astype("float32")
        for pk, k, thr in PROB:                                    # chance maps: count members at or above each threshold
            v = std.get(k)
            if v is None: continue
            if pk not in cnt: cnt[pk] = np.zeros(v.shape, "float32"); ncnt[pk] = 0
            cnt[pk] += (v >= thr); ncnt[pk] += 1
        for k, v in std.items():
            if v is None or k in ("tpt", "sft"): continue
            v = v.astype("float64")
            if k not in acc: acc[k] = np.zeros_like(v); sq[k] = np.zeros_like(v); n[k] = 0
            acc[k] += v; sq[k] += v * v; n[k] += 1
        if AIRPORTS and G is not None:
            iy, ix = _airport_ix(G)
            for k in PT_VARS:
                if std.get(k) is not None: pts[k][m] = std[k][iy, ix].astype("float32")
    if not acc or G is None: return None
    exp = len(cls.mem_names(run)) if run is not None else 0; enough = max(1, SHARE * exp)
    for k in acc:
        if n[k] < enough: missed(f"{k} ({n[k]} of {exp} members)")
    for k in cls.fields:
        if f > 0 and k not in acc and k not in cnt: missed(k)
    coords = {"latitude": G.lat, "longitude": G.lon}
    out = {}
    for k in acc:
        mean = acc[k] / n[k]; var = np.maximum(sq[k] / n[k] - mean * mean, 0)
        out[k] = xr.DataArray(mean.astype("float32"), coords=coords, dims=("latitude", "longitude"))
        out[k + "_s"] = xr.DataArray(np.sqrt(var).astype("float32"), coords=coords, dims=("latitude", "longitude"))
    for pk in cnt:
        if ncnt[pk] >= 10: out[pk] = xr.DataArray(cnt[pk] / ncnt[pk], coords=coords, dims=("latitude", "longitude"))
    if len(membk) >= 10:
        try:
            _mem_save(cls.id, f"{run:%Y%m%d%H}", f, membk)
            if want_tot: memtot = _mem_totals(cls, run, f, membk)
        except Exception as e: print(f"  [{cls.id} f{f:03d}] member snow: {type(e).__name__}: {str(e)[:100]}", flush=True)
    if want_tot and (memtot or membk) and len(memtot) < enough: missed(f"member snow ({len(memtot)} of {exp} members)")
    if want_tot and len(memtot) >= 10:
        names = [str(x) for x in cls.mem_names(run)] or sorted(memtot, key=cls.order)
        shp = next(iter(memtot.values())).shape; iy, ix = _mem_box(G)
        out["snow_mem"] = xr.DataArray(np.stack([memtot.get(k, np.full(shp, np.nan, "float32")) for k in names]),
                                       coords={"member": names, "latitude": G.lat[iy], "longitude": G.lon[ix]}, dims=("member", "latitude", "longitude"))
    mem = sorted({m for k in pts for m in pts[k]}, key=cls.order)
    if AIRPORTS and mem:
        e = {"_members": np.array([str(m) for m in mem])}
        for k in PT_VARS:
            if pts[k]: e[k] = np.stack([pts[k].get(m, np.full(len(AIRPORTS), np.nan, "float32")) for m in mem])
        out["_ens"] = e
    print(f"  [{cls.id} f{f:03d}] {len(mem)} members, fields {sorted(acc)} n={min(n.values())}-{max(n.values())}", flush=True)
    return out

_Ens.load = classmethod(_load)
_Ens.mem_names = classmethod(lambda cls, run: cls.members(run))   # every member, in map order (the member grid keeps a spot for each)
_Ens.order = staticmethod(lambda m: (0 if str(m) in ("0", "c00", "000") else 1, str(m).zfill(3)))

# ---- ECMWF open data (index files in JSON lines, one index per step)
G_ECMWF = "https://storage.googleapis.com/ecmwf-open-data"

def _ecmwf_index(url):
    b = http(url + ".index")
    if not b: return None
    return [json.loads(x) for x in b.decode().splitlines() if x.strip()]

class _ECMWFEns(_Ens):
    res = "0.25°"; path = ""; kinds = ("ef",)
    want = {}                                   # raw key -> (param, levtype, levelist)
    @classmethod
    def base(cls, run, f, kind): return f"{G_ECMWF}/{run:%Y%m%d}/{run:%H}z/{cls.path}/0p25/enfo/{run:%Y%m%d%H}0000-{f}h-enfo-{kind}"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=7)
        t = t.replace(hour=(t.hour // cls.run_step) * cls.run_step)
        for k in range(6):
            c = t - dt.timedelta(hours=cls.run_step * k)
            if requests.head(cls.base(c, 0, cls.kinds[-1]) + ".index", timeout=30).status_code == 200: return c
        raise RuntimeError(f"no recent {cls.path} run found")
    @classmethod
    def tasks(cls, run, f):
        T = {}
        for step, keys in ((f, cls.want), (f - 6, {k: v for k, v in cls.want.items() if k in ("tp", "sf")})):
            if step < 0 or not keys: continue
            for kind in cls.kinds:
                url = cls.base(run, step, kind); rows = _ecmwf_index(url)
                if rows is None:
                    if step == f: return None
                    continue
                for r in rows:
                    for k, (p, lt, lev) in keys.items():
                        if r["param"] == p and r.get("levtype") == lt and (lev is None or r.get("levelist") == lev):
                            m = int(r.get("number") or 0)
                            T.setdefault(m, {})[k if step == f else k + "_prev"] = (url + ".grib2", (r["_offset"], r["_offset"] + r["_length"] - 1))
        return T
    @classmethod
    def derive(cls, raw, units, f):
        def mm(k):
            v = raw.get(k)
            if v is None: return None
            return v * 1000.0 if units.get(k) == "m" or np.nanmax(v) < 2.0 and cls.tp_in_m else v
        out = {"t2m": raw.get("t2m"), "msl": raw.get("msl"), "z500": raw.get("z500"), "t850": raw.get("t850"), "pwat": raw.get("pwat"),
               "gust": raw.get("gust"), "cape": raw.get("cape"), "tmax": raw.get("tmax"), "tmin": raw.get("tmin")}
        if out["z500"] is not None and np.nanmax(out["z500"]) > 20000: out["z500"] = out["z500"] / 9.80665     # geopotential -> metres
        if raw.get("tcc") is not None: out["tcc"] = raw["tcc"] * (100.0 if np.nanmax(raw["tcc"]) <= 1.01 else 1.0)
        tpt, sft = mm("tp"), mm("sf")                               # ECMWF accumulates from the start: each member's running total
        if tpt is not None: out["tpt"] = tpt if f else np.zeros_like(tpt)
        if sft is not None: out["sft"] = sft if f else np.zeros_like(sft)
        if f == 0:
            if raw.get("tp") is not None: out["apcp"] = np.zeros_like(raw["tp"])
            if raw.get("sf") is not None: out["snow"] = np.zeros_like(raw["sf"])
        else:
            tp, tp0, sf, sf0 = mm("tp"), mm("tp_prev"), mm("sf"), mm("sf_prev")
            if tp is not None:
                if tp0 is None and f == 6: tp0 = tp * 0
                if tp0 is not None: out["apcp"] = np.clip(tp - tp0, 0, None)
            if sf is not None:
                if sf0 is None and f == 6: sf0 = sf * 0
                if sf0 is not None: out["snow"] = np.clip(sf - sf0, 0, None)
        return out

class EPS(_ECMWFEns):
    """ECMWF IFS ensemble: 50 perturbed members, 0.25 degree, to day 15 (00/12 UTC) or 144 h (06/18 UTC)."""
    id, name, path, kinds = "eps", "ECMWF EPS", "ifs", ("ef",)
    tp_in_m = True; run_step = 6                               # 06z/18z runs are free too, out to 144 h
    @classmethod
    def hours_for(cls, run): return list(range(0, 145, 6)) if run.hour in (6, 18) else list(range(0, 361, 6))
    want = {"t2m": ("2t", "sfc", None), "msl": ("msl", "sfc", None), "tcc": ("tcc", "sfc", None), "pwat": ("tcwv", "sfc", None),
            "z500": ("gh", "pl", "500"), "t850": ("t", "pl", "850"), "tp": ("tp", "sfc", None), "sf": ("sf", "sfc", None),
            "gust": ("10fg", "sfc", None), "cape": ("mucape", "sfc", None), "tmax": ("mx2t3", "sfc", None), "tmin": ("mn2t3", "sfc", None)}
    fields = {k: 1 for k in ("t2m", "msl", "tcc", "pwat", "z500", "t850", "apcp", "snow", "ps1", "ps3", "ps6", "pq05", "pq1")}
    @classmethod
    def mem_names(cls, run): return list(range(1, 51))

class AIFSEns(_ECMWFEns):
    """ECMWF AIFS ensemble (AI): control + 50 members, 0.25 degree, to day 15."""
    id, name, path, kinds, ai_ens = "aifsens", "ECMWF AIFS Ens", "aifs-ens", ("cf", "pf"), True
    tp_in_m = False; run_step = 6                              # all four runs a day go out 15 days
    want = {"t2m": ("2t", "sfc", None), "msl": ("msl", "sfc", None), "tcc": ("tcc", "sfc", None), "pwat": ("tcw", "sfc", None),
            "t850": ("t", "pl", "850"), "z500": ("z", "pl", "500"), "tp": ("tp", "sfc", None), "sf": ("sf", "sfc", None)}
    fields = {k: 1 for k in ("t2m", "msl", "tcc", "pwat", "t850", "apcp", "snow", "ps1", "ps3", "ps6", "pq05", "pq1")}
    @classmethod
    def mem_names(cls, run): return list(range(0, 51))

# ---- NCEP-style files with wgrib2 .idx (one file per member per hour)
N_COM = "https://nomads.ncep.noaa.gov/pub/data/nccf/com"

def _idx(url, throttle):
    b = http(url + ".idx", throttle=throttle)
    if not b: return None
    rows = [x.split(":") for x in b.decode(errors="replace").strip().splitlines()]
    return [(int(a[1]), (int(b[1]) - 1) if b else None, ":" + ":".join(a[3:])) for a, b in zip(rows, rows[1:] + [None])]

def _match(rows, pats):
    for a, b, txt in rows or []:
        if any(p in txt for p in pats): return (a, b)
    return None

class _NcepEns(_Ens):
    throttle = 110; threads = 6
    procs = 1 if WORLD else 2      # NOMADS limits requests per address, so fewer hours at once lets each one finish sooner (the world's machines draw one at a time)
    want = {}                       # raw key -> (file kind, [patterns]); "{f0}" / "{f}" are filled in
    @classmethod
    def url(cls, run, f, m, kind): raise NotImplementedError
    @classmethod
    def latest_run(cls, now):
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=6)
        t = t.replace(hour=(t.hour // cls.run_step) * cls.run_step)
        for k in range(6):
            c = t - dt.timedelta(hours=cls.run_step * k)
            if http(cls.url(c, 0, cls.members(c)[0], cls.kinds[0]) + ".idx"): return c
        raise RuntimeError(f"no recent {cls.id} run found")
    @classmethod
    def tasks(cls, run, f):
        th = _Throttle(cls.throttle, getattr(cls, "procs", None)); T = {}
        first = cls.members(run)[0]; u0 = cls.url(run, f, first, cls.kinds[0])
        rows0 = _idx(u0, th)
        if rows0 is None: return None
        for m in cls.members(run):
            spec = {}
            for kind in cls.kinds:
                u = cls.url(run, f, m, kind); rows = rows0 if u == u0 else _idx(u, th)
                if rows is None: continue
                for k, (kk, pats) in cls.want.items():
                    if kk != kind: continue
                    if k == "apcp" and f == 0: continue
                    r = _match(rows, [p.format(f0=f - 6, f=f) for p in pats])
                    if r: spec[k] = (u, r)
            if spec: T[m] = spec
        return T

class GEPS(_NcepEns):
    """Canadian GEPS: control + 20 members, 0.5 degree, to day 16 (00 and 12 UTC), from the NAEFS copy on NOMADS."""
    id, name, res = "geps", "CMC GEPS", "0.5°"
    hours = list(range(0, 385, 6)); kinds = ("a",)
    want = {"t2m": ("a", [":TMP:2 m above ground:"]), "msl": ("a", [":PRMSL:mean sea level:"]), "tcc": ("a", [":TCDC:entire atmosphere", ":TCDC:local level type 200"]),
            "pwat": ("a", [":PWAT:entire atmosphere", ":PWAT:local level type 200"]), "z500": ("a", [":HGT:500 mb:"]), "t850": ("a", [":TMP:850 mb:"]),
            "cape": ("a", [":CAPE:atmos col", ":CAPE:180-0 mb above ground"]), "tmax": ("a", [":TMAX:2 m above ground:"]), "tmin": ("a", [":TMIN:2 m above ground:"]),
            "apcp": ("a", [":APCP:surface:{f0}-{f} hour acc"]), "csnow": ("a", [":CSNOW:surface:{f0}-{f} hour", "parmcat=1 parm=195:surface:{f0}-{f} hour"]),
            "u10": ("a", [":UGRD:10 m above ground:"]), "v10": ("a", [":VGRD:10 m above ground:"])}
    fields = {k: 1 for k in ("t2m", "msl", "z500", "t850", "apcp", "snow")}      # the NAEFS files carry no cloud cover or PWAT
    @classmethod
    def members(cls, run): return ["c00"] + [f"p{i:02d}" for i in range(1, 21)]
    @classmethod
    def url(cls, run, f, m, kind): return f"{N_COM}/naefs/prod/cmce.{run:%Y%m%d}/{run:%H}/pgrb2ap5/cmc_ge{m}.t{run:%H}z.pgrb2a.0p50.f{f:03d}"
    @classmethod
    def derive(cls, raw, units, f):
        out = {k: raw.get(k) for k in ("t2m", "msl", "z500", "t850", "pwat", "tcc", "gust", "cape", "tmax", "tmin")}
        out["wind"] = _wind(raw)
        ap = raw.get("apcp")
        if f == 0 and raw.get("t2m") is not None: ap = np.zeros_like(raw["t2m"])
        out["apcp"] = ap
        if ap is not None:
            cs = raw.get("csnow")
            if cs is not None: out["snow"] = ap * np.clip(cs, 0, 1)
            elif raw.get("t850") is not None and raw.get("t2m") is not None: out["snow"] = _snow_from_temps(ap, raw["t2m"], raw["t850"])
        return out

class AIGEFS(_NcepEns):
    """NOAA AIGEFS (AI GEFS): 31 members, 0.25 degree, to day 16, from NOMADS."""
    id, name, res, ai_ens = "aigefs", "NOAA AIGEFS", "0.25°", True
    hours = list(range(0, 385, 6)); kinds = ("sfc", "pres"); run_step = 6
    want = {"t2m": ("sfc", [":TMP:2 m above ground:"]), "msl": ("sfc", [":PRMSL:mean sea level:", ":MSLET:mean sea level:"]),
            "apcp": ("sfc", [":APCP:surface:{f0}-{f} hour acc"]), "pwat": ("sfc", [":PWAT:entire atmosphere"]), "tcc": ("sfc", [":TCDC:entire atmosphere"]),
            "z500": ("pres", [":HGT:500 mb:"]), "t850": ("pres", [":TMP:850 mb:"]),
            "u10": ("sfc", [":UGRD:10 m above ground:"]), "v10": ("sfc", [":VGRD:10 m above ground:"])}
    fields = {k: 1 for k in ("t2m", "msl", "z500", "t850", "apcp", "snow")}
    @classmethod
    def members(cls, run): return [f"{i:03d}" for i in range(0, 31)]
    @classmethod
    def url(cls, run, f, m, kind): return f"{N_COM}/aigefs/prod/aigefs.{run:%Y%m%d}/{run:%H}/mem{m}/model/atmos/grib2/aigefs.t{run:%H}z.{kind}.f{f:03d}.grib2"
    @classmethod
    def derive(cls, raw, units, f):
        out = {k: raw.get(k) for k in ("t2m", "msl", "z500", "t850", "pwat", "tcc", "gust", "cape", "tmax", "tmin")}
        out["wind"] = _wind(raw)
        ap = raw.get("apcp")
        if f == 0 and raw.get("t2m") is not None: ap = np.zeros_like(raw["t2m"])
        out["apcp"] = ap
        if ap is not None and raw.get("t850") is not None and raw.get("t2m") is not None:
            out["snow"] = _snow_from_temps(ap, raw["t2m"], raw["t850"])
        return out

class GEFSMem(_NcepEns):
    """NOAA GEFS members (control + 30), 0.5 degree, from NOAA's open copy on Amazon (no NOMADS rate limit). Used only
    for the airport meteograms (Member View & Mean, plumes...) of the GEFS model: its maps stay the GEFS mean."""
    id, name, res = "gefs", "NOAA GEFS", "0.5°"
    throttle = None; threads = 16; run_step = 6; kinds = ("a",)
    want = dict(GEPS.want, gust=("a", [":GUST:surface:"]))
    @classmethod
    def members(cls, run): return ["c00"] + [f"p{i:02d}" for i in range(1, 31)]
    @classmethod
    def url(cls, run, f, m, kind): return f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{run:%Y%m%d}/{run:%H}/atmos/pgrb2ap5/ge{m}.t{run:%H}z.pgrb2a.0p50.f{f:03d}"
    @classmethod
    def derive(cls, raw, units, f):
        out = GEPS.derive(raw, units, f); out["gust"] = raw.get("gust")   # (the maps are 6-hourly to the end now, so each hour is its own 6 h bucket)
        return out

def _wind(raw):
    """10 m wind speed (m/s) from its two parts, for ensembles that give no gusts."""
    u, v = raw.get("u10"), raw.get("v10")
    return None if u is None or v is None else np.hypot(u, v)

def _snow_from_temps(apcp, t2m, t850):
    """No precipitation type in the file: call it snow when 850 mb is at or below 0 C and the surface at or below
    1.5 C, with a half share in a narrow band just above that (a simple, common rule of thumb)."""
    import terrain
    t2 = t2m - 273.15; t8 = terrain.warmest({"t850": t850}, terrain.height_like(t850.shape)) - 273.15    # (high ground: 850 mb is under it, so the surface decides)
    frac = np.where((t8 <= 0) & (t2 <= 1.5), 1.0, np.where((t8 <= 1) & (t2 <= 3), 0.5, 0.0))
    return apcp * frac

# ---- Environment Canada's regional ensemble: one file per field and hour that holds every member
class REPS(_Ens):
    """Canadian REPS (Regional Ensemble Prediction System): control + 20 members of the 10 km regional model over North
    America, to 72 hours, four runs a day. Each file holds all 21 members of one field on the model's rotated grid;
    every member is put on a regular 0.1 degree latitude/longitude grid (nearest point) like the RGEM maps."""
    id, name, res = "reps", "CMC REPS", "10 km"
    hours = list(range(0, 73, 6)); run_step = 6; short = True
    HOSTS = ("https://hpfx.collab.science.gc.ca", "https://dd.weather.gc.ca")     # the same files on two servers; the first is the quick one
    GRID = (18.0, 72.0, 190.0, 320.0, .1)
    want = {"t2m": "TMP_AGL-2m", "msl": "PRMSL_MSL", "z500": "HGT_ISBL-0500", "t850": "TMP_ISBL-0850", "tcc": "TCDC_SFC", "wind": "WIND_AGL-10m", "tp": "APCP_SFC", "sf": "ASNOW_SFC"}
    fields = {k: 1 for k in ("t2m", "msl", "z500", "t850", "tcc", "apcp", "snow", "ps1", "ps3", "ps6", "pq05", "pq1")}
    _ix = None
    @classmethod
    def url(cls, run, f, var, host=None):
        return f"{host or cls.HOSTS[0]}/{run:%Y%m%d}/WXO-DD/ensemble/reps/10km/grib2/{run:%H}/{f:03d}/{run:%Y%m%d}T{run:%H}Z_MSC_REPS_{var}_RLatLon0.09x0.09_PT{f:03d}H.grib2"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3)
        t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(6):
            c = t - dt.timedelta(hours=6 * k)
            for host in cls.HOSTS:
                try:
                    if requests.head(cls.url(c, 0, "TMP_AGL-2m", host), timeout=(10, 20)).status_code == 200: return c
                except Exception: pass
        raise RuntimeError("no recent REPS run found")
    @classmethod
    def fetch(cls, run, f, var):
        """One field's file (all members), from whichever server answers. None when it is not there."""
        import requests
        for host in cls.HOSTS:
            for attempt in (1, 2):
                try:
                    r = requests.get(cls.url(run, f, var, host), timeout=(10, 90))
                    if r.status_code == 200 and r.content[:4] == b"GRIB": return r.content
                    if r.status_code in (403, 404): break
                except Exception: time.sleep(2)
        return None
    @classmethod
    def members_of(cls, data):
        """{member: values on the regular grid} from one multi-member file."""
        import eccodes as ec
        out = {}; pos = 0
        while True:
            i = data.find(b"GRIB", pos)
            if i < 0: break
            n = int.from_bytes(data[i + 8:i + 16], "big")
            if n <= 0: break
            h = ec.codes_new_from_message(data[i:i + n]); pos = i + n
            try:
                m = int(ec.codes_get(h, "perturbationNumber")); v = ec.codes_get_values(h).astype("float32")
                if cls._ix is None or cls._ix[0] != v.size:
                    from scipy.spatial import cKDTree
                    la0, la1, lo0, lo1, d = cls.GRID
                    sl = np.asarray(ec.codes_get_array(h, "latitudes"), "float64"); so = np.asarray(ec.codes_get_array(h, "longitudes"), "float64") % 360
                    lat = np.arange(la0, la1 + d / 2, d); lon = np.arange(lo0, lo1 + d / 2, d)
                    xyz = lambda a, o: np.stack([np.cos(np.radians(a)) * np.cos(np.radians(o)), np.cos(np.radians(a)) * np.sin(np.radians(o)), np.sin(np.radians(a))], -1)
                    LO, LA = np.meshgrid(lon, lat)
                    dist, idx = cKDTree(xyz(sl, so)).query(xyz(LA.ravel(), LO.ravel()), k=1, workers=-1)
                    cls._ix = (v.size, idx.reshape(LA.shape), (dist > 2 * np.sin(np.radians(.12) / 2)).reshape(LA.shape), lat, lon)   # more than ~13 km from any model point: outside its area
                _, idx, far, lat, lon = cls._ix
                g = v[idx]; g[far] = np.nan
                out["c00" if m == 0 else f"p{m:02d}"] = g
            finally: ec.codes_release(h)
        return out
    @classmethod
    def load(cls, run, f, need):
        jobs = [(k, f, v) for k, v in cls.want.items()] + ([(k + "_prev", f - 6, cls.want[k]) for k in ("tp", "sf")] if f >= 12 else [])
        with ThreadPoolExecutor(5) as pool: got = dict(zip([j[0] for j in jobs], pool.map(lambda j: cls.fetch(run, j[1], j[2]), jobs)))
        if not got.get("t2m"): return None
        per = {}
        for k, data in got.items():
            if not data: continue
            try:
                for m, v in cls.members_of(data).items(): per.setdefault(m, {})[k] = v
            except Exception as e: print(f"  [reps f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
            got[k] = None
        if not per or cls._ix is None: return None
        class G: lat = cls._ix[3]; lon = cls._ix[4]
        def items():
            for m in sorted(per):
                raw = per.pop(m); yield m, cls.derive(raw, {}, f), G
        return _fold(cls, f, items(), run)
    @classmethod
    def mem_names(cls, run): return ["c00"] + [f"p{i:02d}" for i in range(1, 21)]
    @classmethod
    def derive(cls, raw, units, f):
        out = {k: raw.get(k) for k in ("t2m", "z500", "t850", "wind")}
        msl = raw.get("msl")
        if msl is not None: out["msl"] = msl * 100.0 if np.nanmean(msl) < 2000 else msl
        if raw.get("tcc") is not None: out["tcc"] = raw["tcc"] * (100.0 if np.nanmax(raw["tcc"]) <= 1.01 else 1.0)
        zero = None if raw.get("t2m") is None else np.where(np.isfinite(raw["t2m"]), 0.0, np.nan).astype("float32")
        for tot, six, key in (("tpt", "apcp", "tp"), ("sft", "snow", "sf")):       # the files hold each member's running total (mm of water) since the start
            cur = raw.get(key) if f else zero
            if cur is None: continue
            out[tot] = cur
            prev = zero if f <= 6 else raw.get(key + "_prev")
            if prev is not None: out[six] = np.clip(cur - prev, 0, None)
        return out

SOURCES = {"eps": EPS, "aifsens": AIFSEns, "geps": GEPS, "aigefs": AIGEFS, "reps": REPS}

# ----------------------------------------------------------------------------- meteogram output (per state, per variable)
def write_points(mid, run, outdir, pbh, airports):
    """pbh: {hour: {"_members": [...], var: array[n_members, n_airports]}} -> JSON per state and variable.
    Returns the manifest piece: {"tag", "hours", "n", "vars"}."""
    from pathlib import Path
    hrs = sorted(h for h in pbh if "t2m" in pbh[h] and "_members" in pbh[h])   # skip hours that only have the plain (non-member) points
    if not hrs: return None
    mem = None
    for h in hrs:
        ms = list(pbh[h]["_members"])
        if mem is None or len(ms) > len(mem): mem = ms
    nm, na = len(mem), len(airports)
    def series(k):
        a = np.full((nm, len(hrs), na), np.nan, "float32")
        for j, h in enumerate(hrs):
            d = pbh[h]
            if k not in d: continue
            pos = {m: i for i, m in enumerate(d["_members"])}
            for i, m in enumerate(mem):
                if m in pos: a[i, j] = d[k][pos[m]]
        return a
    S = {k: series(k) for k in PT_VARS}
    F_ = lambda v: (v - 273.15) * 9 / 5 + 32
    conv = {"t2m": (F_, 1, "°F"), "tmax": (F_, 1, "°F"), "tmin": (F_, 1, "°F"), "t850": (lambda v: v - 273.15, 10, "°C"),
            "z500": (lambda v: v / 10, 1, "dam"), "gust": (lambda v: v * 2.23694, 1, "mph"), "wind": (lambda v: v * 2.23694, 1, "mph"), "cape": (lambda v: v, 1, "J/kg"), "apcp": (lambda v: v / 25.4, 100, "in"), "snow": (lambda v: v / 25.4 * 10, 10, "in"),
            "tcc": (lambda v: v, 1, "%"), "pwat": (lambda v: v / 25.4, 100, "in")}
    vars_ = [k for k in PT_VARS if np.isfinite(S[k]).any()]
    tag = f"{run:%Y%m%d%H}"; root = Path(outdir) / mid / tag
    by_state = {}
    for i, a in enumerate(airports): by_state.setdefault(a["st"], []).append(i)
    for st, ix in by_state.items():
        d = root / st; d.mkdir(parents=True, exist_ok=True)
        mean = {}
        for k in vars_:
            fn, sc, unit = conv[k]
            v = fn(S[k][:, :, ix])                                     # member x hour x airport
            q = np.where(np.isfinite(v), np.rint(v * sc), np.nan)
            aps = {airports[j]["id"]: [[None if not np.isfinite(x) else int(x) for x in q[i, :, n]] for i in range(nm)] for n, j in enumerate(ix)}
            (d / f"{k}.json").write_text(json.dumps({"var": k, "unit": unit, "scale": sc, "hours": hrs, "members": mem, "ap": aps}, separators=(",", ":")))
            mv = np.nanmean(v, axis=0) if np.isfinite(v).any() else v[0]
            for n, j in enumerate(ix):
                mean.setdefault(airports[j]["id"], {})[k] = [None if not np.isfinite(x) else round(float(x), 2) for x in mv[:, n]]
        (d / "mean.json").write_text(json.dumps({"hours": hrs, "ap": mean}, separators=(",", ":")))
    from models import STATES
    index = [{"st": st, "name": STATES[st], "airports": [{"id": airports[j]["id"], "n": airports[j]["name"], "lat": round(airports[j]["lat"], 4), "lon": round(airports[j]["lon"], 4), "el": airports[j]["elev"], "tz": airports[j]["tz"]} for j in by_state[st]]}
             for st in sorted(by_state, key=lambda s: STATES[s])]
    (root / "index.json").write_text(json.dumps({"run": run.isoformat(), "hours": hrs, "members": mem, "vars": vars_, "states": index}, separators=(",", ":")))
    return {"tag": tag, "hours": len(hrs), "n": nm, "vars": vars_}
