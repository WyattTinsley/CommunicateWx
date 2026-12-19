import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import r2read as _r2   # straight from storage: the public addresses robot-check GitHub's machines
import requests, time, json
T = {"t": time.time()}
P = (_r2.live_manifest() or {"models": []})
try: S = (_r2.get_json("live/models.json") or {}).get("models", [])
except Exception: S = []
tot = 0
for e in P["models"] + S:
    if not e.get("hp"): continue
    X = requests.get(f"{e['base']}/h/{e['id']}/{e['tag']}/index.json", params={"v": e.get("v", "")}, timeout=60).json()
    b = sum(sum(L) for _, L in X["h"].values()); tot += b
    print(f"{e['id']:8s} {e.get('src','github'):7s} {e['tag']} hours {len(X['h']):3d}  {b/1e9:.2f} GB")
print(f"TOTAL one run of everything: {tot/1e9:.2f} GB")
