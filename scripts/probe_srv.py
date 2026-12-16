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
P = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=30).json()
for m in P["models"]: print("pages:", m["id"], m.get("tag"), m.get("nh"), "/", m.get("all_n"), m.get("src"))
