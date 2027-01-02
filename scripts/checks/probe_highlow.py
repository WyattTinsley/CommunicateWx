"""Makes the trained highs and lows (scripts/blend/highlow.py) for the newest run that's whole and holds them against what's online. Writes nothing to storage."""
import os, subprocess, sys, time; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "lightgbm", "omfiles"], check=True)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + "/blend", R]
import json, numpy as np, daily, highlow, models, proof, r2read, verify, towns
from datetime import datetime, timedelta
class Look:
    """Reads the real storage, keeps what would be written to itself."""
    new = {}
    def get(s, k): return s.new.get(k) or r2read.get_bytes("aimodel/" + k)
    def put(s, k, b, *a, **q): s.new[k] = b.encode() if isinstance(b, str) else b
    def keys(s, q=""): return [o["Key"][8:] for p in r2read._client().get_paginator("list_objects_v2").paginate(Bucket=os.environ["R2_BUCKET"], Prefix="aimodel/" + q) for o in p.get("Contents", [])]
    def drop(s, K): print("would delete", len(K))
st = Look(); t = time.time(); towns.airports(models); A = models.AIRPORTS; ids = [a["id"] for a in A]; L = json.loads(st.get("live.json")); e = next(m for m in L["models"] if m["id"] == "cwxai"); tag = e["mruns"][0]; run = datetime.strptime(tag, "%Y%m%d%H")
la, lo, el = (np.array([np.nan if a[k] is None else a[k] for a in A], float) for k in ("lat", "lon", "elev"))
_a = highlow.abroad
def abroad(*a): t = time.time(); o = _a(*a); print("Canada and ICON:", {m: sum(k[0] == m for k in o) for m in "cdi"}, "hours,", round(time.time() - t), "s;", {k: [round(float(np.nanmin(v)) - 273.15, 1), round(float(np.nanmax(v)) - 273.15, 1), round(float(np.isnan(v).mean()), 3)] for k, v in o.items() if k in ("c_t_42", "i_t_42")}); return o
highlow.abroad = abroad
G, U = highlow.forecast(st, run, ids, la, lo, el * .3048, daily.reports, datetime.utcnow(), 7); print(tag, len(ids), "airports,", round(time.time() - t), "s; missing", np.isnan(G).mean((2)).round(3).tolist())
print("usual miss, high and low:", np.nanmean(U, 1).round(2).tolist(), np.isnan(U).sum()); O = json.loads(st.new["daily/obs.json"])["d"]; print("measured:", {d: len(o) for d, o in list(O.items())[-6:]}); D0 = highlow.first(run).replace(hour=0); E = [[], []]
for s in ("VA", "CO", "WA", "TX", "MN", "FL", "NY", "CA"):
    J = proof.town_file(r2read.get_json, f"aimodel/meteo/cwxai/{tag}/{s}.json")
    for k, i in enumerate(ids):
        if A[k]["st"] != s or not (x := proof.series(J, i)): continue
        for l in range(7):
            v = proof.day_values(x, run, D0 + timedelta(days=l))
            if "hi" in v: E[0].append((l, G[0, l, k] - v["hi"])); E[1].append((l, G[1, l, k] - v["lo"]))
for q in (0, 1): a = np.array(E[q]); print(("high", "low")[q], "trained minus online, by day:", [(round(float(a[a[:, 0] == l, 1].mean()), 2), round(float(abs(a[a[:, 0] == l, 1]).mean()), 2), round(float(abs(a[a[:, 0] == l, 1]).max()), 1)) for l in range(7) if (a[:, 0] == l).any()])
for i in ("KORF", "KDEN", "KSEA", "KMSP", "KMIA"): print(i, G[:, :, ids.index(i)].round(1).tolist())
import io
with np.load(io.BytesIO(st.new["daily/hours.npz"])) as z: a = z["a"]; h = (a[0] > -9000).sum(1); print("airport reports:", len(st.new["daily/hours.npz"]), "bytes;", int((h > 0).sum()), "airports,", int((h >= 22).sum()), "with 22 hours or more; now, F:", {i: (a[:2, z["ids"].tolist().index(i), -2] / 10).tolist() for i in ("KORF", "KDEN", "KMSP", "KMIA")})
