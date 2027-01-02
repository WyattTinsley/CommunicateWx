"""Running totals (precipitation, snow, sleet, freezing rain) for the deterministic models.

Every forecast hour gets a small record (North America only) with what fell since the run started and the
6-hour bucket, the precipitation type and the Kuchera snow ratio. Totals for hour F are then the sum of the
records for every hour up to F, so they work the same whether one machine renders the hours in order or
GitHub shards render them in parallel. Records are kept on disk and on R2 (acc/{model}/{run}/{hour}.npz),
so the next build or another shard does not have to fetch the model data again.
"""
import io, os, numpy as np

LAT, LON = (8.0, 78.0), (180.0, 320.0)          # North America incl. Alaska/Hawaii, longitudes 0-360
EUROPE = os.environ.get("CWX_AREA") == "eu"     # the Europe maps (scripts/europe.py) keep their own records, in their own folder (CWX_PREFIX)
if EUROPE: LAT, LON = (27.0, 74.0), (-50.0, 78.0)
WORLD = os.environ.get("CWX_AREA") == "wd"      # the whole world (scripts/areas.py), every half degree: own records in its own folder too
NEED = ["apcp", "tpacc", "sfacc", "ipacc", "zracc", "snowb", "crain", "csnow", "cicep", "cfrzr", "t2m", "t850", "t925", "t700", "snod", "tmax", "tmin", "fice"]
KEYS = ("qpf_tot", "qpf24", "snow_tot", "snow24", "snow6", "snow_kuch", "sleet_tot", "frzr_tot", "ice_tot", "snod_chg", "tmax24", "tmin24")
WEEK = ("qpf7d", "snow7d")          # 7-day totals, only for the long-range model (GEFS Extended)
PUBLIC = os.environ.get("R2_PUBLIC_URL", "https://maps.communicatewx.com").rstrip("/")


def _key(mid, tag, f):
    """Storage key of one record. GEFS Extended records changed format (snow share), so they live one folder down."""
    return f"acc/{mid}/{tag}/" + ("w2/" if mid == "gefsx" else "r2/" if mid in ("ukmo", "gdps") else "") + f"{f:03d}.npz"   # (ukmo: the first test records had shower rain counted as snow; gdps: they had no 2 m temperature)


def _dir(mid, tag):
    from pathlib import Path
    d = Path(os.environ.get("CWX_ACC_DIR", "/tmp/cwx-acc")) / mid / tag
    d.mkdir(parents=True, exist_ok=True)
    return d


def west_east(da):
    """The field on longitudes -180..180, west to east, south to north (the models count 0..360, which cuts Europe in two)."""
    return da.assign_coords(longitude=(da.longitude + 180) % 360 - 180).sortby("longitude").sortby("latitude")


def _crop(da):
    if WORLD:
        d = west_east(da); k, j = (max(1, round(.5 / abs(float(x[1] - x[0])))) for x in (d.longitude.values, d.latitude.values)); return d[::j, ::k]
    if EUROPE: return west_east(da).sel(latitude=slice(*LAT), longitude=slice(*LON))
    return da.sortby("latitude").sel(latitude=slice(*LAT), longitude=slice(*LON))


def kuchera(tmax_k):
    """Kuchera snow-to-liquid ratio from the warmest temperature (K) in the lower column."""
    r = np.where(tmax_k > 271.16, 12 + 2 * (271.16 - tmax_k), 12 + (271.16 - tmax_k))
    return np.clip(r, 0, 30)


def ice(z, t, hours):
    """Ice buildup on flat things (mm) from freezing rain (mm of water in some hours) and the air temperature (K): NOAA's FRAM formula
    (Sanders and Barjenbruch 2016, doi 10.1175/WAF-D-15-0118.1), which the NWS uses. Heavy rain partly runs off, light rain in colder air
    sticks. The records have no wet-bulb temperature or wind: the air temperature stands in (in freezing rain they are close), the wind counts as light."""
    p = np.maximum(z / hours / 25.4, .01); w = np.clip(np.nan_to_num(t - 273.15), -7, .5)        # inches an hour; the formula is not for colder air
    ip = .1395 * p ** -.541; iw = -.0071 * w ** 3 - .1039 * w ** 2 - .3904 * w + .5545
    r = np.where(w > -.35, .70 * ip + .29 * iw + .01 * .76, .79 * ip + .20 * iw + .01 * .76)
    return (z * r).astype("float32")


def build(S, F, f):
    """One hour's record from the loaded fields F (dict of DataArrays)."""
    ref = next((F[k] for k in ("tpacc", "apcp", "t850", "t2m", "msl") if k in F), None)
    if ref is None: return None
    g = _crop(ref); shape = g.shape

    def get(k):
        if k not in F: return None
        v = np.asarray(_crop(F[k]).values, dtype="float32")
        return v if v.shape == shape else None

    scale = float(getattr(S, "tp_scale", 1.0))
    T = get("tpacc")
    if T is not None and S.id == "gdps" and f >= 12 and float(np.nanmax(T)) < 1.0: scale = 1000.0   # metres, not mm
    rec = {"lat": g.latitude.values.astype("float32"), "lon": g.longitude.values.astype("float32"), "f": np.int32(f), "hi": np.int8(1)}
    for k, src in (("T", "tpacc"), ("S", "sfacc"), ("I", "ipacc"), ("Z", "zracc")):
        v = get(src)
        if v is not None: rec[k] = np.clip(np.nan_to_num(v) * scale, 0, None).astype("float32")
    b = get("apcp")
    if b is not None: rec["b"] = np.clip(np.nan_to_num(b), 0, None).astype("float32")
    sb = get("snowb")                                    # melted snow in this 6 h bucket (mm), for models that give it directly (UKMO)
    if sb is not None: rec["sb"] = np.clip(np.nan_to_num(sb), 0, None).astype("float32")
    sn = get("asnow")                                    # the model's own 6 h snowfall (NBM, metres of snow): used instead of 10:1
    if sn is not None: rec["sn"] = (np.clip(np.nan_to_num(sn), 0, None) * 100.0).astype("float32")   # mm of water at 10:1
    ic = get("fice")                                     # the model's own ice buildup in these 6 hours (NBM, mm of ice)
    if ic is not None: rec["ic"] = np.clip(np.nan_to_num(ic), 0, None).astype("float32")
    masks = [get(k) for k in ("crain", "csnow", "cicep", "cfrzr")]
    if all(m is not None for m in masks):
        st = np.stack([np.nan_to_num(m) for m in masks]) * np.array([1.0, 1.02, 1.04, 1.06])[:, None, None]
        cat = np.where(st.max(0) > 0.05, st.argmax(0), 0)
        rec["c"] = cat.astype("uint8")
    elif masks[1] is not None:                     # only the snow share is there (ensemble mean: the fraction of members with snow)
        rec["sf"] = np.clip(np.nan_to_num(masks[1]), 0, 1).astype("float16")
    # snow depth (m) for the depth-change map; 6 h high/low (K) for the 24 h high/low maps (or the 2 m temperature)
    for k, src in (("d", "snod"), ("x", "tmax"), ("n", "tmin"), ("t", "t2m")):
        v = get(src)
        if v is not None: rec[k] = v.astype("float32")
    temps = {k: get(k) for k in ("t925", "t850", "t700")}
    temps = {k: t + 273.15 if float(np.nanmean(t)) < 150 else t for k, t in temps.items() if t is not None}     # Celsius -> Kelvin
    if temps:
        import terrain                                                      # levels under the ground don't count (they made mountain snow far too wet)
        z = terrain.height(rec["lat"], rec["lon"]); tmax = terrain.warmest(temps, z); t2 = get("t2m")
        if t2 is None: t2 = temps[max(temps, key=terrain.LEVEL.get)]
        tmax = np.where(z > terrain.LEVEL["t925"], np.maximum(tmax, t2), tmax)      # high ground: the air at the ground stands in for the levels under it
        rec["k"] = kuchera(np.nan_to_num(tmax, nan=273.15)).astype("float16")
    return rec


def save(mid, tag, f, rec, upload=True):
    buf = io.BytesIO(); np.savez_compressed(buf, **rec)
    data = buf.getvalue()
    (_dir(mid, tag) / f"{f:03d}.npz").write_bytes(data)
    if upload: _upload(_key(mid, tag, f), data)


_s3 = None
def _upload(key, data):
    global _s3
    kid = os.environ.get("R2_ACCESS_KEY_ID") or os.environ.get("AWS_ACCESS_KEY_ID")
    sec = os.environ.get("R2_SECRET_ACCESS_KEY") or os.environ.get("AWS_SECRET_ACCESS_KEY")
    ep = os.environ.get("R2_ENDPOINT")
    if not (kid and sec and ep): return
    try:
        if _s3 is None:
            import boto3
            _s3 = boto3.client("s3", endpoint_url=ep, aws_access_key_id=kid, aws_secret_access_key=sec, region_name="auto")
        _s3.put_object(Bucket=os.environ.get("R2_BUCKET", "wyattsweather"), Key=os.environ.get("CWX_PREFIX", "") + key, Body=data,
                       ContentType="application/octet-stream", CacheControl="public, max-age=31536000, immutable")
    except Exception as e:
        print(f"  acc upload {key}: {type(e).__name__}: {str(e)[:80]}", flush=True)


def load(mid, tag, f):
    p = _dir(mid, tag) / f"{f:03d}.npz"
    if not p.exists(): return None
    with np.load(p) as z: return {k: z[k] for k in z.files}


def _whole(mid, f, src):
    """Is this record complete? (hi: made since Dec 26 2026, when mountain snow stopped being counted as ice.) Until Dec 25 2026 an AI GFS hour whose download failed was kept without its precipitation or
    temperature: the totals missed those 6 hours, and the 5 to 10-day averages kept every later 00Z hour off the site.
    The Canadian did the same on Dec 31 2026: hour 174 had no rain, snow or temperature, so the snow totals missed 6 hours and days 8, 9 and 10 never went online and every build drew them again."""
    need = {"aigfs": {"b", "t", "hi"}, "gdps": {"T", "S", "I", "Z", "t"}}.get(mid)
    if not need or f == 0: return True
    try:
        with np.load(src) as z: return need <= set(z.files)
    except Exception: return False


def _fetch(mid, tag, f):
    import requests
    try:
        import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import r2read   # straight from storage (no robot check)
        b = r2read.get_bytes(os.environ.get('CWX_PREFIX', '') + _key(mid, tag, f))
        if b and b[:2] == b"PK" and _whole(mid, f, io.BytesIO(b)):
            (_dir(mid, tag) / f"{f:03d}.npz").write_bytes(b); return True
    except Exception: pass
    return False


def _compute(args):
    mid, run_iso, f = args
    import datetime as dt, models
    S = models.SOURCES[mid]; run = dt.datetime.fromisoformat(run_iso); tag = f"{run:%Y%m%d%H}"
    keys = set(S.fields) | set(getattr(S, "derived", ()))
    try:
        models._ens.MISSED.clear()
        F = S.load(run, f, [k for k in (getattr(S, "acc_need", None) or NEED) if k in keys])
        if not F: return f, "not published"
        if mid in ("gdps", "aigfs") and models._ens.MISSED: return f, "incomplete: " + ", ".join(models._ens.MISSED[:3])     # a record with a hole would spoil every later total
        rec = build(S, F, f)
        if rec is None: return f, "no fields"
        if mid == "icon" and f >= 6 and not {"b", "sb"} <= set(rec): return f, "no precipitation"   # try again later, or the totals would miss these 6 hours
        if mid == "gdps" and f and not {"T", "S", "I", "Z", "t"} <= set(rec): return f, "a field is missing"      # the same: a file that didn't open
        save(mid, tag, f, rec); return f, None
    except Exception as e:
        return f, f"{type(e).__name__}: {str(e)[:100]}"


def ensure(mid, run, hours, procs=4):
    """Make sure a record exists locally for every hour in `hours` (disk, then R2, then computed from the model data)."""
    from concurrent.futures import ThreadPoolExecutor
    tag = f"{run:%Y%m%d%H}"
    import shutil
    for old in _dir(mid, tag).parent.iterdir():                     # records of older runs are not needed any more
        if old.name != tag: shutil.rmtree(old, ignore_errors=True)
    miss = []
    for f in hours:
        p = _dir(mid, tag) / f"{f:03d}.npz"
        if p.exists() and not _whole(mid, f, p): p.unlink(missing_ok=True)
        if not p.exists(): miss.append(f)
    if miss:
        with ThreadPoolExecutor(8) as ex: got = list(ex.map(lambda f: _fetch(mid, tag, f), miss))
        miss = [f for f, ok in zip(miss, got) if not ok]
    bad = {}
    if miss:
        from multiprocessing import Pool, TimeoutError as Late
        # A worker that is killed (out of memory) never answers, and waiting for it had no time limit. That is the likely
        # reason the server's main loop hung for 15 hours on Dec 23. Now the hours that did not answer are tried again later.
        limit = int(os.environ.get("HOUR_TIMEOUT", "900")); left = set(miss)
        with Pool(max(1, min(procs, len(miss)))) as pool:
            it = pool.imap_unordered(_compute, [(mid, run.isoformat(), f) for f in miss])
            while left:
                try: f, err = it.next(timeout=limit)
                except Late: bad.update({f: "no answer" for f in left}); print(f"{mid} totals records: gave up on {sorted(left)[:6]}", flush=True); break
                left.discard(f)
                if err: bad[f] = err
    print(f"{mid} totals records: {len(hours) - len(bad)}/{len(hours)} ready" + (f", missing {sorted(bad)[:6]}" if bad else ""), flush=True)
    return bad


def totals(mid, run, hours, f):
    """Totals at hour f (mm of liquid; snow_kuch in mm of snow/10 so that x10 gives inches of snow like 10:1). Raises if a record is missing."""
    tag = f"{run:%Y%m%d%H}"
    hs = [h for h in hours if h <= f]
    recs = {}
    for h in hs:
        r = load(mid, tag, h)
        if r is None:
            if h == 0: continue
            raise RuntimeError(f"totals: no record for hour {h}")
        recs[h] = r
    ref = recs.get(f) or next(iter(recs.values()))
    shp = ref["lat"].shape + ref["lon"].shape
    z = lambda: np.zeros(shp, dtype="float32")
    out = {k: z() for k in KEYS + WEEK}
    prev = 0
    for h in hs:
        if h == 0: continue
        r, p = recs[h], recs.get(prev)
        gap = h - prev

        def interval(key):
            if key in r and (prev == 0 or (p is not None and key in p)):
                return np.clip(r[key].astype("float32") - (p[key].astype("float32") if prev else 0), 0, None)
            return None
        q = interval("T")
        if q is None: q = r["b"].astype("float32") * (gap / 6.0) if "b" in r else z()
        cat = r.get("c")
        typed = {}
        for key, ci in (("S", 1), ("I", 2), ("Z", 3)):
            v = interval(key)
            if v is None: v = q * (cat == ci) if cat is not None else (q * r["sf"].astype("float32") if key == "S" and "sf" in r else z())
            typed[key] = v
        if "sb" in r: typed["S"] = r["sb"].astype("float32") * (gap / 6.0)
        snow = typed["S"] if "sn" not in r else r["sn"].astype("float32") * (gap / 6.0)
        kr = r["k"].astype("float32") if "k" in r else 10.0
        out["qpf_tot"] += q; out["snow_tot"] += snow; out["snow_kuch"] += snow * kr / 10.0
        out["sleet_tot"] += typed["I"]; out["frzr_tot"] += typed["Z"]
        out["ice_tot"] += r["ic"] * (gap / 6.0) if "ic" in r else np.nan if mid == "nbm" else ice(typed["Z"], r["t"].astype("float32") if "t" in r else np.float32(273.15), gap)      # (nbm: a record from before it had ice)
        if h > f - 24: out["qpf24"] += q; out["snow24"] += snow
        if h > f - 168: out["qpf7d"] += q; out["snow7d"] += snow
        if h == f: out["snow6"] = snow * (6.0 / gap)
        prev = h
    if "T" in recs.get(f, {}): out["qpf_tot"] = recs[f]["T"].astype("float32")   # exact run total when the model gives it
    nan = lambda: np.full(shp, np.nan, dtype="float32")
    # new snow on the ground since the run started, in inches (only increases count)
    d0, d1 = recs.get(0, {}).get("d"), recs.get(f, {}).get("d")
    out["snod_chg"] = np.clip(d1 - d0, 0, None) * 39.37 if d0 is not None and d1 is not None and f > 0 else nan()
    # highest and lowest temperature in the 24 hours ending at f (6 h max/min where the model has them), in F
    win = [recs[h] for h in hs if h > f - 24 and h in recs and h > 0]
    hi = [r.get("x", r.get("t")) for r in win]; lo = [r.get("n", r.get("t")) for r in win]
    hi = [v for v in hi if v is not None]; lo = [v for v in lo if v is not None]
    k2f = lambda k: (k - 273.15) * 1.8 + 32
    out["tmax24"] = k2f(np.max(np.stack(hi), 0)) if hi and f >= 6 else nan()
    out["tmin24"] = k2f(np.min(np.stack(lo), 0)) if lo and f >= 6 else nan()
    return out, ref["lat"], ref["lon"]
