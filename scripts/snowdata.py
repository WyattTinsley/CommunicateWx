"""The Snow pages' numbers (snow.html, snow-totals.html, snow-race.html), as one small file on R2: x/snow.json.

  states  the chance of at least an inch of snow in the next 7 days, for every town in the ensembles, by state (lower 48).
          Every ensemble run counts once: the Euro AI, Euro, Canadian and AI GFS ensembles, about 150 runs in all.
  reports snowfall reports from the last 48 hours (National Weather Service local storm reports, from Iowa State's IEM)
  race    snow since July 1 against normal, from the NWS daily climate reports (also from IEM)

Run by .github/workflows/snowdata.yml every hour. A part that can't be read keeps the last good copy for a day, with its own time."""
import datetime as dt, gzip, json, os, re, sys, time, pathlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import r2read

IEM = "https://iem.weather.im/"
SKIP = {"AK", "HI", "PR", "VI", "GU", "AS", "MP"}
ENS = ["aifsens", "eps", "geps", "aigefs"]
DAYS = 7
now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
ts = lambda t: int(t.replace(tzinfo=dt.timezone.utc).timestamp())
KEY = "x/snow.json"

def members(m):
    """{airport: (runs x steps snow in inches, step start times, step end times, name, state)} for one ensemble's newest complete run that covers the week."""
    E = m["ensmeteo"]; out = {}
    for tag in E.get("runs") or [E["tag"]]:
        run = dt.datetime.strptime(tag, "%Y%m%d%H"); base = f"{m['base']}/ens/{m['id']}/{tag}/"
        ix = r2read.get_json(base + "index.json")
        if not ix: continue
        with ThreadPoolExecutor(8) as ex: got = list(ex.map(lambda s: (s, r2read.get_json(base + s["st"] + "/snow.json")), [s for s in ix["states"] if s["st"] not in SKIP]))
        got = [(s, d) for s, d in got if d]
        if not got: continue
        if run + dt.timedelta(hours=max(got[0][1]["hours"])) < now + dt.timedelta(days=DAYS, hours=-12): continue      # doesn't reach the end of the week: try the run before
        for s, d in got:
            nm = {a["id"]: a["n"] for a in s["airports"]}; H = d["hours"]
            end = [run + dt.timedelta(hours=h) for h in H]; beg = [run + dt.timedelta(hours=(H[i - 1] if i else h)) for i, h in enumerate(H)]
            for a, rows in d["ap"].items():
                x = np.array([[v if v is not None else np.nan for v in r] for r in rows], "float32") / d["scale"]
                x = x[np.isfinite(x[:, 1:]).any(1)]                      # a run that never arrived is left out, not counted as no snow
                if len(x): out[a] = (np.nan_to_num(x), beg, end, nm.get(a, a), s["st"])
        print(m["id"], tag, len(out), "towns", flush=True); return tag, out
    print(m["id"], "no run covers the week", flush=True); return None, {}

def iem(path, params):
    for k in range(3):                                                 # IEM is sometimes slow for a minute
        try:
            r = requests.get(IEM + path, params=params, timeout=40); r.raise_for_status(); return r.json()["features"]
        except Exception as e:
            if k == 2: raise
            print(path, type(e).__name__, "trying again", flush=True); time.sleep(8)

def states(man):
    M = {m["id"]: m for m in man.get("models", []) if m.get("ensmeteo") and m["id"] in ENS}
    got = {k: members(M[k]) for k in ENS if k in M}; got = {k: v for k, v in got.items() if v[1]}
    if not got: raise RuntimeError("no ensemble covers the week")
    stop = now + dt.timedelta(days=DAYS); st = {}
    for a in sorted({a for _, d in got.values() for a in d}):
        tot, runs, per, name, s = [], 0, np.zeros(DAYS * 4), "", ""
        for _, d in got.values():
            if a not in d: continue
            x, beg, end, name, s = d[a]
            w = np.array([max(0.0, (min(e, stop) - max(b, now)).total_seconds()) / max(1.0, (e - b).total_seconds()) for b, e in zip(beg, end)])   # part of a step that is already over doesn't count
            tot.append((x * w).sum(1)); runs += len(x)
            mean = x.sum(0) * w
            for i, b in enumerate(beg):
                k = int((b - now).total_seconds() // 21600)
                if w[i] > 0: per[min(len(per) - 1, max(0, k))] += mean[i]
        t = np.concatenate(tot)
        if len(t) < 20: continue
        when = ts(now + dt.timedelta(hours=6 * int(per.argmax()) + 3)) if per.max() / runs >= .05 else 0
        st.setdefault(s, []).append([a, name, round(100 * float((t >= 1).mean())), round(100 * float((t >= 3).mean())), round(float(np.median(t)), 1), round(float(np.percentile(t, 90)), 1), when, runs])
    for L in st.values(): L.sort(key=lambda r: (-r[2], -r[3], -r[4], -r[5], r[1]))
    if len(st) < 40: raise RuntimeError(f"only {len(st)} states")
    return {"at": ts(now), "to": ts(stop), "runs": {k: v[0] for k, v in got.items()}, "n": max(r[7] for L in st.values() for r in L), "st": st}

DIR = {"N": "north", "S": "south", "E": "east", "W": "west", "NE": "northeast", "NW": "northwest", "SE": "southeast", "SW": "southwest"}
def place(c):
    """'2 ESE Brule' -> '2 miles southeast of Brule'."""
    c = " ".join(str(c).split()); c = c if ")" in c else c.split(" (")[0]      # "Anchorage (Potter Valle": the name field is cut at 24 letters
    m = re.match(r"^(\d+(?:\.\d+)?)\s+([NSEW]{1,3})\s+(.+)$", c)
    if not m: return c
    d = m.group(2); d = {"NNE": "NE", "ENE": "NE", "ESE": "SE", "SSE": "SE", "SSW": "SW", "WSW": "SW", "WNW": "NW", "NNW": "NW"}.get(d, d); n = float(m.group(1))
    return f"{m.group(1)} mile{'' if n == 1 else 's'} {DIR.get(d, d)} of {m.group(3)}"

AUTO = ("MESONET", "ASOS", "AWOS")      # machines: their "snow" is often a depth sensor (one read 51 inches in West Virginia on Dec 25, 2026)
def odd(r, R):
    """A total no neighbor comes close to (a typo or a broken sensor): four or more other reports within 50 miles, and it is over 4 times the highest."""
    if r[0] < 8: return False
    c = np.cos(np.radians(r[1])); near = [q[0] for q in R if q is not r and np.hypot((q[1] - r[1]) * 69, (q[2] - r[2]) * 69 * c) < 50]
    return len(near) >= 4 and r[0] > 4 * max(near)

def reports():
    a = now - dt.timedelta(hours=48)
    best = {}
    for f in iem("geojson/lsr.geojson", {"sts": f"{a:%Y-%m-%dT%H:%MZ}", "ets": f"{now:%Y-%m-%dT%H:%MZ}"}):
        p = f["properties"]
        if p["typetext"].upper() not in ("SNOW", "HEAVY SNOW") or p.get("magf") is None: continue
        if str(p.get("source") or "").upper().startswith(AUTO): continue
        v = float(p["magf"])
        if not 0 < v <= 100 or str(p.get("unit") or "inch").lower()[:2] != "in": continue
        k = (p["st"], round(p["lat"], 2), round(p["lon"], 2)); t = ts(dt.datetime.strptime(p["valid"], "%Y-%m-%dT%H:%M:%SZ"))
        if k not in best or v > best[k][0]: best[k] = [round(v, 1), round(p["lat"], 2), round(p["lon"], 2), place(p["city"]), p["st"], t, p.get("source") or ""]
    R = list(best.values()); bad = [r for r in R if odd(r, R)]
    for r in bad: print("left out, far above every report near it:", r)
    return {"at": ts(now), "from": ts(a), "r": sorted((r for r in R if r not in bad), key=lambda q: -q[0])}

def race():
    num = lambda v: .0 if v in ("T", 0.0001) else float(v) if isinstance(v, (int, float)) or str(v).replace(".", "", 1).isdigit() else None
    rows = {}
    for back in (0, 1, 2):                                             # each office files at its own time: the newest report of the last three days
        d = (now - dt.timedelta(hours=6, days=back)).date()
        for f in iem("geojson/cli.py", {"dt": f"{d}", "fmt": "geojson"}):
            p = f["properties"]; s, n = num(p.get("snow_jul1")), num(p.get("snow_jul1_normal"))
            if s is None or n is None or p["station"] in rows or not (0 <= s < 900 and 0 <= n < 500): continue
            name = re.sub(r"\s*[(/-].*$", "", p["name"]).strip().title().replace("'S", "'s")
            rows[p["station"]] = [p["station"], name, p["state"], round(p["lat"], 2), round(p["lon"], 2), round(s, 1), round(n, 1), num(p.get("snow")), p["valid"]]
    if len(rows) < 60: raise RuntimeError(f"only {len(rows)} climate reports")
    return {"at": ts(now), "day": max(r[8] for r in rows.values()), "r": sorted(rows.values(), key=lambda q: -q[5])}

def main():
    old = r2read.get_json(KEY) or {}; out = {}
    man = r2read.live_manifest() or {}
    for k, fn in (("states", lambda: states(man)), ("reports", reports), ("race", race)):
        try: out[k] = fn(); print(k, "ok", len(json.dumps(out[k])), flush=True)
        except Exception as e:
            print(k, "failed:", type(e).__name__, str(e)[:200], flush=True)
            o = old.get(k)
            if o and ts(now) - o.get("at", 0) < 86400: out[k] = o
    if not out: sys.exit("nothing to publish")
    body = json.dumps(out, separators=(",", ":"), ensure_ascii=False).encode()
    if os.environ.get("SNOW_OUT"): pathlib.Path(os.environ["SNOW_OUT"]).write_bytes(body); return
    r2read._client().put_object(Bucket=os.environ["R2_BUCKET"], Key=KEY, Body=gzip.compress(body), ContentType="application/json", ContentEncoding="gzip", CacheControl="public, max-age=300")
    print("published", len(body), "bytes", flush=True)

if __name__ == "__main__": main()
