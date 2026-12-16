import requests, time, json
r = requests.get("https://maps.communicatewx.com/live/status.json", params={"t": time.time()}, timeout=30)
print("status", r.status_code)
if r.ok:
    S = r.json(); print("at", S["at"], "started", S["started"], "procs", S["procs"])
    print(json.dumps(S["state"])[:600])
    for l in S["log"][-25:]: print("  ", l[:200])
