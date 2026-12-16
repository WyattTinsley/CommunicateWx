import requests, json, time, datetime as dt
B = "https://maps.communicatewx.com"
L = requests.get(f"{B}/live/live.json", params={"t": time.time()}, timeout=30).json()
print("now", dt.datetime.utcnow().isoformat(), "heartbeat", L.get("heartbeat"), L.get("models"))
M = requests.get(f"{B}/live/models.json", params={"t": time.time()}, timeout=30).json()
for e in M["models"]:
    tag = e["tag"]
    try:
        r = requests.head(f"{B}/h/{e['id']}/{tag}/index.json", timeout=30)
        lm = r.headers.get("last-modified")
    except Exception: lm = "?"
    print(e["id"], tag, e["nh"], "/", e["all_n"], "index modified", lm)
# Pages manifest for comparison
P = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=30).json()
for m in P["models"]: print("pages:", m["id"], m.get("tag"), m.get("nh"), m.get("src"))
