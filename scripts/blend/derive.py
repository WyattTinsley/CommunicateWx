"""Maps worked out from numbers our 16-day run already has: no download, no model, only formulas (maps.Run.load asks for them).

Their colours and names are in scripts/models.py (CW_PARAMS). Each needs a field of its own name, which only this run supplies, so no other
model draws them. What was checked, and against what: PROJECT_NOTES.md, "Maps worked out from our own numbers"."""
import numpy as np
from functools import lru_cache
from pathlib import Path
from model import ORO
import models

K = 287.05 / 1005.
WIND = ("wind500", "wind700", "wind850")                        # drawn from the winds and heights that go out anyway (grids.MAPS)
SWING = {"z500": "sd_z500", "msl": "sd_msl", "pwat": "sd_pwat"}    # how much each usually swings at this time of year
OWN = ("hum2", "the2", "wetb", "feels", "lclh", "fosb", "tchg24", "qpf12", "snow12", "snow_kuch24", "z12", "ice_tot")
FIELDS = (*WIND, *SWING.values(), *OWN)

es = lambda T: 6.112 * np.exp(17.67 * (T - 273.15) / (T - 29.65))                  # mb over water, Bolton 1980
def station(msl, t2):
    """Pressure at the ground (mb), from sea-level pressure, the height of the ground and its temperature."""
    z = np.maximum(ORO, 0); return msl / 100 * (1 - .0065 * z / (t2 + .0065 * z)) ** 5.257
def humidity(t2, d2): return np.clip(100 * es(np.minimum(d2, t2)) / es(t2), 0, 100)
def theta_e(p, t, d):
    """Equivalent potential temperature (K), Bolton 1980, equation 39."""
    d = np.minimum(d, t); e = es(d); r = .622 * e / (p - e); tl = 1 / (1 / (d - 56) + np.log(t / d) / 800) + 56
    return t * (1000 / (p - e)) ** K * (t / tl) ** (.28 * r) * np.exp((3036 / tl - 1.78) * r * (1 + .448 * r))
def wet_bulb(p, t, d):
    """K. The temperature at which the heat lost to evaporation equals the heat taken from the air; four Newton steps settle it to .001."""
    d = np.minimum(d, t); mix = lambda x: .622 * es(x) / (p - es(x)); r = mix(d); w = d + (t - d) / 3
    for _ in range(5): m = mix(w); f = m - .000402 * (t - w) - r; w = np.clip(w - f / (m * p / (p - es(w)) * 17.67 * 243.5 / (w - 29.65) ** 2 + .000402), d, t)       # cp / latent heat = .000402
    return w
def fosberg(t2, rh, wind):
    """Fosberg Fire Weather Index (1978), 0 to 100. wind: mph."""
    f = (t2 - 273.15) * 1.8 + 32; h = rh
    m = np.where(h < 10, .03229 + .281073 * h - .000578 * h * f, np.where(h <= 50, 2.22749 + .160107 * h - .01478 * f, 21.0606 + .005565 * h * h - .00035 * h * f - .483199 * h)) / 30
    return np.clip((1 - 2 * m + 1.5 * m * m - .5 * m ** 3) * np.sqrt(1 + wind ** 2) / .3002, 0, 100)

@lru_cache(4)
def swing(day):
    """{field: its usual swing (standard deviation) on our grid} for a day of the year, from ERA5 1990 to 2019 (data/swing.npz, every 15 days, 1.5 degrees)."""
    from scipy.interpolate import RegularGridInterpolator as RGI
    from feeds import LAT, LON
    with np.load(Path(__file__).parent / "data" / "swing.npz") as q: z = {k: q[k] for k in q.files}
    n = len(z["day"]); i = int(np.searchsorted(z["day"], day, "right")) - 1; a, b = z["day"][i], z["day"][(i + 1) % n] + (365 if i + 1 == n else 0); w = min((day - a) / (b - a), 1.); pts = np.stack(np.meshgrid(LAT, LON, indexing="ij"), -1)
    return {k: RGI((z["lat"], z["lon"]), ((1 - w) * z[k][i] + w * z[k][(i + 1) % n]) * float(z[k + "_step"]))(pts).astype("f4") for k in SWING}

_ice = {}
def ice(h, R, TOT):
    """Ice buildup since the start (mm), like the site's other models (scripts/accum.py): NOAA's formula for each 6 hours on their own temperature."""
    if h not in _ice:
        b = TOT[h - 6][3] if h - 6 in TOT else 0; _ice[h] = (ice(h - 6, R, TOT) if h - 6 in TOT else 0) + models._acc.ice(np.maximum(TOT[h][3] - b, 0), R[h]["t2"], 6)
    return _ice[h]

def fields(h, run, F, R, TOT, need=None):
    """The new maps' fields at hour h from F, what the run has for that hour. A map whose numbers aren't there is left out."""
    o = {}; want = lambda *k: need is None or any(x in need for x in k); have = lambda *k: all(x in F for x in k); past = lambda n: h == n or h - n in TOT
    if have("d2m") and want("hum2", "fosb"): o["hum2"] = humidity(F["t2m"], F["d2m"])
    if have("d2m") and want("the2", "wetb"): p = station(F["msl"], F["t2m"]); o.update(the2=theta_e(p, F["t2m"], F["d2m"]), wetb=wet_bulb(p, F["t2m"], F["d2m"]))
    if have("d2m"): o["lclh"] = 125 * np.maximum(F["t2m"] - F["d2m"], 0)      # metres above the ground (Espy's rule)
    if have("d2m", "u10", "v10"):
        o["feels"] = (np.where(F["t2m"] < 283.15, models._wchill(F), np.where(F["t2m"] > 299.8, models._heat_index(F), models.K2F(F["t2m"]))) - 32) / 1.8 + 273.15
        if want("fosb"): o["fosb"] = fosberg(F["t2m"], o["hum2"], np.hypot(F["u10"], F["v10"]) * 2.23694)
    if h - 24 in R: o["tchg24"] = F["t2m"] - R[h - 24]["t2"]
    if h - 12 in R: o["z12"] = F["z500"] - R[h - 12]["z5"]
    if past(12): a = TOT.get(h - 12, (0, 0)); o.update(qpf12=TOT[h][0] - a[0], snow12=TOT[h][1] - a[1])
    if past(24) and TOT[h][2] is not None: o["snow_kuch24"] = TOT[h][2] - (TOT[h - 24][2] if h > 24 else 0)
    if want("ice_tot"): o["ice_tot"] = ice(h, R, TOT)
    if want(*SWING.values()):
        from datetime import timedelta
        s = swing(min((run + timedelta(hours=h)).timetuple().tm_yday, 365)); o.update({v: s[k] for k, v in SWING.items()})
    return {k: np.asarray(v, "f4") for k, v in o.items() if need is None or k in need}
