"""The AI run ("CW One AI", id cwxnet): a neural network makes the whole forecast, with no GFS or Euro FORECAST mixed in. Test version.

Four ArchesWeather networks (by researchers at INRIA, BSD 3-Clause: site/arches-license.txt), used as published, and a fifth (ec-orig) that started
as one of them and was trained further on our PC on the Euro's maps. Averaged, half the weight on ours. They start from the
Euro's own 00Z maps of today and yesterday (ECMWF open data, CC BY 4.0) and step one day at a time to day 10, on a 1.5 degree grid.
The networks make one map a day; another of our own fills in hours 6, 12 and 18 (between() below). Rain and snow, 24 h at a time, come from a third (rain()). Moisture, shear and wind chill are worked out from what they do make.
Scores on past forecasts and where the weights came from: project files, night-results.md and ai-blend/super/arches/.

Weights: R2 model/arches-*.onnx (173 MB each). One run a day, about 25 minutes on a GitHub machine with 4 cores.
Online: aimodel-net/live.json and aimodel-net/h/cwxnet/RUN/, laid out like every other run.

python net.py [run like 2027010100, empty: today's] [prefix for a test]"""
import json, os, sys, time
os.environ["MODEL_SKIP_REGIONS"] = ""
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import numpy as np
LV = [50, 100, 150, 200, 250, 300, 400, 500, 600, 700, 850, 925, 1000]; PL = ["gh", "u", "v", "t", "q", "w"]; SF = ["10u", "10v", "2t", "msl"]; G = 9.80665
SRC = ("https://storage.googleapis.com/ecmwf-open-data", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"); NETS = {"m-seed0": .125, "m-seed1": .125, "m-skip-seed0": .125, "m-skip-seed1": .125, "ec-orig": .5}; DAYS = 10; KEEP = 3
DIR = Path(os.environ.get("NET_DIR", "/tmp/net")); F, TER = {}, {}        # {hour: {field: 121 x 240, north first, from 0 E}}; TER["z"]: height of the ground, m
# ---- the Euro's starting maps
def get(u, r=None):
    """The bytes at u, or None if it isn't there."""
    import requests
    for k in range(5):
        try:
            a = requests.get(u, headers={"Range": f"bytes={r[0]}-{r[1]}"} if r else {}, timeout=60)
            if a.status_code in (403, 404) and not r: return None
            if a.status_code == (206 if r else 200): return a.content
        except requests.RequestException: pass
        time.sleep(2 ** k)
    raise IOError("could not read " + u)
def over(n, d, m, D, wrap):
    """True area averages: weights from n cells centred on i*d to m cells centred on k*D."""
    W = np.zeros((m, n))
    for k in range(m):
        for i in range(int((k - 1) * D / d) - 2, int((k + 1) * D / d) + 3):
            if not wrap and not 0 <= i < n: continue
            lo, hi = max(i * d - d / 2, k * D - D / 2), min(i * d + d / 2, k * D + D / 2)
            if not wrap: lo, hi = max(lo, 0), min(hi, 180)
            if hi > lo: W[k, i % n] += hi - lo if wrap else np.cos(np.radians(lo)) - np.cos(np.radians(hi))
    return W / W.sum(1, keepdims=True)
WJ, WI = over(721, .25, 121, 1.5, False), over(1440, .25, 240, 1.5, True)
def grid(b):
    import eccodes
    h = eccodes.codes_new_from_message(b)
    try: v = eccodes.codes_get_values(h).reshape(eccodes.codes_get(h, "Nj"), eccodes.codes_get(h, "Ni")); l0 = eccodes.codes_get(h, "longitudeOfFirstGridPointInDegrees")
    finally: eccodes.codes_release(h)
    if v.shape != (721, 1440) or not np.isfinite(v).all() or abs(v).max() > 1e7: raise IOError("unexpected grid or missing values")
    return (WJ @ np.roll(v, int(round(l0 * 4)), 1) @ WI.T).astype("f4")
def start(d, h=0):
    """The Euro's own map at time d (1 x 82 x 121 x 240, in the networks' units). None if it isn't out, an error if a piece is missing. h: the Euro AI's forecast for hour h of run d instead."""
    from concurrent.futures import ThreadPoolExecutor
    for m, s in ((m, s) for m in (("aifs-single",) if h else ("aifs-single", "ifs")) for s in SRC):      # the Euro AI starts from the same map, and its copy is out 2 hours earlier
        u = f"{s}/{d:%Y%m%d}/{d:%H}z/{m}/0p25/oper/{d:%Y%m%d%H}0000-{h}h-oper-fc"; ix = get(u + ".index")
        if ix: break
    else: return None
    J = {}; v = u.replace(f"-{h}h-", "-0h-")                    # the height of the ground is only in hour 0's file
    for l in (get(v + ".index").decode().strip().split("\n") if h else []):
        q = json.loads(l)
        if q["levtype"] == "sfc" and q["param"] == "z": J["z"] = (q["_offset"], q["_offset"] + q["_length"] - 1)
    for l in ix.decode().strip().split("\n"):
        q = json.loads(l); r = (q["_offset"], q["_offset"] + q["_length"] - 1)
        if q["levtype"] == "sfc" and q["param"] in SF + ["z"]: J[q["param"]] = r
        elif q["levtype"] == "pl" and q["param"] in PL: J[q["param"], int(q["levelist"])] = r
    K = SF + [(p, l) for p in PL for l in LV] + ["z"]; miss = [k for k in K if k not in J]
    if miss: raise IOError(f"not in the Euro file for {d}: {miss}")
    with ThreadPoolExecutor(8) as T: x = np.stack(list(T.map(lambda k: grid(get((v if k == "z" else u) + ".grib2", J[k])), K)))
    TER["z"] = x[-1] / G; x = x[:-1]; x[4:17] *= G; return x[None]
# ---- the forecast
def forecast(d, x, p, nets, threads=4):
    """Average of the networks, {file: weight}: days x 82 x 121 x 240. One network at a time, about 6 GB of memory."""
    import onnxruntime as ort
    tot = 0
    for f, w in nets.items():
        t = time.time(); o = ort.SessionOptions(); o.intra_op_num_threads = threads; o.enable_cpu_mem_arena = False; s = ort.InferenceSession(str(f), o, providers=["CPUExecutionProvider"]); a, b, R = x, p, []
        for k in range(DAYS):
            v = d + timedelta(days=k); a, b = s.run(None, {"x": a, "prev": b, "month": np.array([v.month]), "hour": np.array([v.hour])})[0], a; R.append(a[0])
        del s; tot = tot + np.stack(R) * w; print(f"{os.path.basename(f)}: {time.time() - t:.0f} s", flush=True)
    sane(tot); return tot.astype("f4")
def sane(a):
    """Stops a broken forecast before it reaches the page."""
    z, t, p = a[:, 4 + 7] / G, a[:, 4 + 39 + 10], a[:, 3] / 100
    if not (np.isfinite(a).all() and 4300 < z.min() and z.max() < 6200 and 190 < t.min() and t.max() < 325 and 900 < p.min() and p.max() < 1085): raise ValueError(f"impossible values: 500 mb {z.min():.0f} to {z.max():.0f} m, 850 mb {t.min():.0f} to {t.max():.0f} K, pressure {p.min():.0f} to {p.max():.0f} mb")
def fields(x):
    """The fields the networks make, from one 82-layer map. Levels under the ground stay as the network gives them, like in every global model."""
    at = lambda p, l: x[4 + 13 * PL.index(p) + LV.index(l)]; o = {"t2m": x[2], "msl": x[3], "z500": at("gh", 500) / G, "z700": at("gh", 700) / G, "z850": at("gh", 850) / G, "t850": at("t", 850), "t925": at("t", 925)}
    o.update({f"{c}{l}": at(c, l) for c in "uv" for l in (250, 500, 700, 850)}); return o
def at_height(H, V, h):
    """V (13 levels, top first) at height h: straight lines between levels, the end value outside them."""
    k = np.clip((H > h).sum(0), 1, 12); hi, lo = (np.take_along_axis(H, j[None], 0)[0] for j in (k - 1, k)); a, b = (np.take_along_axis(V, j[None], 0)[0] for j in (k - 1, k))
    return b + np.clip((h - lo) / (hi - lo), 0, 1) * (a - b)
def more(x):
    """Worked out from the networks' own levels: 10 m wind, precipitable water, humidity aloft and the wind change from 10 m to 6 km."""
    c = {p: x[4 + 13 * i:17 + 13 * i] for i, p in enumerate(PL)}; H, q, p = c["gh"] / G, c["q"].clip(0), np.array(LV, "f8"); zs = TER["z"][:x.shape[1]]
    ps = np.where(zs > H[-1], np.exp(at_height(H, np.broadcast_to(np.log(p)[:, None, None], H.shape), zs)), 1000 * np.exp((H[-1] - zs) / 8000)); e = [0, *((p[1:] + p[:-1]) / 2), 1100]
    o = {"u10": x[0], "v10": x[1], "pwat": sum(q[k] * (np.minimum(ps, e[k + 1]) - e[k]).clip(0) * 100 / G for k in range(13))}      # only the air above the ground
    for l in (300, 500, 700):                                          # the Euro's own definition: over water when warm, over ice below -23 C, mixed in between
        k = LV.index(l); t = c["t"][k]; w = ((t - 250.16) / 23).clip(0, 1) ** 2
        o[f"r{l}"] = (q[k] * l * 1e4 / (.622 + .378 * q[k]) / (w * 611.21 * np.exp(17.502 * (t - 273.16) / (t - 32.19)) + (1 - w) * 611.21 * np.exp(22.587 * (t - 273.16) / (t + .7)))).clip(0, 100)
        if l > 300: o[f"t{l}"] = t
    return o | {f"{n}shr6": at_height(H, c[n], zs + 6000) - x[i] for i, n in enumerate("uv")}
RAIN = "arches-rain-1.onnx"; RC = ["z1000", "z850", "z700", "z500", "z250", "t925", "t850", "t700", "t500", "q1000", "q925", "q850", "q700", "q500", "u850", "u700", "u500", "u250", "v850", "v700", "v500", "v250", "w700", "w500"]
def rain(d, x, a, f, first=0):
    """Rain+snow and snow (mm of water, days x 61 x 240 from the pole) in the 24 h before each map, from the map and the one a day earlier.
    The network learned from ERA5 (2015 to 2021) and, over the lower 48, NOAA's radar and gauge totals. net_rain.npz then sets how often each amount
    comes up, by day, as measured on 71 forecasts from 2022: later days are smoother and would rain too little. Scores: PROJECT_NOTES.md."""
    import onnxruntime as ort
    I = [4 + 13 * "zuvtqw".index(c[0]) + LV.index(int(c[1:])) for c in RC] + [3, 2, 0, 1]; m = np.concatenate([x, a])[:, I, :61].astype("f4"); s = ort.InferenceSession(str(f), providers=["CPUExecutionProvider"]); P, S = [], []
    with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "net_rain.npz")) as z: q, us = z["q"].astype("f8"), z["us"].astype("f8")
    def fit(v, t): a, b = np.r_[0, t[0]], np.r_[0, t[1]]; return np.where(v > a[-1], v * b[-1] / a[-1], np.interp(v, a, b))
    for k in range(len(a)):
        v = d + timedelta(days=k + 1); g = 2 * np.pi * (v.timetuple().tm_yday - 1) / 365.25; o = s.run(None, {"a": m[k:k + 1], "b": m[k + 1:k + 2], "t": np.array([[np.sin(g), np.cos(g)]], "f4")})[0][0].astype("f8")
        p = us * fit(((o[0] + o[2]) / 2) ** 2, q[0, k + first]) + (1 - us) * fit(o[0] ** 2, q[1, k + first]); P.append(p); S.append(np.minimum(fit(np.minimum(o[1], o[0]) ** 2, q[2, k + first]), p))
    P, S = np.stack(P), np.stack(S)
    if not (np.isfinite(P).all() and P.max() < 600 and .3 < P.mean() < 8): raise ValueError(f"impossible rain: mean {P.mean():.2f}, most {P.max():.0f} mm")
    print(f"rain and snow: mean {P.mean():.2f} and {S.mean():.2f} mm a day, most {P.max():.0f} mm", flush=True); return P, S
MID = "arches-mid-1.onnx"; MC = ["z1000", "z850", "z700", "z500", "z250", "t925", "t850", "t700", "t500", "t300", "q1000", "q925", "q850", "q700", "q500", "q300", "u850", "u700", "u500", "u250", "v850", "v700", "v500", "v250", "msl", "t2m", "u10", "v10"]
def sun(d):
    """Height of the sun over the hemisphere on day d at 03, 06, ... 18Z (6 x 61 x 240), the same way the network learned it."""
    g = 2 * np.pi * (d.timetuple().tm_yday - 1) / 365.25; e = .006918 - .399912 * np.cos(g) + .070257 * np.sin(g) - .006758 * np.cos(2 * g) + .000907 * np.sin(2 * g); la, lo = np.radians(90 - 1.5 * np.arange(61))[:, None], np.radians(1.5 * np.arange(240))[None]
    return np.stack([(np.sin(la) * np.sin(e) + np.cos(la) * np.cos(e) * np.cos(lo + np.pi * (h / 12 - 1))).clip(-.2) for h in (3, 6, 9, 12, 15, 18)]).astype("f4")
def between(d, x, a, f):
    """{hour: 82 x 61 x 240 from the pole} 6, 12 and 18 hours after each daily map, from that map and the next one. Straight lines in time, plus what a
    network of our own adds (how weather moves, and day and night). It learned from ERA5, 2015 to 2021. Levels it doesn't make get its change from the levels around them."""
    import onnxruntime as ort
    m = np.concatenate([x, a])[:, :, :61].astype("f4"); I = [{"msl": 3, "t2m": 2, "u10": 0, "v10": 1}.get(c) if c in ("msl", "t2m", "u10", "v10") else 4 + 13 * "zuvtqw".index(c[0]) + LV.index(int(c[1:])) for c in MC]; s = ort.InferenceSession(str(f), providers=["CPUExecutionProvider"]); R = {}
    for k in range(len(a)):
        o = s.run(None, {"a": m[k:k + 1, I], "b": m[k + 1:k + 2, I], "s": sun(d + timedelta(days=k))[None]})[0][0]
        for i, w in enumerate((.25, .5, .75)):
            y = m[k] * (1 - w) + m[k + 1] * w; c = o[i] - y[I]; y[I[-4:]] += c[-4:]
            for v in "zuvtq":
                J = [j for j, n in enumerate(MC) if n[0] == v and n[1:].isdigit() and int(n[1:]) > 10]; J.sort(key=lambda j: int(MC[j][1:])); P = np.log([int(MC[j][1:]) for j in J]); W = np.stack([np.interp(np.log(LV), P, e) for e in np.eye(len(J))], 1); b = 4 + 13 * "zuvtq".index(v); y[b:b + 13] += np.tensordot(W, c[J], 1).astype("f4")
            R[24 * k + 6 * (i + 1)] = y
    z = np.stack(list(R.values())); sane(z); print(f"hours in between: {len(R)}", flush=True); return R
# ---- the maps, with the site's own code
def fine(a, k=3):
    """1.5 to 0.5 degrees with smooth curves, all the way around the globe."""
    from scipy.ndimage import map_coordinates
    w = 6; b = np.concatenate([a[:, -w:], a, a[:, :w]], 1).astype("f8"); j, i = np.arange((a.shape[0] - 1) * k + 1) / k, np.arange(a.shape[1] * k) / k + w
    return map_coordinates(b, np.meshgrid(j, i, indexing="ij"), order=3, mode="nearest").astype("f4")
class Net:
    id, name, res, ai, ens, meteo, extras, hours = "cwxnet", "CommunicateWeather One AI (Test)", "1.5°", True, False, False, True, [24 * (k + 1) for k in range(DAYS)]
    fields = {k: 1 for k in ("t2m", "msl", "z500", "z700", "z850", "t850", "t925", *(f"{c}{l}" for c in "uv" for l in (250, 500, 700, 850)), "u10", "v10", "pwat", "r300", "r500", "r700", "t500", "t700", "ushr6", "vshr6", "qpf24", "qpf_tot", "snow24", "snow_tot")}
    params_only = ["qpf24", "qpf_tot", "snow24", "snow_tot", "wind10", "wchill", "pwat", "pwat_anom", "rhmid", "tadv850", "lapse75", "shear6", "t2m", "t2m_anom", "mslp", "mslp_anom", "z500", "z500_anom", "vort500", "vort700", "vort850", "t925", "t850", "t850_anom", "jet250"]
    @classmethod
    def load(cls, run, f, need):
        import xarray as xr
        def wet(k, h): v = fine(np.sqrt(F[h][k]))[:181].clip(0) ** 2; return v.astype("f4")      # mm; smoothing the root keeps it from going below zero
        D = {k: v for k, v in F[f].items() if k not in ("_p", "_s")} | {n + t: sum(wet(k, h) for h in ([f] if t == "24" else range(24, f + 1, 24))) for n, k in (("qpf", "_p"), ("snow", "_s")) if k in F[f] for t in ("24", "_tot")}
        return {k: xr.DataArray(v if v.shape[1] == 720 else fine(v)[:181], coords={"latitude": 90 - np.arange(181) * .5, "longitude": np.arange(720) * .5}, dims=("latitude", "longitude")) for k, v in D.items()}
def make(run, a, wet=None, mid=None):
    """Draws every day and packs them. Returns the model's entry for the page; the files are in DIR/out."""
    import models, pack
    F.update({24 * (k + 1): fields(x) | more(x) for k, x in enumerate(a)})
    F.update({h: fields(x) | more(x) for h, x in (mid or {}).items()}); Net.hours = sorted(F)
    if wet: [F[24 * (k + 1)].update(_p=wet[0][k], _s=wet[1][k]) for k in range(len(a))]
    else: Net.params_only = [p for p in Net.params_only if p[:4] not in ("qpf2", "qpf_", "snow")]
    models.SOURCES[Net.id] = Net; models.FAR.add(Net.id); w = DIR / "maps"; tag = f"{run:%Y%m%d%H}"
    for n in models.render_hours(Net.id, w / "frames", run, Net.hours, w / "cache", procs=4): print("  ", n, flush=True)
    e, _ = models.assemble(Net.id, w / "site", run, w / "cache", Net.hours); X, _, _ = pack.build_hour_packs(e, w / "frames", DIR / "out", tag); (DIR / "out/h" / Net.id / tag / "index.json").write_text(json.dumps(X, separators=(",", ":"))); pack.regions_from_index(e, X)
    if sorted(map(int, X["h"])) != Net.hours: raise RuntimeError(f"hours are missing: {list(X['h'])}")
    e.update(tag=tag, hp=1, nh=len(Net.hours), all_n=len(Net.hours), test=1, v=f"{tag}-{models.RENDER_VERSION}"); return e
def average(st, run, a):
    """The forecast's own numbers on the 1.5 degree grid, for CommunicateWeather One: avg/RUN.npz."""
    import io
    D = [(f := fields(x)) | {"t2": f["t2m"]} for x in a]; b = io.BytesIO(); np.savez_compressed(b, lat=90 - np.arange(121, dtype="f4") * 1.5, lon=np.arange(240, dtype="f4") * 1.5, days=np.arange(1, DAYS + 1), **{k: np.stack([x[k] for x in D]).astype("f4") for k in ("z500", "t850", "t2", "msl", *(f"{c}{l}" for l in (250, 500, 850) for c in "uv"))})
    st.put(f"avg/{run:%Y%m%d%H}.npz", b.getvalue(), "application/octet-stream", "public, max-age=3600"); K = sorted(st.keys("avg/")); print(f"average saved, {len(b.getvalue()) / 1e6:.1f} MB", flush=True)
    if K[:-KEEP]: st.drop(K[:-KEEP])
def publish(st, e):
    """Uploads the maps, points the page at them, then deletes runs nobody can open any more."""
    from concurrent.futures import ThreadPoolExecutor
    cur = (json.loads(st.get("live.json") or b'{"models":[]}')["models"] + [None])[0]; k = f"h/{Net.id}/{e['tag']}/"; root = DIR / "out"
    if cur and cur["tag"] > e["tag"]: print("a newer run is online already", flush=True); return
    with ThreadPoolExecutor(8) as X: list(X.map(lambda f: st.put(k + f.name, f.read_bytes(), "application/octet-stream", "public, max-age=31536000, immutable"), (root / k).glob("*.pk")))
    st.put(k + "index.json", (root / k / "index.json").read_bytes(), cache="public, max-age=60"); e["base"] = f"{os.environ.get('R2_PUBLIC_URL', 'https://maps.communicatewx.com')}/{st.p[:-1]}"
    back = [{q: cur.get(q) for q in ("tag", "run", "init", "v", "nh", "base")}] + cur.get("prev", []) if cur else []; e["prev"] = [p for p in back if p["tag"] != e["tag"]][:KEEP - 1]
    st.put("live.json", json.dumps({"generated": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}", "models": [e]}, separators=(",", ":"))); tags = {e["tag"], *(p["tag"] for p in e["prev"])}
    st.drop([x for x in st.keys("h/") if x.split("/")[2] not in tags]); print("online:", e["tag"], flush=True)
def weights():
    import r2read; out = {}
    for n, w in {**NETS, RAIN[7:-5]: 0, MID[7:-5]: 0}.items():
        f = DIR / f"arches-{n}.onnx"
        if not f.exists():
            b = r2read.get_bytes(f"model/{f.name}")
            if not b: raise IOError(f"{f.name} isn't in storage")
            f.write_bytes(b)
        out[f] = w
    return out
def main():
    a = sys.argv[1:] + ["", ""]; now = datetime.now(timezone.utc).replace(tzinfo=None); d = datetime.strptime(a[0], "%Y%m%d%H") if a[0] else now.replace(hour=0, minute=0, second=0, microsecond=0); DIR.mkdir(parents=True, exist_ok=True)
    import run; st = run.Store(a[1]); st.p = a[1] + "aimodel-net/"; cur = (json.loads(st.get("live.json") or b'{"models":[]}')["models"] + [None])[0]
    if not a[0] and cur and cur["tag"] >= f"{d:%Y%m%d%H}": print("today's run is online already"); return
    end = time.time() + 120 * 60; t = time.time()
    while (x := start(d)) is None:
        if time.time() > end: raise SystemExit("the Euro's 00Z maps are not out")
        time.sleep(300)
    p = start(d - timedelta(days=1))
    if p is None: raise SystemExit("yesterday's Euro maps are gone")
    print(f"starting maps read, {time.time() - t:.0f} s", flush=True); N = weights(); R, M = DIR / RAIN, DIR / MID; N.pop(R); N.pop(M); a = forecast(d, x, p, N); average(st, d, a)
    try: wet = rain(d, x, a, R)
    except Exception as e: wet = None; print("no rain and snow this time:", type(e).__name__, str(e)[:150], flush=True)
    try: mid = between(d, x, a, M)
    except Exception as e: mid = None; print("only the daily maps this time:", type(e).__name__, str(e)[:150], flush=True)
    publish(st, make(d, a, wet, mid)); print(f"done in {time.time() - t:.0f} s", flush=True)
if __name__ == "__main__": main()
