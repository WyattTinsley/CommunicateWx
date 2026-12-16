import requests, json, datetime as dt
H = {"Origin": "https://communicatewx.com"}
now = dt.datetime.utcnow()
for u in [f"https://mesonet.agron.iastate.edu/json/radar.py?operation=available&start={now:%Y-%m-%dT%H:%MZ}",
          f"https://mesonet.agron.iastate.edu/json/radar.py?operation=products&radar=AKQ&start={now:%Y-%m-%dT%H:%MZ}",
          f"https://mesonet.agron.iastate.edu/json/radar.py?operation=list&radar=AKQ&product=N0B&start={(now-dt.timedelta(hours=1)):%Y-%m-%dT%H:%MZ}&end={now:%Y-%m-%dT%H:%MZ}",
          "https://api.weather.gov/alerts/active?status=actual&message_type=alert"]:
    r = requests.get(u, headers={**H, "User-Agent": "communicatewx probe"}, timeout=60)
    print("\n", u, r.status_code, "ACAO:", r.headers.get("access-control-allow-origin"), len(r.content))
    t = r.text; print(t[:700])
for u in ["https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/ridge::AKQ-N0B-0/7/36/49.png","https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/ridge::AKQ-N0U-0/7/36/49.png","https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/ridge::AKQ-N0S-0/7/36/49.png","https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/ridge::AKQ-N0C-0/7/36/49.png","https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0/ridge::AKQ-N0G-0/7/36/49.png","https://basemaps.cartocdn.com/dark_nolabels/7/36/49.png","https://basemaps.cartocdn.com/dark_only_labels/7/36/49.png"]:
    r = requests.get(u, headers=H, timeout=60); print(u.split("1.0.0/")[-1], r.status_code, r.headers.get("content-type"), len(r.content), "ACAO", r.headers.get("access-control-allow-origin"))
