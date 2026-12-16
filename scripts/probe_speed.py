# Time the server's fast pass for GFS on 2 CPUs (like the Hetzner CPX22).
import os, sys, time, datetime as dt, pathlib, resource
os.sched_setaffinity(0, {0, 1})
sys.path.insert(0, "scripts"); sys.path.insert(0, "server")
os.environ["CWX_STATE"] = "/tmp/cwx"
import models, watcher
S = models.SOURCES["gfs"]; now = dt.datetime.utcnow()
run = S.latest_run(now); print("run", run)
C = pathlib.Path("/tmp/cwx/mcache")
watcher._regions("fast")
t = time.time(); notes = models.render_hours("gfs", C / "frames", run, [0], C, procs=2); print("hour 0 (incl. totals setup)", round(time.time() - t), "s", notes[:3])
for hrs in ([6], [12, 18]):
    t = time.time(); notes = models.render_hours("gfs", C / "frames", run, hrs, C, procs=2); print("hours", hrs, round(time.time() - t), "s", notes[:3])
import shutil
t = time.time(); entry, n = models.assemble("gfs", pathlib.Path("/tmp/cwx/out/site/data/models"), run, C, S.hours); print("assemble", round(time.time() - t), "s")
fr = list((C / "frames" / "gfs").rglob("*.webp")); print("frames", len(fr), "per hour ~", len(fr) // 4)
import collections; print(collections.Counter(p.parts[-3] for p in fr).most_common(30))
watcher._regions("full")
for f in [6]: (C / "gfs" / "pts" / f"{f:03d}.npz").unlink(missing_ok=True)
t = time.time(); models.render_hours("gfs", C / "frames", run, [6], C, procs=2); print("full pass one hour", round(time.time() - t), "s")
print("peak MB (children)", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)
