"""Makes ios/vendor/lines.json: county lines, state lines, highways and towns of the US for the app's black radar map.
Sources: us-atlas 3 (US Census Bureau, public domain) counties-10m.json and Natural Earth 10m roads, North America (public domain),
GeoNames cities1000.txt (CC BY 4.0, credited on the map). Needs pyshp.
Run: python lines.py counties-10m.json ne_10m_roads_north_america cities1000.txt lines.json"""
import json, sys, shapefile

def simple(P, e):
    """Douglas-Peucker."""
    keep = {0, len(P) - 1}; todo = [(0, len(P) - 1)]
    while todo:
        a, b = todo.pop(); (x0, y0), (x1, y1) = P[a], P[b]; dx, dy = x1 - x0, y1 - y0; L = (dx * dx + dy * dy) ** .5; m, k = 0, 0
        for i in range(a + 1, b):
            x, y = P[i]; d = abs(dy * (x - x0) - dx * (y - y0)) / L if L else ((x - x0) ** 2 + (y - y0) ** 2) ** .5
            if d > m: m, k = d, i
        if m > e: keep.add(k); todo += [(a, k), (k, b)]
    return [P[i] for i in sorted(keep)]

def pack(P):
    """Thousandths of a degree: lon, lat, then steps."""
    o, px, py = [], 0, 0
    for x, y in P:
        x, y = round(x * 1000), round(y * 1000)
        if o and x == px and y == py: continue
        o += [x - px, y - py]; px, py = x, y
    return o

t = json.load(open(sys.argv[1])); (sx, sy), (tx, ty) = t["transform"]["scale"], t["transform"]["translate"]; use = {}
for g in t["objects"]["counties"]["geometries"]:
    for ring in g.get("arcs") or []:
        for r in ring if g["type"] == "MultiPolygon" else [ring]:
            for i in r: use.setdefault(max(i, ~i), set()).add(g["id"])
co, st = [], []
for i, ids in use.items():
    x = y = 0; P = []
    for dx, dy in t["arcs"][i]: x += dx; y += dy; P.append((x * sx + tx, y * sy + ty))
    # a line with a county on one side only is a coast or the national border: drawn like a state line
    (st if len(ids) == 1 or len({k[:2] for k in ids}) > 1 else co).append(pack(simple(P, .0015)))
r = shapefile.Reader(sys.argv[2]); F = [f[0] for f in r.fields[1:]]; big, small = [], []
for s in r.iterShapeRecords():
    d = dict(zip(F, s.record))
    if d["country"] != "United States" or d["type"] in ("Ferry", "Unpaved"): continue
    P = list(s.shape.parts) + [len(s.shape.points)]
    for a, b in zip(P, P[1:]):
        L = pack(simple(s.shape.points[a:b], .0025))
        if len(L) > 3: (big if d["class"] in ("Interstate", "Federal") or d["type"] in ("Freeway", "Tollway") else small).append(L)
tw = []
for l in open(sys.argv[3], encoding="utf8"):
    c = l.rstrip("\n").split("\t")
    if c[8] in ("US", "PR") and c[7] not in ("PPLX", "PPLQ", "PPLH", "PPLW", "PPLCH") and int(c[14]) >= 1000 and not c[1].startswith("Township of"):
        tw.append((int(c[14]), c[1], round(float(c[4]) * 100), round(float(c[5]) * 100)))
tw = [[n, a, b] for _, n, a, b in sorted(tw, reverse=True)]   # biggest first
json.dump({"tw": tw, "st": st, "co": co, "hi": big, "rd": small}, open(sys.argv[4], "w"), ensure_ascii=False, separators=(",", ":"))
print(len(st), len(co), len(big), len(small))
