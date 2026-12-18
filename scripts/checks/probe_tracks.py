"""Hurricane tracks: parse a past storm's ATCF files (no storms are active in December) and save it as the demo."""
import os, sys, json, pathlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tracks, requests
out = pathlib.Path("probe-out"); out.mkdir(exist_ok=True)
for yr, base, bbase in (("2026", tracks.NHC + "/aid_public", tracks.NHC + "/btk"), ("2025", tracks.NHC + "/archive/2025", tracks.NHC + "/archive/2025")):
    for n in range(1, 20):
        sid = f"al{n:02d}{yr}"
        try:
            bb = bbase + ("" if bbase.endswith("btk") else "")
            J = tracks.storm_json(sid, sid, base=base, bbase=bb if yr == "2026" else bbase)
        except Exception as e: print(sid, type(e).__name__, str(e)[:80]); continue
        if not J: continue
        mx = max((p[3] or 0) for p in J["best"]) if J["best"] else 0
        print(sid, "cycle", J["cycle"], "tracks", len(J["tracks"]), sorted(J["tracks"])[:40], "best", len(J["best"]), "max", mx)
        (out / f"{sid}.json").write_text(json.dumps(J, separators=(",", ":")))
