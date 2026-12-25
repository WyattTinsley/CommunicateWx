"""Which fast lane runs are due (used by .github/workflows/lane-more.yml and lane-cmc.yml): prints the machines to start, one per share of a run.
The GFS has its own file, lane.yml, because its hours trickle in for two hours."""
import datetime as dt, json, os, sys

# model -> (machines, hours after the run time to be ready and waiting). When the runs come out, measured Dec 22-25 2026:
# the Euro's 00Z and 12Z at 7 h 34 min and its 06Z and 18Z at 6 h 28 min, all hours within about 2 minutes; the AI GFS
# from 3 h 35 min, one hour every 35 seconds. The Canadian (00Z and 12Z only) from 3 h 51 min to 5 h 4 min, more than half
# of it in the last 20 minutes. It gets five machines because the GFS and AI GFS lanes are on at the same time.
LANES = {"ifs": (10, lambda run: 6.0 if run.hour in (6, 18) else 7.1), "aigfs": (5, lambda run: 3.3), "gdps": (5, lambda run: 3.6)}
STEP = {"gdps": 12}                                           # hours between runs, where it is not 6
GIVE_UP = 3.0                                                 # hours after that time; the site build has the run by then

def due(mid, now, table=None):
    """The newest run of this model that is coming in or about to, or None."""
    LANES = table or globals()["LANES"]
    st = STEP.get(mid, 6); t = now.replace(hour=now.hour // st * st, minute=0, second=0, microsecond=0)
    while (now - t).total_seconds() / 3600 < LANES[mid][1](t): t -= dt.timedelta(hours=st)
    return t if (now - t).total_seconds() / 3600 < LANES[mid][1](t) + GIVE_UP else None

def finished(marker, run):
    tag = f"{run:%Y%m%d%H}"; m = marker or {}
    return m.get("tag", "") > tag or (m.get("tag") == tag and m.get("nh") == m.get("all_n"))

def main():
    want, only = os.environ.get("WANT"), os.environ.get("MODEL"); inc = []
    for mid, (n, _) in LANES.items():
        if only and mid not in only.split(","): continue
        if want: run = dt.datetime.fromisoformat(want)
        else:
            import r2read
            run = due(mid, dt.datetime.utcnow())
            if run and finished(r2read.get_json(f"live/lane-{mid}-v.json"), run): print(mid, run, "already finished", file=sys.stderr); run = None
        print(mid, run or "nothing due", file=sys.stderr)
        if run: inc += [{"model": mid, "run": run.isoformat(), "i": i, "n": n} for i in range(n)]
    print("matrix=" + json.dumps({"include": inc}))

if __name__ == "__main__": main()
