"""Makes ios/canada.json, everything about Canada the app packs: forecast places, towns, and lines for the radar map. prepare.py adds it to the US files.
Sources: Environment and Climate Change Canada's city pages (api.weather.gc.ca, collection citypageweather-realtime, saved as one GeoJSON file),
GeoNames towns of 1,000 people or more (CC BY 4.0, credited on the map), Natural Earth 10m lines, coast, lakes and roads (public domain). Needs pyshp.
Run: python canada.py citypages.json cities.json natural_earth_folder vendor/lines.json canada.json
cities.json: [{name, latitude, longitude, population, timezone, countrycode, admin1code}], from GeoNames cities1000.txt"""
import json, math, sys, shapefile

PROV = dict(zip("01 02 03 04 05 07 08 09 10 11 12 13 14".split(), "AB BC MB NB NL NS ON PE QC SK YT NT NU".split()))


def simple(P, e):
    """Douglas-Peucker, as in lines.py."""
    keep = {0, len(P) - 1}; todo = [(0, len(P) - 1)]
    while todo:
        a, b = todo.pop(); (x0, y0), (x1, y1) = P[a][:2], P[b][:2]; dx, dy = x1 - x0, y1 - y0; L = math.hypot(dx, dy); m, k = 0, 0
        for i in range(a + 1, b):
            x, y = P[i][:2]; d = abs(dy * (x - x0) - dx * (y - y0)) / L if L else math.hypot(x - x0, y - y0)
            if d > m: m, k = d, i
        if m > e: keep.add(k); todo += [(a, k), (k, b)]
    return [P[i] for i in sorted(keep)]


def pack(P):
    o, px, py = [], 0, 0
    for x, y in P:
        x, y = round(x * 1000), round(y * 1000)
        if o and x == px and y == py: continue
        o += [x - px, y - py]; px, py = x, y
    return o


pages, towns, ne, us, out = sys.argv[1:]
C = [c for c in json.load(open(towns)) if c.get("countrycode", "CA") == "CA" and c["admin1code"] in PROV]
C.sort(key=lambda c: -c["population"])
near = lambda la, lo, L: min(L, key=lambda c: math.hypot(c["latitude"] - la, (c["longitude"] - lo) * math.cos(math.radians(la))))
tz, sites = [], []
for f in json.load(open(pages))["features"]:
    p, (lo, la) = f["properties"], f["geometry"]["coordinates"][:2]
    if not (p.get("forecastGroup") or {}).get("forecasts"): continue          # a few pages have readings but no forecast
    st = f["id"][:2].upper()
    z = near(la, lo, [c for c in C if PROV[c["admin1code"]] == st] or C)["timezone"]
    if z not in tz: tz.append(z)
    sites.append([f["id"], round(la, 3), round(lo, 3), tz.index(z), p["name"]["en"]])
# a town is [name, province, lat x 100, lon x 100, size], like places.json, where size is the number of ZIP codes: about one for every 14,000 people
names, tw = set(), []
for c in C:
    k = (c["name"], PROV[c["admin1code"]])
    if k not in names: names.add(k); tw.append([*k, round(c["latitude"] * 100), round(c["longitude"] * 100), max(1, round(c["population"] / 14000))])
for i, la, lo, _, n in sites:                                                    # small northern places are only on the forecast list
    k = (n, i[:2].upper())
    if k not in names and "(" not in n and math.hypot(*(lambda t: (t["latitude"] - la, (t["longitude"] - lo) * math.cos(math.radians(la))))(near(la, lo, C))) > .05:
        names.add(k); tw.append([*k, round(la * 100), round(lo * 100), 1])

have = set()                                                                     # where the US file already has a coast or border
for l in json.load(open(us))["st"]:
    x = y = 0; prev = None
    for i in range(0, len(l), 2):
        x += l[i]; y += l[i + 1]
        n = max(1, int(math.hypot(x - prev[0], y - prev[1]) / 20)) if prev else 1
        for k in range(n):
            q = (x + (prev[0] - x) * k / n, y + (prev[1] - y) * k / n) if prev else (x, y)
            have.add((round(q[0] / 40), round(q[1] / 40)))
        prev = (x, y)
def ours(x, y):
    if not (41.6 < y < 84 and -141.1 < x < -52) or x < -130 and 54.7 < y < 60 and x < -129.9 - (y - 54.7) * 1.95 or y > 76 and x > -73 + (y - 76) * 1.4 or y > 60.5 and x > -62: return False
    a, b = round(x * 25), round(y * 25)
    return not any((a + i, b + j) in have for i in (-1, 0, 1) for j in (-1, 0, 1))
def parts(name, ok):
    r = shapefile.Reader(f"{ne}/{name}.zip"); F = [f[0].lower() for f in r.fields[1:]]
    for s in r.iterShapeRecords():
        d = dict(zip(F, s.record))
        if ok(d):
            P = list(s.shape.parts) + [len(s.shape.points)]
            for a, b in zip(P, P[1:]): yield d, s.shape.points[a:b]
def runs(P):
    cur = []
    for q in P:
        if ours(*q[:2]): cur.append(q)
        else:
            if len(cur) > 1: yield cur
            cur = []
    if len(cur) > 1: yield cur

st, hi, rd = [], [], []
def add(to, P, e):
    e = e * (3 if P[0][1] > 60 else 1); s = simple(P, e)
    if max(q[0] for q in s) - min(q[0] for q in s) + max(q[1] for q in s) - min(q[1] for q in s) > e * 12: to.append(pack([q[:2] for q in s]))
for _, P in parts("ne_10m_admin_1_states_provinces_lines", lambda d: d["adm0_a3"] == "CAN"): add(st, P, .003)
for _, P in parts("ne_10m_coastline", lambda d: True):
    for q in runs(P): add(st, q, .006)
for _, P in parts("ne_10m_lakes", lambda d: d["scalerank"] <= 1):
    for q in runs(P): add(st, q, .006)
kinds = {}
for d, P in parts("ne_10m_roads_north_america", lambda d: d["country"] == "Canada" and d["type"] not in ("Ferry", "Unpaved")):
    kinds[d["class"], d["type"]] = kinds.get((d["class"], d["type"]), 0) + 1
    add(hi if d["class"] in ("Interstate", "Federal") or d["type"] in ("Freeway", "Tollway") else rd, P, .004)
json.dump({"tz": tz, "sites": [s[:4] for s in sites], "towns": tw, "st": st, "hi": hi, "rd": rd}, open(out, "w"), ensure_ascii=False, separators=(",", ":"))
print(len(sites), "forecast places,", len(tw), "towns,", len(st), "lines,", len(hi), "highways,", len(rd), "roads", kinds)
