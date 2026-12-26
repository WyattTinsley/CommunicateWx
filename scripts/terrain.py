"""Ground height, so the maps never use a temperature that lies under the ground.

Models give 925 / 850 / 700 mb temperatures everywhere, also where the land is higher than that level. Those values are made
up (the air is "continued" down into the mountain, warming all the way), so in the Rockies they said "warm air aloft" and
turned snow into sleet or freezing rain. terrain.npz: ground height in the GFS (HGT:surface), whole globe, 0.25 degree, in 10 m steps.
"""
import os, numpy as np

LEVEL = {"t925": 762.0, "t850": 1457.0, "t700": 3012.0}       # height (m) of each pressure level in the standard atmosphere
_Z = None; _cache = {}


def height(lat, lon):
    """Ground height (m) on a regular grid, from its 1-D latitudes and longitudes (either 0..360 or -180..180)."""
    global _Z
    lat = np.asarray(lat, "float64"); lon = np.asarray(lon, "float64")
    key = (lat.tobytes(), lon.tobytes())
    if key not in _cache:
        from scipy.ndimage import map_coordinates
        if _Z is None:
            with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "terrain.npz")) as z: _Z = z["z"].astype("float32") * 10    # 90S..90N, 0..359.75E
            _Z = np.concatenate([_Z, _Z[:, :1]], axis=1)
        jj, ii = np.meshgrid((lat + 90) * 4, (lon % 360) * 4, indexing="ij")
        _cache[key] = map_coordinates(_Z, [jj, ii], order=1, mode="nearest")
    return _cache[key]


def height_like(shape):
    """The same for a global grid that ends at 90N and starts at 0E (the ensembles' common grid), known by its shape alone."""
    st = 360.0 / shape[1]
    return height(90 - st * np.arange(shape[0])[::-1], st * np.arange(shape[1]))


def warmest(T, z):
    """Warmest of the temperatures T ({"t850": array, ...}) that are above the ground; -inf where every one of them is under it."""
    return np.max(np.stack([np.where(z > LEVEL[k], -np.inf, v) for k, v in T.items()]), axis=0)


def fill_type(F):
    """The precipitation type is what falls at that very moment, the amount is for 6 hours. Where some fell but nothing falls right
    now there is no type, and it was counted as rain. Call it snow when it is below freezing at the ground and at 850 mb."""
    if not all(k in F for k in ("apcp", "crain", "csnow", "cicep", "cfrzr", "t2m")): return
    a = F["apcp"]
    none = np.max(np.stack([np.nan_to_num(F[k].values) for k in ("crain", "csnow", "cicep", "cfrzr")]), axis=0) < .05
    cold = F["t2m"].values <= 273.15
    if "t850" in F: cold &= warmest({"t850": F["t850"].values}, height(a.latitude.values, a.longitude.values)) <= 273.15
    F["csnow"] = F["csnow"].copy(data=np.where(none & cold & (a.values > .05), 1, F["csnow"].values).astype("float32"))
