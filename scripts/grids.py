"""Numbers for the Interactive map (site/imap.js). The visitor's browser draws that map itself, so it gets the model's own
numbers instead of a picture: a few small files per forecast hour, North America only (or Europe only, when scripts/europe.py draws).

Every model, and every map in its product list, except the change maps (the browser works those out itself). Fields that several maps share have a
name of their own below; every other map stores its own values as "x_" + map id. Hurricane model: one set per storm, named
"x_gust@tc14l". Maps of wind speed are worked out in the browser from the two wind components.

They travel inside the hour packs, under the made-up region "grid" ("grid/a_t2m", ...). Whoever draws
CONUS for an hour (server, fast lane or site build) also writes these, and upload, run menu and clean-up work as for any map.
The rest of the northern hemisphere, Alaska and Hawaii included, goes under "gridnh" at half a degree, from whoever draws that hour's
hemisphere (far_ids says which maps). The browser reads it once someone moves past the North America numbers.
What is still missing of the world then comes from scripts/areas.py (CWX_AREA=wd), after the US maps, in files of its own: the southern half
of the maps above, in the same half-degree rows, and the whole globe for maps the hemisphere doesn't have (totals, and models without one).
The first letter keeps fields that are read together next to each other in the pack: one request gets both.

File: b"CWG1", uint16 width, uint16 height, float32 x6 (west, north, step east, step south, offset, scale), uint8 has type,
3 spare bytes, then zlib data: every value as uint16 (value = offset + n * scale, 65535 = missing), each row stored as the
difference from the value to its left, all high bytes first, then all low bytes, then (if any) one byte per point for the
precipitation type (1 rain, 2 snow, 3 sleet, 4 freezing rain)."""
import os, struct, zlib
import numpy as np

WEST, EAST, SOUTH, NORTH = {"eu": (-32, 56, 29, 73), "ak": (-180, -125, 15, 73), "nh": (-180, 180, 0, 90), "wd": (-180, 180, -90, 90), "sh": (-180, 180, -90, -.4)}.get(os.environ.get("CWX_AREA"), (-145, -50, 15, 65))      # the same numbers are in imap.js (LIM)
TYPES = ("crain", "csnow", "cicep", "cfrzr")
# id -> (fields needed, value in the units shown, lowest value, step)
FIELDS = {
    "a_t2m": (["t2m"], lambda f: (f["t2m"] - 273.15) * 1.8 + 32, -120, .2),
    "b_ptype": (["apcp", *TYPES], lambda f: np.clip(f["apcp"], 0, None) / 25.4 / 6, 0, .001),        # inches an hour, 6-hour average, like the ptype map
    "c_snow": (["snow_tot"], lambda f: f["snow_tot"] / 25.4 * 10, 0, .05),
    "d_rain": (["qpf_tot"], lambda f: f["qpf_tot"] / 25.4, 0, .01),
    "e_gust": (["gust"], lambda f: f["gust"] * 2.23694, 0, .5),
    "f_vort": (["vort500"], lambda f: np.clip(f["vort500"] * 1e5, 0, None), 0, .2),
    "g_msl": (["msl"], lambda f: f["msl"] / 100, 850, .1),
    "h_z500": (["z500"], lambda f: f["z500"] / 10, 400, .2),
    "i_u": (["u10"], lambda f: f["u10"] * 2.23694, -250, .5),
    "j_v": (["v10"], lambda f: f["v10"] * 2.23694, -250, .5),
    "k_thk": (["z500", "z1000"], lambda f: (f["z500"] - f["z1000"]) / 10, 400, .2),
    "l_z700": (["z700"], lambda f: f["z700"] / 10, 200, .2),
    "m_z850": (["z850"], lambda f: f["z850"] / 10, 50, .2),
    **{f"w_{k}": ([k], (lambda k: lambda f: f[k] * 1.94384)(k), -300, .5) for k in ("u500", "v500", "u700", "v700", "u850", "v850", "u250", "v250", "ushr6", "vshr6")},      # knots
}
# map -> the numbers it is drawn from (its colours first, then its lines and wind). Not listed: its own values, "x_" + id.
_X = object()
MAPS = {"t2m": ["a_t2m"], "ptype": ["b_ptype", "g_msl", "k_thk"], "ptype_d": ["b_ptype", "g_msl", "k_thk"], "snow_tot": ["c_snow"], "qpf_tot": ["d_rain"], "gust": ["e_gust"],
        "mslp": ["g_msl"], "wind10": ["i_u", "j_v"], "z500": ["h_z500"], "vort500": ["f_vort", "h_z500", "w_u500", "w_v500"], "jet250": ["w_u250", "w_v250"],
        "shear6": ["w_ushr6", "w_vshr6"], "tcwind": ["i_u", "j_v", "g_msl"], "wave_h": [_X, "i_u", "j_v"], "mslp_anom": [_X, "g_msl"], "z500_anom": [_X, "h_z500"],
        "vort700": [_X, "l_z700", "w_u700", "w_v700"], "vort850": [_X, "m_z850", "w_u850", "w_v850"],
        "wind500": ["w_u500", "w_v500", "h_z500"], "wind700": ["w_u700", "w_v700", "l_z700"], "wind850": ["w_u850", "w_v850", "m_z850"], "z12": [_X, "h_z500"],
        "z500_sd": [_X, "h_z500"], "mslp_sd": [_X, "g_msl"], "the2": [_X, "g_msl", "i_u", "j_v"]}

# The 3 km models have about 15 times more points than the global ones. Their 7-day chart reads these small copies (every third
# point) instead, and their pressure, height and thickness are smoothed and thinned, which also keeps the lines clean.
SMALL = {"0_t2m": "a_t2m", "0_ptype": "b_ptype"}
LINES = ("g_msl", "h_z500", "k_thk", "l_z700", "m_z850")
FIELDS.update({k: FIELDS[v] for k, v in SMALL.items()})

def ids(params, fine=False):
    """The names of all numbers these maps (models.PARAMS rows) need. fine: a model on a 3 km grid."""
    out = {}
    for p in params:
        if p["id"].startswith("d_") or p.get("members") and os.environ.get("CWX_AREA"): continue
        for g in MAPS.get(p["id"], [_X]): out["x_" + p["id"] if g is _X else g] = 1
    if fine: out.update({k: 1 for k, v in SMALL.items() if v in out})
    return sorted(out)

def far_ids(params, more=()):
    """The numbers that also go out for the whole hemisphere: every map except the ones that only make sense or only exist over North
    America. more: maps that reach just Alaska and Hawaii (the totals)."""
    return set(ids([p for p in params if not p.get("members") and (p["id"] in more or not p.get("na") and (not p.get("only") or "nh" in p["only"]))]))

def names(pid):
    """The numbers a map's colours come from: one set, or the two parts of a wind."""
    n = ["x_" + pid if g is _X else g for g in MAPS.get(pid, [_X])]; return n[:2] if n[0] == "i_u" or n[0].startswith("w_u") else n[:1]

def maps_in(have, params):
    """Which maps can be drawn from the numbers there are. have: {"grid/a_t2m": [hours], "gridnh/a_t2m": [...], "grid/x_gust@tc14l": [...]}
    -> {map id: {region: [hours]}}; the regions are "conus" ("eu" and "ak" in those areas), "nh" and the storms. A map counts once the
    numbers of its colours are in; its lines are extras."""
    out = {}; home = os.environ.get("CWX_AREA") or "conus"; by = {}
    for k, hours in have.items():
        r, g = k.split("/", 1); g, _, storm = g.partition("@")
        if r in ("grid", "gridnh") and len(hours): by.setdefault("nh" if r == "gridnh" else storm or home, {})[g] = set(hours)
    for p in params:
        for r, G in by.items():
            h = set.intersection(*(G.get(g, set()) for g in names(p["id"])))
            if h: out.setdefault(p["id"], {})[r] = sorted(h)
    return out

def needs(gid, byid):
    """The model fields behind one set of numbers."""
    return byid[gid[2:]]["need"] if gid.startswith("x_") else FIELDS[gid][0]

def _step(p):
    """How finely a map's own values are kept: a tenth of its narrowest colour band, but whole degrees and percents never blur."""
    lv = [float(x) for x in p["levels"]]; d = min(b - a for a, b in zip(lv, lv[1:])) / 10
    return min(d, {"\u00b0F": .2, "\u00b0C": .1, "%": .5}.get(p["units"], d))

def window(da, far=False):
    """The North America (or Europe) part of a field: values with north first, longitudes -180..180, latitudes. far: the hemisphere, half a degree
    or coarser; "world": both halves; "south": the rows that go on where the hemisphere's end."""
    west, east, south, north = (-180, 180, 0 if far is True else -90, 90) if far else (WEST, EAST, SOUTH, NORTH); part = far
    d = da.assign_coords(longitude=(np.asarray(da.longitude.values, "float64") + 180) % 360 - 180).sortby("longitude").sortby("latitude", ascending=False)
    d = d.sel(longitude=slice(west - .01, east + .01), latitude=slice(north + .01, south - .01))
    v, lon = np.asarray(d.values, "float64"), d.longitude.values
    if far:
        k = max(1, round(.5 / abs(float(lon[1] - lon[0])))); j = max(1, round(.5 / abs(float(d.latitude.values[0] - d.latitude.values[1])))); d = d[::j, ::k]; v, lon = v[::j, ::k], lon[::k]
        if part == "south": n = int((d.latitude.values > -.01).sum()); d, v = d[n:], v[n:]
        far = lon[-1] - lon[0] + (lon[1] - lon[0]) * 1.5 > 360
    if far or os.environ.get("CWX_AREA") in ("nh", "sh"): v = np.concatenate([v, v[:, :1]], 1); lon = np.append(lon, lon[0] + 360)      # all the way around: the last column is the first one again
    return v, lon, d.latitude.values

def whole(da):
    """A storm's own grid, every second point."""
    d = da.sortby("latitude", ascending=False)[::2, ::2]
    return np.asarray(d.values, "float64"), d.longitude.values, d.latitude.values

def pack(v, lon, lat, off, step, kind=None):
    n = np.rint((v - off) / step); q = np.where(np.isfinite(n), np.clip(np.nan_to_num(n), 0, 65534), 65535).astype("uint16")
    d = q.copy(); d[:, 1:] = q[:, 1:] - q[:, :-1]                # wraps around; the browser adds it up the same way
    body = (d >> 8).astype("uint8").tobytes() + (d & 255).astype("uint8").tobytes() + (kind.astype("uint8").tobytes() if kind is not None else b"")
    h, w = q.shape
    return b"CWG1" + struct.pack("<HH6fB3x", w, h, lon[0], lat[0], (lon[-1] - lon[0]) / (w - 1), (lat[0] - lat[-1]) / (h - 1), off, step, kind is not None) + zlib.compress(body, 6 if w * h < 600000 else 4)

def members(F, p):
    """Every member of an ensemble in one file, one below the other in the order of the map's "mem" list; the browser cuts it apart
    (implus.js). Half a degree or finer grids are thinned to about 33,000 points each."""
    d = F[p["need"][0]].sortby("latitude", ascending=False); k = int(np.ceil(np.sqrt(d.shape[1] * d.shape[2] / 33000))); d = d[:, ::k, ::k]
    v = np.asarray(p["fill"]({p["need"][0]: d}).values, "float64"); n, h, w = v.shape; lat = d.latitude.values
    return pack(v.reshape(n * h, w), (d.longitude.values + 180) % 360 - 180, lat[0] - np.arange(n * h) * (lat[0] - lat[-1]) / (h - 1), 0, .1)

def make(gid, F, p=None, clim=None, storm=None, far=False):
    """One file from the hour's loaded fields, or None if a field isn't there (no rain in hour 0, no gusts in some models).
    p: the map's PARAMS row for an "x_" set; clim(key, field): the normal for that hour, for maps of the difference from normal;
    storm: the hurricane model's storm id."""
    need, fn, off, step = (p["need"], None, None, _step(p)) if p else FIELDS[gid]
    if any(k not in F for k in need): return None
    if p and p.get("members"): return members(F, p)
    if storm:
        if any(storm not in F[k] for k in need): return None
        F = {k: F[k][storm] for k in need}
    W = {k: whole(F[k]) if storm else window(F[k], far) for k in need}; _, lon, lat = W[need[0]]; A = {k: x[0] for k, x in W.items()}
    kind = None
    if gid in ("b_ptype", "0_ptype"):                                      # the main type at each point, chosen like models.ptype_fields does
        st = np.stack([np.nan_to_num(A[k]) for k in TYPES]); top = np.argmax(st * np.array([1.0, 1.02, 1.04, 1.06])[:, None, None], axis=0)
        kind = np.where(st.max(0) < .05, 0, top) + 1
    if p:
        if p["anom"]: v = p["anom"][1](A, window(clim(p["anom"][0], F[p["anom"][0]]), far)[0])
        elif p["id"] == "refc": v = np.clip(A["refc"], 0, None)       # the map leaves out everything under 5 dBZ; kept here so the edges of the rain are smooth
        else: v = p["fill"](A)
        neg = np.nanmin(v, initial=0) < 0
    else: v = fn(A)
    if gid in SMALL: v, lon, lat = v[::3, ::3], lon[::3], lat[::3]; kind = kind[::3, ::3] if kind is not None else None
    elif v.size > 600000 and gid in LINES:
        from scipy.ndimage import gaussian_filter
        ok = np.isfinite(v); n = gaussian_filter(ok.astype(float), 3); v = np.where(ok, gaussian_filter(np.where(ok, v, 0), 3) / np.maximum(n, .01), np.nan)[::3, ::3]; lon, lat = lon[::3], lat[::3]
    elif v.size > 600000 and gid not in ("b_ptype", "c_snow", "d_rain"): step = step * 2 if step != .2 else .5          # the 3 km models have about 15 times more points
    if p: off = -32000 * step if neg else 0
    return pack(v, lon, lat, off, step, kind)
