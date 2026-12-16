"""Probe NOMADS AIGFS / AIGEFS layout."""
import re, requests
B = "https://nomads.ncep.noaa.gov/pub/data/nccf/com/"
def ls(u):
    r = requests.get(u, timeout=60); print("GET", u, r.status_code)
    return re.findall(r'href="([^"?/][^"]*)"', r.text) if r.ok else []
for prod in ("aigfs", "aigefs"):
    top = ls(B + prod + "/"); print(top[:10])
    for v in [x for x in top if x.startswith("prod") or x.startswith("v")][:2]:
        days = ls(B + prod + "/" + v); print(days[-4:])
        if days:
            d = B + prod + "/" + v + days[-1]; sub = ls(d); print(sub)
            for s in sub[-1:]:
                l2 = ls(d + s); print(l2[:30])
                for s2 in [x for x in l2 if x.endswith("/")][:3]:
                    l3 = ls(d + s + s2); print(s2, l3[:25])
                    for s3 in [x for x in l3 if x.endswith("/")][:2]:
                        print(s3, ls(d + s + s2 + s3)[:25])
idx = [x for x in ls(B + "aigfs/prod/") if x]
