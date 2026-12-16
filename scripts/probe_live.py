"""Print what the live manifest says about meteograms, ensembles and saved runs, and check the R2 files exist."""
import requests, json, time
M = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=30).json()
for m in M.get("models", []):
    em = m.get("ensmeteo"); print(m["id"], "tag", m.get("tag"), "meteo", len(m.get("meteo") or []), "mruns", m.get("mruns"), "m_n", m.get("m_n"), "nh", m.get("nh"), "ensmeteo", json.dumps(em)[:200] if em else None)
    base = m.get("base")
    if em and base:
        for t in em.get("runs", [em.get("tag")]):
            for p in ("index.json", "VA/mean.json", "VA/snow.json"):
                r = requests.get(f"{base}/ens/{m['id']}/{t}/{p}", timeout=30); print("   ens", t, p, r.status_code, len(r.content))
    for t in (m.get("mruns") or []):
        r = requests.get(f"{base}/meteo/{m['id']}/{t}/VA.json", timeout=30); print("   meteo", t, r.status_code, len(r.content))
        if r.ok:
            d = r.json(); a = d["airports"].get("KLFI") or next(iter(d["airports"].values()))
            print("     keys", sorted(a)[:30]); print("     snow", a.get("snow", [])[:20], "sn6", a.get("sn6", [])[:12])
