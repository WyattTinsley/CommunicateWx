"""Checks the lock, storm and grading rules of scripts/proof.py on made-up numbers. Nothing online is touched: python scripts/checks/test_proof.py"""
import datetime as dt, json, os, sys, tempfile
os.environ["VERIF_LOCAL"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import proof, verify
D = dt.datetime; T0 = D(2026, 12, 28)
ids = verify.SAMPLE; meta = [{"id": i, "n": i, "lat": 40 + n * .1, "lon": -90 + n * .1} for n, i in enumerate(ids)]
HOURS = list(range(0, 385, 6)); off = {"gfs": 3, "ifs": 2, "aifs": 1, "aigfs": 4, "gefs": 5, "gdps": 6, "ukmo": 7}
def read(k):
    now = read.now; tag = (now - dt.timedelta(hours=6)).strftime("%Y%m%d") + "18"
    if k == "site/manifest.json": return {"ap": {"XX": {"airports": meta}}, "models": [{"id": m, "tag": tag, "nh": 5, "all_n": 5, "meteo": ["XX"]} for m in off]}
    if k.startswith("meteo/") and tag in k:
        m = k.split("/")[1]; v = {"t2m": [40 + off[m]] * 65, "qpft": [h * .01 for h in HOURS], "snow": [h * .1 for h in HOURS]}
        if m == "gfs": v["tmax"] = [50 + off[m]] * 65; v["tmin"] = [30 + off[m]] * 65
        return {"run": verify.tag_time(tag).isoformat(), "hours": HOURS, "airports": {i: {"v": v} for i in ids}}
def nws(want):
    d = read.now.replace(hour=0); z = lambda x: x.isoformat() + "+00:00"; day = lambda k, h, n: z(d + dt.timedelta(days=k, hours=h)) + f"/PT{n}H"
    return {i: {"maxTemperature": {"values": [{"validTime": day(k, 13, 13), "value": 10} for k in range(7)]}, "minTemperature": {"values": [{"validTime": day(k, 1, 14), "value": 0} for k in range(7)]},
                "quantitativePrecipitation": {"values": [{"validTime": z(d) + "/P8DT6H", "value": 25.4 * 8.25}]}, "snowfallAmount": {"values": []}} for i in want}
def cli(day): return {"features": [{"properties": {"station": i, "high": 51, "low": 31, "precip": .24, "snow": 2.4 if i != ids[0] else "M"}} for i in ids]}
good = lambda b, base: [{"by": "DigiCert", "at": read.now.isoformat() + "Z", "file": base}]
led, state = [], {}
for k in range(8):
    read.now = T0 + dt.timedelta(days=k, hours=0, minutes=20)
    proof.lock(read.now, led, read, nws, good if k != 2 else lambda b, base: [{"by": "DigiCert", "at": (read.now + dt.timedelta(hours=9)).isoformat() + "Z", "file": base}])
    n = len(led); proof.lock(read.now, led, read, nws, good); assert len(led) == n, "a day is locked once"
    out = proof.publish(read.now, led, state, cli)
assert [x["before"] for x in led[1:]] == [x["sha256"] for x in led[:-1]], "each lock names the one before"
L = json.loads(proof.get_raw(led[0]["file"])); g = L["models"]["ifs"]["f"][ids[5]]
assert g["hi"][0] == 52 and g["lo"][0] == 32 and g["pr"][0] == .24 and g["sn"][0] == 2.4, g          # the GFS's daytime peak, moved by the difference
assert L["models"]["nws"]["f"][ids[5]]["hi"][0] == 50 and L["models"]["nws"]["f"][ids[5]]["pr"][0] == 1.0
late = led[2]; assert not proof.in_time(late)
w = out["weeks"][0]; assert w["from"] == "2026-12-28" and not w["done"] and len(w["graded"]) == 6, w["graded"]
r = w["r"]["1"]["hi"]; assert r["win"] == ["aifs"] and dict((m, a) for m, a, _ in r["m"])["gfs"] == 2 and r["n"] == 5 * len(ids), r     # the late lock's day isn't graded
assert w["r"]["1"]["sn"]["n"] == 5 * (len(ids) - 1), "a missing snow report is left out"
s = [x["storms"] for x in led]; assert len(s[0]) == 1 and s[0][0]["kind"] == "sn" and not s[1] and not s[2] and s[3], [len(x) for x in s]
st = next(x for x in out["storms"] if x["id"] == s[0][0]["id"]); assert st["done"] and st["ahead"][0][1] == 0, st["ahead"]
read.now += dt.timedelta(hours=16); out = proof.publish(read.now, led, state, cli); assert out["weeks"][0]["done"] and out["wins"]["aifs"]["hi"] == 1
p = os.path.join(os.environ["VERIF_LOCAL"], led[1]["file"]); b = open(p).read(); open(p, "w").write(b.replace("52", "51")); assert len(proof.publish(read.now, led, {}, cli)["weeks"][-1]["graded"]) == 7
assert proof.publish(read.now, led, {}, cli)["weeks"][0]["r"]["1"]["hi"]["n"] == 5 * len(ids), "a changed lock file is never graded"
# the mix with the Weather Service: close to its parts, works with models missing, and falls back to halfway
import nwsmix
one = lambda v: {"f": {"KBOS": {"hi": [v] * 7, "lo": [v - 15] * 7}}}
for M in ({"nws": one(40), "cwxai": one(42), "aifs": one(41), "gfs": one(43), "hrrr": one(41), "ifs": one(40)}, {"nws": one(40), "cwxai": one(42)}):
    m = nwsmix.mix(dt.datetime(2027, 1, 1), M, {}.get, {}.get)["KBOS"]; assert all(36 < x < 46 for x in m["hi"]) and all(20 < x < 32 for x in m["lo"]) and m["hi"][2:] == [41] * 5, m
for v, lo, hi in ((0, 0, 0), (.3, .1, .6), (1.5, .7, 2)):
    M = {m: {"f": {"KBOS": {"hi": [40] * 7, "lo": [30] * 7, "pr": [v, v] + [None] * 5}}} for m in ("nws", "cwxai", "gfs")}; p = nwsmix.mix(dt.datetime(2027, 1, 1), M, {}.get, {}.get)["KBOS"]["pr"]; assert len(p) == 7 and p[2:] == [None] * 5 and all(lo <= x <= hi for x in p[:2]), p
M = {"nws": one(40), "cwxai": one(42)}
assert proof.combined(dt.datetime(2027, 1, 1), M, None) == proof.both(M["cwxai"]["f"], M["nws"]["f"])
W = nwsmix.misses(dt.datetime(2027, 2, 1), lambda d: {"KBOS": [40, 25, 0, 0]}, lambda d: {"models": {"nws": one(42)}}); assert abs(W["nws", "KBOS", "hi", 0] - .8 * 60 / 35) < 1e-9, W
# with the 18Z runs and the airport reports: used when they are all there, the first set of trees when one is missing
M = {"nws": one(40), "cwxai": one(42), "aifs": one(41), "gfs": one(43), "hrrr": one(41), "ifs": one(40)}; I = {"gfs12": one(43), "hrrr12": one(41), "hrrr36": {"f": {"KBOS": {"lo": [None, 26]}}}, "air": {"KBOS": [-6, 10, 2, 0, 28]}}; go = lambda **k: nwsmix.mix(dt.datetime(2027, 1, 1), {**M, **k}, {}.get, {}.get)["KBOS"]
assert set(nwsmix.fresh({**M, "_in": I}, {}, "KBOS", "lo", 0, 26)[1:]) == {"lo0a"} and nwsmix.fresh({**M, "_in": {"gfs12": one(4)}}, {}, "KBOS", "hi", 0, 41) is None
m = go(_in=I); assert all(36 < x < 46 for x in m["hi"]) and all(20 < x < 32 for x in m["lo"]) and m["lo"] != go()["lo"], m
assert go(_in={"air": I["air"]}) == go()
a = proof.airport(dt.datetime(2027, 1, 1), ["KBOS", "KXYZ"], lambda: "station,valid,tmpf,dwpf,sknt,skyc1,skyc2,skyc3\nBOS,2026-12-31 22:10,30,20,5,CLR,,\nBOS,2026-12-31 22:54,29,21,6,FEW,BKN,\nXYZ,2026-12-31 22:54,M,21,6,FEW,BKN,\n"); assert a == {"KBOS": [29, 21, 6, .8]}, a
# our own town files: the whole one under its locked name when Plus is on, the free one when that isn't there
on, name = proof.plus.on, proof.plus.name; proof.plus.on, proof.plus.name = lambda: True, lambda f: f + "!"
assert proof.town_file({"aimodel/a!": 1, "aimodel/a": 2}.get, "aimodel/a") == 1 and proof.town_file({"aimodel/a": 2}.get, "aimodel/a") == 2 and proof.town_file({"meteo/a!": 1, "meteo/a": 2}.get, "meteo/a") == 2
proof.plus.on, proof.plus.name = on, name
print("proof.py: all checks passed")
