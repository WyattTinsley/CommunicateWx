"""The app's forecast report card (data/report.json): what the National Weather Service forecast said the evening before,
and 3, 5 and 7 days before, next to what each official climate station then measured.

Forecasts: the NWS's own forecast grids (NDFD), kept by NOAA in the public bucket noaa-ndfd-pds. Measurements: the daily
climate reports (CLI), by way of Iowa State University. One file is made a day. What was read is kept in site/report_raw.json,
so a normal day reads one evening of forecasts; an empty start fills in a few days per build until it has them all.

site/report_raw.json: {"st": {id: [name, lat, lon]}, "f": {evening: {id: [highs 1 to 7 days ahead, chance of rain or snow tomorrow]}}, "o": {day: {id: [high, wet]}}}
data/report.json: {"at", "days": [30 days], "st": [[name, lat, lon, [[forecast high, measured high, chance, wet], ...], [[3, average miss, days], ...]], ...]}
"""
import datetime as dt, json, re, time

S3 = "https://noaa-ndfd-pds.s3.amazonaws.com"
AREAS = "URS"             # the lower 48, Alaska, Hawaii: the third letter of the file names
DAYS, LEADS, FILL = 30, (3, 5, 7), 10   # days shown, days ahead scored, evenings read per build
STEP = dt.timedelta(days=1)
D = lambda s: dt.date.fromisoformat(s)

def newest(get, var, code, day):
    """The last file sent out before 23:15 UTC (early evening in the East, afternoon in the West) on a day."""
    t = get(f"{S3}/?list-type=2&prefix=wmo/{var}/{day:%Y/%m/%d}/{code}_").text
    k = sorted(x for x in re.findall(r"<Key>([^<]+)</Key>", t) if x[-4:] < "2315" and x[-4:] >= "1700")
    return get(f"{S3}/{k[-1]}").content if k else None

def fields(blob):
    """Each GRIB message in a file as (start of its hours, end, grid handle)."""
    import eccodes as ec
    i = 0
    while (i := blob.find(b"GRIB", i)) >= 0:
        n = int.from_bytes(blob[i + 8:i + 16], "big"); h = ec.codes_new_from_message(blob[i:i + n]); i += n
        try:
            z = lambda a, b: dt.datetime.strptime(f"{ec.codes_get(h, a):08d}{ec.codes_get(h, b):04d}", "%Y%m%d%H%M")
            yield z("dataDate", "dataTime") + dt.timedelta(hours=ec.codes_get(h, "startStep")), z("validityDate", "validityTime"), h
        finally: ec.codes_release(h)

IDX = {}
def pick(h, st):
    """{station: value} at the closest grid point, up to 5 km away."""
    import eccodes as ec, numpy as np
    key = tuple(ec.codes_get(h, k) for k in ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees"))
    if key not in IDX:
        la = ec.codes_get_array(h, "latitudes"); lo = (ec.codes_get_array(h, "longitudes") + 180) % 360 - 180; o = {}
        for s, (_, y, x) in st.items():
            near = np.flatnonzero((abs(la - y) < .06) & (abs(lo - x) < .12))
            if len(near):
                d = (la[near] - y) ** 2 + ((lo[near] - x) * np.cos(np.radians(y))) ** 2; j = d.argmin()
                if d[j] < .045 ** 2: o[s] = int(near[j])
        IDX[key] = o
    v = ec.codes_get_values(h)
    if ec.codes_get(h, "alternativeRowScanning"):              # these grids run left to right, then right to left; the coordinates above don't
        v = v.reshape(-1, ec.codes_get(h, "Ni")).copy(); v[1::2] = v[1::2, ::-1].copy(); v = v.ravel()
    miss = ec.codes_get(h, "missingValue")
    return {s: float(v[i]) for s, i in IDX[key].items() if v[i] != miss and v[i] < 9000}

def evening(get, day, st):
    """{station: [highs for the next 7 days, tomorrow's chance]} from the forecast out that evening."""
    out = {}
    for a in AREAS:
        got = 0
        for var, code in (("maxt", f"YG{a}Z98"), ("maxt", f"YG{a}Z97"), ("pop12", f"YD{a}Z98")):
            blob = newest(get, var, code, day)
            if not blob: continue
            for start, end, h in fields(blob):
                if var == "maxt":                              # the day a high belongs to is the one its hours start in
                    n = ((end - dt.timedelta(hours=12)).date() - day).days
                    if not 1 <= n <= 7: continue
                    for s, v in pick(h, st).items(): out.setdefault(s, [None] * 8)[n - 1] = round((v - 273.15) * 1.8 + 32)
                elif start.date() == day + STEP and start.hour >= 6 or end == dt.datetime.combine(day + 2 * STEP, dt.time(12)):
                    for s, v in pick(h, st).items(): r = out.setdefault(s, [None] * 8); r[7] = max(r[7] or 0, round(v))
                got += 1
        if a == "U" and not got: return None
    return out

def tidy(n):
    n = re.sub(r"\s*\((asos|awos|amos)\)", "", n.replace("_", " "), flags=re.I).split("/")[0].title()
    for a, b in (("Intl|Internatio|Intnl", "International"), ("Arpt|Ap|Airpor", "Airport"), ("Rgnl", "Regional"), ("Muni", "Municipal"), ("Ohare|O Hare", "O'Hare")): n = re.sub(rf"\b({a})\b", b, n)
    return n.strip()

def measured(get, day):
    """({station: [name, lat, lon]}, {station: [high, 1 if it was a wet day]})"""
    st, o = {}, {}; num = lambda v: v if isinstance(v, (int, float)) else None
    for f in get(f"https://mesonet.agron.iastate.edu/geojson/cli.py?dt={day}").json()["features"]:
        p = f["properties"]; hi, q = num(p.get("high")), p.get("precip"); wet = 0 if q in ("T", 0) else int(q >= .01) if num(q) is not None else None
        if hi is None and wet is None: continue
        st[p["station"]] = [tidy(p["name"]), round(p["lat"], 3), round(p["lon"], 3)]; o[p["station"]] = [hi, wet]
    return st, o

def card(raw, today):
    """The file the app reads. None when there aren't enough days yet."""
    days = [today - k * STEP for k in range(DAYS, 0, -1)]; L = []
    for s, (name, la, lo) in sorted(raw["st"].items()):
        R, far = [], []
        for d in days:
            f, o = raw["f"].get(str(d - STEP), {}).get(s) or [None] * 8, raw["o"].get(str(d), {}).get(s) or [None, None]
            R.append([f[0], o[0], f[7], o[1]])
        for n in LEADS:
            M = []
            for d in days:
                f, o = raw["f"].get(str(d - n * STEP), {}).get(s), raw["o"].get(str(d), {}).get(s)
                if f and o and f[n - 1] is not None and o[0] is not None: M.append(abs(f[n - 1] - o[0]))
            if len(M) >= 10: far.append([n, round(sum(M) / len(M), 1), len(M)])
        if sum(r[0] is not None and r[1] is not None for r in R) >= 10: L.append([name, la, lo, R, far])
    return {"at": str(today), "days": [str(d) for d in days], "st": L} if len(L) >= 200 else None

def update(raw, today, get, limit=240):
    """Fills in what is missing, newest first. Returns True when something was added."""
    for k in ("st", "f", "o"): raw.setdefault(k, {})
    t0, new = time.time(), 0
    for k in range(1, DAYS + 1):                               # a report can come late or be corrected, so the last three days are read again
        d = str(today - k * STEP)
        if d in raw["o"] and (k > 3 or raw.get("oat") == str(today)): continue
        st, o = measured(get, d)
        if len(o) > 100 or k > 3: raw["o"][d] = o; raw["st"].update({s: v for s, v in st.items() if s not in raw["st"]}); new += 1
    raw["oat"] = str(today); n = 0
    for k in range(1, DAYS + max(LEADS) + 1):
        d = today - k * STEP
        if str(d) in raw["f"]: continue
        if n >= FILL or time.time() - t0 > limit: break
        f = evening(get, d, raw["st"]); n += 1
        if f is not None or k > 2: raw["f"][str(d)] = f or {}; new += 1
    keep = str(today - (DAYS + max(LEADS) + 1) * STEP)
    for k in ("f", "o"): raw[k] = {d: v for d, v in raw[k].items() if d >= keep}
    return bool(new)

def make(get, read, keep, now):
    """read(name) -> saved file or None; keep(name, text) saves one. Returns the app's file as text, or None."""
    today = (now - dt.timedelta(hours=15)).date()              # yesterday's climate reports are all in by 15 UTC
    old, raw = read("site/report.json") or {}, read("site/report_raw.json") or {}
    full = all(str(today - k * STEP) in raw.get("f", {}) for k in range(1, DAYS + max(LEADS) + 1))
    if not (old.get("at") == str(today) and full) and update(raw, today, get): keep("report_raw.json", json.dumps(raw, separators=(",", ":")))
    c = card(raw, today)
    if c: t = json.dumps(c, separators=(",", ":")); keep("report.json", t); return t
    return json.dumps(old, separators=(",", ":")) if old else None
