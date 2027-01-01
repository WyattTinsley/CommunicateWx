"""CommunicateWx always-on watcher.

Runs on the free Oracle Cloud server as a systemd service. Every minute it asks each model centre whether the next
forecast hours are out; when one lands it draws that hour, uploads it to R2 as one hour pack, and updates the run
index plus live/models.json, which the site reads every minute. New hours show up a few minutes after they are
posted, instead of waiting for the next GitHub build.

GitHub keeps building the site pages, the ensembles and everything else. While this watcher's heartbeat
(live/live.json) is fresh, the GitHub build leaves the models listed there alone; if the server stops, GitHub picks
them up again by itself.
"""
import datetime as dt, hashlib, json, os, pathlib, re, shutil, subprocess, sys, time, traceback

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import socket; socket.setdefaulttimeout(45)        # a download that stops answering (dd.weather.gc.ca does) must fail, not hang
os.environ.setdefault("HOUR_TIMEOUT", "300")          # give up on a stuck hour after 5 min, not 15: twice a CMC run one stuck hour held every model up for 16 min
import models, pack          # noqa: E402

# In priority order: the main loop always serves GFS, then the Euro, first; CMC and the AI GFS get the time in between
# (their big maps take 15-45 s an hour, and the server sits idle most of the time waiting for new GFS/Euro data).
# GitHub's parallel machines still draw everyone's regions and states.
MODELS = [m for m in os.environ.get("CWX_MODELS", "gfs,ifs,aigfs,gdps").split(",") if m in models.SOURCES]
STATE = pathlib.Path(os.environ.get("CWX_STATE", "/var/lib/cwx"))
CACHE = STATE / "mcache"; OUT = STATE / "out"
BASE = os.environ.get("R2_PUBLIC_URL", "https://maps.communicatewx.com").rstrip("/")
BUCKET = os.environ.get("R2_BUCKET", "wyattsweather")
PROCS = int(os.environ.get("CWX_PROCS", "4"))
PREFIX = os.environ.get("CWX_PREFIX", "")                # tests write under e.g. "wtest/" so the live site is untouched
FULL = os.environ.get("CWX_FULL", "0") == "1"              # draw states and regions here too (only if GitHub can't)
DP = "srv/"                                              # the server's maps live under srv/, apart from GitHub's, so the two never overwrite each other
ONCE = os.environ.get("CWX_ONCE") == "1"
AHEAD = int(os.environ.get("CWX_AHEAD", "0")) or PROCS   # not-yet-drawn hours to try per pass (one per CPU, so each is live minutes after it lands)
RUN_CHECK = 90                                           # seconds between "is there a newer run?" checks (a HEAD request; was 300,
                                                         # which could leave a new Euro run unnoticed for 5 minutes)
os.environ.setdefault("AIRPORT_CACHE", str(STATE / "airports.json"))
os.environ.setdefault("HERBIE_DIR", str(STATE / "herbie"))

# Open-file limit: the watcher runs for days, and once it hit the default 1024 open files every map failed with
# "Too many open files" (Dec 18) and GFS / AI GFS / CMC stopped updating. Raise the soft limit as far as allowed, and
# restart cleanly (systemd brings the watcher back in 20 s) before it ever runs out again.
import resource
try:
    _soft, _hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    _want = 65536 if _hard == resource.RLIM_INFINITY else min(_hard, 65536)
    if _soft < _want: resource.setrlimit(resource.RLIMIT_NOFILE, (_want, _hard))
except Exception: pass
def open_files():
    try: return len(os.listdir("/proc/self/fd"))
    except Exception: return -1
def file_limit():
    try: return resource.getrlimit(resource.RLIMIT_NOFILE)[0]
    except Exception: return 1024

import collections
LOG = collections.deque(maxlen=120)                     # recent lines, posted to live/status.json (no secrets are ever logged)
def log(*a):
    line = " ".join([dt.datetime.utcnow().strftime("%H:%M:%S")] + [str(x) for x in a]); LOG.append(line[:400]); print(line, flush=True)
_tb = traceback.print_exc
def _print_exc():                                       # errors go to the status log too
    LOG.append(traceback.format_exc()[-1500:]); _tb()
traceback.print_exc = _print_exc

_s3 = None
def s3():
    global _s3
    if _s3 is None:
        import boto3
        _s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                           aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    return _s3

def put(key, body, ctype, cache="public, max-age=31536000, immutable"):
    if isinstance(body, pathlib.Path): body = body.read_bytes()
    elif isinstance(body, str): body = body.encode()
    for k in range(4):
        try: s3().put_object(Bucket=BUCKET, Key=PREFIX + key, Body=body, ContentType=ctype, CacheControl=cache); return
        except Exception as e: log("upload retry", key, type(e).__name__); time.sleep(3 + 5 * k)
    raise RuntimeError(f"upload failed: {key}")

def delete_prefix(prefix):
    n = 0
    for page in s3().get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=PREFIX + prefix):
        keys = [{"Key": o["Key"]} for o in page.get("Contents", [])]
        for i in range(0, len(keys), 1000):
            s3().delete_objects(Bucket=BUCKET, Delete={"Objects": keys[i:i + 1000]}); n += len(keys[i:i + 1000])
    log("removed", n, "files under", prefix)

# ----------------------------------------------------------------------------- state
SF = STATE / "state.json"
def load_state():
    try: return json.loads(SF.read_text())
    except Exception: return {}
def save_state(S):
    tmp = SF.with_suffix(".tmp"); tmp.write_text(json.dumps(S)); tmp.replace(SF)

def done_hours(mid):
    d = CACHE / mid / "done"
    return {int(p.stem) for p in d.glob("*.json")} if d.exists() else set()

# ----------------------------------------------------------------------------- publishing
def publish(mid, run, st):
    """Hour packs for every drawn hour that is not live yet, the run index, and (every few hours) airport data."""
    S = models.SOURCES[mid]; tag = f"{run:%Y%m%d%H}"
    shutil.rmtree(OUT, ignore_errors=True)
    entry, notes = models.assemble(mid, OUT / "site" / "data" / "models", run, CACHE, S.hours)
    prev = st.get("index") if st.get("tag") == tag else None
    index, written, _replaced = pack.build_hour_packs(entry, CACHE / "frames", OUT / "packs", tag, prev)
    if not index["h"]: return False
    pack.regions_from_index(entry, index)
    for h in written:
        name = index["h"][str(h)][0]
        put(f"{DP}h/{mid}/{tag}/{name}.pk", OUT / "packs" / "h" / mid / tag / f"{name}.pk", "application/octet-stream")
    hrs = sorted(int(h) for h in index["h"])
    v = f"{tag}-{len(hrs)}-{hashlib.md5(json.dumps(index['h'], sort_keys=True).encode()).hexdigest()[:6]}"
    put(f"{DP}h/{mid}/{tag}/index.json", json.dumps(index, separators=(",", ":")), "application/json")
    entry.update(base=BASE + "/" + (PREFIX + DP).rstrip("/"), hp=True, tag=tag, nh=len(hrs), all=list(S.hours), all_n=len(S.hours), v=v, src="server")
    # airport meteogram data: ~50 files, so only for a new run, every 4th new hour, or the last hour
    md = OUT / "site" / "data" / "meteo" / mid
    if entry.get("meteo") and md.exists():
        last = st.get("meteo_n", 0) if st.get("tag") == tag else -99
        if len(hrs) - last >= 4 or len(hrs) >= len(S.hours) or last < 0:
            from concurrent.futures import ThreadPoolExecutor      # ~50 small files: one at a time took about 25 s, during which no map was drawn
            with ThreadPoolExecutor(8) as ex:
                list(ex.map(lambda f: put(f"{DP}meteo/{mid}/{tag}/{f.name}", f, "application/json", "public, max-age=60"), sorted(md.glob("*.json"))))
            st["meteo_n"] = len(hrs)
        entry["mbase"] = f"{BASE}/{PREFIX}{DP}meteo/{mid}/{tag}"
    elif st.get("entry", {}).get("mbase") and st.get("tag") == tag:
        entry["mbase"] = st["entry"]["mbase"]
    if st.get("tag") and st["tag"] != tag:                # new run is live: the previous 4 runs' maps stay (Run menu), older ones go
        old = st.get("entry") or {}
        st["prev"] = [{k: old.get(k) for k in ("tag", "run", "init", "v", "nh", "base")}] + [p for p in st.get("prev", []) if p.get("tag") != tag]
        st.setdefault("drop", []).append(f"{DP}acc/{mid}/{st['tag']}/")
        import change                                      # small records for the change maps: the last few runs stay
        if mid in change.MODELS: st["drop"].extend(change.prefix(mid, p["tag"]) for p in st["prev"][change.KEEP - 1:change.KEEP])
        st["drop"].extend(f"{DP}h/{mid}/{p['tag']}/" for p in st["prev"][4:]); st["prev"] = st["prev"][:4]
    entry["prev"] = st.get("prev", [])
    mr = [tag] + [t for t in st.get("mruns", [st["tag"]] if st.get("tag") else []) if t != tag]
    keep = mr[:4]                                        # and the HRRR's newest 48-hour run (00, 06, 12, 18Z): My Forecast needs it behind the 18-hour ones
    if mid == "hrrr" and not any(int(t[8:10]) % 6 == 0 for t in mr[1:4]): keep += [t for t in mr[4:] if int(t[8:10]) % 6 == 0][:1]
    st.setdefault("drop", []).extend(f"{DP}meteo/{mid}/{t}/" for t in mr if t not in keep); st["mruns"] = keep
    entry["mruns"] = st["mruns"]
    st.update(tag=tag, index=index, entry=entry)
    # frames that are live are never needed again
    full = set(st.get("full", []))
    for h in written:
        if h in full:                                      # kept until regions and states are drawn too (the pack is rebuilt with them)
            for p in (CACHE / "frames" / mid).glob(f"*/*/{h:03d}.webp"): p.unlink(missing_ok=True)
    log(f"{mid} {tag}: published {written} ({len(hrs)}/{len(S.hours)} live)")
    for n in notes[:5]: log("  note:", n)
    return bool(written)

def publish_live(S_all):
    ents = [dict(S_all[m]["entry"]) for m in MODELS if S_all.get(m, {}).get("entry")]
    for e in ents:                                         # airport lists live once in the site manifest; send state codes only
        for k in ("meteo", "hourly"):
            if isinstance(e.get(k), list) and e[k] and isinstance(e[k][0], dict): e[k] = [x["st"] for x in e[k]]
    # GitHub leaves a model alone only once this server has the newest run of it on R2 (runs), so a restart or a
    # slow start never leaves the site with fewer hours than GitHub would have drawn.
    runs = {m: [S_all[m]["tag"], S_all[m]["entry"].get("nh", 0)] for m in MODELS if S_all.get(m, {}).get("tag") and S_all[m].get("run") and
            S_all[m]["tag"] == f"{dt.datetime.fromisoformat(S_all[m]['run']):%Y%m%d%H}"}
    now = dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    put("live/models.json", json.dumps({"generated": now, "models": ents}, separators=(",", ":")), "application/json", "public, max-age=30")
    put("live/live.json", json.dumps({"heartbeat": now, "models": sorted(runs), "runs": runs, "v": {e["id"]: e["v"] for e in ents}}, separators=(",", ":")),
        "application/json", "public, max-age=30")
    put("live/status.json", json.dumps({"at": now, "started": STARTED, "procs": PROCS, "ahead": AHEAD, "files": open_files(), "file_limit": file_limit(),
        "state": {m: {k: S_all.get(m, {}).get(k) for k in ("run", "tag", "full")} for m in MODELS}, "log": list(LOG)}),
        "application/json", "no-store")

# ----------------------------------------------------------------------------- main loop
# Important maps first: every new hour is drawn for the big maps (North America, CONUS, hemisphere) and published
# right away; the regions and states for that hour are drawn afterwards, when no model has a new hour waiting.
FAST_REGIONS = set(os.environ.get("CWX_FAST_REGIONS", "na,conus").split(","))
def _regions(which):
    models.build_regions()
    models._ONLY_REGIONS.clear()
    models._ONLY_REGIONS.update(FAST_REGIONS if which == "fast" else set(models.REGIONS) - FAST_REGIONS)

def _current_run(mid, st):
    S = models.SOURCES[mid]; now = dt.datetime.utcnow()
    if time.time() - st.get("checked", 0) > (10 if _due(mid, st) else RUN_CHECK) or not st.get("run"):
        try:
            run = S.latest_run(now); st["checked"] = time.time()
            if run.isoformat() != st.get("run"):
                log(f"{mid}: run {run:%Y-%m-%d %HZ}" + (f" (was {st.get('run')})" if st.get("run") else ""))
                st["run"] = run.isoformat(); st["full"] = []
        except Exception as e:
            log(f"{mid}: run check failed: {type(e).__name__}: {str(e)[:120]}"); st["checked"] = time.time() - RUN_CHECK + 60
            if not st.get("run"): return None
    return dt.datetime.fromisoformat(st["run"])

def _due(mid, st):
    """The first model's next run is expected any minute (GFS: first maps about 3 h 25 min after the run time): look every few seconds."""
    if mid != MODELS[0] or mid != "gfs" or not st.get("run"): return False
    age = (dt.datetime.utcnow() - dt.datetime.fromisoformat(st["run"])).total_seconds() / 3600
    return 9.2 <= age < 11.5                                  # 6 h after the last run plus 3 h 12 min, until it shows up

def _coming(mid, S_all):
    """This model's run is out in part: more hours land every minute or so."""
    st = S_all.get(mid) or {}; S = models.SOURCES[mid]
    if not st.get("run"): return False
    age = (dt.datetime.utcnow() - dt.datetime.fromisoformat(st["run"])).total_seconds() / 3600
    n = (st.get("entry") or {}).get("nh", 0) if st.get("tag") == f"{dt.datetime.fromisoformat(st['run']):%Y%m%d%H}" else 0
    return n < len(S.hours) and age < 7

def step(mid, S_all, phase="fast"):
    S = models.SOURCES[mid]; st = S_all.setdefault(mid, {})
    run = _current_run(mid, st)
    if run is None: return False
    models.use_run(S, run)
    # Same run AND same map style as what is on disk. Checking only the run meant that after a map-style change
    # (RENDER_VERSION) the server saw every hour as done and never redrew its run: the Euro and CMC big maps stayed in
    # the old look (no city amounts on the snow maps) until their next run.
    rf = CACHE / mid / "run.txt"
    same = rf.exists() and rf.read_text().strip().split("|")[:2] == models._sig(run, None).split("|")[:2]
    have = done_hours(mid) if same else set()
    if not same: st["full"] = []
    if phase == "fast":
        busy = mid != MODELS[0] and _coming(MODELS[0], S_all)      # the GFS is coming in: the others take one hour a turn, so a new GFS hour never waits long
        todo = [f for f in S.hours if f not in have][:1 if busy else AHEAD]
        if hasattr(S, "ready"):                               # ask first (one small request): starting the drawing for an hour that isn't out cost
            todo = [f for f in todo if S.ready(run, f)]       # 10-20 s, and an hour landing halfway through failed and was drawn again two minutes later
        if not todo: return False
        _regions("fast")
    else:
        full = set(st.get("full", []))
        todo = [f for f in S.hours if f in have and f not in full][:max(1, AHEAD - 1)]
        if not todo: return False
        for f in todo: (CACHE / mid / "pts" / f"{f:03d}.npz").unlink(missing_ok=True)       # draw this hour again, for the remaining regions
        _regions("full")
    t0 = time.time()
    notes = models.render_hours(mid, CACHE / "frames", run, todo, CACHE, procs=PROCS, split=True)
    for n in notes[:3]: log(f"  {mid}: {n}")
    if any("Too many open files" in n for n in notes): restart("maps failed with 'Too many open files'")
    if phase == "full":
        got = [f for f in todo if (CACHE / mid / "pts" / f"{f:03d}.npz").exists()]
        st["full"] = sorted(set(st.get("full", [])) | set(got))
        log(f"{mid}: regions and states for hours {got} in {time.time() - t0:.0f} s")
        return publish(mid, run, st) if got else False
    new = done_hours(mid) - have
    if not new: return False
    log(f"{mid}: big maps for hours {sorted(new)} in {time.time() - t0:.0f} s")
    return publish(mid, run, st)

def restart(why):
    """Exit so systemd starts a fresh watcher (all open files released). State is on disk, nothing drawn is lost."""
    log(f"restarting: {why} ({open_files()} open files, limit {file_limit()})")
    try: publish_live(_S_ALL) if _S_ALL is not None else None
    except Exception: pass
    os._exit(3)
_S_ALL = None
_RR = 0                                                # whose turn it is among the models after the first
_IDLE = {}                                             # model -> when its last turn found nothing new
STALL = int(os.environ.get("CWX_STALL", "2700"))         # seconds the main loop may go without finishing a pass before the watcher restarts itself
_PASS = [time.time()]                                  # when the main loop last came round
def stalled(): return time.time() - _PASS[0] > STALL
IDLE_WAIT = 45                                         # seconds before a model that had nothing new is asked again (the old loop waited 60)

def keep(name):
    """The US radar (server/radar.py), the iPhone alerts (server/alerts.py) and the social account numbers (server/social.py) run beside the maps as their own processes; one that stops is started again a minute later."""
    while True:
        try:
            p = subprocess.Popen([sys.executable, "-u", str(ROOT / "server" / f"{name}.py")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for line in p.stdout:                              # its log goes to the journal, and its problems to the status log too
                if re.search(r"failed|[Ee]rror|alerts: ", line): log(line.strip()[:200])
                else: print(line, end="", flush=True)
            log(name, "stopped, code", p.wait())
        except Exception as e: log(name, "didn't start:", type(e).__name__, e)
        time.sleep(60)

STARTED = dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
def main():
    STATE.mkdir(parents=True, exist_ok=True)
    global _S_ALL
    S_all = load_state(); _S_ALL = S_all
    log(f"open-file limit {file_limit()}")
    for mid, st in S_all.items():                              # state from before the srv/ folder: draw that run again there
        if isinstance(st, dict) and st.get("dp") != DP:
            if st.get("index"):
                shutil.rmtree(CACHE / mid, ignore_errors=True); shutil.rmtree(CACHE / "frames" / mid, ignore_errors=True)
            for k in ("tag", "index", "entry", "meteo_n", "mruns", "full", "drop"): st.pop(k, None)
            st["dp"] = DP
    log("watching", MODELS, "with", PROCS, "processes")
    try: publish_live(S_all)
    except Exception: log("live/heartbeat error"); traceback.print_exc()
    last_live = 0
    import threading
    def beat():                                                # heartbeat on its own timer: a long job (a run's airport data,
        while True:                                            # big deletes) must never make GitHub think the server is down
            time.sleep(60)
            # Dec 23: the main loop hung after a run check at 12:31Z and no new run was drawn for 15 hours, while this
            # timer kept saying the server was fine, so GitHub never took over. A stuck loop now restarts the watcher.
            if stalled(): restart(f"main loop stuck for {(time.time() - _PASS[0]) / 60:.0f} min")
            try: publish_live(S_all)
            except Exception as e: log("heartbeat error", type(e).__name__)
    threading.Thread(target=beat, daemon=True).start()
    if not ONCE:
        for name in ("radar", "alerts", "social"): threading.Thread(target=keep, args=(name,), daemon=True).start()
    while True:
        t0 = time.time(); changed = False; _PASS[0] = t0
        nf = open_files()
        if nf > 0 and nf > 0.6 * file_limit(): restart("too many files left open")
        # New hours, big maps only. The first model (GFS) gets a turn every pass; then ONE of the other models gets a
        # turn, taking it in rotation. The loop used to start over from the GFS after every new hour, and the GFS
        # trickles in for 90 minutes, so the AI GFS (which trickles in over the same 35 minutes: f000 at +3h35,
        # f384 at +4h11) only got the scraps and finished its big maps 90 minutes after NOAA had posted them; a model
        # further down the list (the CMC) could wait behind all the others the same way.
        global _RR
        order = [MODELS[0]] + [MODELS[1:][(_RR + k) % len(MODELS[1:])] for k in range(len(MODELS) - 1)] if len(MODELS) > 1 else list(MODELS)
        for n_, mid in enumerate(order):
            if time.time() - _IDLE.get(mid, 0) < (4 if n_ == 0 else IDLE_WAIT): continue   # it had nothing new a moment ago: don't spend a turn asking again yet
            did = False
            try: did = step(mid, S_all, "fast")
            except Exception: log(f"{mid}: error"); traceback.print_exc()
            save_state(S_all)
            changed = changed or bool(did)
            if did: _IDLE.pop(mid, None)
            else: _IDLE[mid] = time.time()
            if did and n_ > 0:                                 # one of the others had its turn: next pass starts with the one after it
                _RR = (MODELS[1:].index(mid) + 1) % len(MODELS[1:]); break
        if not changed and FULL:                               # nothing new waiting: fill in regions and states (off by default:
                                                               # GitHub's parallel machines draw those much faster)
            for mid in MODELS:
                try:
                    if step(mid, S_all, "full"): changed = True; save_state(S_all); break
                except Exception: log(f"{mid}: error (regions)"); traceback.print_exc()
            save_state(S_all)
        try:
            if changed or time.time() - last_live > 120:              # heartbeat at least every 4 minutes
                publish_live(S_all); last_live = time.time()
            for mid in MODELS:
                st = S_all.get(mid, {})
                for p in st.pop("drop", []): delete_prefix(p)
            save_state(S_all)
        except Exception: log("live/heartbeat error"); traceback.print_exc()
        if ONCE: log("one pass done"); return
        lead = MODELS[0] if MODELS else None                   # while the GFS is due or coming in, look again in 5 seconds, not in a minute
        quick = lead and (_due(lead, S_all.get(lead) or {}) or _coming(lead, S_all))
        time.sleep(1 if changed else 5 if quick else max(5, 60 - (time.time() - t0)))

if __name__ == "__main__":
    main()
