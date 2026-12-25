"""Numbers for the Interactive map (site/imap.js). The visitor's browser draws that map itself, so it gets the model's own
numbers instead of a picture: a few small files per forecast hour, North America only.

They travel inside the hour packs next to the map frames, under the made-up region "grid" ("grid/a_t2m", ...). Whoever draws
CONUS for an hour (server, fast lane or site build) also writes these, and upload, run menu and clean-up work as for any map.
The first letter keeps fields that are read together next to each other in the pack: one request gets both.

File: b"CWG1", uint16 width, uint16 height, float32 x6 (west, north, step east, step south, offset, scale), uint8 has type,
3 spare bytes, then zlib data: every value as uint16 (value = offset + n * scale, 65535 = missing), each row stored as the
difference from the value to its left, all high bytes first, then all low bytes, then (if any) one byte per point for the
precipitation type (1 rain, 2 snow, 3 sleet, 4 freezing rain)."""
import struct, zlib
import numpy as np

MODELS = ("gfs", "ifs")                                       # models with an Interactive map
WEST, EAST, SOUTH, NORTH = -145, -50, 15, 65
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
}

def window(da):
    """The North America part of a field: values with north first, longitudes -180..180, latitudes."""
    d = da.assign_coords(longitude=(np.asarray(da.longitude.values, "float64") + 180) % 360 - 180).sortby("longitude").sortby("latitude", ascending=False)
    d = d.sel(longitude=slice(WEST - .01, EAST + .01), latitude=slice(NORTH + .01, SOUTH - .01))
    return np.asarray(d.values, "float64"), d.longitude.values, d.latitude.values

def pack(v, lon, lat, off, step, kind=None):
    n = np.rint((v - off) / step); q = np.where(np.isfinite(n), np.clip(np.nan_to_num(n), 0, 65534), 65535).astype("uint16")
    d = q.copy(); d[:, 1:] = q[:, 1:] - q[:, :-1]                # wraps around; the browser adds it up the same way
    body = (d >> 8).astype("uint8").tobytes() + (d & 255).astype("uint8").tobytes() + (kind.astype("uint8").tobytes() if kind is not None else b"")
    h, w = q.shape
    return b"CWG1" + struct.pack("<HH6fB3x", w, h, lon[0], lat[0], (lon[-1] - lon[0]) / (w - 1), (lat[0] - lat[-1]) / (h - 1), off, step, kind is not None) + zlib.compress(body, 6)

def make(gid, F):
    """One file from the hour's loaded fields, or None if a field isn't there (no rain in hour 0, no gusts in some models)."""
    need, fn, off, step = FIELDS[gid]
    if any(k not in F for k in need): return None
    W = {k: window(F[k]) for k in need}; _, lon, lat = W[need[0]]; A = {k: x[0] for k, x in W.items()}
    kind = None
    if gid == "b_ptype":                                      # the main type at each point, chosen like models.ptype_fields does
        st = np.stack([np.nan_to_num(A[k]) for k in TYPES]); top = np.argmax(st * np.array([1.0, 1.02, 1.04, 1.06])[:, None, None], axis=0)
        kind = np.where(st.max(0) < .05, 0, top) + 1
    return pack(fn(A), lon, lat, off, step, kind)
