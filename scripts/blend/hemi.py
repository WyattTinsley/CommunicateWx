"""Our 16-day model over the whole northern hemisphere, for the interactive map (site/imap.js): numbers only, every half degree.

What our AI learned in detail is only known over the US, so everywhere else this is the plain best mix of the same models from the same
run (run.py's weights, with the ensembles' average more and more with time), its temperature corrected by what world.py learned at
5,000 stations around the world. Inside the US map it is our run itself, and it eases into
the mix over the 15 degrees around it, so nothing jumps at the edge.

run.py starts it beside itself at low priority and leaves each finished hour in d/us{h}.npz; the US maps never wait for it.
Online: aimodel/nh/live.json {"runs": {run: {stage, nh, v}}} and aimodel/nh/h/cwxai/RUN/, laid out like every other run.

When that's done the full version starts it once more with CWX_HALF=s for the southern half (folder sh): the same mix with the same storms, without the US run, the
stations and the ensembles' average. feeds.py reads the world upside down for it, so row 0 is the south pole, and Run.load turns it back. It meets the northern half at the equator.

python hemi.py stage run [prefix]"""
import os, sys, json, time
HALF = "sh" if os.environ.get("CWX_HALF") == "s" else "nh"; os.environ.update(CWX_AREA=HALF, CWX_NUMBERS="1", OMP_NUM_THREADS="1", MODEL_SKIP_REGIONS="")
from datetime import datetime, timedelta
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, xarray as xr
from scipy.ndimage import uniform_filter
import lock, models, pack, feeds, more, onward, solo, world
from feeds import LAT, LON, KEYS, fresh, single
from model import pmm
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data") + "/"; STAGES = ("early", "live", "trial", "first", "full"); KEEP = 3
BOX = (slice(68, 145), slice(80, 251))                          # the US map: 56 to 18 N, 140 to 55 W (every second point of feeds.py's)
FAR = 30                                                        # half degrees over which the US run eases into the mix
sm = lambda a, n: uniform_filter(a, n, mode=("nearest", "wrap"))
J = None
def bands(b, F):
    """pmm() for the tropics and the rest on their own: their downpours have little in common."""
    i = 130; k = np.clip((LAT[:, None] - 22) / 6, 0, 1); a = pmm(b[:i + 1], [f[:i + 1] for f in F]); c = pmm(b[i - 20:], [f[i - 20:] for f in F]); n = np.zeros_like(b); s = np.zeros_like(b); n[:i + 1] = a; s[i - 20:] = c; return k * n + (1 - k) * s
def mix(h):
    """The models' mix at hour h: {our names: field}, with the winds and all the rest."""
    M = [m for m, e in J.last.items() if h <= e]; R = {m: single(J.run, h, m) for m in M}
    if h > 336 and "aigfs" not in J.last and len(M) > 1: W = {m: 1 if m == "gfs" else (366 - h) / 36 for m in M}      # the Euro models stop at 360: ease onto the GFS
    else: W = {m: 1 for m in M}
    n = sum(W.values()); o = {k: sum(w * R[m][k] for m, w in W.items()) / n for k in KEYS}; o["pr"] = bands(o["pr"], [R[m]["pr"] for m in M]); f = f"{J.dir}/d/ens{h}.npz"; learned = None if feeds.SOUTH else world.miss(R, h, J.run + timedelta(hours=h), LAT, LON, ORO)
    if J.fam and os.path.exists(f) and not feeds.SOUTH:
        with np.load(f) as z: E = {k: z[k] for k in z.files if k.startswith("nh_")}
        x = float(np.clip((366 - h) / 36, 0, 1)); G = {q: w for q, w in {0: .5 + .5 * (1 - x), 1: x, 2: x}.items() if w > 0 and f"nh_t2_{q}" in E and f"nh_pr_{q}" in E}
        if G:
            A = {k: sum(w * E[f"nh_{k}_{q}"] for q, w in G.items()) / sum(G.values()) for k in KEYS}; w = .8 * min(h / 336, 1); C = {k: (1 - w) * o[k] + w * A[k] for k in KEYS}
            for k in ("msl", "z5"):
                if h > 72 and f"nh_d_{k}" in E: d = C[k] - sm(C[k], 31); C[k] = C[k] + d * (float(np.clip((E[f"nh_d_{k}"] / max(d[40:141].std(), 1e-6)) ** .5, 1, 1.5)) - 1)
            if h > 48 and "nh_mix" in E:                         # single forecasts' mix of light and heavy rain, like run.py
                e = min(h / 192, .5) if h <= 240 else .5 + .3 * min((h - 240) / 96, 1); q = lambda a: a / max(float(a.mean()), 1e-6); p = (1 - e) * q(o["pr"]) + e * q(A["pr"]); g = .5 * float(np.clip((h - 120) / 120, 0, 1)); k = np.clip((LAT[:, None] - 22) / 6, 0, 1); S = []
                for part, v in ((slice(0, 131), E["nh_mix"][0]), (slice(110, 181), E["nh_mix"][1])):
                    b = p[part]; r = np.zeros_like(p); v = np.sort(v); t = np.empty(b.size, "f4"); t[np.argsort(b.ravel(), kind="stable")] = np.interp(np.linspace(0, 1, b.size), np.linspace(0, 1, v.size), v); r[part] = t.reshape(b.shape); S.append(r)
                C["pr"] = (1 - g) * (k * S[0] + (1 - k) * S[1]) + g * p * float(A["pr"].mean())
            else: C["pr"] = o["pr"]
            o = C
    if learned is not None: o["t2"] = o["t2"] + sm(learned, 3).astype("f4")      # the usual miss, from 5,000 stations around the world (world.py)
    F = {"t2m": o["t2"], "msl": o["msl"], "z500": o["z5"], "t850": o["t85"], "apcp": o["pr"]}; P = []
    for m in M:
        for k in range(3):
            try: P.append((W[m], more.one(J.run, h, m))); break
            except Exception as e: print("more", m, h, type(e).__name__, str(e)[:80], flush=True); time.sleep(4)
    X = {}
    for g in more.PAIRS + [(k,) for k in sorted({k for _, x in P for k in x} - {k for p in more.PAIRS for k in p})]: X.update(more.mix([(w, {k: x[k] for k in g}) for w, x in P if all(k in x for k in g)]))
    if "rh" in X: e = np.clip(X.pop("rh"), 1, 100) / 100 * np.exp(17.67 * (o["t2"] - 273.15) / (o["t2"] - 29.65)); g = np.log(e); X.setdefault("d2m", 243.5 * g / (17.67 - g) + 273.15)
    if "d2m" in X: X["d2m"] = np.minimum(X["d2m"], o["t2"])
    for k in ("tmax", "tmin", "hlcy3", *(more.SHORT if h > 72 else ())): X.pop(k, None)
    if "gust" in X and "u10" in X: X["gust"] = np.maximum(X["gust"], np.hypot(X["u10"], X["v10"]))
    X.setdefault("z1000", (o["msl"] - 1e5) / 12); return track(h, {**F, **X})
def track(h, F):
    """The same single storm track as over the US (solo.py)."""
    N = {"t2": "t2m", "msl": "msl", "z5": "z500", "t85": "t850", "pr": "apcp"}
    A = {N[k]: v for k, v in single(J.run, h, "gfs").items() if k in N}; X = more.one(J.run, h, "gfs", tuple(k for k in more.CLOUDS if k != "emsl")); A.update({k: v for k, v in X.items() if k in F and k not in A})
    n = "aifs" if "aifs" in J.last else "aigfs"; I = {}; last = J.last.get(n, 384)
    if n == "aifs" and not feeds.SOUTH and onward.there(J): last = onward.LAST; Y, Z = onward.saved(J, h, True); I = {**{N[k]: v for k, v in Y.items()}, **Z}      # the Euro AI's storms to the end
    if h <= J.last.get(n, 0):
        try: I = {N[k]: v for k, v in single(J.run, h, n).items() if k in N}; I.update({k: v for k, v in more.one(J.run, h, n).items() if k not in I})
        except Exception as e: print("hemisphere on the GFS's storms alone:", h, type(e).__name__, str(e)[:80], flush=True)
    W = [x["apcp"] for x in (A, I, F) if "apcp" in x]
    F = solo.speeds(solo.sized(solo.moved(solo.storms(A, I, h, .5, last), F, h, .5, solo.FINER), A, h, J.run + timedelta(hours=h), n == "aigfs", .5), A, h, n == "aigfs"); F["apcp"] = solo.capped(solo.heavier(solo.crisp(F["apcp"], A["apcp"], (.5, 1)), F["t850"], h), h, W, .5)
    if "d2m" in F: F["d2m"] = np.minimum(F["d2m"], F["t2m"])
    return solo.eta(F, A, X.get("emsl"), cell=.5)
def joined(a, us):
    """Our US run inside its map, the mix far from it, one easing into the other in between."""
    d = us - a[BOX]; (y, x), n = d.shape, FAR; p = lambda q: np.pad(q, n, mode="edge"); i = np.arange(-n, y + n)[:, None]; j = np.arange(-n, x + n)[None]
    r = np.hypot(np.maximum(np.maximum(-i, i - y + 1), 0), np.maximum(np.maximum(-j, j - x + 1), 0)); near = np.clip(1 - r / 6, 0, 1); far = np.clip(1 - r / n, 0, 1); far = far * far * (3 - 2 * far)
    e = far * (near * p(d) + (1 - near) * uniform_filter(p(d), 13)); o = a.copy(); o[BOX[0].start - n:BOX[0].stop + n, BOX[1].start - n:BOX[1].stop + n] += e.astype("f4"); return o
def snowy(t2, t85):
    """run.py's simple rule (model.kind) with the hemisphere's own mountains."""
    T = (t2 - 273.15) * 1.8 + 32; hi = ORO > 1200; s = np.where(hi, T <= 34, (t85 <= 273.15) & (T <= 35)); return s, ~hi & ~s & (T <= 32)
def meet(h, F):
    """The southern half starts where the northern one ends: what differs at the equator fades out by 15 S. Not for rain."""
    e = np.clip(1 - LAT[:, None] / 15, 0, 1); e = (e * e * (3 - 2 * e)).astype("f4")
    with np.load(f"{J.dir}/nh/{h}.npz") as z:
        for k in F:
            if k in z.files and k not in ("apcp", "snow6", "tcc"): d = z[k][-1, :-1] * (-1 if k[0] == "v" else 1) - F[k][-1, :-1]; d = uniform_filter(d, 9, mode="wrap"); F[k] = F[k] + e * np.append(d, d[0])
    return F
ORO = np.load(D + f"oro-{HALF}.npz")["z"].astype("f4")
def one(h):
    """Makes one hour and keeps it. The totals come later, in order."""
    f = f"{J.dir}/{HALF}/{h}.npz"
    if os.path.exists(f): return h
    try:
        F = mix(h); U = {}
        if feeds.SOUTH: F = meet(h, F)
        else:
            with np.load(f"{J.dir}/d/us{h}.npz") as z: U = {k: z[k] for k in z.files}
        for k in F:
            if k in U: F[k] = joined(F[k], U[k].astype("f4"))
        for k in ("apcp", "gust", "cape", "pwat"):
            if k in F: F[k] = np.maximum(F[k], 0)
        if "tcc" in F: F["tcc"] = np.clip(F["tcc"], 0, 100)
        s, ice = snowy(F["t2m"], F["t850"]); wet = F["apcp"] > .05; T = np.where(ice, 2, np.where(s, 1, 0)); q = np.full(T.shape, 9)
        if U: q[BOX] = np.select([U["csnow"] > 0, U["cfrzr"] > 0, U["cicep"] > 0, U["crain"] > 0], [1, 2, 3, 0], 9); T = np.where(q < 9, q, T)      # over the US the types our AI learned
        for i, k in enumerate(("crain", "csnow", "cfrzr", "cicep")): F[k] = ((T == i) & wet).astype("f4")
        F["snow6"] = F["apcp"] * s
        if U: F["snow6"][BOX] = U["snow6"]
        np.savez(f + ".part.npz", **{k: v.astype("f4") for k, v in F.items()}); os.replace(f + ".part.npz", f); return h
    except Exception as e: print("hemisphere", h, type(e).__name__, str(e)[:150], flush=True); return None

class Run:
    id, name, res, ai, ens, meteo, extras, hours = "cwxai", "CommunicateWeather One Global", "0.5°", True, False, False, True, []
    fields = {k: 1 for k in ("t2m", "msl", "z500", "z1000", "t850", "apcp", "crain", "csnow", "cicep", "cfrzr", "qpf_tot", "snow_tot", "qpf24", "snow24", "snow6", "qpf7d", "snow7d", "d2m", "u10", "v10", "gust", "pwat", "cape", "tcc", "t500", "t700", "t925", "z700", "z850", "ushr6", "vshr6", *(c + l for c in "uv" for l in ("250", "500", "700", "850")))}
    @classmethod
    def load(cls, run, f, need):
        with np.load(f"{J.dir}/{HALF}/{f}.npz") as z: F = {k: z[k] for k in z.files}
        t = lambda h: np.load(f"{J.dir}/{HALF}/tot{h}.npy") if h else np.zeros((2, *ORO.shape), "f4"); F["qpf_tot"], F["snow_tot"] = t(f)
        if f >= 24: F["qpf24"], F["snow24"] = t(f) - t(f - 24)
        if f >= 168: F["qpf7d"], F["snow7d"] = t(f) - t(f - 168)
        if "u500" in F and "u10" in F: F["ushr6"] = F["u500"] - F["u10"]; F["vshr6"] = F["v500"] - F["v10"]
        if feeds.SOUTH: return {k: xr.DataArray((-v if k[0] == "v" else v).astype("f4")[::-1, :-1], coords={"latitude": -LAT[::-1], "longitude": LON[:-1]}, dims=("latitude", "longitude")) for k, v in F.items()}
        return {k: xr.DataArray(v.astype("f4")[:, :-1], coords={"latitude": LAT, "longitude": LON[:-1]}, dims=("latitude", "longitude")) for k, v in F.items()}
def totals(H):
    for h in H:
        if os.path.exists(f"{J.dir}/{HALF}/tot{h}.npy"): continue
        with np.load(f"{J.dir}/{HALF}/{h}.npz") as z: a = np.stack([z["apcp"], z["snow6"]])
        if not feeds.SOUTH:
            with np.load(f"{J.dir}/d/us{h}.npz") as z: a[0][BOX] = z["apcp"]
        np.save(f"{J.dir}/{HALF}/tot{h}.npy", a + (np.load(f"{J.dir}/{HALF}/tot{h - 6}.npy") if h > 6 else 0))
INDEX = None
def draw(H, procs):
    global INDEX
    models.SOURCES["cwxai"] = Run; Run.hours = H; w = Path(J.dir) / HALF / "maps"; tag = f"{J.run:%Y%m%d%H}"; notes = models.render_hours("cwxai", w / "frames", J.run, H, w / "cache", procs=procs)
    for n in notes[:8]: print("  ", n, flush=True)
    e, _ = models.assemble("cwxai", w / "site", J.run, w / "cache", H); INDEX, new, _ = pack.build_hour_packs(e, w / "frames", w / "out", tag, INDEX); d = w / "out" / "h" / "cwxai" / tag; (d / "index.json").write_text(json.dumps(INDEX, separators=(",", ":"))); return d
def publish(st, d, H):
    """Uploads the hours, then says so in live.json."""
    from concurrent.futures import ThreadPoolExecutor
    tag = f"{J.run:%Y%m%d%H}"; k = f"{HALF}/h/cwxai/{tag}/"; rank = STAGES.index(J.stage); L = lambda: json.loads(st.get(f"{HALF}/live.json") or b'{"runs":{}}')["runs"]; old = L().get(tag)
    if old and (STAGES.index(old["stage"]), old["nh"]) > (rank, 0) and STAGES.index(old["stage"]) != rank: print("a better hemisphere is online", flush=True); return False
    if old and STAGES.index(old["stage"]) < rank and old["nh"] > len(H) and J.stage != "full": return True      # the earlier version still reaches further
    F = sorted(d.glob("*.pk"))
    with ThreadPoolExecutor(6) as X: list(X.map(lambda f: (st.put(lock.place(st, k + f.name, "cwxai"), f.read_bytes(), "application/octet-stream", "public, max-age=31536000, immutable"), f.unlink()), F))
    body = (d / "index.json").read_bytes(); st.put(k + "index.json", lock.index(body, "cwxai"), cache="public, max-age=60"); R = L(); R[tag] = {"stage": J.stage, "nh": len(H), "v": f"{tag}-{J.stage}-{len(H)}-{models.RENDER_VERSION}"}; R = {t: R[t] for t in sorted(R, reverse=True)[:KEEP]}
    st.put(f"{HALF}/live.json", json.dumps({"runs": R}, separators=(",", ":")))
    st.drop([x for x in st.keys(f"{HALF}/h/cwxai/") if x.split("/")[3] not in R and x.split("/")[3] < max(R)] + (lock.old(st, k, body) if len(H) == len(J.hours) else [])); print(f"{HALF} hemisphere online: {tag} {J.stage}, {len(H)} of {len(J.hours)} hours", flush=True); return True

def main():
    global J
    import run; a = sys.argv[1:] + [""]; J = run.Job(a[0], datetime.strptime(a[1], "%Y%m%d%H")); more.J = J; solo.begin(J); os.makedirs(f"{J.dir}/{HALF}", exist_ok=True); st = run.Store(a[2]) if os.environ.get("R2_ENDPOINT") else None; t = time.time(); have = []; end = t + 200 * 60; procs = int(os.environ.get("HEMI_PROCS", 2)); bad = 0
    while len(have) < len(J.hours) and time.time() < end:
        H = []
        for h in J.hours[len(have):len(have) + 8]:
            if not os.path.exists(f"{J.dir}/nh/{h}.npz" if feeds.SOUTH else f"{J.dir}/d/us{h}.npz"): break
            H.append(h)
        over = os.path.exists(f"{J.dir}/d/us.done")
        if not H:
            if over: break
            time.sleep(10); continue
        with Pool(procs, fresh) as P: ok = P.map(one, H, chunksize=1)
        good = H[:ok.index(None)] if None in ok else H
        if not good:
            bad += 1
            if bad > 4: break
            time.sleep(20); continue
        totals(good); have += good; d = draw(have, procs); print(f"{HALF} hemisphere to hour {have[-1]}, {time.time() - t:.0f} s", flush=True)
        if st and not publish(st, d, have): break
    if J.stage == "full" and not feeds.SOUTH and len(have) == len(J.hours): import subprocess; subprocess.run([sys.executable, "-u", os.path.abspath(__file__), *sys.argv[1:]], env={**os.environ, "CWX_HALF": "s", "HEMI_PROCS": "3"})
if __name__ == "__main__": main()
