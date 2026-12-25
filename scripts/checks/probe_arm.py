"""Times real GFS hours (North America + CONUS maps, as the always-on server draws them) with 2 and 4 processes. Uploads nothing."""
import datetime as dt, json, os, pathlib, platform, resource, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import models, pack
print("MACHINE", platform.machine(), os.cpu_count(), flush=True)
print(subprocess.run("lscpu | grep -E 'Model name|Vendor|Thread|MHz'", shell=True, capture_output=True, text=True).stdout, flush=True)
_real = models._work_tagged
def timed(a):
    c0 = resource.getrusage(resource.RUSAGE_SELF); t0 = time.time(); r = _real(a); c1 = resource.getrusage(resource.RUSAGE_SELF)
    print("SHARE", json.dumps(dict(f=a[2], n=len(a[4]), wall=round(time.time() - t0, 1), cpu=round(c1.ru_utime + c1.ru_stime - c0.ru_utime - c0.ru_stime, 1), t0=round(t0, 1))), flush=True)
    return r
models._work_tagged = timed
T = pathlib.Path(tempfile.mkdtemp()); C = T / "cache"; F = T / "frames"
S = models.SOURCES["gfs"]; run = S.latest_run(dt.datetime.utcnow()) if not os.environ.get("RUN") else dt.datetime.fromisoformat(os.environ["RUN"])
models.use_run(S, run); models.build_regions(); models._ONLY_REGIONS.clear(); models._ONLY_REGIONS.update({"na", "conus"})
print("RUN", run, flush=True); prev = None
def go(hrs, p, label):
    global prev
    t0 = time.time(); notes = models.render_hours("gfs", F, run, hrs, C, procs=p, split=True); t1 = time.time()
    entry, _ = models.assemble("gfs", T / "site", run, C, S.hours)
    prev, w, _r = pack.build_hour_packs(entry, F, T / "packs", f"{run:%Y%m%d%H}", prev); t2 = time.time()
    n = sum(1 for h in hrs for _ in F.glob(f"gfs/*/*/{h:03d}.webp")); mb = sum(x.stat().st_size for x in (T / "packs").rglob("*.pk")) / 1e6
    print("RESULT", label, json.dumps(dict(hours=hrs, procs=p, draw=round(t1 - t0, 1), pack=round(t2 - t1, 1), maps=n, packs_mb=round(mb, 1), written=w)), notes[:4], flush=True)
go([24], 4, "warmup")
for h, p in ((30, 2), (36, 4), (42, 2), (48, 4), (54, 2), (60, 4)): go([h], p, "one-hour")
go([66, 72], 2, "two-hours")
print("RSS_MB children max", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)
