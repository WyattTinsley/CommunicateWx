"""What maps.communicatewx.com returns to a GitHub machine for the JSON files the builds read."""
import requests, time
for u in ["https://maps.communicatewx.com/live/live.json", "https://maps.communicatewx.com/live/models.json",
          "https://maps.communicatewx.com/h/gfs/2026121700/index.json", "https://maps.communicatewx.com/h/gdps/2026121700/index.json",
          "https://maps.communicatewx.com/h/aigfs/2026121700/index.json", "https://maps.communicatewx.com/srv/live.json"]:
    for ua in ("python-requests", "Mozilla/5.0"):
        try:
            r = requests.get(u, params={"t": time.time()}, headers={"User-Agent": ua}, timeout=30)
            print(r.status_code, ua[:8], u[30:], "|", r.headers.get("content-type"), "| server:", r.headers.get("server"), "cf-mitigated:", r.headers.get("cf-mitigated"), "|", r.text[:160].replace("\n", " "))
        except Exception as e: print("ERR", u, e)
