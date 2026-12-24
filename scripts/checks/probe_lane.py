"""Runs the fast lane (scripts/lane.py) for two GFS hours on one GitHub machine, writing under wtest/ in storage, checks
what came out, times it, and removes the test files again. The live site is not touched."""
import datetime as dt, json, os, subprocess, sys, time
sys.path.insert(0, "scripts")
P = "wtest/"; H = os.environ.get("HOURS", "6,240")
os.environ.update(LANE_PREFIX=P, CWX_PREFIX=P, LANE_HOURS=H, LANE_MINUTES="25", R2_PUBLIC_URL="https://maps.communicatewx.com")
t = dt.datetime.utcnow() - dt.timedelta(hours=5, minutes=20); t = t.replace(hour=t.hour // 6 * 6, minute=0, second=0, microsecond=0)
os.environ["RUN"] = t.isoformat()
t0 = time.time(); r = subprocess.run([sys.executable, "-u", "scripts/lane.py", "gfs", "0", "1"]).returncode
import lane, r2read
S = lane.Store(); tag = f"{t:%Y%m%d%H}"
e = S.get("live/lane-gfs.json")["models"][0]; X = S.get(f"lane/h/gfs/{tag}/index.json")
print("exit", r, "in", round(time.time() - t0), "s | run", e["tag"], "hours", e["nh"], "of", e["all_n"], "| products", len(e["params"]), "| base", e["base"], flush=True)
bad = 0
for h, (name, lens) in X["h"].items():
    b = r2read.get_bytes(f"{P}lane/h/gfs/{tag}/{name}.pk"); at = 0
    for n in lens:
        if n and (b[at:at + 4] != b"RIFF" or b[at + 8:at + 12] != b"WEBP"): bad += 1
        at += n
    print(f"F{h}: {sum(1 for n in lens if n)} maps, {len(b) / 1e6:.1f} MB, sizes add up: {at == len(b)}", flush=True)
print("maps at the wrong place:", bad, "| marker:", S.get("live/lane-gfs-v.json"))
gone = [k for p in ("lane/", "live/lane-gfs", "acc/gfs/") for k in S.ls(p)]; S.rm(gone); print("removed", len(gone), "test files under", P)
