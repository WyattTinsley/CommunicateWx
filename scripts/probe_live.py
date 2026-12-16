import requests, json, time
M = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=30).json()
for m in M.get("models", []):
    if not m.get("meteo"): continue
    d = requests.get(f"https://communicatewx.com/data/meteo/{m['id']}/VA.json", params={"t": time.time()}, timeout=30).json()
    a = d["airports"]["KLFI"]; v = a["v"]
    print(m["id"], "hours", len(d["hours"]), d["hours"][:6], "scale", {k: d.get(k) for k in d if k not in ("airports", "hours")})
    for k in sorted(v): print("   ", k, str(v[k][:24])[:220])
for m in M.get("models", []):
    em = m.get("ensmeteo")
    if not em: continue
    for t in em["runs"]:
        D = requests.get(f"{m['base']}/ens/{m['id']}/{t}/VA/mean.json", timeout=30).json()
        P = D.get("ap", {}).get("KLFI") or {}
        print(m["id"], t, "keys", list(D)[:8], "KLFI vars", list(P), "hours", len(D.get("hours", [])))
