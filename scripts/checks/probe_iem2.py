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
for name, us in (("mosaic", T("nexrad-n0q-900913-m10m")), ("one radar", T("ridge::BUF-N0B-0")), ("counties", T("uscounties", "c"))):
    left = us
    for w in (0, 1, 2, 4):
        time.sleep(w)
        with ThreadPoolExecutor(6) as ex: R = list(zip(left, ex.map(get, left)))
        left = [u for u, r in R if r[0] != 200]
        print("TILES", name, "waited", w, "asked", len(R), "failed", len(left), flush=True)
