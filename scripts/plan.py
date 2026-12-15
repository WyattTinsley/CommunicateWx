"""Prints the newest complete-enough GFS run (f000 published) for the workflow to share with all shards. Needs only `requests`."""
import datetime as dt, os, requests
now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0) - dt.timedelta(hours=3)
now = now.replace(hour=(now.hour // 6) * 6)
for k in range(8):
    t = now - dt.timedelta(hours=6 * k)
    url = f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{t:%Y%m%d}/{t:%H}/atmos/gfs.t{t:%H}z.pgrb2.0p25.f000.idx"
    try:
        if requests.head(url, timeout=30).status_code == 200:
            break
    except Exception: pass
else:
    raise SystemExit("no GFS run found")
print("run", t.isoformat())
with open(os.environ.get("GITHUB_OUTPUT", "/dev/stdout"), "a") as f: f.write(f"run={t.isoformat()}\n")
