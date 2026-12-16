import sys, datetime as dt, numpy as np; sys.path.insert(0, "scripts"); import models
S = models.SOURCES["aifsens"]; run = S.latest_run(dt.datetime.utcnow()); models.use_run(S, run)
out = S.load(run, 72, None)
for k in ("ps1", "ps3", "pq05", "pq1", "apcp", "t2m"):
    v = out.get(k); print(k, None if v is None else (v.shape, float(np.nanmin(v)), float(np.nanmax(v)), float(np.nanmean(v))))
