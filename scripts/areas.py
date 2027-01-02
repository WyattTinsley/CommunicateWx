"""Areas and models that only the interactive map shows (site/imap.js): Alaska and Hawaii, more models over Europe, and the world: what the
global models' own numbers leave out (grids.py), so every one of their maps goes all the way around and south of the equator. The world comes last.
No pictures are drawn, only the numbers are written, so an hour takes seconds. The rules of scripts/europe.py apply: a run is
done here only after its US maps are on the site, and the machines stop within seconds when the US needs the room.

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
            if not lanes.finished(mark, run): out.append((area, mid, run, turn(mark, run)))
        except Exception as e: print("areas:", area, mid, type(e).__name__, str(e)[:120], flush=True)
    return [x[:3] for x in sorted(out, key=lambda x: (x[0] == "wd", x[3]))]

def main():
    if sys.argv[1] == "newest": print(newest(sys.argv[2], sys.argv[3], dt.datetime.utcnow()).isoformat()); return
    import europe
    i, n = sys.argv[1:3]; end = time.time() + 40 * 60; want = os.environ.get("RUN"); test = os.environ.get("AREAS_PREFIX", "")
    for area, mid, run in ([(want.split()[0], want.split()[1], dt.datetime.fromisoformat(want.split()[2]))] if want else due()):
        why = None if want else europe.us_first()
        if why: print("not now:", why, flush=True); return
        if time.time() > end - 60: return
        print(f"{area}: {mid} {run:%Y-%m-%d %HZ}", flush=True); p = test + PREFIX[area]
        env = dict(os.environ, CWX_AREA=area, CWX_NUMBERS="1", RUN=run.isoformat(), LANE_PREFIX=p, CWX_PREFIX=p, LANE_SHARE="1", LANE_KEEP=str(1 if area == "wd" else KEEP.get(mid, 3)), LANE_MINUTES=str(max(1, min(20, (end - time.time()) / 60))),
                   LANE_WORK=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lanework", area))
        q = subprocess.Popen([sys.executable, "-u", os.path.join(os.path.dirname(os.path.abspath(__file__)), "lane.py"), mid, i, n], env=env, start_new_session=True)
        while q.poll() is None:
            try: q.wait(5)
            except subprocess.TimeoutExpired: pass
            try: why = europe.us_first() if q.poll() is None and not want else None
            except Exception as e: print("check failed:", type(e).__name__, flush=True); why = None
            if why:
                print("stopping, the rest comes later:", why, flush=True); os.killpg(q.pid, signal.SIGKILL); q.wait(); return

if __name__ == "__main__": main()
