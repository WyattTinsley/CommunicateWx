"""Which models have total-snow / total-precip maps live (and for which hours)?"""
import os, sys, json, requests, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
man = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=30).json()
for m in man["models"]:
    P = {p["id"]: p for p in m.get("params", [])}
    for pid in ("snow_tot", "snow_kuch", "qpf_tot", "qpf24", "snow24"):
        p = P.get(pid)
        if not p: print(f"{m['id']:8} {pid:9} MISSING"); continue
        r = p.get("regions") or {}
        c = r.get("conus") or r.get("na") or next(iter(r.values()), [])
        print(f"{m['id']:8} {pid:9} conus hours {len(c) if isinstance(c, list) else c} regions {len(r)}")
