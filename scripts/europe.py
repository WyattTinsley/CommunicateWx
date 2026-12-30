"""Europe maps for the GFS and the Euro (no radar). They always come after the US maps:

  1. A run's Europe maps start only when the site has every US map of that run.
  2. They wait while a fast lane (GFS, Euro, AI GFS, Canadian) is drawing a new US run, or is about to.
  3. When a site build starts that needs the machines, the Europe machines stop within seconds, in the middle of a map if
     need be. The finished hours are online already; the next time there is room, they go on with the rest.

  python scripts/europe.py INDEX COUNT        one of COUNT machines (.github/workflows/europe.yml)

The drawing itself is scripts/lane.py with CWX_AREA=eu, which makes models.py use the Europe regions and nothing else.
In storage everything is under eu/: eu/lane/h/MODEL/RUN/..., eu/live/lane-MODEL.json (read by the Models page), eu/acc/."""
import datetime as dt, json, os, subprocess, sys, time

MODELS = ("gfs", "ifs")
MACHINES = 4                                                  # as in europe.yml
ROOM = 20 - MACHINES - 2 - 2                                  # GitHub gives 20 machines at once; areas.py may have 2, the site job and the planning need up to 2
KEEP = 3                                                      # older runs for the Run menu
BUSY = "live/build.json"

def _age(at): return (dt.datetime.utcnow() - dt.datetime.fromisoformat(at.rstrip("Z"))).total_seconds()

def say_busy(n):
    """Called by plan.py: the build that starts now is going to use n machines."""
    import r2read
    c = r2read._client()
    if c: c.put_object(Bucket=os.environ["R2_BUCKET"], Key=BUSY, Body=json.dumps({"n": n, "id": os.environ.get("GITHUB_RUN_ID", ""), "at": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"}).encode(),
                       ContentType="application/json", CacheControl="no-store")

def us_first(now=None):
    """Why Europe has to wait right now, or None."""
    import lanes, r2read
    now = now or dt.datetime.utcnow()
    b = r2read.get_json(BUSY)
    # (the build that started these machines has drawn its maps already; a build's drawing is over after 15 minutes at the latest)
    if not b and not os.environ.get("RUN"): return "no word yet from the site build"
    if b and b["n"] > ROOM and b["id"] != os.environ.get("AFTER") and _age(b["at"]) < 900: return f"a site build needs {b['n']} machines"
    US = {"gfs": (5, lambda run: 3.1), **lanes.LANES}        # (the GFS lane has its own file, lane.yml)
    for mid in US:
        run = lanes.due(mid, now, US)
        if run and not lanes.finished(r2read.get_json(f"live/lane-{mid}-v.json"), run): return f"the US maps of the {run:%HZ} {mid} run come first"
    return None

def due():
    """[(model, run)] whose US maps are all on the site and whose Europe maps are not."""
    import lanes, r2read
    man = {m["id"]: m for m in (r2read.live_manifest() or {}).get("models", [])}; out = []
    for mid in MODELS:
        m = man.get(mid) or {}
        if not (m.get("tag") and m.get("all_n") and m.get("nh", 0) >= m["all_n"]): continue
        run = dt.datetime.strptime(m["tag"], "%Y%m%d%H")
        if not lanes.finished(r2read.get_json(f"eu/live/lane-{mid}-v.json"), run): out.append((mid, run))
    return out

def main():
    i, n = sys.argv[1:3]; test = os.environ.get("EU_PREFIX", "eu/"); end = time.time() + 40 * 60
    want = os.environ.get("RUN")                              # tests: "gfs 2026-12-25T12:00:00"
    for mid, run in ([(want.split()[0], dt.datetime.fromisoformat(want.split()[1]))] if want else due()):
        why = us_first()
        if why: print("not now:", why, flush=True); return
        print(f"Europe: {mid} {run:%Y-%m-%d %HZ}", flush=True)
        env = dict(os.environ, CWX_AREA="eu", RUN=run.isoformat(), LANE_PREFIX=test, CWX_PREFIX=test, LANE_SHARE="1", LANE_KEEP=str(KEEP), LANE_MINUTES=str(max(1, (end - time.time()) / 60)))
        p = subprocess.Popen([sys.executable, "-u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "lane.py"), mid, i, n], env=env, start_new_session=True)
        while p.poll() is None:
            try: p.wait(5)
            except subprocess.TimeoutExpired: pass
            try: why = us_first() if p.poll() is None else None
            except Exception as e: print("check failed:", type(e).__name__, flush=True); why = None
            if why:
                print("stopping, the rest comes later:", why, flush=True)
                import signal; os.killpg(p.pid, signal.SIGKILL); p.wait(); return

if __name__ == "__main__": main()
