"""Which AIGEFS forecast hours exist on NOMADS for recent runs (member 000 and 030, sfc and pres)."""
import requests, datetime as dt
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigefs/prod"
now = dt.datetime.utcnow()
for back in (0, 6, 12, 18, 24):
    t = now - dt.timedelta(hours=back); t = t.replace(hour=t.hour // 6 * 6, minute=0, second=0, microsecond=0)
    row = []
    for f in (0, 120, 240, 246, 252, 264, 288, 294, 300, 336, 360, 384):
        ok = []
        for m in ("000", "030"):
            for k in ("sfc", "pres"):
                u = f"{B}/aigefs.{t:%Y%m%d}/{t:%H}/mem{m}/model/atmos/grib2/aigefs.t{t:%H}z.{k}.f{f:03d}.grib2.idx"
                try: ok.append(requests.head(u, timeout=20).status_code == 200)
                except Exception: ok.append(False)
        row.append(f"f{f:03d}:{''.join('Y' if x else '.' for x in ok)}")
    print(f"{t:%Y-%m-%d %HZ}", " ".join(row), flush=True)
