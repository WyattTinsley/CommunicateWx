"""The maps that are made beside our own models' normal ones (scripts/blend/side*.py): names, groups, colours. Kept out of models.PARAMS, so no
other model ever draws them. PARTS: part name -> its maps; the Models page gets their colours through models.color_keys."""
import models as M
from models import P, lv, ramp, exact
PARTS = {}

def A(part, id, group, label, units, levels, cmap, **k): PARTS.setdefault(part, []).append(P(id, group, label, units, ["side"], lambda f: f["side"], levels, cmap, **k))
def page(part, names): return [dict(id=p["id"], group=p["group"], label=p["label"], units=p["units"], needs=names(p["id"])) for p in PARTS[part]]
def step(id):
    import grids
    return .5 if id in ("simir", "wvsat") else grids._step(next(p for L in PARTS.values() for p in L if p["id"] == id))

WET, TEN = exact(["#7a4a1c", "#a06a30", "#c89a5c", "#e6c998", "#f5ecd6", "#e0f0d8", "#a9d99a", "#5fb562", "#2a8a48", "#0f5a36", "#0f5a36"]), lv(0, 100, 10)
SU, WI, CO, CL, PR = "Surface · Moisture", "Surface · Winter", "Surface · Convection", "Surface · Clouds", "Surface · Pressure & Wind"
UP = lambda l: f"Upper Air · {l} mb"
GREY = ["#eceff2", "#d3d9df", "#b9c2cc", "#ffe14a", "#f9a12b", "#ee6f1e", "#d92420", "#8c0f1c", "#5a0a14"]

# ---- part "up", our 16-day run: the layers between its own, from the GFS (scripts/blend/side_up.py)
A("up", "soilw", SU, "Soil Moisture, Top 4 Inches", "% by volume", lv(5, 50, 5), exact(["#8a5a1f", "#ae7a35", "#cda35f", "#e9d6ae", "#d8f0d4", "#a9dca4", "#70c070", "#3a9f4a", "#0c5a26", "#0c5a26"]))
_L = [3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 17, 20, 25]; A("up", "kratio", WI, "Snow Ratio (Kuchera)", ":1", _L, ramp([(3, "#f2c230"), (7, "#f7ecb0"), (10, "#d6ecf7"), (13, "#5fa2ea"), (17, "#3a2a94"), (25, "#c46bd0")], _L), extend="max")
A("up", "tmaxc", WI, "Warmest Air Aloft (Ground to 500 mb)", "°C", lv(-20, 20, 2), ramp(M.TEMP_C, lv(-20, 20, 2)))
_L = [0, 500, 1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 10000, 12000, 14000, 16000]; A("up", "frzl", WI, "Freezing Level (Above Sea Level)", "ft", _L, ramp([(0, "#5a1b8a"), (1000, "#2a5ec8"), (3000, "#5fc8e8"), (6000, "#a9dca4"), (9000, "#f2e04a"), (12000, "#ee6a2a"), (16000, "#a0141c")], _L), extend="max")
_L = [1, 2, 4, 6, 8, 10, 15, 20, 30]; A("up", "dgzw", WI, "Lift in the Snow Growth Layer", "µb/s", _L, ramp([(1, "#e3eefa"), (6, "#86b4e6"), (10, "#2a5ec8"), (15, "#8a30b6"), (30, "#f271b0")], _L), extend="max")
A("up", "sqp", WI, "Snow Squall Parameter", "", [.5, 1, 2, 3, 4, 6, 8, 10], exact(["#cfe3f7", "#8fbaf0", "#3f7fe0", "#2a3fb8", "#6a1fa8", "#a040c8", "#e070d0", "#f7b8e0"]), extend="max")
for _k, _n in (("lcc", "Low"), ("mcc", "Middle"), ("hcc", "High")): A("up", _k, CL, f"{_n} Cloud Cover", "%", TEN, ramp(M.CLOUD, TEN), extend="neither")
_J, _W = [20, 30, 40, 50, 60, 70, 80, 90, 100, 120, 140, 160, 180], [15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80]
for _l in (200, 300): A("up", f"wind{_l}", "Upper Air · Jet Level", f"{_l} mb Wind & Height", "kt", _J, ramp(M.JET, _J), extend="max")
A("up", "wind925", UP(925), "925 mb Wind & Height", "kt", _W, ramp([(15, "#e8f3fb"), (25, "#9ccbeb"), (35, "#4f9ad6"), (45, "#f2d44a"), (55, "#ee6a2a"), (70, "#a0141c"), (80, "#5a1b8a")], _W), extend="max")
_L = lv(-46, 0, 2); A("up", "t500n", UP(500), "500 mb Temperature, Height & Wind", "°C", _L, ramp([(-46 + 46 * f, c) for f, c in ((0, "#f2e8ff"), (.12, "#9a5fd0"), (.25, "#3a2a94"), (.4, "#2a7fe6"), (.52, "#8fd6f2"), (.62, "#d8f0d4"), (.72, "#70c070"), (.82, "#f2e04a"), (.92, "#ee6a2a"), (1, "#a0141c"))], _L))
A("up", "t700n", UP(700), "700 mb Temperature, Height & Wind", "°C", lv(-30, 18, 2), ramp(M.TEMP_C, lv(-30, 18, 2)))
for _l in (925, 850, 700, 500, 300, 200): A("up", f"rh{_l}", UP(_l) if _l > 300 else "Upper Air · Jet Level", f"{_l} mb Relative Humidity & Wind", "%", TEN, WET, extend="neither")
_L = lv(-30, 26, 2)
for _l in (925, 850): A("up", f"td{_l}", UP(_l), f"{_l} mb Dew Point, Height & Wind", "°C", _L, ramp([(-30, "#8a5a1f"), (-15, "#d9bd8a"), (-5, "#f5ecd6"), (2, "#b6eea4"), (8, "#2a9e3a"), (14, "#2a7fe6"), (20, "#5a1b8a"), (26, "#e07ad6")], _L))
_L = [-30, -20, -15, -10, -7, -5, -3, -1, 1, 3, 5, 7, 10, 15, 20, 30]
for _l in (850, 700, 500): A("up", f"omg{_l}", UP(_l), f"{_l} mb Rising and Sinking Air & Height", "µb/s", _L, M._chg_cmap(["#dfe8f0", "#c1d3e2", "#9db9d0", "#7a9dbb", "#5b80a2", "#40648a", "#294a70"], ["#fdeacb", "#fbd08a", "#f4a94a", "#e67e22", "#c0392b", "#8c1f5a", "#5a1b8a"]))
A("up", "tadv700", UP(700), "700 mb Temperature Advection, Height & Wind", "°C/hr", M.TADV_LV, M._chg_cmap(M._LOWER, M._HIGHER))
A("up", "fgen850", UP(850), "850 mb Frontogenesis & Height", "K/100 km/3 hr", M.FGEN_LV, exact(M.FGEN_C), extend="max")
JL = "Upper Air · Jet Level"
_L = [100, 150, 200, 250, 300, 350, 400, 450, 500, 600, 700]; A("up", "pv2p", JL, "Dynamic Tropopause Pressure & Wind (2 PVU)", "mb", _L, ramp([(100, "#f5f7fa"), (200, "#cfe0ee"), (300, "#7fb1e2"), (400, "#2c6bb8"), (500, "#5a1b8a"), (700, "#e0206e")], _L))
_L = lv(270, 390, 6); A("up", "pv2t", JL, "Dynamic Tropopause Potential Temperature (2 PVU)", "K", _L, ramp([(270, "#5a1b8a"), (300, "#2a5ec8"), (320, "#5fc8e8"), (335, "#a9dca4"), (350, "#f2e04a"), (365, "#ee6a2a"), (390, "#8a0f1c")], _L))
_L = [.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10]; A("up", "pv330", JL, "330 K Potential Vorticity & Wind", "PVU", _L, ramp([(.5, "#eef2f6"), (1.5, "#b8d4f2"), (3, "#3f86d3"), (5, "#5a1b8a"), (8, "#e0206e"), (10, "#f2a03a")], _L), extend="max")
_L = [300, 400, 450, 500, 550, 600, 650, 700, 750, 800, 850, 900, 950, 1000]
for _l in (290, 300): A("up", f"isen{_l}", "Upper Air · Isentropic", f"{_l} K Surface: Pressure & Wind (Isentropic Lift)", "mb", _L, ramp([(300, "#f5f7fa"), (500, "#b6d6f2"), (700, "#3fbf7a"), (850, "#f2c230"), (1000, "#c0141c")], _L))
A("up", "okubo", UP(850), "850 mb Okubo-Weiss (Spin vs Stretching)", "10⁻¹⁰ s⁻²", [-200, -150, -100, -70, -50, -30, -20, -10, 10, 20, 30, 50, 70, 100, 150, 200], M._chg_cmap(M._HIGHER, M._LOWER))
A("up", "ivt", "Upper Air · Moisture", "Moisture Transport (IVT, Atmospheric Rivers)", "kg/m/s", [150, 200, 250, 300, 400, 500, 600, 700, 800, 1000, 1250], exact(["#e8f3dc", "#c9e8b4", "#f7f06a", "#f7d040", "#f7a130", "#ee6a2a", "#d62a22", "#a0141c", "#c4307a", "#8a2ab0", "#5a1b8a"]), extend="max")
A("up", "qdiv", JL, "Upper Divergence (200–400 mb Average)", "10⁻⁵ s⁻¹", [-6, -4, -3, -2, -1.5, -1, -.5, -.25, .25, .5, 1, 1.5, 2, 3, 4, 6], M._chg_cmap(["#f3e6cf", "#e3c998", "#cda35f", "#ae7a35", "#8a5a1f", "#643d11", "#432608"], ["#e0f0ea", "#b0dccb", "#74c0a5", "#3a9f80", "#1c7d62", "#0c5a46", "#05382c"]))
_L = [-12, -10, -8, -6, -5, -4, -3, -2, -1, 0, 2, 4, 8, 12, 16]; A("up", "li", CO, "Lifted Index", "°C", _L, ramp([(-12, "#5a1b8a"), (-8, "#c4161c"), (-4, "#f29a3a"), (-1, "#f7f06a"), (0, "#d8f0d4"), (4, "#d9dee4"), (16, "#9aa4ae")], _L))
EHI = [.1, .25, .5, 1, 1.5, 2, 3, 4, 5]; A("up", "ehi3", CO, "Energy Helicity Index, 0–3 km", "", EHI, exact(GREY), extend="max")
A("up", "lap03", CO, "0–3 km Lapse Rate", "°C/km", [4, 5, 5.5, 6, 6.5, 7, 7.5, 8, 8.5, 9], exact(["#eceff2", "#dde2e7", "#d3d9df", "#b9c2cc", "#ffe14a", "#f9a12b", "#ee6f1e", "#d92420", "#8c0f1c", "#5a0a14"]), extend="max")
A("up", "cross", CO, "Wind Crossover, 850 to 500 mb (Where There Is CAPE)", "°", lv(0, 120, 10), ramp([(0, "#eceff2"), (20, "#b8e0a0"), (40, "#f2e04a"), (60, "#f29a3a"), (90, "#d93a2a"), (120, "#5a1b8a")], lv(0, 120, 10)), extend="max")

# ---- part "hr", our short range: the HRRR's storm and snow fields and a few of our own (scripts/blend/side_hr.py). simir, uh and hail look like the other models' maps
HR, SA = "Surface · High-Detail Storms", "Surface · Clouds & Satellite"
for _k in ("simir", "uh", "hail"): _p = next(p for p in M.PARAMS if p["id"] == _k); A("hr", _k, {"simir": SA}.get(_k, HR), _p["label"], _p["units"], _p["levels"], _p["cmap"], extend=_p["extend"])
A("hr", "snod", WI, "Snow Depth", "in", M.SNOW_LV, M.SNOW_CM, extend="max")
A("hr", "snodp", WI, "Snow Depth Gained So Far", "in", M.SNOW_LV, M.SNOW_CM, extend="max")
_L = lv(-68, -8, 3); A("hr", "wvsat", SA, "Simulated Satellite (Water Vapor)", "°C", _L, ramp([(-68, "#2aa85a"), (-55, "#c9f0d4"), (-45, "#ffffff"), (-35, "#8db8e0"), (-27, "#2a4a9e"), (-20, "#14181e"), (-15, "#a8641e"), (-8, "#f2b04a")], _L))
REF = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55]
A("hr", "refpt", "Surface · Precipitation", "Simulated Radar with Rain, Snow and Ice", "dBZ", REF, exact(M.PT_C["rain"]), extend="max", ptype=True)
A("hr", "ehi1", CO, "Energy Helicity Index, 0–1 km", "", EHI, exact(GREY), extend="max")
_L = [10, 25, 50, 75, 100, 150, 200, 250, 300]; A("hr", "cape3", CO, "0–3 km CAPE (Low-Level Fuel)", "J/kg", _L, ramp([(10, "#eef6e8"), (50, "#f2e04a"), (100, "#f29a3a"), (200, "#d93a2a"), (300, "#5a1b8a")], _L), extend="max")
_L = lv(5, 60, 5); A("hr", "etop", HR, "Storm Tops (Echo Tops)", "thousand ft", _L, ramp([(5, "#e3f1fa"), (20, "#4fa3e0"), (30, "#3fbf7a"), (40, "#f2e04a"), (50, "#e0402a"), (60, "#7a1b8a")], _L), extend="max")
_L = [.5, 1, 2, 5, 10, 15, 20, 25, 30, 40, 50, 60]; A("hr", "vil", HR, "Water in Storms (VIL)", "kg/m²", _L, ramp([(.5, "#dff3d6"), (5, "#3fae4a"), (15, "#f2e04a"), (30, "#e0402a"), (60, "#7a1b8a")], _L), extend="max")
_L = [.05, .1, .25, .5, 1, 2, 3, 4, 6, 8]; A("hr", "ltg", HR, "Lightning Density", "flashes/km²/5 min", _L, ramp([(.05, "#fff7c2"), (.5, "#ffd23a"), (1, "#f7a12b"), (3, "#e8501e"), (6, "#b0186e"), (8, "#6a1b9a")], _L), extend="max")
UHL, UHC = [10, 25, 50, 75, 100, 150, 200, 300], exact(["#eceff2", "#d3d9df", "#ffe14a", "#f9942b", "#d92420", "#8c0f1c", "#9a4fd6", "#5a1b8a"])
A("hr", "uh3", HR, "0–3 km Updraft Helicity (1 hr max)", "m²/s²", UHL, UHC, extend="max")
A("hr", "uhrun", HR, "Storm Rotation Tracks (So Far This Run)", "m²/s²", UHL, UHC, extend="max")
_p = next(p for p in M.PARAMS if p["id"] == "hail"); A("hr", "hailrun", HR, "Hail Swaths (So Far This Run)", "in", _p["levels"], _p["cmap"], extend="max")
_p = next(p for p in M.PARAMS if p["id"] == "gust"); A("hr", "gustrun", PR, "Strongest Gust (So Far This Run)", "mph", _p["levels"], _p["cmap"], extend="max")
A("hr", "refrun", HR, "Strongest Radar Echoes (So Far This Run)", "dBZ", M.REFC_LV, M.REFC_CMAP, extend="max")
_L = [5, 10, 15, 20, 25, 30, 40, 50, 60, 80]; A("hr", "updraft", HR, "Strongest Updraft (1 hr max)", "mph", _L, ramp([(5, "#eef2f6"), (15, "#8fd6b0"), (25, "#f2e04a"), (40, "#e0402a"), (80, "#5a1b8a")], _L), extend="max")
A("hr", "ref10", HR, "Radar at the -10 °C Level (Lightning Clue)", "dBZ", M.REFC_LV, M.REFC_CMAP, extend="max")

# ---- part "ens", our ensemble (scripts/blend/side_ens.py)
RA, CH, TY, FD, AV = "Ensemble · Range", "Ensemble · Probabilities", "Ensemble · Precipitation Type", "Ensemble · 5 Day Averages", "Ensemble · Average"
_Q, _PC = M.ListedColormap(M.QPF_C), [5, *lv(10, 100, 10)]
for _q, _n in ((10, "Low End (10th Percentile)"), (50, "Middle (50th Percentile)"), (90, "High End (90th Percentile)")):
    A("ens", f"q24p{_q}", RA, f"24 hr Precipitation, {_n}", "in", M.QPF_LV, _Q, extend="max")
A("ens", "q24pmm", RA, "24 hr Precipitation, Sharp Average (Probability-Matched)", "in", M.QPF_LV, _Q, extend="max")
for _q, _n in ((10, "Low End (10th Percentile)"), (50, "Middle (50th Percentile)"), (90, "High End (90th Percentile)")): A("ens", f"snop{_q}", RA, f"24 hr Snowfall, {_n}", "in", M.SNOW_LV, M.SNOW_CM, extend="max")
A("ens", "snopmm", RA, "24 hr Snowfall, Sharp Average (Probability-Matched)", "in", M.SNOW_LV, M.SNOW_CM, extend="max")
A("ens", "snomax", RA, "24 hr Snowfall, Snowiest Member", "in", M.SNOW_LV, M.SNOW_CM, extend="max")
for _k, _n in (("t2p10", "Cold End (10th Percentile)"), ("t2p90", "Warm End (90th Percentile)")): A("ens", _k, RA, f"2 m Temperature, {_n}", "°F", M.T_LV, ramp(M.TEMP_F, M.T_LV))
for _k, _n, _r in (("p_sn1", 'Chance of 1"+ Snow in 24 Hours', M.CH_SNOW), ("p_sn3", 'Chance of 3"+ Snow in 24 Hours', M.CH_SNOW), ("p_sn6", 'Chance of 6"+ Snow in 24 Hours', M.CH_SNOW), ("p_sn12", 'Chance of 12"+ Snow in 24 Hours', M.CH_SNOW),
                   ("p_q05", 'Chance of 0.5"+ Precipitation in 24 Hours', M.CH_RAIN), ("p_q1", 'Chance of 1"+ Precipitation in 24 Hours', M.CH_RAIN), ("p_q2", 'Chance of 2"+ Precipitation in 24 Hours', M.CH_RAIN),
                   ("p_frz", "Chance of Freezing (32°F or Colder)", M.CH_COLD), ("p_zero", "Chance of 0°F or Colder", M.CH_COLD), ("p_hot", "Chance of 90°F or Hotter", M.CH_SEV), ("p_w25", "Chance of 25 mph+ Wind (GFS Members)", M.CH_WIND), ("p_c500", "Chance of CAPE 500 or More (GFS Members)", M.CH_SEV)): A("ens", _k, CH, _n, "%", _PC, ramp(_r, _PC), extend="max")
for _k, _n, _r in (("p_tyr", "Chance of Rain", M.CH_RAIN), ("p_tys", "Chance of Snow", M.CH_SNOW), ("p_tyi", "Chance of Ice or Sleet", M.CH_ICE)): A("ens", _k, TY, _n, "%", _PC, ramp(_r, _PC), extend="max")
A("ens", "q7an", "Surface · Precipitation", "7 Day Precipitation vs Normal", "in", [-5, -4, -3, -2, -1, -.5, -.25, .25, .5, 1, 2, 3, 4, 5, 7, 10], M._chg_cmap(["#f3e6cf", "#e3c998", "#cda35f", "#ae7a35", "#8a5a1f", "#643d11", "#432608"], ["#d8f0d4", "#a9dca4", "#70c070", "#3a9f4a", "#1c7d35", "#0c5a26", "#053a18"]))
A("ens", "z5d", FD, "500 mb Height vs Normal, 5 Day Average", "dam", M.a_z, M.a_z_cm); A("ens", "t85d", FD, "850 mb Temperature vs Normal, 5 Day Average", "°C", M.a_c, M.a_c_cm); A("ens", "msl5d", FD, "Sea Level Pressure vs Normal, 5 Day Average", "hPa", M.a_p, M.a_p_cm)
A("ens", "ej250", AV, "250 mb Wind, Average of the GFS Members", "kt", _J, ramp(M.JET, _J), extend="max"); A("ens", "epw", AV, "Precipitable Water, Average of the GFS Members", "in", M.PWAT_LV, exact(M.PWAT_C), extend="max"); A("ens", "ecl", AV, "Cloud Cover, Average of the GFS Members", "%", TEN, ramp(M.CLOUD, TEN), extend="neither")
