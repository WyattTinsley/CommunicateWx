import sys, os, time, datetime as dt, numpy as np; sys.path.insert(0, "scripts"); import models, accum
os.environ["CWX_ACC_DIR"] = "/tmp/acc"
S = models.SOURCES["gdps"]; run = S.latest_run(dt.datetime.utcnow()); print("run", run)
t = time.time(); F = S.load(run, 24, [p for p in set(sum((p["need"] for p in models.model_params(S)), [])) if p in S.fields or p in S.derived]); print("map fields f024", sorted(F), round(time.time() - t), "s")
hrs = [0, 6, 12, 18, 24, 30, 36, 42, 48]
t = time.time(); bad = accum.ensure("gdps", run, hrs, procs=2); print("totals records", round(time.time() - t), "s", bad)
tot, la, lo = accum.totals("gdps", run, hrs, 48)
for k, v in tot.items(): print("  total", k, float(np.nanmax(v)), float(np.nanmean(v)))
print("params", [p["id"] for p in models.model_params(S) if p["id"] in accum.KEYS])
