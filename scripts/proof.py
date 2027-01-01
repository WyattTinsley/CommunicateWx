"""Locked forecasts: once a day, every model's forecast for the same towns is sealed before the weather happens, then graded.

Runs on its own schedule (proof.yml). The rules people read are on site/grading.html: change both together.
  1. lock      Between 00:00 and 05:00 UTC (evening in the US) the newest finished forecast of every model, for the next 7 days,
               goes into one file: verif/lock/{first day}.json. It is written once and never again. Its SHA-256 is signed with
               the time by two outside time stamp services (RFC 3161), and each file holds the SHA-256 of the one before it.
  2. storms    When a storm is about to hit, the call (which towns, which days) is made by a fixed rule and is part of the same file.
  3. grade     After a day is over: the National Weather Service's own daily climate reports (high, low, rain, snow), by way of
               Iowa State University. A forecast without an outside time stamp from before the day began is never graded.
  4. publish   verif/proof.json (what the page reads), verif/graded/{day}.csv (every number, for anyone to check).
A day here is 06 to 06 UTC (midnight to midnight Central Standard Time), the same for every model.
"""
import csv, datetime as dt, hashlib, io, json, math, os, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2read, verify
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "blend")); import lock as plus      # noqa: E402
from verify import get_json, put_json, PRE

LEADS = 7
NAMES = {"cwxai": "CommunicateWeather One", "cwxhr": "CommunicateWeather One Short Range", "cwxnws": "CommunicateWeather One and the Weather Service, combined", "nws": "National Weather Service", "gfs": "GFS", "ifs": "Euro", "aifs": "Euro AI",
         "aigfs": "AI GFS", "gefs": "GFS ensemble", "gdps": "Canadian", "ukmo": "UK Met Office", "hrrr": "HRRR", "rrfs": "RRFS"}
CATS = ("hi", "lo", "pr", "sn")
WET, SNOWY = .10, 1.0                       # a town and day counts for rain or snow when this much fell or any forecast had it
STEP = {"hi": .05, "lo": .05, "pr": .005, "sn": .05}   # closer than this is a tie
MIN = {"hi": 60, "lo": 60, "pr": 30, "sn": 30}       # fewer graded forecasts than this: no winner
BIG = {"sn": 4.0, "pr": 1.5}                # a storm is called when two forecasts have this much in the first two days ...
NEAR, TOWNS_MIN, PART = 350, 3, {"sn": 1.0, "pr": .5}  # ... at 3 towns within 350 miles of each other; it includes nearby towns where any forecast has this much
STAMPS = (("DigiCert", "digicert", "http://timestamp.digicert.com"), ("FreeTSA", "freetsa", "https://freetsa.org/tsr"))
DAY = dt.timedelta(days=1)
D = lambda s: dt.datetime.strptime(s, "%Y-%m-%d")
S = lambda d: d.strftime("%Y-%m-%d")
mean = lambda v: sum(v) / len(v)
def r_(x, n): return None if x is None or not math.isfinite(x) else round(float(x), n) + 0.0

def put_raw(key, data, kind, once=False):
    """Write bytes. once: refuse to replace a file that is already there."""
    loc = os.environ.get("VERIF_LOCAL")
    if loc:
        p = os.path.join(loc, key); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "xb" if once else "wb") as f: f.write(data)
        return
    kw = {"IfNoneMatch": "*"} if once else {}
    r2read._client().put_object(Bucket=os.environ["R2_BUCKET"], Key=key, Body=data, ContentType=kind, CacheControl="public, max-age=31536000, immutable" if once else "public, max-age=300", **kw)
def get_raw(key):
    loc = os.environ.get("VERIF_LOCAL")
    if loc:
        p = os.path.join(loc, key); return open(p, "rb").read() if os.path.exists(p) else None
    return r2read.get_bytes(key)

# ----------------------------------------------------------------------------- one model's days
def series(J, icao):
    """The parts of an airport's forecast used here, {name: {hours after the run: value}}."""
    A = (J.get("airports") or {}).get(icao)
    if not A: return None
    v, H = A.get("v") or {}, J["hours"]; g = lambda k: {h: x for h, x in zip(H, v.get(k) or []) if x is not None}
    s = {"t": g("t2m"), "mx": g("tmax"), "mn": g("tmin"), "pr": g("qpft"), "sn": g("snowai") or g("snow"), "sk": g("snowk")}
    return s if s["t"] else None
def copy_series(C, icao):
    """The same from the scorecard's own copy of a run (verif/fc, verif/own), for runs whose town files are gone."""
    A = C["ap"].get(icao)
    if not A: return None
    H = C["hours"]; g = lambda k: {h: x for h, x in zip(H, A.get(k) or []) if x is not None}
    pr, p = g("q"), g("p")
    if not pr and C.get("p6"):
        n = 0
        for h in range(6, H[-1] + 1, 6):
            if h not in p: break
            n += p[h]; pr[h] = n
    return {"t": g("t"), "mx": {}, "mn": {}, "pr": pr, "sn": g("s"), "sk": {}}

def day_values(s, run, day, gfs=None):
    """{hi, lo, pr, sn, sk} for the day 06 to 06 UTC. gfs: (series, run) of the GFS, whose warmest and coldest between two times
    fill the gaps of a model that has a temperature only every 3 or 6 hours, moved by how far apart the two are at both ends."""
    a = int(round((day + dt.timedelta(hours=6) - run).total_seconds() / 3600)); b = a + 24; out = {}
    if a >= 0:
        hi, lo = [], []
        for h in range(a + 6, b + 1, 6):
            own = [s["t"][x] for x in range(max(h - 6, 0), h + 1) if x in s["t"]]
            if h not in s["t"] and h not in s["mx"]: break
            if h in s["mx"] and h in s["mn"]: hi.append(max([s["mx"][h]] + own)); lo.append(min([s["mn"][h]] + own)); continue
            if len(own) < 7:
                if not gfs: break
                G, off = gfs[0], int(round((run - gfs[1]).total_seconds() / 3600)); e = [x for x in (h - 6, h) if x in s["t"] and x + off in G["t"]]
                if not e or h + off not in G["mx"] or h + off not in G["mn"]: break
                d = mean([s["t"][x] - G["t"][x + off] for x in e]); hi.append(max(own + [G["mx"][h + off] + d])); lo.append(min(own + [G["mn"][h + off] + d]))
            else: hi.append(max(own)); lo.append(min(own))
        if len(hi) == 4: out["hi"], out["lo"] = r_(max(hi), 1), r_(min(lo), 1)
        for k in ("pr", "sn", "sk"):
            q = s[k]; q0 = 0.0 if a == 0 else q.get(a)
            if q and b in q and q0 is not None: out[k] = r_(max(0.0, q[b] - q0), 2)
    return out

def iso_span(t):
    """'2026-12-30T13:00:00+00:00/P1DT13H' -> start, end (UTC, no zone)."""
    a, p = t.split("/"); st = dt.datetime.fromisoformat(a).astimezone(dt.timezone.utc).replace(tzinfo=None); d, _, h = p[1:].partition("T")
    return st, st + dt.timedelta(days=int(d[:-1]) if d else 0, hours=int(h[:-1]) if h else 0)
def nws_days(P, days):
    """The Weather Service's forecast for one town from its own grid (api.weather.gov/gridpoints)."""
    F = lambda c: c * 1.8 + 32
    V = {k: [(*iso_span(v["validTime"]), v["value"]) for v in (P.get(k) or {}).get("values", []) if v.get("value") is not None] for k in ("temperature", "maxTemperature", "minTemperature", "quantitativePrecipitation", "snowfallAmount")}
    out = []
    for day in days:
        a, b = day + dt.timedelta(hours=6), day + dt.timedelta(hours=30); o = {}; t = [F(v) for s, e, v in V["temperature"] if s < b and e > a]
        mx = [F(v) for s, e, v in V["maxTemperature"] if day + dt.timedelta(hours=9) <= s < day + dt.timedelta(hours=24)]
        mn = [F(v) for s, e, v in V["minTemperature"] if day + dt.timedelta(hours=6) < e <= day + dt.timedelta(hours=24)]
        if mx: o["hi"] = r_(max(mx + t), 1)
        if mn: o["lo"] = r_(min(mn + t), 1)
        for k, n in (("quantitativePrecipitation", "pr"), ("snowfallAmount", "sn")):
            got = cov = 0
            for s, e, v in V[k]:
                x = (min(e, b) - max(s, a)).total_seconds()
                if x > 0: cov += x; got += v / 25.4 * x / (e - s).total_seconds()
            if cov >= 86000: o[n] = r_(got, 2)
        out.append(o)
    return out

# ----------------------------------------------------------------------------- 1. lock
def newest_runs(read):
    """{model: {run tag: [folders]}}, finished runs only, ours included."""
    out = {}
    for mid, e in verify.model_entries(read).items():
        if mid in NAMES: out[mid] = {t: f for t, f in e["tags"].items() if e["done"] or e.get("most") or t != e["newest"]}
    for mid, base in (("cwxai", "aimodel"), ("cwxhr", "aimodel-hr")):
        for m in (read(f"{base}/live.json") or {}).get("models", []):
            if m.get("id") == mid: out[mid] = {t: [f"{base}/meteo/{mid}/{t}"] for t in m.get("mruns") or []}
    return out

def town_file(read, f):
    """One state's airport numbers. Ours are in Plus past the first days, under a name of their own (scripts/blend/lock.py)."""
    return (f.startswith("aimodel") and plus.on() and read(plus.name(f))) or read(f)

def airport(first, ids, get=None):
    """{town: [temperature F, dew point F, wind knots, sky 0 to 1]} from the last report of the hour before 6 PM EST (22 UTC) that evening."""
    import requests
    p = {"station": [i[1:] for i in ids], "data": ["tmpf", "dwpf", "sknt", "skyc1", "skyc2", "skyc3"], "sts": (first - 2 * dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%MZ"), "ets": (first - dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%MZ"), "tz": "Etc/UTC", "format": "onlycomma", "missing": "empty", "trace": "empty", "report_type": 3, "latlon": "no"}
    text = (get or (lambda: requests.get(verify.IEM, params=p, headers={"User-Agent": "model-scorecard"}, timeout=60).text))(); out = {}; sky = {"CLR": 0, "FEW": .2, "SCT": .4, "BKN": .8, "OVC": 1, "VV ": 1}
    for r in csv.DictReader(io.StringIO(text)):
        try: out["K" + r["station"]] = [float(r["tmpf"]), float(r["dwpf"]), float(r["sknt"]), max(sky.get(r[c], 0) for c in ("skyc1", "skyc2", "skyc3"))]
        except (KeyError, TypeError, ValueError): pass
    return out
def inputs(first, out, S18, older, air):
    """What the combined forecast uses besides the locked ones, kept in the lock file so its misses can be learned: the HRRR and GFS runs 6 hours before the
    locked 18Z ones, the HRRR's lowest in the first half of the second day, and how far off the HRRR was at 6 PM EST at each airport."""
    I = {}; six = dt.timedelta(hours=6)
    if any(m not in out or out[m]["run"] != (first - six).isoformat() + "Z" for m in ("gfs", "hrrr")): return I
    for m in ("gfs", "hrrr"):
        if f := older(m, first - 2 * six): I[m + "12"] = {"run": (first - 2 * six).isoformat() + "Z", "f": f}
    H = {i: x["t"] for i, x in S18.items()}; I["hrrr36"] = {"run": out["hrrr"]["run"], "f": {i: {"lo": [None, r_(min(t[h] for h in range(36, 49, 3)), 1)]} for i, t in H.items() if all(h in t for h in range(36, 49, 3))}}
    try: I["air"] = {i: [r_(a[0] - H[i][5], 1), *[a[k] for k in (1, 2, 3, 0)]] for i, a in air().items() if i in H and 5 in H[i]}
    except Exception as e: print("  airport reports left out:", type(e).__name__, str(e)[:100])
    print("  also used by the combined forecast:", {k: len(v.get("f", v)) for k, v in I.items()}, flush=True); return I
def collect(first, read, states, towns, nws=None, past=None, air=None):
    """{model: {"name", "run", "f": {town: {"hi": [7 days], ...}}}}: the newest forecast on file that covers the first day."""
    days = [first + k * DAY for k in range(LEADS)]; need = max(1, int(.6 * len(towns))); index = read(f"{PRE}index.json") or {}; runs = newest_runs(read); out, gfs, hr = {}, {}, {}
    def load(mid, tag, folders):
        for folder in folders:
            with ThreadPoolExecutor(12) as X: got = dict(zip(states, X.map(lambda st: town_file(read, f"{folder}/{st}.json"), states)))
            s = {i: series(got[st], i) for st, ids in states.items() if got[st] for i in ids}; s = {i: x for i, x in s.items() if x}
            if len(s) >= need: return s
    def town_series(mid, tag):
        s = load(mid, tag, runs[mid][tag]) if tag in runs.get(mid, {}) else None
        if s is None:
            C = read(f"{PRE}own/{mid}/{tag}.json") if mid in verify.OWN else None; C = C or (read(f"{PRE}fc/{mid}/{tag}.json") if tag in index.get(mid, []) else None)
            s = C and {i: x for i in towns if (x := copy_series(C, i))}
        return s
    def values(mid, run, s, G):
        f = {}
        for i, x in s.items():
            v = [day_values(x, run, d, G.get(i)) for d in days]
            if "hi" in v[0]: f[i] = {k: [o.get(k) for o in v] for k in ("hi", "lo", "pr", "sn", "sk") if any(k in o for o in v)}
        return f
    def older(mid, run):
        s = town_series(mid, run.strftime("%Y%m%d%H")); f = values(mid, run, s, gfs) if s else {}
        return {i: {k: x[k] for k in ("hi", "lo") if k in x} for i, x in f.items()} if len(f) >= need else None
    for mid in ["gfs"] + [m for m in NAMES if m not in ("gfs", "nws", "cwxnws")]:
        tags = set(runs.get(mid, {})) | set(index.get(mid, []))
        if mid in verify.OWN and not tags & set(recent(first)): tags |= set(recent(first))      # no whole run online: the scorecard's copy
        for tag in sorted((t for t in tags if verify.tag_time(t) <= first + 5 * dt.timedelta(hours=1) and int(t[8:]) % 6 == 0), reverse=True)[:5]:
            run = verify.tag_time(tag); s = town_series(mid, tag)
            if s is None: continue
            f = values(mid, run, s, gfs)
            if len(f) < need: print(f"  {mid} {tag}: covers the first day at only {len(f)} towns, trying an older run"); continue
            if mid == "hrrr": hr = s
            if mid == "gfs": gfs = {i: (x, run) for i, x in s.items()}
            out[mid] = {"name": NAMES[mid], "run": run.isoformat() + "Z", "f": f}; print(f"  {mid} {tag}: {len(f)} towns", flush=True); break
        else: print(f"  {mid}: nothing to lock")
    got = (nws or nws_fetch)(list(towns)); f = {}
    for i, P in got.items():
        v = nws_days(P, days)
        if "hi" in v[0]: f[i] = {k: [o.get(k) for o in v] for k in ("hi", "lo", "pr", "sn") if any(k in o for o in v)}
    if len(f) >= need: out["nws"] = {"name": NAMES["nws"], "run": None, "f": f}
    print(f"  nws: {len(f)} towns", flush=True)
    try: I = inputs(first, out, hr, older, air or (lambda: {} if nws else airport(first, towns)))
    except Exception as e: I = {}; print("  18Z extras left out:", type(e).__name__, str(e)[:100])
    if "nws" in out and "cwxai" in out: out["_in"] = I; out["cwxnws"] = {"name": NAMES["cwxnws"], "run": out["cwxai"]["run"], "f": combined(first, out, past)}
    if not out.get("_in"): out.pop("_in", None)
    return out
def combined(first, models, past):
    """High and low from the Weather Service, ours and the other models, weighed by what the last six months taught (nwsmix.py). Halfway between the two if that can't be made."""
    try:
        import nwsmix; f = nwsmix.mix(first, models, *past); n = [abs(v - w) for i, x in f.items() for k in ("hi", "lo") if k in x for v, w in zip(x[k][:2], models["nws"]["f"][i][k]) if v is not None and w is not None]
        if len(f) >= 60 and mean(n) < 5: print(f"  combined with the Weather Service: {len(f)} towns, {mean(n):.1f} F from it on average"); return f
        print("  combined forecast looks wrong, halfway instead:", len(f), n and mean(n))
    except Exception as e: print("  combined forecast not made, halfway instead:", type(e).__name__, str(e)[:120])
    return both(models["cwxai"]["f"], models["nws"]["f"])
def both(a, b):
    """High and low halfway between two forecasts, for each town and day both have. No rain or snow: there the Weather Service alone did as well in the test, and a copy of it must not count twice when a storm is called."""
    return {i: {k: [r_((x + y) / 2, 1) if x is not None and y is not None else None for x, y in zip(a[i][k], b[i][k])] for k in ("hi", "lo") if k in a[i] and k in b[i]} for i in a if i in b}
def recent(first): return [(first - dt.timedelta(hours=6 * k)).strftime("%Y%m%d%H") for k in range(0, 5)]

def nws_fetch(ids):
    import requests
    W = requests.Session(); W.headers["User-Agent"] = "model-scorecard"; grid = {t[0]: t[3] for t in json.load(open(verify.TOWNS))}
    def one(i):
        for k in range(3):
            try:
                r = W.get(f"https://api.weather.gov/gridpoints/{grid[i]}", timeout=30)
                if r.status_code == 200: return i, r.json()["properties"]
            except Exception: pass
            time.sleep(3)
        return i, None
    with ThreadPoolExecutor(4) as X: return {i: p for i, p in X.map(one, [i for i in ids if i in grid]) if p}

def miles(a, b):
    p = math.pi / 180; x = math.sin((b[0] - a[0]) * p / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2
    return 7917.5 * math.asin(math.sqrt(x))
def call_storms(first, models, towns, open_):
    """Storms to call, by rule: see BIG, NEAR and PART above. open_: storms already called whose days aren't over; the same area isn't called twice."""
    out, P = [], {i: (t[2], t[3]) for i, t in towns.items()}
    for kind in ("sn", "pr"):
        tot = lambda f, i, n: (lambda v: None if len(v) < n or any(x is None for x in v[:n]) else sum(v[:n]))((f.get(i) or {}).get(kind) or [])
        hit = {i for i in towns if sum((tot(m["f"], i, 2) or 0) >= BIG[kind] for m in models.values()) >= 2}
        part = {i for i in towns if any((tot(m["f"], i, 3) or tot(m["f"], i, 2) or 0) >= PART[kind] for m in models.values())}
        while hit:
            grp, todo = set(), [min(hit)]
            while todo:
                x = todo.pop()
                if x in grp: continue
                grp.add(x); todo += [y for y in hit - grp if miles(P[x], P[y]) <= NEAR]
            hit -= grp
            if len(grp) < TOWNS_MIN: continue
            if any(s["kind"] == kind and D(s["days"][-1]) >= first and len(grp & set(s["towns"])) * 2 >= len(grp) for s in open_): continue
            T = grp | {i for i in part if min(miles(P[i], P[g]) for g in grp) <= NEAR / 2}; n = {}
            for i in grp: n[towns[i][1]] = n.get(towns[i][1], 0) + 1
            out.append({"id": f"{S(first)}-{kind}-{min(grp)}", "kind": kind, "days": [S(first + k * DAY) for k in range(3)], "states": sorted(n, key=lambda s: (-n[s], s)), "towns": sorted(T)})
    return out

def stamp(data, base):
    """Signed time stamps for these bytes from outside services: [{"by", "at", "file"}]. Only the SHA-256 leaves this machine."""
    import requests
    out = []
    with tempfile.TemporaryDirectory() as t:
        f, q, a = (os.path.join(t, x) for x in ("d", "q", "a")); open(f, "wb").write(data)
        subprocess.run(["openssl", "ts", "-query", "-data", f, "-sha256", "-cert", "-out", q], check=True, capture_output=True)
        for by, short, url in STAMPS:
            for k in range(3):
                try:
                    r = requests.post(url, data=open(q, "rb").read(), headers={"Content-Type": "application/timestamp-query"}, timeout=30); r.raise_for_status(); open(a, "wb").write(r.content)
                    txt = subprocess.run(["openssl", "ts", "-reply", "-in", a, "-text"], check=True, capture_output=True, text=True).stdout
                    if "Granted" not in txt or hashlib.sha256(data).digest() not in r.content: raise ValueError("not a stamp for this file")
                    mon, d, clock, year = re.search(r"Time stamp: (\w+) +(\d+) ([\d:]+)[.\d]* (\d+) GMT", txt).groups(); at = dt.datetime.strptime(f"{mon} {d} {clock} {year}", "%b %d %H:%M:%S %Y")
                    put_raw(f"{base}.{short}.tsr", r.content, "application/timestamp-reply"); out.append({"by": by, "at": at.isoformat() + "Z", "file": f"{base}.{short}.tsr"}); break
                except Exception as e: print(f"  time stamp, {by}:", type(e).__name__, str(e)[:120], flush=True); time.sleep(4)
    return out

def before(led):
    """day -> what was locked that evening, or None."""
    F = {x["day"]: x["file"] for x in led[-40:]}; memo = {}
    def get(d):
        if d in F and d not in memo: b = get_raw(F[d]); memo[d] = json.loads(b) if b else None
        return memo.get(d)
    return get
def lock(now, led, read=None, nws=None, stamper=stamp, truth=None):
    """Make today's lock if it's time and there is none. led: the list of locks, newest last (changed in place)."""
    read = read or r2read.get_json; first = now.replace(hour=0, minute=0, second=0, microsecond=0); key = f"{PRE}lock/{S(first)}.json"
    if now.hour >= 5: return
    if not any(x["day"] == S(first) for x in led):
        data = get_raw(key)                                        # made by a try that stopped before it was listed
        if data is None:
            states, meta = verify.sample_states(read); towns = {i: [CITY.get(i) or m["n"], "OH" if i == "KCVG" else m["st"], m["lat"], m["lon"]] for i, m in sorted(meta.items())}
            if len(towns) < 60: print("no airport list; nothing locked"); return
            models = collect(first, read, states, towns, nws, ((truth or {}).get, before(led))); at = dt.datetime.utcnow() if stamper is stamp else now; more = models.pop("_in", None)
            if "gfs" not in models or len(models) < 5 or at >= first + dt.timedelta(hours=5): print("not enough forecasts to lock, or too late"); return
            open_ = [s for x in led[-4:] for s in x.get("storms", [])]
            J = {"about": "Every model's newest forecast on file when this was locked. hi, lo: degrees F. pr: rain and melted snow, inches. sn: snow, inches (10 to 1 where a model has no snowfall forecast of its own). sk: snow by the Kuchera method, not graded. One number per day. A day is 06 to 06 UTC. Rules: https://communicatewx.com/grading.html",
                 "locked": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "days": [S(first + k * DAY) for k in range(LEADS)], "before": led[-1]["sha256"] if led else None, "storms": call_storms(first, {m: v for m, v in models.items() if m != "cwxnws"}, towns, open_), "towns": towns, "models": models, **({"inputs": more} if more else {})}
            data = json.dumps(J, separators=(",", ":")).encode(); put_raw(key, data, "application/json", once=True)
        J = json.loads(data); led.append({"day": S(first), "at": J["locked"], "file": key, "sha256": hashlib.sha256(data).hexdigest(), "before": J["before"], "runs": {m: v["run"] for m, v in J["models"].items()}, "storms": J["storms"], "stamps": []})
        print("locked", key, len(data), "bytes; storms:", [s["id"] for s in J["storms"]], flush=True)
    x = next(x for x in led if x["day"] == S(first))
    if len(x["stamps"]) < len(STAMPS):
        have = {s["by"] for s in x["stamps"]}; x["stamps"] += [s for s in stamper(get_raw(key), key[:-5]) if s["by"] not in have]
        print("  stamps:", x["stamps"], flush=True)
in_time = lambda x: any(dt.datetime.fromisoformat(s["at"][:-1]) < D(x["day"]) + dt.timedelta(hours=5) for s in x["stamps"])

# ----------------------------------------------------------------------------- 2. what happened
def measured(day, get=None):
    """{town: [high, low, rain, snow]} from the Weather Service's daily climate reports, midnight to midnight standard time."""
    if get is None:
        import requests
        get = lambda d: requests.get("https://mesonet.agron.iastate.edu/geojson/cli.py", params={"dt": d}, timeout=60).json()
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0 if v == "T" else None; out = {}
    for f in get(day)["features"]:
        p = f["properties"]
        if p.get("station") in verify.SAMPLE:
            v = [num(p.get(k)) for k in ("high", "low", "precip", "snow")]
            if any(x is not None for x in v): out[p["station"]] = v
    return out

# ----------------------------------------------------------------------------- 3. grade
def cases(day, lead, locks, truth):
    """{category: {(day, town): (measured, {model: forecast})}} for one day, forecast `lead` days ahead (1 = locked the evening before)."""
    first = S(D(day) - (lead - 1) * DAY); L, T = locks(first), truth(day); out = {k: {} for k in CATS}
    if not L or not T: return out
    for i, ob in T.items():
        for n, k in enumerate(CATS):
            if ob[n] is None: continue
            f = {m: v[lead - 1] for m, M in L["models"].items() if (v := (M["f"].get(i) or {}).get(k)) and v[lead - 1] is not None}
            if k in ("pr", "sn") and not any(x >= (WET if k == "pr" else SNOWY) for x in [ob[n], *f.values()]): continue
            if f: out[k][day, i] = (ob[n], f)
    return out
def grade(C, k):
    """One category's result: models that have at least 80% of the cases, all graded on the very same ones."""
    n = {}
    for _, f in C.values():
        for m in f: n[m] = n.get(m, 0) + 1
    ok = [m for m in n if n[m] >= .8 * len(C)]; use = [(o, f) for o, f in C.values() if all(m in f for m in ok)]
    if not ok or not use: return None
    nd = 3 if k == "pr" else 2; rows = sorted([m, round(mean([abs(f[m] - o) for o, f in use]), nd), round(mean([f[m] - o for o, f in use]), nd)] for m in ok); rows.sort(key=lambda r: r[1])
    r = {"n": len(use), "m": rows}
    if len(use) >= MIN[k] and len(rows) > 2: r["win"] = [x[0] for x in rows if x[1] - rows[0][1] < STEP[k]]
    return r
def results(days, locks, truth):
    out = {}
    for lead in range(1, LEADS + 1):
        A = {k: {} for k in CATS}; seen = 0
        for d in days:
            c = cases(d, lead, locks, truth); seen += any(c.values())
            for k in CATS: A[k].update(c[k])
        R = {k: r for k in CATS if (r := grade(A[k], k))}
        if R: out[str(lead)] = {"days": seen, **R}
    return out

def storm_report(s, x, locks, truth, graded):
    """A called storm for the page: what each forecast said for each town and, once it's over, what fell and who was closest.
    "ahead" = the 3-day totals in the call itself. "night" = the three evening-before forecasts added up, so models that only see 2 days are in it."""
    L, k, n = locks(x["day"]), s["kind"], len(s["days"]); at = CATS.index(k); done = all(d in graded for d in s["days"])
    def tot(v): return None if not v or len(v) < n or any(z is None for z in v[:n]) else round(sum(v[:n]), 2)
    fell = {}
    if done:
        for i in s["towns"]:
            v = [(truth(d) or {}).get(i) for d in s["days"]]
            if all(o and o[at] is not None for o in v): fell[i] = round(sum(o[at] for o in v), 2)
    ahead = {m: {i: t for i in s["towns"] if (t := tot((M["f"].get(i) or {}).get(k))) is not None} for m, M in L["models"].items()}
    N = [locks(d) for d in s["days"]]; night = {}
    if done and all(N):
        for m in set.intersection(*(set(z["models"]) for z in N)):
            V = {i: [((z["models"][m]["f"].get(i) or {}).get(k) or [None])[0] for z in N] for i in s["towns"]}; night[m] = {i: round(sum(v), 2) for i, v in V.items() if None not in v}
    def closest(F):
        C = {i: (fell[i], {m: f[i] for m, f in F.items() if i in f}) for i in fell}; n_ = {m: sum(m in f for _, f in C.values()) for m in F}; ok = [m for m in F if C and n_[m] >= .8 * len(C)]
        use = [(o, f) for o, f in C.values() if all(m in f for m in ok)]
        return sorted(([m, round(mean([abs(f[m] - o) for o, f in use]), 2), round(mean([f[m] - o for o, f in use]), 2)] for m in ok), key=lambda r: r[1]) if ok and use else []
    names = L["towns"]; big = lambda i: -max([fell.get(i) or 0] + [f.get(i, 0) for f in ahead.values()])
    return {**{q: s[q] for q in ("id", "kind", "days", "states")}, "at": L["locked"], "done": done, "towns": [[i, names[i][0], names[i][1], fell.get(i), {m: f[i] for m, f in ahead.items() if i in f}] for i in sorted(s["towns"], key=big)],
            **({"ahead": closest(ahead), "night": closest(night)} if done else {})}

def write_csv(day, locks, truth):
    b = io.StringIO(); w = csv.writer(b, lineterminator="\n"); w.writerow(["day", "days_ahead", "airport", "town", "state", "model", "model_run", "locked_at", "high_forecast_F", "high_measured_F", "low_forecast_F", "low_measured_F", "rain_forecast_in", "rain_measured_in", "snow_forecast_in", "snow_measured_in"]); T = truth(day)
    for lead in range(1, LEADS + 1):
        L = locks(S(D(day) - (lead - 1) * DAY))
        if not L: continue
        for m, M in L["models"].items():
            for i, f in M["f"].items():
                if i not in T: continue
                v = [(f.get(k) or [None] * LEADS)[lead - 1] for k in CATS]
                if any(x is not None for x in v): w.writerow([day, lead, i, L["towns"][i][0], L["towns"][i][1], M["name"], M["run"] or "", L["locked"], *(x for p in zip(v, T[i]) for x in p)])
    put_raw(f"{PRE}graded/{day}.csv", b.getvalue().encode(), "text/csv; charset=utf-8")

def publish(now, led, state, get=None):
    """Grade the days that are over and write the page's file. state: {"truth": {day: {town: [..]}}, "weeks": [finished weeks]}"""
    ok = {x["day"]: x for x in led if in_time(x)}; memo = {}
    def locks(d):
        if d not in ok: return None
        if d not in memo:
            b = get_raw(ok[d]["file"]); memo[d] = json.loads(b) if b and hashlib.sha256(b).hexdigest() == ok[d]["sha256"] else None
            if memo[d] is None: print("  LOCK FILE DOES NOT MATCH ITS SHA-256, not graded:", d)
        return memo[d]
    T = state.setdefault("truth", {}); truth = T.get; days = []
    if ok:
        d = D(min(ok))
        while now >= d + dt.timedelta(hours=39): days.append(S(d)); d += DAY       # 15 UTC the next day, when the climate reports are in
    fresh = []
    for d in days[-14:]:                                            # corrected reports are picked up for three days
        if d in T and now > D(d) + 4 * DAY: continue
        try: o = measured(d, get)
        except Exception as e: print("  climate reports", d, type(e).__name__, str(e)[:100]); continue
        if len(o) >= 60 and o != T.get(d): T[d] = o; fresh.append(d)
        elif len(o) < 60: print(f"  {d}: only {len(o)} towns have a climate report yet")
    graded = [d for d in days if d in T]
    for d in fresh: write_csv(d, locks, truth); print("  graded", d, len(T[d]), "towns", flush=True)
    weeks = {w["from"]: w for w in state.get("weeks", [])}
    for mon in sorted({S(D(d) - D(d).weekday() * DAY) for d in graded[-14:]}):
        W = [S(D(mon) + k * DAY) for k in range(7)]; g = [d for d in W if d in graded]; done = now >= D(mon) + 7 * DAY + dt.timedelta(hours=15) and (W[-1] in graded or now >= D(mon) + 9 * DAY)
        had = weeks.get(mon, {}).get("r"); weeks[mon] = {"from": mon, "to": W[-1], "graded": g, "done": done, "r": results(g, locks, truth)}
        if done and weeks[mon]["r"].get("1"):
            key = f"{PRE}card/{mon}.png"; weeks[mon]["card"] = f"card/{mon}.png"
            if had != weeks[mon]["r"] or get_raw(key) is None:
                try: import proof_card; put_raw(key, proof_card.draw(weeks[mon]), "image/png")
                except Exception as e: del weeks[mon]["card"]; print("  no picture:", type(e).__name__, str(e)[:120])
    state["weeks"] = [weeks[k] for k in sorted(weeks)][-60:]
    storms = {s["id"]: s for s in state.get("storms", [])}
    for x in led[-14:]:
        if x["day"] in ok:
            for s in x.get("storms", []):
                if locks(x["day"]): storms[s["id"]] = storm_report(s, x, locks, truth, graded)
    state["storms"] = sorted(storms.values(), key=lambda s: s["id"])[-60:]
    for d in sorted(T)[:-60]: del T[d]
    wins = {}
    for w in state["weeks"]:
        if w["done"]:
            for k in CATS:
                for m in (w["r"].get("1", {}).get(k) or {}).get("win", []): wins.setdefault(m, dict.fromkeys(CATS, 0))[k] += 1
    out = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "first": led[0]["day"] if led else None, "names": NAMES, "weeks": state["weeks"][-12:][::-1], "month": {"days": len(graded[-30:]), "from": graded[-30:][0] if graded else None, "to": graded[-1] if graded else None, "r": results(graded[-30:], locks, truth)},
           "wins": wins, "storms": state["storms"][-8:][::-1], "locks": [{k: x[k] for k in ("day", "at", "file", "sha256", "before", "runs", "stamps")} | {"ok": in_time(x)} for x in led[-30:]][::-1], "graded": graded[-60:][::-1]}
    return out

CITY = dict(zip("KABQ KALB KAMA KATL KAUS KAVL KBDL KBGR KBHM KBIL KBIS KBNA KBOI KBOS KBTV KBUF KBWI KBZN KCAE KCAR KCHS KCID KCLE KCLT KCMH KCON KCOS KCRW KCVG KCYS KDCA KDEN KDFW KDLH KDSM KDTW KELP KERI KEUG KFAR KFAT KFLG KFSD KFWA KGEG KGJT KGRB KGRR KGSP KGTF KHSV KIAH KICT KIDA KILM KIND KJAN KJAX KJFK KLAS KLAX KLBB KLEX KLFI KLIT KLNK KMAF KMCI KMCO KMDT KMEM KMFR KMIA KMKE KMOB KMQT KMSN KMSO KMSP KMSY KOKC KOMA KORD KORF KPDX KPHL KPHX KPIA KPIT KPVD KPWM KRAP KRDU KRIC KRNO KROA KROC KSAC KSAN KSAT KSAV KSBN KSDF KSEA KSFO KSGF KSHV KSLC KSTL KSYR KTLH KTPA KTUL KTUS KTYS".split(),
    "Albuquerque|Albany|Amarillo|Atlanta|Austin|Asheville|Hartford|Bangor|Birmingham|Billings|Bismarck|Nashville|Boise|Boston|Burlington|Buffalo|Baltimore|Bozeman|Columbia|Caribou|Charleston|Cedar Rapids|Cleveland|Charlotte|Columbus|Concord|Colorado Springs|Charleston|Cincinnati|Cheyenne|Washington|Denver|Dallas|Duluth|Des Moines|Detroit|El Paso|Erie|Eugene|Fargo|Fresno|Flagstaff|Sioux Falls|Fort Wayne|Spokane|Grand Junction|Green Bay|Grand Rapids|Greenville|Great Falls|Huntsville|Houston|Wichita|Idaho Falls|Wilmington|Indianapolis|Jackson|Jacksonville|New York|Las Vegas|Los Angeles|Lubbock|Lexington|Hampton|Little Rock|Lincoln|Midland|Kansas City|Orlando|Harrisburg|Memphis|Medford|Miami|Milwaukee|Mobile|Marquette|Madison|Missoula|Minneapolis|New Orleans|Oklahoma City|Omaha|Chicago|Norfolk|Portland|Philadelphia|Phoenix|Peoria|Pittsburgh|Providence|Portland|Rapid City|Raleigh|Richmond|Reno|Roanoke|Rochester|Sacramento|San Diego|San Antonio|Savannah|South Bend|Louisville|Seattle|San Francisco|Springfield|Shreveport|Salt Lake City|St. Louis|Syracuse|Tallahassee|Tampa|Tulsa|Tucson|Knoxville".split("|")))

def main():
    now = dt.datetime.utcnow(); led = get_json(f"{PRE}lock/index.json") or []; state = get_json(f"{PRE}proof_state.json") or {}
    try: lock(now, led, truth=state.get("truth"))
    finally: put_json(f"{PRE}lock/index.json", led, cache="public, max-age=300")
    out = publish(dt.datetime.utcnow(), led, state); put_json(f"{PRE}proof_state.json", state, cache="no-cache"); put_json(f"{PRE}proof.json", out)
    print("weeks:", [(w["from"], len(w["graded"]), w["done"]) for w in out["weeks"]], "storms:", [(s["id"], s["done"]) for s in out["storms"]], "locks:", len(led))
    if now.hour < 5 and not any(x["day"] == now.strftime("%Y-%m-%d") and in_time(x) for x in led): sys.exit("today's lock isn't made and stamped yet")      # a failed run is started again by the next site build

if __name__ == "__main__": main()
