"""CommunicateWeather One's teleconnections, once a day: the AO, NAO, PNA, EPO and WPO for the next 15 days. GEFS (31 members), the Euro ensemble (51) and the
Euro AI ensemble (51), plus the single Euro AI run, are turned into the indices the way NOAA does it, mixed (shares() below), and nudged toward what NOAA
measured the last days. Writes aimodel/tele/live.json, track.json and the 500 mb maps for the Chart desk on mjo.html (site/tele.js).
AO, NAO and PNA: weights learned from NOAA's own daily values, 1979 to 2022 (data/tele.npz). EPO and WPO: NOAA PSL's boxes on 500 mb height."""
import csv, io, json, os, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import numpy as np, eccodes as ec
from mjo import EURO, Store, get
HERE = os.path.dirname(os.path.abspath(__file__)); GEFS = "https://storage.googleapis.com/gfs-ensemble-forecast-system"; GEFS2 = "https://noaa-gefs-pds.s3.amazonaws.com"; CPC = "https://ftp.cpc.ncep.noaa.gov/cwlinks"
IX = ["AO", "NAO", "PNA", "EPO", "WPO"]; DAYS = {"GEFS": 17, "EPS": 16, "AIFS": 16, "AIFS1": 16}; Z = np.load(os.path.join(HERE, "data", "tele.npz"))
LA, LO = 90 - 1.5 * np.arange(61), 1.5 * np.arange(240); LA5 = np.linspace(-87.1875, 87.1875, 32); LA5 = LA5[LA5 >= 20]; LO5 = 5.625 * np.arange(64)      # our grid, and the coarse one the weights were learned on
def overlap(a, da, b, db, turn=(0,)): return sum(np.clip(np.minimum(a[:, None] + da / 2, b[None] + s + db / 2) - np.maximum(a[:, None] - da / 2, b[None] + s - db / 2), 0, None) for s in turn)
WY = overlap(LA, 1.5, LA5, 5.625) * np.cos(np.radians(LA))[:, None]; WY /= WY.sum(0); WX = overlap(LO, 1.5, LO5, 5.625, (-360, 0, 360)); WX /= WX.sum(0)
def box(s, n, w, e): a = np.outer(np.clip(np.minimum(LA + .75, n) - np.maximum(LA - .75, s), 0, None) * np.cos(np.radians(LA)), np.clip(np.minimum(LO + .75, e) - np.maximum(LO - .75, w), 0, None)); return a / a.sum()
BOX = np.stack([box(20, 35, 200, 235) - box(55, 65, 200, 235), box(25, 40, 140, 210) - box(50, 70, 140, 210)])      # EPO, WPO
def grid(b):
    """One height field on our 1.5 degree northern grid, in meters."""
    h = ec.codes_new_from_message(b); g = lambda k: ec.codes_get(h, k); n, l0, top, geo = g("Ni"), g("longitudeOfFirstGridPointInDegrees"), g("latitudeOfFirstGridPointInDegrees"), g("shortName") == "z"; v = ec.codes_get_values(h).reshape(-1, n); ec.codes_release(h)
    if top != 90 or n % 240: raise ValueError("a grid we don't know")
    v = np.roll(v, -round((360 - l0) % 360 * n / 360), 1)[::n // 240][:61, ::n // 240]; return (v / 9.80665 if geo else v).astype("f4")
harmonics = lambda q, k: np.r_[1, [f(2 * np.pi * j * q / 365.25) for j in range(1, k + 1) for f in (np.sin, np.cos)]]
def index(z500, z1000, day):
    """The five indices of one day. z500, z1000: height fields from grid()."""
    q = day.timetuple().tm_yday; p = (q / 30.4375 - .5) % 12; a = int(p); f = p - a; o = []
    for n, z in (("ao", z1000), ("nao", z500), ("pna", z500)):
        x = np.r_[((WY.T @ z) @ WX).ravel() - harmonics(q, 4) @ Z[n + "B"], 1]; o.append(((1 - f) * Z[n + "W"][a % 12] + f * Z[n + "W"][(a + 1) % 12]) @ x)
    return np.r_[o, ((BOX * z500).sum((1, 2)) - Z["box"][q - 1, 2:]) / Z["sd"]]
def anomaly(z, day): return z - (harmonics(day.timetuple().tm_yday, 6) @ Z["z500"]).reshape(61, 240)
def euro_fields(d, kind, h):
    """Where the 500 and 1000 mb heights of one Euro file are: {(member, level): (address, range)}"""
    m, s, f = {"EPS": ("ifs", "enfo", ["ef"]), "AIFS": ("aifs-ens", "enfo", ["cf", "pf"]), "AIFS1": ("aifs-single", "oper", ["fc"])}[kind]; o = {}
    for t in f:
        u = f"{EURO}/{d:%Y%m%d}/00z/{m}/0p25/{s}/{d:%Y%m%d}000000-{h}h-{s}-{t}"
        for i in (json.loads(l) for l in get(u + ".index").decode().split("\n") if l):
            if i["param"] in ("gh", "z") and i.get("levelist") in ("500", "1000") and i["type"] in ("cf", "pf", "fc"): o[int(i.get("number", 0)), i["levelist"]] = (u + ".grib2", f"{i['_offset']}-{i['_offset'] + i['_length'] - 1}")
    if kind == "EPS" and (0, "500") not in o: o.update({(0, l): v for (_, l), v in euro_main(d, h).items()})
    return o
def euro_main(d, h):
    """The Euro's own main run, which stands in for the ensemble's control member."""
    u = f"{EURO}/{d:%Y%m%d}/00z/ifs/0p25/oper/{d:%Y%m%d}000000-{h}h-oper-fc"; return {(0, i["levelist"]): (u + ".grib2", f"{i['_offset']}-{i['_offset'] + i['_length'] - 1}") for i in (json.loads(l) for l in get(u + ".index").decode().split("\n") if l) if i["param"] == "gh" and i.get("levelist") in ("500", "1000")}
def gefs_fields(d, m, h):
    for base in (GEFS, GEFS2):
        u = f"{base}/gefs.{d:%Y%m%d}/00/atmos/pgrb2ap5/{'gec00' if m == 0 else f'gep{m:02d}'}.t00z.pgrb2a.0p50.f{h:03d}"
        try: L = [x.split(":") for x in get(u + ".idx").decode().split("\n") if x]; break
        except FileNotFoundError:
            if base == GEFS2: raise
    return {(m, l): (u, f"{x[1]}-{int(L[i + 1][1]) - 1 if i + 1 < len(L) else ''}") for i, x in enumerate(L) for l in ("500", "1000") if x[3] == "HGT" and x[4] == l + " mb"}
def source(d, kind, X):
    """One model: (members, days, 5) indices, the average's 5 indices per day, and the average 500 mb map of each day."""
    n = DAYS[kind]
    if kind == "GEFS": J = list(X.map(lambda a: (a[1], gefs_fields(d, *a)), [(m, 24 * k) for k in range(n) for m in range(31)]))
    else: J = list(X.map(lambda h: (h, euro_fields(d, kind, h)), [24 * k for k in range(n)]))
    F = {}
    for h, o in J: F.setdefault(h // 24, {}).update(o)
    def one(a):
        k, m = a; z = [grid(get(*F[k][m, l])) for l in ("500", "1000")]; return index(*z, d + timedelta(days=k)), z
    M = sorted({m for o in F.values() for m, _ in o}); M = [m for m in M if all((m, l) in F[k] for k in range(n) for l in ("500", "1000"))]; I = np.empty((len(M), n, 5)); mean, maps = [], []
    if len(M) < {"GEFS": 25, "EPS": 40, "AIFS": 40, "AIFS1": 1}[kind]: raise IOError(f"{kind}: only {len(M)} members")
    for k in range(n):                                          # a day at a time, to keep memory small
        s = np.zeros((2, 61, 240))
        for i, (v, z) in enumerate(X.map(one, [(k, m) for m in M])): I[i, k] = v; s += z
        s /= len(M); mean.append(index(*s, d + timedelta(days=k))); maps.append(anomaly(s[0], d + timedelta(days=k)))
    print(kind, len(M), "members", flush=True); return I, np.array(mean), np.array(maps)
def shares(have):
    """How much of our forecast each model gets, by day (0 to 15). From 549 past runs: the Euro AI ensemble is the best single model, the two older ensembles help
    the first week and only hurt after day 10, the single Euro AI run helps to day 12. A model that's missing gives its part to the others."""
    k = np.arange(16); old = np.clip((15 - k) / 10, 0, 1); one = .15 * np.clip((13 - k) / 4, 0, 1); w = {"EPS": (1 - one) * .25 * old, "GEFS": (1 - one) * .1 * old, "AIFS1": one}; w["AIFS"] = 1 - sum(w.values()); w = {m: w[m] for m in w if m in have}; t = sum(w.values()); return {m: w[m] / t for m in w}
def official():
    """NOAA's own daily AO, NAO and PNA, a day or three behind: {name: {day: value}}"""
    o = {}
    for n, l in (("ao", "z1000"), ("nao", "z500"), ("pna", "z500")):
        try: R = list(csv.reader(io.StringIO(get(f"{CPC}/norm.daily.{n}.cdas.{l}.19500101_current.csv").decode())))[-400:]
        except Exception as e: print("no NOAA values for", n, type(e).__name__, flush=True); R = []
        for r in R:
            try: v = float(r[3]); o.setdefault(n.upper(), {})[f"{date(int(r[0]), int(r[1]), int(r[2]))}"] = round(v, 2) if abs(v) < 15 else None
            except (ValueError, IndexError): continue
    return o
def nudge(d, real, start):
    """Our version of NOAA's index still misses by a little, and mostly the same way for a few days: half the average miss of the last 3 measured days goes on, fading with time."""
    o = np.zeros((16, 5))
    for i, n in enumerate(IX[:3]):
        e = [real[n][t] - start[t][i] for t in (f"{d - timedelta(days=k)}" for k in range(1, 6)) if real.get(n, {}).get(t) is not None and t in start][:3]
        if e: o[:, i] = .5 * np.mean(e) * np.exp(-np.arange(16) / 6)
    return o
def grade(T, real):
    """How far off the forecasts of the live page were, by 5-day stretch. Every model on the same runs and days."""
    S = {}; miss = {m: {g: [] for g in ("1-5", "6-10", "11-15")} for m in ("ours", "AIFS", "EPS", "GEFS")}; n = set()
    for r, v in T["runs"].items():
        if v.get("test") or not all(m in v for m in miss): continue
        for k in range(1, 16):
            t = f"{date.fromisoformat(r) + timedelta(days=k)}"
            for i, name in enumerate(IX):
                y = real.get(name, {}).get(t) if i < 3 else T["start"].get(t, [None] * 5)[i]
                if y is None or any(v[m][i][k] is None for m in miss): continue
                n.add(r)
                for m in miss: miss[m]["1-5" if k < 6 else "6-10" if k < 11 else "11-15"].append((v[m][i][k] - y) ** 2)
    for m in miss: S[m] = {g: round(float(np.sqrt(np.mean(x))), 3) for g, x in miss[m].items() if x}
    return {"n": len(n), **S}
C = ["#3d1a78", "#2b3fa8", "#2f74cf", "#62a8ea", "#a8d3f5", "#dcedf9", "#ffffff", "#fdeadb", "#f9c49f", "#f08c5c", "#dc4a33", "#a81a24", "#650a1c"]; LEVELS = [-360, -300, -240, -180, -120, -60, -30, 30, 60, 120, 180, 240, 300, 360]
def draw(z):
    """A 500 mb map, 110 E to the Greenwich line and 12 to 82 N, as webp. Height against normal: blue low, red high."""
    import matplotlib; matplotlib.use("Agg"); from matplotlib.backends.backend_agg import FigureCanvasAgg; from matplotlib.figure import Figure; from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap; from scipy.ndimage import zoom
    i = LO >= 108; z = np.c_[z[:54][:, i], z[:54, :2]]; x = np.r_[LO[i], 360, 361.5]; z = zoom(z, 3, order=3); X, Y = np.linspace(x[0], x[-1], z.shape[1]), np.linspace(90, LA[53], z.shape[0]); c = LinearSegmentedColormap.from_list("a", C, 256)
    f = Figure((12.5, 5), dpi=96); FigureCanvasAgg(f); ax = f.add_axes([0, 0, 1, 1]); ax.axis("off"); ax.contourf(X, Y, z, levels=LEVELS, cmap=c, norm=BoundaryNorm(LEVELS, 256, extend="both"), extend="both"); ax.contour(X, Y, z, levels=[v for v in LEVELS if abs(v) > 30], colors="#00000030", linewidths=.5, linestyles="solid")
    for r in json.load(open(os.path.join(HERE, "..", "..", "site", "mapgeo", "hemi.json")))["land"]:
        a = np.cumsum(np.array(r, float).reshape(-1, 2), 0) / 1000
        for s in (0, 360): ax.plot(a[:, 0] + s, a[:, 1], color="#1b2733", lw=.8)
    ax.set_xlim(110, 360); ax.set_ylim(12, 82); b = io.BytesIO(); f.savefig(b, format="webp", pil_kwargs={"quality": 72}); return b.getvalue()
def make(d, T):
    """Everything for one day. T: track.json so far, {"start": {day: 5 numbers}, "runs": {day: {model: 5 rows of days}}}."""
    S = {}
    with ThreadPoolExecutor(24) as X:
        for k in DAYS:
            try: S[k] = source(d, k, X)
            except (FileNotFoundError, IOError, KeyError) as e: print("going on without", k, type(e).__name__, e, flush=True)
    if "AIFS" not in S or not ("EPS" in S or "GEFS" in S): raise SystemExit("not enough models yet, yesterday's forecast stays up")
    real = official(); T["start"][f"{d}"] = np.round(np.mean([S[m][1][0] for m in ("AIFS", "EPS", "GEFS") if m in S], 0), 2).tolist()
    w = shares(S); ours = sum(w[m][:, None] * S[m][1][:16] for m in w) + nudge(d, real, T["start"]); maps = {"ours": sum(w[m][:, None, None] * S[m][2][:16] for m in w), **{m: S[m][2] for m in S if m != "AIFS1"}}
    r = lambda a: np.round(a, 2).T.tolist(); mine = {"made": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}", "ours": r(ours), **{m: r(S[m][1]) for m in S}}
    if f"{d}" not in T["runs"] or T["runs"][f"{d}"].get("test"): T["runs"][f"{d}"] = mine      # a forecast is never changed once it's out
    T["runs"] = dict(sorted(T["runs"].items())[-400:]); T["start"] = dict(sorted(T["start"].items())[-400:])
    day = [f"{d - timedelta(days=k)}" for k in range(60, -1, -1)]; fix = {n: [] for n in IX}; s = 0 if d.month in (11, 12, 1, 2, 3) else 1
    past = {n: [real.get(n, {}).get(t) if i < 3 and real.get(n, {}).get(t) is not None else T["start"].get(t, [None] * 5)[i] for t in day] for i, n in enumerate(IX)}
    past = {n: v[:-1] + [round(float(ours[0, i]), 2)] for i, (n, v) in enumerate(past.items())}; last = {n: max((t for t, v in real.get(n, {}).items() if v is not None), default=None) for n in IX[:3]}
    runs = {m: {t: v[m] for t, v in sorted(T["runs"].items())[-8:] if m in v} for m in ("ours", "GEFS", "EPS", "AIFS")}
    return {"run": f"{d}", "made": mine["made"], "ix": IX, "past": {"d": day, **past}, "official": last, "ours": {n: r(ours)[i] for i, n in enumerate(IX)}, "band": r(Z["band"][s]), "win": r(Z["win"][s]),
            "mem": {m: {"n": len(S[m][0]), **{n: np.round(S[m][0][:, :, i], 2).tolist() for i, n in enumerate(IX)}} for m in ("GEFS", "EPS", "AIFS") if m in S}, "mean": {m: r(S[m][1]) for m in ("GEFS", "EPS", "AIFS") if m in S}, "runs": runs, "live": grade(T, real)}, maps, T
if __name__ == "__main__":
    d = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else datetime.now(timezone.utc).date(); st = None
    if os.environ.get("R2_ENDPOINT"): st = Store(sys.argv[2] if len(sys.argv) > 2 else ""); st.p = st.p.replace("aimodel/mjo/", "aimodel/tele/")
    for k in range(18):                                         # some nights a model is an hour or so late
        try: get(f"{EURO}/{d:%Y%m%d}/00z/ifs/0p25/enfo/{d:%Y%m%d}000000-360h-enfo-ef.index"); get(f"{EURO}/{d:%Y%m%d}/00z/aifs-ens/0p25/enfo/{d:%Y%m%d}000000-360h-enfo-pf.index"); break
        except FileNotFoundError: print("waiting for the Euro", flush=True); time.sleep(300)
    tests = json.load(open(os.path.join(HERE, "data", "tele-tests.json"))); T = json.loads(st.get("track.json") or b"{}") if st else {}
    T = {"start": {**tests["start"], **T.get("start", {})}, "runs": {**tests["runs"], **T.get("runs", {})}}
    out, maps, T = make(d, T); out["tests"] = tests["tests"]; J = [(m, k, z) for m in maps for k, z in enumerate(maps[m])]
    folder = None if st else os.environ.get("OUT") or tempfile.mkdtemp()
    for m, k, z in J:
        b = draw(z); name = f"{m}_{k:02d}.webp"
        if st: st.put(name, b, "image/webp", "public, max-age=3600")
        else: open(os.path.join(folder, name), "wb").write(b)
    for name, v in (("track.json", T), ("live.json", out)):     # the page reads live.json, so it goes last
        b = json.dumps(v, separators=(",", ":"))
        if st: st.put(name, b, cache="public, max-age=600")
        else: open(os.path.join(folder, name), "w").write(b)
    print("saved", len(J), "maps;", folder or "", {n: out["ours"][n][::5] for n in IX}, out["live"], flush=True)
