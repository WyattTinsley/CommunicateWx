"""Makes site/tides.json, the list behind the app's Beach and tides page (ios/beach.js). Run it by hand once in a while: python ios/tides.py
s = NOAA tide stations [id, name, state, lat, lon, 1 if it has a full curve, surf forecast zone], w = water temperature gauges [id, name, lat, lon].
A station gets a surf zone when it's within 8 miles of a zone the Weather Service writes a surf forecast (SRF) for. Many offices only write them in beach season, so the zones come from July and from now."""
import json, math, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

NOAA, NWS = "https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=", "https://api.weather.gov"
IEM = "https://mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py?fmt=text&limit=1&sdate=2026-07-10T00:00Z&edate=2026-07-15T00:00Z&pil=SRF"
OFFICES = "CAR GYX BOX OKX PHI LWX AKQ MHX ILM CHS JAX MLB MFL KEY TBW TAE MOB LIX LCH HGX CRP BRO SGX LOX MTR EKA MFR PQR SEW HFO SJU".split()


def get(url):
    for i in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "weather site build"}), timeout=60).read().decode()
        except Exception as e:
            err = e
    print("missed", url, err)
    return ""


def zones(text):
    out = set()
    for ugc in re.findall(r"^([A-Z]{2}Z\d{3}[-\dA-Z>\n]*?)-?\d{6}-", text, re.M):
        st = ""
        for part in re.split(r"[-\s]+", ugc):
            m = re.match(r"([A-Z]{2}Z)?(\d{3})(?:>(\d{3}))?$", part)
            if m:
                st = m[1] or st
                out |= {f"{st}{n:03}" for n in range(int(m[2]), int(m[3] or m[2]) + 1)}
    return out


def title(name):
    """WASHINGTON, Washington Channel becomes Washington, Washington Channel."""
    return re.sub(r"\b[A-Z]{3,}\b", lambda m: m[0] if m[0] in ("ICWW", "USS", "NAS", "USN", "USCG") else m[0].capitalize(), re.sub(r"\s+", " ", name).strip())


def office(o):
    now = json.loads(get(f"{NWS}/products/types/SRF/locations/{o}") or "{}").get("@graph", [])[:1]
    return {z: o for t in [get(IEM + o)] + [json.loads(get(g["@id"]))["productText"] for g in now] for z in zones(t)}


def rings(z):
    g = json.loads(get(f"{NWS}/zones/forecast/{z}") or "{}").get("geometry") or {}
    polys = [p for x in g.get("geometries", [g]) for p in ([x["coordinates"]] if x.get("type") == "Polygon" else x.get("coordinates", []))]
    return [p[0] for p in polys]


def miles(la, lo, ring):
    """0 inside the ring, else the distance to its nearest edge."""
    k, best, inside = math.cos(math.radians(la)), 1e9, False
    pts = [((x - lo) * k * 69.1, (y - la) * 69.1) for x, y, *_ in ring]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if (y1 > 0) != (y2 > 0) and x1 - y1 * (x2 - x1) / (y2 - y1) > 0:
            inside = not inside
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, -(x1 * dx + y1 * dy) / (dx * dx + dy * dy))) if dx or dy else 0
        best = min(best, math.hypot(x1 + t * dx, y1 + t * dy))
    return 0 if inside else best


if __name__ == "__main__":
    tide, temp = (json.loads(get(NOAA + t))["stations"] for t in ("tidepredictions", "watertemp"))
    with ThreadPoolExecutor(8) as ex:
        where = {z: o for d in ex.map(office, OFFICES) for z, o in d.items()}
        shape = dict(zip(where, ex.map(rings, where)))
    box = {z: (min(p[1] for r in R for p in r), max(p[1] for r in R for p in r), min(p[0] for r in R for p in r), max(p[0] for r in R for p in r)) for z, R in shape.items() if R}
    rows = []
    for s in tide:
        la, lo = s["lat"], s["lng"]
        near = [(min(miles(la, lo, r) for r in shape[z]), z) for z, b in box.items() if b[0] - .2 < la < b[1] + .2 and b[2] - .2 < lo < b[3] + .2]
        d, z = min(near, default=(99, ""))
        rows.append([s["id"], title(s["name"]), s["state"] or "", round(la, 3), round(lo, 3), int(s["type"] == "R"), f"{where[z]} {z}" if d <= 8 else ""])
    print(len(rows), "tide stations,", sum(1 for r in rows if r[6]), "with a surf zone,", len(box), "zones")
    if len(rows) < 3000 or len(temp) < 150 or len(box) < 80:
        raise SystemExit("too few, so the old file stays")
    out = {"s": rows, "w": [[s["id"], title(s["name"]), round(s["lat"], 3), round(s["lng"], 3)] for s in temp]}
    (Path(__file__).parent.parent / "site/tides.json").write_text(json.dumps(out, separators=(",", ":")))
