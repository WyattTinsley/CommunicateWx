"""Makes our AI model's run and puts it online for site/aimodel.html (R2 aimodel/live.json and aimodel/h/).
Started by .github/workflows/aimodel.yml.

A run only ever uses data from its own run time, nothing older. Each 00/06/12/18Z run goes out three times:
  live   hour by hour while the GFS and NOAA's AI GFS come out (3.5 to 5.2 hours after the run time)
  first  adds the Euro AI, about 5 h 50 min after the run time
  full   adds the GFS and Euro AI ensembles, and at 00Z and 12Z the Euro and its ensemble (the Euro's 06Z and 18Z runs
         stop at hour 144 and their ensemble isn't used). This is the one with ensemble maps.

python run.py [live|first|full] [YYYYMMDDHH] [test/ folder prefix]"""
import os, sys, json, time, numpy as np
from datetime import datetime, timedelta, timezone
import multiprocessing; from multiprocessing import Pool
multiprocessing.set_start_method("fork"); os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from feeds import *
from model import blend, bias, pmm
WT = np.cos(np.deg2rad(LAT))[:, None]; STAGES = ("live", "first", "full"); FMOD = ("gfs", "ifs", "aifs")
now = lambda: datetime.now(timezone.utc).replace(tzinfo=None)

class Job:
    def __init__(s, stage, run):
        s.stage, s.run = stage, run; big = run.hour in (0, 12); s.hours = list(range(6, 385, 6)); s.fam = () if stage != "full" else (0, 1, 2) if big else (0, 2)
        s.last = {"live": {"gfs": 384, "aigfs": 384}, "first": {"gfs": 384, "aifs": 360}, "full": {"gfs": 360, "aifs": 360, "ifs": 360 if big else 144}}[stage]      # each model's last hour
        s.dir = os.environ.get("BLEND_DIR") or f"/tmp/aimodel/{run:%Y%m%d%H}-{stage}"
        for q in ("d", "out"): os.makedirs(f"{s.dir}/{q}", exist_ok=True)
    def missing(s):
        """What isn't out yet, by each model's last hour."""
        E = {0: [gefs_url(s.run, 384, n) + x for n in (1, 15, 30) for x in (".idx", "")], 1: [ec_url(s.run, 360, "ifs", "ef") + x for x in (".index", ".grib2")], 2: [ec_url(s.run, 360, "aifs-ens", "pf") + x for x in (".index", ".grib2")]}
        return [m for m, h in s.last.items() if not out(s.run, h, m)] + [("GEFS", "Euro ensemble", "Euro AI ensemble")[f] for f in s.fam if not there(E[f])]
    def single(s, h):
        z = np.load(f"{s.dir}/d/det{h}.npz"); R = {}
        for q in z.files: m, k = q.split("_"); R.setdefault(m, {})[k] = z[q]
        return R
    def ens(s, h):
        e = np.load(f"{s.dir}/d/ens{h}.npz"); o = {k: unpack(k, e[k]) for k in KEYS}; o["t2"] += np.stack([bias(m, (s.run + timedelta(hours=h)).hour) for m in FMOD])[FAM]; return o, e["ok"]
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
                if o["ok"][want].mean() < (.95 if k > 3 else 1): raise IOError(f"ensemble {h}: {o['ok'].sum()} of {want.sum()} members")
                np.savez(f.format("ens"), **o)
            return
        except Exception as e: print("retry", h, type(e).__name__, str(e)[:120], flush=True); time.sleep(20 * (k + 1))
    raise RuntimeError(f"hour {h} couldn't be read")

def estimate(h):
    """The best estimate, and how far every member is from it and the ensemble means."""
    B = blend(J.single(h), h, J.run + timedelta(hours=h))
    if not J.fam: return h, B, None
    o, ok = J.ens(h); D = 0
    for k in ("msl", "z5"):
        t = np.mean([B[k]] + [o[k][(FAM == f) & ok].mean(0) for f in J.fam if f], 0); r = ((o[k] - t) ** 2 * WT).mean((1, 2)) ** .5; D = D + r / r[ok].mean() / (1 if h <= 240 else 2)
    return h, B, np.where(ok, D, 1e6)

def follow(h, who):
    """The single forecast our run follows: a model's name, or an ensemble member's number."""
    if not isinstance(who, str): o, ok = J.ens(h); assert ok[who], f"member {who} missing at {h}"; return {k: o[k][who] for k in KEYS}
    o = dict(J.single(h)[who]); o["t2"] = o["t2"] + bias(who, (J.run + timedelta(hours=h)).hour); return o

def ease(a, x, y):
    r = {k: (a * x[k] + (1 - a) * y[k]).astype("f4") for k in KEYS}
    if 0 < a < 1: r["pr"] = pmm(r["pr"], [y["pr"], x["pr"], y["pr"]])
    return r

def build(P, H):
    """{hour: fields} of the main run for hours H. The blend to hour 72, easing onto one single forecast by 168 so storms
    stay sharp. The Euro models stop at 360, so with those it eases onto a GFS one from 336."""
    end = 384 if J.stage == "live" else 360; E = P.map(estimate, [h for h in H if h <= end], chunksize=1); B = {h: b for h, b, _ in E}
    who = int(np.argmin(sum(d for *_, d in E))) if J.fam else "aigfs" if J.stage == "live" else "aifs"
    R = {h: ease(float(np.clip((168 - h) / 96, 0, 1)), B[h], follow(h, who)) for h in B}
    if J.stage == "live": return R, who, who
    raw = {h: R[h] for h in range(330, 361, 6)}; tail = "gfs"
    if J.fam:
        D = 0
        for h in J.hours[-10:]:
            o, ok = J.ens(h); D = D + np.where(ok[100:], 0, 1e6)
            for k in ("msl", "z5") if h <= 360 else (): r = ((o[k][100:] - raw[h][k]) ** 2 * WT).mean((1, 2)) ** .5; D = D + r / r.mean()
        tail = 100 + int(np.argmin(D))
    for h in range(336, 361, 6): R[h] = ease((366 - h) / 36, raw[h], follow(h, tail))
    for h in range(366, 385, 6): R[h] = follow(h, tail)
    return R, who, tail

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

KEEP = 3                                                       # runs kept online
def publish(st, new):
    """Uploads the new maps, then points the page at them (live.json), then deletes what nobody can open any more."""
    from concurrent.futures import ThreadPoolExecutor
    online = lambda: {e["id"]: e for e in json.loads(st.get("live.json") or b'{"models":[]}')["models"]}; L = online(); cur = L.get("cwxai"); mine = (new[0]["tag"], STAGES.index(J.stage))
    if cur and cur["tag"] > mine[0]:                           # a full version can finish after the next run's first maps: it goes in behind them
        if J.stage == "full": print("a newer run is online, this one goes in behind it", flush=True)
        else: print("something newer is online already", flush=True); return False
    elif cur and (cur["tag"], STAGES.index(cur["stage"])) > mine: print("something newer is online already", flush=True); return False
    root = f"{J.dir}/out"; F = [os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs if f.endswith(".pk")]
    def up(f): st.put(f, open(f"{root}/{f}", "rb").read(), "application/octet-stream", "public, max-age=31536000, immutable"); os.remove(f"{root}/{f}")
    with ThreadPoolExecutor(8) as X: list(X.map(up, F))
    L = online(); cur = L.get("cwxai")                         # again: the upload takes a while and another version may have gone online meanwhile
    if cur and cur["tag"] == mine[0] and STAGES.index(cur["stage"]) > mine[1]: print("something newer went online", flush=True); return False
    base = f"{os.environ.get('R2_PUBLIC_URL', 'https://maps.communicatewx.com')}/{st.p[:-1]}"; gone = []
    for e in new:
        k = f"h/{e['id']}/{e['tag']}/"; body = open(f"{root}/{k}index.json", "rb").read(); st.put(k + "index.json", body, cache="public, max-age=60"); live = {v[0] for v in json.loads(body)["h"].values()}
        if e["nh"] == e["all_n"]: gone += [x for x in st.keys(k) if x.endswith(".pk") and x[len(k):-3] not in live]
        old = L.get(e["id"]); e["base"] = base; brief = lambda x: {q: x.get(q) for q in ("tag", "run", "init", "v", "nh", "base")}
        if old and old["tag"] > e["tag"]: old["prev"] = sorted([p for p in old.get("prev", []) if p["tag"] != e["tag"]] + [brief(e)], key=lambda p: p["tag"], reverse=True)[:KEEP - 1]; continue
        back = [brief(old)] + old.get("prev", []) if old else []
        e["prev"] = [p for p in back if p["tag"] != e["tag"]][:KEEP - 1]; L[e["id"]] = e
    st.put("live.json", json.dumps({"generated": f"{now():%Y-%m-%dT%H:%M:%SZ}", "models": [L[i] for i in ("cwxai", "cwxaiens") if i in L]}, separators=(",", ":")))
    used = {(i, x["tag"]) for i, e in L.items() for x in [e] + e["prev"]}; top = max(t for _, t in used)      # a newer run may be uploading its first maps right now: leave those
    st.drop(gone + [k for k in st.keys("h/") if tuple(k.split("/")[1:3]) not in used and k.split("/")[2] <= top])
    print(f"{now():%H:%M:%S}Z online: {new[0]['tag']} {J.stage}, {new[0]['nh']} of {new[0]['all_n']} hours", flush=True); return True

AGE = {"live": 3.0, "first": 5.2, "full": 6.3}                 # hours after the run time a version is worth waiting for (00Z and 12Z full: 7.8)
def pick(st, stage, run):
    """The newest version that's due and not online yet."""
    if stage and run: return stage, run
    E = next((e for e in json.loads((st and st.get("live.json")) or b'{"models":[]}')["models"] if e["id"] == "cwxai"), None); t = now(); c = t.replace(minute=0, second=0, microsecond=0); c -= timedelta(hours=c.hour % 6)
    for r in (c, c - timedelta(hours=6), c - timedelta(hours=12)):
        have = -1 if not E or E["tag"] < f"{r:%Y%m%d%H}" else 9 if E["tag"] > f"{r:%Y%m%d%H}" else STAGES.index(E["stage"]) - (E["nh"] < E["all_n"])
        due = [q for i, q in enumerate(STAGES) if i > have and (t - r).total_seconds() / 3600 >= (7.8 if q == "full" and r.hour in (0, 12) else AGE[q]) and (not stage or q == stage)]
        if due: return due[-1], r
    return None, None

def main():
    global J
    a = sys.argv[1:] + ["", "", ""]; run = datetime.strptime(a[1], "%Y%m%d%H") if a[1] else None; st = Store(a[2]) if os.environ.get("R2_ENDPOINT") else None
    stage, run = pick(st, a[0], run)
    if not stage: print("nothing due"); return
    J = Job(stage, run); print("making", stage, run, flush=True); import maps, score, more; maps.J = more.J = J; t = time.time()
    if stage == "live": R = live(st, maps, time.time() + 190 * 60)
    else:
        while m := J.missing():
            if time.time() - t > 100 * 60: raise SystemExit(f"still not out after 100 minutes: {m}")
            print(f"{now():%H:%M}Z waiting for", m, flush=True); time.sleep(60)
        t = time.time()
        with Pool(4, fresh) as P: P.map(read, J.hours, chunksize=1); P.map(more.read, [(h, m) for h in J.hours for m, e in J.last.items() if h <= e], chunksize=1)
        print("read", round(time.time() - t), "s", flush=True)
        with Pool(4) as P: R, who, tail = build(P, J.hours)
        print("built", round(time.time() - t), "s, follows", maps.who(who), "then", maps.who(tail), flush=True)
        with Pool(4, fresh) as P:
            P.map(more.read, [(h, who) for h in J.hours if 72 < h <= 360 and who not in J.last] + [(h, tail) for h in J.hours if h >= 336], chunksize=1)
            P.map(more.combine, [(h, who, tail, R[h]["t2"], 360) for h in J.hours])
        print("extra maps read", round(time.time() - t), "s", flush=True); maps.R = R; maps.totals(); new = [maps.make(maps.Run, J.hours)]; print("run drawn", round(time.time() - t), "s", flush=True)
        if J.fam: maps.member_totals(); new.append(maps.make(maps.Ens, J.hours)); print("ensemble drawn", round(time.time() - t), "s", flush=True)
        for e in new: e.update(follows=maps.who(who), tail=maps.who(tail))
        json.dump(new, open(f"{J.dir}/new.json", "w"))
        if st: publish(st, new)
    if st and len(R) == len(J.hours): st.put(f"score/{run:%Y%m%d%H}-{stage}.npz", score.pack(J, R), "application/octet-stream"); score.update(st)
    print("done in", round(time.time() - t), "s", flush=True)

def live(st, maps, end):
    """Draws the hours as the GFS and AI GFS post them, a few at a time, and puts each batch online."""
    import more
    R = {}; bad = 0
    while len(R) < len(J.hours) and time.time() < end:
        H = []
        for h in J.hours[len(R):len(R) + 4]:                   # in order: the totals need every hour before
            if not all(out(J.run, h, m) for m in J.last): break
            H.append(h)
        if not H: time.sleep(30); continue
        try:
            with Pool(2, fresh) as P: P.map(read, H, chunksize=1); P.map(more.read, [(h, m) for h in H for m in J.last], chunksize=1)
            with Pool(4) as P: r, who, _ = build(P, H)
            with Pool(4) as P: P.map(more.combine, [(h, who, who, r[h]["t2"], 384) for h in H])
            Q = {**R, **r}; maps.R = Q; maps.totals(); e = maps.make(maps.Run, list(Q)); e.update(follows=maps.who(who), tail=maps.who(who))
            if st and not publish(st, [e]): break
        except Exception as x:                                 # one bad batch is made again, not the end of the run
            bad += 1; print("batch failed", bad, type(x).__name__, str(x)[:200], flush=True)
            if bad > 5: raise
            time.sleep(20); continue
        R = Q
        json.dump([e], open(f"{J.dir}/new.json", "w")); print(f"{now():%H:%M:%S}Z drawn to hour {H[-1]}", flush=True)
    if len(R) < len(J.hours): print("stopped at", len(R), "hours", flush=True)
    return R
if __name__ == "__main__": main()
