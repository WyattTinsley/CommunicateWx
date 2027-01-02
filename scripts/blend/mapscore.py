"""Grades every kind of map once a day: our 16-day and short-range models next to the GFS, Euro, Euro AI and HRRR, same runs, same times, same measured maps.

run.py and hires.py leave a small copy of their own fields for the 00Z and 12Z runs (save()). Once a day (mapscore.yml) this program reads the same hours of the
other models from NOAA's and ECMWF's public files, brings everything to one quarter-degree grid over the lower 48 and scores it against:
  temperature, wind, gusts, clouds, visibility, ceiling, 6-hour rain    NOAA's analysis of measurements (URMA)
  snowfall in 24 hours, runs ending 7 AM ET                                         NOAA's snowfall analysis (NOHRSC)
  rain, snow, sleet or freezing rain near freezing                                  what the airports reported
  dew point                                                                         what the airports reported, since Jan 2 2027, before the first public grades:
                                                                                    NOAA's analysis runs 2 F or more too high around midday in dry air
  pressure, 500 mb height and vorticity, 850 mb temperature, winds aloft, moisture  halfway between the GFS and Euro analyses of that hour
  CAPE, shear, helicity                                                             the HRRR's analysis of that hour, which helps the HRRR a little
Files (map storage, aimodel/maps/): cases.json (every grade, 120 days) and scores.json (what the page shows: the last 30 days)."""
import csv, hashlib, hmac, io, json, os, sys, time, numpy as np
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import extra, feeds, more
from feeds import LAT, LON, IN, DET, get, crop, ec_list, ec_url, gfs_url
LEADS = {"cwxai": (24, 48, 72, 120, 168, 240), "cwxhr": (24, 48, 72)}; LAST = {"gfs": 384, "ifs": 360, "aifs": 360, "hrrr": 48}; DAYS = 11
# field: name on the page, unit, decimals, how it's stored (times this). OVER: places with that much, overlap 0 to 1.
FIELDS = {"t2": ("2 m temperature", "°F", 1, 100), "d2": ("Dew point", "°F", 1, 100), "dp": ("Dew point", "°F", 1, 100), "ws": ("Wind speed", "mph", 1, 100), "gu": ("Wind gusts", "mph", 1, 100), "tcc": ("Cloud cover", "%", 1, 100),
          "msl": ("Pressure (MSLP)", "mb", 2, 20), "z500": ("500 mb height", "m", 1, 5), "vort": ("500 mb vorticity", "10⁻⁵/s", 2, 200), "t850": ("850 mb temperature", "°C", 2, 100), "w250": ("250 mb jet", "kt", 1, 50), "w850": ("850 mb wind", "kt", 1, 100), "pwat": ("Moisture (PWAT)", "in", 3, 5000),
          "sb": ("Surface CAPE", "J/kg", 0, 4), "sh6": ("0-6 km shear", "kt", 1, 100), "srh1": ("0-1 km helicity", "m²/s²", 1, 10), "srh3": ("0-3 km helicity", "m²/s²", 1, 10),
          "pr": ("6 hr precipitation", "in", 3, 2000), "sn": ("24 hr snowfall", "in", 2, 400), "vis": ("Visibility", "mi", 1, 1000), "ceil": ("Cloud ceiling", "ft", 0, 1), "type": ("Precipitation type", "share right", 2, 1)}
OVER = {"pr": (.05, .5, 1), "sn": (1, 3, 6), "gu": (30,), "sb": (500, 1500), "sh6": (40,), "vis": (-3,), "ceil": (-1000,), "vort": (20,)}      # minus: at or under
AT = {"dp": "d2"}; KEPT = {"d2"}                                      # graded at the airports, from this field; only kept, not graded
NO_MISS = {"vis", "ceil", "type"}                                      # the average miss says little here
WT = (np.cos(np.deg2rad(LAT))[:, None] * np.ones(len(LON)))[IN]
F_ = lambda k: (k - 273.15) * 1.8 + 32
def vorticity(u, v):
    """Absolute vorticity, 10^-5 per second, from the wind in m/s on our grid."""
    a = np.deg2rad(LAT)[:, None]; R = 6371000.; d = np.deg2rad(.25); vx = np.gradient(v, d, axis=1) / (R * np.cos(a)); uy = -np.gradient(u * np.cos(a), d, axis=0) / (R * np.cos(a)); return ((vx - uy) + 1.4584e-4 * np.sin(a)) * 1e5
def common(F):
    """The site's names and units (Kelvin, m/s, mb or Pa, mm) to the ones graded here, cut to the graded area. What a model doesn't have is left out."""
    o = {}; h = lambda a, b, c: a in F and b in F and o.__setitem__(c, np.hypot(F[a], F[b]))
    for a, b, f in (("t2m", "t2", F_), ("d2m", "d2", F_), ("gust", "gu", lambda x: x * 2.23694), ("msl", "msl", lambda x: x / 100 if np.nanmean(x) > 2000 else x), ("z500", "z500", lambda x: x), ("t850", "t850", lambda x: x - 273.15), ("pwat", "pwat", lambda x: x / 25.4), ("tcc", "tcc", lambda x: x), ("cape", "sb", lambda x: x),
                    ("hlcy1", "srh1", lambda x: x), ("hlcy3", "srh3", lambda x: x), ("pr", "pr", lambda x: x / 25.4), ("sn", "sn", lambda x: x), ("vis", "vis", lambda x: np.minimum(x, 10)), ("ceil", "ceil", lambda x: np.minimum(x, 30000)), ("type", "type", lambda x: x), ("w250", "w250", lambda x: x)):
        if F.get(a) is not None: o[b] = f(np.asarray(F[a], "f4"))
    h("u10", "v10", "ws"); h("u250", "v250", "w250"); h("u850", "v850", "w850"); h("ushr6", "vshr6", "sh6")
    for k, c in (("ws", 2.23694), ("w250", 1.94384), ("w850", 1.94384), ("sh6", 1.94384)):
        if k in o: o[k] = o[k] * c
    if "u500" in F and "v500" in F: o["vort"] = vorticity(np.asarray(F["u500"], "f8"), np.asarray(F["v500"], "f8"))
    return {k: v[IN] for k, v in o.items()}

# ---- our own runs
def name(mid, run):
    """The file's name. Nobody can guess it from outside: these are the numbers of our maps."""
    return f"maps/{mid}-{run:%Y%m%d%H}-" + hmac.new(os.environ.get("AWS_SECRET_ACCESS_KEY", "-").encode(), f"{mid}/{run:%Y%m%d%H}".encode(), hashlib.sha256).hexdigest()[:32] + ".npz"
def save(st, mid, run, field):
    """field(h) -> one hour of our run in the site's names, or None. Never raises."""
    if run.hour % 12: return
    try:
        o = {}; t = time.time()
        for h in LEADS[mid]:
            F = field(h)
            for k, v in (common(F) if F else {}).items(): o[f"{h}_{k}"] = np.where(np.isfinite(v), np.clip(np.nan_to_num(v) * FIELDS[k][3], -32000, 32000).round(), -32768).astype("i2")
        b = io.BytesIO(); np.savez_compressed(b, **o); st.c.put_object(Bucket=st.b, Key=root(st) + name(mid, run), Body=b.getvalue(), ContentType="application/octet-stream", CacheControl="no-store"); print("kept for the map grades:", len(o), "fields", len(b.getvalue()) // 1024, "KB", round(time.time() - t), "s", flush=True)
    except Exception as e: print("not kept for the map grades:", type(e).__name__, str(e)[:120], flush=True)
def kept(have):
    """{(model, run tag): file} of what's stored. Found by the front of the name, so a changed key doesn't lose them."""
    return {tuple(k[5:].split("-")[:2]): k for k in have if k.count("-") == 2 and k.endswith(".npz")}
root = lambda st: st.p.replace("aimodel-hr/", "aimodel/")
def kinds(F, wet):
    """0 rain, 1 snow, 2 freezing rain, 3 sleet, -1 nothing, from a model's yes/no fields. The rarer kind wins, like on our maps."""
    o = np.where(wet, 0, -1).astype("f4")
    for n, k in ((1, "csnow"), (3, "cicep"), (2, "cfrzr")):
        if F.get(k) is not None: o = np.where((np.nan_to_num(np.asarray(F[k], "f4")) >= .5) & wet, n, o)
    return o
def ours16(maps, R, run):
    def f(h):
        if h not in R: return None
        F = {k: v.values for k, v in maps.Run.load(run, h, set(maps.Run.fields)).items()}
        F.update(pr=R[h]["pr"], type=kinds(F, R[h]["pr"] > .05)); F.update({"sn": F["snow24_ai"] / 2.54} if "snow24_ai" in F else {}); return F
    return f
def oursHR(T, lat, lon):
    la, lo = np.meshgrid(lat, lon, indexing="ij")
    def f(h):
        if h not in T: return None
        q = {k: np.asarray(v, "f4") for k, v in T[h].items() if k in ("t2m", "d2m", "u10", "v10", "gust", "msl", "cape", "ushr6", "vshr6", "hlcy1", "hlcy3", "vis", "ceil", "snow24_ai")}; q["pr"] = sum(np.asarray(T[x]["g_p"], "f4") for x in range(h - 5, h + 1))
        for u, v in (("u10", "v10"), ("ushr6", "vshr6")):              # a square's average speed, not the speed of its average wind
            if u in q and v in q: q[u] = np.hypot(q[u], q[v]); q[v] = q[u] * 0
        F = {k: extra.mean(la, lo, v) for k, v in q.items()}; c = {k: extra.mean(la, lo, np.asarray(T[h][k], "f4")) for k in ("csnow", "cicep", "cfrzr", "crain") if k in T[h]}
        F["type"] = kinds({k: v / np.maximum(sum(np.nan_to_num(x) for x in c.values()), 1e-6) for k, v in c.items()}, sum(np.nan_to_num(x) for x in c.values()) > .3)
        if "snow24_ai" in F: F["sn"] = F.pop("snow24_ai") / 2.54
        return F
    return f

# ---- the other models
def ec(d, h, m):
    """Euro or Euro AI. Its precipitation and snowfall are totals since the start; snow 10 to 1."""
    if h > LAST[m]: return {}
    o = more.ecmwf(d, h, DET[m], "fc")
    for k, _, u, r, s in ec_list(d, h, DET[m], "fc"):
        n = {"t2": "t2m", "z5": "z500", "t85": "t850"}.get(k, k)
        if n in ("t2m", "msl", "z500", "t850", "tp"): o[n] = crop(get(u, r)) * s
    if "tcc" in o and o["tcc"].max() <= 1.5: o["tcc"] = o["tcc"] * 100
    def total(k, x):
        if x <= 0: return 0
        for l in (get(ec_url(d, x, DET[m], "fc") + ".index") or b"").decode().strip().split("\n"):
            q = json.loads(l) if l else {}
            if q.get("param") == k and q["levtype"] == "sfc": return crop(get(ec_url(d, x, DET[m], "fc") + ".grib2", (q["_offset"], q["_offset"] + q["_length"] - 1))) * (1000 if m == "ifs" else 1)
    a, b = o.pop("tp", None), total("tp", h - 6)
    if a is not None and b is not None: o["pr"] = np.maximum(a - b, 0)
    if h:
        s = [total("sf", x) for x in (h, h - 24)]
        if all(x is not None for x in s): o["sn"] = np.maximum(s[0] - s[1], 0) / 2.54
        p = total("ptype", h) if m == "ifs" else None
        if p is not None and "pr" in o: p = np.round(p / 1000); o["type"] = np.where(p == 0, -1, np.select([np.isin(p, (3, 12)), np.isin(p, (8,)), np.isin(p, (5, 6))], [2, 3, 1], 0)).astype("f4")
    for k in ("cape", "gust"): o.pop(k, None)                         # most unstable CAPE and the past hours' highest gust: not the same thing
    return o
def noaa(u, want, cut):
    """{name: field} from one NOAA file. want: {name: (variable, level, time label or None)}."""
    L = extra.index(u)
    def one(k):
        b = extra.piece(u, L, *want[k]); return k, None if b is None else cut(b)
    with ThreadPoolExecutor(6) as X: return {k: v for k, v in X.map(one, want) if v is not None}
G2 = "2 m above ground"; G10 = "10 m above ground"; ATM = "entire atmosphere (considered as a single layer)"
GF = {"t2m": ("TMP", G2), "d2m": ("DPT", G2), "u10": ("UGRD", G10), "v10": ("VGRD", G10), "gust": ("GUST", "surface"), "msl": ("PRMSL", "mean sea level"), "z500": ("HGT", "500 mb"), "t850": ("TMP", "850 mb"), "pwat": ("PWAT", ATM), "cape": ("CAPE", "surface"), "hlcy3": ("HLCY", "3000-0 m above ground"), "vis": ("VIS", "surface"), "ceil": ("HGT", "cloud ceiling"), **{f"{c}{l}": (n, f"{l} mb") for c, n in (("u", "UGRD"), ("v", "VGRD")) for l in (250, 500, 850)}}
def gfs(d, h):
    if h > LAST["gfs"]: return {}
    acc = lambda x: ("APCP", "surface", f"{x - 6}-{x} hour acc fcst"); o = noaa(gfs_url(d, h), {**{k: v + ("anl" if h == 0 else f"{h} hour fcst",) for k, v in GF.items()}, **({"pr": acc(h), "tcc": ("TCDC", "entire atmosphere", f"{h} hour fcst"), **{k: (k.upper(), "surface", f"{h} hour fcst") for k in ("csnow", "cicep", "cfrzr")}} if h else {})}, crop)
    if "vis" in o: o["vis"] = o["vis"] / 1609.34
    if "ceil" in o: o["ceil"] = ground(o["ceil"])
    if not h: return o
    if "u500" in o and "u10" in o: o["ushr6"] = o["u500"] - o["u10"]; o["vshr6"] = o["v500"] - o["v10"]
    if "pr" in o: o["type"] = kinds(o, o["pr"] > .05)
    s = [noaa(gfs_url(d, x), {"p": acc(x), "s": ("CSNOW", "surface", f"{x - 6}-{x} hour ave fcst")}, crop) for x in range(h - 18, h + 1, 6)]
    if all(len(x) == 2 for x in s): o["sn"] = sum(x["p"] * x["s"] for x in s) / 2.54
    return o
_g = {}
def ground(z):
    """Ceiling in feet above the ground from meters above the sea; 30,000 for none."""
    if not _g:
        from model import ORO
        _g[0] = ORO
    return np.where(np.isfinite(z) & (z < 15000), np.maximum(z - _g[0], 30) * 3.28084, 30000.)
HR = {**{k: v for k, v in GF.items() if k not in ("msl", "u250", "v250")}, "msl": ("MSLMA", "mean sea level"), "u250": ("UGRD", "250 mb"), "v250": ("VGRD", "250 mb"), "tcc": ("TCDC", "entire atmosphere"), "hlcy1": ("HLCY", "1000-0 m above ground"), "ushr6": ("VUCSH", "0-6000 m above ground"), "vshr6": ("VVCSH", "0-6000 m above ground")}
def hrrr(d, h):
    if h > LAST["hrrr"]: return {}
    raw = {}; o = noaa(extra.url("hrrr", d, h), {**HR, **({k: (k.upper(), "surface") for k in ("csnow", "cicep", "cfrzr", "crain")} if h else {})}, lambda b: b); one = lambda b: extra.fine(b)
    for k in list(o):
        if k == "ceil": o[k] = np.where(np.isfinite(c := one(o[k])), ground(c), 30000.)
        else: o[k] = one(o[k])
    a = np.sin(np.deg2rad(38.5)) * np.deg2rad(LON + 97.5)              # its winds follow its own grid
    if "u500" in o and "v500" in o: u, v = o["u500"], o["v500"]; o["u500"], o["v500"] = u * np.cos(a) + v * np.sin(a), v * np.cos(a) - u * np.sin(a)
    if "vis" in o: o["vis"] = o["vis"] / 1609.34
    if not h: return o
    tot = lambda n, x: 0 if x == 0 else (lambda b: None if b is None else extra.fine(b))(extra.piece(u_ := extra.url("hrrr", d, x), extra.index(u_), n, "surface", f"0-{x // 24} day acc fcst" if x % 24 == 0 else f"0-{x} hour acc fcst"))
    p, q, s, r = tot("APCP", h), tot("APCP", h - 6), tot("ASNOW", h), tot("ASNOW", h - 24)
    if p is not None and q is not None: o["pr"] = np.maximum(p - q, 0)
    if s is not None and r is not None: o["sn"] = np.maximum(s - r, 0) * 39.37
    c = {k: o.pop(k) for k in ("csnow", "cicep", "cfrzr", "crain") if k in o}; w = sum(np.nan_to_num(x) for x in c.values()); o["type"] = kinds({k: v / np.maximum(w, 1e-6) for k, v in c.items()}, w > .3); return o
MODELS = {"gfs": gfs, "ifs": lambda d, h: ec(d, h, "ifs"), "aifs": lambda d, h: ec(d, h, "aifs"), "hrrr": hrrr}; NAMES = {"cwxai": "Ours, 16-day", "cwxhr": "Ours, short range", "gfs": "GFS", "ifs": "Euro", "aifs": "Euro AI", "hrrr": "HRRR"}

# ---- what happened
def snowfall(v):
    import tempfile, requests, xarray as xr
    r = requests.get(f"https://www.nohrsc.noaa.gov/snowfall/data/{v:%Y%m}/sfav2_CONUS_24h_{v:%Y%m%d%H}.nc", timeout=60)
    if r.status_code != 200: return None
    with tempfile.NamedTemporaryFile(suffix=".nc") as f:
        f.write(r.content); f.flush()
        with xr.open_dataset(f.name) as D: a = next(x for x in (D[n].squeeze(drop=True) for n in D.data_vars) if x.ndim == 2 and x.dims[0] in ("lat", "latitude")).load()
    x = np.asarray(a.values, "f8"); u = str(a.attrs.get("units", "")).lower(); x = np.where(np.isfinite(x) & (x >= 0), x, np.nan) * (1 if u.startswith("in") else 1 / 25.4 if u.startswith("mm") else 39.37)
    if np.nanmax(x, initial=0) > 150: raise ValueError("snowfall in unknown units")
    return extra.mean(*np.meshgrid(a[a.dims[0]].values, a[a.dims[1]].values, indexing="ij"), x)
def airports(v, text=None):
    """([(row, column, kind)], dew points): what fell at airports between 27 and 39 F within half an hour of this time, one report each; and the average dew point (F) of the
    airports in each square, each airport's report closest to the hour, nothing where there is none."""
    import requests
    if text is None: r = requests.get("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py", params={"data": ["tmpf", "dwpf", "wxcodes"], "sts": (v - timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%MZ"), "ets": (v + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%MZ"), "tz": "Etc/UTC", "format": "onlycomma", "missing": "empty", "latlon": "yes", "report_type": [3, 4]}, headers={"User-Agent": "model-scorecard"}, timeout=120); r.raise_for_status(); text = r.text
    S = {}; E = {}
    for q in csv.DictReader(io.StringIO(text)):
        w = " ".join(x for x in (q["wxcodes"] or "").split() if not x.startswith(("VC", "BL", "DR")))
        k = 3 if "PL" in w else 2 if "FZRA" in w or "FZDZ" in w else (-1 if "RA" in w or "DZ" in w else 1) if "SN" in w or "SG" in w else 0 if "RA" in w or "DZ" in w else -1
        try: t, a, o = float(q["tmpf"]), float(q["lat"]), float(q["lon"])
        except (TypeError, ValueError): continue
        i, j = round((LAT[IN[0]][0] - a) * 4), round((o - LON[IN[1]][0]) * 4)
        if not (0 <= i < WT.shape[0] and 0 <= j < WT.shape[1] and 24 < a < 49.5): continue
        if k >= 0 and 27 <= t <= 39 and (k or t > 31): S[i, j] = k
        try: d = float(q["dwpf"]); off = abs((datetime.strptime(q["valid"], "%Y-%m-%d %H:%M") - v).total_seconds())
        except (KeyError, TypeError, ValueError): continue
        if -60 < d <= t + 1 and t - d < 90 and off < E.get(q["station"], (1e9,))[0]: E[q["station"]] = off, i, j, d
    n, D = np.zeros(WT.shape), np.zeros(WT.shape)
    for _, i, j, d in E.values(): n[i, j] += 1; D[i, j] += d
    return [(i, j, k) for (i, j), k in S.items()], np.where(n, D / np.maximum(n, 1), np.nan)
def truth(v):
    """({field: map}, [airport reports]). None while the measurements aren't in."""
    import score
    u = f"{score.URMA}/urma2p5.{v:%Y%m%d}/urma2p5.t{v:%H}z.2dvaranl_ndfd.grb2_wexp"; p = get(f"{score.URMA}/urma2p5.{v:%Y%m%d}/urma2p5.{v:%Y%m%d%H}.pcp_06h.wexp.grb2"); f = lambda n: lambda b: score.field(b, n)
    if not p: return None
    q = noaa(u, {"t2m": ("TMP", G2), "d2m": ("DPT", G2), "ws": ("WIND", G10), "gust": ("GUST", G10), "vis": ("VIS", "surface"), "ceil": ("CEIL", "cloud ceiling"), "tcc": ("TCDC", ATM)}, f("t"))
    if "t2m" not in q: return None
    ws = q.pop("ws", None); q["pr"] = score.field(p, "p"); q["vis"] = q["vis"] / 1609.34 if "vis" in q else None; q["ceil"] = np.minimum(q["ceil"] * 3.28084, 30000) if "ceil" in q else None; T = common(q); inside = np.isfinite(T["t2"])
    if ws is not None: T["ws"] = ws[IN] * 2.23694
    if "ceil" in T: T["ceil"] = np.where(np.isfinite(T["ceil"]), T["ceil"], 30000.) * np.where(inside, 1, np.nan)
    A, B = common(gfs(v, 0)), common(ec(v, 0, "ifs")); C = common(hrrr(v, 0))
    for k in ("msl", "z500", "vort", "t850", "w250", "w850", "pwat"):
        if k in A and k in B: T[k] = np.where(inside, (A[k] + B[k]) / 2, np.nan)
    for k in ("sb", "sh6", "srh1", "srh3"):
        if k in C: T[k] = C[k]
    if v.hour == 12:
        try: s = snowfall(v)
        except Exception as e: s = None; print("  no snowfall analysis:", type(e).__name__, str(e)[:100], flush=True)
        if s is not None: T["sn"] = s[IN]
    try: P, T["dp"] = airports(v)
    except Exception as e: P = []; print("  no airport reports:", type(e).__name__, str(e)[:100], flush=True)
    return T, P

# ---- grades
def grade(M, T, P):
    """{field: {model: [sum of misses, weight, both, either, both, either...]}}, all models on the same squares. M: {model: common fields}."""
    G = {}
    for k in FIELDS:
        have = {m: F[AT.get(k, k)] for m, F in M.items() if AT.get(k, k) in F}
        if k == "type":
            if P and have: G[k] = {m: [sum(int(np.nan_to_num(a[i, j], nan=-1)) == q for i, j, q in P), len(P)] + [x for n in (1, 2, 3) for x in (sum(q == n and int(np.nan_to_num(a[i, j], nan=-1)) == n for i, j, q in P), sum(q == n or int(np.nan_to_num(a[i, j], nan=-1)) == n for i, j, q in P))] for m, a in have.items()}
            continue
        if k not in T or k in KEPT or not have: continue
        ok = np.isfinite(T[k]) & np.all([np.isfinite(a) for a in have.values()], 0); t = np.nan_to_num(T[k])
        if k == "sn": near = np.max([t] + [np.nan_to_num(a) for a in have.values()], 0) >= 1; w = WT * ok * near      # only where 1 inch or more fell or was forecast
        elif k == "pr": w = WT * ok * (np.max([t] + [np.nan_to_num(a) for a in have.values()], 0) >= .05)
        else: w = (ok if k in AT else WT * ok)
        G[k] = {}
        for m, a in have.items():
            a = np.nan_to_num(a); r = [float((abs(a - t) * w).sum()), float(w.sum())]
            for x in OVER.get(k, ()): f, o = ((a >= x) & ok, (t >= x) & ok) if x > 0 else ((a <= -x) & ok, (t <= -x) & ok); r += [int((f & o).sum()), int((f | o).sum())]
            G[k][m] = [round(x, 3) for x in r]
    return G
def summary(C, now, days=30):
    """The page's table: every field and forecast length, all models on the same cases."""
    rows = []; cut = f"{now - timedelta(days=days):%Y%m%d%H}"
    for mid, leads in LEADS.items():
        for h in leads:
            Q = [g for key, g in C.items() if key.split("|")[0] == mid and int(key.split("|")[2]) == h and key.split("|")[3] >= cut]
            for k, (label, unit, dec, *_) in FIELDS.items():
                G = [g[k] for g in Q if k in g and mid in g[k]] if k not in KEPT else []
                if not G: continue
                ms = [m for m in (mid, "gfs", "ifs", "aifs", "hrrr") if sum(m in g for g in G) >= .8 * len(G)]; G = [g for g in G if all(m in g for m in ms)]
                if not G: continue
                S = {m: np.sum([g[m] for g in G], 0) for m in ms}; put = lambda what, u, better, f, d, n: rows.append({"m": mid, "h": h, "f": k, "name": label, "what": what, "unit": u, "better": better, "n": len(G), "cases": int(n), "v": {m: round(float(f(s)), d) for m, s in S.items()}})
                if k == "type":
                    put("near freezing", "share right", "high", lambda s: s[0] / max(s[1], 1), 2, S[mid][1])
                    for i, x in enumerate(("snow", "freezing rain", "sleet")):
                        if max(s[3 + 2 * i] for s in S.values()) >= 20: put(x, "overlap", "high", lambda s, i=i: s[2 + 2 * i] / max(s[3 + 2 * i], 1), 2, max(s[3 + 2 * i] for s in S.values()))
                    continue
                if k not in NO_MISS and S[mid][1] > 0: put("average miss", unit, "low", lambda s: s[0] / s[1], dec + (dec < 2), S[mid][1])
                for i, x in enumerate(OVER.get(k, ())):
                    n = max(s[3 + 2 * i] for s in S.values())
                    if n >= 50: put(f"{x:g} {unit} or more" if x > 0 else f"{-x:g} {unit} or less", "overlap", "high", lambda s, i=i: s[2 + 2 * i] / max(s[3 + 2 * i], 1), 2, n)
    return {"updated": now.strftime("%Y-%m-%dT%H:%MZ"), "days": days, "since": min((k.split("|")[3] for k in C), default=None), "names": NAMES, "rows": rows}

def main(prefix="", most=100):
    from run import Store
    st = Store(prefix); C = json.loads(st.get("maps/cases.json") or b"{}"); now = datetime.utcnow(); t0 = time.time(); have = set(st.keys("maps/")); K = kept(have); print(len(have), "files,", sorted(K), flush=True); T0 = now.replace(minute=0, second=0, microsecond=0); T0 -= timedelta(hours=T0.hour % 12); done = 0
    for o in st.c.list_objects_v2(Bucket=st.b, Prefix=st.p + "maps/").get("Contents", []): print(o["Key"][-44:-26], o["Size"], o["LastModified"], [(m, str(T0 - timedelta(hours=12 * b))) for m in LEADS for b in range(-2, 9) if name(m, T0 - timedelta(hours=12 * b)).split("-")[-1] == o["Key"].split("/")[-1]], flush=True)
    want = {}
    for mid, leads in LEADS.items():
        for b in range(2, 2 * DAYS + 4):
            run = T0 - timedelta(hours=12 * b)
            old = "maps/" + name(mid, run).split("-")[-1]      # files from before Jan 2 2027
            if old in have: K.setdefault((mid, f"{run:%Y%m%d%H}"), old)
            for h in leads:
                v = run + timedelta(hours=h)
                if now - v < timedelta(hours=16) or now - v > timedelta(days=4) or f"{mid}|{run:%Y%m%d%H}|{h}|{v:%Y%m%d%H}" in C or (mid, f"{run:%Y%m%d%H}") not in K: continue
                want.setdefault(v, []).append((mid, run, h))
    print(len(want), "times to grade", sum(map(len, want.values())), "forecasts", flush=True); packs = {}
    for v in sorted(want):
        if time.time() - t0 > most * 60: print("out of time, the rest next time"); break
        t = truth(v)
        if t is None: print(v, "not measured yet"); continue
        other = {}
        for run, h in sorted({(r, h) for _, r, h in want[v]}, reverse=True):
            other[run, h] = {}
            for m, f in MODELS.items():
                try: x = common(f(run, h)); x and other[run, h].__setitem__(m, x)
                except Exception as e: print("  ", m, run, h, type(e).__name__, str(e)[:100], flush=True)
        for mid, run, h in want[v]:
            if (mid, run) not in packs: packs[mid, run] = np.load(io.BytesIO(st.get(K[mid, f"{run:%Y%m%d%H}"])))
            z = packs[mid, run]; own = {k[len(f"{h}_"):]: np.where(z[k] == -32768, np.nan, z[k] / FIELDS[k[len(f"{h}_"):]][3]) for k in z.files if k.startswith(f"{h}_")}
            if own: C[f"{mid}|{run:%Y%m%d%H}|{h}|{v:%Y%m%d%H}"] = grade({mid: own, **other[run, h]}, *t); done += 1
        print(v, "graded", len(want[v]), round(time.time() - t0), "s", flush=True)
    C = {k: v for k, v in sorted(C.items(), key=lambda x: x[0].split("|")[3]) if k.split("|")[3] >= f"{now - timedelta(days=120):%Y%m%d%H}"}
    if done: st.put("maps/cases.json", json.dumps(C, separators=(",", ":"))); st.put("maps/scores.json", json.dumps(summary(C, now), separators=(",", ":")), cache="public, max-age=600")
    st.drop(sorted(f for (m, t), f in K.items() if t < f"{T0 - timedelta(days=DAYS + 4):%Y%m%d%H}")); print("done", done, "graded", flush=True)
if __name__ == "__main__": main(*(sys.argv[1:2]))
