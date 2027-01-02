"""Makes our AI model's run and puts it online for site/aimodel.html (R2 aimodel/live.json and aimodel/h/).
Started by .github/workflows/aimodel.yml.

A run only ever uses data from its own run time, nothing older. Since Dec 31, 2026 (Wyatt's ask) each 00/06/12/18Z run is made once
(since Jan 1, 2027 early maps first, see below): "full", about 6.5 hours after the run time, when the GFS, the Euro AI, both their ensembles, HRRR, RRFS, REFS,
AICON and the Canadian model are all in. It has the 16-day run and the ensemble maps. The Euro itself comes up to 1.3 hours later and
added 0.02 F to day 5 and up to 0.07 F after in the test, so it isn't waited for. While solo.TRIAL is on, the 16-day maps come from "trial":
hour by hour with the GFS and AI GFS, the short range in its first 84 hours. "full" then replaces them once and makes the ensemble, the towns and the grades. The older versions can still be made by name, for tests:
  early  AICON with the HRRR    live  hour by hour with the GFS and AI GFS    first  GFS and Euro AI, no ensembles

python run.py [early|live|first|full] [YYYYMMDDHH] [test/ folder prefix]"""
import os, sys, json, signal, time, numpy as np
from datetime import datetime, timedelta, timezone
import multiprocessing; from multiprocessing import Pool
multiprocessing.set_start_method("fork", force=True); os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from feeds import *
import aicon, air, extra, icenet, lock, model, more, networks, onward, ptype, rainnet, recent, second, solo, towns
from model import blend, bias, kind, pmm, sm
WT = np.cos(np.deg2rad(LAT))[:, None]; STAGES = ("early", "live", "trial", "first", "full"); FMOD = ("gfs", "ifs", "aifs")
now = lambda: datetime.now(timezone.utc).replace(tzinfo=None)

WIDE = {"t2": ((36, 72, 96, 120), (1.4, 1.2, 1.2, 1)), "t85": ((168, 200), (.85, 1)), "msl": ((96, 144, 200), (.7, .85, 1))}; WIDE["z5"] = WIDE["msl"]
def gather(x, ok, best, h, k):
    """The ensembles' members around one middle: our best estimate and the Euro AI ensemble's average (3 to 1 at 2 m, half and half above; only the latter from hour 336). Each
    family's own average is taken off first, because the GFS ensemble's is well off the others. Then the spread it really needs (WIDE): more at 2 m to day 4, less at 500 mb
    to day 7. Chances' error (CRPS), 5 past runs and 2 left out: 2 m 3 to 6 and 2 to 5% smaller to day 10, 500 mb 3 to 29% to day 7. PROJECT_NOTES.md, "The members' middle"."""
    F = [(FAM == f) & ok for f in (0, 1, 2)]; ai = x[F[2] if F[2].any() else ok].mean(0); w = float(np.interp(h, (312, 336), (.75 if k == "t2" else .5, 0))); c = w * best + (1 - w) * ai; a = float(np.interp(h, *WIDE[k]))
    for q in F:
        if q.any(): x[q] = c + a * (x[q] - x[q].mean(0))

DROP = np.array([0, .01, .04, .1, .25, .5, 1, 2, 10]) * 25.4, (.2, .2, .45, .8, 1.05, 1.15, 1.15, 1.1, 1)      # mm in 6 hours, and what's left of it
FLAKE = np.array([.01, .02, .03, .05, .1]) * 25.4, (0, .3, .6, .9, 1)                                            # the same for snow, in water
def drops(p, t2, t85):
    """Members' rain: less drizzle, a little more heavy rain, the same water in all. Snow: no dusting under a tenth of an inch, which airports don't measure. Before, 0.01 in of rain
    came on 40% of the chances where 27% was measured, and a dusting twice as often as measured. Runs left out: a day's rain chances 0 to 10% closer, snow 3 to 7%."""
    return (p * np.where(kind(t2, t85)[0], np.interp(p, *FLAKE), np.interp(p, *DROP))).astype("f4")
class Job:
    def __init__(s, stage, run):
        s.stage, s.run = stage, run; big = run.hour in (0, 12); s.hours = s.whole = list(range(6, 385, 6)); s.fam = (0, 2) if stage == "full" else ()
        s.last = {"early": {"aicon": 180 if big else 120}, "live": {"gfs": 384, "aigfs": 384}, "trial": {"gfs": 384, "aigfs": 384}, "first": {"gfs": 384, "aifs": 360}, "full": {"gfs": 384, "aifs": 360}}[stage]      # each model's last hour
        if stage == "early": s.hours = [h for h in s.hours if h <= s.last["aicon"]]
        s.quick = stage in ("live", "trial"); s.dir = os.environ.get("BLEND_DIR") or f"/tmp/aimodel/{run:%Y%m%d%H}-{stage}"
        for q in ("d", "out"): os.makedirs(f"{s.dir}/{q}", exist_ok=True)
    def missing(s):
        """What isn't out yet, by each model's last hour."""
        E = {0: [gefs_url(s.run, 384, n) + x for n in (1, 15, 30) for x in (".idx", "")], 1: [ec_url(s.run, 360, "ifs", "ef") + x for x in (".index", ".grib2")], 2: [ec_url(s.run, 360, "aifs-ens", "pf") + x for x in (".index", ".grib2")]}
        m = [m for m, h in s.last.items() if not out(s.run, h, m)] + [("GEFS", "Euro ensemble", "Euro AI ensemble")[f] for f in s.fam if not there(E[f])]
        if m or 2 not in s.fam: return m
        from concurrent.futures import ThreadPoolExecutor            # hour 360 can land before hour 60 (Dec 31, 2026): look at every hour
        with ThreadPoolExecutor(8) as X: late = [h for h, ok in zip(s.hours, X.map(lambda h: h > 360 or there([u.replace("-360h-", f"-{h}h-") for u in E[2]]), s.hours)) if not ok]
        if late: print("Euro AI ensemble: hours not out yet:", late, flush=True)
        return ["Euro AI ensemble"] if late else []
    def single(s, h):
        z = np.load(f"{s.dir}/d/det{h}.npz"); R = {}
        for q in z.files: m, k = q.split("_"); R.setdefault(m, {})[k] = z[q]
        return R
    best = None                                                # the finished best estimate: what the members gather around from then on
    def ens(s, h):
        e = np.load(f"{s.dir}/d/ens{h}.npz"); o = {k: unpack(k, e[k]) for k in KEYS}; o["t2"] += np.stack([bias(m, (s.run + timedelta(hours=h)).hour) for m in FMOD])[FAM]
        if s.best is not None and h in s.best:
            for k in ("t2", "t85", "msl", "z5"): gather(o[k], e["ok"], s.best[h][k], h, k)
            o["pr"] = drops(o["pr"], o["t2"], o["t85"])
        return o, e["ok"]
J = None

def read(h):
    """Download one hour. Tried a few times, because a file can still be landing."""
    f = f"{J.dir}/d/{{}}{h}.npz"; M = [m for m, last in J.last.items() if h <= last]
    for k in range(6):
        try:
            if M and not os.path.exists(f.format("det")):
                R = {f"{m}_{q}": a for m in M for q, a in single(J.run, h, m).items()}; np.savez(f.format("det"), **R)
            if J.fam and not os.path.exists(f.format("ens")):
                fam = J.fam if h <= 360 else (0,); o = members(J.run, h, fam); want = np.isin(FAM, fam)
                if o["ok"][want].mean() < (.95 if k > 3 else 1) and not (k == 5 and o["ok"].sum() >= 25): raise IOError(f"ensemble {h}: {o['ok'].sum()} of {want.sum()} members")
                np.savez(f.format("ens"), **o)
            return
        except Exception as e: print("retry", h, type(e).__name__, str(e)[:120], flush=True); time.sleep(20 * (k + 1))
    raise RuntimeError(f"hour {h} couldn't be read")

def everyone(o, ok, h):
    """The ensembles' average (GFS members count half; the Euro ones stop at 360, so they fade out from 336)."""
    f = float(np.clip((366 - h) / 36, 0, 1)); W = {0: .5 + .5 * (1 - f), 1: f, 2: f}; W = {q: w for q, w in W.items() if w > 0 and ((FAM == q) & ok).any()}; n = sum(W.values())
    return {k: sum(w * o[k][(FAM == q) & ok].mean(0) for q, w in W.items()) / n for k in KEYS}
def lively(a, M):
    """An average is flatter than any single forecast. Give highs and lows half of the members' own strength back."""
    d = a - sm(a, 61); s = np.mean([(m - sm(m, 61)).std() for m in M]); return a + d * (float(np.clip((s / max(d.std(), 1e-6)) ** .5, 1, 1.5)) - 1)
def estimate(h):
    """Our run at one hour. Every hour is the best estimate from everything that's there: the trained blend, and with the
    ensembles their average more and more with time. Precipitation keeps the amounts of single forecasts, so storms aren't washed out."""
    v = J.run + timedelta(hours=h); S = J.single(h); G = None
    if h > 336 and not J.quick:                                                # the Euro and Euro AI stop at 360: ease onto the GFS
        G = blend({"gfs": S["gfs"], **({"aigfs": S["aigfs"]} if "aigfs" in S else {})}, h, v)
    B = blend(S, h, v, extra.saved(h), extra.now(), air.saved(h)) if h <= 360 or J.quick else G      # the version with only the GFS and AI GFS has both to the end
    if G and h <= 360: a = (366 - h) / 36; B = {k: a * B[k] + (1 - a) * G[k] for k in KEYS}; B["pr"] = pmm(B["pr"], [S[m]["pr"] for m in S])
    if J.fam:
        o, ok = J.ens(h); A = everyone(o, ok, h); B = second.apply(B, h, v, second.spread(o, ok, v), (E := extra.saved(h)).get("refs"), S, E); net = B.get("net"); mine = B["pr"]; w = .8 * min(h / 336, 1); n = float(np.clip((h - second.LAST) / 96, 0, 1)); x = w * (.5 + .5 * n); C = {k: (1 - y) * B[k] + y * A[k] for k in KEYS for y in [x if k in ("t2", "pr") else w]}; M = np.flatnonzero(ok)[::7]
        for k in ("msl", "z5"): C[k] = lively(C[k], o[k][M]) if h > 72 else C[k]
        e = x + (.5 + .3 * n - x) * min(2 * n, 1); q = lambda a: a / max(float(a.mean()), 1e-6); p = (1 - e) * q(B["pr"]) + e * q(A["pr"]); g = .5 * float(np.clip((h - 120) / 120, 0, 1))      # late in the run the heaviest amounts are toned down: nobody knows them that well
        C["pr"] = (1 - g) * pmm(p, o["pr"][M]) + g * p * float(o["pr"][M].mean()) if h > 48 else B["pr"]; B = C
    if J.stage == "trial" and (A := more.saved(h, "ag")): B = model.joined(B, S, A, h, v, more.saved(h, "icon"), aicon.last(J.run), more.saved(h, "canada"))
    if h > 48 and "gfs" in S: B["pr"] = model.alive(B["pr"], S["ifs" if "ifs" in S else "gfs"]["pr"], [a["pr"] for a in S.values()])
    if J.fam and net is not None: B["pr"] = net * mine + (1 - net) * B["pr"]      # to hour 60 the rain network has the last word on where and how much
    if J.fam:                                                  # pressure, 500 mb height and 850 mb temperature: weights by lead time (more.upper)
        try: B.update(more.upper(h, S, {n: o[k][50:100][ok[50:100]].mean(0) for n, k in (("msl", "msl"), ("z500", "z5"), ("t850", "t85"))} if ok[50:100].sum() > 40 else {}))
        except Exception as e: print("pressure and upper air stay the old mix:", h, type(e).__name__, str(e)[:100], flush=True)
    if J.stage == "full": B = neighbors(B, h)
    B["t2"] = B["t2"] + recent.gap(v, h); return h, {k: B[k].astype("f4") for k in KEYS}
def neighbors(B, h):
    """The full version's best estimate with Germany's ICON and the Canadian model mixed in. ICON alone in the 2 m temperature (20%, to day 7): 4% smaller misses on day 1,
    2 to 3% on days 2 to 5, 25 past runs. With the Canadian model there (00Z and 12Z) 15% of each in the four main fields from day 3, out again by day 7: on day 5 3 to 7% smaller
    misses on 9 past runs of the whole recipe; on day 7 no gain."""
    I, C = more.saved(h, "icon"), more.saved(h, "canada"); i = float(np.clip((aicon.last(J.run) + 6 - h) / 30, 0, 1)) if I else 0; x = float(np.clip((168 - h) / 30, 0, 1)) if C and I and 72 <= h <= 168 else 0; o = dict(B)
    for k, n in (("t2", "t2"), ("msl", "msl"), ("z5", "z500"), ("t85", "t850")):
        c = .15 * x; a = (1 - x) * (.2 * i if k == "t2" else 0) + c * min(i, 1)
        if a or c: o[k] = (1 - a - c) * B[k] + (a * I[n] if a else 0) + (c * C[n] if c else 0)
    return o
def build(P, H): return dict(P.map(estimate, H, chunksize=1))

class Store:
    def __init__(s, prefix):
        import boto3; from botocore.config import Config
        s.b = os.environ["R2_BUCKET"]; s.p = prefix + "aimodel/"
        s.c = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], region_name="auto", config=Config(max_pool_connections=16, retries={"max_attempts": 6}, request_checksum_calculation="when_required", response_checksum_validation="when_required"))
    def get(s, k):
        try: return s.c.get_object(Bucket=s.b, Key=s.p + k)["Body"].read()
        except s.c.exceptions.NoSuchKey: return None
    def put(s, k, body, ctype="application/json", cache="no-store"): s.c.put_object(Bucket=s.b, Key=s.p + k, Body=body, ContentType=ctype, CacheControl=cache)
    def keys(s, q=""): return [o["Key"][len(s.p):] for page in s.c.get_paginator("list_objects_v2").paginate(Bucket=s.b, Prefix=s.p + q) for o in page.get("Contents", [])]
    def drop(s, K):
        for i in range(0, len(K), 900): s.c.delete_objects(Bucket=s.b, Delete={"Objects": [{"Key": s.p + k} for k in K[i:i + 900]], "Quiet": True})

NH = None                                                      # hemi.py, making the rest of the hemisphere beside this program
def around(maps, H, prefix=""):
    """Leaves our finished hours for hemi.py, which draws the whole northern hemisphere around them at low priority."""
    global NH
    try:
        for h in H:
            f = f"{J.dir}/d/us{h}.npz"
            if not os.path.exists(f): np.savez(f + ".part.npz", **{k: v.values[::2, ::2].astype("f4") for k, v in maps.Run.load(J.run, h, set(maps.Run.fields)).items()}); os.replace(f + ".part.npz", f)
        if NH is None: import subprocess; NH = subprocess.Popen(["nice", "-n", "15", sys.executable, "-u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hemi.py"), J.stage, f"{J.run:%Y%m%d%H}", prefix])
    except Exception as e: print("no hemisphere:", type(e).__name__, str(e)[:150], flush=True)
def around_done(minutes=25):
    """The last thing a run does: let the hemisphere finish."""
    if NH is None: return
    open(f"{J.dir}/d/us.done", "w").close()
    try: NH.wait(minutes * 60)
    except Exception: NH.kill(); print("the hemisphere took too long", flush=True)

KEEP = 3                                                       # runs kept online
def publish(st, new):
    """Uploads the new maps, then points the page at them (live.json), then deletes what nobody can open any more."""
    from concurrent.futures import ThreadPoolExecutor
    online = lambda: {e["id"]: e for e in json.loads(st.get("live.json") or b'{"models":[]}')["models"]}; L = online(); cur = L.get(new[0]["id"]); mine = (new[0]["tag"], STAGES.index(J.stage))
    if cur and cur["tag"] > mine[0]:                           # a full version can finish after the next run's first maps: it goes in behind them
        if J.stage == "full": print("a newer run is online, this one goes in behind it", flush=True)
        else: print("something newer is online already", flush=True); return False
    elif cur and cur["tag"] == mine[0] and J.quick and (cur["stage"] == "early" and new[0]["nh"] <= cur["nh"] or cur["stage"] == J.stage and new[0]["nh"] < cur["nh"]):      # live: GitHub lost the machine and began again (Dec 30 2026, 05:09Z: back from 60 hours to 8)
        print("what's online still reaches further", flush=True); return True
    elif cur and (cur["tag"], STAGES.index(cur["stage"])) > mine: print("something newer is online already", flush=True); return False
    root = f"{J.dir}/out"; F = [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs if f.endswith(".pk")]
    def up(f): st.put(lock.place(st, f, f.split("/")[1]), open(f"{root}/{f}", "rb").read(), "application/octet-stream", "public, max-age=31536000, immutable"); os.remove(f"{root}/{f}")
    with ThreadPoolExecutor(8) as X: list(X.map(up, F))
    L = online(); cur = L.get(new[0]["id"])                    # again: the upload takes a while and another version may have gone online meanwhile
    if cur and cur["tag"] == mine[0] and STAGES.index(cur["stage"]) > mine[1]: print("something newer went online", flush=True); return False
    base = f"{os.environ.get('R2_PUBLIC_URL', 'https://maps.communicatewx.com')}/{st.p[:-1]}"; gone = []
    for e in new:
        k = f"h/{e['id']}/{e['tag']}/"; body = open(f"{root}/{k}index.json", "rb").read(); st.put(k + "index.json", lock.index(body, e["id"]), cache="public, max-age=60")
        if e["nh"] == e["all_n"]: gone += lock.old(st, k, body)
        old = L.get(e["id"]); e["base"] = base; e["locked"] = lock.free(e["id"]); towns.carry(e, old); brief = lambda x: {q: x.get(q) for q in ("tag", "run", "init", "v", "nh", "base", "wn") if q != "wn" or x.get(q)}
        if old and old["tag"] > e["tag"]: old["prev"] = sorted([p for p in old.get("prev", []) if p["tag"] != e["tag"]] + [brief(e)], key=lambda p: p["tag"], reverse=True)[:KEEP - 1]; continue
        back = [brief(old)] + old.get("prev", []) if old else []
        e["prev"] = [p for p in back if p["tag"] != e["tag"]][:KEEP - 1]; L[e["id"]] = e
    st.put("live.json", json.dumps({"generated": f"{now():%Y-%m-%dT%H:%M:%SZ}", "models": [L[i] for i in ("cwxai", "cwxaiens") if i in L]}, separators=(",", ":")))
    used = {(i, x["tag"]) for i, e in L.items() for x in [e] + e["prev"]}; top = f"{datetime.strptime(max(t for _, t in used), '%Y%m%d%H') - timedelta(hours=12):%Y%m%d%H}"      # another version of a recent run may be uploading its maps right now: leave those
    st.drop(gone + [k for k in st.keys("h/") if tuple(k.split("/")[1:3]) not in used and k.split("/")[2] < top])
    print(f"{now():%H:%M:%S}Z online: {new[0]['tag']} {J.stage}, {new[0]['nh']} of {new[0]['all_n']} hours", flush=True); return True

AGE = {"full": 6.3, "trial": 3.4}                                          # hours after the run time a version is worth waiting for. The others are only made when asked for by name (tests)
def pick(st, stage, run):
    """The newest version that's due and not online yet."""
    if stage and run: return stage, run
    stage = stage or "full"
    L = {e["id"]: e for e in json.loads((st and st.get("live.json")) or b'{"models":[]}')["models"]}; E = L.get("cwxai"); t = now(); c = t.replace(minute=0, second=0, microsecond=0); c -= timedelta(hours=c.hour % 6)
    for r in (c, c - timedelta(hours=6), c - timedelta(hours=12)):
        have = -1 if not E or E["tag"] < f"{r:%Y%m%d%H}" else 9 if E["tag"] > f"{r:%Y%m%d%H}" else STAGES.index(E["stage"]) - (E["stage"] != "early" and E["nh"] < E["all_n"])
        if stage == "trial" and not (solo.TRIAL and f"{r:%Y%m%d%H}" >= solo.FIRST): continue
        if stage == "full" and E and E["stage"] == "trial": have = 9 if L.get("cwxaiens", {}).get("tag", "") >= f"{r:%Y%m%d%H}" else -1      # its maps are the trial's: the ensemble tells if it was made
        due = [q for i, q in enumerate(STAGES) if i > have and (t - r).total_seconds() / 3600 >= AGE.get(q, 99) and (not stage or q == stage)]
        if due: return due[-1], r
    return None, None

def helper(h): return there([mean_url(J.run, h, q) + ".idx" for q in ("sfc", "pres")])      # NOAA's AI ensemble's average: about 4 h 6 min after the run time for hour 120, 4 h 31 min for 384
def canada(h): import maps; return J.run.hour in (0, 12) and 60 < h < 222 and bool(maps.models.GDPS.ready(J.run, h))
def beside(P, H, far=()):
    """Everything that makes the run better but must not hold it up: the extra models, precipitation type, the other maps' fields."""
    A = [P.map_async(extra.world, far, chunksize=1), P.map_async(ptype.read, H, chunksize=1), P.map_async(extra.read, [(h, m) for h in H for m in extra.LAST if m != "aicon"], chunksize=1), P.map_async(more.read, [(h, m) for h in H for m, e in J.last.items() if h <= e] + ([(h, m) for h in H for m, e in (("gem", 384), ("ae", 360)) if h <= e] if J.fam else []) + [(h, "ag") for h in H if J.stage == "trial" and h > 60 and helper(h)] + [(h, "icon") for h in H if (J.stage == "full" or J.stage == "trial" and h > 60) and h <= aicon.last(J.run)] + [(h, "canada") for h in H if J.stage == "trial" and canada(h)], chunksize=1), P.map_async(air.read, [(h, m) for h in H for m in air.wanted(J.stage)], chunksize=1), P.map_async(second.read, H if J.stage == "full" else [], chunksize=1), P.map_async(extra.read, [(h, "aicon") for h in H], chunksize=1)]; b = time.time(); end = b + 1200      # Germany's last: its server can be slow
    try:
        for n, x in zip(("world", "types", "extra models", "other maps", "wind, clouds and ground", "ensemble wind", "AICON"), A): x.get(timeout=max(1, end - time.time())); len(H) > 8 and print(f"  {n} read {time.time() - b:.0f} s", flush=True)
    except multiprocessing.TimeoutError: print("some extras took too long, going on without them", flush=True)

def main():
    global J
    a = sys.argv[1:] + ["", "", ""]; run = datetime.strptime(a[1], "%Y%m%d%H") if a[1] else None; st = Store(a[2]) if os.environ.get("R2_ENDPOINT") else None
    stage, run = pick(st, a[0], run)
    if not stage: print("nothing due"); return
    lost = False; J = Job(stage, run); print("making", stage, run, flush=True); import maps, score, team; maps.J = more.J = air.J = extra.J = ptype.J = second.J = rainnet.J = icenet.J = J; solo.begin(J); t = time.time(); shown = False
    if st:
        try: import learn; learn.fresh(st, f"{J.dir}/learned")  # what it learned from its own misses since (once a month)
        except Exception as e: model.NEW = None; model.learned.cache_clear(); print("using the models in the repo:", type(e).__name__, str(e)[:100], flush=True)
    if st: recent.prepare(st, run)
    if os.environ.get("PART"): return team.help_out(st, J, int(os.environ["PART"]))
    if J.quick: icenet.fetch(); R = live(st, maps, time.time() + 190 * 60, a[2])
    else:
        while m := J.missing():
            if time.time() - t > 170 * 60:                      # ECMWF's ensemble files can be an hour late or more; a run needs about 30 of the job's 230 minutes
                if m != ["Euro AI ensemble"]: raise SystemExit(f"still not out after 170 minutes: {m}")
                J.fam = (0,); print("going on without the Euro AI ensemble", flush=True); break
            print(f"{now():%H:%M}Z waiting for", m, flush=True); time.sleep(60)
        t = time.time(); icenet.fetch()
        with Pool(4, fresh) as P:
            P.map(read, J.hours, chunksize=1); print("read", round(time.time() - t), "s", flush=True); extra.readings()
        with Pool(10, fresh) as P: beside(P, J.hours, list(extra.WORLD))
        print("extras read", round(time.time() - t), "s", flush=True)
        rainnet.fetch(); J.fam and rainnet.fetch_heavy()
        with Pool(4) as P: R = build(P, J.hours); P.map(more.combine, [(h, R[h]["t2"]) for h in J.hours])
        if "aifs" in J.last and J.hours[-1] > 360: onward.carry(J)
        if stage == "full" and st and (N := networks.load(st, run)):
            try: networks.apply(N, R); networks.winds(N, J.hours, lambda h: f"{J.dir}/d/more{h}.npz"); print("with the networks", flush=True)
            except Exception as e: print("without the networks:", type(e).__name__, str(e)[:150], flush=True)
        print("built", round(time.time() - t), "s", flush=True)
        shown = stage == "full" and by_trial(st, run)
        with Pool(4, fresh) as P: S = None if shown else solo.make(P, R, st)
        if a[2]: keep("best", R); keep("maps", S)
        solo.show(maps, S, R); shown or around(maps, J.hours, a[2]); parts = team.ask(st, J, maps.R, a[2]) if st and stage != "early" and not shown else []
        for n in range(8, len(J.hours), 8) if stage == "early" else ():      # this one is about being first: online 8 hours at a time
            e = maps.make(maps.Run, J.hours[:n], states=False); print("drawn to hour", J.hours[n - 1], round(time.time() - t), "s", flush=True)
            if st and not publish(st, [e]): break
        if parts: maps.Run.hours = J.hours; maps.draw(maps.Run, team.share(J, 0)); print("own share drawn", round(time.time() - t), "s", flush=True); print("not delivered:", team.collect(st, J, parts), flush=True)
        if shown: print("a newer run's maps are online: making the ensemble, the town files and the grades", flush=True); new, ok = [None], True; maps.models.SOURCES["cwxai"] = maps.Run; maps.Run.hours = J.hours      # towns.py reads it there
        else:
            new = [maps.make(maps.Run, J.hours, states=bool(parts))]; print("run drawn", round(time.time() - t), "s", flush=True)
            ok = not st or publish(st, new)                    # the country and its regions first, then the single states, then the ensemble
        if ok and not parts and not shown: maps.add_states(maps.Run); new = [maps.make(maps.Run, J.hours)]; print("states drawn", round(time.time() - t), "s", flush=True); ok = not st or publish(st, new)
        if J.fam and ok:
            J.best = R
            try: maps.member_totals(); new.append(maps.make(maps.Ens, J.hours)); print("ensemble drawn", round(time.time() - t), "s", flush=True); st and publish(st, new[1:])
            except Exception as e: print("ENSEMBLE MAPS FAILED, the town files go on:", type(e).__name__, str(e)[:200], flush=True); lost = True
        json.dump([e for e in new if e], open(f"{J.dir}/new.json", "w"))
    if stage == "trial":                                      # the towns, the locked forecasts and everything learned stay with the full version
        if st and len(R) == len(J.hours):
            st.put(lock.name(f"{st.p}score/{run:%Y%m%d%H}-{stage}.npz")[len(st.p):], score.pack(J, R), "application/octet-stream")
            import mapscore; mapscore.save(st, "cwxai", run, mapscore.ours16(maps, maps.R, run))
        st and len(R) == len(J.hours) and aside(a[2]); around_done(); print("done in", round(time.time() - t), "s", flush=True); return
    T = {h: {**r, "pr": solo.dried(r["pr"], J.single(h)["gfs"]["pr"], h)} for h, r in R.items()}
    if not J.quick and S: T = {h: {**r, "pr": solo.wintry(r["pr"], R[h]["pr"], S[h]["pr"], r["t2"], h)} for h, r in T.items()}
    if not J.quick: solo.show(maps, None, T)                   # towns and their grades: the best estimate
    if len(R) == len(J.whole): towns.world(st, J, T, maps, more, STAGES)
    if J.fam and len(R) == len(J.whole): towns.members(st, J, maps)
    if st and len(R) == len(J.hours):
        st.put(lock.name(f"{st.p}score/{run:%Y%m%d%H}-{stage}.npz")[len(st.p):], score.pack(J, R), "application/octet-stream"); score.update(st); recent.keep(st, run, R)
        try: import grade; M = {h: more.final(h) for h in J.hours}; grade.save(st, "cwxai", run, stage, J.hours, maps.LAT, maps.LON, lambda h: {"t": R[h]["t2"], "u": M[h].get("u10"), "v": M[h].get("v10"), "p": T[h]["pr"]})
        except Exception as e: print("not handed to the scorecard:", type(e).__name__, str(e)[:100], flush=True)
        if stage == "full" and not shown: import mapscore; solo.show(maps, S, R); mapscore.save(st, "cwxai", run, mapscore.ours16(maps, maps.R, run))      # the maps people see
    if st and J.fam and not lost and len(R) == len(J.whole):
        try: import side_ens; side_ens.whole_run(st, J, stage)
        except Exception as e: print("no extra ensemble maps:", type(e).__name__, str(e)[:200], flush=True)
    st and not shown and aside(a[2]); around_done(); lost and sys.exit("the ensemble maps are missing"); print("done in", round(time.time() - t), "s", flush=True)

def aside(prefix):
    """The maps that come after everything else (side.py). Whatever goes wrong there stays there."""
    import subprocess
    try: subprocess.run([sys.executable, "-u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "side.py"), f"{J.run:%Y%m%d%H}", J.stage, prefix], timeout=1500)
    except Exception as e: print("no side maps:", type(e).__name__, str(e)[:150], flush=True)
def by_trial(st, run):
    """Is a newer run's map set online already? Then this one's maps aren't drawn again. Otherwise they replace the fast ones (Wyatt, Jan 1 2027: the fast maps come
    out with the GFS and are updated once, when the Euro AI is in)."""
    e = next((e for e in json.loads((st and st.get("live.json")) or b'{"models":[]}')["models"] if e["id"] == "cwxai"), None)
    return bool(solo.TRIAL and e and e["tag"] > f"{run:%Y%m%d%H}")

LATEST = 5.2                                                 # hours after the run time: a short range that isn't there by then is gone on without
def keep(name, R):
    """Practice runs only: the numbers, for aimodel.yml's "numbers" download."""
    for h, v in (R or {}).items(): v and np.savez(f"{J.dir}/d/{name}{h}.npz", **v)
def live(st, maps, end, prefix=""):
    """Draws the hours as the GFS and AI GFS post them, a few at a time, and puts each batch online."""
    R = {}; bad = 0; N = solo.Near(st) if J.stage == "trial" and st else None; left = None; got = set()
    while len(R) < len(J.hours) and time.time() < end:
        H = []
        reach = N.look() if N and len(R) < solo.NEAR // 6 else 999; late = (now() - J.run).total_seconds() / 3600 > LATEST
        for h in J.hours[len(R):len(R) + (8 if N and len(R) >= 8 else 4)]:      # in order: the totals need every hour before
            if not late and (h > reach and h <= solo.NEAR or N and h > 60 and not helper(h)) or N and J.run.hour in (0, 12) and 60 < h < 222 and (now() - J.run).total_seconds() / 3600 < 4.85 and not canada(h) or not all(out(J.run, h, m) for m in J.last): break
            H.append(h)
        if not H:                                              # waiting for the short range: meanwhile fetch what the later hours need
            F = [h for h in J.hours[len(R):] if h not in got][:4] if N else []
            if len(F) == 4 and all(out(J.run, F[-1], m) for m in J.last) and helper(F[-1]):
                try:
                    with Pool(4, fresh) as P: P.map(read, F, chunksize=1); beside(P, F); print("  fetched ahead to hour", F[-1], flush=True)
                except Exception as x: print("not fetched ahead:", type(x).__name__, str(x)[:120], flush=True); time.sleep(20)
                got.update(F)
            else: time.sleep(20)
            continue
        def stuck(*_): raise TimeoutError("this batch is stuck")
        signal.signal(signal.SIGALRM, stuck); signal.alarm(1500)         # a frozen helper must never hold up the rest of the run
        try:
            with Pool(4, fresh) as P: b = time.time(); P.map(read, H, chunksize=1); c = time.time(); H[0] <= 24 and extra.readings(); beside(P, H); print(f"  hours {H[0]} to {H[-1]}: read {c - b:.0f} s, extras {time.time() - c:.0f} s", flush=True)
            with Pool(4, fresh) as P:
                r = build(P, H); P.map(more.combine, [(h, r[h]["t2"]) for h in H])
                if prefix: keep("best", r)
                if N:
                    if solo.NEAR in H and (q := N.at(solo.NEAR)): left = solo.left(r[solo.NEAR], q)
                    r = dict(P.map(solo.trial, [(h, r[h], N.at(h) if h <= solo.NEAR else {}, left) for h in H], chunksize=1))
            if prefix: keep("maps", r)
            Q = {**R, **r}
            if N: solo.show(maps, Q)
            else: maps.R = Q; maps.totals()
            e = maps.make(maps.Run, list(Q), states=False)      # the single states are half of the work: they come when the whole run is in
            if st and not publish(st, [e]): break
        except Exception as x:
            signal.alarm(0)                                    # one bad batch is made again, not the end of the run
            bad += 1; print("batch failed", bad, type(x).__name__, str(x)[:200], flush=True)
            if bad > 5: raise
            time.sleep(20); continue
        finally: signal.alarm(0)
        R = Q; around(maps, H, prefix)
        json.dump([e], open(f"{J.dir}/new.json", "w")); print(f"{now():%H:%M:%S}Z drawn to hour {H[-1]}", flush=True)
    if len(R) < len(J.hours): print("stopped at", len(R), "hours", flush=True)
    else:
        maps.add_states(maps.Run); e = maps.make(maps.Run, J.hours); print(f"{now():%H:%M:%S}Z states drawn", flush=True); st and publish(st, [e]); json.dump([e], open(f"{J.dir}/new.json", "w"))
    return R
if __name__ == "__main__": main()
