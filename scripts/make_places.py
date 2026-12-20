"""Build site/places.json (city search on My Forecast) from site/zips.json.

One row per city + state: [name, state, lat*100, lon*100, number of ZIP codes]. The ZIP count
is a rough size ranking (big cities have many ZIPs), used to sort search matches.
Run again only if zips.json changes: python scripts/make_places.py
"""
import json
from collections import defaultdict
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
Z = json.loads((SITE / "zips.json").read_text())
acc = defaultdict(lambda: [0, 0, 0])
for la, lo, city, st in Z.values():
    if st in ("AE", "AA", "AP"):   # military mail, no real place
        continue
    a = acc[(city, st)]
    a[0] += la; a[1] += lo; a[2] += 1
rows = [[c, s, round(a[0] / a[2]), round(a[1] / a[2]), a[2]] for (c, s), a in acc.items()]
rows.sort(key=lambda r: (-r[4], r[0]))
(SITE / "places.json").write_text(json.dumps(rows, separators=(",", ":"), ensure_ascii=False))
print(len(rows), "places")
