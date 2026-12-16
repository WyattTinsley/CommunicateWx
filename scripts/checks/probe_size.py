import requests, time, json
T = {"t": time.time()}
P = requests.get("https://communicatewx.com/data/manifest.json", params=T, timeout=60).json()
try: S = requests.get("https://maps.communicatewx.com/live/models.json", params=T, timeout=30).json().get("models", [])
except Exception: S = []
tot = 0
for e in P["models"] + S:
    if not e.get("hp"): continue
    X = requests.get(f"{e['base']}/h/{e['id']}/{e['tag']}/index.json", params={"v": e.get("v", "")}, timeout=60).json()
    b = sum(sum(L) for _, L in X["h"].values()); tot += b
    print(f"{e['id']:8s} {e.get('src','github'):7s} {e['tag']} hours {len(X['h']):3d}  {b/1e9:.2f} GB")
print(f"TOTAL one run of everything: {tot/1e9:.2f} GB")
