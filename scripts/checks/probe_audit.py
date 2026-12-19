"""What every model shows on the site: newest run, hours per map for the big maps, regions and states, from GitHub and the server."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import r2read as _r2   # straight from storage: the public addresses robot-check GitHub's machines
import requests, time, json, datetime as dt, collections
T = {"t": time.time()}
P = (_r2.live_manifest() or {"models": []})
try: S = (_r2.get_json("live/models.json") or {}).get("models", [])
except Exception as e: S = []; print("no server models.json", e)
try:
    st = (_r2.get_json("live/status.json") or {})
    print("server started", st["started"], "at", st["at"]); [print("  LOG", l[:220]) for l in st["log"][-40:]]
except Exception as e: print("no status", e)
now = dt.datetime.utcnow()
def summ(e, who):
    reg = {r["id"]: r.get("group", "") for r in e.get("regions", [])}
    nh = e.get("all_n") or len(e.get("hours", []) or [])
    print(f"\n== {e['id']} [{who}] tag {e.get('tag')} run {e.get('run')} age {(now - dt.datetime.fromisoformat(e['run'])).total_seconds()/3600:.1f}h nh {e.get('nh')}/{nh} params {len(e.get('params', []))} regions {len(reg)}")
    for p in e.get("params", []):
        g = collections.defaultdict(list)
        for r, h in (p.get("regions") or {}).items(): g[reg.get(r, "?")].append(len(h))
        print(f"   {p['id']:<12}", "  ".join(f"{k[:6]}:{len(v)}r min{min(v)} max{max(v)}" for k, v in sorted(g.items())))
for e in P["models"]: summ(e, "github")
for e in S: summ(e, "server")
