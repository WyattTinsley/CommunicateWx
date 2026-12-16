import requests, json, time
M = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=60).json()
for mid in ("hrrr", "rrfs"):
    e = next(m for m in M["models"] if m["id"] == mid)
    X = requests.get(f"{e['base']}/h/{mid}/{e['tag']}/index.json", params={"v": e.get("v")}, timeout=60).json()
    ks = X["keys"]; print(mid, e["tag"], "keys", len(ks), [k for k in ks if "conus" in k][:12])
    for hh in ("0", "5", "18"):
        nm, lens = X["h"][hh]; d = dict(zip(ks, lens))
        print(" h", hh, nm, {k: v for k, v in d.items() if "conus" in k})
        if hh == "5":
            k = next(k for k in ks if k.startswith("t2m") and "conus" in k); i = ks.index(k); o = sum(lens[:i])
            r = requests.get(f"{e['base']}/h/{mid}/{e['tag']}/{nm}.pk", headers={"Range": f"bytes={o}-{o+lens[i]-1}"}, timeout=60)
            print("  t2m bytes", r.status_code, len(r.content), r.content[:16])
