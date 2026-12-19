import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import r2read as _r2   # straight from storage: the public addresses robot-check GitHub's machines
import requests, json, time, datetime as dt
B = "https://maps.communicatewx.com"
r = requests.get(f"{B}/live/live.json", params={"t": time.time()}, timeout=30); print("live.json", r.status_code, r.text[:300])
try: L = r.json()
except Exception: L = {}
print("now", dt.datetime.utcnow().isoformat(), "heartbeat", L.get("heartbeat"), L.get("models"))
r = requests.get(f"{B}/live/models.json", params={"t": time.time()}, timeout=30); print("models.json", r.status_code, len(r.content))
try: M = r.json()
except Exception: M = {"models": []}
for e in M["models"]:
    tag = e["tag"]
    try:
        r = requests.head(f"{B}/h/{e['id']}/{tag}/index.json", timeout=30)
        lm = r.headers.get("last-modified")
    except Exception: lm = "?"
    print(e["id"], tag, e["nh"], "/", e["all_n"], "index modified", lm)
# Pages manifest for comparison
P = (_r2.live_manifest() or {"models": []})
for m in P["models"]: print("pages:", m["id"], m.get("tag"), m.get("nh"), "/", m.get("all_n"), m.get("src"))
