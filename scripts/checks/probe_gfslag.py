"""Where does each GFS forecast hour show up first? Watches NOMADS, NOAA's Amazon and Google copies while a run comes in
and prints the time each hour's index was first seen at each (run it about 3.5 to 4.5 hours after 00, 06, 12 or 18Z)."""
import concurrent.futures as cf, datetime as dt, requests, time
now = lambda: dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
t = now() - dt.timedelta(hours=3); run = t.replace(hour=t.hour // 6 * 6, minute=0, second=0, microsecond=0)
P = f"gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f"
SRC = {"nomads": "https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs/prod/", "aws": "https://noaa-gfs-bdp-pds.s3.amazonaws.com/", "gcs": "https://storage.googleapis.com/global-forecast-system/"}
S = requests.Session(); seen = {}; T0 = time.time()
def look(a):
    s, h = a
    try: r = S.head(f"{SRC[s]}{P}{h:03d}.idx", timeout=10); return a, r.status_code, r.headers.get("last-modified", "")[17:25]
    except Exception as e: return a, type(e).__name__, ""
first = True
with cf.ThreadPoolExecutor(6) as ex:
    while time.time() - T0 < 50 * 60:
        todo = []
        for s in SRC:
            miss = [h for h in range(0, 385, 6) if (s, h) not in seen]; todo += [(s, h) for h in (miss if first else miss[:3])]
        if not todo: break
        for a, code, lm in ex.map(look, todo):
            if code == 200: seen[a] = 1; print(f"{now():%H:%M:%S} {'already ' if first else 'new     '}{a[0]:7} f{a[1]:03d} posted {lm}", flush=True)
            elif code not in (404, 403): print(f"{now():%H:%M:%S} {a} {code}", flush=True)
        first = False; time.sleep(8)
