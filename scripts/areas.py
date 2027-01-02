"""Areas and models that only the interactive map shows (site/imap.js): Alaska and Hawaii, more models over Europe, and the world: what the
global models' own numbers leave out (grids.py), so every one of their maps goes all the way around and south of the equator. The world comes last.
No pictures are drawn, only the numbers are written, so an hour takes seconds. The rules of scripts/europe.py apply: a run is
done here only after its US maps are on the site, and the machines stop within seconds when the US needs the room. (The world: no_room.)

  python scripts/areas.py INDEX COUNT         one of COUNT machines (.github/workflows/areas.yml)

In storage: PREFIX + lane/h/MODEL/RUN/..., PREFIX + live/lane-MODEL.json, with PREFIX "ak/", "eun/" or "wd/" (eu/ belongs to europe.py)."""
import datetime as dt, os, signal, subprocess, sys, time

JOBS = [("ak", "gfs"), ("ak", "ifs"), ("ak", "nbm"), ("ak", "hrrrak"), ("eu", "aigfs"), ("eu", "aifs"), ("eu", "ukmo"), ("eu", "iconeu"), ("eu", "ukv"), ("eu", "icond2"), ("eu", "arome")]      # most wanted first among those that have waited equally long (due)
WORLD = ("gfs", "ifs", "aifs", "aigfs", "gefs", "icon", "gdps", "ukmo", "eps", "geps", "aigefs", "aifsens", "gfsplus", "ifsplus", "gfswave", "gfssat", "gefsx", "cfs")
JOBS += [("wd", m) for m in WORLD]
PREFIX = {"ak": "ak/", "eu": "eun/", "wd": "wd/"}
OWN = {"hrrrak", "iconeu", "ukv", "icond2", "arome"}                                              # models the site has no US maps of: due as soon as the run is complete
KEEP = {"hrrrak": 4, "icond2": 2, "ukv": 2, "arome": 2}                                          # older runs for the Run menu, otherwise 3

def sources(area):
    os.environ["CWX_AREA"] = area; os.environ["CWX_NUMBERS"] = "1"
    import models
    return models

def newest(area, mid, now):
    """The newest finished run of a model that has no US maps."""
    M = sources(area); S = M.SOURCES[mid]; st = S.run_step; t = now.replace(hour=now.hour // st * st, minute=0, second=0, microsecond=0)
    for k in range(6):
        r = t - dt.timedelta(hours=st * k); M.use_run(S, r)
        if S.ready(r, S.hours[-1]): return r
    return None

def turn(mark, run):
    """Whose turn it is: a model with no maps at all yet, then a run that was cut off, then the one that has waited longest. (Always starting
    with Alaska left nothing for the last Europe models on a busy night.)"""
    if not mark.get("tag"): return (0, "")
    return (1 if mark["tag"] == f"{run:%Y%m%d%H}" else 2, mark.get("at") or "")

def due():
    import lanes, r2read
    man = {m["id"]: m for m in (r2read.live_manifest() or {}).get("models", [])}; out = []
    for area, mid in JOBS:
        try:
            if mid in OWN: run = dt.datetime.fromisoformat(subprocess.check_output([sys.executable, __file__, "newest", area, mid], text=True).split()[-1])
            else:
                m = man.get(mid) or {}
                if not (m.get("tag") and m.get("all_n") and m.get("nh", 0) >= m["all_n"]): continue
                run = dt.datetime.strptime(m["tag"], "%Y%m%d%H")
            mark = r2read.get_json(f"{PREFIX[area]}live/lane-{mid}-v.json") or {}
            if area == "wd" and mid == "aigefs" and run.hour % 12: continue      # NOAA's request limit makes this one take hours: twice a day
            if not lanes.finished(mark, run): out.append((area, mid, run, turn(mark, run)))
        except Exception as e: print("areas:", area, mid, type(e).__name__, str(e)[:120], flush=True)
    return [x[:3] for x in sorted(out, key=lambda x: (x[0] == "wd", x[3]))]

def no_room():
    """Why the world has to wait right now, or None. It never gets a turn under the rule for Europe (on a busy day some US run is nearly always
    due), so it counts machines instead: GitHub gives 20 at once, and it only works with its two while every US lane that is due, the site build
    and two for the site job and the planning all fit beside it. It also steps aside as soon as anything at all waits for a machine."""
    import europe, lanes, r2read, requests
    now = dt.datetime.utcnow(); b = r2read.get_json(europe.BUSY)
    if not b: return "no word yet from the site build"
    US = {"gfs": (5, lambda run: 3.1), **lanes.LANES}; n = b["n"] if b["id"] != os.environ.get("AFTER") and europe._age(b["at"]) < 900 else 0
    for mid in US:
        run = lanes.due(mid, now, US)
        if run and not lanes.finished(r2read.get_json(f"live/lane-{mid}-v.json"), run): n += US[mid][0]
    if n > 20 - 2 - 2: return f"the US maps need {n} machines"
    if time.time() - _line[0] > 60:
        _line[:] = [time.time(), requests.get(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/runs?status=queued&per_page=10", headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]}, timeout=20).json()["total_count"]]
    return f"{_line[1]} other jobs wait for a machine" if _line[1] else None
_line = [0, 0]                                                   # when the queue was last looked at, and how long it was

def main():
    if sys.argv[1] == "newest": print(newest(sys.argv[2], sys.argv[3], dt.datetime.utcnow()).isoformat()); return
    import europe
    i, n = sys.argv[1:3]; end = time.time() + 40 * 60; want = os.environ.get("RUN"); test = os.environ.get("AREAS_PREFIX", "")
    for area, mid, run in ([(want.split()[0], want.split()[1], dt.datetime.fromisoformat(want.split()[2]))] if want else due()):
        check = no_room if area == "wd" else europe.us_first
        why = None if want else check()
        if why: print(f"{area} {mid}, not now:", why, flush=True); continue
        if time.time() > end - 60: return
        print(f"{area}: {mid} {run:%Y-%m-%d %HZ}", flush=True); p = test + PREFIX[area]
        env = dict(os.environ, CWX_AREA=area, CWX_NUMBERS="1", RUN=run.isoformat(), LANE_PREFIX=p, CWX_PREFIX=p, LANE_SHARE="1", LANE_KEEP=str(1 if area == "wd" else KEEP.get(mid, 3)), LANE_MINUTES=str(max(1, min(20, (end - time.time()) / 60))),
                   LANE_WORK=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lanework", area))
        q = subprocess.Popen([sys.executable, "-u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "lane.py"), mid, i, n], env=env, start_new_session=True)
        while q.poll() is None:
            try: q.wait(5)
            except subprocess.TimeoutExpired: pass
            try: why = check() if q.poll() is None and not want else None
            except Exception as e: print("check failed:", type(e).__name__, flush=True); why = None
            if why:
                print("stopping, the rest comes later:", why, flush=True); os.killpg(q.pid, signal.SIGKILL); q.wait()

if __name__ == "__main__": main()
