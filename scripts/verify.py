"""Model accuracy scorecard: how close each model's town forecasts came to what the airport stations then measured.

Runs on its own schedule (verify.yml), apart from the map builds. Each time it:
  1. saves a small copy of every finished model run's forecast for about 115 big-city airports (temperature, wind,
     6-hour precipitation) to storage:            verif/fc/{model}/{run}.json
  2. fetches the hourly airport observations (Iowa Environmental Mesonet) for the last few days: verif/obs/{day}.json
  3. scores every day that is over and not scored yet: verif/agg.json (sums per day, model and days-ahead, kept 60 days)
  4. writes the page's file:                         verif/score.json
  5. grades the National Weather Service against us and the big models on exactly the same towns and hours: verif/fair.json

The airport forecasts are the same numbers the Meteograms page shows (nearest model grid point on land), so nothing
is fetched from the models again. A run's copy is kept 11 days, long enough to score its day-10 forecast.
"""
import csv, datetime as dt, io, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r2read

PRE = os.environ.get("VERIF_PREFIX", "verif/")
SAMPLE = ("KSEA KPDX KGEG KBOI KSFO KSAC KFAT KLAX KSAN KLAS KRNO KPHX KTUS KSLC KDEN KCOS KABQ KELP KBIL KGTF KCYS KBIS KFAR KRAP KFSD "
          "KOMA KICT KMCI KOKC KTUL KAMA KDFW KAUS KIAH KSAT KMAF KLBB KMSP KDLH KDSM KMKE KGRB KORD KSTL KSGF KLIT KMEM KJAN KMSY KSHV "
          "KDTW KGRR KMQT KIND KSDF KCVG KCMH KCLE KBNA KTYS KATL KBHM KMOB KTLH KJAX KMCO KTPA KMIA KSAV KCHS KCAE KCLT KRDU KILM KORF "
          "KRIC KROA KDCA KBWI KPHL KPIT KMDT KCRW KJFK KALB KSYR KBUF KBDL KBOS KPVD KBTV KCON KPWM KCAR KLFI KMSN KFWA KLEX KHSV KGSP "
          "KAVL KBGR KERI KROC KSBN KPIA KCID KLNK KGJT KFLG KMFR KEUG KBZN KMSO KIDA").split()
KEEP_FC_DAYS = 11                   # a run's copy is needed until its last scored day (day 10) is over
KEEP_AGG_DAYS = 60
MAX_DAY = 10                        # score forecasts up to 10 days ahead
SKIP = {"gefsx", "nbm"}             # no airport data, or not a model run in the usual sense
OWN = {"cwxai": "CommunicateWeather One", "cwxhr": "CommunicateWeather One Short Range"}; OWN_FINAL = {"cwxai": 11, "cwxhr": 8}      # hours until a run's last version is in
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"

# ----------------------------------------------------------------------------- storage
_s3 = None
def put_json(key, obj, cache="public, max-age=300"):
    """Write JSON to storage (or to VERIF_LOCAL, a folder, for tests)."""
    global _s3
    data = json.dumps(obj, separators=(",", ":")).encode()
    loc = os.environ.get("VERIF_LOCAL")
    if loc:
        p = os.path.join(loc, key); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(data); return
    if _s3 is None: _s3 = r2read._client()
    if not _s3: raise RuntimeError("no storage keys: cannot write " + key)
    _s3.put_object(Bucket=os.environ["R2_BUCKET"], Key=key, Body=data, ContentType="application/json", CacheControl=cache)

def get_json(key):
    loc = os.environ.get("VERIF_LOCAL")
    if loc:
        p = os.path.join(loc, key)
        return json.load(open(p)) if os.path.exists(p) else None
    return r2read.get_json(key)

def delete(key):
    loc = os.environ.get("VERIF_LOCAL")
    if loc:
        try: os.remove(os.path.join(loc, key))
        except OSError: pass
        return
    try: r2read._client().delete_object(Bucket=os.environ["R2_BUCKET"], Key=key)
    except Exception as e: print("delete", key, type(e).__name__)

# ----------------------------------------------------------------------------- 1. forecast copies
def tag_time(tag): return dt.datetime.strptime(tag, "%Y%m%d%H")

def model_entries(read=None):
    """{model id: {"name", "tags": {tag: [storage folders to try]}, "newest": tag, "done": bool}} from the site's model
    list and the always-on server's list."""
    read = read or r2read.get_json
    out = {}
    for src, pre in (("site/manifest.json", ""), ("live/models.json", "srv/")):
        man = read(src) or {}
        for m in man.get("models", []):
            mid = m.get("id")
            if not mid or mid in SKIP or not (m.get("meteo") or m.get("hourly")): continue
            e = out.setdefault(mid, {"name": m.get("name", mid), "tags": {}, "newest": "", "done": False})
            tags = [t for t in [m.get("tag")] + list(m.get("mruns") or []) if t]
            for t in tags: e["tags"].setdefault(t, []).append(f"{pre}meteo/{mid}/{t}")
            if m.get("tag") and m["tag"] >= e["newest"]:
                done = bool(m.get("all_n")) and m.get("nh", 0) >= m["all_n"]
                if m["tag"] > e["newest"] or not e.get("most"): e["most"] = bool(m.get("all_n")) and m.get("nh", 0) >= m["all_n"] - 1      # all but the last hour: enough for proof.py
                e["done"] = done if m["tag"] > e["newest"] else (e["done"] or done); e["newest"] = m["tag"]
    return out

def snapshot(mid, tag, folders, states, read=None):
    """One run's forecast at the sample airports, from the airport files already on storage. None if not there."""
    read = read or r2read.get_json
    best = None
    from concurrent.futures import ThreadPoolExecutor
    for folder in folders:
        hours, run, ap = None, None, {}
        with ThreadPoolExecutor(8) as pool: got = list(pool.map(lambda st: read(f"{folder}/{st}.json"), list(states)))
        for (st, ids), J in zip(states.items(), got):
            if not J: continue
            hours = J["hours"] if hours is None or len(J["hours"]) > len(hours) else hours; run = J.get("run", run)
            for icao in ids:
                A = (J.get("airports") or {}).get(icao)
                if not A: continue
                V = A.get("v") or {}; n = len(J["hours"])
                ap[icao] = {"t": V.get("t2m") or [None] * n, "w": V.get("wind") or [None] * n, "p": V.get("apcp") or [None] * n,
                            "q": V.get("qpft") or [None] * n, "s": V.get("snow") or [None] * n, "h": J["hours"]}     # q, s: running totals of rain and snow (proof.py)
        if not ap: continue
        for a in ap.values():                                   # line every airport up on the longest hour list
            if a["h"] != hours:
                pos = {h: i for i, h in enumerate(a["h"])}
                for k in "twpqs": a[k] = [a[k][pos[h]] if h in pos else None for h in hours]
            del a["h"]
        cand = {"model": mid, "tag": tag, "run": run or tag_time(tag).isoformat(), "hours": hours, "ap": ap}
        if best is None or len(hours) > len(best["hours"]): best = cand
    return best

def sample_states(read=None):
    """{state: [sample airports in it]} from the site's airport list."""
    read = read or r2read.get_json
    man = read("site/manifest.json") or {}; want = set(SAMPLE); out, meta = {}, {}
    for st, s in (man.get("ap") or {}).items():
        for a in s.get("airports", []):
            if a["id"] in want:
                out.setdefault(st, []).append(a["id"]); meta[a["id"]] = {"n": a.get("n", a["id"]), "lat": a.get("lat"), "lon": a.get("lon"), "st": st}
    return out, meta

def save_forecasts(now, index, read=None):
    """Copy every finished run that has no copy yet. index: {model: [tags saved]} (updated in place)."""
    ents = model_entries(read); states, meta = sample_states(read)
    if not states: print("no airport list in the site's manifest; nothing saved"); return ents, meta
    for mid, e in ents.items():
        have = set(index.get(mid, []))
        for tag in sorted(e["tags"]):
            if tag in have: continue
            if mid in ("hrrr", "rrfs") and int(tag[8:]) % 6: continue          # the long (48-60 h) runs only
            if tag == e["newest"] and not e["done"]: continue                  # still coming in
            if (now - tag_time(tag)).total_seconds() > KEEP_FC_DAYS * 86400: continue
            snap = snapshot(mid, tag, e["tags"][tag], states, read)
            if not snap or len(snap["hours"]) < 4: print(f"  {mid} {tag}: no airport data on storage yet"); continue
            put_json(f"{PRE}fc/{mid}/{tag}.json", snap, cache="public, max-age=86400")
            index.setdefault(mid, []).append(tag); print(f"  saved {mid} {tag}: {len(snap['hours'])} hours, {len(snap['ap'])} airports", flush=True)
    for mid, name in OWN.items():                                              # our own models write their copy themselves (scripts/blend/grade.py)
        ents[mid] = {"name": name, "tags": {}, "newest": "", "done": True}; now6 = now.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=now.hour % 6)
        for k in range(KEEP_FC_DAYS * 4):
            tag = (now6 - dt.timedelta(hours=6 * k)).strftime("%Y%m%d%H"); age = (now - tag_time(tag)).total_seconds() / 3600
            if tag in index.get(mid, []) or age < OWN_FINAL[mid]: continue     # its last version isn't in yet
            snap = get_json(f"{PRE}own/{mid}/{tag}.json")
            if snap: put_json(f"{PRE}fc/{mid}/{tag}.json", snap, cache="public, max-age=86400"); delete(f"{PRE}own/{mid}/{tag}.json"); index.setdefault(mid, []).append(tag); print(f"  saved {mid} {tag}", flush=True)
    for mid in list(index):                                                    # drop copies too old to be scored again
        old = [t for t in index[mid] if (now - tag_time(t)).total_seconds() > KEEP_FC_DAYS * 86400]
        for t in old: delete(f"{PRE}fc/{mid}/{t}.json")
        index[mid] = sorted(set(index[mid]) - set(old))
    return ents, meta

def save_nws(now, index, get=None):
    """The National Weather Service's own hourly forecast for the same airports (api.weather.gov), saved once every 6 hours.
    Its run time is the hour it was saved, so "1 day ahead" means the same as for the models. Temperature and wind only."""
    from concurrent.futures import ThreadPoolExecutor
    run = now.replace(minute=0, second=0, microsecond=0); tag = (run - dt.timedelta(hours=run.hour % 6)).strftime("%Y%m%d%H")
    if tag in index.get("nws", []): return
    if get is None:
        import requests
        S = requests.Session(); S.headers["User-Agent"] = "model-scorecard"
        def get(grid):
            for k in range(3):
                try:
                    r = S.get(f"https://api.weather.gov/gridpoints/{grid}/forecast/hourly", timeout=30)
                    if r.status_code == 200: return r.json()["properties"]["periods"]
                except Exception: pass
                time.sleep(3)
    towns = json.load(open(TOWNS)); H = list(range(1, 157)); ap = {}
    with ThreadPoolExecutor(4) as X: got = list(X.map(lambda t: get(t[3]), towns))
    for t, per in zip(towns, got):
        v = {}
        for p in per or []:
            h = int(round((dt.datetime.fromisoformat(p["startTime"]).astimezone(dt.timezone.utc).replace(tzinfo=None) - run).total_seconds() / 3600))
            try: v[h] = (p["temperature"] * 1.8 + 32 if p.get("temperatureUnit") == "C" else p["temperature"], sum(int(x) for x in p["windSpeed"].split() if x.isdigit()) / max(sum(x.isdigit() for x in p["windSpeed"].split()), 1))
            except Exception: continue
        if len(v) > 24: ap[t[0]] = {"t": [v.get(h, (None, None))[0] for h in H], "w": [v.get(h, (None, None))[1] for h in H], "p": [None] * len(H)}
    if len(ap) < 60: print(f"  National Weather Service: only {len(ap)} airports answered; will try again"); return
    put_json(f"{PRE}fc/nws/{tag}.json", {"model": "nws", "tag": tag, "run": run.isoformat(), "hours": H, "ap": ap}, cache="public, max-age=86400")
    index.setdefault("nws", []).append(tag); print(f"  saved nws {tag}: {len(ap)} airports", flush=True)

# ----------------------------------------------------------------------------- 2. observations
def fetch_obs(day0, day1, fetch=None):
    """Hourly airport observations for day0..day1 (UTC dates): {date: {ICAO: {hour: [temp F, wind mph, 1 h precip in]}}}.
    Routine hourly reports only; each one is filed under the hour it is closest to (a :53 report is the next hour's)."""
    q = [("data", "tmpf"), ("data", "sknt"), ("data", "p01i"), ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"), ("elev", "no"),
         ("missing", "M"), ("trace", "0.0001"), ("direct", "no"), ("report_type", "3"),
         ("year1", day0.year), ("month1", day0.month), ("day1", day0.day)]
    e = day1 + dt.timedelta(days=1); q += [("year2", e.year), ("month2", e.month), ("day2", e.day)] + [("station", s[1:]) for s in SAMPLE]
    if fetch: text = fetch(q)
    else:
        import requests
        text = None
        for k in range(4):
            try:
                r = requests.get(IEM, params=q, timeout=180)
                if r.status_code == 200 and r.text.startswith("station"): text = r.text; break
                print("  observations: HTTP", r.status_code, r.text[:80].replace("\n", " "))
            except Exception as ex: print("  observations:", type(ex).__name__)
            time.sleep(20 + 20 * k)
        if text is None: return {}
    out = {}
    num = lambda x: None if x in ("M", "", None) else float(x)
    for row in csv.DictReader(io.StringIO(text)):
        try: t = dt.datetime.strptime(row["valid"], "%Y-%m-%d %H:%M")
        except Exception: continue
        hr = (t + dt.timedelta(minutes=30)).replace(minute=0)
        if abs((t - hr).total_seconds()) > 20 * 60: continue                  # only reports near the top of the hour
        tm, kt, p = num(row.get("tmpf")), num(row.get("sknt")), num(row.get("p01i"))
        d = out.setdefault(hr.strftime("%Y%m%d"), {}).setdefault("K" + row["station"], {})
        d[str(hr.hour)] = [tm, None if kt is None else round(kt * 1.15078, 1), None if p is None else round(p, 3)]
    return out

# ----------------------------------------------------------------------------- 3. scoring
TOWNS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "blend", "data", "towns.json")
EAST = {t[0] for t in json.load(open(TOWNS)) if 29.1 <= t[1] <= 48.6 and -93.6 <= t[2] <= -65} if os.path.exists(TOWNS) else set()      # where our short-range model reaches
def score_day(D, snaps, obs0, obs1):
    """Sums for the UTC date D. snaps: forecast copies; obs1: observations of D, obs0: of the day before.
    Returns {model: {"t": {day: [sum |err|, sum err, n]}, "w": {...}, "p": {day: [sum |err|, sum err, n, right]},
    "town": {ICAO: [sum |err|, n]}}} (town = temperature, 1 to 3 days ahead)."""
    d0 = dt.datetime.strptime(D, "%Y%m%d"); out = {}
    add = lambda box, k, vals: box.__setitem__(k, [a + b for a, b in zip(box.get(k, [0] * len(vals)), vals)])
    for S in snaps:
        run = dt.datetime.fromisoformat(S["run"]); M = out.setdefault(S["model"], {"t": {}, "w": {}, "p": {}, "e": {}, "town": {}}); part = S["model"] == "cwxhr" and len(S["ap"]) < 90      # e: temperature in the East only, so the short-range model is compared on the same towns
        hrs = S["hours"]; pos = {h: i for i, h in enumerate(hrs)}
        for i, f in enumerate(hrs):
            vt = run + dt.timedelta(hours=f)
            if f < 1 or vt.strftime("%Y%m%d") != D: continue
            day = (f - 1) // 24 + 1
            if day > MAX_DAY: continue
            for icao, A in S["ap"].items():
                ob = (obs1.get(icao) or {}).get(str(vt.hour))
                if not ob: continue
                if A["t"][i] is not None and ob[0] is not None:
                    e = A["t"][i] - ob[0]
                    if abs(e) < 60:                                           # a wildly wrong sensor or grid point is not a forecast miss
                        if icao in EAST: add(M["e"], str(day), [abs(e), e, 1])
                        if not part: add(M["t"], str(day), [abs(e), e, 1])
                        if day <= 3: add(M["town"], icao, [abs(e), 1])
                if A["w"][i] is not None and ob[1] is not None and not part: add(M["w"], str(day), [abs(A["w"][i] - ob[1]), A["w"][i] - ob[1], 1])
        # 24 h precipitation ending 12 UTC on D (6-hourly models only: four whole 6 h buckets)
        fe = int(round((d0 + dt.timedelta(hours=12) - run).total_seconds() / 3600))
        need = [fe - 18, fe - 12, fe - 6, fe]
        if not part and fe - 24 >= 0 and all(h in pos for h in need) and (fe - 24 == 0 or fe - 24 in pos) and (fe - 1) // 24 + 1 <= MAX_DAY \
                and (S.get("p6") or not any(fe - 24 < h < fe and h not in need for h in hrs)):
            day = (fe - 1) // 24 + 1
            for icao, A in S["ap"].items():
                fc = [A["p"][pos[h]] for h in need]
                if any(v is None for v in fc): continue
                slots = [(obs0.get(icao) or {}).get(str(h)) for h in range(13, 24)] + [(obs1.get(icao) or {}).get(str(h)) for h in range(0, 13)]
                got = [s[2] for s in slots if s and s[2] is not None]
                if len(got) < 21: continue                                    # too many hours missing at the station
                o = sum(got); f_ = sum(fc)
                add(M["p"], str(day), [abs(f_ - o), f_ - o, 1, int((f_ >= 0.01) == (o >= 0.01))])
    return {m: v for m, v in out.items() if v["t"] or v["p"] or v["e"]}

# The Weather Service next to the models, case by case. In score.json every model is averaged over its own forecasts (the Weather Service has
# hourly ones, our 16-day model six-hourly), so two averages there don't come from the same hours. Here a case only counts when everyone on that
# day's list has it: same airport, same hour (00, 06, 12, 18 UTC), and the model run from six hours before the cycle the Weather Service's forecast
# was saved in, about the newest one a person could have had at that moment. Days ahead count from that cycle for everyone.
FAIR = {1: ("nws", "cwxai", "cwxhr", "aifs", "ifs", "gfs", "hrrr"), 2: ("nws", "cwxai", "cwxhr", "aifs", "ifs", "gfs"), 3: ("nws", "cwxai", "cwxhr", "aifs", "ifs", "gfs"),
        4: ("nws", "cwxai", "aifs", "ifs", "gfs"), 5: ("nws", "cwxai", "aifs", "ifs", "gfs")}
FAIR_FIRST = "20261229"                                       # the first day with Weather Service forecasts saved
def fair_day(D, snaps, obs):
    """{"t": {days ahead: {"n": cases, "m": {model: [sum |err|, sum err]}}}, "w": ...} for the UTC date D. Temperature in F, wind in mph."""
    d0 = dt.datetime.strptime(D, "%Y%m%d"); by = {(S["model"], S["tag"]): (S, dt.datetime.fromisoformat(S["run"]), {h: i for i, h in enumerate(S["hours"])}) for S in snaps}; out = {"t": {}, "w": {}}
    for (mid, tag) in sorted(by):
        if mid != "nws": continue
        cyc = tag_time(tag); before = (cyc - dt.timedelta(hours=6)).strftime("%Y%m%d%H")
        for hr in (0, 6, 12, 18):
            vt = d0 + dt.timedelta(hours=hr); f = int((vt - cyc).total_seconds() // 3600); day = (f - 1) // 24 + 1
            if f < 1 or day not in FAIR: continue
            got = []
            for m in FAIR[day]:
                S, run, pos = by.get((m, tag if m == "nws" else before)) or (None, None, {}); i = pos.get(int((vt - run).total_seconds() // 3600)) if S else None
                got.append(None if i is None else (S["ap"], i))
            if any(g is None for g in got): continue
            for icao, hrs in obs.items():
                ob = hrs.get(str(hr))
                if not ob: continue
                for k, j in (("t", 0), ("w", 1)):
                    if ob[j] is None: continue
                    e = [ap[icao][k][i] - ob[j] if icao in ap and ap[icao][k][i] is not None else None for ap, i in got]
                    if any(x is None or abs(x) >= 60 for x in e): continue
                    o = out[k].setdefault(str(day), {"n": 0, "m": {m: [0, 0] for m in FAIR[day]}}); o["n"] += 1
                    for m, x in zip(FAIR[day], e): o["m"][m][0] += abs(x); o["m"][m][1] += x
    for k in out:
        for o in out[k].values(): o["m"] = {m: [round(a, 1), round(b, 1)] for m, (a, b) in o["m"].items()}
    return out

def summarize(agg, names, meta, now):
    """The page's file from the per-day sums."""
    days = sorted(agg)
    def window(n):
        ds = days[-n:]; M = {}
        for d in ds:
            for mid, v in agg[d].items():
                o = M.setdefault(mid, {"t": {}, "w": {}, "p": {}, "e": {}})
                for k in "twpe":
                    for day, s in v.get(k, {}).items(): o[k][day] = [a + b for a, b in zip(o[k].get(day, [0] * len(s)), s)]
        res = {}
        for mid, o in M.items():
            r = {}
            for k in "twe": r[k] = {day: [round(s[0] / s[2], 2), round(s[1] / s[2], 2), s[2]] for day, s in o[k].items() if s[2] >= 20}
            r["p"] = {day: [round(s[0] / s[2], 3), round(s[1] / s[2], 3), s[2], round(100 * s[3] / s[2])] for day, s in o["p"].items() if s[2] >= 20}
            if r["t"] or r["p"] or r["e"]: res[mid] = r
        return {"days": len(ds), "from": ds[0] if ds else None, "to": ds[-1] if ds else None, "models": res}
    towns = {}
    for d in days[-30:]:
        for mid, v in agg[d].items():
            for icao, s in v.get("town", {}).items():
                t = towns.setdefault(icao, {}).setdefault(mid, [0, 0]); t[0] += s[0]; t[1] += s[1]
    town_rows = [{"id": i, **{k: meta.get(i, {}).get(k) for k in ("n", "lat", "lon", "st")}, "m": {mid: round(s[0] / s[1], 2) for mid, s in ms.items() if s[1] >= 8}} for i, ms in sorted(towns.items()) if i in meta]
    trend = {}
    for d in days[-30:]:
        for mid, v in agg[d].items():
            s = [0, 0]
            for day in ("1", "2", "3"):
                x = v.get("t", {}).get(day)
                if x: s[0] += x[0]; s[1] += x[2]
            if s[1] >= 20: trend.setdefault(mid, []).append([d, round(s[0] / s[1], 2)])
    return {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "first": days[0] if days else None, "names": names, "win": {"7": window(7), "30": window(30)},
            "towns": [t for t in town_rows if t["m"]], "trend": trend, "airports": len(SAMPLE)}

# ----------------------------------------------------------------------------- main
def main(now=None, read=None, fetch=None):
    now = now or dt.datetime.utcnow()
    index = get_json(f"{PRE}index.json") or {}
    ents, meta = save_forecasts(now, index, read)
    try: save_nws(now, index)
    except Exception as e: print("  National Weather Service:", type(e).__name__, str(e)[:100])
    put_json(f"{PRE}index.json", index)
    agg = get_json(f"{PRE}agg.json") or {}
    # observations: the last 3 days are fetched again each time (late reports), and stored per day
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    first = min([today - dt.timedelta(days=2)] + [dt.datetime.strptime(d, "%Y%m%d") for d in _pending(agg, index, today)])
    first = max(first, today - dt.timedelta(days=KEEP_FC_DAYS))
    fresh = fetch_obs(first - dt.timedelta(days=1), today, fetch)
    print("observations:", {d: len(v) for d, v in sorted(fresh.items())})
    for d, v in fresh.items():
        if dt.datetime.strptime(d, "%Y%m%d") < today: put_json(f"{PRE}obs/{d}.json", v, cache="public, max-age=86400")
    obs = lambda d: fresh.get(d) or get_json(f"{PRE}obs/{d}.json") or {}
    # score every finished day that has forecast copies and observations and is not scored yet (a day is "finished"
    # two hours after it ends, so the last hourly reports are in)
    snaps_cache = {}
    def snaps_for(D):
        d0 = dt.datetime.strptime(D, "%Y%m%d"); out = []
        for mid, tags in index.items():
            for t in tags:
                r = tag_time(t)
                if r < d0 + dt.timedelta(days=1) and r > d0 - dt.timedelta(days=MAX_DAY + 1):
                    k = (mid, t)
                    if k not in snaps_cache: snaps_cache[k] = get_json(f"{PRE}fc/{mid}/{t}.json")
                    if snaps_cache[k]: out.append(snaps_cache[k])
        return out
    for D in _pending(agg, index, today):
        if now < dt.datetime.strptime(D, "%Y%m%d") + dt.timedelta(hours=26): continue
        o1 = obs(D)
        if len(o1) < int(os.environ.get("VERIF_MIN_ST", "20")): print(f"  {D}: too few stations reporting ({len(o1)}); will try again"); continue
        o0 = obs((dt.datetime.strptime(D, "%Y%m%d") - dt.timedelta(days=1)).strftime("%Y%m%d"))
        res = score_day(D, snaps_for(D), o0, o1)
        if res: agg[D] = res; print(f"  scored {D}:", {m: sum(s[2] for s in v["t"].values()) for m, v in res.items()}, flush=True)
        elif now > dt.datetime.strptime(D, "%Y%m%d") + dt.timedelta(days=3): agg[D] = {}      # nothing to score it with: stop asking
    fair = (get_json(f"{PRE}fair.json") or {}).get("days") or {}              # kept for good: a few hundred bytes a day
    for D in sorted(agg)[-KEEP_FC_DAYS:]:
        if D < FAIR_FIRST or D in fair or not agg[D]: continue
        r = fair_day(D, snaps_for(D), obs(D))
        if r["t"]: fair[D] = r; print(f"  same towns and hours {D}:", {d: o["n"] for d, o in r["t"].items()}, flush=True)
    put_json(f"{PRE}fair.json", {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "days": dict(sorted(fair.items()))})
    for d in sorted(agg)[:-KEEP_AGG_DAYS]: del agg[d]
    put_json(f"{PRE}agg.json", agg, cache="no-cache")
    names = {"nws": "National Weather Service", **{mid: e["name"] for mid, e in ents.items()}}
    old = get_json(f"{PRE}score.json") or {}
    names = {**(old.get("names") or {}), **names}
    score = summarize(agg, names, meta or {t["id"]: t for t in old.get("towns", [])}, now)
    put_json(f"{PRE}score.json", score)
    print("score:", {w: {m: sorted(v["t"]) for m, v in s["models"].items()} for w, s in score["win"].items()})
    return score

def _pending(agg, index, today):
    """Dates (UTC, before today) that could be scored: from the day of the oldest forecast copy on."""
    tags = [t for ts in index.values() for t in ts]
    if not tags: return []
    d = tag_time(min(tags)).replace(hour=0); out = []
    while d < today:
        s = d.strftime("%Y%m%d")
        if s not in agg: out.append(s)
        d += dt.timedelta(days=1)
    return out[-KEEP_FC_DAYS:]

if __name__ == "__main__":
    main()
