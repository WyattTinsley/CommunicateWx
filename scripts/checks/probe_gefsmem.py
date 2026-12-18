"""GEFS members for the airport meteograms: fetch two hours (one past day 10) and print what came back."""
import os, sys, time, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, models, ens
models.load_airports(); ens.AIRPORTS = [a for a in models.AIRPORTS if a["big"]][:200]
run = ens.GEFSMem.latest_run(dt.datetime.utcnow()); print("run", run)
idx = [i for i, a in enumerate(ens.AIRPORTS) if a.get("id") in ("KDCA", "KORD", "KDEN", "KBOS")] or [0, 1]
for f in (6, 120, 252):
    t = time.time(); F = ens.GEFSMem.load(run, f, ["t2m"]); E = (F or {}).get("_ens")
    if not E: print(f, "nothing"); continue
    print(f"f{f}: {time.time() - t:.1f} s, {len(E['_members'])} members, vars {[k for k in E if k != '_members']}")
    for k in E:
        if k == "_members": continue
        v = E[k][:, idx]; print(f"   {k}: mean {np.nanmean(v):.3f} min {np.nanmin(v):.3f} max {np.nanmax(v):.3f}")
