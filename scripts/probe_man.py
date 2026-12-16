import requests, json, time
r = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=60); M = r.json()
print("total", len(r.content))
for k, v in M.items(): print(k, len(json.dumps(v)))
for m in M["models"]:
    print(m["id"], len(json.dumps(m)), {k: len(json.dumps(v)) for k, v in m.items() if len(json.dumps(v)) > 2000})
