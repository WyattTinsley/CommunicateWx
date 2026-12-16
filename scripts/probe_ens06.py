import sys, datetime as dt; sys.path.insert(0, "scripts"); import models
now = dt.datetime.utcnow()
for mid in ("eps", "aifsens", "ifs"):
    S = models.SOURCES[mid]; r = S.latest_run(now); models.use_run(S, r); print(mid, r, len(S.hours), S.hours[-1])
