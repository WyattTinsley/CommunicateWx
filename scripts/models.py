"""Model map renderer: registry of models -> parameters -> regions -> forecast hours.

Each model is a Source (finds the latest run, loads named 2-D fields for one forecast hour).
Parameters are defined once and shared by every model that supplies the fields they need.
Output: site/data/models/{model}/{region}/{param}/{fhr:03d}.webp  +  a manifest entry.
"""
import datetime as dt, time, io, json, os, re, traceback
import numpy as np
from multiprocessing import Pool

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Rectangle

# ----------------------------------------------------------------------------- colour ramps
def ramp(anchors, levels):
    """Colour for each interval between levels, interpolated along (value, hex) anchors."""
    from matplotlib.colors import to_rgb
    xs = [a[0] for a in anchors]; cs = np.array([to_rgb(a[1]) for a in anchors])
    mids = [(levels[i] + levels[i + 1]) / 2 for i in range(len(levels) - 1)]
    cols = [tuple(np.interp(m, xs, cs[:, k]) for k in range(3)) for m in mids]
    return ListedColormap(cols)

def exact(colors):
    """One colour per level: colour i fills levels[i]..levels[i+1], and the last colour everything from the last level up."""
    cm = ListedColormap(colors[:-1]); cm.own_over = colors[-1]
    return cm

# One temperature scale in °F for every temperature map. 32 is listed twice on purpose: pale blue below it, green above, so the freezing line is an edge.
TEMP_F = [(-40, "#f6ecff"), (-30, "#dcbcff"), (-20, "#b98af0"), (-10, "#8a4fd6"), (0, "#5a30b4"), (10, "#2c46c4"), (20, "#2580e4"), (27, "#55b8f2"), (32, "#d2f3ff"),
          (32, "#8ad68c"), (40, "#4fb95e"), (49, "#2b9448"), (51, "#8cc63f"), (55, "#b9d63a"), (60, "#f8e53c"), (70, "#f9a928"), (80, "#ef6320"), (90, "#cf2226"), (100, "#8e0c2e"), (110, "#5a0638"), (120, "#2e0320")]
TEMP_C = [((f - 32) * 5 / 9, c) for f, c in TEMP_F]
# Dew point has colours of its own: brown is dry, green is moist, blue to purple is muggy
DEW = [(-40, "#3c2514"), (-10, "#754c2b"), (10, "#b0844f"), (25, "#dcc092"), (32, "#f4ebd3"), (40, "#cfeab0"), (50, "#7cca6a"), (55, "#45aa50"), (60, "#1d8945"), (65, "#1fa2a8"), (70, "#1f78d1"), (75, "#4a3fc4"), (80, "#a22fc0")]
ANOM = [(-1, "#2b2f9e"), (-.66, "#3a7be0"), (-.33, "#9ad0f5"), (-.08, "#f2f6fa"), (.08, "#f2f6fa"), (.33, "#fbc78a"),
        (.66, "#e5532a"), (1, "#8f0e1a")]          # anchored on fraction of the range; remapped below
PRECIP = [(0, "#ffffff"), (.01, "#c6f0c0"), (.1, "#6fce6a"), (.25, "#2a9a3c"), (.5, "#1c6fc0"), (1, "#5a3fc4"),
          (2, "#b03fc4"), (4, "#e0408a"), (8, "#f2d24a")]
# Wind and gusts in mph, one colour for each 5: calm fades to white, green from 30, yellow 40, orange 50, red 60, purple 75
WIND_C = ["#fbfcfd", "#eef2f5", "#dbe5ec", "#b7d9f0", "#84bfec", "#4d9fe3", "#37b36b", "#8fd04a", "#f5e83c", "#fbbf2b", "#f7901e", "#ec5f1c", "#d92b20", "#b31322", "#8b0d2e", "#a02a8c", "#7a2ab0", "#c07ae0", "#ecd0ff"]
WIND = [(5 * i + 2.5, c) for i, c in enumerate(WIND_C)]
JET = [(30, "#f7f9fb"), (50, "#e3eaf0"), (70, "#bcd9ef"), (85, "#6fb2ea"), (99, "#2f7fd6"), (100, "#35b26a"), (118, "#a6d645"), (125, "#f7e53c"), (145, "#f9a627"), (165, "#ec5a1e"), (180, "#cc1f24"), (200, "#8b0d3a"), (220, "#a33bc0"), (240, "#e2b8f5")]
HGT = [(480, "#e6d0ff"), (498, "#9a5fdc"), (513, "#5233b4"), (525, "#2a50cc"), (537, "#3d97ea"), (546, "#8fd6f2"), (550, "#4fbf9a"), (557, "#3aa655"), (564, "#a9d245"), (570, "#f7e544"), (576, "#fabb33"), (582, "#f48425"), (588, "#e04a22"), (594, "#b81a26"), (600, "#7d0b32")]
PRES = [(950, "#f0e8ff"), (980, "#6c4bc4"), (992, "#3a5fd0"), (1004, "#2d8fe0"), (1012, "#9be0d0"), (1020, "#f2e04a"),
        (1030, "#f2a03a"), (1045, "#d62a22"), (1065, "#6b0a38")]
CAPE = [(0, "#ffffff"), (100, "#c6f0c0"), (500, "#6fce6a"), (1000, "#f2e04a"), (2000, "#f2a03a"), (3000, "#e0402a"),
        (4500, "#a0141c"), (6500, "#c46bd0")]
CLOUD = [(0, "#2a6fd0"), (30, "#9ab8d8"), (60, "#c8d0d8"), (100, "#f4f6f8")]
# Precipitable water in inches: tan under 0.5 (dry), greens to 1, blues to 1.5, purples to 2, pinks above
PWAT_LV = [round(.1 * i, 1) for i in range(26)]
PWAT_C = ["#fbf5e6", "#f5eacb", "#eedeb1", "#e6d199", "#ddc483", "#b9dc9a", "#9bcd80", "#7cbd69", "#5dac55", "#3f9a45",
          "#5fb0e6", "#469bdb", "#3085cd", "#1f6ebb", "#1557a4", "#6a45b4", "#5d37a2", "#502a90", "#431e7d", "#36136a",
          "#f04fa6", "#f56db6", "#f98ac5", "#fca5d3", "#febfe0", "#ffd9ec"]

def lv(lo, hi, st): return list(np.arange(lo, hi + st / 2, st))
VORT_LV = lv(12, 52, 2)              # absolute vorticity, 10^-5 per second: Earth's own spin is about 10 at mid-latitudes
VORT_C = [(12, "#fff4a8"), (16, "#ffd84a"), (22, "#f7a12b"), (28, "#ec5a1e"), (34, "#c4161c"), (42, "#8b0a5a"), (52, "#4e1a8c")]

def anom_cmap(lim, step):
    levels = lv(-lim, lim, step)
    anchors = [(a * lim, c) for a, c in ANOM]
    return levels, ramp(anchors, levels)

# ----------------------------------------------------------------------------- parameters
# fields: what the Source must supply (keys in FIELDS below). fill(f)->array. contour(f)->array|None
K2F = lambda k: (k - 273.15) * 1.8 + 32
# Simulated radar: the familiar NWS reflectivity colours, 5 dBZ steps
REFC_LV = list(range(5, 80, 5))
def _refc_cmap():
    from matplotlib.colors import ListedColormap
    c = ListedColormap(["#04e9e7", "#019ff4", "#0300f4", "#02fd02", "#01c501", "#008e00", "#fdf802", "#e5bc00", "#fd9500", "#fd0000", "#d40000", "#bc0000", "#f800fd", "#9854c6"])
    c.set_over("#fdfdfd"); return c
REFC_CMAP = _refc_cmap()
CH_SNOW = [(10, "#dbe9fb"), (30, "#8fbaf0"), (50, "#3f7fe0"), (70, "#2a3fb8"), (90, "#6a1fa8"), (100, "#a040c8")]
CH_ICE = [(5, "#ffd6e6"), (20, "#ff8ab8"), (40, "#e8286e"), (60, "#a00a3c"), (80, "#6a0a7a"), (100, "#c08ae8")]
CH_SLEET = [(5, "#eadcff"), (20, "#b88cf0"), (40, "#8646d6"), (60, "#561aa6"), (80, "#2a0a6a"), (100, "#e090f0")]
CH_RAIN = [(10, "#dff3d6"), (30, "#9ad88a"), (50, "#3fae4a"), (70, "#1f7a3a"), (90, "#f2c230"), (100, "#e07a20")]
def P(id, group, label, units, need, fill, levels, cmap, contour=None, cont_levels=None, wind=None, anom=None, extend="both", labels=False, ptype=False, na=False, detail=False):
    return dict(na=na, ptype=ptype, detail=detail, labels=labels, id=id, group=group, label=label, units=units, need=need, fill=fill, levels=levels, cmap=cmap, contour=contour,
                cont_levels=cont_levels, wind=wind, anom=anom, extend=extend)

# Precipitation type: rate in inches per hour (6 h average), one colour family per type, in the style of the usual model sites
PT_LV = [0.01, 0.02, 0.03, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5]   # starts at .01 in/hr: lighter drizzle smeared whole regions on smooth AI models
PT_C = {"rain": ["#b9f0ac", "#82e077", "#48c648", "#1f9e33", "#0b7423", "#f7ee3c", "#fbc02a", "#f58a1e", "#e6361f", "#b50f1c", "#7d0a3a"],
        "snow": ["#cdeaff", "#93cdfb", "#57a8f3", "#2a7fe6", "#1c58cf", "#1b3fb4", "#1a2c94", "#152078", "#10175e", "#0c1048", "#0a0b36"],
        "sleet": ["#dfc6ff", "#c99ffa", "#b27af0", "#9b59e4", "#8440d2", "#6f2cbd", "#5c1fa5", "#4c178d", "#3f1177", "#330c63", "#280850"],
        "frzr": ["#ffc2da", "#ff96bf", "#ff6aa3", "#f5428a", "#e0206e", "#c20f5c", "#a3084c", "#86063e", "#6b0433", "#540329", "#420220"]}          # one colour per step of PT_LV, the last one everything above
CITY_AMT = {"qpf_tot"}   # totals: amount at each city
# Totals, coloured like the WeatherBell-style accumulation maps: greys for traces, then green, blue, yellow, red, purple
QPF_LV = [0.01, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 20]
QPF_C = ["#e6e6e6", "#bdbdbd", "#b6eea4", "#7ed67a", "#4ec24e", "#2a9e3a", "#11802c", "#86d6f2", "#5aaee8", "#3a86e0", "#2a5ec8", "#1c3c9e",
         "#f7f06a", "#f7d040", "#f7b230", "#f07a20", "#e3321e", "#c0141c", "#8f0818", "#e07ad6", "#c44ac8", "#a822b4", "#cbb0f2", "#e0d0fa", "#f2e8ff"]   # one per band
SNOW_LV = [0.1, 0.5, 1, 1.5] + [x / 2 for x in range(4, 20)] + list(range(10, 49))      # every half inch to 10, every inch to 48
# The one snowfall scale: every model, every snowfall map, and the Observations page and town charts (SNOW_SCALE in site/learn.js
# holds the same numbers and colours). Gray under 2 inches, aqua to deep blue 2-6, violet 6-10, magenta to peach 10-20, mint and green 20-38, lavender to 48, plum above.
SNOW_C = ["#d9dee4", "#b3bcc6", "#8a95a1", "#66717e", "#a6e6f2", "#82d7ed", "#5fc8e8", "#47b3e4", "#2f9fe0", "#2888d6", "#2272cc", "#1c55ac",
          "#2b2a86", "#3b2a92", "#4a2a9e", "#5f2da9", "#7430b4", "#8a30b6", "#a030b8", "#bd2fb0", "#d8309f", "#e345a3", "#ee5aa8", "#f271b0",
          "#f588b8", "#f798bf", "#f9a8c5", "#fbb8cc", "#fbc8d2", "#fbd8d8", "#f4ecc8", "#dcf3dc", "#c4f1d4", "#abeecc", "#93ecc4", "#7ce2ba",
          "#66d9b0", "#4fcfa6", "#44c4a2", "#3ab99e", "#2fae9a", "#33a79d", "#37a0a0", "#3b9aa3", "#3f93a6", "#4a90ac", "#558cb3", "#5f89ba",
          "#6a86c0", "#7487c4", "#7d88c8", "#8788cc", "#9089d0", "#9a8ad4", "#a58ed9", "#b092dd", "#bc96e2", "#c79ae6", "#7a2f8f"]
SNOW_CM = exact(SNOW_C)
SNOW_TK = [0.1] + list(range(1, 11)) + list(range(12, 49, 2))       # numbers under the colour bar
ICE_LV = [0.01, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.75, 1, 1.5, 2]
ICE_C = [(0.01, "#ffd6e6"), (0.1, "#ff8ab8"), (0.25, "#e8286e"), (0.5, "#a00a3c"), (1, "#6a0a7a"), (2, "#c08ae8")]
SLEET_C = [(0.01, "#eadcff"), (0.1, "#b88cf0"), (0.25, "#8646d6"), (0.5, "#561aa6"), (1, "#2a0a6a"), (2, "#e090f0")]
T_LV = lv(-60, 120, 2); T850_LV = lv(-40, 40, 2); Z5_LV = lv(480, 600, 5)
a_t, a_t_cm = anom_cmap(30, 3); a_c, a_c_cm = anom_cmap(16, 2); a_z, a_z_cm = anom_cmap(20, 2); a_p, a_p_cm = anom_cmap(24, 3)
PARAMS = [
    P("t2m", "Surface · Temperature", "2 m Temperature", "°F", ["t2m"], lambda f: K2F(f["t2m"]), T_LV, ramp(TEMP_F, T_LV), labels=True),
    P("t2m_anom", "Surface · Temperature", "2 m Temperature Anomaly", "°F", ["t2m"], None, a_t, a_t_cm, anom=("t2m", lambda f, c: (f["t2m"] - c) * 1.8)),
    P("d2m", "Surface · Temperature", "2 m Dew Point", "°F", ["d2m"], lambda f: K2F(f["d2m"]), lv(-20, 80, 4), ramp(DEW, lv(-20, 80, 4)), labels=True),
    P("mslp", "Surface · Pressure & Wind", "Mean Sea Level Pressure", "hPa", ["msl"], lambda f: f["msl"] / 100, lv(950, 1070, 4), ramp(PRES, lv(950, 1070, 4)), contour=lambda f: f["msl"] / 100, cont_levels=lv(940, 1080, 4)),
    P("wind10", "Surface · Pressure & Wind", "10 m Wind Speed", "mph", ["u10", "v10"], lambda f: np.hypot(f["u10"], f["v10"]) * 2.23694, lv(0, 80, 4), ramp(WIND, lv(0, 80, 4)), wind=("u10", "v10"), extend="max"),
    P("gust", "Surface · Pressure & Wind", "10 m Wind Gust", "mph", ["gust"], lambda f: f["gust"] * 2.23694, lv(0, 90, 5), exact(WIND_C), extend="max"),
    P("refc", "Surface · Precipitation", "Simulated Composite Reflectivity", "dBZ", ["refc"], lambda f: np.where(f["refc"] >= 5, f["refc"], np.nan), REFC_LV, REFC_CMAP, extend="max"),
    P("precip1", "Surface · Precipitation", "1 hr Precipitation", "in", ["apcp1"], lambda f: f["apcp1"] / 25.4, [0.01, .02, .05, .1, .15, .25, .35, .5, .75, 1, 1.5, 2], ramp(PRECIP, [0.01, .02, .05, .1, .15, .25, .35, .5, .75, 1, 1.5, 2]), extend="max"),
    P("precip6", "Surface · Precipitation", "6 hr Precipitation", "in", ["apcp"], lambda f: f["apcp"] / 25.4, [0.01, .02, .05, .1, .15, .25, .35, .5, .75, 1, 1.5, 2, 3], ramp(PRECIP, [0.01, .02, .05, .1, .15, .25, .35, .5, .75, 1, 1.5, 2, 3]), extend="max"),
    P("ptype", "Surface · Precipitation", "Precipitation Type & Rate", "in/hr", ["apcp", "crain", "csnow", "cicep", "cfrzr", "msl", "z500", "z1000"], None, PT_LV, None, ptype=True, extend="max"),
    # the same map the way it was drawn before the Dec 18 look: pressure lines, 1000-500 mb thickness, small H/L with the pressure, white background
    P("ptype_d", "Surface · Precipitation", "Precipitation Type & Rate \u2022 MSLP \u2022 1000\u2013500 mb Thickness", "in/hr", ["apcp", "crain", "csnow", "cicep", "cfrzr", "msl", "z500", "z1000"], None, PT_LV, None, ptype=True, detail=True, extend="max"),
    P("qpf24", "Surface · Precipitation", "24 hr Precipitation", "in", ["qpf24"], lambda f: f["qpf24"] / 25.4, QPF_LV, ListedColormap(QPF_C), extend="max", na=True),
    P("qpf_tot", "Surface · Precipitation", "Total Precipitation", "in", ["qpf_tot"], lambda f: f["qpf_tot"] / 25.4, QPF_LV, ListedColormap(QPF_C), extend="max", na=True),
    P("snow_ai", "Surface · Winter", "Total Snowfall (AI-Trained)", "in", ["snow_ai"], lambda f: f["snow_ai"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),      # only our own AI model has it (scripts/blend/ptype.py)
    P("snow24_ai", "Surface · Winter", "24 hr Snowfall (AI-Trained)", "in", ["snow24_ai"], lambda f: f["snow24_ai"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("snow_tot", "Surface · Winter", "Total Snowfall (10:1)", "in", ["snow_tot"], lambda f: f["snow_tot"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("snow_kuch", "Surface · Winter", "Total Snowfall (Kuchera)", "in", ["snow_kuch"], lambda f: f["snow_kuch"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("snow_hi24", "Surface · Winter", "24 hr Snowfall, High End (1 in 10 Chance of More)", "in", ["snow_hi24"], lambda f: f["snow_hi24"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    *[P(f"ps{n}_24", "Surface · Winter", f'Chance of {n}"+ Snow in 24 Hours', "%", [f"ps{n}_24"], (lambda k: lambda f: f[k] * 100)(f"ps{n}_24"), lv(10, 100, 10), ramp(CH_SNOW, lv(10, 100, 10)), extend="max") for n in (3, 6, 12)],
    *[P(f"p{k}_24", "Surface · Winter", f"Chance of {lab} in 24 Hours" + " (East of the Rockies)" * (k == "pl"), "%", [f"p{k}_24"], (lambda k: lambda f: f[k] * 100)(f"p{k}_24"), [5] + lv(10, 100, 10), ramp(c, [5] + lv(10, 100, 10)), extend="max") for k, lab, c in (("fz", "Freezing Rain", CH_ICE), ("pl", "Sleet", CH_SLEET))],
    P("snow24", "Surface · Winter", "24 hr Snowfall (10:1)", "in", ["snow24"], lambda f: f["snow24"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("snow6", "Surface · Winter", "6 hr Snowfall (10:1)", "in", ["snow6"], lambda f: f["snow6"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("snow7d", "Surface · Winter", "7 Day Snowfall (10:1)", "in", ["snow7d"], lambda f: f["snow7d"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("qpf7d", "Surface · Precipitation", "7 Day Precipitation", "in", ["qpf7d"], lambda f: f["qpf7d"] / 25.4, QPF_LV, ListedColormap(QPF_C), extend="max", na=True),
    P("frzr_tot", "Surface · Winter", "Total Freezing Rain (Liquid Equivalent)", "in", ["frzr_tot"], lambda f: f["frzr_tot"] / 25.4, ICE_LV, ramp(ICE_C, ICE_LV), extend="max", na=True),
    P("ice_tot", "Surface · Winter", "Total Ice Buildup", "in", ["ice_tot"], lambda f: f["ice_tot"] / 25.4, ICE_LV, ramp(ICE_C, ICE_LV), extend="max", na=True),      # on flat things; accum.ice
    P("sleet_tot", "Surface · Winter", "Total Sleet (Liquid Equivalent)", "in", ["sleet_tot"], lambda f: f["sleet_tot"] / 25.4, ICE_LV, ramp(SLEET_C, ICE_LV), extend="max", na=True),
    *[P(pid, "Ensemble · Probabilities", lab, "%", [pid], (lambda k: lambda f: f[k] * 100)(pid), lv(10, 100, 10), ramp(rp, lv(10, 100, 10)), extend="max")
      for pid, lab, rp in (("ps1", 'Probability of Snowfall ≥ 1" (Total, 10:1)', CH_SNOW), ("ps3", 'Probability of Snowfall ≥ 3" (Total, 10:1)', CH_SNOW), ("ps6", 'Probability of Snowfall ≥ 6" (Total, 10:1)', CH_SNOW),
                           ("pq05", 'Probability of Precipitation ≥ 0.5" (Total)', CH_RAIN), ("pq1", 'Probability of Precipitation ≥ 1" (Total)', CH_RAIN))],
    *[P(pid, "Ensemble · Probabilities", lab, "%", [pid], (lambda k: lambda f: f[k] * 100)(pid), [5] + lv(10, 100, 10), ramp(CH_RAIN, [5] + lv(10, 100, 10)), extend="max")
      for pid, lab in (("ph1", 'Chance of 1"+ Rain in 6 Hours'), ("ph2", 'Chance of 2"+ Rain in 6 Hours'))],
    dict(P("snow_mem", "Ensemble · Members", "Total Snowfall, Every Member (10:1)", "in", ["snow_mem"], lambda f: f["snow_mem"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True),
         members=True, only=["conus"]),
    P("t2m_spread", "Ensemble · Spread", "2 m Temperature Spread", "°F", ["t2m_s"], lambda f: f["t2m_s"] * 1.8, lv(0, 16, 1), ramp([(0, "#ffffff"), (3, "#9ad0f0"), (7, "#f2e04a"), (11, "#e0402a"), (16, "#6b0a38")], lv(0, 16, 1)), extend="max"),
    P("mslp_spread", "Ensemble · Spread", "Mean Sea Level Pressure Spread", "hPa", ["msl_s"], lambda f: f["msl_s"] / 100, lv(0, 16, 1), ramp([(0, "#ffffff"), (3, "#9ad0f0"), (7, "#f2e04a"), (11, "#e0402a"), (16, "#6b0a38")], lv(0, 16, 1)), extend="max"),
    P("z500_spread", "Ensemble · Spread", "500 mb Height Spread", "dam", ["z500_s"], lambda f: f["z500_s"] / 10, lv(0, 16, 1), ramp([(0, "#ffffff"), (3, "#9ad0f0"), (7, "#f2e04a"), (11, "#e0402a"), (16, "#6b0a38")], lv(0, 16, 1)), extend="max"),
    P("t850_spread", "Ensemble · Spread", "850 mb Temperature Spread", "°C", ["t850_s"], lambda f: f["t850_s"], lv(0, 12, 1), ramp([(0, "#ffffff"), (2, "#9ad0f0"), (5, "#f2e04a"), (8, "#e0402a"), (12, "#6b0a38")], lv(0, 12, 1)), extend="max"),
    P("pwat", "Surface · Moisture", "Precipitable Water", "in", ["pwat"], lambda f: f["pwat"] / 25.4, PWAT_LV, exact(PWAT_C), extend="max"),
    P("cape", "Surface · Convection", "CAPE", "J/kg", ["cape"], lambda f: f["cape"], [50, 100, 250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6500], ramp(CAPE, [50, 100, 250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6500]), extend="max"),
    P("cloud", "Surface · Clouds", "Total Cloud Cover", "%", ["tcc"], lambda f: f["tcc"], lv(0, 100, 10), ramp(CLOUD, lv(0, 100, 10)), extend="neither"),
    P("t925", "Upper Air · 925 mb", "925 mb Temperature", "°C", ["t925"], lambda f: f["t925"] - 273.15, T850_LV, ramp(TEMP_C, T850_LV), labels=True),
    P("t850", "Upper Air · 850 mb", "850 mb Temperature", "°C", ["t850"], lambda f: f["t850"] - 273.15, T850_LV, ramp(TEMP_C, T850_LV), labels=True),
    P("t850_anom", "Upper Air · 850 mb", "850 mb Temperature Anomaly", "°C", ["t850"], None, a_c, a_c_cm, anom=("t850", lambda f, c: f["t850"] - c)),
    P("z500", "Upper Air · 500 mb", "500 mb Height", "dam", ["z500"], lambda f: f["z500"] / 10, Z5_LV, ramp(HGT, Z5_LV), contour=lambda f: f["z500"] / 10, cont_levels=lv(480, 600, 6)),
    P("z500_anom", "Upper Air · 500 mb", "500 mb Height Anomaly", "dam", ["z500"], None, a_z, a_z_cm, contour=lambda f: f["z500"] / 10, cont_levels=lv(480, 600, 6), anom=("z500", lambda f, c: (f["z500"] - c) / 10)),
    *[P(f"vort{l}", f"Upper Air · {l} mb", f"{l} mb Height & Absolute Vorticity", "10⁻⁵ s⁻¹", [f"z{l}", f"vort{l}", f"u{l}", f"v{l}"],
        (lambda k: lambda f: f[k] * 1e5)(f"vort{l}"), VORT_LV, ramp(VORT_C, VORT_LV), contour=(lambda k: lambda f: f[k] / 10)(f"z{l}"),
        cont_levels={500: lv(480, 600, 6), 700: lv(240, 330, 3), 850: lv(105, 165, 3)}[l], wind=(f"u{l}", f"v{l}"), extend="max") for l in (500, 700, 850)],
    P("jet250", "Upper Air · 250 mb", "250 mb Wind Speed", "kt", ["u250", "v250"], lambda f: np.hypot(f["u250"], f["v250"]) * 1.94384, lv(30, 230, 10), ramp(JET, lv(30, 230, 10)), wind=("u250", "v250"), extend="max"),
    P("mslp_anom", "Surface · Pressure & Wind", "Mean Sea Level Pressure Anomaly", "hPa", ["msl"], None, a_p, a_p_cm, contour=lambda f: f["msl"] / 100, cont_levels=lv(940, 1080, 4), anom=("msl", lambda f, c: (f["msl"] - c) / 100)),
]
PBYID = {p["id"]: p for p in PARAMS}
# ---- Severe weather (spring storms) and more winter maps
SHEAR = [(20, "#e8f3fb"), (30, "#9ccbeb"), (40, "#4f9ad6"), (50, "#f2d44a"), (60, "#f29a3a"), (70, "#d93a2a"), (80, "#9c1b6e"), (100, "#5a1b8a")]
SRH = [(25, "#eef6e8"), (100, "#b8e0a0"), (150, "#6fc35a"), (200, "#f2e04a"), (300, "#f29a3a"), (400, "#d93a2a"), (600, "#9c1b6e"), (800, "#5a1b8a")]
def _stp(f):
    """Significant Tornado Parameter (fixed layer): surface CAPE, the cloud-base height estimated from the
    temperature/dew point spread, 0-1 km storm-relative helicity and 0-6 km bulk shear. Above 1 favours significant tornadoes."""
    lcl = 125 * (f["t2m"] - f["d2m"])
    shr = np.hypot(f["ushr6"], f["vshr6"])
    return (f["cape"].clip(0) / 1500) * ((2000 - lcl) / 1000).clip(0, 1) * (f["hlcy1"].clip(0) / 150) * ((shr >= 12.5) * (shr / 20).clip(0, 1.5))
def _wchill(f):
    T = K2F(f["t2m"]); V = np.hypot(f["u10"], f["v10"]) * 2.23694
    W = 35.74 + 0.6215 * T - 35.75 * V ** 0.16 + 0.4275 * T * V ** 0.16
    return np.where((T <= 50) & (V > 3), W, T)
_SH_LV, _SRH_LV, _SRH1_LV = [20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 100], [50, 100, 150, 200, 250, 300, 400, 500, 600, 800], [25, 50, 75, 100, 150, 200, 250, 300, 400, 500]
_STP_LV, _UH_LV, _HAIL_LV = [0.5, 1, 2, 3, 4, 6, 8, 10], [25, 50, 75, 100, 150, 200, 300, 400], [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3]
# Severe scales: pale until the number that matters (tornado parameter 1, rotating storm 75, 1 inch hail), then yellow, orange, red, dark red, purple
STP_C = ["#dcdcdc", "#ffe14a", "#f9a12b", "#ee6f1e", "#d92420", "#8c0f1c", "#9a4fd6", "#5a1b8a"]
UH_C = ["#eceff2", "#d3d9df", "#ffe14a", "#f9942b", "#d92420", "#8c0f1c", "#9a4fd6", "#5a1b8a"]
HAIL_C = ["#f0f0f0", "#e0e0e0", "#cecece", "#ffe75e", "#fdd02e", "#f9a12b", "#ee7420", "#d92420", "#a81220", "#8a35c0"]
PARAMS += [
    P("ceil", "Surface · Clouds", "Cloud Ceiling", "ft above ground", ["ceil"], lambda f: np.where(f["ceil"] < 10000, f["ceil"], np.nan), [0, 200, 500, 1000, 2000, 3000, 5000, 7500, 10000], ListedColormap(["#5a1b8a", "#c0147c", "#d92420", "#f28c28", "#f7d84a", "#8fcf7a", "#6cb4de", "#c5dcee"]), extend="neither"),
    P("vis", "Surface · Clouds", "Visibility", "mi", ["vis"], lambda f: np.where(f["vis"] < 7, f["vis"], np.nan), [0, 0.25, 0.5, 1, 2, 3, 5, 7], ListedColormap(["#5a1b8a", "#c0147c", "#d92420", "#f28c28", "#f7d84a", "#8fcf7a", "#c5dcee"]), extend="neither"),
    P("shear6", "Surface · Convection", "0–6 km Bulk Shear", "kt", ["ushr6", "vshr6"], lambda f: np.hypot(f["ushr6"], f["vshr6"]) * 1.94384, _SH_LV, ramp(SHEAR, _SH_LV), wind=("ushr6", "vshr6"), extend="max"),
    P("srh3", "Surface · Convection", "0–3 km Storm-Relative Helicity", "m²/s²", ["hlcy3"], lambda f: f["hlcy3"].clip(0), _SRH_LV, ramp(SRH, _SRH_LV), extend="max"),
    P("srh1", "Surface · Convection", "0–1 km Storm-Relative Helicity", "m²/s²", ["hlcy1"], lambda f: f["hlcy1"].clip(0), _SRH1_LV, ramp(SRH, _SRH1_LV), extend="max"),
    P("stp", "Surface · Convection", "Significant Tornado Parameter", "", ["cape", "hlcy1", "ushr6", "vshr6", "t2m", "d2m"], _stp, _STP_LV, exact(STP_C), extend="max"),
    P("uh", "Surface · Convection", "2\u20135 km Updraft Helicity (1 hr max)", "m²/s²", ["uh"], lambda f: f["uh"], _UH_LV, exact(UH_C), extend="max"),
    P("hail", "Surface · Convection", "Maximum Hail Diameter (1 hr max)", "in", ["hail"], lambda f: f["hail"] * 39.37, _HAIL_LV, exact(HAIL_C), extend="max"),
    P("wchill", "Surface · Winter", "Wind Chill", "°F", ["t2m", "u10", "v10"], _wchill, T_LV, ramp(TEMP_F, T_LV), labels=True),
    P("snod_chg", "Surface · Winter", "Snow Depth Change", "in", ["snod_chg"], lambda f: f["snod_chg"], SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("tmax24", "Surface · Temperature", "24 hr Maximum Temperature", "°F", ["tmax24"], lambda f: f["tmax24"], T_LV, ramp(TEMP_F, T_LV), na=True),
    P("tmin24", "Surface · Temperature", "24 hr Minimum Temperature", "°F", ["tmin24"], lambda f: f["tmin24"], T_LV, ramp(TEMP_F, T_LV), na=True),
]
# ---- Waves (GFS-Wave), short-range ensemble chances (REFS) and the hurricane model's wind map (HAFS)
WAVE_LV = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 25, 30, 35, 40, 50]
WAVE_C = [(1, "#e3f1fa"), (2, "#a9d6f2"), (4, "#4fa3e0"), (6, "#3fbf7a"), (9, "#f2e04a"), (12, "#f2a03a"), (16, "#e0402a"), (20, "#a0141c"), (30, "#c46bd0"), (50, "#f2e8ff")]
WPER_LV = lv(2, 24, 1)
WPER_C = [(2, "#f5f7fa"), (5, "#b9e0f2"), (8, "#4fc3a0"), (11, "#b6d94a"), (14, "#f2c230"), (17, "#ee6a2a"), (20, "#c4161c"), (24, "#7a1b8a")]
CH_SEV = [(10, "#fde8d8"), (30, "#f7b27a"), (50, "#ee6a2a"), (70, "#d62a22"), (90, "#a0146e"), (100, "#6a1b9a")]
CH_LTG = [(10, "#fff7c2"), (30, "#ffe04a"), (50, "#f7a12b"), (70, "#e8501e"), (90, "#b0186e"), (100, "#6a1b9a")]
CH_WIND = [(10, "#e3f4e8"), (30, "#8fd6b0"), (50, "#2aa89a"), (70, "#2d78d0"), (90, "#5a3fc4"), (100, "#c46bd0")]
CH_COLD = [(10, "#eaf3fb"), (30, "#b6d6f2"), (50, "#6fa8e6"), (70, "#3a6fd0"), (90, "#3a3fb0"), (100, "#6a2ab0")]
# 10 m wind in knots, one colour per band: below tropical-storm force, tropical storm (34-63 kt), then hurricane categories 1 to 5
TC_LV = [15, 20, 25, 30, 34, 40, 50, 64, 83, 96, 113, 137, 160]
TC_C = ["#d6ecf7", "#a9d6ee", "#8fd0b0", "#5bb85b", "#f2e04a", "#f2c230", "#f29a3a", "#ee6a2a", "#d62a22", "#a0141c", "#c4307a", "#8a2ab0"]
_PR_LV = lv(10, 100, 10)
PARAMS += [
    P("wave_h", "Marine · Waves", "Significant Wave Height • 10 m Wind", "ft", ["htsgw", "u10", "v10"], lambda f: f["htsgw"] * 3.28084, WAVE_LV, ramp(WAVE_C, WAVE_LV), wind=("u10", "v10"), extend="max"),
    P("wave_p", "Marine · Waves", "Peak Wave Period", "s", ["perpw"], lambda f: f["perpw"], WPER_LV, ramp(WPER_C, WPER_LV), extend="max"),
    P("swell_h", "Marine · Waves", "Primary Swell Height", "ft", ["swell1"], lambda f: f["swell1"] * 3.28084, WAVE_LV, ramp(WAVE_C, WAVE_LV), extend="max"),
    P("tcwind", "Tropical · Storm", "10 m Wind • Sea Level Pressure", "kt", ["u10", "v10", "msl"], lambda f: np.hypot(f["u10"], f["v10"]) * 1.94384, TC_LV, ListedColormap(TC_C),
      contour=lambda f: f["msl"] / 100, cont_levels=lv(880, 1040, 4), wind=("u10", "v10"), extend="max"),
    *[P(pid, "Ensemble · Probabilities", lab, "%", [pid], (lambda k: lambda f: f[k] * 100)(pid), _PR_LV, ramp(rp, _PR_LV), extend="max")
      for pid, lab, rp in (("pr_refc40", "Probability of Reflectivity ≥ 40 dBZ (Heavy Rain or Storms)", CH_SEV), ("pr_uh75", "Probability of Rotating Storms (Updraft Helicity ≥ 75)", CH_SEV),
                           ("pr_ltng", "Probability of Lightning", CH_LTG), ("pr_wind35", "Probability of 10 m Wind ≥ 35 mph", CH_WIND),
                           ("pr_q6", 'Probability of Precipitation ≥ 0.5" in 6 hr', CH_RAIN), ("pr_q24", 'Probability of Precipitation ≥ 1" in 24 hr', CH_RAIN),
                           ("pr_s6", 'Probability of Snowfall ≥ 1" in 6 hr', CH_SNOW), ("pr_s24", 'Probability of Snowfall ≥ 3" in 24 hr', CH_SNOW),
                           ("pr_s24b", 'Probability of Snowfall ≥ 6" in 24 hr', CH_SNOW), ("pr_frz", "Probability of Freezing (2 m Temperature ≤ 32°F)", CH_COLD))],
]
# Newest run minus the run before it (scripts/change.py). The Models page opens these from the Trend button, not the product list.
_BIG = ["conus", "east", "central", "scentral", "seast", "neast", "ncentral"]
def _chg_cmap(neg, pos): return ListedColormap(neg[::-1] + ["#ffffff"] + pos)
CHG_SNOW = [-12, -8, -6, -4, -3, -2, -1, -.5, .5, 1, 2, 3, 4, 6, 8, 12]
CHG_QPF = [-4, -3, -2, -1, -.75, -.5, -.25, -.1, .1, .25, .5, .75, 1, 2, 3, 4]
CHG_Z5 = [-24, -18, -12, -9, -6, -4, -2, -1, 1, 2, 4, 6, 9, 12, 18, 24]
CHG_P = [-20, -16, -12, -8, -6, -4, -2, -1, 1, 2, 4, 6, 8, 12, 16, 20]
CHG_T = [-30, -20, -15, -10, -7, -4, -2, -1, 1, 2, 4, 7, 10, 15, 20, 30]
_LESS = ["#fde3c8", "#fbc48d", "#f59b4c", "#e87421", "#c9500f", "#973608", "#662205"]
_LOWER = ["#d9e8f7", "#b0d0ee", "#7fb1e2", "#4f8fd2", "#2c6bb8", "#1a4a8f", "#10306a"]
_HIGHER = ["#fbe0d6", "#f6b9a4", "#ec8a70", "#db5a45", "#bd3029", "#8f1720", "#5f0c18"]
_CHG = "Change Since Last Run"
PARAMS += [
    dict(P("d_snow_tot", _CHG, "Snowfall Change Since Last Run", "in", ["d_snow_tot"], lambda f: f["d_snow_tot"] / 2.54, CHG_SNOW, _chg_cmap(_LESS, ["#d4e6f8", "#a5cdf0", "#6face4", "#3f86d3", "#2262b4", "#164489", "#0e2a5c"])), only=_BIG),
    dict(P("d_qpf_tot", _CHG, "Precipitation Change Since Last Run", "in", ["d_qpf_tot"], lambda f: f["d_qpf_tot"] / 25.4, CHG_QPF, _chg_cmap(["#f3e6cf", "#e3c998", "#cda35f", "#ae7a35", "#8a5a1f", "#643d11", "#432608"], ["#d8f0d4", "#a9dca4", "#70c070", "#3a9f4a", "#1c7d35", "#0c5a26", "#053a18"])), only=_BIG),
    dict(P("d_z500", _CHG, "500 mb Height Change Since Last Run", "dam", ["d_z500", "n_z500"], lambda f: f["d_z500"] / 10, CHG_Z5, _chg_cmap(_LOWER, _HIGHER), contour=lambda f: f["n_z500"] / 10, cont_levels=lv(480, 600, 6)), only=["conus"]),
    dict(P("d_msl", _CHG, "Pressure Change Since Last Run", "hPa", ["d_msl", "n_msl"], lambda f: f["d_msl"] / 100, CHG_P, _chg_cmap(["#e7defa", "#cbb8f1", "#aa8de4", "#8762d2", "#673fb8", "#4a2592", "#301366"], ["#d6efe9", "#a6dbd0", "#6dc2b1", "#3aa390", "#1c8171", "#0c5f54", "#043f38"]), contour=lambda f: f["n_msl"] / 100, cont_levels=lv(940, 1080, 4)), only=["conus"]),
    dict(P("d_t2m", _CHG, "Temperature Change Since Last Run", "°F", ["d_t2m"], lambda f: f["d_t2m"] * 1.8, CHG_T, _chg_cmap(_LOWER, _HIGHER)), only=["conus"]),
]
# Averages over the next 5, 7 and 10 days against normal, daily highs and lows (NBM), smoke (HRRR) and the monthly outlook (CFSv2)
AVG_DAYS = {"t2m_a5": 5, "t2m_a7": 7, "t2m_a10": 10}
AVG_MODELS = {"gfs", "ifs", "aifs", "aigfs", "gdps", "gefs"}
def _span(run, f, n):
    a, b = run + dt.timedelta(hours=f - 24 * n), run + dt.timedelta(hours=f)
    return f"{a:%b} {a.day} to {b:%b} {b.day}"
a_m, a_m_cm = anom_cmap(10, 1)
SMK_LV = [4, 9, 20, 35.5, 55.5, 90, 125.5, 225.5, 400]          # micrograms per cubic meter; 9, 35.5, 55.5, 125.5 and 225.5 are the EPA's air-quality steps
SMK_C = ["#dfe7ea", "#c9d3d8", "#f7e08a", "#f4b53f", "#ee7d2c", "#d8382b", "#8f3f97", "#5f1330", "#2e0716"]
SMC_LV = [4, 10, 20, 40, 70, 110, 160, 250, 400]
PARAMS += [
    *[dict(P(k, "Surface · Temperature", f"{n} Day Average Temperature vs Normal", "°F", [k], (lambda k: lambda f: f[k])(k), a_t, a_t_cm), only=["na", "conus"], when=(lambda n: lambda run, f: _span(run, f, n))(n))
      for k, n in AVG_DAYS.items()],
    dict(P("hiday", "Surface · Temperature", "Daily High", "°F", ["dmax"], lambda f: K2F(f["dmax"]), T_LV, ramp(TEMP_F, T_LV), labels=True), when=lambda run, f: f"{run + dt.timedelta(hours=f - 12):%A, %b %-d}"),
    dict(P("loday", "Surface · Temperature", "Nightly Low", "°F", ["dmin"], lambda f: K2F(f["dmin"]), T_LV, ramp(TEMP_F, T_LV), labels=True), when=lambda run, f: f"{run + dt.timedelta(hours=f):%A} morning, {run + dt.timedelta(hours=f):%b %-d}"),
    dict(P("smoke", "Surface · Air Quality", "Smoke Near the Ground", "µg/m³", ["smoke"], lambda f: np.where(f["smoke"] * 1e9 >= SMK_LV[0], f["smoke"] * 1e9, np.nan), SMK_LV, exact(SMK_C), extend="max"), only=_BIG, plainmap=True),
    dict(P("smoke_col", "Surface · Air Quality", "Smoke in the Whole Sky", "mg/m²", ["smoke_col"], lambda f: np.where(f["smoke_col"] * 1e6 >= SMC_LV[0], f["smoke_col"] * 1e6, np.nan), SMC_LV, exact(SMK_C), extend="max"), only=["conus"], plainmap=True),
    dict(P("t2m_mon", "Surface · Temperature", "Monthly Average Temperature vs Recent Years", "°F", ["t2m_mon"], lambda f: f["t2m_mon"] * 1.8, a_m, a_m_cm), only=["na", "conus"]),
]
# Simulated infrared satellite: gray where the cloud tops are warm, colour only for the high, cold ones
IR_STOPS = [(-90, "#ffffff"), (-80, "#c04ad0"), (-75, "#5a0f6e"), (-70, "#1a0a0a"), (-65, "#a01018"), (-60, "#ee3020"), (-55, "#ff9a20"), (-50, "#ffe838"),
            (-45, "#46d060"), (-40, "#1c8fd6"), (-35, "#123f9c"), (-32, "#b9c4cf"), (-31.99, "#e4e8ec"), (0, "#747a80"), (25, "#1f2226"), (40, "#08090a")]
IR_LV = lv(-90, 40, 1)
PARAMS.append(dict(P("simir", "Surface · Clouds & Satellite", "Simulated Satellite (Infrared)", "°C", ["sbt"], lambda f: f["sbt"] - 273.15, IR_LV, ramp(IR_STOPS, IR_LV)), only=["na"] + _BIG))

# ---- "More maps" (Dec 25 2026): forecaster maps from Tropical Tidbits / WeatherBell that the site lacked. They are drawn only by the
# companion models gfsplus / ifsplus (classes GFSPlus / IFSPlus), which GitHub starts only after the GFS / Euro run itself is complete
# on the site, so they never slow the main maps down. Other models never get them (model_params checks S.extras).
def _heat_index(f):
    """NWS heat index (Rothfusz regression with the NWS adjustments), in °F; the plain temperature below 80°F."""
    T = K2F(f["t2m"]); Td = f["d2m"] - 273.15; Tc = f["t2m"] - 273.15
    RH = np.clip(100 * np.exp(17.625 * Td / (243.04 + Td)) / np.exp(17.625 * Tc / (243.04 + Tc)), 0, 100)
    simple = 0.5 * (T + 61 + (T - 68) * 1.2 + RH * 0.094)
    HI = (-42.379 + 2.04901523 * T + 10.14333127 * RH - .22475541 * T * RH - .00683783 * T * T - .05481717 * RH * RH
          + .00122874 * T * T * RH + .00085282 * T * RH * RH - .00000199 * T * T * RH * RH)
    HI = np.where((RH < 13) & (T >= 80) & (T <= 112), HI - ((13 - RH) / 4) * np.sqrt(np.clip((17 - np.abs(T - 95)) / 17, 0, None)), HI)
    HI = np.where((RH > 85) & (T >= 80) & (T <= 87), HI + ((RH - 85) / 10) * ((87 - T) / 5), HI)
    HI = np.where((simple + T) / 2 >= 80, HI, simple)
    return np.where(T >= 80, np.maximum(HI, T), T)
def _scp(f):
    """Supercell composite parameter, fixed-layer version: most-unstable CAPE, 0-3 km storm-relative helicity and the
    10 m to 500 mb wind difference standing in for the effective-layer values. Above 1 favours supercells."""
    shr = np.hypot(f["u500"] - f["u10"], f["v500"] - f["v10"])
    sh = np.where(shr < 10, 0, np.clip(shr / 20, 0, 1))
    return (f["mucape"].clip(0) / 1000) * (f["hlcy3"].clip(0) / 50) * sh
def _lapse(f):
    """700-500 mb lapse rate, °C per km."""
    dz = np.maximum((f["z500"] - f["z700"]) / 1000, 0.5)
    return (f["t700"] - f["t500"]) / dz
TADV_LV = [-4, -3, -2, -1.5, -1, -.75, -.5, -.25, .25, .5, .75, 1, 1.5, 2, 3, 4]
PWA_LV = [-1.5, -1.2, -.9, -.6, -.45, -.3, -.2, -.1, .1, .2, .3, .45, .6, .9, 1.2, 1.5]
FGEN_LV = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15]
FGEN_C = ["#e3eefa", "#b8d4f2", "#86b4e6", "#5a8fd8", "#f2e04a", "#f5b03a", "#ee6a2a", "#d62a22", "#a0141c", "#7a1b8a"]
LAPSE_LV = [5.5, 6, 6.5, 7, 7.5, 8, 8.5, 9, 9.5]
LAPSE_C = ["#eceff2", "#d3d9df", "#b9c2cc", "#ffe14a", "#f9a12b", "#ee6f1e", "#d92420", "#8c0f1c", "#9a4fd6"]
RH_LV = [50, 60, 70, 80, 90, 95]
RH_C = ["#e4f3dc", "#b5e0a0", "#7cc56a", "#3fa046", "#1f7a3a", "#0c5a26"]
SCP_LV = [1, 2, 4, 6, 8, 10, 15, 20]
CIN_LV = [10, 25, 50, 75, 100, 150, 200, 300]
CIN_C = ["#e4eef8", "#bcd6ee", "#8db8e0", "#5b93cc", "#3a6db0", "#5a4aa8", "#7a3a98", "#4a1a60"]
_CAPE_LV = [50, 100, 250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6500]
_DRYW = ["#f3e6cf", "#e3c998", "#cda35f", "#ae7a35", "#8a5a1f", "#643d11", "#432608"]
_WETW = ["#d8f0d4", "#a9dca4", "#70c070", "#3a9f4a", "#1c7d35", "#0c5a26", "#053a18"]
EXTRA_PARAMS = [
    P("tadv850", "Upper Air · 850 mb", "850 mb Temperature Advection, Height & Wind", "°C/hr", ["tadv850", "z850", "u850", "v850"], lambda f: f["tadv850"] * 3600,
      TADV_LV, _chg_cmap(_LOWER, _HIGHER), contour=lambda f: f["z850"] / 10, cont_levels=lv(108, 180, 3), wind=("u850", "v850")),
    P("fgen700", "Upper Air · 700 mb", "700 mb Frontogenesis & Height (Snow Banding)", "K/100 km/3 hr", ["fgen700", "z700"], lambda f: f["fgen700"] * 1e5 * 10800,
      FGEN_LV, exact(FGEN_C), contour=lambda f: f["z700"] / 10, cont_levels=lv(240, 330, 3), extend="max"),
    P("rhmid", "Upper Air · Moisture", "700–300 mb Mean Relative Humidity & 500 mb Height", "%", ["r700", "r500", "r300", "z500"], lambda f: (f["r700"] + f["r500"] + f["r300"]) / 3,
      RH_LV, exact(RH_C), contour=lambda f: f["z500"] / 10, cont_levels=lv(480, 600, 6), extend="max"),
    P("pwat_anom", "Surface · Moisture", "Precipitable Water Anomaly", "in", ["pwat"], None, PWA_LV, _chg_cmap(_DRYW, _WETW), anom=("pwat", lambda f, c: (f["pwat"] - c) / 25.4)),
    P("heatidx", "Surface · Temperature", "Heat Index", "°F", ["t2m", "d2m"], _heat_index, T_LV, ramp(TEMP_F, T_LV), labels=True),
    P("lapse75", "Surface · Convection", "700–500 mb Lapse Rate & 500 mb Height", "°C/km", ["t700", "t500", "z700", "z500"], _lapse, LAPSE_LV, exact(LAPSE_C),
      contour=lambda f: f["z500"] / 10, cont_levels=lv(480, 600, 6), extend="max"),
    P("mlcape", "Surface · Convection", "Mixed-Layer CAPE (lowest 90 mb)", "J/kg", ["mlcape"], lambda f: f["mlcape"], _CAPE_LV, ramp(CAPE, _CAPE_LV), extend="max"),
    P("mucape", "Surface · Convection", "Most-Unstable CAPE", "J/kg", ["mucape"], lambda f: f["mucape"], _CAPE_LV, ramp(CAPE, _CAPE_LV), extend="max"),
    P("scp", "Surface · Convection", "Supercell Composite Parameter", "", ["mucape", "hlcy3", "u500", "v500", "u10", "v10"], _scp, SCP_LV, exact(STP_C), extend="max"),
    P("cin", "Surface · Convection", "Convective Inhibition (the Cap)", "J/kg", ["cin"], lambda f: np.where(f["cin"] < -5, -f["cin"], np.nan), CIN_LV, exact(CIN_C), extend="max"),
    P("snow_own", "Surface · Winter", "Total Snowfall (Model's Own Ratio)", "in", ["asnow_tot"], lambda f: f["asnow_tot"] * 39.37, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
]
EXTRA_IDS = {p["id"] for p in EXTRA_PARAMS}
PARAMS += EXTRA_PARAMS
# ---- Maps our own 16-day run works out from numbers it already has (scripts/blend/derive.py). Each needs a field only that run supplies.
RH2_LV, THE_LV, SD_LV, Z12_LV = lv(0, 100, 10), lv(250, 366, 4), [-5, -4, -3, -2.5, -2, -1.5, -1, -.5, .5, 1, 1.5, 2, 2.5, 3, 4, 5], [-30, -24, -18, -12, -9, -6, -3, -1, 1, 3, 6, 9, 12, 18, 24, 30]
WSP_LV, LCL_LV, FOS_LV = [15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80], [500, 1000, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 8000, 10000], lv(10, 80, 10)
_COOL, _WARM = ["#dbe9f6", "#b5d3ec", "#82b6de", "#4f93cb", "#2a6db3", "#164a8c", "#0b2c5e"], ["#f9ddd2", "#f4b9a3", "#ea8c72", "#d95b4a", "#b92f2f", "#8a1420", "#560610"]
CW_PARAMS = [
    P("rh2", "Surface · Moisture", "2 m Relative Humidity", "%", ["hum2"], lambda f: f["hum2"], RH2_LV, exact(["#7a4a1c", "#a06a30", "#c89a5c", "#e6c998", "#f5ecd6", "#e0f0d8", "#a9d99a", "#5fb562", "#2a8a48", "#0f5a36", "#0f5a36"]), extend="neither"),
    P("the2", "Surface · Moisture", "2 m Theta-E & Wind", "K", ["the2"], lambda f: f["the2"], THE_LV,
      ramp([(250, "#5a2a8a"), (270, "#2f6fd0"), (290, "#9cd3ea"), (305, "#e8f3dc"), (320, "#9fd67f"), (335, "#f2d43a"), (350, "#e8501e"), (366, "#8a0f4a")], THE_LV)),
    P("wetb", "Surface · Temperature", "2 m Wet-Bulb Temperature", "°F", ["wetb"], lambda f: K2F(f["wetb"]), T_LV, ramp(TEMP_F, T_LV), labels=True),
    P("feels", "Surface · Temperature", "Feels Like Temperature", "°F", ["feels"], lambda f: K2F(f["feels"]), T_LV, ramp(TEMP_F, T_LV), labels=True),
    P("tchg24", "Surface · Temperature", "24 hr Temperature Change", "°F", ["tchg24"], lambda f: f["tchg24"] * 1.8, a_t, a_t_cm),
    P("qpf12", "Surface · Precipitation", "12 hr Precipitation", "in", ["qpf12"], lambda f: f["qpf12"] / 25.4, QPF_LV, ListedColormap(QPF_C), extend="max", na=True),
    P("snow12", "Surface · Winter", "12 hr Snowfall (10:1)", "in", ["snow12"], lambda f: f["snow12"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("snow_kuch24", "Surface · Winter", "24 hr Snowfall (Kuchera)", "in", ["snow_kuch24"], lambda f: f["snow_kuch24"] / 25.4 * 10, SNOW_LV, SNOW_CM, extend="max", na=True, labels="amt"),
    P("lclh", "Surface · Convection", "Cloud Base for Storms (LCL Height)", "ft", ["lclh"], lambda f: f["lclh"] * 3.28084, LCL_LV, ramp([(500, "#1c7d35"), (1500, "#9ad88a"), (3000, "#f2e04a"), (5000, "#f29a3a"), (10000, "#8a5a1f")], LCL_LV), extend="max"),
    P("fosb", "Surface · Fire Weather", "Fosberg Fire Weather Index", "", ["fosb"], lambda f: f["fosb"], FOS_LV, ramp([(10, "#eef6e8"), (30, "#f2e04a"), (50, "#ee6a2a"), (70, "#a0141c"), (80, "#5a1b8a")], FOS_LV), extend="max"),
    P("z12", "Upper Air · 500 mb", "500 mb Height Change, 12 hr", "dam", ["z12", "z500"], lambda f: f["z12"] / 10, Z12_LV, _chg_cmap(_COOL, _WARM)),
    P("z500_sd", "Upper Air · 500 mb", "500 mb Height, How Unusual", "SD", ["z500", "sd_z500"], None, SD_LV, _chg_cmap(_COOL, _WARM), anom=("z500", lambda f, c: (f["z500"] - c) / f["sd_z500"])),
    P("mslp_sd", "Surface · Pressure & Wind", "Sea Level Pressure, How Unusual", "SD", ["msl", "sd_msl"], None, SD_LV, _chg_cmap(_COOL, _WARM), anom=("msl", lambda f, c: (f["msl"] - c) / f["sd_msl"])),
    P("pwat_sd", "Surface · Moisture", "Precipitable Water, How Unusual", "SD", ["pwat", "sd_pwat"], None, SD_LV, _chg_cmap(_DRYW, _WETW), anom=("pwat", lambda f, c: (f["pwat"] - c) / f["sd_pwat"])),
    *(P(f"wind{l}", f"Upper Air · {l} mb", f"{l} mb Wind & Height", "kt", [f"wind{l}", f"u{l}", f"v{l}", f"z{l}"], (lambda l: lambda f: np.hypot(f[f"u{l}"], f[f"v{l}"]) * 1.94384)(l), LV_, ramp(C_, LV_), extend="max")
      for l, LV_, C_ in ((500, [20, 30, 40, 50, 60, 70, 80, 90, 100, 120, 140, 160, 180], JET), *((l, WSP_LV, [(15, "#e8f3fb"), (25, "#9ccbeb"), (35, "#4f9ad6"), (45, "#f2d44a"), (55, "#ee6a2a"), (70, "#a0141c"), (80, "#5a1b8a")]) for l in (700, 850)))),
]
PARAMS += CW_PARAMS
PBYID.update({p["id"]: p for p in PARAMS})
POPULAR = {"ice_tot", "t2m_a7", "hiday", "loday", "smoke", "t2m_mon", "simir", "wave_h", "tcwind", "pr_refc40", "pr_s24", "stp", "uh", "snod_chg", "wchill", "ps3", "pq1", "ph1", "ph2", "refc", "precip1", "t2m", "t2m_anom", "mslp", "precip6", "ptype", "ptype_d", "qpf_tot", "snow_ai", "snow_tot", "snow_kuch", "z500", "z500_anom", "t850_anom", "jet250"}

# ----------------------------------------------------------------------------- regions
BASE_REGIONS = {
    "na":    dict(label="North America", group="Global & Continental", ext=[-165, -50, 10, 75], proj="lcc", size=(10.4, 7.6)),
    "conus": dict(label="CONUS", group="Global & Continental", ext=[-125.5, -66, 23, 50.5], proj="lcc", size=(10.4, 7.2)),
    "nh":    dict(label="Northern Hemisphere", group="Global & Continental", ext=None, proj="polar", size=(9.4, 9.6)),
}
US_REGIONS = {  # id: (label, [west, east, south, north]) -- East Coast and central US
    "central": ("Central", [-105, -85, 30, 45.5]),
    "dakotas": ("Dakotas - North and South", [-105.5, -95.5, 42, 49.5]),
    "deepsouth": ("Deep South", [-95.5, -80.5, 28.5, 36.8]),
    "east": ("East", [-92, -66.5, 29.5, 47.6]),
    "glakes": ("Great Lakes", [-93, -74, 40, 49.5]),
    "ilin": ("Illinois and Indiana", [-92, -84, 36.8, 42.8]),
    "ilmo": ("Illinois/St. Louis/Missouri", [-96, -87, 35.8, 42.6]),
    "midatl": ("Mid Atlantic", [-83, -72, 35.8, 42.5]),
    "newengland": ("New England", [-74.5, -66.5, 40.5, 47.6]),
    "ncentral": ("North Central", [-104, -86, 39, 49.5]),
    "neast": ("North East", [-81, -66.5, 39.5, 47.6]),
    "nplains": ("North Plains", [-108, -94, 40, 49.5]),
    "carolinas": ("North and South Carolina", [-85, -75, 31.8, 36.8]),
    "ohvalley": ("Ohio Valley", [-91, -79, 35.5, 42.5]),
    "shenandoah": ("Shenandoah", [-81, -76.3, 37, 40.2]),
    "scentral": ("South Central", [-104, -88, 26, 37.5]),
    "seast": ("South East", [-90, -75, 24.5, 37]),
    "sapps": ("Southern Appalachians", [-87, -79, 33.5, 38.5]),
    "umidwest": ("Upper Midwest", [-98, -84, 41.5, 49.5]),
    "ak": ("Alaska", [-170, -130, 53, 72]), "hi": ("Hawaii", [-161, -154, 18.5, 22.5]),
}
# Since Dec 29 2026 the map on the Models page zooms to any place, so these pictures are no longer drawn: 14 small areas, 48 states
# (Alaska and Hawaii stay) and 12 cities. True brings them all back.
CLOSE_UPS = False
SMALL_AREAS = {"dakotas", "deepsouth", "ilin", "ilmo", "midatl", "newengland", "ncentral", "nplains", "carolinas", "ohvalley", "shenandoah", "scentral", "sapps", "umidwest"}
if not CLOSE_UPS: US_REGIONS = {k: v for k, v in US_REGIONS.items() if k not in SMALL_AREAS}
REGION_PARAMS = ["snow_hi24", "ps3_24", "ps6_24", "ps12_24", "pfz_24", "ppl_24", "d_snow_tot", "d_qpf_tot", "simir", "ps1", "ps3", "ps6", "pq05", "pq1", "ph1", "ph2", "refc", "precip1", "t2m", "t2m_anom", "mslp", "precip6", "ptype", "ptype_d", "wind10", "z500_anom", "qpf_tot", "snow_ai", "snow_tot", "snow_kuch", "frzr_tot",
                 "stp", "uh", "wchill", "snod_chg", "hiday", "loday", "smoke", "vort500", "wave_h", "wave_p", "swell_h", "pr_refc40", "pr_uh75", "pr_wind35", "pr_q24", "pr_s24"]; REGION_MAXH = 999
STATE_PARAMS = ["t2m", "t2m_anom", "precip6", "ptype", "wind10", "qpf_tot", "snow_ai", "snow_tot"]; STATE_MAXH = 999
CITY_PARAMS = ["snow_tot", "ptype", "t2m"]; CITY_MODELS = ("hrrr",)      # city close-ups: only the 3 km HRRR has the detail for them
STATE_SHORT = {}   # (frames now live on R2 in bundles, so states get every product to the end of the run)
STATE_OVERRIDE = {"ak": [-170, -130, 53, 72], "hi": [-161, -154, 18.5, 22.5]}
REGIONS = dict(BASE_REGIONS)

# Europe: its own set of maps, drawn only by scripts/europe.py (CWX_AREA=eu), which works after the US maps of a run are done.
# Everything else (site build, server, fast lanes) never sees these regions.
AREA = os.environ.get("CWX_AREA", "")
# Areas that only the interactive map has (scripts/areas.py): no pictures are drawn, only the numbers are written (grids.py). "ak" is Alaska and Hawaii, "wd" the rest of the world.
NUMBERS = AREA in ("ak", "wd") or os.environ.get("CWX_NUMBERS") == "1"
# Since Jan 1, 2027 no map is drawn as a finished picture: every map on the site is the interactive one, made in the visitor's browser from
# the numbers. CWX_PICTURES=1 (or True here) draws the pictures too, as before; the site then needs its old viewer back (site/app.js, mapx.js).
PICTURES = os.environ.get("CWX_PICTURES") == "1"
EU_PARAMS = ["t2m", "t2m_anom", "wchill", "mslp", "wind10", "gust", "precip6", "ptype", "ptype_d", "qpf_tot", "snow_tot", "snow_kuch", "frzr_tot", "snod_chg", "cloud", "cape", "z500_anom", "vort500", "t925", "t850"]
EU_REGIONS = {  # id: (label, [west, east, south, north], size). The view is widened until it fills the picture.
    "eu": ("Europe", [-13, 41, 34.5, 70.5], (10.4, 8.6)),
    "eu_uk": ("UK and Ireland", [-11, 2.5, 49.4, 60.6], (8.4, 8.6)),
    "eu_west": ("France and Benelux", [-6, 10, 41.8, 53.8], (9, 8.4)),
    "eu_iberia": ("Spain and Portugal", [-10.5, 5, 35.5, 44.2], (9, 7)),
    "eu_central": ("Germany, Alps and Central Europe", [4.5, 23.5, 44.7, 55.3], (9, 7.2)),
    "eu_nordic": ("Nordic Countries", [4, 31.5, 54.3, 71], (8.4, 8.6)),
    "eu_italy": ("Italy and the Adriatic", [6, 20.5, 36.2, 47.3], (8.4, 8.4)),
    "eu_balkans": ("Greece, Balkans and Turkey", [15, 44, 34.7, 48.2], (9.6, 6.6)),
    "eu_east": ("Eastern Europe and Baltics", [14, 41.5, 44.2, 60.2], (9, 7.8)),
}
_EU = {}
def eu_regions():
    if not _EU:
        import cartopy.crs as ccrs
        pc = ccrs.PlateCarree()
        for k, (lab, (w, e, s, n), size) in EU_REGIONS.items():
            R = dict(label=lab, group="Europe", proj="eu", clon=(w + e) / 2, size=size, params=None if k == "eu" else EU_PARAMS, maxh=999, big=k == "eu"); proj = _proj(R)
            t = np.linspace(0, 1, 60); q = proj.transform_points(pc, np.concatenate([w + (e - w) * t] * 2 + [0 * t + w, 0 * t + e]), np.concatenate([0 * t + s, 0 * t + n] + [s + (n - s) * t] * 2))
            (x0, y0), (x1, y1) = q[:, :2].min(0), q[:, :2].max(0); want = size[0] * .976 / (size[1] * .815)        # the shape of the picture's map area
            gx, gy = max(0, (y1 - y0) * want - (x1 - x0)) / 2, max(0, (x1 - x0) / want - (y1 - y0)) / 2; x0 -= gx; x1 += gx; y0 -= gy; y1 += gy
            g = pc.transform_points(proj, *[a.ravel() for a in np.meshgrid(np.linspace(x0, x1, 60), np.linspace(y0, y1, 60))])       # every place in view
            R.update(view=(x0, x1, y0, y1), ext=[float(g[:, 0].min()), float(g[:, 0].max()), float(g[:, 1].min()), float(g[:, 1].max())]); _EU[k] = R
    return _EU
def _big(R):
    """Wide maps (a continent, the lower 48) are drawn with thinner lines and fewer names than the zoomed ones."""
    return R["group"] == "Global & Continental" or R.get("big", False)

def build_regions():
    """Fill REGIONS: base maps, US regions, and one zoom per US state (extents from Natural Earth)."""
    if NUMBERS: REGIONS.clear(); return
    if AREA == "eu": REGIONS.clear(); REGIONS.update(eu_regions()); return
    import cartopy.io.shapereader as shp
    R = {k: dict(v, params=None, maxh=999) for k, v in BASE_REGIONS.items()}
    for k, (lab, ext) in US_REGIONS.items():
        R[k] = dict(label=lab, group="US Regions", ext=ext, proj="lcc", size=(9, 6.9), params=REGION_PARAMS, maxh=REGION_MAXH)
    if not PICTURES: REGIONS.clear(); REGIONS.update(R); return
    try:
        rd = shp.Reader(shp.natural_earth(resolution="50m", category="cultural", name="admin_1_states_provinces"))
        st = []
        for rec in rd.records():
            a = rec.attributes
            if a.get("admin") != "United States of America": continue
            pid = str(a.get("postal", "")).lower()
            if len(pid) != 2 or pid == "dc" or not (CLOSE_UPS or pid in STATE_OVERRIDE): continue
            g = rec.geometry; b = g.bounds
            if pid in STATE_OVERRIDE: ext = STATE_OVERRIDE[pid]
            else:
                px, py = (b[2] - b[0]) * .1 + .3, (b[3] - b[1]) * .1 + .3
                ext = [b[0] - px, b[2] + px, b[1] - py, b[3] + py]
            st.append((a["name"], "s_" + pid, ext))
        for name, pid, ext in sorted(st):
            R[pid] = dict(label=name, group="States", ext=ext, proj="lcc", size=(8, 6.4), params=STATE_PARAMS, maxh=STATE_MAXH)
    except Exception as e:
        print("state regions failed:", e, flush=True)
    for k in list(R):
        if k in ("ak", "hi") and "s_" + k in R: del R[k]    # state version replaces the regional one
    if CLOSE_UPS: _city_regions(R)
    REGIONS.clear(); REGIONS.update(R)

def _city_regions(R):
    try:                                                      # city close-ups: main roads (Natural Earth) and towns are in cities.json
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cities.json")) as fh:
            for k, c in json.load(fh).items():
                R[k] = dict(label=c["label"], group="Cities", ext=c["ext"], proj="lcc", size=(9, 6.9), params=CITY_PARAMS, maxh=REGION_MAXH, city=c)
    except Exception as e: print("city regions failed:", e, flush=True)

# ----------------------------------------------------------------------------- climatology (WeatherBench2 ERA5 1990-2019, 6-hourly)
CLIM_URL = "gs://weatherbench2/datasets/era5-hourly-climatology/1990-2019_6h_1440x721.zarr"
CLIM_VARS = {"t2m": ("2m_temperature", None), "t850": ("temperature", 850), "z500": ("geopotential", 500), "msl": ("mean_sea_level_pressure", None), "pwat": ("total_column_water_vapour", None)}
_clim = None
def clim_field(key, valid, like):
    """Climatological value of field `key` for the valid time, on the grid of `like`."""
    global _clim
    import xarray as xr
    if _clim is None:
        _clim = xr.open_zarr(CLIM_URL, storage_options={"token": "anon"}, chunks=None)
    name, level = CLIM_VARS[key]
    da = _clim[name]
    if level is not None: da = da.sel(level=level)
    # The climatology has 00, 06, 12 and 18 UTC only. A valid time in between (the RGEM's 3-hourly steps: 03, 09, 15,
    # 21 UTC) used to fail here with a KeyError, and since an hour with any failed map is never marked finished, the
    # RGEM sat at 15 of 29 hours for good and redrew the other 14 on every build. Blend the two neighbouring times.
    def at(t):
        d = da.sel(dayofyear=min(t.timetuple().tm_yday, 366), hour=t.hour)
        return np.asarray(d.sel(latitude=like.latitude.values, longitude=(like.longitude.values % 360), method="nearest").load().values, dtype="float32")
    t0 = valid.replace(hour=(valid.hour // 6) * 6, minute=0, second=0, microsecond=0)
    w = (valid - t0).total_seconds() / 21600.0
    v = at(t0) if w < 1e-6 else (1 - w) * at(t0) + w * at(t0 + dt.timedelta(hours=6))
    if key == "z500": v = v  # geopotential in m2/s2; the sources below supply geopotential height * g, see Source.fields
    return v

# ----------------------------------------------------------------------------- sources
_ONLY_REGIONS = set(filter(None, os.environ.get("MODEL_REGIONS", "").split(",")))   # test runs: limit regions
_SKIP_REGIONS = set(filter(None, os.environ.get("MODEL_SKIP_REGIONS", "").split(",")))   # big maps the server already draws

# ---- Vorticity: absolute vorticity (relative vorticity of the wind plus the Earth's spin), worked out here from the
# u/v wind at each level so every model gets the same map, whether or not it sends vorticity itself.
VORT_LEVELS = (500, 700, 850)
VORT_NCEP = {**{f"{c}{l}": f":{'UGRD' if c == 'u' else 'VGRD'}:{l} mb" for c in "uv" for l in VORT_LEVELS}, "z700": ":HGT:700 mb", "z850": ":HGT:850 mb"}
VORT_ECMWF = {**{f"{c}{l}": (c, "pl", l) for c in "uv" for l in VORT_LEVELS}, "z700": ("gh", "pl", 700), "z850": ("gh", "pl", 850)}

def vort_fields(need):
    """The wind fields a vorticity map needs, in place of the vorticity itself."""
    out = set(need)
    for l in VORT_LEVELS:
        if f"vort{l}" in out: out.discard(f"vort{l}"); out |= {f"u{l}", f"v{l}"}
    for k, ins in DYN.items():
        if k in out: out.discard(k); out |= set(ins)
    return sorted(out)

# Temperature advection and frontogenesis ("More maps" models only): worked out from t/u/v on the model's own lat/lon grid.
DYN = {"tadv850": ("t850", "u850", "v850"), "fgen700": ("t700", "u700", "v700")}
def _sph_grad(A, la, lo):
    """d/dx and d/dy (per metre) of a field on a regular latitude/longitude grid (radians)."""
    R = 6.371e6; cos = np.maximum(np.cos(la), 0.02)[:, None]
    return np.gradient(A, lo, axis=1) / (R * cos), np.gradient(A, la, axis=0) / R

def add_dyn(F):
    """tadv850 (K/s, warm air coming in > 0) and fgen700 (2-D Petterssen frontogenesis of potential temperature, K/m/s)."""
    from scipy.ndimage import gaussian_filter
    for k, (tk, uk, vk) in DYN.items():
        t, u, v = F.get(tk), F.get(uk), F.get(vk)
        if t is None or u is None or v is None or k in F: continue
        try:
            la = np.radians(np.asarray(t.latitude.values, "float64")); lo = np.radians(np.asarray(t.longitude.values, "float64"))
            if la.ndim != 1 or lo.ndim != 1: continue
            sg = max(0.5, 0.5 / max(abs(np.degrees(lo[1] - lo[0])), 1e-3))   # smooth to about half a degree first: raw gradients are speckled
            T, U, V = (gaussian_filter(np.asarray(x.values, "float64"), sg, mode="nearest") for x in (t, u, v))
            if k == "tadv850":
                tx, ty = _sph_grad(T, la, lo); val = -(U * tx + V * ty)
            else:
                th = T * (1000 / 700) ** 0.2857
                tx, ty = _sph_grad(th, la, lo); ux, uy = _sph_grad(U, la, lo); vx, vy = _sph_grad(V, la, lo)
                mag = np.maximum(np.hypot(tx, ty), 1e-12)
                val = (-tx * (ux * tx + vx * ty) - ty * (uy * tx + vy * ty)) / mag
            F[k] = t.copy(data=val.astype("float32"))
        except Exception as e: print(f"  {k}: {type(e).__name__}: {str(e)[:80]}", flush=True)

def add_vort(F):
    """Absolute vorticity (1/s) at each level that has u and v, on the model's latitude/longitude grid."""
    for l in VORT_LEVELS:
        u, v = F.get(f"u{l}"), F.get(f"v{l}")
        if u is None or v is None or f"vort{l}" in F: continue
        try:
            la = np.radians(np.asarray(u.latitude.values, "float64")); lo = np.radians(np.asarray(u.longitude.values, "float64"))
            if la.ndim != 1 or lo.ndim != 1: continue
            U, V = np.asarray(u.values, "float64"), np.asarray(v.values, "float64"); R = 6.371e6
            dv_dlo = np.gradient(V, lo, axis=1); du_dla = np.gradient(U * np.cos(la)[:, None], la, axis=0)
            cos = np.maximum(np.cos(la), 0.02)[:, None]
            zeta = (dv_dlo - du_dla) / (R * cos) + 2 * 7.292e-5 * np.sin(la)[:, None]
            try:                                                   # a light smoothing (about 40 km) so streaks read as features, like other model sites
                from scipy.ndimage import gaussian_filter
                sg = max(0.5, 0.35 / max(abs(np.degrees(lo[1] - lo[0])), 1e-3))
                zeta = gaussian_filter(zeta, sg, mode="nearest")
            except Exception: pass
            F[f"vort{l}"] = u.copy(data=zeta.astype("float32"))
        except Exception as e: print(f"  vorticity {l} mb: {type(e).__name__}: {str(e)[:80]}", flush=True)

class GFS:
    id, name, res, meteo = "gfs", "GFS", "0.25°", True
    hours = list(range(0, 385, 6))                               # every 6 hours out to day 16
    fields = {"t2m": ":TMP:2 m above ground", "d2m": ":DPT:2 m above ground", "msl": ":PRMSL:mean sea level",
              "u10": ":UGRD:10 m above ground", "v10": ":VGRD:10 m above ground", "gust": ":GUST:surface",
              "apcp": ":APCP:surface", "pwat": ":PWAT:entire atmosphere", "cape": ":CAPE:surface",
              "tcc": ":TCDC:entire atmosphere", "t850": ":TMP:850 mb", "z500": ":HGT:500 mb",
              "u250": ":UGRD:250 mb", "v250": ":VGRD:250 mb",
              "crain": ":CRAIN:surface", "csnow": ":CSNOW:surface", "cicep": ":CICEP:surface", "cfrzr": ":CFRZR:surface", "z1000": ":HGT:1000 mb",
              "tmax": ":TMAX:2 m above ground", "tmin": ":TMIN:2 m above ground",
              "tpacc": ":APCP:surface", "t925": ":TMP:925 mb", "t700": ":TMP:700 mb",
              "hlcy3": ":HLCY:3000-0 m above ground", "ushr6": ":UGRD:500 mb", "vshr6": ":VGRD:500 mb", "snod": ":SNOD:surface",
              **VORT_NCEP}
    acc = True
    @staticmethod
    def H(run, f):
        from herbie import Herbie
        return Herbie(run, model="gfs", product="pgrb2.0p25", fxx=f, verbose=False, save_dir=os.environ.get("HERBIE_DIR", "/tmp/herbie"))
    @classmethod
    def latest_run(cls, now):
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3)
        t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(8):
            cand = t - dt.timedelta(hours=6 * k)
            if cls.ready(cand, 0): return cand
        raise RuntimeError("no recent GFS run found")
    SOURCES = ("https://noaa-gfs-bdp-pds.s3.amazonaws.com", "https://storage.googleapis.com/global-forecast-system")   # NOAA's own open copies, no request limits
    @classmethod
    def path(cls, run, f): return f"gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{f:03d}"
    @classmethod
    def ready(cls, run, f):
        """Address of the first copy that has this hour, or None. Both the index and the file must be there: on Google's copy the
        index can land up to 3 minutes before the file (Dec 26: hours 42, 108 and 348 used up their tries in that gap and came an hour late)."""
        import requests
        for b in cls.SOURCES:
            try:
                u = f"{b}/{cls.path(run, f)}"
                if all(requests.head(u + x, timeout=(4, 6)).status_code == 200 for x in (".idx", "")): return u
            except Exception: pass
        return None
    @classmethod
    def _direct(cls, run, f, need):
        """The needed fields of one hour, all downloaded side by side (Herbie did them one after another, about 15 s an hour).
        The messages wait in a scratch folder, so the running totals and the maps don't download the same field twice."""
        import requests, tempfile, xarray as xr, pathlib
        from concurrent.futures import ThreadPoolExecutor
        url = cls.ready(run, f)
        if not url: return None
        r = requests.get(url + ".idx", timeout=20); r.raise_for_status()
        rows = [x.split(":") for x in r.text.strip().splitlines()]
        rows = [(int(p[1]), int(q[1]) - 1 if q else None, ":" + ":".join(p[3:])) for p, q in zip(rows, rows[1:] + [None])]
        d = pathlib.Path(tempfile.gettempdir()) / "cwx-gfs" / f"{run:%Y%m%d%H}-{f:03d}"; d.mkdir(parents=True, exist_ok=True)
        S = requests.Session(); specs = {}
        for k in need:
            if k not in cls.fields or (k == "apcp" and f < 6) or (k == "tpacc" and f < 1): continue
            q = f":APCP:surface:{f - 6}-{f} hour acc" if k == "apcp" else f":APCP:surface:0-{f} hour acc" if k == "tpacc" else cls.fields[k]
            hit = next(((x, y) for x, y, t in rows if q in t), None)
            if hit is None and k == "tpacc" and f % 24 == 0: hit = next(((x, y) for x, y, t in rows if f":APCP:surface:0-{f // 24} day acc" in t), None)
            if hit: specs.setdefault(hit, []).append(k)
        def fetch(ab):
            fn = d / f"{ab[0]}.grib2"
            if fn.exists(): return ab, fn
            for k in range(3):
                try:
                    g = S.get(url, headers={"Range": f"bytes={ab[0]}-{'' if ab[1] is None else ab[1]}"}, timeout=(5, 40)); g.raise_for_status()
                    if g.content[:4] != b"GRIB" or g.content[-4:] != b"7777": raise ValueError("cut-off message")
                    t = fn.with_suffix(f".{os.getpid()}.tmp"); t.write_bytes(g.content); t.replace(fn); return ab, fn
                except Exception as e:
                    if k == 2: print(f"  [gfs f{f:03d}] {specs[ab]}: {type(e).__name__}: {str(e)[:90]}", flush=True); _ens.missed(specs[ab][0])
                    else: time.sleep(1)
            return ab, None
        out = {}
        with ThreadPoolExecutor(10) as ex: got = list(ex.map(fetch, specs))
        for ab, fn in got:
            if fn is None: continue
            try:
                ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""}); da = ds[list(ds.data_vars)[0]].load().squeeze(drop=True); ds.close()
                for k in specs[ab]: out[k] = da
            except Exception as e: print(f"  [gfs f{f:03d}] {specs[ab]}: {type(e).__name__}: {str(e)[:90]}", flush=True); fn.unlink(missing_ok=True)
        return out
    @classmethod
    def tidy(cls, run, f):
        """The maps of this hour are drawn: its scratch folder can go (and any left by a crash more than 3 hours ago)."""
        import shutil, tempfile, pathlib
        root = pathlib.Path(tempfile.gettempdir()) / "cwx-gfs"; shutil.rmtree(root / f"{run:%Y%m%d%H}-{f:03d}", ignore_errors=True)
        for p in (root.iterdir() if root.exists() else []):
            try:
                if time.time() - p.stat().st_mtime > 10800: shutil.rmtree(p, ignore_errors=True)
            except OSError: pass
    @classmethod
    def _herbie(cls, run, f, need):
        H = cls.H(run, f)
        if not H.grib: return None
        out = {}
        for k in need:
            if k not in cls.fields: continue
            q = cls.fields[k]
            if k == "apcp":
                if f < 6: continue
                q = f":APCP:surface:{f - 6}-{f} hour acc"                 # the 6 h bucket (the file also has the run total)
            if k == "tpacc":
                if f < 1: continue
                q = f":APCP:surface:0-{f} hour acc"
            for attempt in (1, 2):                                        # Herbie now and then loses a fresh subset file: try once more
                try:
                    ds = H.xarray(q, remove_grib=False)
                    if isinstance(ds, list):
                        ds = next((d for d in ds if len(d.data_vars)), ds[0])
                    out[k] = ds[list(ds.data_vars)[0]].squeeze(drop=True)
                    break
                except Exception as e:
                    if attempt == 2: print(f"  [gfs f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
        return out
    @classmethod
    def load(cls, run, f, need):
        need = [k for k in need if k in cls.fields]
        extra = [k for k, s10 in (("u10", "ushr6"), ("v10", "vshr6")) if s10 in need and k not in need]
        try: out = cls._direct(run, f, need + extra)
        except Exception as e: print(f"  [gfs f{f:03d}] direct download: {type(e).__name__}: {str(e)[:90]}; using Herbie", flush=True); out = cls._herbie(run, f, need + extra)
        if out is None: return None
        # GFS has no 0-6 km shear field: use the 500 mb (about 5.5 km) wind minus the 10 m wind, the usual stand-in
        for k, s10 in (("ushr6", "u10"), ("vshr6", "v10")):
            if k in out:
                if out.get(s10) is None: out.pop(k)
                else: out[k] = out[k] - out[s10].values
        for k in extra: out.pop(k, None)
        terrain.fill_type(out)
        return out

def _dew_from_rh(t_k, rh):
    """Dew point (K) from temperature (K) and relative humidity (%) with the Magnus formula."""
    a, b = 17.625, 243.04
    tc = t_k - 273.15; g = np.log(np.clip(rh, 1, 100) / 100.0) + a * tc / (b + tc)
    return b * g / (a - g) + 273.15

class GEFS:
    """GEFS ensemble mean (and spread) from the 0.5 degree 'a' files, which reach day 16."""
    id, name, res, meteo, spread, ens = "gefs", "GEFS Mean", "0.5°", False, True, True
    acc = True
    ensmeteo = True                  # the airport meteograms use all 31 members (ens.GEFSMem); the maps stay the mean
    hours = list(range(0, 385, 6))                               # every 6 hours out to day 16
    fields = {"t2m": ":TMP:2 m above ground", "rh2": ":RH:2 m above ground", "msl": ":PRMSL:mean sea level",
              "u10": ":UGRD:10 m above ground", "v10": ":VGRD:10 m above ground", "apcp": ":APCP:surface",
              "pwat": ":PWAT:entire atmosphere", "tcc": ":TCDC:entire atmosphere", "t850": ":TMP:850 mb", "z500": ":HGT:500 mb",
              "z1000": ":HGT:1000 mb", "u250": ":UGRD:250 mb", "v250": ":VGRD:250 mb",
              "crain": ":CRAIN:surface", "csnow": ":CSNOW:surface", "cicep": ":CICEP:surface", "cfrzr": ":CFRZR:surface", "t925": ":TMP:925 mb", **VORT_NCEP}
    acc_need = ["apcp", "crain", "csnow", "cicep", "cfrzr", "t2m", "t850"]      # the 925 mb temperature is only for its own map: the totals stay as they were
    @staticmethod
    def H(run, f, member="avg"):
        from herbie import Herbie
        # NOAA's Amazon copy first: NOMADS blocks addresses that ask often, which left holes in the hour strip.
        return Herbie(run, model="gefs", product="atmos.5", member=member, fxx=f, priority=["aws", "nomads", "google"], verbose=False, save_dir=os.environ.get("HERBIE_DIR", "/tmp/herbie"))
    @classmethod
    def latest_run(cls, now):
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=4)
        t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(8):
            cand = t - dt.timedelta(hours=6 * k)
            try:
                if cls.H(cand, 0).grib: return cand
            except Exception: pass
        raise RuntimeError("no recent GEFS run found")
    @staticmethod
    def _get(H, key, search):
        ds = H.xarray(search, remove_grib=False)
        if isinstance(ds, list): ds = next((d for d in ds if len(d.data_vars)), ds[0])
        return ds[list(ds.data_vars)[0]].squeeze(drop=True)
    @classmethod
    def members_in(cls, run, f):
        """True once nearly every member of this hour is posted (or the run is so old that no more will come)."""
        import requests
        from concurrent.futures import ThreadPoolExecutor
        if dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - run > dt.timedelta(hours=14): return True
        M = _ens.GEFSMem.members(run)
        def there(m):
            try: return requests.head(_ens.GEFSMem.url(run, f, m, "a") + ".idx", timeout=(5, 10)).status_code == 200
            except Exception: return False
        with ThreadPoolExecutor(16) as ex: return sum(ex.map(there, M)) >= _ens.SHARE * len(M)
    @classmethod
    def load(cls, run, f, need):
        base = {k[:-2] if k.endswith("_s") else k for k in need}
        if "d2m" in base: base |= {"t2m", "rh2"}; base.discard("d2m")
        if getattr(cls, "ensmeteo", False) and not cls.members_in(run, f): return None      # the mean is posted before the members are
        H = cls.H(run, f)
        if not H.grib: return None
        out = {}
        def get(H_, k, spec, tag):
            for attempt in (1, 2):
                try: return cls._get(H_, k, spec)
                except Exception as e:
                    if attempt == 1: time.sleep(2); continue
                    print(f"  [{tag} f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
                    if f > 0: _ens.missed(k)                       # (hour 0 has no precipitation in the files)
        for k in sorted(base):
            if k not in cls.fields or (f == 0 and k in ("apcp", "crain", "csnow", "cicep", "cfrzr")): continue
            v = get(H, k, cls.fields[k], "gefs")
            if v is not None: out[k] = v
        if "t2m" in out and "rh2" in out:
            out["d2m"] = out["t2m"].copy(data=_dew_from_rh(out["t2m"].values, out["rh2"].values))
        # ensemble-mean categorical fractions -> one dominant type per grid point (needs a fair share of members)
        if all(k in out for k in ("crain", "csnow", "cicep", "cfrzr")):
            st = np.stack([out[k].values for k in ("crain", "csnow", "cicep", "cfrzr")]); top = st.argmax(0); mx = st.max(0)
            for i, k in enumerate(("crain", "csnow", "cicep", "cfrzr")): out[k] = out[k].copy(data=((top == i) & (mx >= 0.25)).astype("float32"))
        sp = [k for k in need if k.endswith("_s")]
        if sp:
            Hs = cls.H(run, f, "spr")
            if Hs.grib:
                for k in sp:
                    v = get(Hs, k, cls.fields[k[:-2]], "gefs spr")
                    if v is not None: out[k] = v
            else: _ens.missed("spread")
        if _ens.AIRPORTS and getattr(cls, "ensmeteo", False):   # every member at the airports, for Member View & Mean
            try:
                E = _ens.GEFSMem.load(run, f, ["t2m"])
                if E and E.get("_ens"): out["_ens"] = E["_ens"]
                if E and E.get("snow_mem") is not None: out["snow_mem"] = E["snow_mem"]     # member snowfall maps
            except Exception as e: print(f"  [gefs members f{f:03d}] {type(e).__name__}: {str(e)[:120]}", flush=True)
        return out

class GEFSX(GEFS):
    """GEFS extended range: the 00z run goes out 35 days. Long Range tab: 7-day and total snow and precipitation from
    the ensemble mean, one map a day (like the ECMWF extended ensemble weekly snow maps, which aren't free data)."""
    id, name, res = "gefsx", "GEFS Extended (35 day)", "0.5°"
    long = True; ensmeteo = False; spread = False; weekly = True
    hours = list(range(24, 841, 24))                         # one map a day
    acc_hours = list(range(0, 841, 6))                       # totals add up every 6-hour bucket
    acc_need = ["apcp", "csnow", "t2m"]                      # csnow alone stays the share of members with snow (no single dominant type)
    params_only = ["snow7d", "qpf7d", "snow_tot", "qpf_tot"]
    regions_only = ["conus", "na"]
    keep_runs = 1                                            # one older run besides the newest (small storage)
    @classmethod
    def latest_run(cls, now):
        import requests                                          # the days 17-35 part comes out about a day after the run:
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None).replace(hour=0)     # use the newest 00z run that has day 35
        for k in range(5):
            c = t - dt.timedelta(days=k)
            try:
                if requests.head(f"https://noaa-gefs-pds.s3.amazonaws.com/gefs.{c:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f840", timeout=20).status_code == 200: return c
            except Exception: pass
        raise RuntimeError("no recent GEFS 00z run with day 35 found")
    @classmethod
    def load(cls, run, f, need):
        out = GEFS.load.__func__(cls, run, f, need)              # the mean fields; no member points for this one
        if out: out.pop("_ens", None)
        return out

class _ECMWFOpen:
    """ECMWF open data on Google storage: read the .index, then pull only the messages we need with HTTP range requests."""
    meteo = False
    path = ""; res = "0.25°"; run_step = 12; tp_scale = 1000.0   # IFS gives precipitation in metres, AIFS in millimetres
    fields = {}
    hours = list(range(0, 361, 6))                               # every 6 hours out to day 15
    @classmethod
    def stream(cls, run): return "oper"
    @classmethod
    def base(cls, run, f):
        s = cls.stream(run)
        return f"https://storage.googleapis.com/ecmwf-open-data/{run:%Y%m%d}/{run:%H}z/{cls.path}/0p25/{s}/{run:%Y%m%d%H}0000-{f}h-{s}-fc"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=5)
        t = t.replace(hour=(t.hour // cls.run_step) * cls.run_step)
        for k in range(8):
            c = t - dt.timedelta(hours=cls.run_step * k)
            if requests.head(cls.base(c, 0) + ".index", timeout=30).status_code == 200: return c
        raise RuntimeError(f"no recent {cls.path} run found")
    _idx_cache = {}
    @classmethod
    def index(cls, run, f):
        k = (cls.path, run, f)
        if k in cls._idx_cache: return cls._idx_cache[k]
        import requests
        r = requests.get(cls.base(run, f) + ".index", timeout=60)
        rows = [json.loads(x) for x in r.text.splitlines()] if r.status_code == 200 else None
        if rows is not None:
            if len(cls._idx_cache) > 64: cls._idx_cache.clear()
            cls._idx_cache[k] = rows
        return rows
    @classmethod
    def grab(cls, run, f, rows, param, levtype, level=None):
        import requests, tempfile, xarray as xr
        for r in rows:
            if r["param"] == param and r.get("levtype") == levtype and (level is None or r.get("levelist") == str(level)):
                a, b = r["_offset"], r["_offset"] + r["_length"] - 1
                resp = requests.get(cls.base(run, f) + ".grib2", headers={"Range": f"bytes={a}-{b}"}, timeout=120)
                resp.raise_for_status()
                with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as fh: fh.write(resp.content); fn = fh.name
                try:
                    ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""})
                    da = ds[list(ds.data_vars)[0]].load().squeeze(drop=True)
                finally:
                    try: os.remove(fn)
                    except Exception: pass
                return cls.norm(da)
        return None
    @staticmethod
    def norm(da):
        da = da.rename({k: v for k, v in (("lat", "latitude"), ("lon", "longitude")) if k in da.dims})
        da = da.assign_coords(longitude=(da.longitude % 360)).sortby("longitude").sortby("latitude")
        return da.reset_coords(drop=True)
    @classmethod
    def load(cls, run, f, need):
        rows = cls.index(run, f)
        if rows is None: return None
        out = {}
        # Each field is its own small download: fetch them side by side, and fetch a field only once even when two keys
        # use it (apcp and tpacc are both "tp"). This used to be one download after another, ~20 per forecast hour.
        specs = {}
        for k in sorted(set(need)):
            if cls.fields.get(k): specs.setdefault(cls.fields[k], []).append(k)
        def get1(spec):
            try: return spec, cls.grab(run, f, rows, *spec)
            except Exception as e: print(f"  [{cls.path} f{f:03d}] {specs[spec]}: {type(e).__name__}: {str(e)[:90]}", flush=True); return spec, None
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as pool:
            for spec, da in pool.map(get1, list(specs)):
                if da is not None:
                    for k in specs[spec]: out[k] = da
        if "tcc" in out and float(out["tcc"].max()) <= 1.01: out["tcc"] = out["tcc"] * 100
        if "apcp" in out: cls.precip(run, f, rows, out, need)
        return out
    @classmethod
    def precip(cls, run, f, rows, out, need):
        """6 hour precipitation = difference of the accumulated total (metres) between this hour and 6 h earlier."""
        out.pop("apcp", None)
        if f < 6: return
        prev = cls.index(run, f - 6)
        if prev is None: return
        tp0 = cls.grab(run, f - 6, prev, "tp", "sfc")
        tp1 = out.get("tpacc") if out.get("tpacc") is not None else cls.grab(run, f, rows, "tp", "sfc")   # already fetched above
        if tp1 is None: return
        if tp0 is None:
            if f - 6 > 0: return
            tp0 = tp1 * 0                                           # nothing has fallen at step 0
        out["apcp"] = (tp1 - tp0).clip(min=0) * cls.tp_scale
        out["_tp6"] = out["apcp"]
        cls.ptype(run, f, rows, prev, out)
    @classmethod
    def ptype(cls, run, f, rows, prev, out): pass

class IFS(_ECMWFOpen):
    # 00z/12z run out 15 days; ECMWF's free 06z/18z runs (same "oper" files) go out 144 hours
    id, name, run_step, path = "ifs", "ECMWF IFS", 6, "ifs"
    @classmethod
    def hours_for(cls, run): return list(range(0, 145, 6)) if run.hour in (6, 18) else _ECMWFOpen.hours
    @classmethod
    def ready(cls, run, f):
        """Is this hour out? The 6 hour rain needs the hour before it too. One or two small requests."""
        import requests
        try: return all(requests.head(cls.base(run, h) + ".index", timeout=(4, 8)).status_code == 200 for h in ((f - 6, f) if f else (f,))) or None
        except Exception: return None
    derived = ("crain", "csnow", "cicep", "cfrzr")
    fields = {"t2m": ("2t", "sfc"), "d2m": ("2d", "sfc"), "msl": ("msl", "sfc"), "u10": ("10u", "sfc"), "v10": ("10v", "sfc"),
              "gust": ("10fg", "sfc"), "tcc": ("tcc", "sfc"), "pwat": ("tcwv", "sfc"), "cape": ("mucape", "sfc"),
              "t850": ("t", "pl", 850), "z500": ("gh", "pl", 500), "z1000": ("gh", "pl", 1000), "u250": ("u", "pl", 250), "v250": ("v", "pl", 250),
              "apcp": ("tp", "sfc"), "tpacc": ("tp", "sfc"), "sfacc": ("sf", "sfc"), "t925": ("t", "pl", 925), "t700": ("t", "pl", 700), **VORT_ECMWF}
    acc = True
    @classmethod
    def ptype(cls, run, f, rows, prev, out):
        pt = cls.grab(run, f, rows, "ptype", "sfc")
        if pt is None: return
        c = pt.values
        for key, codes in (("crain", (1, 11)), ("csnow", (5, 6)), ("cicep", (7, 8, 9)), ("cfrzr", (3, 12))):
            out[key] = pt.copy(data=np.isin(np.rint(c), codes).astype("float32"))
        terrain.fill_type(out)

class AIFS(_ECMWFOpen):
    id, name, run_step, path = "aifs", "ECMWF AIFS", 6, "aifs-single"
    tp_scale = 1.0
    derived = ("crain", "csnow", "cicep", "cfrzr")
    hours = list(range(0, 361, 6))
    fields = {"t2m": ("2t", "sfc"), "d2m": ("2d", "sfc"), "msl": ("msl", "sfc"), "u10": ("10u", "sfc"), "v10": ("10v", "sfc"),
              "tcc": ("tcc", "sfc"), "pwat": ("tcw", "sfc"), "t850": ("t", "pl", 850), "z500": ("gh", "pl", 500), "z1000": ("gh", "pl", 1000),
              "u250": ("u", "pl", 250), "v250": ("v", "pl", 250), "apcp": ("tp", "sfc"),
              "tpacc": ("tp", "sfc"), "sfacc": ("sf", "sfc"), "t925": ("t", "pl", 925), "t700": ("t", "pl", 700), **VORT_ECMWF}
    acc = True
    @classmethod
    def ptype(cls, run, f, rows, prev, out):
        """AIFS has no precipitation type, so derive it: snowfall share of the 6 h total, with freezing rain when it is rain below 0 C."""
        sf1 = cls.grab(run, f, rows, "sf", "sfc"); sf0 = cls.grab(run, f - 6, prev, "sf", "sfc")
        if sf0 is None and f - 6 == 0 and sf1 is not None: sf0 = sf1 * 0
        if sf1 is None or sf0 is None or "t2m" not in out: return
        tp = out["apcp"].values; snow = np.clip((sf1 - sf0).values * cls.tp_scale, 0, None)
        frac = np.where(tp > 0.05, snow / np.maximum(tp, 1e-6), 0.0); t = out["t2m"].values
        wet = tp > 0.05
        fl = {"csnow": wet & (frac >= .7), "cicep": wet & (frac >= .3) & (frac < .7), "cfrzr": wet & (frac < .3) & (t <= 273.15)}
        fl["crain"] = wet & (frac < .3) & ~fl["cfrzr"]
        for key, m in fl.items(): out[key] = out["apcp"].copy(data=m.astype("float32"))

class AIGFS:
    """NOAA AIGFS (GraphCast-based AI GFS) from NOMADS: read the .idx, fetch only the needed messages by HTTP Range."""
    id, name, res, meteo, ai = "aigfs", "NOAA AIGFS", "0.25°", True, True
    hours = list(range(0, 385, 6))                               # every 6 hours out to day 16
    derived = ("crain", "csnow", "cicep", "cfrzr")
    B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod"
    # key -> (file kind, idx match text)
    fields = {"t2m": ("sfc", ":TMP:2 m above ground:"), "msl": ("sfc", ":PRMSL:mean sea level:"), "u10": ("sfc", ":UGRD:10 m above ground:"),
              "v10": ("sfc", ":VGRD:10 m above ground:"), "apcp": ("sfc", None), "t850": ("pres", ":TMP:850 mb:"), "t925": ("pres", ":TMP:925 mb:"),
              "z500": ("pres", ":HGT:500 mb:"), "z1000": ("pres", ":HGT:1000 mb:"), "u250": ("pres", ":UGRD:250 mb:"), "v250": ("pres", ":VGRD:250 mb:"),
              "tpacc": ("sfc", None), "t700": ("pres", ":TMP:700 mb:"),
              **{k: ("pres", v + ":") for k, v in VORT_NCEP.items()}}
    acc = True
    acc_need = ["apcp", "tpacc", "crain", "csnow", "cicep", "cfrzr", "t2m", "t850", "t700"]      # (the Kuchera snow here has never used 925 mb)
    @classmethod
    def url(cls, run, f, kind): return f"{cls.B}/aigfs.{run:%Y%m%d}/{run:%H}/model/atmos/grib2/aigfs.t{run:%H}z.{kind}.f{f:03d}.grib2"
    @classmethod
    def ready(cls, run, f):
        import requests
        try: return all(requests.head(cls.url(run, f, k) + ".idx", timeout=(4, 8)).status_code == 200 for k in ("sfc", "pres")) or None
        except Exception: return None
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=4)
        t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(8):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 0, "sfc") + ".idx", timeout=30).status_code == 200: return c
        raise RuntimeError("no recent AIGFS run found")
    @classmethod
    def idx(cls, run, f, kind):
        import requests
        for k in range(3):
            try:
                r = requests.get(cls.url(run, f, kind) + ".idx", timeout=60)
                if r.status_code != 200: return None
                rows = [x.split(":") for x in r.text.strip().splitlines()]
                return [(int(a[1]), int(b[1]) - 1 if b else None, ":" + ":".join(a[3:])) for a, b in zip(rows, rows[1:] + [None])]
            except Exception: time.sleep(3)
        return None
    @classmethod
    def grab(cls, run, f, kind, rows, match):
        import requests, tempfile, xarray as xr
        for a, b, txt in rows:
            if match in txt:
                rng = f"bytes={a}-{b}" if b is not None else f"bytes={a}-"
                for k in range(3):                                   # NOMADS turns some requests away when it is busy
                    try: resp = requests.get(cls.url(run, f, kind), headers={"Range": rng}, timeout=120); resp.raise_for_status(); break
                    except Exception:
                        if k == 2: raise
                        time.sleep(3 + 5 * k)
                with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as fh: fh.write(resp.content); fn = fh.name
                try:
                    ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""})
                    return _ECMWFOpen.norm(ds[list(ds.data_vars)[0]].load().squeeze(drop=True))
                finally:
                    try: os.remove(fn)
                    except Exception: pass
        return None
    @classmethod
    def load(cls, run, f, need):
        rows = {k: cls.idx(run, f, k) for k in ("sfc", "pres")}
        if not rows["sfc"]: return None
        if not rows["pres"]: _ens.missed("pressure levels")
        out = {}
        want = set(need) | ({"t925", "t850", "t700", "z500", "z1000", "t2m"} if any(k in need for k in cls.derived) else set())
        for k in sorted(want):
            spec = cls.fields.get(k)
            if not spec or not rows.get(spec[0]): continue
            kind, m = spec
            if k == "apcp":
                if f < 6: continue
                m = f":APCP:surface:{f - 6}-{f} hour acc"
            if k == "tpacc":
                if f < 1: continue
                m = f":APCP:surface:0-{f} hour acc"
            try:
                da = cls.grab(run, f, kind, rows[kind], m)
                if da is not None: out[k] = da
            except Exception as e: print(f"  [aigfs f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True); _ens.missed(k)
        if "apcp" in out and all(k in out for k in ("t2m", "t850", "t925", "z500", "z1000")):
            cls.ptype(out)
        if "t925" not in need: out.pop("t925", None)
        return out
    @staticmethod
    def ptype(out):
        """No precipitation type in AIGFS: derive it from the temperature profile. Snow when the column is below freezing;
        with a warm layer aloft (max of 925/850 hPa) above freezing and a cold surface: sleet if the warm layer is
        marginal, freezing rain if it is strong; otherwise rain. Levels under the ground don't count: where 850 hPa is, 700 hPa
        stands in, and the 1000-500 hPa thickness (partly under the ground there too) is not asked."""
        z = terrain.height(out["apcp"].latitude.values, out["apcp"].longitude.values)
        T = {k: out[k].values for k in ("t925", "t850")}
        if "t700" in out: T["t700"] = np.where(z > terrain.LEVEL["t850"], out["t700"].values, -np.inf)
        t2 = out["t2m"].values - 273.15; warm = terrain.warmest(T, z) - 273.15
        th = (out["z500"].values - out["z1000"].values) / 10; wet = out["apcp"].values > 0.05
        snow = wet & (warm <= 0) & (t2 <= 1.5) & ((th <= 546) | (t2 <= 0) | (z > terrain.LEVEL["t925"]))
        sleet = wet & ~snow & (t2 <= 0) & (warm > 0) & (warm <= 2.5)
        frzr = wet & ~snow & (t2 <= 0) & (warm > 2.5)
        rain = wet & ~snow & ~sleet & ~frzr
        for k, m in (("crain", rain), ("csnow", snow), ("cicep", sleet), ("cfrzr", frzr)): out[k] = out["apcp"].copy(data=m.astype("float32"))

class GDPS:
    """Canadian GDPS global model (15 km, 0.15 degree grid): one small GRIB file per variable and level, fetched through Herbie."""
    id, name, res, meteo = "gdps", "CMC GDPS", "0.15°", False
    hours = list(range(0, 241, 6))
    derived = ("crain", "csnow", "cicep", "cfrzr")
    # standard key -> candidate (variable, level) names in MSC's file naming
    fields = {"t2m": [("AirTemp", "AGL-2m")], "d2m": [("DewPoint", "AGL-2m")], "msl": [("Pressure", "MSL")],
              "u10": [("UWind", "AGL-10m"), ("WindU", "AGL-10m")], "v10": [("VWind", "AGL-10m"), ("WindV", "AGL-10m")],
              "tcc": [("CloudCover", "Sfc"), ("CloudCover", "NTAtm"), ("TotalCloudCover", "Sfc")],
              "t850": [("AirTemp", "IsbL-0850")], "z500": [("GeopotentialHeight", "IsbL-0500")], "z1000": [("GeopotentialHeight", "IsbL-1000")],
              "u250": [("UWind", "IsbL-0250"), ("WindU", "IsbL-0250")], "v250": [("VWind", "IsbL-0250"), ("WindV", "IsbL-0250")],
              "apcp": [("Precip-Accum6h", "Sfc")], "tpacc": [("Precip-Accum", "Sfc")], "sfacc": [("Snow-Accum", "Sfc")],
              "ipacc": [("IcePellets-Accum", "Sfc")], "zracc": [("FreezingRain-Accum", "Sfc")],
              "t925": [("AirTemp", "IsbL-0925")], "t700": [("AirTemp", "IsbL-0700")],
              **{f"{c}{l}": [(("UWind" if c == "u" else "VWind"), f"IsbL-0{l}"), (("WindU" if c == "u" else "WindV"), f"IsbL-0{l}")] for c in "uv" for l in VORT_LEVELS},
              "z700": [("GeopotentialHeight", "IsbL-0700")], "z850": [("GeopotentialHeight", "IsbL-0850")]}
    acc = True
    # totals records need only MSC's running totals (rain, snow, sleet, freezing rain), the temperatures for Kuchera snow
    # and the 2 m temperature for the 5, 7 and 10-day averages (without it hours 120, 144, 168, 192, 216 and 240 failed)
    acc_need = ["tpacc", "sfacc", "ipacc", "zracc", "t925", "t850", "t700", "t2m"]
    @staticmethod
    def H(run, f, var, lev):
        from herbie import Herbie
        return Herbie(run, model="gdps", variable=var, level=lev, fxx=f, verbose=False, save_dir=os.environ.get("HERBIE_DIR", "/tmp/herbie"))
    @classmethod
    def latest_run(cls, now):
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3)      # the first hour lands at 3 h 51 min
        t = t.replace(hour=(t.hour // 12) * 12)
        for k in range(6):
            c = t - dt.timedelta(hours=12 * k)
            try:
                if cls.ready(c, 0) or cls.H(c, 0, "AirTemp", "AGL-2m").grib: return c
            except Exception: pass
        raise RuntimeError("no recent GDPS run found")
    HOSTS = ("https://hpfx.collab.science.gc.ca", "https://dd.weather.gc.ca")     # the same files; dd often refuses connections, so each try switches
    _ls = {}
    @classmethod
    def folder(cls, run, f, tries=1):
        """Names of the files this hour has online (they all land within a minute), or None if neither host answers."""
        import requests, re
        k = (run, f)
        if k in cls._ls: return cls._ls[k]
        for n in range(2 * tries):
            try:
                r = requests.get(f"{cls.HOSTS[n % 2]}/{run:%Y%m%d}/WXO-DD/model_gdps/15km/{run:%H}/{f:03d}/", timeout=(5, 15))
                if r.status_code == 404: return set()
                if r.status_code == 200:
                    got = set(re.findall(r'href="[^"/?]+_MSC_GDPS_([^"/?]+)_LatLon0\.15_[^"/?]+\.grib2"', r.text))
                    if cls._whole(f, got): cls._ls[k] = got           # remembered once it is all there
                    return got
            except Exception: pass
        return None
    @staticmethod
    def _whole(f, names):
        need = {"AirTemp_AGL-2m", "Pressure_MSL", "AirTemp_IsbL-0700", "AirTemp_IsbL-0850", "AirTemp_IsbL-0925", "GeopotentialHeight_IsbL-0500",
                "GeopotentialHeight_IsbL-0700", "GeopotentialHeight_IsbL-0850", "GeopotentialHeight_IsbL-1000", "WindU_AGL-10m", "WindV_AGL-10m"}
        need |= {f"Wind{c}_IsbL-0{l}" for c in "UV" for l in ("250", "500", "700", "850")}
        if f >= 6: need |= {f"{v}-Accum{h}_Sfc" for v in ("Precip", "Snow", "IcePellets", "FreezingRain") for h in ("", "6h")}
        return need <= names
    @classmethod
    def ready(cls, run, f): return True if cls._whole(f, cls.folder(run, f) or set()) else None
    @classmethod
    def tidy(cls, run, f):
        """The maps of this hour are drawn: its scratch folder can go (and any older than 3 hours)."""
        import shutil, tempfile, pathlib
        if cls.id != "gdps": return                              # (the RGEM is built on this class but downloads through Herbie)
        root = pathlib.Path(tempfile.gettempdir()) / "cwx-gdps"; shutil.rmtree(root / f"{run:%Y%m%d%H}-{f:03d}", ignore_errors=True)
        for p in (root.iterdir() if root.exists() else []):
            try:
                if time.time() - p.stat().st_mtime > 10800: shutil.rmtree(p, ignore_errors=True)
            except OSError: pass
    @classmethod
    def _file(cls, run, f, name):
        """One small file, kept in a scratch folder so the parts of an hour don't each download it. A file that is online but
        doesn't arrive is reported, so the hour is drawn again instead of going up with maps missing."""
        import requests, tempfile, pathlib
        d = pathlib.Path(tempfile.gettempdir()) / "cwx-gdps" / f"{run:%Y%m%d%H}-{f:03d}"; d.mkdir(parents=True, exist_ok=True)
        fn = d / f"{name}.grib2"
        if fn.exists(): return fn
        u = f"{run:%Y%m%d}/WXO-DD/model_gdps/15km/{run:%H}/{f:03d}/{run:%Y%m%dT%HZ}_MSC_GDPS_{name}_LatLon0.15_PT{f:03d}H.grib2"; why = ""
        for n in range(6):
            try:
                r = requests.get(f"{cls.HOSTS[n % 2]}/{u}", timeout=(5, 30)); r.raise_for_status()
                if r.content[:4] != b"GRIB" or r.content[-4:] != b"7777": raise ValueError("cut-off file")
                t = fn.with_suffix(f".{os.getpid()}.tmp"); t.write_bytes(r.content); t.replace(fn); return fn
            except Exception as e: why = f"{type(e).__name__}: {str(e)[:80]}"; time.sleep(.5 * n)
        print(f"  [gdps f{f:03d}] {name}: {why}", flush=True); _ens.missed(name); return None
    @classmethod
    def one(cls, run, f, var, lev):
        names = cls.folder(run, f, tries=2)
        if names:
            if f"{var}_{lev}" not in names: return None
            fn = cls._file(run, f, f"{var}_{lev}")
            if fn is None: return None
            import xarray as xr
            ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""}); da = ds[list(ds.data_vars)[0]].load().squeeze(drop=True); ds.close()
            return _ECMWFOpen.norm(da)
        H = cls.H(run, f, var, lev)                              # neither folder list came through: the old way
        if not H.grib: return None
        ds = H.xarray(remove_grib=False)
        if isinstance(ds, list): ds = ds[0]
        da = ds[list(ds.data_vars)[0]].load().squeeze(drop=True)
        return _ECMWFOpen.norm(da)
    @classmethod
    def load(cls, run, f, need):
        out = {}
        from herbie import Herbie  # noqa: F401  import once here: six threads importing it at the same time broke it
                                   # ("cannot import name 'Herbie'", "KeyError: 'default'") and that hour lost those fields
        def get1(k):                                           # one small file per field: fetch them side by side
            for var, lev in cls.fields[k]:
                try:
                    da = cls.one(run, f, var, lev)
                    if da is not None: return k, da
                except Exception as e: print(f"  [gdps f{f:03d}] {k} {var}/{lev}: {type(e).__name__}: {str(e)[:80]}", flush=True)
            return k, None
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(6) as pool:
            for k, da in pool.map(get1, [k for k in sorted(set(need)) if k in cls.fields]):
                if da is not None: out[k] = da
        if "t2m" not in out and f == 0 and "t2m" in need: return None if not out else out
        # units: MSC mixes K/C, Pa/hPa, dam/m, fraction/percent: normalise by magnitude
        def fix(k, test, fn):
            if k in out and test(float(np.nanmean(out[k].values))): out[k] = out[k].copy(data=fn(out[k].values))
        for k in ("t2m", "d2m", "t850", "t925", "t700"): fix(k, lambda m: m < 100, lambda v: v + 273.15)
        fix("msl", lambda m: m < 2000, lambda v: v * 100)
        fix("z500", lambda m: abs(m) < 700, lambda v: v * 10)        # decametres -> metres
        fix("z700", lambda m: abs(m) < 400, lambda v: v * 10); fix("z850", lambda m: abs(m) < 200, lambda v: v * 10)
        fix("z1000", lambda m: abs(m) < 20, lambda v: v * 10)
        fix("tcc", lambda m: m <= 1.01, lambda v: v * 100)
        if "d2m" not in out and "t2m" in out:
            try:
                dep = cls.one(run, f, "DewPointDepression", "AGL-2m")
                if dep is not None: out["d2m"] = out["t2m"].copy(data=out["t2m"].values - dep.values)
            except Exception as e: print(f"  [gdps f{f:03d}] d2m depression: {type(e).__name__}: {str(e)[:80]}", flush=True)
        if "apcp" in out:
            if float(np.nanmax(out["apcp"].values)) < 2.0: pass    # already small values: metres of water -> mm below
            out["apcp"] = out["apcp"].copy(data=np.clip(out["apcp"].values, 0, None) * (1000.0 if float(np.nanmax(out["apcp"].values)) < 1.0 and float(np.nanmean(out["apcp"].values)) < 0.001 else 1.0))
            cls.ptype(run, f, out)
        return out
    @classmethod
    def ptype(cls, run, f, out):
        """Type from MSC's rain/snow/ice-pellet/freezing-rain accumulations (largest wins); falls back to a 2 m temperature rule."""
        pr = out["apcp"].values; got = {}
        for key, var in (("csnow", "Snow-Accum6h"), ("cicep", "IcePellets-Accum6h"), ("cfrzr", "FreezingRain-Accum6h")):
            try:
                da = cls.one(run, f, var, "Sfc")
                if da is not None: got[key] = np.clip(da.values, 0, None)
            except Exception: pass
        wet = pr > 0.05
        if got:
            sc = {k: np.where(wet, v, 0) for k, v in got.items()}
            rain = np.clip(pr - sum(sc.values()), 0, None)
            stack = np.stack([rain] + [sc.get(k, np.zeros_like(pr)) for k in ("csnow", "cicep", "cfrzr")]); top = stack.argmax(0)
            for i, k in enumerate(("crain", "csnow", "cicep", "cfrzr")): out[k] = out["apcp"].copy(data=((top == i) & wet).astype("float32"))
        elif "t2m" in out:
            t = out["t2m"].values
            out["csnow"] = out["apcp"].copy(data=(wet & (t <= 273.65)).astype("float32")); out["crain"] = out["apcp"].copy(data=(wet & (t > 273.65)).astype("float32"))
            out["cicep"] = out["apcp"].copy(data=np.zeros_like(pr, dtype="float32")); out["cfrzr"] = out["cicep"]

class _Regridded:
    """Short-range models on a Lambert grid (2-D lat/lon): put every field on a regular 0.04 degree lat/lon grid
    (nearest neighbour, points outside the model domain left empty) so the rest of the pipeline works unchanged."""
    GRID = (21.0, 53.0, 226.0, 299.0, .04)
    _ix = None
    @classmethod
    def regrid(cls, da):
        import xarray as xr
        la0, la1, lo0, lo1, d = cls.GRID
        lat = np.arange(la0, la1 + d / 2, d); lon = np.arange(lo0, lo1 + d / 2, d)
        if cls._ix is None or cls._ix[0] != da.shape:
            C = np.cos(np.deg2rad(37 if la0 < 40 else 60))                    # how much shorter a degree of longitude is there
            from scipy.spatial import cKDTree
            sl = np.asarray(da.latitude.values, "float64").ravel(); so = np.asarray(da.longitude.values, "float64").ravel() % 360
            tree = cKDTree(np.c_[sl, so * C])
            LA, LO = np.meshgrid(lat, lon, indexing="ij")
            dist, idx = tree.query(np.c_[LA.ravel(), LO.ravel() * C], k=1, workers=-1)
            cls._ix = (da.shape, idx.reshape(LA.shape), (dist > .08).reshape(LA.shape))
        _, idx, out = cls._ix
        v = np.asarray(da.values, "float32").ravel()[idx]; v[out] = np.nan
        return xr.DataArray(v, coords={"latitude": lat, "longitude": lon}, dims=("latitude", "longitude"))

class HRRR(_Regridded):
    id, name, res, meteo = "hrrr", "HRRR", "3 km", False
    hours = list(range(0, 19)) + list(range(21, 49, 3))      # hourly to 18 h, then every 3 h to 48 h (00/06/12/18z runs)
    run_step = 1; short = True; hourly_points = True             # every hourly run; the in-between runs only go to 18 h
    keep_hours = 12                                              # older runs kept on R2: the last 12 hours of runs, not a count
    @classmethod
    def hours_for(cls, run): return list(HRRR.hours) if run.hour % 6 == 0 else list(range(0, 19))
    params_only = ["refc", "t2m", "ptype", "ptype_d", "precip1", "wind10", "gust", "mslp", "cape", "d2m", "shear6", "srh1", "srh3", "stp", "uh", "hail", "wchill", "simir", "smoke", "smoke_col", "t925",
                   "qpf_tot", "snow_tot", "frzr_tot"]             # run totals straight from the model's own running totals (no adding up here)
    regions_only = ["conus"] + [k for k in US_REGIONS if k not in ("ak", "hi")] + ["c_" + k for k in ("buffalo", "nyc", "boston", "chicago", "minneapolis", "denver", "detroit", "philly", "dc", "pittsburgh", "cleveland", "saltlake")]
    fields = {"t2m": ":TMP:2 m above ground", "d2m": ":DPT:2 m above ground", "msl": ":MSLMA:mean sea level",
              "u10": ":UGRD:10 m above ground", "v10": ":VGRD:10 m above ground", "gust": ":GUST:surface", "cape": ":CAPE:surface",
              "pwat": ":PWAT:entire atmosphere", "tcc": ":TCDC:entire atmosphere", "z500": ":HGT:500 mb", "z1000": ":HGT:1000 mb",
              "t850": ":TMP:850 mb", "t925": ":TMP:925 mb", "refc": ":REFC:entire atmosphere", "apcp": "APCP", "apcp1": "APCP",
              "crain": ":CRAIN:surface", "csnow": ":CSNOW:surface", "cicep": ":CICEP:surface", "cfrzr": ":CFRZR:surface",
              "hlcy1": ":HLCY:1000-0 m above ground", "hlcy3": ":HLCY:3000-0 m above ground",
              "ushr6": ":VUCSH:0-6000 m above ground", "vshr6": ":VVCSH:0-6000 m above ground",
              "uh": ":MXUPHL:5000-2000 m above ground", "hail": ":HAIL:surface", "sbt": ":SBT124:top of atmosphere", "smoke": ":MASSDEN:8 m above ground", "smoke_col": ":COLMD:entire atmosphere",
              "qpf_tot": "APCP", "snow_tot": "WEASD", "frzr_tot": "FRZR"}      # running totals since the start of the run (mm of water)
    @staticmethod
    def acc_label(f):
        """How wgrib2 words "from the start to hour f" in the .idx: '0-30 hour acc', but '0-1 day acc' at 24 and '0-2 day acc' at 48."""
        return f"0-{f // 24} day acc" if f % 24 == 0 else f"0-{f} hour acc"
    @staticmethod
    def H(run, f):
        from herbie import Herbie
        return Herbie(run, model="hrrr", product="sfc", fxx=f, verbose=False, save_dir=os.environ.get("HERBIE_DIR", "/tmp/herbie"))
    @classmethod
    def latest_run(cls, now):
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=1)
        for k in range(6):
            c = t - dt.timedelta(hours=k)
            try:
                if cls.H(c, 0).grib: return c
            except Exception: pass
        raise RuntimeError("no recent HRRR run found")
    @classmethod
    def load(cls, run, f, need):
        H = cls.H(run, f)
        if not H.grib: return None
        out = {}
        for k in need:
            if k not in cls.fields: continue
            q = cls.fields[k]
            if k in ("apcp", "apcp1"):
                if f < 1: continue
                q = f":APCP:surface:{f - 1}-{f} hour acc"                    # the 1 h bucket
            if k in ("qpf_tot", "snow_tot", "frzr_tot"):
                if f < 1: continue
                q = f":{q}:surface:{cls.acc_label(f)}"                       # total since the start of the run
            for attempt in (1, 2):
                try:
                    ds = H.xarray(q, remove_grib=False)
                    if isinstance(ds, list): ds = next((d for d in ds if len(d.data_vars)), ds[0])
                    da = ds[list(ds.data_vars)[0]].squeeze(drop=True)
                    out[k] = cls.regrid(da)
                    break
                except Exception as e:
                    if attempt == 2: print(f"  [hrrr f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
        if "apcp" in out: out["apcp"] = out["apcp"] * 6.0      # the type-and-rate map reads apcp as a 6 h total; this keeps its in/hr scale right
        return out

class RRFS(_Regridded):
    """NOAA RRFS (replaced the NAM in late 2026), 3 km CONUS from NOMADS: surface fields from the 2dfld file and
    upper levels from prslev, fetched by HTTP Range from the .idx, then regridded like the HRRR."""
    id, name, res, meteo = "rrfs", "RRFS", "3 km", False
    hours = list(range(0, 19)) + list(range(21, 61, 3))       # hourly to 18 h, then every 3 h to 60 h
    run_step = 6; short = True; hourly_points = True
    params_only = HRRR.params_only; regions_only = HRRR.regions_only
    B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/rrfs/prod"
    fields = {"t2m": ("2dfld", ":TMP:2 m above ground:"), "d2m": ("2dfld", ":DPT:2 m above ground:"), "msl": ("2dfld", ":MSLET:mean sea level:"),
              "u10": ("2dfld", ":UGRD:10 m above ground:"), "v10": ("2dfld", ":VGRD:10 m above ground:"), "gust": ("2dfld", ":GUST:surface:"),
              "cape": ("2dfld", ":CAPE:surface:"), "pwat": ("2dfld", ":PWAT:entire atmosphere"), "tcc": ("2dfld", ":TCDC:entire atmosphere (considered as a single layer):"),
              "refc": ("2dfld", ":REFC:entire atmosphere"), "crain": ("2dfld", ":CRAIN:surface:"), "csnow": ("2dfld", ":CSNOW:surface:"),
              "cicep": ("2dfld", ":CICEP:surface:"), "cfrzr": ("2dfld", ":CFRZR:surface:"), "apcp": ("2dfld", None), "apcp1": ("2dfld", None),
              "qpf_tot": ("2dfld", "APCP"), "snow_tot": ("2dfld", "TSNOWP"),     # running totals since the start of the run (the RRFS files carry no freezing-rain total)
              "z500": ("prslev", ":HGT:500 mb:"), "z1000": ("prslev", ":HGT:1000 mb:"), "t850": ("prslev", ":TMP:850 mb:")}
    @classmethod
    def url(cls, run, f, kind): return f"{cls.B}/rrfs.{run:%Y%m%d}/{run:%H}/rrfs.t{run:%H}z.{kind}.3km.f{f:03d}.conus.grib2"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=2); t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(4):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 0, "2dfld") + ".idx", timeout=30).status_code == 200: return c
        raise RuntimeError("no recent RRFS run found")
    idx = AIGFS.__dict__["idx"]                                # the same .idx reader, bound to this class so it uses our url()
    @classmethod
    def load(cls, run, f, need):
        import requests, tempfile, xarray as xr
        rows = {k: cls.idx(run, f, k) for k in ("2dfld", "prslev")}
        if not rows["2dfld"]: return None
        out = {}
        for k in need:
            spec = cls.fields.get(k)
            if not spec or not rows.get(spec[0]): continue
            kind, m = spec
            if k in ("apcp", "apcp1"):
                if f < 1: continue
                m = f":APCP:surface:{f - 1}-{f} hour acc"
            if k in ("qpf_tot", "snow_tot", "asnow_tot"):
                if f < 1: continue
                m = f":{m}:surface:{HRRR.acc_label(f)}"
            for a, b, txt in rows[kind]:
                if m in txt:
                    try:
                        rng = f"bytes={a}-{b}" if b is not None else f"bytes={a}-"
                        resp = requests.get(cls.url(run, f, kind), headers={"Range": rng}, timeout=120); resp.raise_for_status()
                        with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as fh: fh.write(resp.content); fn = fh.name
                        try:
                            ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""})
                            out[k] = cls.regrid(ds[list(ds.data_vars)[0]].load().squeeze(drop=True))
                        finally:
                            try: os.remove(fn)
                            except Exception: pass
                    except Exception as e: print(f"  [rrfs f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
                    break
        if "apcp" in out: out["apcp"] = out["apcp"] * 6.0
        return out


class RGEM(_Regridded, GDPS):
    """Environment Canada RDPS ("RGEM"), 10 km over North America to 84 hours, from the same MSC data server as the
    CMC global; its rotated grid is put on a regular 0.1 degree latitude/longitude grid like the HRRR."""
    id, name, res, meteo = "rgem", "CMC RGEM", "10 km", False
    GRID = (18.0, 72.0, 190.0, 320.0, .1)
    hours = list(range(0, 85, 3)); run_step = 6; short = True
    regions_only = ["na", "conus"] + list(US_REGIONS)
    @staticmethod
    def H(run, f, var, lev):
        from herbie import Herbie
        return Herbie(run, model="rdps", variable=var, level=lev, fxx=f, verbose=False, save_dir=os.environ.get("HERBIE_DIR", "/tmp/herbie"))
    @classmethod
    def latest_run(cls, now):
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3)
        t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(6):
            c = t - dt.timedelta(hours=6 * k)
            try:
                if cls.H(c, 0, "AirTemp", "AGL-2m").grib: return c
            except Exception: pass
        raise RuntimeError("no recent RDPS run found")
    @classmethod
    def one(cls, run, f, var, lev):
        H = cls.H(run, f, var, lev)
        if not H.grib: return None
        ds = H.xarray(remove_grib=False)
        if isinstance(ds, list): ds = ds[0]
        return cls.regrid(ds[list(ds.data_vars)[0]].load().squeeze(drop=True))
    @classmethod
    def load(cls, run, f, need):
        return GDPS.load.__func__(cls, run, f, need)

class NBM(_Regridded):
    """National Blend of Models (NWS): the blend of every model that the NWS forecast starts from, 2.5 km over the
    lower 48, every 6 hours to day 11. Its own snowfall amounts (not 10:1), temperature, wind and cloud cover."""
    id, name, res, meteo = "nbm", "NBM (National Blend)", "2.5 km", False
    hours = list(range(6, 265, 6)); run_step = 6
    acc = True
    acc_need = ["apcp", "asnow", "fice", "t2m"]
    params_only = ["t2m", "d2m", "t2m_anom", "hiday", "loday", "wind10", "gust", "cloud", "precip6", "qpf24", "qpf_tot", "snow6", "snow24", "snow_tot", "ice_tot"]
    regions_only = ["conus"] + [k for k in US_REGIONS if k not in ("ak", "hi")]
    fields = {"t2m": ":TMP:2 m above ground:", "d2m": ":DPT:2 m above ground:", "gust": ":GUST:10 m above ground:", "tcc": ":TCDC:surface:",
              "wspd": ":WIND:10 m above ground:", "wdir": ":WDIR:10 m above ground:", "apcp": "APCP6", "asnow": "ASNOW6", "fice": "FICEAC6",      # (its ice buildup is NOAA's own)
              "dmax": ":TMAX:2 m above ground:", "dmin": ":TMIN:2 m above ground:",      # the day's high (at 00Z) and the night's low (at 12Z), 12-hour windows
              "u10": "derived", "v10": "derived"}
    B = "https://noaa-nbm-grib2-pds.s3.amazonaws.com"
    @classmethod
    def url(cls, run, f): return f"{cls.B}/blend.{run:%Y%m%d}/{run:%H}/core/blend.t{run:%H}z.core.f{f:03d}.co.grib2"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=2); t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(6):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 264) + ".idx", timeout=30).status_code == 200: return c
        raise RuntimeError("no recent NBM run found")
    @classmethod
    def load(cls, run, f, need):
        import requests, tempfile, xarray as xr
        r = requests.get(cls.url(run, f) + ".idx", timeout=60)
        if r.status_code != 200: return None
        L_ = [x.split(":") for x in r.text.strip().splitlines()]
        rows = [(int(a[1]), (int(b[1]) - 1) if b else None, ":" + ":".join(a[3:])) for a, b in zip(L_, L_[1:] + [None])]
        want = set(need)
        if "u10" in want or "v10" in want: want |= {"wspd", "wdir"}
        out = {}
        for k in sorted(want):
            q = cls.fields.get(k)
            if not q or q == "derived": continue
            if q == "APCP6": pats = [f":APCP:surface:{f - 6}-{f} hour acc fcst:"]
            elif q == "FICEAC6": pats = [f":FICEAC:surface:{f - 6}-{f} hour acc fcst:"]
            elif q == "ASNOW6": pats = [f":ASNOW:surface:{f - 6}-{f} hour acc fcst:"]
            else: pats = [q]
            hit = next(((a, b) for a, b, txt in rows if any(p in txt for p in pats) and "prob" not in txt and "std dev" not in txt), None)
            if not hit: continue
            try:
                a, b = hit; rg = requests.get(cls.url(run, f), headers={"Range": f"bytes={a}-{b}" if b is not None else f"bytes={a}-"}, timeout=120); rg.raise_for_status()
                with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as fh: fh.write(rg.content); fn = fh.name
                try:
                    ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""})
                    out[k] = cls.regrid(ds[list(ds.data_vars)[0]].load().squeeze(drop=True))
                    ds.close()
                finally:
                    try: os.remove(fn)
                    except Exception: pass
            except Exception as e: print(f"  [nbm f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
        if "wspd" in out and "wdir" in out:                     # wind speed and direction -> the two wind components
            d = np.radians(out["wdir"].values); sp = out["wspd"].values
            out["u10"] = out["wspd"].copy(data=(-sp * np.sin(d)).astype("float32")); out["v10"] = out["wspd"].copy(data=(-sp * np.cos(d)).astype("float32"))
        return out

class ICON:
    """DWD ICON global (13 km icosahedral grid), nearest-point regridded onto a 0.2 degree latitude/longitude grid."""
    id, name, res, meteo = "icon", "ICON", "0.2°", False
    hours = list(range(0, 181, 6))
    acc = True                                               # total precipitation and 10:1 snowfall, from DWD's running totals of precipitation and of snow
    acc_need = ["apcp", "snowb", "t2m"]
    acc_skip = ("snow_kuch", "sleet_tot", "frzr_tot")        # only one level of temperature aloft is read, and DWD gives no sleet or freezing rain totals
    derived = ("crain", "csnow", "cicep", "cfrzr", "snowb")
    B = "https://opendata.dwd.de/weather/nwp/v1/m/icon/p/"
    # standard key -> (DWD variable, pressure level in Pa or None)
    fields = {"t2m": ("T_2M", None), "d2m": ("TD_2M", None), "msl": ("PMSL", None), "u10": ("U_10M", None), "v10": ("V_10M", None),
              "gust": ("VMAX_10M", None), "tcc": ("CLCT", None), "cape": ("CAPE_ML", None), "apcp": ("TOT_PREC", None),
              "t925": ("T", 92500), "t850": ("T", 85000), "z500": ("FI", 50000), "z1000": ("FI", 100000), "u250": ("U", 25000), "v250": ("V", 25000),
              **{f"{c}{l}": (c.upper(), l * 100) for c in "uv" for l in VORT_LEVELS}, "z700": ("FI", 70000), "z850": ("FI", 85000)}
    LAT = np.arange(-90, 90.01, 0.2); LON = np.arange(0, 360, 0.2)
    _idx = None
    @classmethod
    def hours_for(cls, run): return list(range(0, 121, 6)) if run.hour in (6, 18) else list(range(0, 181, 6))      # DWD stops the 06Z and 18Z runs at 5 days
    @classmethod
    def url(cls, run, f, var, lev=None):
        r = f"r/{run:%Y-%m-%dT%H}%3A00/s/PT{f:03d}H00M.grib2"
        return cls.B + var + ("/lvt1/100/lv1/%d/" % lev if lev else "/") + r
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3)
        t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(8):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 0, "T_2M"), timeout=30).status_code == 200: return c
        raise RuntimeError("no recent ICON run found")
    @classmethod
    def values(cls, url):
        import requests, tempfile, time, xarray as xr
        t0 = time.time()
        for k in range(4):
            try: r = requests.get(url, timeout=(30, 90)); break
            except requests.RequestException as e:
                print(f"  [icon] retry {k+1}: {type(e).__name__}", flush=True)
                if k == 3: raise
                time.sleep(3)
        print(f"  [icon] GET {url[len(cls.B):][:70]} -> {r.status_code} {len(r.content)>>10} KB in {time.time()-t0:.1f}s", flush=True)
        if r.status_code != 200: return None
        with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as fh: fh.write(r.content); fn = fh.name
        try:
            ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""})
            return np.asarray(ds[list(ds.data_vars)[0]].values, dtype="float32").ravel()
        finally:
            try: os.remove(fn)
            except Exception: pass
    @classmethod
    def index(cls, run):
        """For every target grid point, the index of the nearest ICON cell (cached on disk; the grid never changes)."""
        if cls._idx is not None: return cls._idx
        fn = os.path.join(os.environ.get("HERBIE_DIR", "/tmp/herbie"), "icon_idx_0p2.npy")
        if os.path.exists(fn):
            try: cls._idx = np.load(fn); return cls._idx
            except Exception: pass
        from scipy.spatial import cKDTree
        clat = cls.values(cls.url(run, 0, "CLAT")); clon = cls.values(cls.url(run, 0, "CLON"))
        print(f"  [icon] CLAT range {np.nanmin(clat):.3f}..{np.nanmax(clat):.3f}  CLON range {np.nanmin(clon):.3f}..{np.nanmax(clon):.3f}  n={clat.size}", flush=True)
        rad = np.nanmax(np.abs(clat)) <= 1.6                              # radians if |lat| never exceeds pi/2
        la, lo = (np.degrees(clat), np.degrees(clon)) if rad else (clat, clon)
        def xyz(la, lo):
            la, lo = np.radians(la), np.radians(lo); return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)
        LO, LA = np.meshgrid(cls.LON, cls.LAT)
        import time; t0 = time.time()
        tree = cKDTree(xyz(la, lo)); print(f"  [icon] tree built in {time.time()-t0:.1f}s", flush=True)
        _, idx = tree.query(xyz(LA.ravel(), LO.ravel()), workers=1); print(f"  [icon] nearest-cell query done in {time.time()-t0:.1f}s", flush=True)
        idx = idx.reshape(LA.shape).astype("int32")
        os.makedirs(os.path.dirname(fn), exist_ok=True); np.save(fn, idx)
        cls._idx = idx; return idx
    @classmethod
    def grid(cls, run, vals):
        import xarray as xr
        return xr.DataArray(vals[cls.index(run)], coords={"latitude": cls.LAT, "longitude": cls.LON}, dims=("latitude", "longitude"))
    @classmethod
    def get(cls, run, f, var, lev=None):
        v = cls.values(cls.url(run, f, var, lev))
        return None if v is None else v
    @classmethod
    def load(cls, run, f, need):
        probe = cls.values(cls.url(run, f, "T_2M"))
        if probe is None: return None
        raw = {"t2m": probe}
        for k in sorted(set(need)):
            if k in raw or k not in cls.fields or k == "apcp": continue
            var, lev = cls.fields[k]
            try:
                v = cls.get(run, f, var, lev)
                if v is not None: raw[k] = v
            except Exception as e: print(f"  [icon f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
        for k in ("z500", "z1000", "z700", "z850"):
            if k in raw: raw[k] = raw[k] / 9.80665                       # geopotential -> geopotential height
        out = {k: cls.grid(run, v) for k, v in raw.items()}
        if "apcp" in need and f >= 6:
            try: cls.precip(run, f, out)
            except Exception as e: print(f"  [icon f{f:03d}] precip: {type(e).__name__}: {str(e)[:90]}", flush=True)
        return out
    @classmethod
    def precip(cls, run, f, out):
        """6 hour precipitation from the running total; type from the snow share of the running rain and snow totals."""
        def cum(ff, vars_):
            acc = None
            for v in vars_:
                x = cls.get(run, ff, v)
                if x is None: return None
                acc = x if acc is None else acc + x
            return acc
        t1, t0 = cum(f, ["TOT_PREC"]), (cum(f - 6, ["TOT_PREC"]) if f > 6 else 0)
        if t1 is None or t0 is None: return
        G = cls.grid
        pr_raw = np.clip(t1 - t0, 0, None); out["apcp"] = G(run, pr_raw); pr = out["apcp"].values
        snow = None
        try:
            s1, s0 = cum(f, ["SNOW_GSP", "SNOW_CON"]), (cum(f - 6, ["SNOW_GSP", "SNOW_CON"]) if f > 6 else 0)
            if s1 is not None and s0 is not None: snow = G(run, np.clip(s1 - s0, 0, None)).values
        except Exception: snow = None
        t = out["t2m"].values; wet = pr > 0.05
        if snow is None: fr = np.where(wet, np.interp(t, [272.15, 275.15], [1, 0]), 0)
        else: fr = np.where(wet, snow / np.maximum(pr, 1e-6), 0)
        # melted snow of these 6 hours: DWD's own amount (never more than all the precipitation), or the share guessed from the temperature
        out["snowb"] = out["apcp"].copy(data=(np.minimum(snow, pr) if snow is not None else pr * fr).astype("float32"))
        cf = {"csnow": wet & (fr >= .7), "cicep": wet & (fr >= .3) & (fr < .7), "cfrzr": wet & (fr < .3) & (t <= 273.15)}
        cf["crain"] = wet & (fr < .3) & ~cf["cfrzr"]
        for k, m in cf.items(): out[k] = out["t2m"].copy(data=m.astype("float32"))

def acc_words(a, b):
    """How wgrib2 words an accumulation from hour a to hour b in an .idx: '18-24 hour', but '0-1 day' / '1-2 day'
    when both ends are whole days."""
    return f"{a // 24}-{b // 24} day" if a % 24 == 0 and b % 24 == 0 else f"{a}-{b} hour"

def _range_field(url, a, b):
    """One GRIB message fetched by byte range and decoded (any grid)."""
    import requests, tempfile, xarray as xr
    resp = requests.get(url, headers={"Range": f"bytes={a}-{b}" if b is not None else f"bytes={a}-"}, timeout=120); resp.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as fh: fh.write(resp.content); fn = fh.name
    try:
        ds = xr.open_dataset(fn, engine="cfgrib", backend_kwargs={"indexpath": ""})
        da = ds[list(ds.data_vars)[0]].load().squeeze(drop=True); ds.close(); return da
    finally:
        try: os.remove(fn)
        except Exception: pass

class GFSWave:
    """NOAA GFS-Wave (the WAVEWATCH III wave model run with every GFS), global 0.25 degree grid, from NOAA's open copy
    on Amazon: wave height, peak period, swell and the 10 m wind over the oceans. No values over land; the Great Lakes are
    only roughly covered at this grid size (NOAA runs a separate, finer wave model for them)."""
    id, name, res, meteo = "gfswave", "GFS-Wave", "0.25°", False
    hours = list(range(0, 121, 3)) + list(range(126, 241, 6))     # every 3 hours to day 5, then every 6 to day 10
    regions_only = ["na", "conus", "east", "seast", "neast", "newengland", "midatl", "carolinas", "deepsouth", "scentral", "glakes"]
    params_only = ["wave_h", "wave_p", "swell_h"]
    B = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
    fields = {"htsgw": ":HTSGW:surface:", "perpw": ":PERPW:surface:", "swell1": ":SWELL:1 in sequence:", "u10": ":UGRD:surface:", "v10": ":VGRD:surface:"}
    @classmethod
    def url(cls, run, f, kind=None): return f"{cls.B}/gfs.{run:%Y%m%d}/{run:%H}/wave/gridded/gfswave.t{run:%H}z.global.0p25.f{f:03d}.grib2"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3)
        t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(8):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 0) + ".idx", timeout=30).status_code == 200: return c
        raise RuntimeError("no recent GFS-Wave run found")
    idx = AIGFS.__dict__["idx"]
    @classmethod
    def load(cls, run, f, need):
        rows = cls.idx(run, f, None)
        if not rows: return None
        def get1(k):
            hit = next(((a, b) for a, b, txt in rows if cls.fields[k] in txt), None)
            if not hit: return k, None
            for attempt in (1, 2):
                try: return k, _ECMWFOpen.norm(_range_field(cls.url(run, f), *hit))
                except Exception as e:
                    if attempt == 2: print(f"  [gfswave f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
            return k, None
        from concurrent.futures import ThreadPoolExecutor
        out = {}
        with ThreadPoolExecutor(5) as pool:
            for k, da in pool.map(get1, [k for k in sorted(set(need)) if k in cls.fields]):
                if da is not None: out[k] = da
        return out or None

class CFS:
    """Seasonal outlook: NOAA's CFSv2, the average of its last 12 runs (3 days) for each of the next 5 months. The model
    leans warm or cold in some places, so each month is compared with what the same model said at the same time of year in
    the last 8 years, not with observed normals (against those, whole regions came out wrong)."""
    id, name, res, meteo = "cfs", "CFSv2 Seasonal", "1°", False
    long = True; hours = [24 * 30 * k for k in range(1, 6)]
    regions_only = ["conus", "na"]; params_only = ["t2m_mon"]
    fields = {"t2m_mon": "derived"}
    B = "https://noaa-cfs-pds.s3.amazonaws.com"; YEARS = 8; keep_runs = 3
    @classmethod
    def url(cls, t, m): return f"{cls.B}/cfs.{t:%Y%m%d}/{t:%H}/monthly_grib_01/flxf.01.{t:%Y%m%d%H}.{m:%Y%m}.avrg.grib.grb2"
    @staticmethod
    def month(run, k):
        y, m = divmod(run.year * 12 + run.month - 1 + k, 12); return dt.datetime(y, m + 1, 15, 12)
    @classmethod
    def hours_for(cls, run): return [int((cls.month(run, k) - run).total_seconds() // 3600) for k in range(1, 6)]
    @classmethod
    def when(cls, run, f): return f"{run + dt.timedelta(hours=f):%B %Y}"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
        for k in range(6):
            c = t - dt.timedelta(days=k)
            if requests.head(cls.url(c, cls.month(c, 5)) + ".idx", timeout=30).status_code == 200: return c
        raise RuntimeError("no recent CFS run found")
    @classmethod
    def one(cls, t, m):
        """2 m temperature (K) of one run for one month, or None."""
        import requests
        u = cls.url(t, m)
        for k in range(2):
            try:
                r = requests.get(u + ".idx", timeout=30)
                if r.status_code != 200: return None
                L_ = [x.split(":") for x in r.text.strip().splitlines()]; i = next(i for i, x in enumerate(L_) if x[3] == "TMP" and x[4] == "2 m above ground")
                return _range_field(u, int(L_[i][1]), int(L_[i + 1][1]) - 1 if i + 1 < len(L_) else None)
            except Exception as e:
                if k: print(f"  [cfs {t:%Y%m%d%H} {m:%Y%m}] {type(e).__name__}: {str(e)[:80]}", flush=True)
        return None
    @classmethod
    def load(cls, run, f, need):
        from concurrent.futures import ThreadPoolExecutor
        m = run + dt.timedelta(hours=f); now = [run - dt.timedelta(hours=6 * k) for k in range(12)]; old = []
        for y in range(1, cls.YEARS + 1):
            for t in now[::2]:
                try: old.append((y, t.replace(year=t.year - y), m.replace(year=m.year - y)))
                except ValueError: pass                                   # Feb 29
        with ThreadPoolExecutor(16) as ex:
            A = [x for x in ex.map(lambda t: cls.one(t, m), now) if x is not None]
            O = [(y, x) for (y, _, _), x in zip(old, ex.map(lambda q: cls.one(q[1], q[2]), old)) if x is not None]
        by = {}
        for y, x in O: by.setdefault(y, []).append(x.values)
        by = {y: np.mean(v, 0) for y, v in by.items() if len(v) >= 3}
        if len(A) < 8 or len(by) < 6: raise RuntimeError(f"CFS: only {len(A)} runs now and {len(by)} earlier years")
        g = A[0]; d = np.mean([x.values for x in A], 0) - np.mean(list(by.values()), 0)
        return {"t2m_mon": _ECMWFOpen.norm(g.copy(data=d.astype("float32")))}

class GFSSat:
    """What the GFS would look like from space: NOAA's simulated GOES infrared picture of every GFS run (clean window channel,
    cloud-top temperature). Its files come out about 6 minutes after the GFS hour itself and stop at day 7.5, so it is drawn
    as a model of its own and never holds up the GFS maps."""
    id, name, res, meteo = "gfssat", "GFS Satellite", "0.25°", False
    hours = list(range(0, 181, 6))
    regions_only = ["na"] + _BIG
    params_only = ["simir"]
    fields = {"sbt": ":SBTAGR13:"}          # GOES-R band 13
    @classmethod
    def url(cls, run, f, kind=None): return f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.goessimpgrb2.0p25.f{f:03d}"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3); t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(8):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 0) + ".idx", timeout=30).status_code == 200: return c
        raise RuntimeError("no recent GFS satellite run found")
    idx = AIGFS.__dict__["idx"]
    @classmethod
    def load(cls, run, f, need):
        hit = next(((a, b) for a, b, txt in (cls.idx(run, f, None) or []) if cls.fields["sbt"] in txt), None)
        return {"sbt": _ECMWFOpen.norm(_range_field(cls.url(run, f), *hit))} if hit else None

class GFSPlus(GFS):
    """GFS "More maps": the forecaster maps in EXTRA_PARAMS, from the same GFS files. A model of its own so it can wait:
    plan.py starts it only once the GFS run itself is complete on the site, it rides with the ensemble builds, and the
    server and the fast lanes never draw it."""
    id, name, res, meteo = "gfsplus", "GFS More Maps", "0.25°", False
    acc = False; extras = True; parent = "gfs"
    regions_only = ["na"] + _BIG
    params_only = ["tadv850", "fgen700", "rhmid", "pwat_anom", "heatidx", "lapse75", "mlcape", "mucape", "scp"]
    fields = {**GFS.fields, "t500": ":TMP:500 mb", "r700": ":RH:700 mb", "r500": ":RH:500 mb", "r300": ":RH:300 mb",
              "mlcape": ":CAPE:90-0 mb above ground", "mucape": ":CAPE:255-0 mb above ground"}

class IFSPlus(IFS):
    """Euro "More maps", same idea as GFSPlus (no CAPE kinds or supercell maps: ECMWF's free files have no helicity)."""
    id, name, meteo = "ifsplus", "Euro More Maps", False
    acc = False; extras = True; parent = "ifs"
    regions_only = ["na"] + _BIG
    params_only = ["tadv850", "fgen700", "rhmid", "pwat_anom", "heatidx", "lapse75"]
    fields = {**IFS.fields, "t500": ("t", "pl", 500), "r700": ("r", "pl", 700), "r500": ("r", "pl", 500), "r300": ("r", "pl", 300)}

class RRFSPlus(RRFS):
    """RRFS "More maps": severe weather, winter and upper-air maps from the same RRFS files, a companion model like GFSPlus."""
    id, name = "rrfsplus", "RRFS More Maps"
    acc = False; extras = True; parent = "rrfs"; hourly_points = False; keep_runs = 1
    regions_only = list(_BIG)
    params_only = ["mlcape", "mucape", "cin", "shear6", "srh1", "srh3", "scp", "stp", "uh", "hail", "lapse75", "snow_own", "fgen700", "tadv850", "t925", "t850", "z500", "vort500", "jet250", "rhmid", "pwat", "simir", "smoke"]
    fields = {**RRFS.fields, "t925": ("prslev", ":TMP:925 mb:"), "cin": ("2dfld", ":CIN:surface:"), "mlcape": ("2dfld", ":CAPE:90-0 mb above ground:"), "mucape": ("2dfld", ":CAPE:255-0 mb above ground:"),
              "hlcy1": ("2dfld", ":HLCY:1000-0 m above ground:"), "hlcy3": ("2dfld", ":HLCY:3000-0 m above ground:"), "ushr6": ("2dfld", ":VUCSH:0-6000 m above ground:"), "vshr6": ("2dfld", ":VVCSH:0-6000 m above ground:"),
              "uh": ("2dfld", ":MXUPHL:5000-2000 m above ground:"), "hail": ("2dfld", ":HAIL:surface:"), "asnow_tot": ("2dfld", "ASNOW"), "sbt": ("2dfld", ":BRTEMP:top of atmosphere:"), "smoke": ("2dfld", ":MASSDEN:8 m above ground:"),
              **{f"{k}{p}": ("prslev", f":{v}:{p} mb:") for p in (250, 300, 500, 700, 850) for k, v in (("t", "TMP"), ("u", "UGRD"), ("v", "VGRD"), ("z", "HGT"), ("r", "RH"))}}
    @classmethod
    def load(cls, run, f, need):
        from scipy.ndimage import gaussian_filter
        out = super().load(run, f, need)
        for k in (out or {}):                                  # at 3 km the height lines are ragged over mountains: smooth them to about 20 km
            if re.fullmatch(r"z\d+", k): out[k] = out[k].copy(data=gaussian_filter(out[k].values, 5, mode="nearest"))
        return out

class REFS(_Regridded):
    """NOAA REFS (Rapid Refresh Ensemble Forecast System: 14 runs of the 3 km RRFS; it replaced the HREF), from NOMADS.
    The ensemble's own summary files are used: the mean, the "probability-matched mean" for radar and rain (keeps the
    sharp cores an ordinary average smears out), the spread, and NOAA's ready-made chance maps."""
    id, name, res, meteo, ens = "refs", "NOAA REFS", "3 km", False, True
    hours = list(range(1, 19)) + list(range(21, 61, 3))        # hourly to 18 h, then every 3 h to 60 h (there is no hour 0)
    run_step = 6; short = True; spread = True
    regions_only = HRRR.regions_only
    derived = ("z1000",)
    params_only = ["refc", "precip1", "ptype", "ptype_d", "t2m", "d2m", "wind10", "mslp", "cape", "pwat", "cloud", "srh3", "uh", "wchill", "t925", "t2m_spread", "mslp_spread",
                   "pr_refc40", "pr_uh75", "pr_ltng", "pr_wind35", "pr_q6", "pr_q24", "pr_s6", "pr_s24", "pr_s24b", "pr_frz"]
    B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/refs/prod"
    # key -> (file kind, [texts that must all be in the .idx line]); {w1} {w6} {w24} = the 1, 6 and 24 hour windows ending at this hour
    fields = {"t2m": ("mean", [":TMP:2 m above ground:"]), "d2m": ("mean", [":DPT:2 m above ground:"]), "msl": ("mean", [":MSLET:mean sea level:"]),
              "u10": ("mean", [":UGRD:10 m above ground:"]), "v10": ("mean", [":VGRD:10 m above ground:"]), "cape": ("mean", [":CAPE:surface:"]),
              "pwat": ("mean", [":PWAT:entire atmosphere"]), "tcc": ("mean", [":TCDC:entire atmosphere"]), "z500": ("mean", [":HGT:500 mb:"]), "t925": ("mean", [":TMP:925 mb:"]),
              "hlcy3": ("mean", [":HLCY:3000-0 m above ground:"]),
              "crain": ("mean", [":CRAIN:surface:"]), "csnow": ("mean", [":CSNOW:surface:"]), "cicep": ("mean", [":CICEP:surface:"]), "cfrzr": ("mean", [":CFRZR:surface:"]),
              "apcp": ("mean", [":APCP:surface:{w1} acc fcst:"]), "apcp1": ("pmmn", [":APCP:surface:{w1} acc fcst:"]),
              "refc": ("pmmn", [":REFC:entire atmosphere"]), "uh": ("pmmn", [":MXUPHL:5000-2000 m above ground:"]),
              "pr_refc40": ("prob", [":REFC:entire atmosphere", ":prob >40:"]), "pr_uh75": ("prob", [":MXUPHL:5000-2000 m above ground:", ":prob >75:"]),
              "pr_ltng": ("prob", [":LTNG:", ":prob >0.08:"]), "pr_wind35": ("prob", [":WIND:10 m above ground:", ":prob >15.4:"]),
              "pr_frz": ("prob", [":TMP:2 m above ground:", ":prob <273.15:"]),
              "pr_q6": ("prob", [":APCP:surface:{w6} acc fcst:", ":prob >12.7:"]), "pr_q24": ("prob", [":APCP:surface:{w24} acc fcst:", ":prob >25.4:"]),
              "pr_s6": ("prob", [":ASNOW:surface:{w6} acc fcst:", ":prob >0.025:"]), "pr_s24": ("prob", [":ASNOW:surface:{w24} acc fcst:", ":prob >0.076:"]),
              "pr_s24b": ("prob", [":ASNOW:surface:{w24} acc fcst:", ":prob >0.152:"])}
    @classmethod
    def url(cls, run, f, kind): return f"{cls.B}/refs.{run:%Y%m%d}/{run:%H}/ensprod/refs.t{run:%H}z.{kind}.f{f:02d}.conus.grib2"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=2); t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(5):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 1, "mean") + ".idx", timeout=30).status_code == 200: return c
        raise RuntimeError("no recent REFS run found")
    idx = AIGFS.__dict__["idx"]
    @classmethod
    def load(cls, run, f, need):
        words = {"w1": acc_words(f - 1, f), "w6": acc_words(f - 6, f) if f >= 6 else None, "w24": acc_words(f - 24, f) if f >= 24 else None}
        want = {}
        for k in set(need):
            base = k[:-2] if k.endswith("_s") else k
            spec = cls.fields.get(base)
            if not spec: continue
            kind, pats = ("sprd", spec[1]) if k.endswith("_s") else spec
            if any("{" + w + "}" in p_ and words[w] is None for p_ in pats for w in words): continue       # this window does not exist yet (hour 3 has no 6 h total)
            want[k] = (kind, [p_.format(**{w: v or "" for w, v in words.items()}) for p_ in pats])
        if any(k in need for k in ("z1000",)): want.setdefault("msl", cls.fields["msl"]); want.setdefault("t2m", cls.fields["t2m"])
        rows = {kind: cls.idx(run, f, kind) for kind in sorted({v[0] for v in want.values()} | {"mean"})}
        if not rows.get("mean"): return None
        def get1(k):
            kind, pats = want[k]
            hit = next(((a, b) for a, b, txt in rows.get(kind) or [] if all(p_ in txt for p_ in pats)), None)
            if not hit: return k, None
            for attempt in (1, 2):
                try: return k, _range_field(cls.url(run, f, kind), *hit)
                except Exception as e:
                    if attempt == 2: print(f"  [refs f{f:02d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True); _ens.missed(k)
            return k, None
        from concurrent.futures import ThreadPoolExecutor
        raw = {}
        with ThreadPoolExecutor(6) as pool:
            for k, da in pool.map(get1, sorted(want)):
                if da is not None: raw[k] = da
        out = {k: cls.regrid(da) for k, da in raw.items()}                     # regridding shares one cached index, so it runs after the threads
        for k in [k for k in out if k.startswith("pr_")]:                      # NOAA's chance fields come in percent
            if float(np.nanmax(out[k].values)) > 1.01: out[k] = out[k] / 100.0
        if all(k in out for k in ("crain", "csnow", "cicep", "cfrzr")):        # share of members with each type -> the most common type
            st = np.stack([np.nan_to_num(out[k].values) for k in ("crain", "csnow", "cicep", "cfrzr")]); mx = st.max(0)
            if float(mx.max()) > 1.01: st = st / 100.0; mx = mx / 100.0
            top = st.argmax(0)
            for i, k in enumerate(("crain", "csnow", "cicep", "cfrzr")): out[k] = out[k].copy(data=((top == i) & (mx >= 0.25)).astype("float32"))
        if "apcp" in out: out["apcp"] = out["apcp"] * 6.0                      # the type-and-rate map reads apcp as a 6 h total; this keeps its in/hr scale right
        if "msl" in out and "t2m" in out:                                      # no 1000 mb height in the files: the usual estimate from sea-level pressure and temperature
            out["z1000"] = out["msl"].copy(data=(29.27 * out["t2m"].values * np.log(np.clip(out["msl"].values, 8e4, 1.1e5) / 1e5)).astype("float32"))
        return out

class UKMO:
    """UK Met Office global model (Unified Model, about 10 km), from the Met Office's open data on Amazon (CC BY-SA 4.0).
    One NetCDF file per field and time: surface fields are small whole files, upper-air files hold every level, so only
    the level wanted is read (HTTP range requests). 00z and 12z run 7 days, 06z and 18z about 3 days."""
    id, name, res, meteo = "ukmo", "UKMO Global", "10 km", True
    run_step = 6; acc = True
    skip_groups = ("States",)        # North America, the US and the US regions; no per-state zooms (keeps a run quick to draw)
    hours = list(range(0, 169, 6))
    @classmethod
    def hours_for(cls, run): return list(range(0, 169, 6)) if run.hour in (0, 12) else list(range(0, 67, 6))
    derived = ("crain", "csnow", "cicep", "cfrzr", "u10", "v10", "u250", "v250", "apcp", "snowb")
    acc_need = ["apcp", "snowb", "crain", "csnow", "cicep", "cfrzr", "t2m", "t850"]
    B = "https://met-office-atmospheric-model-data.s3.amazonaws.com/global-deterministic-10km"
    # key -> (file name, pressure level in Pa or None)
    fields = {"t2m": ("temperature_at_screen_level", None), "d2m": ("temperature_of_dew_point_at_screen_level", None), "msl": ("pressure_at_mean_sea_level", None),
              "gust": ("wind_gust_at_10m", None), "tcc": ("cloud_amount_of_total_cloud", None), "cape": ("CAPE_surface", None),
              "wspd": ("wind_speed_at_10m", None), "wdir": ("wind_direction_at_10m", None),
              "z500": ("geopotential_height_on_pressure_levels", 50000), "z1000": ("geopotential_height_on_pressure_levels", 100000),
              "t925": ("temperature_on_pressure_levels", 92500), "t850": ("temperature_on_pressure_levels", 85000), "w250": ("wind_speed_on_pressure_levels", 25000), "d250": ("wind_direction_on_pressure_levels", 25000)}
    @classmethod
    def url(cls, run, f, name):
        v = run + dt.timedelta(hours=f)
        return f"{cls.B}/{run:%Y%m%dT%H%M}Z/{v:%Y%m%dT%H%M}Z-PT{f:04d}H00M-{name}.nc"
    @classmethod
    def latest_run(cls, now):
        import requests
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=5); t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(6):
            c = t - dt.timedelta(hours=6 * k)
            if requests.head(cls.url(c, 0, "temperature_at_screen_level"), timeout=30).status_code == 200: return c
        raise RuntimeError("no recent UKMO run found")
    @staticmethod
    def _var(ds):
        return next(v for v in ds.data_vars if ds[v].dims[-2:] == ("latitude", "longitude") and v != "flag")
    @classmethod
    def whole(cls, run, f, name):
        """A surface field: the whole (small) file. None when it is not published yet."""
        import requests, io, xarray as xr
        for attempt in (1, 2, 3):
            try:
                r = requests.get(cls.url(run, f, name), timeout=(20, 120))
                if r.status_code in (403, 404): return None
                r.raise_for_status()
                with xr.open_dataset(io.BytesIO(r.content), engine="h5netcdf") as ds:
                    return _ECMWFOpen.norm(ds[cls._var(ds)].load().astype("float32"))
            except Exception as e:
                if attempt == 3: print(f"  [ukmo f{f:03d}] {name}: {type(e).__name__}: {str(e)[:90]}", flush=True)
                else: time.sleep(2)
        return None
    @classmethod
    def levels(cls, run, f, name, levs):
        """Chosen pressure levels (Pa) of an upper-air file, read by range requests: {level: field}."""
        import fsspec, xarray as xr
        for attempt in (1, 2):
            try:
                with fsspec.open(cls.url(run, f, name), block_size=1 << 20).open() as fh:
                    with xr.open_dataset(fh, engine="h5netcdf") as ds:
                        da = ds[cls._var(ds)]
                        return {lv_: _ECMWFOpen.norm(da.sel(pressure=lv_).load().astype("float32")) for lv_ in levs}
            except FileNotFoundError: return {}
            except Exception as e:
                if attempt == 2: print(f"  [ukmo f{f:03d}] {name}: {type(e).__name__}: {str(e)[:90]}", flush=True)
        return {}
    @classmethod
    def bucket(cls, run, f, name):
        """The 6 hours ending at f of an accumulation (metres of water): hourly files to hour 54, 3-hourly to 144, then 6-hourly."""
        if f <= 54: parts = [(h, "PT01H") for h in range(f - 5, f + 1)]
        elif f <= 144: parts = [(f - 3, "PT03H" if f - 3 > 54 else None), (f, "PT03H")]
        else: parts = [(f, "PT06H")]
        if any(k is None for _, k in parts):                                    # hour 57 = hours 52-54 (hourly) + 55-57 (3-hourly): only for steps not on the 6 h grid
            return None
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(6) as pool: got = list(pool.map(lambda x: cls.whole(run, x[0], f"{name}-{x[1]}"), parts))
        if any(g is None for g in got): return None
        tot = got[0]
        for g in got[1:]: tot = tot + g.values
        return tot
    @classmethod
    def load(cls, run, f, need):
        need = set(need)
        t2 = cls.whole(run, f, "temperature_at_screen_level")
        if t2 is None: return None
        out = {"t2m": t2}
        if need & {"u10", "v10"}: need |= {"wspd", "wdir"}
        if need & {"u250", "v250"}: need |= {"w250", "d250"}
        wet = bool(need & {"apcp", "snowb", "crain", "csnow", "cicep", "cfrzr"}) and f >= 6
        if wet: need |= {"t850"}
        surf = [k for k in sorted(need) if k in cls.fields and cls.fields[k][1] is None and k != "t2m"]
        upper = {}
        for k in sorted(need):
            if k in cls.fields and cls.fields[k][1] is not None: upper.setdefault(cls.fields[k][0], []).append(k)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(8) as pool:
            fs = {k: pool.submit(cls.whole, run, f, cls.fields[k][0]) for k in surf}
            fu = {name: pool.submit(cls.levels, run, f, name, [cls.fields[k][1] for k in ks]) for name, ks in upper.items()}
            fp = pool.submit(cls.bucket, run, f, "precipitation_accumulation") if wet else None
            # rain or snow: the model's own rain and snow rates (from its cloud physics and its showers) at the end of the
            # 6 hours and at the middle. (The "rainfall accumulation" file leaves out shower rain, so total minus that
            # file called every thunderstorm snow.)
            RATES = ("snowfall_rate", "snowfall_rate_from_convection", "rainfall_rate", "rainfall_rate_from_convection")
            fr_ = {(h, n): pool.submit(cls.whole, run, h, n) for h in ([f, f - 3] if f <= 144 else [f]) for n in RATES} if wet else {}
            for k, fut in fs.items():
                da = fut.result()
                if da is not None: out[k] = da
            for name, fut in fu.items():
                got = fut.result()
                for k in upper[name]:
                    if cls.fields[k][1] in got: out[k] = got[cls.fields[k][1]]
            pr = fp.result() if wet else None
            rates = {k: v.result() for k, v in fr_.items()}
        if "tcc" in out and float(out["tcc"].max()) <= 1.01: out["tcc"] = out["tcc"] * 100
        for sp, di, u, v in (("wspd", "wdir", "u10", "v10"), ("w250", "d250", "u250", "v250")):
            if sp in out and di in out:
                d = np.radians(out[di].values); w = out[sp].values
                out[u] = out[sp].copy(data=(-w * np.sin(d)).astype("float32")); out[v] = out[sp].copy(data=(-w * np.cos(d)).astype("float32"))
        if pr is not None:
            p_mm = np.clip(pr.values, 0, None) * 1000.0
            out["apcp"] = pr.copy(data=p_mm.astype("float32"))
            sn = sum(np.clip(v.values, 0, None) for (h, n), v in rates.items() if v is not None and n.startswith("snow"))
            rn = sum(np.clip(v.values, 0, None) for (h, n), v in rates.items() if v is not None and n.startswith("rain"))
            if any(v is not None for (h, n), v in rates.items() if h == f):
                t = t2.values; tot = sn + rn
                cold = (t <= 274.65) & ((terrain.warmest({"t850": out["t850"].values}, terrain.height(pr.latitude.values, pr.longitude.values)) <= 273.15) if "t850" in out else True)     # nothing falling at those two moments: go by temperature
                frac = np.where(tot > 2e-9, sn / np.maximum(tot, 1e-12), cold.astype("float32"))    # (2e-9 m/s is about 0.007 mm an hour)
                wet_ = p_mm > 0.05
                out["snowb"] = pr.copy(data=(p_mm * frac).astype("float32"))    # melted snow in these 6 hours
                fl = {"csnow": wet_ & (frac >= .7), "cicep": wet_ & (frac >= .3) & (frac < .7), "cfrzr": wet_ & (frac < .3) & (t <= 273.15)}
                fl["crain"] = wet_ & (frac < .3) & ~fl["cfrzr"]
                for key, m in fl.items(): out[key] = pr.copy(data=m.astype("float32"))
        return out

class HAFS:
    """NOAA HAFS-A, the hurricane model: a 2 km grid that moves with each tropical storm or hurricane anywhere in the
    world, every 3 hours out to 126 hours, from NOAA's open copy on Amazon. It only runs while a storm is active, and
    every storm gets its own map view that follows it (the region list of this model changes from run to run)."""
    id, name, res, meteo = "hafs", "HAFS-A Hurricane", "2 km", False
    hours = list(range(0, 127, 3)); run_step = 6; short = True; tropical = True
    expire_hours = 18                                           # no newer run this long after the last one: the storm is over, the model leaves the site
    params_only = ["tcwind", "gust", "refc", "mslp", "qpf_tot", "pwat"]
    regions_only = []                                           # filled per run by add_regions
    HALF = (7.0, 4.5)                                           # half width and height of a storm view in degrees (the grid is 20 x 16 degrees)
    B = "https://noaa-nws-hafs-pds.s3.amazonaws.com"
    fields = {"u10": ":UGRD:10 m above ground:", "v10": ":VGRD:10 m above ground:", "msl": ":PRMSL:mean sea level:", "gust": ":GUST:10 m above ground:",
              "refc": ":REFC:entire atmosphere", "pwat": ":PWAT:entire atmosphere", "qpf_tot": ":APCP:surface:{w} acc fcst:"}
    V = "hfsa"                                                  # folder and file name of this version of the model
    _st = {}
    @classmethod
    def url(cls, run, f, sid): return f"{cls.B}/{cls.V}/{run:%Y%m%d}/{run:%H}/{sid}.{run:%Y%m%d%H}.{cls.V}.storm.atm.f{f:03d}.grb2"
    @classmethod
    def cycle_storms(cls, run):
        """Storm ids ('05s', '14l') that have files in this run's folder (the listing comes 1000 names at a time)."""
        import requests, re
        ids, tok = set(), None
        for _ in range(8):
            r = requests.get(f"{cls.B}/", params={"list-type": "2", "prefix": f"{cls.V}/{run:%Y%m%d}/{run:%H}/", "max-keys": "1000", **({"continuation-token": tok} if tok else {})}, timeout=30)
            if r.status_code != 200: break
            ids |= set(re.findall(rf"/(\d\d[a-z])\.\d{{10}}\.{cls.V}\.storm\.atm\.f000\.grb2\.idx<", r.text))
            m = re.search(r"<NextContinuationToken>([^<]+)<", r.text)
            if not m: break
            tok = m.group(1)
        return sorted(ids)
    @classmethod
    def latest_run(cls, now):
        t = now.replace(minute=0, second=0, microsecond=0, tzinfo=None) - dt.timedelta(hours=3); t = t.replace(hour=(t.hour // 6) * 6)
        for k in range(3):                                      # only a recent run counts: an old one means no storm is active
            c = t - dt.timedelta(hours=6 * k)
            try:
                if cls.cycle_storms(c): return c
            except Exception: pass
        raise RuntimeError("no active HAFS run (no tropical storm right now)")
    @classmethod
    def storms(cls, run):
        """[{"id", "name", "track": {hour: (lat, lon, pressure mb, wind kt)}}] for this run (cached)."""
        import requests, re
        if run in cls._st: return cls._st[run]
        out = []
        for sid in cls.cycle_storms(run):
            base = f"{cls.B}/{cls.V}/{run:%Y%m%d}/{run:%H}/{sid}.{run:%Y%m%d%H}.{cls.V}"; name, track = "", {}
            try:
                t = requests.get(base + ".storm_info", timeout=30).text.strip().split()[0]
                name = re.sub(r"\d\d[a-z]$", "", t, flags=re.I).strip().title()
            except Exception: pass
            try:
                for m in re.finditer(r"HOUR:\s*([\d.]+)\s+LONG:\s*(-?[\d.]+)\s+LAT:\s*(-?[\d.]+)\s+MIN PRESS \(hPa\):\s*([\d.]+)\s+MAX SURF WIND \(KNOTS\):\s*([\d.]+)", requests.get(base + ".grib.stats.short", timeout=30).text):
                    h_, lo, la, pr, w = (float(x) for x in m.groups()); track[int(round(h_))] = (la, ((lo + 180) % 360) - 180, pr, w)
            except Exception: pass
            if name.lower() in ("", "invest", "nameless") or re.fullmatch(r"(invest)?\d+[a-z]?", name, re.I): name = ""
            out.append({"id": sid, "name": name, "track": track})
        cls._st = {run: out}
        return out
    @classmethod
    def label(cls, st):
        basin = {"l": "Atlantic", "e": "East Pacific", "c": "Central Pacific", "w": "West Pacific", "a": "Arabian Sea", "b": "Bay of Bengal", "s": "South Indian Ocean", "p": "South Pacific", "q": "South Atlantic"}.get(st["id"][-1], "")
        return f"{st['name'] or 'Storm'} ({st['id'].upper()})" + (f", {basin}" if basin else "")
    @classmethod
    def add_regions(cls, run):
        ids = []
        for st in cls.storms(run):
            rid = "tc" + st["id"]; la, lo = (st["track"].get(0) or (15.0, -60.0))[:2]; hx, hy = cls.HALF
            REGIONS[rid] = dict(label=cls.label(st), group="Storms", ext=[lo - hx, lo + hx, la - hy, la + hy], proj="pc", clon=lo, size=(9, 6.9), params=None, maxh=999)
            ids.append(rid)
        cls.regions_only = ids
    idx = AIGFS.__dict__["idx"]
    @classmethod
    def load(cls, run, f, need):
        from concurrent.futures import ThreadPoolExecutor
        out = {}
        for st in cls.storms(run):
            rid = "tc" + st["id"]; rows = cls.idx(run, f, st["id"])
            if not rows or rid not in REGIONS: continue
            def get1(k):
                pat = cls.fields[k].format(w=acc_words(0, f))
                hit = next(((a, b) for a, b, txt in rows if pat in txt), None)
                if not hit or (k == "qpf_tot" and f < 1): return k, None
                for attempt in (1, 2):
                    try: return k, _ECMWFOpen.norm(_range_field(cls.url(run, f, st["id"]), *hit))
                    except Exception as e:
                        if attempt == 2: print(f"  [hafs {st['id']} f{f:03d}] {k}: {type(e).__name__}: {str(e)[:90]}", flush=True)
                return k, None
            with ThreadPoolExecutor(6) as pool: got = {k: da for k, da in pool.map(get1, [k for k in sorted(set(need)) if k in cls.fields]) if da is not None}
            if "msl" not in got and "u10" not in got: continue
            ref = next(iter(got.values())); la = float(ref.latitude.values.mean()); lo = ((float(ref.longitude.values.mean()) + 180) % 360) - 180
            hx, hy = cls.HALF; R = REGIONS[rid]                # the grid follows the storm: centre this hour's map on it
            R["ext"] = [lo - hx, lo + hx, la - hy, la + hy]; R["clon"] = lo
            tk = st["track"].get(f)
            R["label_f"] = f"{st['name'] or 'Storm'} ({st['id'].upper()})" + (f"  \u2022  {tk[3]:.0f} kt, {tk[2]:.0f} mb" if tk else "")
            for k, da in got.items():
                d = da.assign_coords(longitude=(((da.longitude + 180) % 360) - 180 if lo < 0 else da.longitude)).sortby("longitude")
                out.setdefault(k, ByRegion())[rid] = d
        return out or None

class HAFSB(HAFS):
    """HAFS-B: the second version of NOAA's hurricane model, with different physics. Same files, same storms, same maps."""
    id, name, V = "hafsb", "HAFS-B Hurricane", "hfsb"
    _st, regions_only = {}, []

for _S in (GEFS, IFS, AIFS, GDPS): _S.meteo = True        # every model gets airport meteograms
AIFS.ai = True

# ----------------------------------------------------------------------------- models for the areas without pictures (scripts/areas.py)
class HRRRAK(HRRR):
    """The HRRR's Alaska run, 3 km, every 3 hours."""
    id, name = "hrrrak", "HRRR Alaska"; run_step = 3; hourly_points = False
    GRID = (50.0, 73.0, 180.0, 235.0, .04); _ix = None
    @staticmethod
    def H(run, f):
        from herbie import Herbie
        return Herbie(run, model="hrrrak", product="sfc", fxx=f, verbose=False, save_dir=os.environ.get("HERBIE_DIR", "/tmp/herbie"))
    @classmethod
    def ready(cls, run, f):
        import requests
        return requests.head(f"https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{run:%Y%m%d}/alaska/hrrr.t{run:%H}z.wrfsfcf{f:02d}.ak.grib2.idx", timeout=15).status_code == 200

class NBMAK(NBM):
    """The National Blend's own Alaska and Hawaii files, put together on one grid."""
    PARTS = {"ak": (50.0, 73.0, 180.0, 235.0, .04), "hi": (17.0, 24.0, 197.0, 207.0, .04)}
    GRID = (17.0, 73.0, 180.0, 235.0, .04)
    @classmethod
    def load(cls, run, f, need):
        import xarray as xr; need = sorted({*need, "t2m"})                  # (always there: an hour whose share of maps has nothing to read would count as not out)
        la0, la1, lo0, lo1, d = cls.GRID; n, m = round((la1 - la0) / d) + 1, round((lo1 - lo0) / d) + 1; out = {}
        for dom, G in cls.PARTS.items():
            P = NBM_PARTS.get(dom) or NBM_PARTS.setdefault(dom, type("NBM_" + dom, (NBM,), {"GRID": G, "_ix": None, "url": classmethod(lambda c, run, f, dom=dom: NBM.url(run, f).replace(".co.grib2", f".{dom}.grib2"))}))
            for k, da in (P.load(run, f, need) or {}).items():
                if k not in out: out[k] = np.full((n, m), np.nan, "float32")
                i, j = round((G[0] - la0) / d), round((G[2] - lo0) / d); v = da.values[:n - i, :m - j]; out[k][i:i + v.shape[0], j:j + v.shape[1]] = v
        lat, lon = la0 + d * np.arange(n), lo0 + d * np.arange(m)
        return {k: xr.DataArray(v, coords={"latitude": lat, "longitude": lon}, dims=("latitude", "longitude")) for k, v in out.items()} or None
NBM_PARTS = {}

SOURCES = {"hrrr": HRRR, "rrfs": RRFS, "rgem": RGEM, "nbm": NBM, "aigfs": AIGFS, "gfs": GFS, "gefs": GEFS, "gefsx": GEFSX, "ifs": IFS, "aifs": AIFS, "gdps": GDPS, "icon": ICON,
           "ukmo": UKMO, "gfswave": GFSWave, "gfssat": GFSSat, "cfs": CFS, "gfsplus": GFSPlus, "ifsplus": IFSPlus, "rrfsplus": RRFSPlus, "refs": REFS, "hafs": HAFS, "hafsb": HAFSB}
import ens as _ens
import terrain
import accum as _acc
import change as _chg
import grids as _grids
SOURCES.update(_ens.SOURCES)
if AREA == "ak": SOURCES.update(nbm=NBMAK, hrrrak=HRRRAK)

class _Regional:
    """The fine-scale models over Europe: running totals and one-hour amounts straight from the model, everything on a regular grid."""
    meteo = False; hourly_points = False; acc = False; run_step = 6; short = True
    derived = ("crain", "csnow", "cicep", "cfrzr", "apcp", "apcp1", "qpf_tot", "snow_tot")
    WET = {"crain", "csnow", "cicep", "cfrzr", "apcp", "apcp1"}
    params_only = ["refc", "t2m", "t2m_anom", "d2m", "ptype", "ptype_d", "precip1", "wind10", "gust", "mslp", "cape", "cloud", "wchill", "tcwind", "qpf_tot", "snow_tot", "frzr_tot", "uh", "z500", "z500_anom", "vort500", "t925", "t850", "t850_anom", "jet250", "pwat"]
    @staticmethod
    def kinds(out, pr, snow, hours):
        """One hour's amount (mm) and its melted snow: the rate, and rain, snow, mix or freezing rain by the snow's share."""
        p = np.clip(pr.values, 0, None) / hours; wet = p > .02; fr = np.where(wet, np.clip(snow.values, 0, None) / hours / np.maximum(p, 1e-6), 0); t = out["t2m"].values
        out["apcp"] = pr.copy(data=(p * 6).astype("float32"))                    # the type-and-rate map reads a 6 hour amount
        if hours == 1: out["apcp1"] = pr.copy(data=p.astype("float32"))
        fl = {"csnow": wet & (fr >= .7), "cicep": wet & (fr >= .3) & (fr < .7), "cfrzr": wet & (fr < .3) & (t <= 273.15)}; fl["crain"] = wet & (fr < .3) & ~fl["cfrzr"]
        for k, m in fl.items(): out[k] = pr.copy(data=m.astype("float32"))

class ICONEU(_Regional, ICON):
    """DWD ICON-EU, the 7 km nest over Europe, to 5 days (CC BY 4.0). Triangles, put on a regular grid by the nearest one."""
    id, name, res = "iconeu", "ICON Europe", "7 km"
    hours = list(range(0, 79, 3)) + list(range(84, 121, 6)); HOURLY = 78      # hourly files to 78, then every 3 hours
    B = "https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/"
    LAT = np.arange(29.5, 70.51, .06); LON = np.arange(-23.5, 56.01, .06); FAR = .08; SNOW = ("SNOW_GSP", "SNOW_CON"); MORE = {}
    fields = {**ICON.fields, "pwat": ("TQV", None)}
    _idx = None
    @classmethod
    def hours_for(cls, run): return list(cls.hours)
    @classmethod
    def ready(cls, run, f):
        import requests
        return all(requests.head(cls.url(run, f, v), timeout=20).status_code == 200 for v in ("T_2M", "WW"))
    @classmethod
    def index(cls, run):
        if cls.__dict__.get("_idx") is not None: return cls._idx
        fn = os.path.join(os.environ.get("HERBIE_DIR", "/tmp/herbie"), f"{cls.id}_idx.npy")
        if os.path.exists(fn):
            try: cls._idx = np.load(fn); return cls._idx
            except Exception: pass
        from scipy.spatial import cKDTree
        la, lo = cls.values(cls.url(run, 0, "CLAT")), cls.values(cls.url(run, 0, "CLON")); c = np.cos(np.radians(52))
        LO, LA = np.meshgrid(cls.LON, cls.LAT); d, i = cKDTree(np.c_[la, lo * c]).query(np.c_[LA.ravel(), LO.ravel() * c], workers=-1)
        i = np.where(d > cls.FAR, -1, i).reshape(LA.shape).astype("int32")          # -1: outside the model's area
        os.makedirs(os.path.dirname(fn), exist_ok=True); np.save(fn + f".{os.getpid()}.npy", i); os.replace(fn + f".{os.getpid()}.npy", fn); cls._idx = i; return i
    @classmethod
    def grid(cls, run, vals):
        import xarray as xr
        i = cls.index(run); v = vals[i].astype("float32"); v[i < 0] = np.nan
        return xr.DataArray(v, coords={"latitude": cls.LAT, "longitude": cls.LON}, dims=("latitude", "longitude"))
    @classmethod
    def load(cls, run, f, need):
        from concurrent.futures import ThreadPoolExecutor
        need = set(need); P = {"t2m": ("T_2M", None, f)}
        for k in need:
            if k in cls.fields and k not in ("apcp", "t2m"): P[k] = (*cls.fields[k], f)
        h = 1 if f <= cls.HOURLY else 3; wet = f >= 1 and need & cls.WET
        if f >= 1 and (wet or "qpf_tot" in need): P["_p1"] = ("TOT_PREC", None, f)
        if f >= 1 and (wet or "snow_tot" in need): P.update({f"_s1{v}": (v, None, f) for v in cls.SNOW})
        if wet and f > h: P["_p0"] = ("TOT_PREC", None, f - h); P.update({f"_s0{v}": (v, None, f - h) for v in cls.SNOW})
        if f >= 1: P.update({k: (v, None, f) for k, v in cls.MORE.items() if k in need})
        with ThreadPoolExecutor(6) as pool: raw = dict(zip(P, pool.map(lambda a: cls.values(cls.url(run, a[2], a[0], a[1])), P.values())))
        if raw["t2m"] is None: return None
        for k in ("z500", "z1000", "z700", "z850"):
            if raw.get(k) is not None: raw[k] = raw[k] / 9.80665                 # geopotential to height
        out = {k: cls.grid(run, v) for k, v in raw.items() if v is not None and k[0] != "_"}
        def tot(n):
            s = [raw.get(f"_s{n}{v}") for v in cls.SNOW]; return None if any(x is None for x in s) else sum(s)
        p1, s1 = raw.get("_p1"), tot(1)
        if p1 is not None and "qpf_tot" in need: out["qpf_tot"] = cls.grid(run, p1)
        if s1 is not None and "snow_tot" in need: out["snow_tot"] = cls.grid(run, s1)
        if wet and p1 is not None and s1 is not None and (f <= h or (raw.get("_p0") is not None and tot(0) is not None)):
            cls.kinds(out, cls.grid(run, p1 - (raw["_p0"] if f > h else 0)), cls.grid(run, s1 - (tot(0) if f > h else 0)), h)
        return out

class ICOND2(ICONEU):
    """DWD ICON-D2, 2 km over Germany, the Alps and their neighbors, to 2 days (CC BY 4.0)."""
    id, name, res = "icond2", "ICON-D2", "2 km"
    hours = list(range(0, 25)) + list(range(27, 49, 3)); HOURLY = 48
    B = "https://opendata.dwd.de/weather/nwp/v1/m/icon-d2/p/"
    LAT = np.arange(43.2, 58.11, .02); LON = np.arange(-3.9, 20.31, .03); FAR = .03
    MORE = {"frzr_tot": "FRZ_RAIN", "uh": "UH_MAX"}; derived = _Regional.derived + ("frzr_tot", "uh")
    fields = {**{k: v for k, v in ICONEU.fields.items() if k != "t925"}, "refc": ("DBZ_CMAX", None)}
    _idx = None

class UKV(_Regional, UKMO):
    """UK Met Office 2 km model over the UK and Ireland, from its open data on Amazon (CC BY-SA 4.0), to 2 days."""
    id, name, res = "ukv", "UK Met Office 2 km", "2 km"
    hours = list(range(0, 25)) + list(range(27, 49, 3))
    B = "https://met-office-atmospheric-model-data.s3.amazonaws.com/uk-deterministic-2km"
    fields = {k: v for k, v in UKMO.fields.items() if k not in ("t850",)} | {"t850": UKMO.fields["t850"]}
    LAT = np.arange(46, 62.51, .02); LON = np.arange(-17, 9.01, .03); _ix = None
    @classmethod
    def hours_for(cls, run): return list(cls.hours)
    @classmethod
    def ready(cls, run, f):
        import requests
        return all(requests.head(cls.url(run, f, n), timeout=20).status_code == 200 for n in ("temperature_at_screen_level", "wind_speed_on_pressure_levels"))
    @classmethod
    def raw(cls, run, f, name, lev=None):
        """One field on the model's own 2 km grid, put on the regular one. None when it is not published."""
        import requests, io, xarray as xr
        for k in range(3):
            try:
                r = requests.get(cls.url(run, f, name), timeout=(20, 120))
                if r.status_code in (403, 404): return None
                r.raise_for_status()
                with xr.open_dataset(io.BytesIO(r.content), engine="h5netcdf") as ds:
                    da = next(ds[v] for v in ds.data_vars if ds[v].dims[-2:] == ("projection_y_coordinate", "projection_x_coordinate") and v != "flag")
                    if lev: da = da.sel(pressure=lev)
                    return cls.put(ds, np.asarray(da.values, "float32"))
            except Exception as e:
                if k == 2: print(f"  [ukv f{f:03d}] {name}: {type(e).__name__}: {str(e)[:90]}", flush=True)
                else: time.sleep(2)
        return None
    @classmethod
    def put(cls, ds, v):
        import xarray as xr
        if cls._ix is None:
            import cartopy.crs as ccrs
            a = ds["lambert_azimuthal_equal_area"].attrs; P = ccrs.LambertAzimuthalEqualArea(central_longitude=a["longitude_of_projection_origin"], central_latitude=a["latitude_of_projection_origin"], globe=ccrs.Globe(semimajor_axis=a["semi_major_axis"], semiminor_axis=a["semi_minor_axis"], ellipse=None))
            LO, LA = np.meshgrid(cls.LON, cls.LAT); q = P.transform_points(ccrs.Geodetic(globe=P.globe), LO, LA); x, y = ds["projection_x_coordinate"].values, ds["projection_y_coordinate"].values
            i, j = np.rint((q[..., 1] - y[0]) / (y[1] - y[0])).astype(int), np.rint((q[..., 0] - x[0]) / (x[1] - x[0])).astype(int); bad = (i < 0) | (j < 0) | (i >= y.size) | (j >= x.size)
            cls._ix = (np.where(bad, 0, i), np.where(bad, 0, j), bad)
        i, j, bad = cls._ix; g = v[i, j]; g[bad] = np.nan
        return xr.DataArray(g, coords={"latitude": cls.LAT, "longitude": cls.LON}, dims=("latitude", "longitude"))
    @classmethod
    def hour(cls, run, h, name):
        """One hour's amount in mm, kept on disk: every later hour's running total needs it again."""
        import xarray as xr
        d = os.path.join(os.environ.get("HERBIE_DIR", "/tmp/herbie"), f"ukv_{run:%Y%m%d%H}"); fn = os.path.join(d, f"{name}_{h}.npy")
        if os.path.exists(fn): return np.load(fn)
        g = cls.raw(run, h, f"{name}-PT01H")
        if g is None: return None
        v = np.clip(g.values, 0, None) * 1000; os.makedirs(d, exist_ok=True); tmp = f"{fn}.{os.getpid()}.npy"; np.save(tmp, v); os.replace(tmp, fn); return v
    @classmethod
    def load(cls, run, f, need):
        from concurrent.futures import ThreadPoolExecutor
        need = set(need); t2 = cls.raw(run, f, "temperature_at_screen_level")
        if t2 is None: return None
        out = {"t2m": t2}
        if need & {"u10", "v10"}: need |= {"wspd", "wdir"}
        if need & {"u250", "v250"}: need |= {"w250", "d250"}
        wet = f >= 1 and need & (cls.WET | {"qpf_tot", "snow_tot"}); names = ("precipitation_accumulation", "snowfall_accumulation"); full = need & {"qpf_tot", "snow_tot"}
        with ThreadPoolExecutor(8) as pool:
            fs = {k: pool.submit(cls.raw, run, f, *cls.fields[k]) for k in need if k in cls.fields and k != "t2m"}
            am = {(n, h): pool.submit(cls.hour, run, h, n) for n in names for h in (range(1, f + 1) if full else [f])} if wet else {}
            out.update({k: v.result() for k, v in fs.items() if v.result() is not None}); am = {k: v.result() for k, v in am.items()}
        if "tcc" in out and float(out["tcc"].max()) <= 1.01: out["tcc"] = out["tcc"] * 100
        for sp, di, u, v in (("wspd", "wdir", "u10", "v10"), ("w250", "d250", "u250", "v250")):
            if sp in out and di in out:
                d = np.radians(out[di].values); w = out[sp].values
                out[u] = out[sp].copy(data=(-w * np.sin(d)).astype("float32")); out[v] = out[sp].copy(data=(-w * np.cos(d)).astype("float32"))
        if wet:
            if full:
                for k, n in (("qpf_tot", names[0]), ("snow_tot", names[1])):
                    g = [am[n, h] for h in range(1, f + 1)]
                    if k in need and all(x is not None for x in g): out[k] = t2.copy(data=sum(g).astype("float32"))      # an hour missing: no total rather than a short one
            if am[names[0], f] is not None and am[names[1], f] is not None: cls.kinds(out, t2.copy(data=am[names[0], f]), t2.copy(data=am[names[1], f]), 1)
        return out

class AROME(_Regional):
    """Meteo-France AROME, 2.5 km grid over France and its neighbors, to 2 days (Licence Ouverte 2.0). Six hours come in one file."""
    id, name, res = "arome", "AROME (France)", "2.5 km"
    hours = list(range(0, 25)) + list(range(27, 49, 3))
    B = "https://meteofrance-pnt.s3.rbx.io.cloud.ovh.net/pnt"
    # key -> (package, GRIB discipline, category, number, kind of level, level)
    fields = {"t2m": ("SP1", 0, 0, 0, "heightAboveGround", 2), "u10": ("SP1", 0, 2, 2, "heightAboveGround", 10), "v10": ("SP1", 0, 2, 3, "heightAboveGround", 10), "gust": ("SP1", 0, 2, 22, "heightAboveGround", 10),
              "msl": ("SP1", 0, 3, 1, "meanSea", 0), "tcc": ("SP1", 0, 6, 1, "surface", 0), "d2m": ("SP2", 0, 0, 6, "heightAboveGround", 2), "cape": ("SP2", 0, 7, 6, "unknown", 0)}
    TOT = {"p": ("SP1", 0, 1, 52, "surface", 0), "s": ("SP1", 0, 1, 66, "surface", 0)}      # running totals: everything, and snow
    @classmethod
    def url(cls, run, f, pack):
        a = 0 if f <= 6 else (f - 1) // 6 * 6 + 1; b = 6 if f <= 6 else min(a + 5, 51); r = f"{run:%Y-%m-%dT%H}:00:00Z"
        return f"{cls.B}/{r}/arome/0025/{pack}/arome__0025__{pack}__{a:02d}H{b:02d}H__{r}.grib2"
    @classmethod
    def ready(cls, run, f):
        import requests
        return all(requests.head(cls.url(run, f, p), timeout=20).status_code == 200 for p in ("SP1", "SP2"))
    @classmethod
    def bundle(cls, run, f, pack):
        """The six hour file on disk, fetched once. None when it is not out."""
        import requests
        u = cls.url(run, f, pack); d = os.path.join(os.environ.get("HERBIE_DIR", "/tmp/herbie"), f"arome_{run:%Y%m%d%H}"); fn = os.path.join(d, os.path.basename(u).replace(":", ""))
        if os.path.exists(fn): return fn
        for k in range(3):
            try:
                with requests.get(u, timeout=(20, 180), stream=True) as r:
                    if r.status_code in (403, 404): return None
                    r.raise_for_status(); os.makedirs(d, exist_ok=True); tmp = f"{fn}.{os.getpid()}"; n = 0
                    with open(tmp, "wb") as fh:
                        for c in r.iter_content(1 << 20): fh.write(c); n += len(c)
                    if n != int(r.headers.get("content-length", n)): raise IOError("cut off")
                os.replace(tmp, fn); return fn
            except Exception as e:
                if k == 2: raise
                print(f"  [arome f{f:03d}] retry: {type(e).__name__}", flush=True); time.sleep(3)
    @classmethod
    def read(cls, run, f, want):
        """{name: field} for the wanted {name: (package, ...)} at hour f."""
        import eccodes as ec, xarray as xr
        out = {}
        for pack in {w[0] for w in want.values()}:
            fn = cls.bundle(run, f, pack)
            if fn is None: continue
            left = {w[1:]: k for k, w in want.items() if w[0] == pack}
            with open(fn, "rb") as fh:
                while left and (h := ec.codes_grib_new_from_file(fh)) is not None:
                    try:
                        k = tuple(ec.codes_get(h, x) for x in ("discipline", "parameterCategory", "parameterNumber", "typeOfLevel", "level"))
                        if k not in left or int(ec.codes_get(h, "endStep")) != f: continue
                        ec.codes_set(h, "missingValue", 1e20); v = ec.codes_get_values(h).reshape(ec.codes_get(h, "Nj"), ec.codes_get(h, "Ni")).astype("float32"); v[v > 1e19] = np.nan
                        la0, la1, lo0 = (ec.codes_get(h, x) for x in ("latitudeOfFirstGridPointInDegrees", "latitudeOfLastGridPointInDegrees", "longitudeOfFirstGridPointInDegrees"))
                        lat, lon = np.linspace(la0, la1, v.shape[0]), (lo0 - 360 if lo0 > 180 else lo0) + .025 * np.arange(v.shape[1])
                        out[left.pop(k)] = xr.DataArray(v[::-1], coords={"latitude": lat[::-1], "longitude": lon}, dims=("latitude", "longitude"))      # files run north to south
                    finally: ec.codes_release(h)
        return out
    @classmethod
    def load(cls, run, f, need):
        need = set(need); wet = need & (cls.WET | {"qpf_tot", "snow_tot"}) and f >= 1
        out = cls.read(run, f, {"t2m": cls.fields["t2m"], **{k: w for k, w in cls.fields.items() if k in need}})
        if "t2m" not in out: return None
        if "tcc" in out and float(out["tcc"].max()) <= 1.01: out["tcc"] = out["tcc"] * 100
        if wet:
            a = cls.read(run, f, cls.TOT); b = cls.read(run, f - 1, cls.TOT) if f > 1 else {}
            if "p" in a: out["qpf_tot"] = a["p"]
            if "s" in a: out["snow_tot"] = a["s"]
            if len(a) == 2 and (f == 1 or len(b) == 2): cls.kinds(out, *(a[k] - (b[k].values if f > 1 else 0) for k in "ps"), 1)
        return out

if AREA == "eu" and NUMBERS: SOURCES.update(iconeu=ICONEU, icond2=ICOND2, ukv=UKV, arome=AROME)
_ens.REPS.regions_only = ["na", "conus"] + list(US_REGIONS)        # its area is North America

# ----------------------------------------------------------------------------- airports / meteograms
AIRPORTS = None            # list of dicts, filled by load_airports()
PT_HOURLY = ["t2m", "d2m", "u10", "v10", "gust", "apcp1", "refc", "tcc", "crain", "csnow", "cicep", "cfrzr"]
PT_NEEDS = ["t2m", "d2m", "u10", "v10", "gust", "apcp", "msl", "tcc", "pwat", "cape", "tmax", "tmin", "t925", "t850", "t700"]
STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
          "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
          "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska",
          "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
          "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
          "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
AIRPORT_CSV = "https://davidmegginson.github.io/ourairports-data/airports.csv"

EXTRA_TOWNS = {"KUES"}      # small airports visitors asked for, added to the ensemble meteograms too (KUES Waukesha, WI)
def load_airports():
    """US airports with 4-letter ICAO idents (OurAirports, public domain), with local time zone.
    With AIRPORT_CACHE set (the always-on server), the finished list is kept on disk for a day."""
    global AIRPORTS
    import csv, re, requests
    cf = os.environ.get("AIRPORT_CACHE")
    if AIRPORTS and cf: return
    if cf and os.path.exists(cf) and time.time() - os.path.getmtime(cf) < 86400:
        AIRPORTS = json.load(open(cf)); return
    r = requests.get(AIRPORT_CSV, timeout=90); r.raise_for_status()
    rows = list(csv.DictReader(io.StringIO(r.text)))
    try:
        from timezonefinder import TimezoneFinder; tf = TimezoneFinder()
    except Exception as e:
        print("timezonefinder unavailable:", e, flush=True); tf = None
    out = []
    for a in rows:
        if a["iso_country"] != "US" or a["type"] not in ("large_airport", "medium_airport", "small_airport"): continue
        st = a["iso_region"].split("-")[-1]
        icao = a["ident"]
        if st not in STATES or not re.fullmatch(r"(K|P[AHGJKFMW])[A-Z0-9]{3}", icao): continue
        lat, lon = float(a["latitude_deg"]), float(a["longitude_deg"])
        tz = (tf.timezone_at(lat=lat, lng=lon) if tf else None) or "America/New_York"
        try: el = int(float(a["elevation_ft"]))
        except Exception: el = None
        out.append(dict(id=icao, name=a["name"], city=a.get("municipality") or "", st=st, lat=lat, lon=lon, elev=el, tz=tz, big=a["type"] != "small_airport" or icao in EXTRA_TOWNS))
    AIRPORTS = sorted(out, key=lambda a: (a["st"], a["name"]))
    print(f"{len(AIRPORTS)} airports", flush=True)
    if cf:
        try: json.dump(AIRPORTS, open(cf, "w"))
        except Exception as e: print("airport cache:", e)

def _grid_idx(da, lat, lon):
    la = da.latitude.values; lo = da.longitude.values
    iy, ix = _ens.land_ix(float(la[0]), float(la[1] - la[0]), len(la), float(lo[0]), float(lo[1] - lo[0]), len(lo), lat, lon)   # nearest point on land
    return iy, ix, la[iy], lo[ix]

def point_values(F):
    """Nearest-grid-point values at every airport, in display units. Returns {var: array} (NaN where a field is missing)."""
    if not AIRPORTS or "t2m" not in F: return None
    lat = np.array([a["lat"] for a in AIRPORTS]); lon = np.array([a["lon"] for a in AIRPORTS])
    iy, ix, glat, glon = _grid_idx(F["t2m"], lat, lon)
    g = lambda k: F[k].values[iy, ix].astype("float64") if k in F else np.full(len(AIRPORTS), np.nan)
    u, v = g("u10"), g("v10")
    return {"t2m": K2F(g("t2m")), "d2m": K2F(g("d2m")), "tmax": K2F(g("tmax")), "tmin": K2F(g("tmin")),
            "wind": np.hypot(u, v) * 2.23694, "wdir": (270 - np.degrees(np.arctan2(v, u))) % 360, "gust": g("gust") * 2.23694,
            "t925": K2F(g("t925")), "t850": K2F(g("t850")), "t700": K2F(g("t700")),
            "apcp": g("apcp") / 25.4, "msl": g("msl") / 100, "tcc": g("tcc"), "pwat": g("pwat"), "cape": g("cape"), **_point_totals(F, lat, lon), **_point_hourly(F, g)}

def _point_hourly(F, g):
    """Short-range extras: 1 h precipitation (in), composite reflectivity (dBZ) and the falling type (0 rain, 1 snow, 2 sleet, 3 freezing rain)."""
    if "apcp1" not in F: return {}
    fl = np.stack([np.nan_to_num(g(k)) for k in ("crain", "csnow", "cicep", "cfrzr")])
    ty = np.where(fl.max(0) >= .5, np.argmax(fl * np.array([1, 1.02, 1.04, 1.06])[:, None], 0), np.nan)
    return {"p1": g("apcp1") / 25.4, "refc": g("refc"), "ty": ty}

def _point_totals(F, lat, lon):
    """Running totals at the airports (inches; snow as 10:1 and Kuchera depth). Empty when the model has no totals."""
    if "qpf_tot" not in F: return {}
    iy, ix, _, _ = _grid_idx(F["qpf_tot"], lat, lon)
    g = lambda k: F[k].values[iy, ix].astype("float64") / 25.4 if k in F else np.full(len(lat), np.nan)
    return {"qpft": g("qpf_tot"), "sn6": g("snow6") * 10, "snow": g("snow_tot") * 10, "snowk": g("snow_kuch") * 10,
            "zr": g("frzr_tot"), "ip": g("sleet_tot")}

def write_meteo(mid, run, outroot, pts_by_hour):
    """One JSON per state: {hours, airports:{ICAO:{...,v:{var:[...]}}}}. pts_by_hour: {fhr: {var: array}}."""
    from pathlib import Path
    import math
    hrs = sorted(pts_by_hour)
    if not hrs or not AIRPORTS: return None
    d = Path(outroot).parent / "meteo" / mid; d.mkdir(parents=True, exist_ok=True)
    lat = np.array([a["lat"] for a in AIRPORTS]); lon = np.array([a["lon"] for a in AIRPORTS])
    S = SOURCES[mid]; got = {}
    idx = {a["id"]: i for i, a in enumerate(AIRPORTS)}
    # An hourly model that goes to 3-hour steps (the HRRR after hour 18) gives only the last hour's rain there. The running total knows the
    # whole step, so each hour gets its average (p1) and the 6-hour rate (apcp) follows.
    for f0, f in zip(hrs, hrs[1:]):
        P, Q = pts_by_hour[f0], pts_by_hour[f]
        if f - f0 > 1 and "p1" in Q and "qpft" in P and "qpft" in Q:
            p = np.clip(Q["qpft"] - P["qpft"], 0, None) / (f - f0); ok = np.isfinite(p)
            pts_by_hour[f] = {**Q, "p1": np.where(ok, p, Q["p1"]), "apcp": np.where(ok, p * 6, Q["apcp"])}
    vars_ = sorted({k for p in pts_by_hour.values() for k in p})               # hour 0 has no running totals, later hours do
    na = np.full(len(AIRPORTS), np.nan)
    val = lambda f, k, i: (lambda x: None if not np.isfinite(x) else round(float(x), 2 if k in ("qpft", "zr", "ip", "apcp", "p1") else 1))(pts_by_hour[f].get(k, na)[i])
    by_state = {}
    for i, a in enumerate(AIRPORTS):
        v = {k: [val(f, k, i) for f in hrs] for k in vars_}
        by_state.setdefault(a["st"], {})[a["id"]] = {"n": a["name"], "lat": round(a["lat"], 4), "lon": round(a["lon"], 4), "el": a["elev"], "tz": a["tz"], "v": v}
    for st, aps in by_state.items():
        (d / f"{st}.json").write_text(json.dumps({"model": mid, "run": run.isoformat(), "hours": hrs, "airports": aps}, separators=(",", ":")))
    index = [{"st": st, "name": STATES[st], "airports": [{"id": a["id"], "n": a["name"], "big": a["big"], "lat": round(a["lat"], 3), "lon": round(a["lon"], 3)} for a in AIRPORTS if a["st"] == st]} for st in sorted(STATES, key=lambda k: STATES[k]) if st in by_state]
    return index

# ----------------------------------------------------------------------------- rendering
def to_webp(fig, path):
    from PIL import Image
    fig.set_dpi(100); fig.canvas.draw()                        # straight from the drawn pixels (no PNG encode and decode in between: ~10% of each map)
    im = Image.frombuffer("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba(), "raw", "RGBA", 0, 1).convert("RGB")
    tmp = f"{path}.part"                                       # write then rename: a frame cut off by the time budget is never half a file
    im.save(tmp, "WEBP", quality=72, method=4); os.replace(tmp, path)

_feat = {}
def _bands(cmap, levels):
    """Pin colour i to the band levels[i]..levels[i+1] (matplotlib otherwise spreads colours evenly by value,
    which shifts them on uneven scales such as 0.1, 1, 2 ... 60 inches of snow)."""
    from matplotlib.colors import BoundaryNorm
    cm = cmap.copy(); cm.set_over(getattr(cmap, "own_over", None) or cmap(cmap.N - 1)); cm.set_under(cmap(0))
    return {"cmap": cm, "norm": BoundaryNorm(levels, cm.N)}

def scale_ticks(cb, levels, px, size=8):
    """Label the breaks of an exact scale: every one up to 6, then as many as fit in the `px` pixels of the colour bar."""
    w = px / (len(levels) - 1); need = lambda x: len(f"{x:g}") * size * .82 + 5          # pixels one label takes
    if PWAT_LV == list(levels): keep = levels[::5]
    elif SNOW_LV == list(levels):
        w = px / (len(levels) - 1); keep, right = [], -1e9
        for x in SNOW_TK:
            at = levels.index(x) * w; half = len(f"{x:g}") * size * .33 + 1
            if at - half >= right: keep.append(x); right = at + half
    else:
        keep, right = [], -1e9
        for i, x in enumerate(levels):
            if x <= 6 or i * w - need(x) / 2 >= right: keep.append(x); right = i * w + need(x) / 2
    cb.minorticks_off()
    cb.set_ticks(keep); cb.ax.set_xticklabels([f"{x:g}" for x in keep])

def color_keys():
    """Every map's colour scale as [low, high, "#rrggbb", (type)] bands, once for the whole site, so the Models page can
    turn the colour under the pointer back into a value ("about 34-35 F"). Uses the same colour rules as the drawing code."""
    from matplotlib.colors import to_hex, Normalize
    r = lambda v: None if v is None else float(f"{v:.4g}")
    def bands(cmap, lv, tag=None, even=False):
        if even: cm, nm = cmap, Normalize(lv[0], lv[-1])
        else: b = _bands(cmap, lv); cm, nm = b["cmap"], b["norm"]
        out = [[r(lv[i]), r(lv[i + 1]), to_hex(cm(nm((lv[i] + lv[i + 1]) / 2)))] for i in range(len(lv) - 1)]
        out.append([r(lv[-1]), None, to_hex(cm(nm(lv[-1] + (lv[-1] - lv[-2]) / 2)))])
        return [x + [tag] for x in out] if tag else out
    import sidemaps
    K = {}
    for p in PARAMS + [p for L in sidemaps.PARTS.values() for p in L]:
        try:
            if p["id"] in ("simir", "uh", "hail") and p["id"] in K: continue
            if p["ptype"]: K[p["id"]] = [x for nm in ("rain", "frzr", "sleet", "snow") for x in bands(exact(PT_C[nm]), p["levels"], nm)]
            elif p["levels"] is not None and p["cmap"] is not None: K[p["id"]] = bands(p["cmap"], list(p["levels"]))
        except Exception as e: print("colour key", p["id"], e)
    # our ensemble's own maps (scripts/blend/maps.py), in inches of rain or melted snow
    own = lambda lv, C: [[lv[i], lv[i + 1] if i + 1 < len(lv) else None, c, t] for t in ("rain", "frzr", "sleet", "snow") for i, c in enumerate(C[t])]
    rain, snow, ice = ["#c4edbd", "#8fdc86", "#4fbf55", "#0f6b28", "#f2d43a", "#e8792a", "#c0141c", "#7d0a3c"], ["#d3e6fb", "#9cc9f5", "#5fa2ea", "#2f6fd0", "#1c4bb0", "#3a2a94", "#6a1fa0", "#3d0d63"], ["#fbd3e6", "#f5a8cd", "#ee78b0", "#dd4a92", "#c02a78", "#9c1a60", "#780f49", "#520833"]
    K["stories"] = own([.02, .05, .1, .25, .5, .75, 1, 1.5], {"rain": rain, "snow": snow, "frzr": ice, "sleet": ice}); a, b = rain[1:7], ["#9cc9f5", "#5fa2ea", "#1c4bb0", "#3a2a94", "#6a1fa0", "#3d0d63"]
    for n, lv_ in ((1, [.01, .02, .05, .1, .15, .2, .3, .4, .5, .75, 1]), (3, [.01, .03, .05, .1, .2, .3, .4, .6, .8, 1, 1.5])): K[f"ptype{n}"] = [x for nm in ("rain", "frzr", "sleet", "snow") for x in bands(exact(PT_C[nm]), lv_, nm)]      # scripts/blend/side.py
    K["mem24"] = own([.1, .25, .5, 1, 1.5, 2], {"rain": a, "snow": b, "frzr": b, "sleet": b}); K["lows"] = K.get("mslp", [])
    K["t2m@bc"] = bands(BC_CMAP, BC_LV, even=True); K["d2m@bc"] = bands(BC_CMAP_DEW, BC_LV, even=True); K["wchill@bc"] = K["t2m@bc"]; K["t850@bc"] = K["t925@bc"] = bands(BC_CMAP_C, BC_LV_C, even=True)
    return K

# Broadcast-style 2 m temperature: one continuous ramp in 1 degree steps, land only, city temperatures.
BC_LV = list(range(-40, 121))
def _bc_cmap(stops, lv_):
    cm = ramp(stops, lv_); cm.set_under(stops[0][1]); cm.set_over(stops[-1][1]); return cm
BC_CMAP, BC_CMAP_DEW = _bc_cmap(TEMP_F, BC_LV), _bc_cmap(DEW, BC_LV)
# the same look for 850 mb temperature in °C: the same colours at the same temperatures (32 °F = 0 °C ...)
BC_LV_C = list(range(-40, 50))
BC_CMAP_C = _bc_cmap(TEMP_C, BC_LV_C)
BC_STYLE = {"t2m": ("F", True), "d2m": ("F", True), "wchill": ("F", True), "hiday": ("F", True), "loday": ("F", True), "t850": ("C", False), "t925": ("C", False)}   # id -> (scale, land only)
CITIES = [("Seattle", 47.61, -122.33), ("Portland", 45.52, -122.68), ("San Francisco", 37.77, -122.42), ("Los Angeles", 34.05, -118.24), ("San Diego", 32.72, -117.16),
          ("Sacramento", 38.58, -121.49), ("Las Vegas", 36.17, -115.14), ("Phoenix", 33.45, -112.07), ("Tucson", 32.22, -110.97), ("Salt Lake City", 40.76, -111.89),
          ("Boise", 43.62, -116.2), ("Spokane", 47.66, -117.43), ("Reno", 39.53, -119.81), ("Denver", 39.74, -104.99), ("Albuquerque", 35.08, -106.65), ("El Paso", 31.76, -106.49),
          ("Billings", 45.78, -108.5), ("Great Falls", 47.5, -111.3), ("Cheyenne", 41.14, -104.82), ("Bismarck", 46.81, -100.78), ("Fargo", 46.88, -96.79), ("Rapid City", 44.08, -103.23),
          ("Sioux Falls", 43.55, -96.73), ("Omaha", 41.26, -95.93), ("Wichita", 37.69, -97.34), ("Kansas City", 39.1, -94.58), ("Oklahoma City", 35.47, -97.52), ("Amarillo", 35.22, -101.83),
          ("Dallas", 32.78, -96.8), ("Austin", 30.27, -97.74), ("Houston", 29.76, -95.37), ("San Antonio", 29.42, -98.49), ("Midland", 31.99, -102.08), ("Minneapolis", 44.98, -93.27),
          ("Duluth", 46.79, -92.1), ("Des Moines", 41.59, -93.62), ("Milwaukee", 43.04, -87.91), ("Green Bay", 44.51, -88.01), ("Chicago", 41.88, -87.63), ("St. Louis", 38.63, -90.2),
          ("Little Rock", 34.75, -92.29), ("Memphis", 35.15, -90.05), ("Jackson", 32.3, -90.18), ("New Orleans", 29.95, -90.07), ("Detroit", 42.33, -83.05), ("Grand Rapids", 42.96, -85.67),
          ("Marquette", 46.54, -87.4), ("Indianapolis", 39.77, -86.16), ("Louisville", 38.25, -85.76), ("Cincinnati", 39.1, -84.51), ("Columbus", 39.96, -83.0), ("Cleveland", 41.5, -81.69),
          ("Nashville", 36.16, -86.78), ("Knoxville", 35.96, -83.92), ("Atlanta", 33.75, -84.39), ("Birmingham", 33.52, -86.8), ("Mobile", 30.69, -88.04), ("Tallahassee", 30.44, -84.28),
          ("Jacksonville", 30.33, -81.66), ("Orlando", 28.54, -81.38), ("Tampa", 27.95, -82.46), ("Miami", 25.76, -80.19), ("Savannah", 32.08, -81.09), ("Charleston", 32.78, -79.93),
          ("Columbia", 34.0, -81.03), ("Charlotte", 35.23, -80.84), ("Raleigh", 35.78, -78.64), ("Wilmington", 34.23, -77.94), ("Norfolk", 36.85, -76.29), ("Richmond", 37.54, -77.44),
          ("Roanoke", 37.27, -79.94), ("Washington", 38.9, -77.04), ("Baltimore", 39.29, -76.61), ("Philadelphia", 39.95, -75.17), ("Pittsburgh", 40.44, -80.0), ("Harrisburg", 40.27, -76.88),
          ("Charleston WV", 38.35, -81.63), ("New York", 40.71, -74.01), ("Albany", 42.65, -73.75), ("Syracuse", 43.05, -76.15), ("Buffalo", 42.89, -78.88), ("Hartford", 41.76, -72.69),
          ("Boston", 42.36, -71.06), ("Providence", 41.82, -71.41), ("Burlington", 44.48, -73.21), ("Concord", 43.21, -71.54), ("Portland ME", 43.66, -70.26), ("Caribou", 46.86, -68.01),
          ("Anchorage", 61.22, -149.9), ("Fairbanks", 64.84, -147.72), ("Juneau", 58.3, -134.42), ("Honolulu", 21.31, -157.86), ("Hilo", 19.72, -155.08),
          ("Toronto", 43.65, -79.38), ("Montreal", 45.5, -73.57), ("Winnipeg", 49.9, -97.14), ("Calgary", 51.05, -114.07), ("Vancouver", 49.28, -123.12), ("Monterrey", 25.69, -100.32)]
EU_CITIES = [("London", 51.51, -.13), ("Paris", 48.86, 2.35), ("Madrid", 40.42, -3.7), ("Berlin", 52.52, 13.4), ("Rome", 41.9, 12.5), ("Stockholm", 59.33, 18.07), ("Oslo", 59.91, 10.75), ("Dublin", 53.35, -6.26), ("Lisbon", 38.72, -9.14),
             ("Warsaw", 52.23, 21.01), ("Vienna", 48.21, 16.37), ("Athens", 37.98, 23.73), ("Istanbul", 41.01, 28.98), ("Kyiv", 50.45, 30.52), ("Helsinki", 60.17, 24.94), ("Bucharest", 44.43, 26.1), ("Moscow", 55.76, 37.62),
             ("Budapest", 47.5, 19.04), ("Copenhagen", 55.68, 12.57), ("Amsterdam", 52.37, 4.9), ("Brussels", 50.85, 4.35), ("Prague", 50.08, 14.44), ("Munich", 48.14, 11.58), ("Milan", 45.46, 9.19), ("Barcelona", 41.39, 2.17),
             ("Edinburgh", 55.95, -3.19), ("Belgrade", 44.79, 20.45), ("Sofia", 42.7, 23.32), ("Ankara", 39.93, 32.86), ("Riga", 56.95, 24.11), ("Minsk", 53.9, 27.57), ("Odesa", 46.48, 30.72), ("Reykjavik", 64.15, -21.94),
             ("Hamburg", 53.55, 9.99), ("Cologne", 50.94, 6.96), ("Frankfurt", 50.11, 8.68), ("Stuttgart", 48.78, 9.18), ("Leipzig", 51.34, 12.37), ("Zurich", 47.38, 8.54), ("Geneva", 46.2, 6.14), ("Innsbruck", 47.27, 11.4), ("Salzburg", 47.81, 13.05), ("Graz", 47.07, 15.44),
             ("Manchester", 53.48, -2.24), ("Birmingham", 52.48, -1.9), ("Glasgow", 55.86, -4.25), ("Belfast", 54.6, -5.93), ("Cardiff", 51.48, -3.18), ("Newcastle", 54.98, -1.61), ("Plymouth", 50.38, -4.14), ("Norwich", 52.63, 1.3), ("Inverness", 57.48, -4.22), ("Aberdeen", 57.15, -2.1), ("Leeds", 53.8, -1.55), ("Cork", 51.9, -8.47), ("Galway", 53.27, -9.05), ("Southampton", 50.9, -1.4), ("Stornoway", 58.21, -6.39), ("Lerwick", 60.15, -1.15),
             ("Lyon", 45.76, 4.84), ("Marseille", 43.3, 5.37), ("Toulouse", 43.6, 1.44), ("Bordeaux", 44.84, -.58), ("Nantes", 47.22, -1.55), ("Brest", 48.39, -4.49), ("Lille", 50.63, 3.06), ("Strasbourg", 48.57, 7.75), ("Nice", 43.7, 7.27), ("Dijon", 47.32, 5.04), ("Limoges", 45.83, 1.26), ("Rouen", 49.44, 1.1), ("Luxembourg", 49.61, 6.13), ("Groningen", 53.22, 6.57),
             ("Seville", 37.39, -5.98), ("Valencia", 39.47, -.38), ("Bilbao", 43.26, -2.93), ("Porto", 41.15, -8.61), ("Malaga", 36.72, -4.42), ("Zaragoza", 41.65, -.89), ("A Coruna", 43.36, -8.41), ("Valladolid", 41.65, -4.72), ("Murcia", 37.98, -1.13), ("Palma", 39.57, 2.65), ("Badajoz", 38.88, -6.97), ("Faro", 37.02, -7.93), ("Granada", 37.18, -3.6),
             ("Turin", 45.07, 7.69), ("Venice", 45.44, 12.33), ("Bologna", 44.49, 11.34), ("Florence", 43.77, 11.26), ("Naples", 40.85, 14.27), ("Bari", 41.12, 16.87), ("Palermo", 38.12, 13.36), ("Catania", 37.5, 15.09), ("Cagliari", 39.22, 9.12), ("Pescara", 42.46, 14.21), ("Reggio Calabria", 38.11, 15.65), ("Ljubljana", 46.06, 14.51), ("Zagreb", 45.81, 15.98), ("Split", 43.51, 16.44), ("Sarajevo", 43.86, 18.41), ("Podgorica", 42.44, 19.26), ("Tirana", 41.33, 19.82), ("Ajaccio", 41.93, 8.74),
             ("Thessaloniki", 40.64, 22.94), ("Heraklion", 35.34, 25.13), ("Skopje", 42.0, 21.43), ("Varna", 43.21, 27.91), ("Izmir", 38.42, 27.14), ("Antalya", 36.9, 30.71), ("Samsun", 41.29, 36.33), ("Adana", 37.0, 35.32), ("Trabzon", 41.0, 39.72), ("Nicosia", 35.19, 33.38), ("Patras", 38.25, 21.73), ("Cluj", 46.77, 23.6), ("Timisoara", 45.75, 21.23), ("Iasi", 47.16, 27.59), ("Chisinau", 47.01, 28.86), ("Erzurum", 39.9, 41.27),
             ("Gothenburg", 57.71, 11.97), ("Malmo", 55.6, 13.0), ("Bergen", 60.39, 5.32), ("Trondheim", 63.43, 10.4), ("Bodo", 67.28, 14.4), ("Tromso", 69.65, 18.96), ("Kiruna", 67.86, 20.23), ("Umea", 63.83, 20.26), ("Ostersund", 63.18, 14.64), ("Sundsvall", 62.39, 17.31), ("Oulu", 65.01, 25.47), ("Rovaniemi", 66.5, 25.73), ("Tampere", 61.5, 23.76), ("Kuopio", 62.89, 27.68), ("Turku", 60.45, 22.27), ("Stavanger", 58.97, 5.73), ("Aarhus", 56.16, 10.2), ("Visby", 57.64, 18.3), ("Karlstad", 59.38, 13.5), ("Alta", 69.97, 23.27),
             ("Krakow", 50.06, 19.94), ("Gdansk", 54.35, 18.65), ("Wroclaw", 51.11, 17.04), ("Poznan", 52.41, 16.93), ("Bratislava", 48.15, 17.11), ("Kosice", 48.72, 21.26), ("Brno", 49.2, 16.61), ("Vilnius", 54.69, 25.28), ("Tallinn", 59.44, 24.75), ("Kaliningrad", 54.71, 20.51), ("Lviv", 49.84, 24.03), ("Kharkiv", 49.99, 36.23), ("Dnipro", 48.46, 35.05), ("Donetsk", 48.02, 37.8), ("Homel", 52.43, 30.98), ("St Petersburg", 59.93, 30.34), ("Smolensk", 54.78, 32.05), ("Voronezh", 51.66, 39.2), ("Rostov", 47.24, 39.71), ("Simferopol", 44.95, 34.1), ("Lublin", 51.25, 22.57), ("Vinnytsia", 49.23, 28.47), ("Debrecen", 47.53, 21.63)]
EU_KEEP = {"London", "Paris", "Madrid", "Berlin", "Rome", "Stockholm", "Oslo", "Dublin", "Lisbon", "Warsaw", "Vienna", "Athens", "Istanbul", "Kyiv", "Helsinki", "Bucharest", "Moscow"}
_LMASK = {}
def _land_mask(lon, lat):
    """True over land (Natural Earth, big lakes removed) for a lon/lat grid; cached per grid."""
    key = (len(lon), len(lat), round(float(lon[0]), 3), round(float(lat[0]), 3), round(float(lon[-1]), 3), round(float(lat[-1]), 3))
    if key not in _LMASK:
        land = _land()
        if land is None: _LMASK[key] = np.ones((len(lat), len(lon)), bool)
        else:
            import shapely
            LO, LA = np.meshgrid(np.where(np.asarray(lon) > 180, np.asarray(lon) - 360, lon), lat)
            _LMASK[key] = shapely.contains_xy(land, LO, LA)
    return _LMASK[key]
def _city_labels(ax, proj, pc, arr, lon, lat, R, fmt=None, skip=None, halo=2.6):
    """Temperature at each city in view, with the city name under it on zoomed maps (broadcast style)."""
    import matplotlib.patheffects as pe
    x0, x1, y0, y1 = R["ext"]; lon = np.asarray(lon); lat = np.asarray(lat); LOs = np.where(lon > 180, lon - 360, lon)
    names = not _big(R)
    keep = {"Seattle", "Los Angeles", "Denver", "Dallas", "Chicago", "Atlanta", "New York", "Miami", "Minneapolis", "Phoenix", "Boston", "Houston", "Salt Lake City",
            "Washington", "Kansas City", "Detroit", "Nashville", "Billings", "Boise", "Albuquerque", "Bismarck", "St. Louis", "Charlotte", "Buffalo", "San Francisco"}
    xl, yl = ax.get_xlim(), ax.get_ylim()
    if R["group"] == "Europe": keep = EU_KEEP
    cand = list(EU_CITIES if R["group"] == "Europe" else CITIES)
    if R["group"] in ("States", "US Regions") and AIRPORTS:              # zoomed maps: add the bigger airports' towns
        cand += [(a.get("city") or a["id"], a["lat"], a["lon"]) for a in AIRPORTS if a.get("big") and a.get("city")]
    toPix = ax.transData.transform; placed = []
    gap = 46 if _big(R) else 54              # pixels between labels, so they never pile up
    for name, la, lo in cand:
        if not (x0 + .2 < lo < x1 - .2 and y0 + .2 < la < y1 - .2): continue
        i = int(np.abs(lat - la).argmin()); j = int(np.abs(LOs - lo).argmin()); v = arr[i, j]
        if not np.isfinite(v) or (skip is not None and v < skip): continue
        px, py = proj.transform_point(lo, la, pc)
        if not (xl[0] < px < xl[1] and yl[0] + (.03 * (yl[1] - yl[0]) if R["proj"] == "eu" else 0) < py < yl[1]): continue
        qx, qy = toPix((px, py))
        if any((qx - a) ** 2 + ((qy - b) * 1.6) ** 2 < gap ** 2 for a, b in placed): continue
        placed.append((qx, qy))
        ax.plot(px, py, "o", ms=2.6, color="#111", zorder=8)
        ax.annotate(fmt(v) if fmt else f"{round(v) + 0:.0f}\u00b0", (px, py), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=10 if names else 9.5, fontweight="bold", color="#111", zorder=8,
                    path_effects=[pe.withStroke(linewidth=halo, foreground="#ffffff")])
        if names or name in keep:
            ax.annotate(name, (px, py), xytext=(0, -3), textcoords="offset points", ha="center", va="top", fontsize=7, color="#333", zorder=8,
                        path_effects=[pe.withStroke(linewidth=halo - .6, foreground="#ffffff")])

def _180(lon): lon = np.asarray(lon); return np.where(lon > 180, lon - 360, lon)

def _city_base(ax, proj, pc, R, data, P_, snow):
    """City close-ups: detailed shores and state lines, main roads, and the towns with their own number."""
    import cartopy.feature as cf, matplotlib.patheffects as pe
    from matplotlib.collections import LineCollection
    ln = lambda c, n: cf.NaturalEarthFeature(c, n, "10m")
    for f, w in ((ln("physical", "coastline"), 1.1), (ln("physical", "lakes"), 1.1), (ln("cultural", "admin_1_states_provinces_lines"), 1.2)):
        ax.add_feature(f, facecolor="none", edgecolor="#111", linewidth=w, zorder=5.2)
    ax.add_collection(LineCollection(_counties(R["label"], R, proj), colors=[(.25, .3, .36, .35)], linewidths=.5, zorder=4.5), autolim=False)
    seg = [proj.transform_points(pc, np.array(r[::2]), np.array(r[1::2]))[:, :2] for r in R["city"]["roads"]]
    ax.add_collection(LineCollection(seg, colors="#ffffff", linewidths=2.6, zorder=5.5), autolim=False)
    ax.add_collection(LineCollection(seg, colors="#b3282d", linewidths=1.2, zorder=5.6), autolim=False)
    placed = []
    if data is not None: a, lon, lat = data; lon = _180(lon); lat = np.asarray(lat)
    for n, la, lo in R["city"]["towns"]:
        px, py = proj.transform_point(lo, la, pc); qx, qy = ax.transData.transform((px, py))
        if any(abs(qx - b) < 62 and abs(qy - c) < 34 for b, c in placed): continue
        t = n
        if data is not None:
            v = float(a[int(np.abs(lat - la).argmin()), int(np.abs(lon - lo).argmin())])
            if np.isfinite(v): t = f'{n}\n{max(v, 0):.1f}"' if snow else f"{n}\n{round(v) + 0:.0f}\u00b0"
        placed.append((qx, qy)); ax.plot([px], [py], "o", ms=4, color="#0a1b30", mec="#fff", mew=.8, zorder=8)
        ax.annotate(t, (px, py), xytext=(0, 5), textcoords="offset points", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#0a1b30", zorder=9, linespacing=1.05,
                    path_effects=[pe.withStroke(linewidth=2.6, foreground="#ffffff")])

def _proj(R):
    """Map projection of a region: Lambert for North America, polar for the hemisphere map, and a plain
    latitude/longitude map centred on the storm for the hurricane model's storm views (they can be anywhere on Earth)."""
    import cartopy.crs as ccrs
    if R["proj"] == "lcc": return ccrs.LambertConformal(central_longitude=-100, central_latitude=45, standard_parallels=(33, 60))
    if R["proj"] == "eu": return ccrs.LambertConformal(central_longitude=R["clon"], central_latitude=52, standard_parallels=(40, 62))
    if R["proj"] == "pc": return ccrs.PlateCarree(central_longitude=R.get("clon", 0.0))
    return ccrs.NorthPolarStereo(central_longitude=-100)

def _set_extent(ax, R, proj, pc):
    if "view" in R: ax.set_xlim(*R["view"][:2]); ax.set_ylim(*R["view"][2:]); return
    if R["proj"] == "pc":                                             # in the map's own coordinates, so a box across the date line works
        x0, x1, y0, y1 = R["ext"]; c = R.get("clon", 0.0); ax.set_extent([x0 - c, x1 - c, y0, y1], crs=proj)
    else: ax.set_extent(R["ext"], pc)

class ByRegion(dict):
    """Fields that exist once per map region instead of on one common grid: {region id: field}. The hurricane model
    has a separate storm-centred grid for every storm."""

def extra_regions(S, run):
    """Regions a model adds for one run (the hurricane model: one storm-centred view per active storm)."""
    if hasattr(S, "add_regions"):
        try: S.add_regions(run)
        except Exception as e: print(f"{S.id}: storm regions: {type(e).__name__}: {str(e)[:100]}", flush=True)

_RELIEF = {}
_COUNTY = {}
def _counties(region, R, proj):
    """County outlines of one zoomed map in map coordinates (Natural Earth 10m), read and projected once; none if the file can't be had."""
    if region not in _COUNTY:
        try:
            import cartopy.crs as ccrs, cartopy.io.shapereader as shp, shapely
            x0, x1, y0, y1 = R["ext"]; box = shapely.box(x0 - 6, y0 - 3, x1 + 6, y1 + 3); seg = []
            for g in shp.Reader(shp.natural_earth(resolution="10m", category="cultural", name="admin_2_counties")).geometries():
                if not g.intersects(box): continue
                for poly in getattr(g, "geoms", [g]):
                    c = np.asarray(poly.exterior.coords); seg.append(proj.transform_points(ccrs.PlateCarree(), c[:, 0], c[:, 1])[:, :2])
            _COUNTY[region] = seg
        except Exception as e: print("counties", type(e).__name__, flush=True); _COUNTY[region] = []
    return _COUNTY[region]

def _snow_numbers(ax, proj, pc, R, data, P_):
    """Snow amounts printed across a snowfall map: a loose, always identical pattern of spots over land, dark on light colours and white on dark ones."""
    import shapely
    from matplotlib.colors import to_rgb
    from scipy.interpolate import RegularGridInterpolator
    v, lo, la = data; v = np.asarray(v, "float64"); lo = np.asarray(lo, "float64"); la = np.asarray(la, "float64"); lo = np.where(lo > 180, lo - 360, lo)
    if la[0] > la[-1]: la, v = la[::-1], v[::-1]
    if not (np.diff(lo) > 0).all(): return
    xl, yl = ax.get_xlim(), ax.get_ylim(); rng = np.random.default_rng(5); nx, ny = 21, max(6, round(21 * R["size"][1] / R["size"][0]))
    if _big(R): nx, ny = 29, round(ny * 29 / 21)
    i, j = np.meshgrid(np.arange(nx), np.arange(ny)); jx, jy = rng.uniform(-.28, .28, (2, ny, nx)); on = (i + j) % 2 == 0
    x = (xl[0] + (xl[1] - xl[0]) * (i + .5 + jx) / nx)[on]; y = (yl[0] + (yl[1] - yl[0]) * (j + .5 + jy) / ny)[on]
    ll = pc.transform_points(proj, x, y); val = RegularGridInterpolator((la, lo), v, bounds_error=False, fill_value=np.nan)(ll[:, 1::-1])
    ok = np.isfinite(val) & (val >= .1); land = _land()
    if land is not None: ok &= shapely.contains_xy(land, ll[:, 0], ll[:, 1])
    lum = [np.dot(to_rgb(c), (.299, .587, .114)) for c in SNOW_C]
    for a, b, t in zip(x[ok], y[ok], val[ok]):
        ax.text(a, b, f"{t:.1f}", fontsize=7.5, ha="center", va="center", color="#ffffff" if lum[int(np.searchsorted(SNOW_LV, t, "right")) - 1] < .55 else "#111111", zorder=6, clip_on=True)

def draw_map(P_, region, arr, cont, wind, lon, lat, title_l, title_r, path, fields_for_clim=None, region_label="", wind_grid=None, label_data=None):
    import cartopy.crs as ccrs, cartopy.feature as cf
    R = REGIONS[region]
    pc = ccrs.PlateCarree()
    proj = _proj(R)
    fig = plt.figure(figsize=R["size"], dpi=100)
    fig.patch.set_facecolor("#ffffff")
    ax = fig.add_axes([0.012, 0.115, 0.976, 0.815], projection=proj)
    if R["ext"]: _set_extent(ax, R, proj, pc)
    else:
        ax.set_extent([-180, 180, 18, 90], pc)
        import matplotlib.path as mpath
        th = np.linspace(0, 2 * np.pi, 100); circ = mpath.Path(np.vstack([np.sin(th), np.cos(th)]).T * 0.5 + 0.5)
        ax.set_boundary(circ, transform=ax.transAxes)
    detail = bool(P_.get("detail"))                                       # the detailed precipitation-type map keeps its plain white background
    snow = P_["cmap"] is SNOW_CM                                          # snowfall maps: white background, thin black lines, amounts printed on the map
    sat, plain = P_["id"] == "simir", P_["id"].startswith("d_")           # satellite: dark, with yellow borders; change maps: white where nothing changed
    if sat: ax.set_facecolor("#0b0d10")
    if P_["id"] not in BC_STYLE and not detail and not snow and not sat and not plain:                           # soft terrain shading under the colours
        try:
            if _big(R):                          # big maps: shaded relief
                _r = _RELIEF.get(region)
                if _r is None:                                                # reprojecting the relief picture takes ~1 s, so do it once per region
                    _im = ax.stock_img(); _RELIEF[region] = _r = (_im.get_array(), _im.get_extent(), _im.origin)
                else: _im = ax.imshow(_r[0], extent=_r[1], origin=_r[2], transform=proj)
                _im.set_alpha(.55); _im.set_zorder(0); _im.set_interpolation("bilinear")
            else:                                                             # zoomed maps: the relief image is too coarse, so soft land and water
                ax.set_facecolor("#cfe0ee"); ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#eef0e1", edgecolor="none", zorder=0)
                ax.add_feature(cf.LAKES.with_scale("50m"), facecolor="#cfe0ee", edgecolor="none", zorder=0)
        except Exception as e: print("terrain", type(e).__name__)
    # Zoomed-in maps of a coarse grid (a 0.25° global model over one region) look blocky: color edges follow the
    # grid boxes. Resample to a finer grid first (straight-line between grid points), so edges come out smooth.
    k = int(np.clip(round((1000 if sat else 240) / max(len(lat), len(lon), 1)), 1, 6 if sat else 4)) if R["ext"] else 1
    if k > 1:
        from scipy.ndimage import zoom as _zoom
        def up(a, order=1):
            if a is None: return None
            a = np.asarray(a)
            if a.dtype == bool: return _zoom(a.astype("uint8"), k, order=0).astype(bool)
            a = a.astype("float32"); bad = ~np.isfinite(a)
            if not bad.any(): return _zoom(a, k, order=order)
            z = _zoom(np.where(bad, np.nanmean(a) if (~bad).any() else 0, a), k, order=order)
            z[_zoom(bad.astype("uint8"), k, order=0).astype(bool)] = np.nan; return z
        if P_.get("ptype"):
            pr, masks, hl = arr; pr = np.nan_to_num(np.asarray(pr, dtype="float32"))
            # one precipitation type per grid box (snow over sleet over freezing rain over rain, as drawn before);
            # a box with precipitation but no type counts as rain, so there are no white holes
            cat = np.ones(pr.shape, dtype="uint8")
            for c, mk in ((2, masks[3]), (3, masks[2]), (4, masks[1])): cat[np.asarray(mk, dtype=bool)] = c
            cat = _zoom(cat, k, order=0); pr = _zoom(pr, k, order=1)
            arr = (pr, [cat == 1, cat == 4, cat == 3, cat == 2], hl)
        else: arr = up(arr)
        if isinstance(cont, (tuple, list)): cont = tuple(up(c) for c in cont)
        elif cont is not None: cont = up(cont)
        lon = np.linspace(float(lon[0]), float(lon[-1]), len(lon) * k); lat = np.linspace(float(lat[0]), float(lat[-1]), len(lat) * k)
    # Convert the grid to map coordinates once and draw contours there. Letting cartopy reproject every
    # filled-contour polygon (transform=pc) can take forever on detailed high-resolution fields.
    _LO, _LA = np.meshgrid(np.asarray(lon, dtype="float64"), np.asarray(lat, dtype="float64"))
    _xyz = proj.transform_points(pc, _LO, _LA); X, Y = _xyz[..., 0], _xyz[..., 1]
    _ok = np.isfinite(X) & np.isfinite(Y)
    if not _ok.all(): X = np.where(_ok, X, np.nan); Y = np.where(_ok, Y, np.nan)
    pcs = {}
    bcast = P_["id"] in BC_STYLE and R["ext"] is not None             # broadcast-style temperature map (2 m temperature, dew point, 850 mb)
    bc_scale, bc_land = BC_STYLE.get(P_["id"], ("F", True))
    bc_lv, bc_cm = (BC_LV, BC_CMAP_DEW if P_["id"] == "d2m" else BC_CMAP) if bc_scale == "F" else (BC_LV_C, BC_CMAP_C)
    if P_.get("ptype"):
        pr, masks, hl = arr; fz, ic, sn, rn = masks[3], masks[2], masks[1], masks[0]
        cat = np.ones(np.shape(pr), dtype="uint8")                   # one type per box; untyped precipitation counts as rain
        for c, mk in ((2, fz), (3, ic), (4, sn)): cat[np.asarray(mk, dtype=bool)] = c
        sel = {"rain": cat == 1, "frzr": cat == 2, "sleet": cat == 3, "snow": cat == 4}
        for nm in ("rain", "frzr", "sleet", "snow"):
            z = np.where(sel[nm], np.nan_to_num(pr), 0.0)
            pcs[nm] = ax.contourf(X, Y, z, levels=P_["levels"], extend="max", antialiased=True, zorder=2, **_bands(exact(PT_C[nm]), P_["levels"]))
        cs = pcs["rain"]
        import matplotlib.patheffects as pe
        if detail:                                                  # pressure every 2 mb and dashed 1000-500 mb thickness (blue at and below 540, red above)
            msl, thick = cont
            c3 = ax.contour(X, Y, msl, levels=lv(940, 1080, 2), colors="#202020", linewidths=.6, zorder=4)
            try: ax.clabel(c3, fmt="%d", fontsize=7, inline=True)
            except Exception: pass
            for lo_, hi_, col in ((400, 540, "#1f4fd8"), (540.001, 700, "#e0282a")):
                lvs = sorted({float(x) for x in lv(450, 640, 6) + [540] if lo_ <= x <= hi_})
                if lvs:
                    ct = ax.contour(X, Y, thick, levels=lvs, colors=col, linewidths=[1.5 if x == 540 else .85 for x in lvs], linestyles="dashed", zorder=4)
                    try: ax.clabel(ct, fmt="%d", fontsize=6.5, inline=True)
                    except Exception: pass
            for kind, hx, hy, val in hl:                            # pressure centres with their value, H blue / L red
                pxy = proj.transform_point(hx, hy, pc)
                col = "#1f4fd8" if kind == "H" else "#d81e1e"
                ax.text(pxy[0], pxy[1], kind, color=col, fontsize=17, fontweight="bold", ha="center", va="center", zorder=7, clip_on=True,
                        path_effects=[pe.withStroke(linewidth=2.2, foreground="white")])
                ax.text(pxy[0], pxy[1], f"\n\n{val:.0f}", color=col, fontsize=7.5, fontweight="bold", ha="center", va="center", zorder=7, clip_on=True,
                        path_effects=[pe.withStroke(linewidth=1.8, foreground="white")])
        else:
            wet = np.where(cat > 0, np.nan_to_num(pr), 0.0)
            try: ax.contour(X, Y, wet, levels=[P_["levels"][0]], colors="#ffffff", linewidths=1.3, zorder=3)   # white edge around the precipitation
            except Exception: pass
            _seen = []
            for kind, hx, hy, val in hl:                            # pressure centres: big H blue / L red, broadcast style
                pxy = proj.transform_point(hx, hy, pc)
                if any(k == kind and abs(pxy[0] - a) < 4e5 and abs(pxy[1] - b) < 4e5 for k, a, b in _seen): continue   # one letter per centre
                _seen.append((kind, pxy[0], pxy[1]))
                col = "#1f4fd8" if kind == "H" else "#d81e1e"
                ax.text(pxy[0], pxy[1], kind, color=col, fontsize=26, fontweight="bold", ha="center", va="center", zorder=7, clip_on=True,
                        path_effects=[pe.withStroke(linewidth=3, foreground="white")])
    elif bcast:
        if bc_land and not R.get("city"):
            land = _land_mask(lon, lat)
            ax.set_facecolor("#dfe6ec")                               # sea: soft gray; temperatures are shown on land only
            arr_ = np.where(land, arr, np.nan)
        else: arr_ = arr                                              # 850 mb: over the ocean too
        cs = ax.contourf(X, Y, arr_, levels=bc_lv, cmap=bc_cm, extend="both", antialiased=True, zorder=1)
    elif sat:                                                         # a picture, not filled contours: every grid box in its own shade
        cs = ax.pcolormesh(X, Y, np.ma.masked_invalid(np.asarray(arr)), shading="nearest", rasterized=True, zorder=1, **_bands(P_["cmap"], P_["levels"]))
    else:
        lift = .001 if hasattr(P_["cmap"], "own_over") else 0      # a value right on a break takes the colour that starts there (contourf gives it the one below)
        cs = ax.contourf(X, Y, np.asarray(arr) + lift, levels=P_["levels"], extend=P_["extend"], antialiased=True, **_bands(P_["cmap"], P_["levels"]))
        if snow: cs.set_edgecolor("face"); cs.set_linewidth(.35)     # many thin steps: no light hairlines between them
    if cont is not None and P_["cont_levels"] and not P_.get("ptype"):
        c2 = ax.contour(X, Y, cont, levels=P_["cont_levels"], colors="#1a1a1a", linewidths=.7)
        try: ax.clabel(c2, fmt="%d", fontsize=7, inline=True)
        except Exception: pass
    if wind is not None:
        u, v = wind; wlon, wlat = wind_grid if wind_grid else (lon, lat); st = 28 if region == "nh" else max(1, len(wlon) // 36)
        LO, LA = np.meshgrid(wlon[::st], wlat[::st])
        ax.barbs(LO, LA, u[::st, ::st] * 1.94384, v[::st, ::st] * 1.94384, length=4.2, linewidth=.5, color="#222", transform=pc, regrid_shape=20 if region == "nh" else 24)
    res = "110m" if region == "nh" else "50m"
    if R.get("city"): _city_base(ax, proj, pc, R, None if P_.get("ptype") or P_["id"] == "refc" else (arr, lon, lat), P_, snow)
    big = _big(R)
    if R.get("city"): pass
    elif bcast:
        ax.add_feature(cf.BORDERS.with_scale(res), linewidth=1.1, edgecolor="#ffffff", zorder=5)
        if R["proj"] != "eu": ax.add_feature(cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "50m"), facecolor="none", edgecolor="#ffffff", linewidth=.8 if big else 1.1, zorder=5)
        ax.coastlines(resolution=res, linewidth=.6, color="#7d8b97", zorder=6)
        _city_labels(ax, proj, pc, arr, lon, lat, R)
    else:
        # Outlines go on top of the colors (zorder 5) so coastlines, borders and state lines stay visible under rain,
        # snow and ice; a bit heavier and darker than before so the US stands out.
        lines = [(cf.COASTLINE.with_scale(res), .55, "#46525e"), (cf.BORDERS.with_scale(res), .66, "#46525e")]   # thin, no halo
        if region != "nh" and R["proj"] != "eu":                          # (state lines; the file has none for most of Europe)
            lines.append((cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "50m"), .45 if big else .6, "#46525e"))
        if detail:                                                   # detailed map: the heavier black outlines with a white halo
            lines = [(cf.COASTLINE.with_scale(res), 1.0, "#000"), (cf.BORDERS.with_scale(res), 1.2, "#000")]
            if region != "nh" and R["proj"] != "eu": lines.append((cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "50m"), .8 if big else 1.1, "#1e1e1e"))
            for feat, lw, col in lines:
                ax.add_feature(feat, facecolor="none", edgecolor=(1, 1, 1, .8), linewidth=lw + 1.8, zorder=5)
        elif snow:
            lines = [(f, .5 if big else .8, "#000") for f, _, _ in lines + [(cf.LAKES.with_scale("50m"), 0, "")]]
            if not big and R["proj"] != "eu":                              # (county lines: the US only)
                from matplotlib.collections import LineCollection
                ax.add_collection(LineCollection(_counties(region, R, proj), colors=[(.78, .8, .84, .6)], linewidths=.35, zorder=4.5), autolim=False)
        elif hasattr(P_["cmap"], "own_over"):                        # scales with very dark colours: a faint light edge keeps the state lines visible
            for feat, lw, col in lines: ax.add_feature(feat, facecolor="none", edgecolor=(1, 1, 1, .55), linewidth=lw + .8, zorder=5)
        if sat: lines = [(f, lw, "#f6d860") for f, lw, _ in lines]
        for feat, lw, col in lines:
            ax.add_feature(feat, facecolor="none", edgecolor=col, linewidth=lw, zorder=5.2)
    city_amt = P_["id"] in CITY_AMT and R["ext"] is not None and not P_.get("ptype") and not snow
    if city_amt:
        _city_labels(ax, proj, pc, np.asarray(arr, dtype="float64"), lon, lat, R, fmt=lambda v: (f"{v:.1f}" if v < 9.95 else f"{v:.0f}").replace(".0", "") + '"', skip=.1, halo=3.2)
    if snow and R["ext"] is not None and not R.get("city"): _snow_numbers(ax, proj, pc, R, label_data or (arr, lon, lat), P_)
    if label_data is not None and R["ext"] is not None and not R.get("city") and not bcast and not city_amt and not snow:
        import matplotlib.patheffects as pe
        v, vlon, vlat = label_data
        amt = P_.get("labels") == "amt"                                        # amounts (snow): 0.5, 1, 2.5, 12 ... and nothing where it's dry
        x0, x1, y0, y1 = R["ext"]
        ncol = 22 if _big(R) else (16 if R["group"] == "US Regions" else 12)
        st = max(1, int(round(((x1 - x0) / ncol) / 0.25)))
        ii = np.arange(st // 2, v.shape[0], st); jj = np.arange(st // 2, v.shape[1], st)
        LO, LA = np.meshgrid(vlon[jj], vlat[ii]); VV = v[np.ix_(ii, jj)]
        LOs = np.where(LO > 180, LO - 360, LO)
        shift = (np.arange(LO.shape[0]) % 2)[:, None] * (st * 0.125)          # stagger alternate rows so numbers don't stack
        m = (LOs > x0 + .3) & (LOs < x1 - .3) & (LA > y0 + .2) & (LA < y1 - .2)
        land = _land()
        if land is not None:                                                   # numbers over land only
            import shapely
            m &= shapely.contains_xy(land, LOs, LA)
        pts = proj.transform_points(pc, LOs[m] + shift[np.where(m)[0], 0] * 0, LA[m])
        xl, yl = ax.get_xlim(), ax.get_ylim()
        for (px, py, _), val in zip(pts, VV[m]):
            if xl[0] < px < xl[1] and yl[0] < py < yl[1] and np.isfinite(val):
                if amt and val < 0.5: continue                                 # snow totals: only where it snows
                ax.text(px, py, (f"{val:.1f}".rstrip("0").rstrip(".") if val < 10 else f"{val:.0f}") if amt else f"{val:.0f}", fontsize=7.5 if ncol > 12 else 9, ha="center", va="center",
                        color="#ffffff" if amt else "#0b0b0b", fontweight="bold" if amt else "semibold", clip_on=True,
                        path_effects=[pe.withStroke(linewidth=2.2 if amt else 1.8, foreground=(0, 0, 0, .85) if amt else (1, 1, 1, .55))], zorder=6)
    try:
        gl = ax.gridlines(draw_labels=(region != "nh"), linewidth=.3, color="#00000030", linestyle=":", x_inline=False, y_inline=False)
        if region != "nh":
            gl.top_labels = False; gl.right_labels = False; gl.left_labels = False; gl.rotate_labels = False;   # left labels were clipped to a bare "N"
            gl.xlabel_style = gl.ylabel_style = {"size": 7.5, "color": "#111"}
    except Exception:
        ax.gridlines(draw_labels=False, linewidth=.3, color="#00000030", linestyle=":")
    try:
        if P_.get("ptype"): raise ValueError
        vv = np.asarray(arr, dtype="float64")
        if R.get("city") or R["proj"] == "eu": vv = vv[np.ix_((np.asarray(lat) >= R["ext"][2]) & (np.asarray(lat) <= R["ext"][3]), (_180(lon) >= R["ext"][0]) & (_180(lon) <= R["ext"][1]))]      # a close-up's numbers are for the towns shown, not the miles around them
        vv = vv[np.isfinite(vv)]
        if vv.size: fig.text(.988, .052, f"Max: {vv.max():.1f} \u2022 Min: {vv.min():.1f}", fontsize=8.5, fontweight="bold", ha="right", va="bottom", color="#111")
    except Exception: pass
    # header strip + colour bar
    fig.patches.append(Rectangle((0, .935), 1, .065, transform=fig.transFigure, facecolor="#0a1b30", edgecolor="none", zorder=0))
    tl_full = title_l + (f"  \u2022  {region_label}" if R["group"] != "Global & Continental" else "")
    fs = min(12.5, R["size"][0] * 72 * .97 / (0.64 * (len(tl_full) + len(title_r) + 3)))        # shrink so left and right text never collide
    fig.text(.012, .967, tl_full, color="#ffffff", fontsize=fs, fontweight="bold", va="center")
    fig.text(.988, .967, title_r, color="#f2a900", fontsize=fs, fontweight="bold", va="center", ha="right")
    if P_.get("ptype"):
        for i, (nm, lab) in enumerate((("rain", "Rain"), ("frzr", "Freezing Rain"), ("sleet", "Sleet / Mix"), ("snow", "Snow"))):
            cx = fig.add_axes([0.03 + i * .245, 0.05, 0.22, 0.016])
            cbp = fig.colorbar(pcs[nm], cax=cx, orientation="horizontal"); cbp.set_ticks([0.01, 0.05, 0.1, 0.2, 0.4]); cbp.ax.set_xticklabels([".01", ".05", ".1", ".2", ".4"])
            cbp.ax.tick_params(labelsize=7, length=2); cbp.ax.set_title(lab, fontsize=7.5, pad=2, loc="left")
        fig.text(.988, .012, "Precipitation rate (in/hr, 6-h average)  \u2022  " + ("dashed: 1000-500 mb thickness (dam)" if detail else "H/L: high and low pressure"), fontsize=7.5, color="#444", ha="right", va="bottom")
        fig.text(.012, .012, "CommunicateWeather", fontsize=7.5, color="#888", va="bottom")
        to_webp(fig, path); plt.close(fig); return
    cax = fig.add_axes([0.08, 0.05, 0.62, 0.02])
    cb = fig.colorbar(cs, cax=cax, orientation="horizontal"); cb.ax.tick_params(labelsize=8, length=2)
    lv_ = P_["levels"]; nl = len(lv_)
    if bcast: cb.set_ticks(list(range(-40, 121, 10)) if bc_scale == "F" else list(range(-40, 41, 5))); cb.outline.set_visible(False)
    elif hasattr(P_["cmap"], "own_over"): scale_ticks(cb, lv_, .62 * R["size"][0] * 100)
    elif plain: cb.set_ticks(lv_); cb.ax.set_xticklabels([f"{x:g}" for x in lv_])
    elif nl > 40: cb.set_ticks(lv_[::10])
    elif nl > 14: cb.set_ticks(lv_[::2])
    cb.set_label(P_["units"], fontsize=8, labelpad=-1)
    fig.text(.988, .018, "CommunicateWeather", fontsize=7.5, color="#888", ha="right", va="bottom")      # right side: on the left it covered the first numbers of the colour bar
    to_webp(fig, path); plt.close(fig)

def mem_label(nm):
    """Member name as people read it: the control run, or its number."""
    nm = str(nm)
    if nm in ("0", "c00", "000"): return "Control"
    return "#" + (nm.lstrip("p0") or "0")

def mem_layout(n):
    """Where each small map sits on the member grid image, as fractions of the image (x from the left, y from the top).
    The Models page uses this to tell which member was clicked; draw_members draws to the same numbers."""
    cols = 8 if n > 32 else 6 if n > 20 else 5; rows = int(np.ceil(n / cols)); pw, ph = 1.5, 1.0
    W, H = cols * pw + .2, rows * ph + 1.25
    top, bot = 1 - .5 / H, .78 / H
    return dict(cols=cols, rows=rows, W=W, H=H, gw=(1 - .2 / W) / cols, gh=(top - bot) / rows, x0=.1 / W, y0=.5 / H)

def draw_members(P_, region, da, title_l, title_r, path):
    """One small map per ensemble member ("postage stamps"), same colours as the total snow map. A member with no data
    keeps its spot (left blank) so the grid lines up with mem_layout for every hour."""
    import cartopy.crs as ccrs, cartopy.feature as cf
    R = REGIONS[region]; pc = ccrs.PlateCarree()
    proj = ccrs.LambertConformal(central_longitude=-100, central_latitude=45, standard_parallels=(33, 60))
    names = [str(m) for m in da["member"].values]
    lon, lat = da.longitude.values, da.latitude.values
    vals = P_["fill"]({P_["need"][0]: da.values}); lon = np.where(lon > 180, lon - 360, lon)
    L = mem_layout(len(names)); W, H, gw, gh = L["W"], L["H"], L["gw"], L["gh"]
    xy = proj.transform_points(pc, *np.meshgrid(lon, lat)); X, Y = xy[..., 0], xy[..., 1]            # projected once, not once per member
    fig = plt.figure(figsize=(W, H), dpi=100); fig.patch.set_facecolor("#ffffff")
    top = 1 - L["y0"]
    states = cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "110m", facecolor="none")
    cs = None
    for i, nm in enumerate(names):
        r_, c_ = divmod(i, L["cols"])
        ax = fig.add_axes([L["x0"] + c_ * gw, top - (r_ + 1) * gh + .1 * gh, gw * .98, gh * .9], projection=proj)
        ax.set_extent(R["ext"], pc); ax.set_facecolor("#ffffff")
        ok = np.isfinite(vals[i]).any()
        if ok:
            v = np.where(vals[i] >= P_["levels"][0], vals[i], np.nan)
            if np.isfinite(v).any():
                cs = ax.contourf(X, Y, v + .001, levels=P_["levels"], extend=P_["extend"], antialiased=True, **_bands(P_["cmap"], P_["levels"])); cs.set_edgecolor("face"); cs.set_linewidth(.2)
        ax.add_feature(cf.COASTLINE.with_scale("110m"), linewidth=.35, edgecolor="#555")
        ax.add_feature(cf.BORDERS.with_scale("110m"), linewidth=.35, edgecolor="#555")
        ax.add_feature(states, linewidth=.2, edgecolor="#888")
        ax.spines["geo"].set_linewidth(.4); ax.spines["geo"].set_edgecolor("#9fb3c8")
        ax.text(.02, .04, mem_label(nm) + ("" if ok else "  (no data)"), transform=ax.transAxes, fontsize=6, fontweight="bold", color="#0a1b30", va="bottom")
    fig.patches.append(Rectangle((0, 1 - .42 / H), 1, .42 / H, transform=fig.transFigure, facecolor="#0a1b30", edgecolor="none", zorder=0))
    fs = min(10.5, W * 72 * .97 / (0.64 * (len(title_l) + len(title_r) + 3)))
    fig.text(.008, 1 - .21 / H, title_l, color="#ffffff", fontsize=fs, fontweight="bold", va="center")
    fig.text(.992, 1 - .21 / H, title_r, color="#f2a900", fontsize=fs, fontweight="bold", va="center", ha="right")
    if cs is not None:
        cax = fig.add_axes([.06, .36 / H, .46, .12 / H]); cb = fig.colorbar(cs, cax=cax, orientation="horizontal")
        cb.ax.tick_params(labelsize=7, length=2); scale_ticks(cb, P_["levels"], .46 * W * 100, 7); cb.set_label("in", fontsize=7, labelpad=1)
    fig.text(.992, .5 / H, f"Each small map is one of the {len(names)} ensemble runs. Click one to open it big.", fontsize=7.5, color="#333", ha="right", va="center")
    fig.text(.992, .2 / H, "communicatewx.com", fontsize=8.5, fontweight="bold", color="#2563b0", ha="right", va="center")
    to_webp(fig, path); plt.close(fig)

def window(da, region):
    """Cut a DataArray to the region window, add a cyclic column where needed; returns (values, lon, lat) with lat ascending."""
    R = REGIONS[region]
    if isinstance(da, ByRegion): da = da[region]
    if R["proj"] == "pc": return da.values, da.longitude.values, da.latitude.values     # a storm view: the storm-centred grid as it is
    if R["ext"] is None:
        d = da.sortby("latitude").sel(latitude=slice(15, 90)).isel(latitude=slice(None, None, 2), longitude=slice(None, None, 2))
        v = d.values; lon = d.longitude.values
        v = np.concatenate([v, v[:, :1]], axis=1); lon = np.concatenate([lon, [lon[0] + 360]])
        return v, lon, d.latitude.values
    x0, x1, y0, y1 = R["ext"]
    if R["proj"] == "eu":                                                               # Europe lies across 0 degrees, where the models' grids begin and end
        d = _acc.west_east(da).sel(latitude=slice(y0 - 1, min(y1 + 1, 90)), longitude=slice(x0 - 1, x1 + 1))
        return d.values, d.longitude.values, d.latitude.values
    # The Lambert map's corners bulge past the lat/lon box (most at the top corners), so pad generously:
    # too little padding leaves white wedges in the corners of wide maps such as CONUS.
    px = max(8, 0.35 * (x1 - x0)); py = max(5, 0.3 * (y1 - y0))
    d = da.sortby("latitude").sel(latitude=slice(max(y0 - py, -90), min(y1 + py, 90)), longitude=slice((x0 - px) % 360, (x1 + px) % 360))
    return d.values, d.longitude.values, d.latitude.values

def ptype_fields(A, lon, lat, R):
    """Smooth precipitation-type map: blur each type's share and the rate, upsample so edges are smooth curves,
    give every point its dominant type, and find the pressure centres. Returns ((rate, masks, highs_lows), lon, lat, (mslp, thickness))."""
    from scipy.ndimage import gaussian_filter, zoom, maximum_filter, minimum_filter
    pr = np.clip(np.nan_to_num(A["apcp"]), 0, None) / 6.0 / 25.4                                  # mm per 6 h -> in/hr
    fr = np.stack([np.nan_to_num(A[k]).astype("float32") for k in ("crain", "csnow", "cicep", "cfrzr")])
    msl = gaussian_filter(np.nan_to_num(A["msl"] / 100, nan=1013.0), 1.0); th = gaussian_filter(np.nan_to_num((A["z500"] - A["z1000"]) / 10, nan=540.0), 1.0)
    from scipy.ndimage import binary_dilation
    gone = binary_dilation(~np.isfinite(A["msl"]) | ~np.isfinite(A["z500"]) | ~np.isfinite(A["z1000"]), iterations=3)   # outside a regional model's domain
    if gone.any(): msl = np.where(gone, np.nan, msl); th = np.where(gone, np.nan, th)
    # pressure centres on the model grid: local extremes over roughly 7 degrees, at least 2 hPa from the surroundings
    res = abs(float(lon[1] - lon[0])) if len(lon) > 1 else .25
    hl = []
    if R["ext"] is not None:
        n = max(5, int(round(7.0 / res)) | 1)
        x0, x1, y0, y1 = R["ext"]; LOs = np.where(lon > 180, lon - 360, lon)
        mf = np.where(np.isfinite(msl), msl, np.nanmean(msl) if np.isfinite(msl).any() else 1013.0)
        mean_ = gaussian_filter(mf, n / 2.0) if n < 60 else None
        if mean_ is None:                                      # a very fine grid: the same smooth average from every st-th point, far quicker
            st = n // 20; m_ = gaussian_filter(mf[::st, ::st], n / 2.0 / st)
            gi, gj = np.arange(mf.shape[0]) / st, np.arange(mf.shape[1]) / st; mean_ = np.apply_along_axis(lambda r_: np.interp(gj, np.arange(m_.shape[1]), r_), 1, m_)
            mean_ = np.apply_along_axis(lambda c_: np.interp(gi, np.arange(m_.shape[0]), c_), 0, mean_)
        for kind, fn, cmp in (("H", maximum_filter, 1), ("L", minimum_filter, -1)):
            ext_ = fn(mf, size=n, mode="nearest")
            ii, jj = np.where(np.isfinite(msl) & (mf == ext_) & (cmp * (mf - mean_) > 2.0))
            for i, j in zip(ii, jj):
                if x0 + .5 < LOs[j] < x1 - .5 and y0 + .5 < lat[i] < y1 - .5: hl.append((kind, float(LOs[j]), float(lat[i]), float(msl[i, j])))
        hl = hl[:30]
    # Crisp, model-native look (like the usual composite maps): no blurring of the rate or the type; only a light
    # linear upsample on zoomed maps so cell edges don't look like stair steps.
    k = 1 if R["ext"] is None or _big(R) else int(max(1, min(3, round(res / (.06 if R["group"] == "States" else .1)))))
    if k > 1:
        pr = np.clip(zoom(pr, k, order=1, mode="nearest"), 0, None); fr = np.stack([zoom(x, k, order=0, mode="nearest") for x in fr])
        msl = zoom(msl, k, order=3, mode="nearest"); th = zoom(th, k, order=3, mode="nearest")
        lon = np.linspace(lon[0], lon[-1], pr.shape[1]); lat = np.linspace(lat[0], lat[-1], pr.shape[0])
    dom = np.argmax(fr * np.array([1.0, 1.02, 1.04, 1.06])[:, None, None], axis=0)   # ties go to the wintry type
    dom = np.where(fr.max(axis=0) < .05, 0, dom)                                    # no type given: call it rain
    mk = [dom == i for i in range(4)]
    return (pr, mk, hl), lon, lat, (msl, th)

def smooth(arr, lon, lat, k):
    from scipy.ndimage import zoom
    return zoom(arr, k, order=3, mode="nearest"), np.linspace(lon[0], lon[-1], arr.shape[1] * k), np.linspace(lat[0], lat[-1], arr.shape[0] * k)

TRIES = 3             # builds an hour with a failed download is tried again before it is drawn with what there is

def _draws(region): return region not in _SKIP_REGIONS and (not _ONLY_REGIONS or region in _ONLY_REGIONS)

def work(args):
    """One forecast hour: load the fields once, render every parameter for every region that wants this hour."""
    mid, run_iso, f, outroot, want_ids = args
    S = SOURCES[mid]; run = dt.datetime.fromisoformat(run_iso)
    ps = [PBYID[i] for i in want_ids if i in PBYID]; gs = [i for i in want_ids if i not in PBYID]      # maps, and numbers for the Interactive map
    need = sorted({k for p in ps for k in p["need"]} | {k for i in gs for k in _grids.needs(i, PBYID)} | set(PT_NEEDS if (AIRPORTS and S.meteo) else []) | set(PT_HOURLY if (AIRPORTS and getattr(S, "hourly_points", False)) else []))
    chg = any(p["id"].startswith("d_") for p in ps)
    if chg: need = sorted(set(need) | ({"z500", "msl", "t2m"}))
    done, notes, pts, was = [], [], None, None
    import faulthandler; faulthandler.dump_traceback_later(int(os.environ.get("WATCHDOG", "900")), exit=False)
    try:
        _ens.MISSED.clear()
        F = S.load(run, f, vort_fields(need))
        if not F and not (AREA == "wd" and F is not None and set(need) <= set(_acc.KEYS + _acc.WEEK)): return done, [f"f{f:03d}: not published yet"], None      # (a model with nothing but totals has nothing to load)
        if _ens.MISSED:                                        # part of this hour did not arrive: leave it for the next build, unless it keeps happening
            what = ", ".join(_ens.MISSED[:6])
            if f"{f}" not in os.environ.get("CWX_AS_IS", "").split(","): return done, [f"f{f:03d}: incomplete ({what}), will be drawn again"], None
            print(f"  [{mid} f{f:03d}] still incomplete after {TRIES} tries, drawn with what there is: {what}", flush=True)
        add_vort(F); add_dyn(F)
        if getattr(S, "acc", False) and f > 0 and (chg or any(k in _acc.KEYS + _acc.WEEK for p in ps for k in p["need"]) or any(k in _acc.KEYS + _acc.WEEK for i in gs for k in _grids.needs(i, PBYID))):
            try:
                import xarray as xr
                tot, alat, alon = _acc.totals(mid, run, getattr(S, "acc_hours", None) or S.hours, f)
                for k, v in tot.items(): F[k] = xr.DataArray(v, coords={"latitude": alat, "longitude": alon}, dims=("latitude", "longitude"))
            except Exception as e:
                notes.append(f"f{f:03d} totals: {type(e).__name__}: {str(e)[:120]}")
        for p in ps:                                           # the next 5, 7 and 10 days against normal
            n = AVG_DAYS.get(p["id"])
            if n and f % 24 == 0 and f >= 24 * n:
                try: F[p["id"]] = avg_anom(mid, run, S, f, n)
                except Exception as e: notes.append(f"f{f:03d} {p['id']}: {type(e).__name__}: {str(e)[:120]}")
        if chg:                                                # change maps: read the last run's record, leave this run's for the next one
            try:
                was = _chg.add(mid, run, f, F)
                if _draws("conus"): _chg.save(mid, f"{run:%Y%m%d%H}", f, F)
            except Exception as e: print(f"  [{mid} f{f:03d}] change maps: {type(e).__name__}: {str(e)[:100]}", flush=True)
        if S.meteo or getattr(S, "hourly_points", False):
            try: pts = point_values(F)
            except Exception as e: notes.append(f"f{f:03d} points: {type(e).__name__}: {str(e)[:100]}")
        else: pts = F.pop("_ens", {}) if getattr(S, "ensmeteo", False) else {}
        valid = run + dt.timedelta(hours=f)
        tl = f"{S.name} {S.res}"
        tr = f"Hour: {f} \u2022 Valid: {valid:%HZ %a %d %b %Y}"
        tl = f"{S.name} {S.res} Init {run:%HZ %d %b %Y}"
        import xarray as xr
        clims = {}
        def normal(key, base):
            """The normal value of a field for this hour, on the model's own grid."""
            if key not in clims:
                cl = clim_field(key, valid, base)
                if key == "z500": cl = cl / 9.80665
                clims[key] = xr.DataArray(cl, coords={"latitude": base.latitude.values, "longitude": base.longitude.values}, dims=("latitude", "longitude"))
            return clims[key]
        def render(p, Fx, fo, title, region, R):
            """Draw one map of product p from the fields Fx into the file fo."""
            when = p["when"](run, f) if p.get("when") else S.when(run, f) if hasattr(S, "when") else tr
            arrs = {k: window(Fx[k], region) for k in p["need"]}
            lon, lat = arrs[p["need"][0]][1], arrs[p["need"][0]][2]
            A = {k: v[0] for k, v in arrs.items()}; st = 1
            if len(lon) > 1100:                                   # very fine grids (HRRR) on wide maps: every 2nd point is plenty
                st = int(np.ceil(len(lon) / 1100)); A = {k: v[::st, ::st] for k, v in A.items()}; lon, lat = lon[::st], lat[::st]
            if p["anom"]:
                key, fn = p["anom"]
                arr = fn(A, window(normal(key, Fx[key]), region)[0][::st, ::st])   # thinned the same way as the model grid
            elif p["ptype"]:
                arr = None
            else:
                arr = p["fill"](A)
            cont = p["contour"](A) if p["contour"] else None
            wind = (A[p["wind"][0]], A[p["wind"][1]]) if p["wind"] else None
            plon, plat = lon, lat; arr0 = arr
            if p["ptype"]:
                arr, plon, plat, cont = ptype_fields(A, lon, lat, R)
            elif R["ext"] is not None and len(lon) < (226 if p["cmap"] is SNOW_CM else 160) and np.isfinite(arr).all():   # (fields with gaps, like waves with no values over land, are upsampled gap-safe in draw_map)
                k = max(2, (450 if p["cmap"] is SNOW_CM else 200) // len(lon))      # snowfall: finer still, so its small steps have smooth edges
                arr, plon, plat = smooth(arr, lon, lat, k)
                arr = np.clip(arr, arr0.min(), arr0.max())            # the smooth curve can overshoot (it printed snowfall below zero)
                if cont is not None: cont = smooth(cont, lon, lat, k)[0]
            if os.environ.get("MODEL_TRACE"):
                a0 = arr[0] if isinstance(arr, tuple) else arr
                print(f"  [trace f{f:03d}] {p['id']}/{region} shape={np.shape(a0)} min={np.nanmin(a0):.3g} max={np.nanmax(a0):.3g} nan={int(np.isnan(a0).sum())}", flush=True)
            draw_map(p, region, arr, cont, wind, plon, plat, title, when, fo, region_label=R.get("label_f") or R["label"], wind_grid=(lon, lat), label_data=((arr0, lon, lat) if p["labels"] else None))
        for p in ps if PICTURES else ():
            if any(k not in F for k in p["need"]): continue
            for region, R in REGIONS.items():
                if (f > R["maxh"] and not hasattr(S, "when")) or (R["params"] is not None and p["id"] not in R["params"] and p["id"] not in EXTRA_IDS): continue   # (the "More maps" models choose their regions with regions_only)
                if _ONLY_REGIONS and region not in _ONLY_REGIONS: continue
                if region in _SKIP_REGIONS: continue
                if R["group"] == "States" and f > STATE_SHORT.get(p["id"], 999): continue
                if R["group"] in getattr(S, "skip_groups", ()): continue
                if R["group"] == "Cities" and mid not in CITY_MODELS: continue
                if getattr(S, "regions_only", None) and region not in S.regions_only: continue
                if p.get("na") and R["ext"] is None: continue          # totals only cover North America
                if p.get("only") and region not in p["only"]: continue
                if (R["proj"] == "pc") != any(isinstance(F[k], ByRegion) for k in p["need"]): continue       # storm views take storm grids, and only those
                if any(isinstance(F[k], ByRegion) and region not in F[k] for k in p["need"]): continue    # this storm's file is not out for this hour
                try:
                    d = outroot / mid / region / p["id"]; d.mkdir(parents=True, exist_ok=True)
                    # Already drawn by an earlier build of this same run and style (the folder is wiped when either changes):
                    # keep it. An hour too big for one build's time budget then finishes over two or three builds
                    # instead of starting from scratch every time and never finishing.
                    fo = d / f"{f:03d}.webp"
                    if p.get("members"):                                  # member snowfall: the grid of every member, then each member's own map
                        da = F[p["need"][0]]
                        if not (fo.exists() and fo.stat().st_size > 0): draw_members(p, region, da, f"{tl} \u2022 {p['label']}", tr, fo)
                        done.append((p["id"], region))
                        for i, nm in enumerate(da["member"].values):
                            one = da.isel(member=i, drop=True)
                            if not np.isfinite(one.values).any(): continue
                            pid = f"{p['id']}_{nm}"; dm = outroot / mid / region / pid; dm.mkdir(parents=True, exist_ok=True); fm = dm / f"{f:03d}.webp"
                            try:
                                if not (fm.exists() and fm.stat().st_size > 0):
                                    lab = mem_label(nm); lab = "Control" if lab == "Control" else "Member " + lab.lstrip("#")
                                    render(p, {p["need"][0]: one}, fm, f"{tl} \u2022 Total Snowfall (10:1), {lab} (in)", region, R)
                                done.append((pid, region))
                            except Exception as e:
                                notes.append(f"f{f:03d} {pid}/{region}: {type(e).__name__}: {str(e)[:100]}")
                        continue
                    if fo.exists() and fo.stat().st_size > 0: done.append((p["id"], region)); continue
                    if p["id"].startswith("d_"):
                        render(p, F, fo, f"{S.name} {S.res} Change: {run:%HZ %d %b} minus {was:%HZ %d %b} \u2022 {p['label']} ({p['units']})", region, R)
                        done.append((p["id"], region)); continue
                    render(p, F, fo, f"{tl} \u2022 {p['label']}" + (f" ({p['units']})" if p['units'] else ""), region, R)
                    done.append((p["id"], region))
                except Exception as e:
                    notes.append(f"f{f:03d} {p['id']}/{region}: {type(e).__name__}: {str(e)[:100]}")
                    if os.environ.get("MODEL_TRACE"): traceback.print_exc()
        far = far_ids(S) if gs else ()
        if AREA == "wd":                                       # south of the equator storms turn the other way: their spin counts as spin there too
            for k in F:
                if re.match(r"vort\d|hlcy\d", k): F[k] = F[k] * np.where(F[k].latitude < 0, -1, 1)[:, None]
        for g in gs:
            try:
                nd = _grids.needs(g, PBYID); storms = sorted(F[nd[0]]) if isinstance(F.get(nd[0]), ByRegion) else [None]
                if g in far and storms == [None]:
                    b = _grids.make(g, F, PBYID.get(g[2:]) if g.startswith("x_") else None, normal, far=True)
                    if b: d = outroot / mid / "gridnh" / g; d.mkdir(parents=True, exist_ok=True); (d / f"{f:03d}.webp").write_bytes(b); done.append((g, "gridnh"))
                for sid in storms if AREA or _draws("conus") else ():
                    b = _grids.make(g, F, PBYID.get(g[2:]) if g.startswith("x_") else None, normal, sid, far=AREA == "wd" and world_part(S, g)); gn = f"{g}@{sid}" if sid else g
                    if b:
                        d = outroot / mid / "grid" / gn; d.mkdir(parents=True, exist_ok=True)
                        (d / f"{f:03d}.webp").write_bytes(b); done.append((gn, "grid"))       # (not a picture; named like the frames so it is packed and cleaned up with them)
            except Exception as e:
                print(f"  [{mid} f{f:03d}] numbers {g}: {type(e).__name__}: {str(e)[:100]}", flush=True)
                if not (PICTURES or NUMBERS): notes.append(f"f{f:03d} {g}: {type(e).__name__}: {str(e)[:100]}")      # these are the maps now: the hour is made again
    except Exception as e:
        notes.append(f"f{f:03d}: {type(e).__name__}: {str(e)[:120]}")
    return done, notes, pts

_cday = {}
def avg_anom(mid, run, S, f, n):
    """Average 2 m temperature over the n days ending at hour f minus the 1990-2019 normal for those days (°F), from the
    totals records, which already hold every 6 hours of the run. The normal is the four times of day at the middle of the
    window: it moves in a straight line over a few days, so that is the window's average."""
    import xarray as xr
    hs = [h for h in (getattr(S, "acc_hours", None) or S.hours) if f - 24 * n < h <= f and h % 6 == 0]
    if len(hs) != 4 * n: raise RuntimeError(f"needs every 6 hours, has {len(hs)} of {4 * n}")
    tot = ref = None
    for h in hs:
        r = _acc.load(mid, f"{run:%Y%m%d%H}", h)
        if r is None or "t" not in r: raise RuntimeError(f"no record for hour {h}")
        tot = r["t"].astype("float64") if tot is None else tot + r["t"]; ref = r
    da = xr.DataArray((tot / len(hs)).astype("float32"), coords={"latitude": ref["lat"], "longitude": ref["lon"]}, dims=("latitude", "longitude"))
    a = run + dt.timedelta(hours=f - 12 * n); a = a.replace(hour=0); norm = 0
    for k in range(4):
        t = a + dt.timedelta(hours=6 * k); key = (t.timetuple().tm_yday, t.hour, da.shape)
        if key not in _cday: _cday[key] = clim_field("t2m", t, da)
        norm = norm + _cday[key] / 4
    return da.copy(data=((da.values - norm) * 1.8).astype("float32"))

def _work_tagged(args): return args[2], work(args)

_LAND = None
def _land():
    """Land polygons (Natural Earth 50m) minus the large lakes, for keeping map numbers off the water."""
    global _LAND
    if _LAND is None:
        try:
            import cartopy.io.shapereader as shp, shapely
            from shapely.ops import unary_union
            land = unary_union(list(shp.Reader(shp.natural_earth(resolution="50m", category="physical", name="land")).geometries()))
            lakes = unary_union(list(shp.Reader(shp.natural_earth(resolution="50m", category="physical", name="lakes")).geometries()))
            _LAND = land.difference(lakes); shapely.prepare(_LAND)
        except Exception as e:
            print("land mask unavailable:", e, flush=True); _LAND = False
    return _LAND or None

def warm_cartopy():
    """Download Natural Earth files once, before the workers fork."""
    if NUMBERS or not PICTURES: return
    import cartopy.io.shapereader as shp
    for res in ("50m", "110m"):
        for cat, nm in (("physical", "coastline"), ("cultural", "admin_0_boundary_lines_land")):
            shp.natural_earth(resolution=res, category=cat, name=nm)
    shp.natural_earth(resolution="50m", category="cultural", name="admin_1_states_provinces_lines")
    shp.natural_earth(resolution="50m", category="cultural", name="admin_1_states_provinces")
    for nm in ("land", "lakes"): shp.natural_earth(resolution="50m", category="physical", name=nm)
    try:                                                       # detailed lines for the city close-ups
        for c, nm in () if AREA else (("physical", "coastline"), ("physical", "lakes"), ("cultural", "admin_1_states_provinces_lines")): shp.natural_earth(resolution="10m", category=c, name=nm)
    except Exception as e: print("detailed lines unavailable:", e, flush=True)
    try: AREA or shp.natural_earth(resolution="10m", category="cultural", name="admin_2_counties")
    except Exception as e: print("county lines unavailable:", e, flush=True)
    _land()                                                    # build once before the workers fork

RENDER_VERSION = 11   # bump when map styling changes so cached frames are redrawn

MEM_SNOW = {"eps", "aifsens", "geps", "aigefs", "gefs", "reps"}

def model_params(S):
    """Parameters whose input fields this source can supply."""
    keys = set(S.fields) | set(getattr(S, "derived", ())) | {"d2m"} | (set(_acc.KEYS) if getattr(S, "acc", False) else set()) | (set(_acc.WEEK) if getattr(S, "weekly", False) else set()) | ({k + "_s" for k in ("t2m", "msl", "z500", "t850")} if getattr(S, "spread", False) else set())
    keys |= {f"vort{l}" for l in VORT_LEVELS if f"u{l}" in keys and f"v{l}" in keys and f"z{l}" in keys}
    keys |= {k for k, ins in DYN.items() if all(x in keys for x in ins)}
    if S.id in MEM_SNOW: keys.add("snow_mem")                  # ensembles whose member snow totals are kept: member snowfall maps
    if S.id in AVG_MODELS and AREA in ("", "wd"): keys |= set(AVG_DAYS)
    if S.id in _chg.MODELS and not AREA: keys |= set(_chg.KEYS)              # newest run minus the last one
    if "snod" not in S.fields: keys.discard("snod_chg")
    if "tmax" not in S.fields: keys -= {"tmax24", "tmin24"}
    keys -= set(getattr(S, "acc_skip", ()))
    if "frzr_tot" not in keys and S.id != "nbm" or getattr(S, "ens", False) or S.id in ("gefsx", "cfs"): keys.discard("ice_tot")      # (an average of many runs is not one ice storm)
    only = getattr(S, "params_only", None)
    free = {"z500", "z1000"} if NUMBERS and S.id == "arome" else ()        # its small files have no upper air: the type map goes without the thickness line
    return [p for p in PARAMS if all(k in keys or (k in free and p["id"] == "ptype") for k in p["need"]) and (only is None or p["id"] in only) and (p["id"] != "tcwind" or getattr(S, "tropical", False))
            and (p["id"] not in EXTRA_IDS or getattr(S, "extras", False))]

FAR = {"gfs", "ifs", "gdps", "icon", "ukmo", "aifs", "aigfs", "gefs", "eps", "geps", "aigefs", "aifsens"}
def far_ids(S):
    """Numbers for the whole hemisphere, from whoever draws its pictures: the global models."""
    return _grids.far_ids(model_params(S), STATE_PARAMS) if S.id in FAR and not AREA and _draws("nh") else set()

def world_part(S, g):
    """What the world files (scripts/areas.py) bring of these numbers: the southern half if the run already has the northern one, else the whole globe."""
    return "south" if S.id in FAR and g in _grids.far_ids(model_params(S)) else "world"

def _sig(run, ids):
    # run + map style only: adding a new map (like vorticity) must not throw away the hours already drawn for this run;
    # the new map simply starts with the next hours drawn and the next run.
    return f"{run.isoformat()}|v{RENDER_VERSION}"

def use_run(S, run):
    """Models whose hours depend on the run (ECMWF's 06z/18z go 90 h, 00z/12z 15 days): set S.hours for this run."""
    if hasattr(S, "hours_for") and run is not None: S.hours = S.hours_for(run)

def render_hours(mid, outroot, run, hrs, cache, only=None, procs=None, split=False):
    """Render the given forecast hours for one run (skipping hours already finished in `cache`). Returns notes."""
    use_run(SOURCES[mid], run)
    from pathlib import Path
    import shutil
    outroot = Path(outroot); cache = Path(cache); S = SOURCES[mid]
    ids = [p["id"] for p in model_params(S) if (only is None or p["id"] in only) and (PICTURES or not p["id"].startswith("d_"))]      # (the browser works out the change maps itself)
    pdir = cache / mid / "pts"; rf = cache / mid / "run.txt"; sig = _sig(run, ids)
    if not rf.exists() or rf.read_text().strip().split("|")[:2] != sig.split("|")[:2]:   # new model run or new styling: start clean
        shutil.rmtree(outroot / mid, ignore_errors=True); shutil.rmtree(cache / mid, ignore_errors=True)
        pdir.mkdir(parents=True, exist_ok=True); rf.write_text(sig)
    pdir.mkdir(parents=True, exist_ok=True)
    todo = [f for f in hrs if not (pdir / f"{f:03d}.npz").exists()]
    print(f"{mid} run {run:%Y-%m-%d %HZ}: {len(hrs) - len(todo)} hours cached, {len(todo)} to render: {todo}", flush=True)
    warm_cartopy(); build_regions(); extra_regions(S, run)
    try:                                                       # load Herbie (and let it write its settings file) once, before the workers
        import herbie  # noqa: F401                            # start: on a fresh machine several workers did it at the same moment and
    except Exception: pass                                     # one read a half-written file ("KeyError: 'default'", that hour failed)
    notes = []
    if S.meteo or getattr(S, "ensmeteo", False) or getattr(S, "hourly_points", False):
        try: load_airports(); _ens.AIRPORTS = [a for a in AIRPORTS if a["big"]]
        except Exception as e: notes.append(f"airports: {type(e).__name__}: {str(e)[:100]}")
    if todo and getattr(S, "acc", False) and any(i in _acc.KEYS + _acc.WEEK + tuple(AVG_DAYS) for i in ids):
        os.environ.setdefault("CWX_ACC_DIR", str(cache / "acc"))
        try: _acc.ensure(mid, run, [h for h in (getattr(S, "acc_hours", None) or S.hours) if h <= max(todo)], procs=procs or getattr(S, "procs", None) or os.cpu_count() or 2)
        except Exception as e: notes.append(f"totals records: {type(e).__name__}: {str(e)[:100]}")
    # With processors to spare (one new hour, two or four of them) the hour's maps are shared out between them, so a fresh
    # hour is on the site in a fraction of the time. Maps that need the run's totals stay together: those are worked out once.
    np_ = procs or getattr(S, "procs", None) or os.cpu_count() or 2
    gids = _grids.ids(model_params(S), getattr(S, "GRID", (1,) * 5)[4] < .06) if only is None and (AREA or _draws("conus") or far_ids(S)) else []
    if S.id == "arome": gids = [g for g in gids if g != "k_thk"]
    if not (PICTURES or AREA or _draws("conus")):                   # someone else makes the US numbers: only what the hemisphere's need is loaded
        far = far_ids(S); gids = [g for g in gids if g in far]; ids = [i for i in ids if far & set(_grids.ids([PBYID[i]]))]
    parts = 1
    if AREA == "wd" and getattr(S, "ens", False): split = False      # every share would download all the members again
    if split and todo and np_ >= 2 * len(todo) and len(ids) > 8:
        chg = [i for i in ids if i.startswith("d_")]                # change maps stay in one share: they read the last run's records once, and need the totals too
        tot = [i for i in ids if any(k in _acc.KEYS + _acc.WEEK + tuple(AVG_DAYS) for k in PBYID[i]["need"])]; rest = [i for i in ids if i not in tot and i not in chg]
        if np_ < 4 * len(todo):
            parts = 2; n = max(1, len(ids) // 2 - len(tot) - len(chg)); shares = [tot + chg + rest[:n], rest[n:]]
        else:                                                  # four or more: small shares keep every processor busy to the end (totals first, they take longest)
            # (a share of totals gets one ordinary map too, one this model has a field for: with nothing to download the hour would
            # count as not out yet. The AI GFS has no dew point, so its share of totals plus the dew point map never finished.)
            k_ = min(4, len(tot)); have_ = set(getattr(S, "fields", None) or ()); own = [i for i in rest if not have_ or have_ & set(PBYID[i]["need"])][:k_]
            shares = [tot[j::k_] + own[j:j + 1] for j in range(k_)]; more = [i for i in rest if i not in own]
            shares += ([chg + more[:1]] if chg else []); more = more[1:] if chg else more
            day = [i for i in more if shares and set(PBYID[i]["need"]) <= {"dmax", "dmin"}]; more = [i for i in more if i not in day]
            if day: shares[0] += day      # (not in every hour's file: alone they would count as not out yet too)
            shares += [more[j::6] for j in range(6) if more[j::6]]; parts = len(shares)
        got_ = [{k for i in x for k in PBYID[i]["need"]} for x in shares]
        for g in gids:                                         # each set of numbers goes where its fields are loaded already, the last such share if several
            nd = _grids.needs(g, PBYID); lack = [sum(k not in x for k in nd) for x in got_]
            j = max(k for k, x in enumerate(lack) if x == min(lack))
            if g.startswith("x_"): j = next((k for k, x in enumerate(shares) if g[2:] in x), j)       # with its own map: anything worked out for that is there already
            shares[j] = shares[j] + [g]
        jobs = [(mid, run.isoformat(), f, outroot, h_) for f in todo for h_ in shares]
    else: jobs = [(mid, run.isoformat(), f, outroot, ids + gids) for f in todo]
    tf = cache / mid / "tries.json"                             # how often each hour came in incomplete
    try: tries = json.loads(tf.read_text())
    except Exception: tries = {}
    os.environ["CWX_AS_IS"] = ",".join(k for k, v in tries.items() if v >= TRIES)
    held = {}                                                  # hour -> results of its parts so far
    if jobs:
        import multiprocessing as mp
        limit = int(os.environ.get("HOUR_TIMEOUT", "900"))
        pool = Pool(procs or getattr(S, "procs", None) or os.cpu_count() or 2, maxtasksperchild=4)
        try:
            it = pool.imap_unordered(_work_tagged, jobs)
            budget = float(os.environ.get("SHARD_BUDGET", "0") or 0)       # seconds; the rest is picked up by the next build
            stop = time.time() + budget if budget else None
            for k_, _ in enumerate(jobs):
                wait = limit if stop is None else min(limit, stop - time.time())
                if wait <= 0:
                    print(f"time budget used: {k_}/{len(jobs)} hours finished this build, the rest wait for the next one", flush=True); break
                try: fh, (done, nt, pts) = it.next(timeout=wait)
                except mp.TimeoutError:
                    if stop is not None and time.time() >= stop - 1:
                        print(f"time budget used: {k_}/{len(jobs)} hours finished this build, the rest wait for the next one", flush=True); break
                    notes.append(f"gave up: no forecast hour finished within {limit // 60} min"); print(notes[-1], flush=True); break
                notes += [n for n in nt if "not published yet" not in n]
                if parts > 1:                                         # the hour counts once every part is in
                    held.setdefault(fh, []).append((done, nt, pts))
                    if len(held[fh]) < parts: continue
                    got = held.pop(fh); done = [x for g in got for x in g[0]]; nt = [x for g in got for x in g[1]]
                    pts = None if any(g[2] is None for g in got) else {k: v for g in got for k, v in g[2].items()}
                if any("incomplete (" in n for n in nt): tries[str(fh)] = tries.get(str(fh), 0) + 1; tf.write_text(json.dumps(tries))
                if pts is not None and not nt:                            # only mark an hour finished if nothing went wrong
                    ddir = cache / mid / "done"; ddir.mkdir(parents=True, exist_ok=True)
                    dfn = ddir / f"{fh:03d}.json"; prior = []
                    try: prior = json.loads(dfn.read_text()) if dfn.exists() else []
                    except Exception: prior = []
                    merged = sorted({tuple(x) for x in prior} | {tuple(x) for x in done})       # a later pass for more regions adds to the hour
                    dfn.write_text(json.dumps([list(x) for x in merged]))
                    np.savez(pdir / f"{fh:03d}.npz", **pts)
                    if hasattr(S, "tidy"): S.tidy(run, fh)
        finally:
            pool.terminate(); pool.join()
    return notes

def assemble(mid, outroot, run, cache, hrs):
    """Build the manifest entry + airport JSON from whatever frames and point files exist on disk."""
    from pathlib import Path
    outroot = Path(outroot); cache = Path(cache); S = SOURCES[mid]
    notes = []
    build_regions(); extra_regions(S, run)
    if S.meteo or getattr(S, "ensmeteo", False) or getattr(S, "hourly_points", False):
        try: load_airports(); _ens.AIRPORTS = [a for a in AIRPORTS if a["big"]]
        except Exception as e: notes.append(f"airports: {type(e).__name__}: {str(e)[:100]}")
    pbh, pdir = {}, cache / mid / "pts"
    for f in hrs:
        fn = pdir / f"{f:03d}.npz"
        if fn.exists():
            try:
                with np.load(fn) as z: pbh[f] = {k: z[k] for k in z.files}        # 'with' closes the file (the server ran out of open files)
            except Exception as e: notes.append(f"F{f:03d} town data damaged ({type(e).__name__}); skipped"); fn.unlink(missing_ok=True)
    have = {}                                                       # {param: {region: [hours]}} from the per-hour "done" markers
    ddir = cache / mid / "done"
    if ddir.exists():
        for fn in sorted(ddir.glob("*.json")):
            f = int(fn.stem)
            if f not in hrs: continue
            try: rows = json.loads(fn.read_text())
            except Exception as e:                                  # a damaged marker: that hour is left out (and drawn again), not the whole model
                notes.append(f"F{f:03d} done marker damaged ({type(e).__name__}); skipped"); fn.unlink(missing_ok=True); continue
            for pid, reg in rows: have.setdefault(pid, {}).setdefault(reg, []).append(f)
    params, mlist = [], []
    def members(p):
        """The members on a map that shows every one of them, in the order of their numbers."""
        if not p.get("members"): return {}
        try: names = [str(x) for x in (_ens.GEFSMem if mid == "gefs" else S).mem_names(run)]
        except Exception as ex: notes.append(f"member list: {type(ex).__name__}: {str(ex)[:100]}"); names = []
        return {"mem": names} if names else {}
    for p in PARAMS:
        rr = {reg: sorted(h) for reg, h in have.get(p["id"], {}).items() if reg in REGIONS}
        if not rr: continue
        e = {"id": p["id"], "group": p["group"], "label": p["label"], "units": p["units"], "popular": p["id"] in POPULAR, "regions": rr}
        if p.get("members"):                                          # member snowfall: who is where on the grid, and each member's own map
            try:
                names = members(p).get("mem")
                if names:
                    e["mem"] = names; e["grid"] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in mem_layout(len(names)).items() if k not in ("W", "H")}
                    for nm in names:
                        mr = {reg: sorted(h) for reg, h in have.get(f"{p['id']}_{nm}", {}).items() if reg in REGIONS}
                        if mr:
                            lab = mem_label(nm)
                            mlist.append({"id": f"{p['id']}_{nm}", "group": p["group"], "label": "Total Snowfall (10:1), " + ("Control" if lab == "Control" else "Member " + lab.lstrip("#")),
                                          "units": p["units"], "popular": False, "memof": p["id"], "regions": mr})
            except Exception as ex: notes.append(f"member list: {type(ex).__name__}: {str(ex)[:100]}")
        params.append(e)
    params += mlist
    nums = {g: sorted(r_["grid"]) for g, r_ in sorted(have.items()) if "grid" in r_}         # for pack.py only, which takes it out again
    farn = {g: sorted(r_["gridnh"]) for g, r_ in sorted(have.items()) if "gridnh" in r_}
    if not PICTURES:                                                # a map is there when its numbers are
        was = {e["id"]: e for e in params}; got = _grids.maps_in({f"{r}/{g}": h for r, n in (("grid", nums), ("gridnh", farn)) for g, h in n.items()}, PARAMS)
        params = [{**was.get(p["id"], {"id": p["id"], "group": p["group"], "label": p["label"], "units": p["units"], "popular": p["id"] in POPULAR, **members(p)}), "regions": got[p["id"]]}
                  for p in model_params(S) if p["id"] in got and not (mid == "arome" and p["id"] == "ptype_d")]                  # (that one is about the thickness)
    entry = {"id": mid, "name": S.name, "res": S.res, "run": run.isoformat(), **({"numbers": True} if NUMBERS else {}), "init": f"{run:%HZ %m/%d}", "ens": bool(getattr(S, "ens", False)), "ai": bool(getattr(S, "ai", False)), "long": bool(getattr(S, "long", False)), "sig": f"v{RENDER_VERSION}-" + "-".join(sorted(REGIONS))[:0] + str(sum(v["group"] != "Cities" for v in REGIONS.values())),
             "regions": [{"id": k, "label": v["label"], "group": v["group"]} for k, v in REGIONS.items()], "params": params, **({"grid": nums} if nums else {}), **({"gridnh": farn} if farn else {})}
    if S.meteo:
        try: entry["meteo"] = write_meteo(mid, run, outroot, pbh)
        except Exception as e: notes.append(f"meteo json: {type(e).__name__}: {str(e)[:100]}")
    if getattr(S, "hourly_points", False):                       # short-range models: hour-by-hour town data for the Home page
        try: entry["hourly"] = write_meteo(mid, run, outroot, pbh)
        except Exception as e: notes.append(f"hourly json: {type(e).__name__}: {str(e)[:100]}")
    if getattr(S, "ensmeteo", False) and _ens.AIRPORTS:
        try: entry["ensmeteo"] = _ens.write_points(mid, run, outroot.parent / "ens", pbh, _ens.AIRPORTS)
        except Exception as e: notes.append(f"ensemble points: {type(e).__name__}: {str(e)[:100]}"); traceback.print_exc()
    return entry, notes

