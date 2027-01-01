"""Does Iowa's data site answer browsers, at its old address and its Cloudflare one? Status, redirect, CORS header, seconds for every kind of request the site makes."""
import time, requests, datetime as dt
now = dt.datetime.utcnow(); t = (now - dt.timedelta(minutes=40)).strftime("%Y-%m-%dT%H:%MZ"); stamp = (now - dt.timedelta(minutes=30)).strftime("%Y%m%d%H"); z = f"{now - dt.timedelta(hours=14):%Y%m%d}1200"
P = ["/cache/tile.py/1.0.0/nexrad-n0q-900913/5/8/12.png", "/c/tile.py/1.0.0/nexrad-n0q-900913/5/8/12.png", "/cache/tile.py/1.0.0/nexrad-n0q-900913-m05m/5/8/12.png", f"/cache/tile.py/1.0.0/ridge::USCOMP-N0Q-{stamp}00/5/8/12.png",
     "/cache/tile.py/1.0.0/q2-p24h-900913/5/8/12.png", "/c/tile.py/1.0.0/uscounties/7/34/48.png", "/cache/tile.py/1.0.0/hrrr::REFD-F0060-0/5/8/12.png", f"/json/radar.py?operation=available&start={t}", f"/json/radar.py?operation=list&product=N0B&radar=BUF&start={t}&end={now:%Y-%m-%dT%H:%MZ}",
     "/geojson/sbw.geojson", "/api/1/currents.json?station=BUF", "/api/1/vtec/county_zone.geojson", f"/json/raob.py?ts={z}", "/geojson/cli.py?dt=2026-12-30", "/data/gis/images/4326/hrrr/refp_1080.json", "/cgi-bin/request/asos.py?station=BOS&data=tmpf&hours=3&format=onlycomma&tz=Etc/UTC"]
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1", "Origin": "https://communicatewx.com", "Referer": "https://communicatewx.com/"}
for p in P:
    for h in ("https://iem.weather.im", "https://mesonet.agron.iastate.edu"):
        for who, H in (("browser", UA), ("python", {})):
            a = time.time()
            try: r = requests.get(h + p, headers=H, timeout=40, allow_redirects=False); print(f"{h[8:15]} {who:7} {r.status_code} cors={r.headers.get('access-control-allow-origin')} {r.headers.get('content-type')} {len(r.content)}b cache={r.headers.get('cache-control')}/{r.headers.get('cf-cache-status')} {time.time() - a:.1f}s {r.headers.get('location', '')[:30]} {p[:90]}", flush=True)
            except Exception as e: print(h[8:15], who, type(e).__name__, f"{time.time() - a:.1f}s", p[:90], flush=True)
