"""Draws our AI model with the site's own map code (scripts/models.py), so its maps look like every other model's.

Two models come out: cwxai (the run) and cwxaiens (the ensemble). Their numbers come from run.py instead of a download.
Two ensemble maps are drawn here: where each member puts the storms, and every member's last 24 hours side by side."""
import os, sys, json, time, numpy as np, xarray as xr
from datetime import timedelta
from multiprocessing import Pool
from pathlib import Path
os.environ.setdefault("MODEL_SKIP_REGIONS", "na,nh,s_ak,s_hi")              # past the edge of our map
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import models, pack, grids                                             # noqa: E402  (the site's map code)
from feeds import LAT, LON, FAM
from model import kind, late, settled, sm, ORO
import derive, more, ptype, rainnet, terrain
models._acc.load = lambda mid, tag, h, _f=models._acc.load: {"t": R[h]["t2"], "lat": LAT, "lon": LON + 360} if mid == "cwxai" else _f(mid, tag, h)      # for the 5, 7 and 10 day averages
models.AVG_MODELS.add("cwxai")
BIG = ("tadv850", "fgen700", "pwat_anom", "heatidx", "lapse75")
for _p in BIG: models.PBYID[_p]["only"] = ["conus"]
J = None; R = {}                                                # set by run.py; R = {hour: fields of the main run}
TOT = {}; CREDIT = "Made from NOAA GFS / GEFS and ECMWF IFS / AIFS and DWD AICON open data (CC BY 4.0), modified"

def da(a): return xr.DataArray(np.asarray(a, "float32"), coords={"latitude": LAT, "longitude": LON + 360}, dims=("latitude", "longitude"))
def shared(t2, msl, z5, t85, pr): return {"t2m": t2, "msl": msl, "z500": z5, "t850": t85, "apcp": pr, "z1000": (msl - 1e5) / 12}      # z1000: close enough; the map only needs it to be there

class Run:
    id, name, res, ai, ens, meteo, hours = "cwxai", "CommunicateWeather One Global", "0.25°", True, False, False, []
    fields = {k: 1 for k in ("t2m", "msl", "z500", "z1000", "t850", "apcp", "crain", "csnow", "cicep", "cfrzr", "qpf_tot", "snow_tot", "qpf24", "snow24", "snow6", "snow_kuch", "snow_ai", "snow24_ai", "frzr_tot", "qpf7d", "snow7d", "d2m", "u10", "v10", "gust", "pwat", "cape", "tcc", "t500", "t700", "t925", "z700", "z850", "ushr6", "vshr6", "hlcy3", *derive.FIELDS, *(c + l for c in "uv" for l in ("250", "500", "700", "850")))}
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
        try: F.update(derive.fields(f, run, {**M, **F}, R, TOT, need))
        except Exception as e: print("worked-out maps", f, type(e).__name__, str(e)[:150], flush=True)      # the other maps go on without them
        return {k: da(v) for k, v in F.items()}

class Ens:
    id, name, res, ai, ens, meteo, spread, hours = "cwxaiens", "CommunicateWeather One Ensemble", "0.25°", True, True, False, True, []
    fields = {k: 1 for k in ("t2m", "msl", "z500", "z1000", "t850", "apcp", "crain", "csnow", "cicep", "cfrzr", "qpf_tot", "snow_tot", "ps1", "ps3", "ps6", "pq05", "pq1", "ph1", "ph2")}
    @classmethod
    def load(cls, run, f, need):
        o, ok = J.ens(f); o = {k: v[ok] for k, v in o.items()}; m = {k: v.mean(0) for k, v in o.items()}; F = shared(m["t2"], m["msl"], m["z5"], m["t85"], m["pr"])
        s, ice = kind(o["t2"], o["t85"]); w = o["pr"] > .05; F.update(csnow=(s & w).mean(0), cfrzr=(ice & w).mean(0), cicep=0 * m["pr"], crain=(~s & ~ice & w).mean(0))
        z = np.load(f"{J.dir}/d/tot{f}.npz"); q, sn = z["q"][ok].astype("f4"), z["n"][ok].astype("f4"); F.update(qpf_tot=q.mean(0), snow_tot=sn.mean(0))
        F.update({k: sm((v >= t).mean(0).astype("f4"), 3) for k, v, t in (("ps1", sn, 2.54), ("ps3", sn, 7.62), ("ps6", sn, 15.24), ("pq05", q, 12.7), ("pq1", q, 25.4))})
        F.update(rainnet.chances(f, m["pr"].shape))                # hours 6 to 60
        F.update({a + "_s": o[b].std(0) for a, b in (("t2m", "t2"), ("msl", "msl"), ("z500", "z5"), ("t850", "t85"))}); return {k: da(v) for k, v in F.items()}
SKIP = {"ptype_d"}                                              # it needs real 1000 mb heights
OWN = [dict(id="lows", group="Ensemble · Members", label="Where Each Member Puts the Storms", units="", popular=True),
       dict(id="mem24", group="Ensemble · Members", label="Every Member, Past 24 Hours", units="", popular=True),
       dict(id="stories", group="Ensemble · Members", label="Three Ways It Could Go", units="", popular=True)]

def totals():
    q = s = ku = z = ai = 0
    for h in sorted(R):
        r = R[h]; P = [ptype.shares(x, R[x]["t2"], R[x]["t85"]) for x in (h - 6, h) if x in R]; a, ice = sum(p[1] for p in P) / len(P), sum(p[2] * (p.argmax(0) == 2) for p in P) / len(P); q = q + r["pr"]; s = s + r["pr"] * a; z = z + r["pr"] * ice; k = ratio(h, r)
        ku = None if ku is None or k is None else ku + r["pr"] * a * k / 10; n = inches(h, r)
        n = r["pr"] * (a if n is None else n / 10); m = snowed(h); ai = ai + (n if m is None else np.where(np.isfinite(m), m, n)); TOT[h] = (q.copy(), s.copy(), ku, z.copy(), ai)
_K = {}; _I = {}; _N = {}
def snowed(h):
    """The short range's own snowfall (cm in 6 hours) where the run has it in (solo.near)."""
    if h not in _N: _N[h] = more.final(h).get("sn6") if more.SHOW else None
    return _N[h]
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
    q = s = n = 0                                              # s: the water that fell as snow (the storm maps), n: snow on the ground, a tenth of it
    for h in sorted(R): o, _ = J.ens(h); q = q + o["pr"]; s = s + o["pr"] * kind(o["t2"], o["t85"])[0]; n = n + o["pr"] * settled(o["t2"], o["t85"]) * late(h); np.savez(f"{J.dir}/d/tot{h}.npz", q=q.astype("f2"), s=s.astype("f2"), n=n.astype("f2"))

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
# Three storylines from day 5 on (Wyatt, Dec 30 2026): an average of 130 members is too soft that far out. Members whose pressure and 500 mb
# maps look alike over three days are put in one group, and each group is shown by its most typical member: one whole, possible storm.
SPAN = [(126, 192), (198, 264), (270, 360)]
def groups(X, k=3):
    """X: members x numbers. (members of each group, the most typical one of each), biggest group first."""
    U, s, _ = np.linalg.svd(X - X.mean(0), full_matrices=False); Y = (U * s)[:, :8]; rng = np.random.default_rng(0); best = None
    for _ in range(20):
        c = Y[rng.choice(len(Y), k, False)]
        for _ in range(50):
            l = ((Y[:, None] - c[None]) ** 2).sum(2).argmin(1)
            if len(np.unique(l)) < k: break
            n = np.stack([Y[l == j].mean(0) for j in range(k)]); done = np.allclose(n, c); c = n
            if done: break
        if np.bincount(l, minlength=k).min() < .1 * len(Y): continue          # a group of a few odd members says little
        e = ((Y - c[l]) ** 2).sum(); best = (e, l, c) if best is None or e < best[0] else best
    if best is None: return None
    _, l, c = best; m = [np.flatnonzero(l == j) for j in np.argsort(-np.bincount(l, minlength=k), kind="stable")]; return m, [q[((Y[q] - c[l[q[0]]]) ** 2).sum(1).argmin()] for q in m]
_story = {}
def story(h):
    """[(member, share of all members)] for the three storylines of the days hour h is in, or None."""
    from feeds import unpack
    span = next((s for s in SPAN if s[0] <= h <= s[1]), None)
    if span not in _story:
        c = (slice(16, 137, 4), slice(48, 301, 4)); w = np.sqrt(np.cos(np.deg2rad(LAT[c[0]])))[:, None]; H = [x for x in range(span[0], span[1] + 1, 12) if x in J.hours]; X = []; ok = True
        for x in H:
            with np.load(f"{J.dir}/d/ens{x}.npz") as e: y = e["ok"]; ok = ok & y; X += [a.reshape(len(a), -1) / max(a[y].std(0).mean(), 1e-6) for a in (unpack(k, e[k][:, c[0], c[1]]) * w for k in ("msl", "z5"))]
        i = np.flatnonzero(ok); Y = np.concatenate(X, 1)[i]; f = np.asarray(FAM)[i]
        for k in np.unique(f): Y[f == k] -= Y[f == k].mean(0)                   # each model's own lean out first, or the GFS members end up as a "storyline" that hardly ever comes true
        g = groups(Y) if len(i) >= 30 else None; _story[span] = None if g is None else [(int(i[r]), len(m) / len(i)) for m, r in zip(*g)]
    return _story[span]
def stories(h):
    import cartopy.crs as cc, cartopy.feature as cf
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from scipy.ndimage import minimum_filter, maximum_filter
    o, ok = J.ens(h); r = R[h]; P = ptype.shares(h, r["t2"], r["t85"]); S = [("Our run", r["msl"], r["pr"], P.argmax(0) == 1, (P.argmax(0) >= 2))]
    for n, (i, share) in enumerate(story(h)): s, ice = kind(o["t2"][i], o["t85"][i]); S.append((f"Storyline {'ABC'[n]}: {share * 100:.0f}% of the members are closest to this", o["msl"][i], o["pr"][i], s, ice))
    G = models.REGIONS["conus"]; pc = cc.PlateCarree(); pj = models._proj(G); fig = plt.figure(figsize=(15, 11), dpi=100, facecolor="white"); lv = [.02, .05, .1, .25, .5, .75, 1, 1.5]; nm = BoundaryNorm(lv + [9], 8)
    CM = [ListedColormap(c) for c in (["#c4edbd", "#8fdc86", "#4fbf55", "#0f6b28", "#f2d43a", "#e8792a", "#c0141c", "#7d0a3c"], ["#d3e6fb", "#9cc9f5", "#5fa2ea", "#2f6fd0", "#1c4bb0", "#3a2a94", "#6a1fa0", "#3d0d63"], ["#fbd3e6", "#f5a8cd", "#ee78b0", "#dd4a92", "#c02a78", "#9c1a60", "#780f49", "#520833"])]
    for j, (title, msl, pr, sn, ice) in enumerate(S):
        ax = fig.add_axes([.006 + (j % 2) * .496, .512 - (j // 2) * .437, .49, .395], projection=pj); models._set_extent(ax, G, pj, pc); ax.set_facecolor("#dfe6ec"); ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#fbfaf7", zorder=0)
        w = pr / 25.4
        for c, m in zip(CM, (~sn & ~ice, sn, ice & ~sn)): ax.pcolormesh(LON, LAT, np.ma.masked_where(~m | (w < lv[0]), w), cmap=c, norm=nm, transform=pc, shading="nearest", zorder=1)
        p = sm(msl / 100, 5); ax.contour(LON, LAT, p, np.arange(940, 1068, 4), colors="#1a1a1a", linewidths=.7, transform=pc, zorder=3)
        for f, lw in ((cf.COASTLINE.with_scale("50m"), .55), (cf.BORDERS.with_scale("50m"), .66), (cf.NaturalEarthFeature("cultural", "admin_1_states_provinces_lines", "50m"), .45)): ax.add_feature(f, facecolor="none", edgecolor="#46525e", linewidth=lw, zorder=2)
        for q, t, c in ((p == minimum_filter(p, 33), "L", "#c0141c"), (p == maximum_filter(p, 41), "H", "#1c4bb0")):
            for a, b in zip(*np.nonzero(q)):
                if 26 < LAT[a] < 49 and -123 < LON[b] < -69: ax.text(LON[b], LAT[a], f"{t}\n{p[a, b]:.0f}", color=c, fontsize=10, fontweight="bold", ha="center", va="center", transform=pc, zorder=5, linespacing=.9, bbox=dict(boxstyle="round,pad=.1", fc="white", ec="none", alpha=.65))
        fig.text(.012 + (j % 2) * .496, .913 - (j // 2) * .437, title, fontsize=13, fontweight="bold", color="#0a1b30", va="center")
    for c, (t, x) in zip(CM, (("Rain", .05), ("Snow", .36), ("Ice or sleet", .67))):
        a = fig.add_axes([x + .06, .036, .2, .014]); a.imshow([range(8)], cmap=c, aspect="auto"); a.set_yticks([]); a.set_xticks(np.arange(8) - .5, [f"{v:g}" for v in lv], fontsize=7.5); a.tick_params(length=0, pad=2); fig.text(x + .054, .043, t, fontsize=9.5, ha="right", va="center", color="#111")
    fig.text(.012, .008, "Rain and melted snow in 6 hours (inches) and pressure. Members that look alike over these days are one storyline, drawn from its most typical member. The percentage counts members; it is not the odds.", fontsize=8.5, color="#333", va="center"); fig.text(.988, .008, "CommunicateWeather", fontsize=7.5, color="#888", ha="right", va="center"); strip(fig, h, OWN[2]["label"]); return fig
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
# ---- the same three maps as numbers, for the Interactive map (site/implus.js): the members one below the other, like grids.members
def centers(o, ok):
    """Each member's lows, 1010 mb or deeper: [(lat, lon, mb)] per member. Members without data have None."""
    from scipy.ndimage import minimum_filter
    out = []
    for i in range(len(ok)):
        if not ok[i]: out.append(None); continue
        g = sm(o["msl"][i], 5); a, b = np.nonzero((g == minimum_filter(g, 45)) & (o["msl"][i] < 101000))
        out.append([(LAT[x], LON[y], g[x, y] / 100) for x, y in zip(a, b) if 24 < LAT[x] < 50 and -126 < LON[y] < -66])
    return out
def stack(v, off, step, by=1, t=None):
    v = v[:, ::by, ::by]; n, h, w = v.shape; la = LAT[::by][:h]; t = None if t is None else t[:, ::by, ::by].reshape(n * h, w)
    return grids.pack(v.reshape(n * h, w), LON[::by], la[0] - np.arange(n * h) * (la[0] - la[-1]) / (h - 1), off, step, t)
def numbers(pid, h):
    """{name: file} of one of the three maps. Types: 1 rain, 2 snow, 4 ice."""
    o, ok = J.ens(h)
    if pid == "lows":
        C = centers(o, ok); a = np.full((len(C), 3 * max([len(c) for c in C if c] + [1])), np.nan)
        for i, c in enumerate(C):
            if c: a[i, :3 * len(c)] = np.ravel(c)
        return {"x_lows": grids.pack(a, np.arange(a.shape[1]), -np.arange(len(a)), -200, .05)}                # a row a member: latitude, longitude, mb, and so on
    if pid == "mem24":
        a = np.load(f"{J.dir}/d/tot{h}.npz"); b = np.load(f"{J.dir}/d/tot{h-24}.npz") if h > 24 else {"q": 0, "s": 0}; p = a["q"].astype("f4") - b["q"]; s = a["s"].astype("f4") - b["s"]
        t = np.where(s > p / 2, 2, 1); p = np.where(ok[:, None, None], p / 25.4, np.nan); m = np.stack([sm(x, 5) for x in o["msl"]]); m[~ok] = np.nan
        return {"x_mem24": stack(p, 0, .01, 2, t), "x_mem24_p": stack(m / 100, 850, .5, 4)}
    r = R[h]; P = ptype.shares(h, r["t2"], r["t85"]).argmax(0); S = [(r["msl"], r["pr"], np.select([P == 1, P >= 2], [2, 4], 1))]
    for i, _ in story(h): s, ice = kind(o["t2"][i], o["t85"][i]); S.append((o["msl"][i], o["pr"][i], np.select([s, ice], [2, 4], 1)))
    m, p, t = (np.stack(x) for x in zip(*S)); return {"x_stories": stack(p / 25.4, 0, .005, 1, t), "x_stories_p": stack(np.stack([sm(x, 5) for x in m]) / 100, 850, .2, 2)}
def names(hours):
    """What each of the small maps is called. The storylines' depend on the days: {first hour: names}."""
    f = [f"{['GFS', 'Euro', 'Euro AI'][FAM[q]]} {q - [100, 0, 50][FAM[q]] + 1}" for q in range(len(FAM))]
    st = {s[0]: ["Our run"] + [f"Storyline {'ABC'[n]}: {share * 100:.0f}% of members are closest" for n, (_, share) in enumerate(story(s[0]) or [])] for s in SPAN if any(s[0] <= h <= s[1] for h in hours)}
    return {"lows": f, "mem24": f, "stories": st}
def own(a):
    pid, h, root = a
    try:
        for g, b in numbers(pid, h).items(): d = Path(root) / Ens.id / "grid" / g; d.mkdir(parents=True, exist_ok=True); (d / f"{h:03d}.webp").write_bytes(b)
    except Exception as e: print("numbers", pid, h, type(e).__name__, str(e)[:150], flush=True)
    if not models.PICTURES: return
    import matplotlib.pyplot as plt; d = Path(root) / Ens.id / "conus" / pid; d.mkdir(parents=True, exist_ok=True); fig = {"lows": lows, "mem24": mem24, "stories": stories}[pid](h); models.to_webp(fig, d / f"{h:03d}.webp"); plt.close(fig)

SKIP0 = set(models._SKIP_REGIONS)
INDEX = {}                                                      # what this machine has packed so far (a live run comes in parts)
LABEL = {p: models.PBYID[p]["label"] for p in ("snow_tot", "ps1", "ps3", "ps6")}
def label(S):
    """The ensemble's snow isn't 10:1 (model.settled), so its maps don't say so."""
    for p, l in LABEL.items(): models.PBYID[p]["label"] = l if S is not Ens else l.replace("(10:1)", "(Average)").replace("(Total, 10:1)", "(Total)")
def draw(S, hours, procs=4, states=True):
    """Draws some hours of one model. Hours already drawn are kept. states=False leaves out the single states, which are more than half of the work; the ensemble never has them."""
    models.build_regions(); models._SKIP_REGIONS = SKIP0 | ({k for k, g in models.REGIONS.items() if g["group"] == "States"} if S is Ens or not states else set())
    models.SOURCES[S.id] = S; work = Path(J.dir) / "maps"
    label(S)
    if S in (Run, Ens): S.params_only = [p["id"] for p in models.PARAMS if S is Run or p["id"] not in SKIP]
    for n in models.render_hours(S.id, work / "frames", J.run, list(hours), work / "cache", procs=procs)[:12]: print("  ", S.id, n, flush=True)
def add_states(S):
    """The next draw() goes over every hour again and adds what isn't there yet. Only pictures have single states."""
    if not models.PICTURES: return
    for f in (Path(J.dir) / "maps" / "cache" / S.id / "pts").glob("*.npz"): f.unlink()
    INDEX.pop(S.id, None)
def make(S, hours, procs=4, states=True):
    """Draws one model's hours and packs them the way the site reads them. Hours already drawn are kept. Returns its entry for the page."""
    S.hours = list(hours); draw(S, S.hours, procs, states); work = Path(J.dir) / "maps"; fr, cache = work / "frames", work / "cache"; tag = f"{J.run:%Y%m%d%H}"
    label(S); entry, _ = models.assemble(S.id, work / "site", J.run, cache, S.hours)
    if S is Ens: entry.get("grid", {}).pop("k_thk", None)                    # thickness lines on the Interactive map would need the real 1000 mb heights
    if S is Ens:
        L = [("lows", h) for h in S.hours if h % 12 == 0] + [("mem24", h) for h in S.hours if h % 24 == 0]
        try: L += [("stories", h) for h in S.hours if h % 12 == 0 and SPAN[0][0] <= h <= SPAN[-1][1] and story(h)]
        except Exception as e: print("no storylines:", type(e).__name__, str(e)[:150], flush=True)
        for k in range(4 if models.PICTURES else 0):               # the borders are downloaded once, here: four helpers at the same time spoiled each other's file (Dec 31, 2026)
            try: outlines(); break
            except Exception as e: print("borders:", type(e).__name__, str(e)[:80], flush=True); _seg.clear(); time.sleep(5 * (k + 1))
        with Pool(procs) as P: P.map(own, [(p, h, str(fr)) for p, h in L], chunksize=1)
        N = names([h for p, h in L if p == "stories"]); entry["params"] += [dict(o, names=N[o["id"]], regions={"conus": [h for p, h in L if p == o["id"]]}) for o in OWN]
        for g in ("x_lows", "x_mem24", "x_mem24_p", "x_stories", "x_stories_p"):
            H = sorted(int(f.stem) for f in (fr / Ens.id / "grid" / g).glob("*.webp") if int(f.stem) in S.hours)
            if H: entry.setdefault("grid", {})[g] = H
    out = Path(J.dir) / "out"; INDEX[S.id], _, _ = pack.build_hour_packs(entry, fr, out, tag, INDEX.get(S.id)); index = INDEX[S.id]; pack.regions_from_index(entry, index)
    used = {r for p in entry["params"] for r in p["regions"]}; entry["regions"] = [r for r in entry["regions"] if r["id"] in used]
    lost = [h for h in S.hours if str(h) not in index["h"]]
    if lost: raise RuntimeError(f"{S.id}: hours not drawn: {lost}")
    d = out / "h" / S.id / tag; d.mkdir(parents=True, exist_ok=True); (d / "index.json").write_text(json.dumps(index, separators=(",", ":"))); n = len(S.hours)
    whole = getattr(J, "whole", J.hours)                         # an early version has fewer hours than the whole run: the page says the rest is still coming
    entry.update(hp=True, tag=tag, stage=J.stage, nh=n, all=whole, all_n=len(whole), v=f"{tag}-{J.stage}-{n}-{models.RENDER_VERSION}{'' if states else 'a'}", src="aimodel"); return entry
