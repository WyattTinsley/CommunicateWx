"""Render one shard of forecast hours: python scripts/shard.py MODEL INDEX COUNT  (RUN env var = ISO run time).

Afterwards mnew/ gets what the site job needs: the run marker, per-hour done markers and airport samples for every
hour, but map frames only for hours that are not live yet. Hours already on R2 do not need their frames shipped
again, and leaving them out keeps the artifact hand-off to the site job small and fast."""
import datetime as dt, json, os, sys, pathlib, shutil, socket, threading
# A download that stops answering (dd.weather.gc.ca does this) used to freeze a shard for 80 minutes and hold up the
# whole build. Every network read now gives up after 45 s, and a watchdog (below) hands off whatever is finished and
# ends the shard shortly after its time budget, whatever it is stuck on.
socket.setdefaulttimeout(45)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import models
ROOT = pathlib.Path(__file__).resolve().parent.parent
mid, i, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
run = dt.datetime.fromisoformat(os.environ["RUN"]); tag = f"{run:%Y%m%d%H}"
S = models.SOURCES[mid]

def live_hours():
    """Hours of this run that are already published (None if that cannot be told)."""
    import requests
    try:
        import r2read; man = r2read.live_manifest()
        if not man: return None
        m = next((x for x in man.get("models", []) if x["id"] == mid), None)
        if m and m.get("hp") and m.get("tag") != tag: return set()
        import r2read                       # straight from storage (the public address now robot-checks GitHub's machines)
        idx = r2read.get_json(f"{m['base']}/h/{mid}/{tag}/index.json" if m and m.get("hp") else f"h/{mid}/{tag}/index.json")
        if idx is None:
            if m and m.get("hp"): raise RuntimeError("live index unreadable")
            return set()
        if not str(idx.get("sig", "")).startswith(f"v{models.RENDER_VERSION}-"): return set()   # restyled: everything goes again
        return {int(h) for h in idx.get("h", {})}
    except Exception as e:
        print("live hours unknown:", type(e).__name__, e); return None

models.use_run(S, run)
mine = [f for k, f in enumerate(S.hours) if k % n == i]
live = live_hours()
# Self-heal: an hour that is finished here but not live, and whose frames were already pruned, can never be shipped.
# (This happens when an older build overwrites the live index.) Forget it so it is drawn again now.
cdir = ROOT / "mcache" / mid
# (Only when the cache is for THIS run: on the first build of a new run it still holds the old run's markers, which are
# thrown away a moment later anyway, and this used to print "redrawing ... lost from the live index" for every one.)
if live is not None and (cdir / "run.txt").exists() and (cdir / "run.txt").read_text().strip().split("|")[0] == run.isoformat():
    for f in mine:
        if f in live or not (cdir / "done" / f"{f:03d}.json").exists(): continue
        if not any((ROOT / "mcache" / "frames" / mid).glob(f"*/*/{f:03d}.webp")):
            (cdir / "done" / f"{f:03d}.json").unlink(missing_ok=True); (cdir / "pts" / f"{f:03d}.npz").unlink(missing_ok=True)
            print(f"redrawing F{f:03d}: finished earlier but lost from the live index")
src, dst = ROOT / "mcache", ROOT / "mnew"
_lock = threading.Lock()
def handoff():
    """Copy what the site job needs into mnew/: run marker, finished hours, and frames for hours not live yet."""
    shutil.rmtree(dst, ignore_errors=True)
    def put(p):
        q = dst / p.relative_to(src); q.parent.mkdir(parents=True, exist_ok=True)
        try: os.link(p, q)
        except OSError: shutil.copy2(p, q)
    # Never hand off a file that's half-written (the watchdog can stop a shard mid-save): check each one, and delete
    # damaged ones so their hour is drawn again next time.
    import zipfile
    def ok(p):
        try:
            if p.suffix == ".npz":
                with zipfile.ZipFile(p) as z: return z.testzip() is None
            if p.suffix == ".json": json.loads(p.read_text()); return True
            return True
        except Exception: return False
    # Only this shard's own hours: after the number of shards changes, a cache can still hold hours that now belong to
    # another shard, and two shards shipping the same file made the site job's download write them on top of each other.
    mineset = set(mine)
    for p in [src / mid / "run.txt", *(src / mid / "done").glob("*.json"), *(src / mid / "pts").glob("*.npz")]:
        if not p.exists(): continue
        if p.suffix != ".txt" and p.stem.isdigit() and int(p.stem) not in mineset: continue
        if not ok(p):
            print(f"damaged file left out and deleted: {p.relative_to(src)}", flush=True); p.unlink(missing_ok=True)
            if p.parent.name == "pts": (src / mid / "done" / (p.stem + ".json")).unlink(missing_ok=True)
            continue
        put(p)
    done = {int(p.stem) for p in (src / mid / "done").glob("*.json")} & mineset
    ship = sorted(done - live) if live is not None else sorted(done)
    for f in ship:
        for p in (src / "frames" / mid).glob(f"*/*/{f:03d}.webp"): put(p)
    print(f"hand-off: {len(done)} hours done, {len(ship)} with frames {ship}", flush=True)
    # Frames of hours that are already live are never needed again: drop them so the job cache stays small and quick.
    if live:
        gone = 0
        for f in sorted(live & done):
            for p in (src / "frames" / mid).glob(f"*/*/{f:03d}.webp"): p.unlink(missing_ok=True); gone += 1
        print(f"pruned {gone} published frames from the job cache", flush=True)

# Watchdog: the time budget plus 2.5 minutes of grace for the hour being drawn, then hand off and stop.
def _deadline():
    with _lock:
        print(f"watchdog: shard {mid} {i}/{n} still busy after its budget; handing off finished hours and stopping", flush=True)
        try: handoff()
        except Exception as e: print("watchdog hand-off failed:", e, flush=True)
        sys.stdout.flush(); os._exit(0)
_wd = threading.Timer(float(os.environ.get("SHARD_BUDGET", "210")) + 150, _deadline); _wd.daemon = True; _wd.start()

notes = models.render_hours(mid, ROOT / "mcache" / "frames", run, mine, ROOT / "mcache")
print(f"shard {mid} {i}/{n}: {len(mine)} hours, {len(notes)} notes")
for x in notes[:20]: print(" -", x)
with _lock:
    _wd.cancel(); handoff()
