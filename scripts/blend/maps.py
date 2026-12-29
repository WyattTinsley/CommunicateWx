"""Draws our AI model with the site's own map code (scripts/models.py), so its maps look like every other model's.

Two models come out: cwxai (the run) and cwxaiens (the ensemble). Their numbers come from run.py instead of a download.
Two ensemble maps are drawn here: where each member puts the storms, and every member's last 24 hours side by side."""
import os, sys, json, numpy as np, xarray as xr
from datetime import timedelta
from multiprocessing import Pool
from pathlib import Path
os.environ.setdefault("MODEL_SKIP_REGIONS", "na,nh,s_ak,s_hi")              # past the edge of our map
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import models, pack                                             # noqa: E402  (the site's map code)
from feeds import LAT, LON, FAM
from model import kind, sm, ORO
import more, ptype, terrain
models._acc.load = lambda mid, tag, h, _f=models._acc.load: {"t": R[h]["t2"], "lat": LAT, "lon": LON + 360} if mid == "cwxai" else _f(mid, tag, h)      # for the 5, 7 and 10 day averages
models.AVG_MODELS.add("cwxai")
BIG = ("tadv850", "fgen700", "pwat_anom", "heatidx", "lapse75")
for _p in BIG: models.PBYID[_p]["only"] = ["conus"]
J = None; R = {}                                                # set by run.py; R = {hour: fields of the main run}
TOT = {}; CREDIT = "Made from NOAA GFS / GEFS and ECMWF IFS / AIFS and DWD AICON open data (CC BY 4.0), modified"

def da(a): return xr.DataArray(np.asarray(a, "float32"), coords={"latitude": LAT, "longitude": LON + 360}, dims=("latitude", "longitude"))
def shared(t2, msl, z5, t85, pr): return {"t2m": t2, "msl": msl, "z500": z5, "t850": t85, "apcp": pr, "z1000": (msl - 1e5) / 12}      # z1000: close enough; the map only needs it to be there

class Run:
    id, name, res, ai, ens, meteo, hours = "cwxai", "CommunicateWeather AI", "0.25°", True, False, False, []
    fields = {k: 1 for k in ("t2m", "msl", "z500", "z1000", "t850", "apcp", "crain", "csnow", "cicep", "cfrzr", "qpf_tot", "snow_tot", "qpf24", "snow24", "snow6", "snow_kuch", "snow_ai", "snow24_ai", "frzr_tot", "qpf7d", "snow7d", "d2m", "u10", "v10", "gust", "pwat", "cape", "tcc", "t500", "t700", "z700", "z850", "ushr6", "vshr6", "hlcy3", *(c + l for c in "uv" for l in ("250", "500", "700", "850")))}
    extras = True
    @classmethod
    def load(cls, run, f, need):
        r = R[f]; F = shared(r["t2"], r["msl"], r["z5"], r["t85"], r["pr"]); P = ptype.shares(f, r["t2"], r["t85"]); top = P.argmax(0); s = P[1]; wet = r["pr"] > .05
        F.update(crain=(top == 0) & wet, csnow=(top == 1) & wet, cfrzr=(top == 2) & wet, cicep=(top == 3) & wet, qpf_tot=TOT[f][0], snow_tot=TOT[f][1], snow6=r["pr"] * s)
        if f - 24 in TOT or f == 24: a = TOT.get(f - 24, (0, 0)); F.update(qpf24=TOT[f][0] - a[0], snow24=TOT[f][1] - a[1])
        if f - 168 in TOT or f == 168: a = TOT.get(f - 168, (0, 0)); F.update(qpf7d=TOT[f][0] - a[0], snow7d=TOT[f][1] - a[1])
        M = more.final(f); M["z1000"] = M.get("z1000", F["z1000"]); F.update({k: v for k, v in M.items() if k in need}); F.update(frzr_tot=TOT[f][3])
        if TOT[f][2] is not None: F["snow_kuch"] = TOT[f][2]
        F["snow_ai"] = TOT[f][4]
        if f - 24 in TOT or f == 24: F["snow24_ai"] = TOT[f][4] - (TOT[f - 24][4] if f > 24 else 0)
        return {k: da(v) for k, v in F.items()}

class Ens:
    id, name, res, ai, ens, meteo, spread, hours = "cwxaiens", "CommunicateWeather AI Ensemble", "0.25°", True, True, False, True, []
    fields = {k: 1 for k in ("t2m", "msl", "z500", "z1000", "t850", "apcp", "crain", "csnow", "cicep", "cfrzr", "qpf_tot", "snow_tot", "ps1", "ps3", "ps6", "pq05", "pq1")}
    @classmethod
    def load(cls, run, f, need):
        o, ok = J.ens(f); o = {k: v[ok] for k, v in o.items()}; m = {k: v.mean(0) for k, v in o.items()}; F = shared(m["t2"], m["msl"], m["z5"], m["t85"], m["pr"])
        s, ice = kind(o["t2"], o["t85"]); w = o["pr"] > .05; F.update(csnow=(s & w).mean(0), cfrzr=(ice & w).mean(0), cicep=0 * m["pr"], crain=(~s & ~ice & w).mean(0))
        z = np.load(f"{J.dir}/d/tot{f}.npz"); q, sn = z["q"][ok].astype("f4"), z["s"][ok].astype("f4"); F.update(qpf_tot=q.mean(0), snow_tot=sn.mean(0))
        F.update({k: sm((v >= t).mean(0).astype("f4"), 3) for k, v, t in (("ps1", sn, 2.54), ("ps3", sn, 7.62), ("ps6", sn, 15.24), ("pq05", q, 12.7), ("pq1", q, 25.4))})
        F.update({a + "_s": o[b].std(0) for a, b in (("t2m", "t2"), ("msl", "msl"), ("z500", "z5"), ("t850", "t85"))}); return {k: da(v) for k, v in F.items()}
SKIP = {"ptype_d"}                                              # it needs real 1000 mb heights
OWN = [dict(id="lows", group="Ensemble · Members", label="Where Each Member Puts the Storms", units="", popular=True),
       dict(id="mem24", group="Ensemble · Members", label="Every Member, Past 24 Hours", units="", popular=True)]

def totals():
    q = s = ku = z = ai = 0
    for h in sorted(R):
        r = R[h]; P = [ptype.shares(x, R[x]["t2"], R[x]["t85"]) for x in (h - 6, h) if x in R]; a, ice = sum(p[1] for p in P) / len(P), sum(p[2] * (p.argmax(0) == 2) for p in P) / len(P); q = q + r["pr"]; s = s + r["pr"] * a; z = z + r["pr"] * ice; k = ratio(h, r)
        ku = None if ku is None or k is None else ku + r["pr"] * a * k / 10; n = inches(h, r)
        ai = ai + r["pr"] * (a if n is None else n / 10); TOT[h] = (q.copy(), s.copy(), ku, z.copy(), ai)
_K = {}; _I = {}
def inches(h, r):
    """Inches of snow for each inch of water, learned from measurements (ptype.py). None, and so 10:1 for that hour, if it can't be worked out."""
    if h not in _I:
        try: _I[h] = ptype.inches(h, r, more.final(h))
        except Exception as e: print("snow ratio", h, type(e).__name__, str(e)[:100], flush=True); _I[h] = None
    return _I[h]
def ratio(h, r):
    """Kuchera snow ratio, like the site's other models (scripts/accum.py): from the warmest air between the ground and 700 mb. None if the temperatures up there couldn't be read."""
    if h not in _K:
        m = more.final(h)
        if "t925" not in m or "t700" not in m: return None
        t = terrain.warmest({"t925": m["t925"], "t850": r["t85"], "t700": m["t700"]}, ORO); _K[h] = models._acc.kuchera(np.where(ORO > terrain.LEVEL["t925"], np.maximum(t, r["t2"]), t)).astype("f4")
    return _K[h]
def member_totals():
    """Every member's precipitation and snow since the start, saved per hour (too big to keep in memory)."""
    q = s = 0
    for h in sorted(R): o, _ = J.ens(h); q = q + o["pr"]; s = s + o["pr"] * kind(o["t2"], o["t85"])[0]; np.savez(f"{J.dir}/d/tot{h}.npz", q=q.astype("f2"), s=s.astype("f2"))

# ---- the two maps drawn here
FN = ["GFS members", "Euro members", "Euro AI members"]; FC = ["#eb6834", "#2a78d6", "#1baf7a"]; MK = "osD"
def strip(fig, h, n):
    size = fig.get_size_inches()[0]; run = J.run; l = f"{Ens.name} {Ens.res} Init {run:%HZ %d %b %Y} • " ; r = f"Hour: {h} • Valid: {run + timedelta(hours=h):%HZ %a %d %b %Y}"
    fig.patches.append(models.Rectangle((0, .935), 1, .065, transform=fig.transFigure, facecolor="#0a1b30", edgecolor="none", zorder=0)); l += n; fs = min(12.5, size * 72 * .97 / (.64 * (len(l) + len(r) + 3)))
    fig.text(.012, .967, l, color="#ffffff", fontsize=fs, fontweight="bold", va="center"); fig.text(.988, .967, r, color="#f2a900", fontsize=fs, fontweight="bold", va="center", ha="right")
def lows(h):
    from scipy.ndimage import minimum_filter
    import cartopy.crs as cc, cartopy.feature as cf
    import matplotlib.pyplot as plt
    o, ok = J.ens(h); G = models.REGIONS["conus"]; pc = cc.PlateCarree(); pj = models._proj(G); fig = plt.figure(figsize=G["size"], dpi=100); fig.patch.set_facecolor("#ffffff"); ax = fig.add_axes([.012, .115, .976, .815], projection=pj); models._set_extent(ax, G, pj, pc)
    ax.set_facecolor("#dfe6ec"); ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#fbfaf7", zorder=0)
    q = ax.contour(LON, LAT, sm(o["msl"][ok].mean(0) / 100, 5), np.arange(940, 1080, 4), colors="#1a1a1a", linewidths=.7, transform=pc); ax.clabel(q, fmt="%d", fontsize=7)
    for f, w in ((cf.COASTLINE.with_scale("50m"), .55), (cf.BORDERS.with_scale("50m"), .66), (cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "50m"), .45)): ax.add_feature(f, facecolor="none", edgecolor="#46525e", linewidth=w)
    fams = [f for f in (0, 1, 2) if ((FAM == f) & ok).any()]
    for f in fams:
        C = []
        for i in np.flatnonzero((FAM == f) & ok):
            g = sm(o["msl"][i], 5); a, b = np.nonzero((g == minimum_filter(g, 45)) & (o["msl"][i] < 101000)); C += [(LON[y], LAT[x]) for x, y in zip(a, b) if 24 < LAT[x] < 50 and -126 < LON[y] < -66]
        if C: ax.scatter(*zip(*C), s=42, c=FC[f], marker=MK[f], edgecolors="white", linewidths=.9, zorder=6, transform=pc)
    fig.legend([plt.Line2D([], [], marker=MK[i], color="w", mfc=FC[i], mec="w", ms=9) for i in fams], [FN[i] for i in fams], loc="lower left", ncol=3, bbox_to_anchor=(.01, .05), frameon=False, fontsize=9)
    fig.text(.015, .022, "Each mark is one member's low, 1010 mb or deeper. Marks close together mean the members agree. Lines: average pressure.", fontsize=8, color="#111"); fig.text(.988, .022, "CommunicateWeather", fontsize=7.5, color="#888", ha="right"); strip(fig, h, OWN[0]["label"]); return fig
_seg = []
def outlines():
    import cartopy.feature as cf
    if not _seg:
        for g in list(cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "110m").geometries()) + list(cf.COASTLINE.with_scale("110m").geometries()):
            for l in getattr(g, "geoms", [g]): _seg.append(np.asarray((l.exterior if l.geom_type == "Polygon" else l).coords)[:, :2])
    return _seg
def mem24(h):
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from matplotlib.colors import ListedColormap, BoundaryNorm
    o, ok = J.ens(h); a = np.load(f"{J.dir}/d/tot{h}.npz"); b = np.load(f"{J.dir}/d/tot{h-24}.npz") if h > 24 else {"q": 0, "s": 0}; p = a["q"].astype("f4") - b["q"]; s = a["s"].astype("f4") - b["s"]
    n = int(ok.sum()); cols = 13 if n > 90 else 10 if n > 40 else 6; rows = -(-n // cols); W, H = .994 / cols, .905 / rows; fig = plt.figure(figsize=(16.9, 13.4), dpi=100, facecolor="white"); nm = BoundaryNorm([.1, .25, .5, 1, 1.5, 2, 3], 6)
    cg = ListedColormap(["#8fdc86", "#4fbf55", "#0f6b28", "#f2d43a", "#e8792a", "#c0141c"]); cb = ListedColormap(["#9cc9f5", "#5fa2ea", "#1c4bb0", "#3a2a94", "#6a1fa0", "#3d0d63"]); E = [LON[0] - .125, LON[-1] + .125, LAT[-1] - .125, LAT[0] + .125]
    for j, q in enumerate(np.flatnonzero(ok)):
        ax = fig.add_axes([.004 + (j % cols) * W, .024 + (rows - 1 - j // cols) * H, W - .002, H - .016]); w = p[q] / 25.4; sn = s[q] > p[q] / 2
        for c, m in ((cg, ~sn), (cb, sn)): ax.imshow(np.ma.masked_where(~m | (w < .1), w), cmap=c, norm=nm, extent=E, aspect="auto", interpolation="nearest")
        ax.add_collection(LineCollection(outlines(), colors="#8a94a0", linewidths=.35)); ax.contour(LON, LAT, sm(o["msl"][q] / 100, 5), np.arange(940, 1070, 8), colors="#333", linewidths=.35); ax.set_xlim(-125, -66.5); ax.set_ylim(24, 50); ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values(): sp.set(color=FC[FAM[q]], linewidth=1.4)
        ax.set_title(f"{['GFS', 'Euro', 'Euro AI'][FAM[q]]} {q - [100, 0, 50][FAM[q]] + 1}", fontsize=7, pad=1.5, color="#0a1b30")
    fig.text(.004, .007, "Past 24 hours of rain (green to red) and snow (blue to purple), 0.1, 0.25, 0.5, 1, 1.5 and 2 inches of water or more, with pressure. Border: orange GFS, blue Euro, green Euro AI.", fontsize=10, color="#333"); strip(fig, h, f"{OWN[1]['label']} ({n} members)"); return fig
def own(a):
    pid, h, root = a; import matplotlib.pyplot as plt
    d = Path(root) / Ens.id / "conus" / pid; d.mkdir(parents=True, exist_ok=True); fig = {"lows": lows, "mem24": mem24}[pid](h); models.to_webp(fig, d / f"{h:03d}.webp"); plt.close(fig)

SKIP0 = set(models._SKIP_REGIONS)
INDEX = {}                                                      # what this machine has packed so far (a live run comes in parts)
def draw(S, hours, procs=4, states=True):
    """Draws some hours of one model. Hours already drawn are kept. states=False leaves out the single states, which are more than half of the work; the ensemble never has them."""
    models.build_regions(); models._SKIP_REGIONS = SKIP0 | ({k for k, g in models.REGIONS.items() if g["group"] == "States"} if S is Ens or not states else set())
    models.SOURCES[S.id] = S; work = Path(J.dir) / "maps"
    if S in (Run, Ens): S.params_only = [p["id"] for p in models.PARAMS if S is Run or p["id"] not in SKIP]
    for n in models.render_hours(S.id, work / "frames", J.run, list(hours), work / "cache", procs=procs)[:12]: print("  ", S.id, n, flush=True)
def add_states(S):
    """The next draw() goes over every hour again and adds what isn't there yet."""
    for f in (Path(J.dir) / "maps" / "cache" / S.id / "pts").glob("*.npz"): f.unlink()
    INDEX.pop(S.id, None)
def make(S, hours, procs=4, states=True):
    """Draws one model's hours and packs them the way the site reads them. Hours already drawn are kept. Returns its entry for the page."""
    S.hours = list(hours); draw(S, S.hours, procs, states); work = Path(J.dir) / "maps"; fr, cache = work / "frames", work / "cache"; tag = f"{J.run:%Y%m%d%H}"
    entry, _ = models.assemble(S.id, work / "site", J.run, cache, S.hours)
    if S is Ens: entry.get("grid", {}).pop("k_thk", None)                    # thickness lines on the Interactive map would need the real 1000 mb heights
    if S is Ens:
        L = [("lows", h) for h in S.hours if h % 12 == 0] + [("mem24", h) for h in S.hours if h % 24 == 0]
        with Pool(procs) as P: P.map(own, [(p, h, str(fr)) for p, h in L], chunksize=1)
        entry["params"] += [dict(o, regions={"conus": [h for p, h in L if p == o["id"]]}) for o in OWN]
    out = Path(J.dir) / "out"; INDEX[S.id], _, _ = pack.build_hour_packs(entry, fr, out, tag, INDEX.get(S.id)); index = INDEX[S.id]; pack.regions_from_index(entry, index)
    used = {r for p in entry["params"] for r in p["regions"]}; entry["regions"] = [r for r in entry["regions"] if r["id"] in used]
    lost = [h for h in S.hours if str(h) not in index["h"]]
    if lost: raise RuntimeError(f"{S.id}: hours not drawn: {lost}")
    d = out / "h" / S.id / tag; d.mkdir(parents=True, exist_ok=True); (d / "index.json").write_text(json.dumps(index, separators=(",", ":"))); n = len(S.hours)
    whole = getattr(J, "whole", J.hours)                         # an early version has fewer hours than the whole run: the page says the rest is still coming
    entry.update(hp=True, tag=tag, stage=J.stage, nh=n, all=whole, all_n=len(whole), v=f"{tag}-{J.stage}-{n}-{models.RENDER_VERSION}{'' if states else 'a'}", src="aimodel", wn=S is Run and (Path(J.dir) / "d" / "x-wn-24.npz").exists()); return entry
