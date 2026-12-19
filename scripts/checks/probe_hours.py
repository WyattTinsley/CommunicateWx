import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import r2read as _r2   # straight from storage: the public addresses robot-check GitHub's machines
# Which forecast hours of each model are live on the site, and which are missing.
import requests, time, sys
sys.path.insert(0, "scripts")
man = (_r2.live_manifest() or {"models": []})
import importlib; models = importlib.import_module("models")
for m in man.get("models", []):
    S = models.SOURCES.get(m["id"]); want = getattr(S, "hours", None) if S else None
    have = set(m.get("all", []))
    miss = [h for h in (want or []) if h not in have]
    print(f"{m['id']:8} run {m.get('tag')} live {m.get('nh')}/{m.get('all_n')}  missing {len(miss)}: {miss[:40]}")
