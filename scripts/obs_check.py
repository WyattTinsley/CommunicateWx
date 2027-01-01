"""Broken airport sensors: a day's high, low or rain that no station nearby comes close to is taken out before the Observations map shows it.
(Dec 31 2026: 97.7 degrees in Booneville, Missouri on a 45 degree day, and 16.2 inches of rain at one Tampa airport.)
Only values that can't be real go; site/airport.js is stricter for the "Today's extremes" list."""
import math

def _near(o, rows, k):
    return [x[k] for x in rows if x is not o and x.get(k) is not None and abs(x["lat"] - o["lat"]) < 1.3 and abs(x["lon"] - o["lon"]) < 1.9
            and math.hypot((x["lat"] - o["lat"]) * 69, (x["lon"] - o["lon"]) * 69 * math.cos(math.radians(o["lat"]))) < 90]

BAD = {"max_tmpf": lambda v, N: v > max(N) + 15, "min_tmpf": lambda v, N: v < min(N) - 30, "pday": lambda v, N: v > 3 * max(N) + 2}

def drop_bad(rows):
    """Sets impossible values to None in place; returns what was dropped. Needs 4 neighbors to judge by."""
    bad = []
    for k, f in BAD.items():
        for o in rows:
            if o.get(k) is None or k == "pday" and o[k] <= 2: continue
            N = _near(o, rows, k)
            if len(N) >= 4 and f(o[k], N): bad.append((o, k))
    for o, k in bad:
        o["_"] = f"{o['id']} {k} {o[k]}"
    out = [o.pop("_", f"{o['id']} {k}") for o, k in bad]
    for o, k in bad: o[k] = None
    return out
