"""Builds the whole site: CPC images, index charts, GFS maps -> site/data/manifest.json.
Every step is isolated: if one source fails, the rest still publish."""
import json, datetime as dt, pathlib, traceback, io
import requests, pandas as pd
import matplotlib.ticker
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data"; IMG = OUT / "img"; IMG.mkdir(parents=True, exist_ok=True)
CFG = json.loads((ROOT / "config.json").read_text())
HDR = {"User-Agent": "personal-weather-dashboard (GitHub Actions)"}
now = dt.datetime.now(dt.timezone.utc)
stamp = now.strftime("%Y-%m-%d %H:%M UTC")
panels, errors, latest = [], [], {}

def get(url):
    r = requests.get(url, headers=HDR, timeout=60); r.raise_for_status(); return r

def add(group, title, frames, source="", tab=""):
    panels.append({"group": group, "title": title, "frames": frames, "source": source, "updated": stamp, "tab": tab})

def safe(name, fn, *a):
    try: fn(*a)
    except Exception as e:
        errors.append(f"{name}: {e}"); traceback.print_exc()

# 1) CPC images, copied so the page never depends on their servers at view time
def cpc_images():
    for i, p in enumerate(CFG["images"]):
        def one(p=p, i=i):
            ext = p["url"].rsplit(".", 1)[-1]
            f = f"cpc_{i}.{ext}"; (IMG / f).write_bytes(get(p["url"]).content)
            add(p["group"], p["title"], [{"label": "", "img": f"data/img/{f}"}], p["source"], p.get("tab", ""))
        safe(p["title"], one)

# 2) Index time series drawn from raw CPC text files
def index_charts():
    import matplotlib.dates as mdates
    for ix in CFG["indices"]:
        def one(ix=ix):
            df = pd.read_csv(io.StringIO(get(ix["url"]).text), sep=r"\s+", header=None,
                             names=["y","m","d","v"]).tail(120)
            df["t"] = pd.to_datetime(dict(year=df.y, month=df.m, day=df.d))
            latest[ix["id"]] = {"v": round(float(df.v.iloc[-1]), 2), "d": str(df.t.iloc[-1].date())}
            nm = ix["id"].upper()
            fig, ax = plt.subplots(figsize=(9, 4.2), dpi=130)
            ax.plot(df.t, df.v, color="#1f4fd8", lw=2.4, label="Analyzed")
            ax.axhline(0, color="k", lw=2)
            lim = max(3.0, float(df.v.abs().max()) + .5); ax.set_ylim(-lim, lim)
            ax.xaxis.set_major_locator(mdates.DayLocator(interval=10))
            ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: mdates.num2date(x).strftime("%d%b").upper()))
            ax.grid(True, color="#999", alpha=.5, lw=.6)
            ax.set_title(f"{nm} Index: Analyzed, last 120 days  (to {df.t.iloc[-1].strftime('%d %b %Y')})", loc="left", fontsize=14, fontweight="bold")
            ax.text(1, 1.02, "WyattsWeatherModels", transform=ax.transAxes, ha="right", fontsize=8)
            ax.legend(loc="upper left"); fig.tight_layout()
            f = f'idx_{ix["id"]}.png'; fig.savefig(IMG / f); plt.close(fig)
            add("Teleconnections", f"{nm} index: observed daily", [{"label": "", "img": f"data/img/{f}"}], ix["url"])
        safe(ix["id"], one)

def oni_chart():
    def one():
        df = pd.read_csv(io.StringIO(get(CFG["oni_url"]).text), sep=r"\s+").tail(60)
        latest["oni"] = {"v": round(float(df.ANOM.iloc[-1]), 2), "s": f"{df.SEAS.iloc[-1]} {df.YR.iloc[-1]}"}
        fig, ax = plt.subplots(figsize=(8, 3.2), dpi=130)
        ax.bar(range(len(df)), df.ANOM, color=["#b5483a" if v >= .5 else "#2f6c8f" if v <= -.5 else "#999" for v in df.ANOM])
        ax.axhline(.5, ls="--", c="#b5483a", lw=.8); ax.axhline(-.5, ls="--", c="#2f6c8f", lw=.8)
        ax.set_xticks(range(0, len(df), 6)); ax.set_xticklabels([f"{r.SEAS} {r.YR}" for r in df.iloc[::6].itertuples()], fontsize=7)
        ax.set_title("Oceanic Niño Index (ONI), last 60 seasons", loc="left"); fig.tight_layout()
        fig.savefig(IMG / "oni.png"); plt.close(fig)
        add("ENSO", "ONI: El Niño / La Niña (observed)", [{"label": "", "img": "data/img/oni.png"}], CFG["oni_url"])
    safe("oni", one)

# 3) GFS maps rendered from NOAA open data (AWS), subset by GRIB index via Herbie
PRODUCTS = [
    ("Models", "GFS 500 mb height (dam) & 850 mb temp (°C)", None),
    ("Stratosphere", "GFS 10 mb height (dam): polar vortex", None),
]
def gfs_maps():
    import cartopy.crs as ccrs, cartopy.feature as cf
    from herbie import Herbie
    run = None
    t = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=5)
    for k in range(6):
        cand = t.replace(hour=(t.hour // 6) * 6) - dt.timedelta(hours=6 * k)
        try:
            H = Herbie(cand.replace(tzinfo=None), model="gfs", product="pgrb2.1p00", fxx=0, verbose=False)
            if H.grib: run = cand; break
        except Exception: pass
    if run is None: raise RuntimeError("no recent GFS run found")
    tag = run.strftime("%Y-%m-%d %HZ")
    z5, st = [], []
    for f in CFG["gfs_hours"]:
        H = Herbie(run.replace(tzinfo=None), model="gfs", product="pgrb2.1p00", fxx=f, verbose=False)
        valid = (run + dt.timedelta(hours=f)).strftime("%a %d %b %HZ")
        def polar():
            fig = plt.figure(figsize=(7, 7), dpi=110)
            ax = fig.add_subplot(1, 1, 1, projection=ccrs.NorthPolarStereo()); ax.set_extent([-180, 180, 20, 90], ccrs.PlateCarree())
            ax.add_feature(cf.COASTLINE, lw=.5); return fig, ax
        # 500 mb height + 850 mb temp
        g = H.xarray(":HGT:500 mb").gh / 10; tm = H.xarray(":TMP:850 mb").t - 273.15
        fig, ax = polar()
        c = ax.contourf(tm.longitude, tm.latitude, tm, levels=range(-40, 41, 4), cmap="RdYlBu_r", extend="both", transform=ccrs.PlateCarree())
        ax.contour(g.longitude, g.latitude, g, levels=range(480, 600, 6), colors="k", linewidths=.7, transform=ccrs.PlateCarree())
        fig.colorbar(c, shrink=.7, label="850 mb temp °C"); ax.set_title(f"GFS {tag} +{f}h  valid {valid}\n500 mb height (dam) / 850 mb T", fontsize=10)
        fn = f"gfs_z500_{f:03d}.png"; fig.savefig(IMG / fn, bbox_inches="tight"); plt.close(fig)
        z5.append({"label": f"+{f}h  {valid}", "img": f"data/img/{fn}"})
        # 10 mb height
        s = H.xarray(":HGT:10 mb").gh / 10
        fig, ax = polar()
        c = ax.contourf(s.longitude, s.latitude, s, levels=range(2600, 3200, 20), cmap="viridis", extend="both", transform=ccrs.PlateCarree())
        fig.colorbar(c, shrink=.7, label="10 mb height (dam)"); ax.set_title(f"GFS {tag} +{f}h  valid {valid}\n10 mb height (dam)", fontsize=10)
        fn = f"gfs_z10_{f:03d}.png"; fig.savefig(IMG / fn, bbox_inches="tight"); plt.close(fig)
        st.append({"label": f"+{f}h  {valid}", "img": f"data/img/{fn}"})
    add("Models", f"GFS 500 mb height & 850 mb temp (run {tag})", z5, "https://registry.opendata.aws/noaa-gfs-bdp-pds/")
    add("Stratosphere", f"GFS 10 mb height: polar vortex (run {tag})", st, "https://registry.opendata.aws/noaa-gfs-bdp-pds/")

def probe():
    out = []
    for n, lv in [("ao","z1000"),("nao","z500"),("pna","z500"),("aao","z700")]:
        for m in ["gfs", "gefs"]:
            u = f"https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.{n}.{m}.{lv}.120days.csv"
            try:
                t = get(u).text.splitlines(); out.append(f"## {u} ({len(t)} lines)")
                out += [l[:300] for l in t[:4]] + [l[:300] for l in t[-2:]]
            except Exception as e: out.append(f"## {u} FAILED {e}")
    (OUT / "probe.txt").write_text("\n".join(out))

for name, fn in [("cpc images", cpc_images), ("index charts", index_charts), ("oni", oni_chart), ("probe", probe), ("gfs", gfs_maps)]:
    safe(name, fn)
(OUT / "manifest.json").write_text(json.dumps({"generated": stamp, "panels": panels, "links": CFG["links"], "latest": latest, "errors": errors}, indent=1))
print(f"{len(panels)} panels, {len(errors)} errors"); [print(" -", e) for e in errors]
