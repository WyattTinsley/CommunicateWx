"""Render style options for the temperature and precipitation-type maps from one real GFS run (CONUS),
so the looks can be compared side by side before one is chosen. Output: demo/*.png"""
import os, sys, datetime as dt, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.patheffects as pe
from matplotlib.colors import LinearSegmentedColormap, BoundaryNorm, ListedColormap
from matplotlib.patches import Rectangle, FancyBboxPatch
from scipy.ndimage import gaussian_filter, zoom
import cartopy.crs as ccrs, cartopy.feature as cf
import models as M

OUT = "demo"; os.makedirs(OUT, exist_ok=True)
RUN = dt.datetime.fromisoformat(os.environ.get("DEMO_RUN", "2026-12-16T00:00"))
FT, FP = int(os.environ.get("DEMO_FT", 78)), int(os.environ.get("DEMO_FP", 192))
M.build_regions(); R = M.REGIONS["conus"]
PC = ccrs.PlateCarree(); PROJ = ccrs.LambertConformal(central_longitude=-98, central_latitude=39, standard_parallels=(33, 45))
EXT = [-121, -71.5, 22.5, 50.5]
CITIES = [("Seattle", 47.61, -122.33), ("Portland", 45.52, -122.68), ("San Francisco", 37.77, -122.42), ("Los Angeles", 34.05, -118.24), ("San Diego", 32.72, -117.16),
          ("Las Vegas", 36.17, -115.14), ("Phoenix", 33.45, -112.07), ("Salt Lake City", 40.76, -111.89), ("Boise", 43.62, -116.2), ("Denver", 39.74, -104.99),
          ("Albuquerque", 35.08, -106.65), ("El Paso", 31.76, -106.49), ("Billings", 45.78, -108.5), ("Bismarck", 46.81, -100.78), ("Rapid City", 44.08, -103.23),
          ("Omaha", 41.26, -95.93), ("Kansas City", 39.1, -94.58), ("Oklahoma City", 35.47, -97.52), ("Dallas", 32.78, -96.8), ("Houston", 29.76, -95.37),
          ("San Antonio", 29.42, -98.49), ("Minneapolis", 44.98, -93.27), ("Des Moines", 41.59, -93.62), ("Chicago", 41.88, -87.63), ("St. Louis", 38.63, -90.2),
          ("Memphis", 35.15, -90.05), ("New Orleans", 29.95, -90.07), ("Detroit", 42.33, -83.05), ("Indianapolis", 39.77, -86.16), ("Nashville", 36.16, -86.78),
          ("Atlanta", 33.75, -84.39), ("Birmingham", 33.52, -86.8), ("Miami", 25.76, -80.19), ("Tampa", 27.95, -82.46), ("Jacksonville", 30.33, -81.66),
          ("Charlotte", 35.23, -80.84), ("Raleigh", 35.78, -78.64), ("Washington", 38.9, -77.04), ("Philadelphia", 39.95, -75.17), ("New York", 40.71, -74.01),
          ("Boston", 42.36, -71.06), ("Buffalo", 42.89, -78.88), ("Pittsburgh", 40.44, -80.0), ("Cleveland", 41.5, -81.69), ("Burlington", 44.48, -73.21),
          ("Portland ME", 43.66, -70.26), ("Fargo", 46.88, -96.79), ("Green Bay", 44.51, -88.01), ("Great Falls", 47.5, -111.3), ("Reno", 39.53, -119.81)]

def load(f, need):
    F = M.SOURCES["gfs"].load(RUN, f, need)
    A, lon, lat = {}, None, None
    for k, v in F.items():
        a, lo, la = M.window(v, "conus"); A[k] = a; lon, lat = lo, la
    return A, np.asarray(lon, "float64"), np.asarray(lat, "float64")

def grid(lon, lat):
    LO, LA = np.meshgrid(lon, lat); xyz = PROJ.transform_points(PC, LO, LA); return xyz[..., 0], xyz[..., 1]

def upsample(a, lon, lat, k=3, sig=0.0):
    b = zoom(a, k, order=3, mode="nearest")
    if sig: b = gaussian_filter(b, sig)
    return b, np.linspace(lon[0], lon[-1], b.shape[1]), np.linspace(lat[0], lat[-1], b.shape[0])

def frame(dark=False, land=None, ocean=None, lines="#3a3a3a", lw=(.6, .5, .35), size=(11, 7.6)):
    fig = plt.figure(figsize=size, dpi=100); fig.patch.set_facecolor("#0b1118" if dark else "#ffffff")
    ax = fig.add_axes([0.0, 0.1, 1.0, 0.82], projection=PROJ); ax.set_extent(EXT, PC)
    ax.spines["geo"].set_visible(False)
    if ocean: ax.add_feature(cf.OCEAN.with_scale("50m"), facecolor=ocean, zorder=0)
    if land: ax.add_feature(cf.LAND.with_scale("50m"), facecolor=land, zorder=0)
    return fig, ax

def borders(ax, col, lw=(.7, .6, .4), z=5):
    ax.coastlines("50m", linewidth=lw[0], color=col, zorder=z)
    ax.add_feature(cf.BORDERS.with_scale("50m"), linewidth=lw[1], edgecolor=col, zorder=z)
    ax.add_feature(cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "50m"), facecolor="none", edgecolor=col, linewidth=lw[2], zorder=z)
    ax.add_feature(cf.LAKES.with_scale("50m"), facecolor="none", edgecolor=col, linewidth=lw[2], zorder=z)

def header(fig, title, sub, dark=False, accent="#f2a900"):
    ink = "#f2f5f8" if dark else "#0d1b2a"; mute = "#8fa3b5" if dark else "#5b6b7a"
    fig.text(.02, .965, title, fontsize=17, fontweight="bold", color=ink, va="center")
    fig.text(.02, .932, sub, fontsize=10, color=mute, va="center")
    fig.text(.98, .965, f"GFS  •  run {RUN:%HZ %a %b %d}", fontsize=10, color=mute, va="center", ha="right")

def value_at(a, lon, lat, la, lo):
    lo = lo % 360; i = int(np.abs(lat - la).argmin()); j = int(np.abs(lon - lo).argmin()); return float(a[i, j])

def city_labels(ax, a, lon, lat, style):
    for name, la, lo in CITIES:
        v = value_at(a, lon, lat, la, lo); x, y = PROJ.transform_point(lo, la, PC); t = f"{v:.0f}°"
        if style == "chip":
            ax.text(x, y, t, fontsize=8.5, fontweight="bold", ha="center", va="center", color="#111", zorder=8,
                    bbox=dict(boxstyle="round,pad=.25,rounding_size=.6", fc=(1, 1, 1, .88), ec="none"))
        elif style == "darkchip":
            ax.text(x, y, t, fontsize=8.5, fontweight="bold", ha="center", va="center", color="#fff", zorder=8,
                    bbox=dict(boxstyle="round,pad=.25,rounding_size=.6", fc=(0.04, 0.07, .1, .72), ec=(1, 1, 1, .25), lw=.5))
        elif style == "named":
            ax.plot(x, y, "o", ms=2.6, color="#111", zorder=8)
            ax.text(x, y + 26000, t, fontsize=10, fontweight="bold", ha="center", va="bottom", color="#111", zorder=8, path_effects=[pe.withStroke(linewidth=2.6, foreground=(1, 1, 1, .85))])
            if name in ("Seattle", "Los Angeles", "Denver", "Dallas", "Chicago", "Atlanta", "New York", "Miami", "Minneapolis", "Phoenix", "Boston", "Houston", "Salt Lake City", "Washington", "Kansas City", "Detroit", "Nashville", "Billings", "Boise", "Albuquerque", "Bismarck", "St. Louis", "Charlotte", "Buffalo"):
                ax.text(x, y - 22000, name, fontsize=6.8, ha="center", va="top", color="#333", zorder=8, path_effects=[pe.withStroke(linewidth=2, foreground=(1, 1, 1, .8))])
        else:
            ax.text(x, y, t.rstrip("°"), fontsize=9, fontweight="bold", ha="center", va="center", color="#111", zorder=8, path_effects=[pe.withStroke(linewidth=2.2, foreground=(1, 1, 1, .7))])

def cbar(fig, mappable, ticks, label, dark=False, rect=(.2, .055, .6, .018)):
    cx = fig.add_axes(rect); cb = fig.colorbar(mappable, cax=cx, orientation="horizontal", ticks=ticks)
    col = "#cfd8e0" if dark else "#222"; cb.ax.tick_params(labelsize=8.5, length=0, colors=col); cb.outline.set_visible(False)
    cb.ax.set_title(label, fontsize=8.5, color=col, pad=3); return cb

# ------------------------------------------------------------------ temperature
TEMP = [(-30, "#f2e6ff"), (-20, "#c9a6ef"), (-10, "#9b6fd9"), (0, "#6f4fc4"), (10, "#4064d0"), (20, "#3f9ae0"), (28, "#7ad0f0"), (32, "#d8f2fb"),
        (33, "#cfeec4"), (40, "#8fd27d"), (50, "#3fae4f"), (55, "#9fd14a"), (60, "#f2e14a"), (70, "#f6b23a"), (80, "#ee7a2c"), (90, "#d8392b"), (100, "#a8102e"), (110, "#6c0a3a")]
def tcmap(stops):
    lo, hi = stops[0][0], stops[-1][0]; return LinearSegmentedColormap.from_list("t", [((v - lo) / (hi - lo), c) for v, c in stops]), lo, hi

def temp_maps():
    A, lon, lat = load(FT, ["t2m"]); t = (A["t2m"] - 273.15) * 9 / 5 + 32
    valid = RUN + dt.timedelta(hours=FT); sub = f"Surface temperature  •  {valid:%-I %p ET %a %b %d}".replace("ET", "UTC") + f"  •  hour {FT}"
    # T1 smooth gradient with isotherms and city chips
    ts, slon, slat = upsample(t, lon, lat, 3, 1.0); X, Y = grid(slon, slat); cm, lo, hi = tcmap(TEMP)
    fig, ax = frame(ocean="#eef2f5")
    cs = ax.contourf(X, Y, ts, levels=np.arange(lo, hi + 1, 1), cmap=cm, extend="both", zorder=1, antialiased=True)
    c = ax.contour(X, Y, ts, levels=np.arange(-30, 111, 10), colors="white", linewidths=.7, alpha=.8, zorder=3)
    ax.clabel(c, fmt="%d°", fontsize=7, inline=True)
    ax.contour(X, Y, ts, levels=[32], colors="#1d5fd1", linewidths=1.6, zorder=4)
    borders(ax, "#2b2b2b", (.6, .5, .35)); city_labels(ax, ts, slon, slat, "chip")
    header(fig, "Temperature", sub + "  •  blue line = 32°F"); cbar(fig, cs, range(-30, 111, 10), "°F")
    fig.savefig(f"{OUT}/T1-smooth.png", dpi=100); plt.close(fig)
    # T2 night: dark basemap, vivid palette, glowing freezing line, dark chips
    cm2 = LinearSegmentedColormap.from_list("t2", ["#3b0f70", "#5a2fc2", "#2f5be0", "#1fa3e8", "#33d0c8", "#9be86a", "#f6e94a", "#fba237", "#f05a2a", "#c3112d", "#7a0b3e"])
    fig, ax = frame(dark=True, ocean="#0b1118")
    cs = ax.contourf(X, Y, ts, levels=np.arange(-20, 101, 1), cmap=cm2, extend="both", zorder=1)
    ax.contour(X, Y, ts, levels=[32], colors="#ffffff", linewidths=3.2, alpha=.25, zorder=3); ax.contour(X, Y, ts, levels=[32], colors="#ffffff", linewidths=1.1, zorder=4)
    borders(ax, (1, 1, 1, .55), (.6, .5, .35)); city_labels(ax, ts, slon, slat, "darkchip")
    header(fig, "Temperature", sub + "  •  white line = freezing", dark=True); cbar(fig, cs, range(-20, 101, 10), "°F", dark=True)
    fig.savefig(f"{OUT}/T2-night.png", dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    # T3 soft 5-degree bands, thin band edges, values on a staggered grid (the current layout, cleaned up)
    lv = np.arange(-30, 116, 5); cols = [tcmap(TEMP)[0]((v + 2.5 - lo) / (hi - lo)) for v in lv[:-1]]
    pal = [tuple(.82 * np.array(c[:3]) + .18) for c in cols]
    fig, ax = frame(ocean="#ffffff")
    cs = ax.contourf(X, Y, ts, levels=lv, colors=pal, extend="both", zorder=1)
    ax.contour(X, Y, ts, levels=lv, colors="#ffffff", linewidths=.45, zorder=2)
    ax.contour(X, Y, ts, levels=[32], colors="#2a5fc4", linewidths=1.3, linestyles="--", zorder=4)
    borders(ax, "#555", (.6, .55, .4)); city_labels(ax, ts, slon, slat, "plain")
    header(fig, "Temperature", sub + "  •  5°F bands"); cbar(fig, cs, range(-30, 116, 10), "°F")
    fig.savefig(f"{OUT}/T3-bands.png", dpi=100); plt.close(fig)
    # T4 land only, gray sea, big city numbers with names (broadcast look)
    fig, ax = frame(ocean="#dfe6ec")
    import shapely, cartopy.io.shapereader as shp
    land = M._land()
    LOs = np.where(slon > 180, slon - 360, slon); LL, AA = np.meshgrid(LOs, slat)
    msk = shapely.contains_xy(land, LL, AA) if land is not None else np.ones_like(ts, bool)
    cs = ax.contourf(X, Y, np.where(msk, ts, np.nan), levels=np.arange(lo, hi + 1, 1), cmap=cm, extend="both", zorder=1)
    borders(ax, "#ffffff", (.9, .9, .7)); ax.coastlines("50m", linewidth=.6, color="#7d8b97", zorder=6)
    city_labels(ax, ts, slon, slat, "named")
    header(fig, "Temperature", sub); cbar(fig, cs, range(-30, 111, 10), "°F")
    fig.savefig(f"{OUT}/T4-broadcast.png", dpi=100); plt.close(fig)

# ------------------------------------------------------------------ precipitation type
RAMPS = {"rain": ["#c6f0bd", "#7fd36f", "#33a744", "#137a2a", "#f1e34b", "#f39a2c", "#e0412a", "#8f0f15"],
         "snow": ["#d6ecff", "#9ccaf7", "#5c9cee", "#2f6ad6", "#1f42a8", "#1b237a", "#5a2a9e"],
         "sleet": ["#ecdcff", "#c8a6f4", "#9c6be0", "#6d33c0", "#4a1690"], "frzr": ["#ffd6e6", "#ff9cc2", "#f2508c", "#c8175c", "#7f0034"]}
LV = [.005, .01, .02, .04, .07, .1, .15, .25, .4]

def pt_fields(f, k=4, sig_rate=2.2, sig_type=3.0):
    need = ["apcp", "crain", "csnow", "cicep", "cfrzr", "msl", "z500", "z1000", "t2m"]
    A, lon, lat = load(f, need)
    pr = np.clip(np.nan_to_num(A["apcp"]), 0, None) / 6 / 25.4
    fr = np.stack([np.nan_to_num(A[x]).astype("float32") for x in ("crain", "csnow", "cicep", "cfrzr")])
    pr = gaussian_filter(pr, 1.2); fr = np.stack([gaussian_filter(x, sig_type) for x in fr])
    up = lambda a, o=3: zoom(a, k, order=o, mode="nearest")
    prk = gaussian_filter(np.clip(up(pr), 0, None), sig_rate); frk = np.stack([np.clip(up(x, 1), 0, 1) for x in fr])
    slon = np.linspace(lon[0], lon[-1], prk.shape[1]); slat = np.linspace(lat[0], lat[-1], prk.shape[0])
    msl = up(gaussian_filter(A["msl"] / 100, 1.5)); th = up(gaussian_filter((A["z500"] - A["z1000"]) / 10, 1.5)); t2 = up(gaussian_filter((A["t2m"] - 273.15) * 9 / 5 + 32, 1.0))
    snowfrac = (frk[1] + .5 * frk[2]) / np.maximum(frk.sum(0), 1e-3)
    dom = np.argmax(frk * np.array([1, 1.02, 1.04, 1.06])[:, None, None], 0); dom = np.where(frk.max(0) < .05, 0, dom)
    return prk, dom, frk, snowfrac, msl, th, t2, slon, slat

def draw_pt(ax, X, Y, pr, dom, ramps, alpha_light=1.0, z=2):
    pcs = {}
    for i, nm in enumerate(("rain", "snow", "sleet", "frzr")):
        z_ = np.where((dom == i) & (pr >= LV[0]), pr, np.nan)
        cols = ramps[nm]; cmap = LinearSegmentedColormap.from_list(nm, cols, N=len(LV) - 1)
        rgba = [list(cmap(j / (len(LV) - 2))) for j in range(len(LV) - 1)]
        if alpha_light < 1:
            for j in range(len(rgba)): rgba[j][3] = alpha_light + (1 - alpha_light) * min(1, j / 3)
        lc = ListedColormap(rgba); lc.set_over(rgba[-1])
        pcs[nm] = ax.contourf(X, Y, np.ma.masked_invalid(z_), levels=LV, cmap=lc, norm=BoundaryNorm(LV, lc.N), extend="max", zorder=z, antialiased=True)
    return pcs

def pt_legend(fig, pcs, dark=False, y=.05):
    col = "#cfd8e0" if dark else "#222"
    for i, (nm, lab) in enumerate((("rain", "Rain"), ("snow", "Snow"), ("sleet", "Sleet"), ("frzr", "Freezing rain"))):
        cx = fig.add_axes([.06 + i * .23, y, .19, .014]); cb = fig.colorbar(pcs[nm], cax=cx, orientation="horizontal", ticks=[.01, .04, .1, .25])
        cb.ax.set_xticklabels([".01", ".04", ".1", ".25"]); cb.ax.tick_params(labelsize=7.5, length=0, colors=col); cb.outline.set_visible(False)
        cb.ax.set_title(lab, fontsize=8.5, color=col, loc="left", pad=2, fontweight="bold")
    fig.text(.98, .012, "Rate in inches per hour (6-hour average)", fontsize=7.5, color="#8fa3b5" if dark else "#666", ha="right")

def hl_labels(ax, msl, slon, slat, dark=False, size=18):
    from scipy.ndimage import maximum_filter, minimum_filter
    n = 61; LOs = np.where(slon > 180, slon - 360, slon)
    for kind, fn, cmp, col in (("H", maximum_filter, 1, "#1f5fd8"), ("L", minimum_filter, -1, "#d8281e")):
        ii, jj = np.where((msl == fn(msl, size=n, mode="nearest")) & (cmp * (msl - gaussian_filter(msl, 30)) > 2))
        for i, j in zip(ii, jj):
            if EXT[0] + 1 < LOs[j] < EXT[1] - 1 and EXT[2] + 1 < slat[i] < EXT[3] - 1:
                x, y = PROJ.transform_point(LOs[j], slat[i], PC)
                ax.text(x, y, kind, fontsize=size, fontweight="bold", color=col, ha="center", va="center", zorder=9, path_effects=[pe.withStroke(linewidth=3, foreground="#0b1118" if dark else "white")])
                ax.text(x, y - 90000, f"{msl[i, j]:.0f}", fontsize=8, fontweight="bold", color=col, ha="center", va="center", zorder=9, path_effects=[pe.withStroke(linewidth=2, foreground="#0b1118" if dark else "white")])

def ptype_maps():
    pr, dom, frk, sfrac, msl, th, t2, slon, slat = pt_fields(FP)
    X, Y = grid(slon, slat); valid = RUN + dt.timedelta(hours=FP); sub = f"Precipitation type and rate  •  {valid:%HZ %a %b %d}  •  hour {FP}"
    # P1 soft: lighter edges fade in, thin gray isobars, only the 540 line
    fig, ax = frame(ocean="#f4f7fa", land="#fbfbf9")
    pcs = draw_pt(ax, X, Y, pr, dom, RAMPS, alpha_light=.55)
    c = ax.contour(X, Y, msl, levels=np.arange(940, 1080, 4), colors="#4a4a4a", linewidths=.55, alpha=.7, zorder=4); ax.clabel(c, fmt="%d", fontsize=6.5)
    c5 = ax.contour(X, Y, th, levels=[540], colors="#1f5fd8", linewidths=1.6, linestyles="--", zorder=5); ax.clabel(c5, fmt="540", fontsize=7)
    borders(ax, "#6a6a6a", (.55, .5, .35)); hl_labels(ax, msl, slon, slat)
    header(fig, "Precipitation type", sub + "  •  dashed blue: 540 dam rain/snow guide"); pt_legend(fig, pcs)
    fig.savefig(f"{OUT}/P1-soft.png", dpi=100); plt.close(fig)
    # P2 night: dark basemap, bright precip, white isobars
    bright = {"rain": ["#2a6b3a", "#2f9a4a", "#46c65c", "#8ee86a", "#f4e84a", "#ffa63a", "#ff5a3a", "#ff2a6a"], "snow": ["#2a4a7a", "#3a72c2", "#5aa2f2", "#8fc8ff", "#cfe6ff", "#ffffff", "#e8d0ff"],
              "sleet": ["#4a2a7a", "#7a46c2", "#a874f0", "#d0a8ff", "#efe0ff"], "frzr": ["#7a1a46", "#b8246a", "#ef4a92", "#ff86b8", "#ffc8de"]}
    fig, ax = frame(dark=True, ocean="#0b1118", land="#141c25")
    pcs = draw_pt(ax, X, Y, pr, dom, bright, alpha_light=.6)
    c = ax.contour(X, Y, msl, levels=np.arange(940, 1080, 4), colors="#e8eef4", linewidths=.5, alpha=.55, zorder=4); ax.clabel(c, fmt="%d", fontsize=6.5, colors="#cfd8e0")
    borders(ax, (1, 1, 1, .35), (.55, .5, .35)); hl_labels(ax, msl, slon, slat, dark=True)
    header(fig, "Precipitation type", sub, dark=True); pt_legend(fig, pcs, dark=True)
    fig.savefig(f"{OUT}/P2-night.png", dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)
    # P3 rain/snow line: no isobars; a bold rain-snow line and the 32F surface line
    fig, ax = frame(ocean="#eef3f7", land="#f7f6f2")
    pcs = draw_pt(ax, X, Y, pr, dom, RAMPS, alpha_light=.7)
    wet = gaussian_filter((pr >= .005).astype(float), 3)
    rs = np.where(wet > .3, sfrac, np.nan)
    ax.contour(X, Y, gaussian_filter(np.nan_to_num(rs, nan=0.0), 2), levels=[.5], colors="#5a2a9e", linewidths=2.4, zorder=5)
    ax.contour(X, Y, t2, levels=[32], colors="#1d5fd1", linewidths=1.1, linestyles=(0, (5, 3)), zorder=5)
    borders(ax, "#6a6a6a", (.55, .5, .35)); hl_labels(ax, msl, slon, slat, size=15)
    header(fig, "Rain or snow?", sub + "  •  purple line: rain/snow line  •  dashed blue: 32°F at the ground"); pt_legend(fig, pcs)
    fig.savefig(f"{OUT}/P3-rainsnow.png", dpi=100); plt.close(fig)
    # P4 broadcast: pastel fills with a white outline, big H/L, no lines at all
    pastel = {"rain": ["#d9f5cf", "#a6e394", "#5ec46b", "#2e9a4c", "#f7e26b", "#f6a64a", "#ea5a3e", "#b31d2a"], "snow": ["#e6f2ff", "#bcdcff", "#86b8f5", "#4f8ae6", "#2f5fc9", "#283f99", "#6a3fb0"],
              "sleet": ["#f0e6ff", "#d6bdf7", "#b08ae8", "#8656cf", "#5c2aa6"], "frzr": ["#ffe3ee", "#ffb6d2", "#f97aaa", "#e0407c", "#9e0f4a"]}
    fig, ax = frame(ocean="#cfe0ee", land="#eef0ea")
    pcs = draw_pt(ax, X, Y, pr, dom, pastel, alpha_light=.9)
    ax.contour(X, Y, gaussian_filter((pr >= .005).astype(float), 2), levels=[.5], colors="white", linewidths=1.4, zorder=4)
    borders(ax, "#ffffff", (.9, .8, .6)); ax.coastlines("50m", linewidth=.6, color="#8a9aa8", zorder=6); hl_labels(ax, msl, slon, slat, size=22)
    header(fig, "Precipitation type", sub); pt_legend(fig, pcs)
    fig.savefig(f"{OUT}/P4-broadcast.png", dpi=100); plt.close(fig)

if __name__ == "__main__":
    for fn in (temp_maps, ptype_maps):
        try: fn()
        except Exception: import traceback; traceback.print_exc()
    print(sorted(os.listdir(OUT)))
