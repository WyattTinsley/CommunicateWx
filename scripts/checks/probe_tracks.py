"""Hurricane tracks demo: the strongest 2026 Atlantic storm, as the models saw it about 3 days before its peak."""
import os, sys, json, pathlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tracks
out = pathlib.Path("probe-out"); out.mkdir(exist_ok=True)
best = None
for n in range(1, 11):
    sid = f"al{n:02d}2026"
    try: B = tracks.parse(tracks.get(f"{tracks.NHC}/btk/b{sid}.dat"))
    except Exception as e: print(sid, "no best track", e); continue
    pts = [(c, B[c]["BEST"][0][3] or 0) for c in sorted(B) if "BEST" in B[c]]
    if not pts: continue
    pk = max(pts, key=lambda x: x[1]); print(sid, "peak", pk)
    if not best or pk[1] > best[2]: best = (sid, pk[0], pk[1])
sid, pc, v = best
import datetime as dt
at = (dt.datetime.strptime(pc, "%Y%m%d%H") - dt.timedelta(hours=72)).strftime("%Y%m%d%H")
names = {}
try:
    import requests, re
    t = tracks.get(f"{tracks.NHC}/btk/b{sid}.dat"); nm = [l.split(",")[27].strip() for l in t.splitlines() if len(l.split(",")) > 27 and l.split(",")[27].strip()]
    names[sid] = nm[-1].title() if nm else sid.upper()
except Exception: names[sid] = sid.upper()
J = tracks.storm_json(sid, names[sid], {"classification": "demo", "peak": v}, at=at)
print("DEMO", sid, names[sid], "cycle", J["cycle"], "tracks", len(J["tracks"]), "best", len(J["best"]), "peak", v)
(out / "tracks-demo.json").write_text(json.dumps(J, separators=(",", ":")))
print("DEMOJSON " + json.dumps(J, separators=(",", ":")))
