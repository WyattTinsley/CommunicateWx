"""How Iowa's Cloudflare address copes with a burst of map tiles, and with a second try."""
import requests, collections, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36", "Referer": "https://communicatewx.com/", "Origin": "https://communicatewx.com"}
S = requests.Session(); S.headers.update(H)
def get(u):
    a = time.time()
    try: r = S.get(u, timeout=40); return r.status_code, r.headers.get("cf-cache-status"), r.headers.get("server"), r.headers.get("retry-after"), (r.text[:120] if r.status_code not in (200, 404) else ""), round(time.time() - a, 1)
    except Exception as e: return type(e).__name__, None, None, None, "", round(time.time() - a, 1)
n = (dt.datetime.utcnow() - dt.timedelta(minutes=30)); stamp = (n - dt.timedelta(minutes=n.minute % 5)).strftime("%Y%m%d%H%M"); B = "https://iem.weather.im"
T = lambda layer, c="cache": [f"{B}/{c}/tile.py/1.0.0/{layer}/7/{x}/{y}.png" for x in range(33, 39) for y in range(50, 54)]
for name, us in (("mosaic now", T("nexrad-n0q-900913")), ("mosaic 10 min ago", T("nexrad-n0q-900913-m10m")), ("mosaic 35 min ago", T("nexrad-n0q-900913-m35m")), ("US by time", T("ridge::USCOMP-N0Q-" + stamp, "c")), ("one radar, latest", T("ridge::BUF-N0B-0")), ("counties", T("uscounties", "c")), ("future", T("hrrr::REFD-F0120-0")), ("satellite", T("goes_east_conus_ch13"))):
    for k in (1, 8):
        with ThreadPoolExecutor(k) as ex: R = list(ex.map(get, us[:8] if k == 1 else us))
        print("TILES", name, f"{k} at once", dict(collections.Counter(r[0] for r in R)), "slowest", max(r[5] for r in R), {r[1:5] for r in R if r[0] not in (200, 404)} and list({r[1:5] for r in R if r[0] not in (200, 404)})[:2], flush=True)
