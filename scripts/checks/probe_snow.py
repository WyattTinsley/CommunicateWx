"""Which models have total-snow / total-precip maps live (and for which hours)?"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
import r2read as _r2   # straight from storage: the public addresses robot-check GitHub's machines
import os, sys, json, requests, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
man = (_r2.live_manifest() or {"models": []})
for m in man["models"]:
    P = {p["id"]: p for p in m.get("params", [])}
    for pid in ("snow_tot", "snow_kuch", "qpf_tot", "qpf24", "snow24"):
        p = P.get(pid)
        if not p: print(f"{m['id']:8} {pid:9} MISSING"); continue
        r = p.get("regions") or {}
        c = r.get("conus") or r.get("na") or next(iter(r.values()), [])
        print(f"{m['id']:8} {pid:9} conus hours {len(c) if isinstance(c, list) else c} regions {len(r)}")
import r2read
L = r2read.get_json("live/models.json") or {}
for m in L.get("models", []):
    P = {p["id"]: p for p in m.get("params", [])}
    for pid in ("snow_tot", "snow_kuch", "qpf_tot", "ptype", "t2m"):
        p = P.get(pid); r = (p or {}).get("regions") or {}
        print(f"SERVER {m['id']:6} {m.get('tag')} {pid:9}", "MISSING" if not p else {k: len(v) if isinstance(v, list) else v for k, v in r.items()})
