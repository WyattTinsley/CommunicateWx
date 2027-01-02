"""Makes site/mapgeo/europe.json for the interactive map: land, lakes, borders and towns from Natural Earth (public domain),
lines as [x0,y0,dx,dy,...] in degrees x 1000, towns as [name, country, lat x 100, lon x 100, size 1-3]. Run by hand if it ever has to change."""
import json, pathlib, sys
AK = "alaska" in sys.argv[1:]              # python make_europe_geo.py alaska -> alaska.json: Alaska and Hawaii (the page has their towns already)
import cartopy.io.shapereader as sr
from shapely.geometry import box
from shapely.ops import unary_union
ALL = "world" in sys.argv[1:]              # python make_europe_geo.py world -> hemi.json: the whole world, simpler (1:50m), with its biggest towns outside the US, Canada and Europe
W = box(-180, -85, 180, 83.7) if ALL else box(-180, 14, -120, 76) if AK else box(-40, 24, 66, 78)                       # past the edges of the numbers (scripts/grids.py), so the cut edges never show

def geoms(kind, cat, res="10m"): return list(sr.Reader(sr.natural_earth(res, cat, kind)).records())
def rings(g):
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "Polygon": yield p.exterior; yield from p.interiors
        elif p.geom_type == "LineString": yield p
def enc(line):
    pts = [(round(x * 1000), round(y * 1000)) for x, y in line.coords]; out = list(pts[0]); a = pts[0]
    for b in pts[1:]:
        if b != a: out += [b[0] - a[0], b[1] - a[1]]; a = b
    return out if len(out) > 2 else None
def lines(gs, tol, small=0):
    out = []
    for g in gs:
        for c in getattr(g, "geoms", [g]):
            if c.is_empty or (small and c.geom_type == "Polygon" and c.area < small): continue
            out += [e for e in map(enc, rings(c.simplify(tol))) if e]
    return out
cut = lambda recs: [g for g in (r.geometry.buffer(0).intersection(W) if "Polygon" in r.geometry.geom_type else r.geometry.intersection(W) for r in recs) if not g.is_empty]
R = "50m" if ALL else "10m"
land = unary_union(cut(geoms("land", "physical", R)))
lakes = cut([r for r in geoms("lakes", "physical", R) if (r.attributes.get("scalerank") or 9) <= (2 if ALL else 5)])
borders = cut(geoms("admin_0_boundary_lines_land", "cultural", R) + ([r for r in geoms("admin_1_states_provinces_lines", "cultural") if r.attributes.get("ADM0_A3") in ("CAN", "USA") or r.attributes.get("adm0_a3") in ("CAN", "USA")] if AK else []))
towns = []
for r in [] if AK else geoms("populated_places_simple", "cultural"):
    a = r.attributes; x, y = a["longitude"], a["latitude"]
    if ALL:
        if -32 < x < 56 and 29 < y < 73 or a["adm0name"] in ("United States of America", "Canada", "Puerto Rico") or a["scalerank"] > 6: continue
    elif not (-32 < x < 56 and 29 < y < 73): continue
    n = a["scalerank"]; towns.append((n, -(a["pop_max"] or 0), [a["name"], a["adm0name"], round(y * 100), round(x * 100), 3 if n <= 2 else 2 if n <= 5 else 1]))
towns = [t[2] for t in sorted(towns, key=lambda t: (-t[2][4], t[0], t[1]))]
t = .05 if ALL else 0
D = {"land": lines([land], t or .012, .03 if ALL else .0006), "lakes": lines(lakes, t or .012, .002), "borders": lines(borders, t or .008), "towns": towns}
out = pathlib.Path(__file__).resolve().parents[2] / ("site/mapgeo/hemi.json" if ALL else "site/mapgeo/alaska.json" if AK else "site/mapgeo/europe.json")
out.write_text(json.dumps(D, separators=(",", ":"), ensure_ascii=False))
print({k: len(v) for k, v in D.items()}, out.stat().st_size // 1000, "KB", towns[:3])
