"""Fast lane: draws a model's maps for EVERY region the minute each forecast hour is out, on a few GitHub machines that
stay on for the whole run:  python scripts/lane.py MODEL INDEX COUNT   (RUN env var = ISO run time)

The normal site build draws the states and regions in batches and publishes them only when the whole batch and the site
are done, so on Dec 23 a GFS region map was 20 to 30 minutes behind NOAA. Here each machine takes every COUNT-th hour,
waits for NOAA to post it, draws it with all its processors and puts it online right away.

In storage (its own folder, so it never touches what the site build or the always-on server publish):
  lane/h/MODEL/TAG/HHH-xxxxxxxx.pk   one hour, every region and product (same format as the other hour packs)
  lane/part/MODEL/TAG/HHH.json       what is in that hour
  lane/h/MODEL/TAG/index.json        all hours so far
  lane/claim/MODEL/TAG/HHH.json      which machine is drawing that hour (only with LANE_SHARE=1)
  live/lane-MODEL.json               the model entry the site reads; live/lane-MODEL-v.json only its version
"""
import datetime as dt, hashlib, json, os, pathlib, shutil, socket, sys, threading, time
socket.setdefaulttimeout(45)                                 # a download that stops answering must fail, not hang
os.environ.setdefault("HOUR_TIMEOUT", "300")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import models, pack, r2read

ROOT = pathlib.Path(__file__).resolve().parent.parent
PREFIX = os.environ.get("LANE_PREFIX", "")                    # tests write under e.g. "ltest/" so the live site is untouched
LOCAL = os.environ.get("LANE_DIR")                            # tests without storage keys: write to this folder instead
PUBLIC = (os.environ.get("R2_PUBLIC_URL") or "https://maps.communicatewx.com").rstrip("/")
POLL = 4                                                      # seconds between "is this hour out?" checks
KEEP = int(os.environ.get("LANE_KEEP", "0"))                   # finished runs to keep besides the newest, for the Run menu (Europe: nothing else has them)
FOREVER = "public, max-age=31536000, immutable"

class Store:
    """The few storage calls the lane needs (R2, or a folder in tests)."""
    def __init__(self):
        self.c = None if LOCAL else r2read._client(); self.b = os.environ.get("R2_BUCKET")
        if not LOCAL and not self.c: raise SystemExit("lane: no storage keys")
    def put(self, key, body, ctype="application/json", cache="public, max-age=30"):
        body = body.encode() if isinstance(body, str) else body
        if LOCAL:
            p = pathlib.Path(LOCAL) / PREFIX / key; p.parent.mkdir(parents=True, exist_ok=True)
            t = p.with_name(f"{p.name}.{os.getpid()}.tmp"); t.write_bytes(body); t.replace(p); return
        for k in range(4):
            try: self.c.put_object(Bucket=self.b, Key=PREFIX + key, Body=body, ContentType=ctype, CacheControl=cache); return
            except Exception as e: print("upload retry", key, type(e).__name__, flush=True); time.sleep(2 + 4 * k)
        raise RuntimeError(f"upload failed: {key}")
    def get(self, key):
        if LOCAL:
            p = pathlib.Path(LOCAL) / PREFIX / key; return json.loads(p.read_text()) if p.exists() else None
        return r2read.get_json(PREFIX + key)
    def ls(self, prefix):
        """{key: version} of everything under prefix."""
        if LOCAL:
            r = pathlib.Path(LOCAL) / PREFIX
            return {str(p.relative_to(r)): str(p.stat().st_mtime_ns) for p in (r / prefix).rglob("*") if p.is_file() and p.suffix != ".tmp"}
        out = {}
        for page in self.c.get_paginator("list_objects_v2").paginate(Bucket=self.b, Prefix=PREFIX + prefix):
            out.update({o["Key"][len(PREFIX):]: o["ETag"] for o in page.get("Contents", [])})
        return out
    def rm(self, keys):
        if LOCAL:
            for k in keys: (pathlib.Path(LOCAL) / PREFIX / k).unlink(missing_ok=True)
            return
        for i in range(0, len(keys), 1000):
            self.c.delete_objects(Bucket=self.b, Delete={"Objects": [{"Key": PREFIX + k} for k in keys[i:i + 1000]], "Quiet": True})

def merge(parts, hours):
    """One model entry and one index out of the separate hours. In every hour's pack the frames sit in sorted key order,
    so lengths written against the sorted list of all keys (0 = not in this hour) still give the right offsets."""
    keys = sorted({k for p in parts for k in p["keys"]}); H = {}; prods = {}
    for p in sorted(parts, key=lambda p: p["f"]):
        n = dict(zip(p["keys"], p["lens"])); H[str(p["f"])] = [p["name"], [n.get(k, 0) for k in keys]]
        for q in p["entry"]["params"]: prods.setdefault(q["id"], q)
    order = {q["id"]: i for i, q in enumerate(models.PARAMS)}
    entry = dict(parts[0]["entry"], params=sorted(prods.values(), key=lambda q: order.get(q["id"], 999)))
    index = {"run": entry["run"], "tag": parts[0]["tag"], "sig": entry["sig"], "keys": keys, "h": H}
    pack.regions_from_index(entry, index)
    v = f"{index['tag']}-{len(H)}-{hashlib.md5(json.dumps(H, sort_keys=True).encode()).hexdigest()[:6]}"
    entry.update(base=f"{PUBLIC}/{PREFIX}lane", hp=True, tag=index["tag"], nh=len(H), all=list(hours), all_n=len(hours), v=v, src="lane")
    return entry, index

_PARTS = {}                                                   # key -> (version, contents): each hour's list is read once
def publish_index(store, mid, tag, hours):
    """Several machines do this at the same time. Each one looks again after writing: if an hour arrived meanwhile it
    writes once more, so whoever writes last has always seen every hour."""
    seen = None
    for _ in range(20):
        now = store.ls(f"lane/part/{mid}/{tag}/")
        if now == seen: return
        for k, ver in now.items():
            if _PARTS.get(k, (None,))[0] != ver:
                x = store.get(k)
                if x: _PARTS[k] = (ver, x)
        parts = [_PARTS[k][1] for k in now if k in _PARTS]
        sig = max((p["entry"]["sig"] for p in parts), default=None); parts = [p for p in parts if p["entry"]["sig"] == sig]
        if not parts: return
        entry, index = merge(parts, hours); js = lambda o: json.dumps(o, separators=(",", ":"))
        cur = store.get(f"live/lane-{mid}.json")
        if cur and cur["models"][0]["tag"] > tag: print("a newer run is already live; leaving it", flush=True); return
        if KEEP and cur:
            c = cur["models"][0]; entry["prev"] = c.get("prev", []) if c["tag"] == tag else [{k: c.get(k) for k in ("tag", "run", "init", "v", "nh", "base")}, *c.get("prev", [])][:KEEP]
        at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        store.put(f"lane/h/{mid}/{tag}/index.json", js(index), cache="public, max-age=60")
        store.put(f"live/lane-{mid}.json", js({"generated": at, "models": [entry]}))
        store.put(f"live/lane-{mid}-v.json", js({"v": entry["v"], "tag": tag, "nh": entry["nh"], "all_n": entry["all_n"], "at": at}))
        seen = now

def draw(store, mid, run, f, work):
    """Draw one hour and put it online. True once it is there."""
    tag = f"{run:%Y%m%d%H}"; t0 = time.time()
    notes = models.render_hours(mid, work / "frames", run, [f], work, split=True)
    for n in notes[:4]: print(f"  F{f:03d}: {n}", flush=True)
    if not (work / mid / "done" / f"{f:03d}.json").exists(): return False
    t1 = time.time()
    entry, _ = models.assemble(mid, work / "site", run, work, [f])
    one, written, _ = pack.build_hour_packs(entry, work / "frames", work / "packs", tag, None)
    if str(f) not in one["h"]: return False
    name, lens = one["h"][str(f)]
    store.put(f"lane/h/{mid}/{tag}/{name}.pk", (work / "packs" / "h" / mid / tag / f"{name}.pk").read_bytes(), "application/octet-stream", FOREVER)
    store.put(f"lane/part/{mid}/{tag}/{f:03d}.json", json.dumps({"f": f, "tag": tag, "name": name, "keys": one["keys"], "lens": lens, "entry": entry}))
    shutil.rmtree(work / "packs", ignore_errors=True)
    for p in (work / "frames" / mid).glob(f"*/*/{f:03d}.webp"): p.unlink(missing_ok=True)
    publish_index(store, mid, tag, models.SOURCES[mid].hours)
    print(f"{dt.datetime.now(dt.timezone.utc):%H:%M:%S} {mid} F{f:03d}: online, {t1 - t0:.0f} s drawing + {time.time() - t1:.0f} s publishing, {sum(lens) / 1e6:.0f} MB", flush=True)
    return True

# LANE_SHARE=1 (Euro, AI GFS): a machine that is done with its own hours takes over hours the others haven't started.
# GitHub's machines differ a lot in speed: on Dec 25 three of ten took twice as long per hour and held up the end of the run.
SHARE = os.environ.get("LANE_SHARE") == "1"
CLAIM_AGE = 420                                               # seconds after which a claim no longer counts (its machine died)
def claim(store, mid, tag, f, i):
    """True if this machine may draw the hour. Two machines asking in the same instant both draw it, which does no harm."""
    if not SHARE: return True
    k = f"lane/claim/{mid}/{tag}/{f:03d}.json"; c = store.get(k)
    if c and c["i"] != i and time.time() - c["at"] < CLAIM_AGE: return False
    store.put(k, json.dumps({"i": i, "at": time.time()})); return True

def main():
    mid, i, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    run = dt.datetime.fromisoformat(os.environ["RUN"]); tag = f"{run:%Y%m%d%H}"
    stop = time.time() + 60 * float(os.environ.get("LANE_MINUTES", "165"))
    # Nothing here may hold a machine forever (the server's main loop hung for 15 hours on Dec 23)
    wd = threading.Timer(max(1, stop - time.time()) + 420, lambda: (print("lane: out of time", flush=True), os._exit(0))); wd.daemon = True; wd.start()
    S = models.SOURCES[mid]; models.use_run(S, run); S.meteo = False      # town data comes from the server and the site build
    if models.NUMBERS:
        S.hourly_points = False
        if not hasattr(S, "ready"): S.ready = lambda run, f: True      # (load says itself when an hour is not out)
    store = Store(); work = pathlib.Path(os.environ.get("LANE_WORK") or ROOT / "lanework")
    have = {int(pathlib.Path(k).stem) for k in store.ls(f"lane/part/{mid}/{tag}/")}      # a restarted lane goes on where it was
    mine = [f for k, f in enumerate(S.hours) if k % n == i and f not in have]
    only = os.environ.get("LANE_HOURS")
    if only: mine = [f for f in mine if f in {int(x) for x in only.split(",")}]
    print(f"lane {mid} {tag} {i}/{n}: hours {mine}", flush=True)
    late = []
    def one(f):
        for _ in range(4):                                     # an incomplete hour is accepted as it is after a few tries
            try:
                if draw(store, mid, run, f, work): return
            except Exception as e: print(f"  F{f:03d}: {type(e).__name__}: {str(e)[:200]}", flush=True)
            if time.time() >= stop: break
            time.sleep(10)
        late.append(f)
    for f in mine:
        while time.time() < stop and not S.ready(run, f): time.sleep(POLL)
        if time.time() >= stop: print("lane: time is up", flush=True); break
        if claim(store, mid, tag, f, i): one(f)
    while SHARE and not only and time.time() < stop:           # help the slower machines with what is left
        done = {int(pathlib.Path(k).stem) for k in store.ls(f"lane/part/{mid}/{tag}/")}
        f = next((f for f in S.hours if f not in done and f not in late and S.ready(run, f) and claim(store, mid, tag, f, i)), None)
        if f is None: break
        print(f"  helping with F{f:03d}", flush=True); one(f)
    if KEEP: publish_index(store, mid, tag, S.hours)           # (a machine stopped halfway may have left an hour out of the list)
    if late: print("lane: not drawn:", late, flush=True)
    if i == 0:                                                 # older runs' copies: the site build has them by now
        keep = {p["tag"] for p in ((store.get(f"live/lane-{mid}.json") or {"models": [{}]})["models"][0].get("prev") or [])} if KEEP else set()
        old = [k for p in ("h", "part", "claim") for k in store.ls(f"lane/{p}/{mid}/") if k.split("/")[3] < tag and k.split("/")[3] not in keep]
        if KEEP: old += [k for k in store.ls(f"acc/{mid}/") if k.split("/")[2] < tag]            # rain and snow records: only the newest run needs them
        if old: store.rm(old); print(f"removed {len(old)} files of older runs", flush=True)

if __name__ == "__main__": main()
