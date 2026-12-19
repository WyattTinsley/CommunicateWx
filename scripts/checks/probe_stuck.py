"""Which models look stuck: for each model on the live site, its run, how many hours are live, how old the run is,
and the server/storage copies. Also prints the server status and the last plan/shard notes."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import r2read as _r2   # straight from storage: the public addresses robot-check GitHub's machines
import os, sys, json, time, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import requests, r2read

man = (_r2.live_manifest() or {"models": []})
now = dt.datetime.now(dt.timezone.utc)
print("manifest built", man.get("built") or man.get("at") or man.get("updated"))
for m in man.get("models", []):
    tag = m.get("tag") or ""
    try: age = (now - dt.datetime.strptime(tag[:10], "%Y%m%d%H").replace(tzinfo=dt.timezone.utc)).total_seconds() / 3600
    except Exception: age = None
    extra = {k: m.get(k) for k in ("alt", "srv", "src", "nh_srv", "m_n", "mbase", "ens", "hourly") if k in m}
    prev = [(p.get("tag"), p.get("nh")) for p in (m.get("prev") or [])][:4] if isinstance(m.get("prev"), list) else m.get("prev")
    print(f"{m.get('id'):9} run {tag} age {age and round(age,1)}h live {m.get('nh')}/{m.get('all_n')} prev {prev} {json.dumps(extra)[:300]}")
for e in man.get("ens", []) if isinstance(man.get("ens"), list) else []:
    print("ENS", json.dumps(e)[:300])
print("TOPKEYS", list(man.keys()))
s = r2read.get_json("live/status.json") or {}
print("SERVER at", s.get("at"), "started", s.get("started"), "procs", s.get("procs"), "ahead", s.get("ahead"))
print("STATE", json.dumps(s.get("state"))[:1500])
for l in (s.get("log") or [])[-30:]: print("LOG", l[:250].replace("\n", " | "))
