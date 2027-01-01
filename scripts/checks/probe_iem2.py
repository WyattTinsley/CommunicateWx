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
import re
def show(t, us, gap=0, h=None):
    out = []
    for u in us:
        try:
            r = requests.get(u, timeout=30, headers=H if h is None else h); out.append(r.status_code)
            if r.status_code >= 400 and not hasattr(show, "d"): show.d = 1; print("TILES body", dict(r.headers), re.sub(r"<[^>]+>|\\s+", " ", r.text)[:900].replace("\n", " "), flush=True)
        except Exception as e: out.append(type(e).__name__)
        time.sleep(gap)
    print("TILES", t, out, flush=True)
us = T("nexrad-n0q-900913-m10m")[:12]
show("new, one by one", us)
show("new, 1 s apart", us, 1)
show("old address, following", [u.replace(B, "https://mesonet.agron.iastate.edu") for u in us])
show("new, plain headers", us, 0, {"User-Agent": "curl/8.5"})
show("json", [B + "/api/1/currents.json?station=BUF", B + "/geojson/sbw.geojson"] * 3)
time.sleep(30)
show("new, after 30 s", us)
