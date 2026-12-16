import requests, json, sys, datetime as dt
sys.path.insert(0, "scripts"); import models
run = dt.datetime.utcnow().replace(hour=6, minute=0, second=0, microsecond=0)
S = models.SOURCES["ifs"]; models.use_run(S, run)
print("hours", S.hours)
for f in (0, 6, 90):
    rows = S.index(run, f); print(f, "rows", None if rows is None else len(rows))
    if rows and f == 6:
        have = {(r["param"], r.get("levtype"), r.get("levelist")) for r in rows}
        for k, v in S.fields.items():
            ok = any(p == v[0] and lt == v[1] and (len(v) < 3 or lv == str(v[2])) for p, lt, lv in have)
            print("  ", k, v, "OK" if ok else "MISSING")
        print("   ptype", any(p == "ptype" for p, _, _ in have))
print("latest_run", S.latest_run(dt.datetime.utcnow()))
