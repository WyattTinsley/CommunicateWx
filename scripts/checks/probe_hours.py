# Which forecast hours of each model are live on the site, and which are missing.
import requests, time, sys
sys.path.insert(0, "scripts")
man = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=30).json()
import importlib; models = importlib.import_module("models")
for m in man.get("models", []):
    S = models.SOURCES.get(m["id"]); want = getattr(S, "hours", None) if S else None
    have = set(m.get("all", []))
    miss = [h for h in (want or []) if h not in have]
    print(f"{m['id']:8} run {m.get('tag')} live {m.get('nh')}/{m.get('all_n')}  missing {len(miss)}: {miss[:40]}")
