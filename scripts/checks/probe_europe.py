"""Draws two Europe hours of the newest complete GFS and Euro run on a GitHub machine, writing under etest/ in storage, checks
them and removes them again. Also prints what scripts/europe.py would do right now. The live site is not touched."""
import os, sys, time
P = "etest/"; os.environ.update(EU_PREFIX=P, LANE_PREFIX=P, LANE_HOURS="6,24"); sys.path.insert(0, "scripts")
import europe, lane, r2read, lanes, datetime as dt
print("right now:", europe.us_first() or "Europe may draw", "| to do:", [(m, f"{r:%d %HZ}") for m, r in europe.due()], "| note from the site build:", r2read.get_json(europe.BUSY), flush=True)
S = lane.Store(); man = {m["id"]: m for m in r2read.live_manifest()["models"]}; europe.us_first = lambda now=None: None      # (two hours on one machine: draws whatever the time)
for mid in europe.MODELS:
    tag = next(x["tag"] for x in [man[mid], *man[mid]["prev"]] if x["nh"] >= 25); run = dt.datetime.strptime(tag, "%Y%m%d%H")
    os.environ["RUN"] = f"{mid} {run.isoformat()}"; sys.argv = ["europe.py", "0", "1"]; t = time.time(); europe.main()
    e = S.get(f"live/lane-{mid}.json")["models"][0]; X = S.get(f"lane/h/{mid}/{tag}/index.json"); bad = 0
    for h, (name, lens) in sorted(X["h"].items(), key=lambda x: int(x[0])):
        b = r2read.get_bytes(f"{P}lane/h/{mid}/{tag}/{name}.pk"); at = 0
        for k, n in zip(X["keys"], lens):                  # (grid/... = the numbers for the interactive map)
            if n and (b[at:at + 4] != b"CWG1" if k.startswith("grid/") else b[at:at + 4] != b"RIFF" or b[at + 8:at + 12] != b"WEBP"): bad += 1
            at += n
        print(f"{mid} F{h}: {sum(1 for k, n in zip(X["keys"], lens) if n and not k.startswith("grid/"))} maps, {sum(1 for k, n in zip(X["keys"], lens) if n and k.startswith("grid/"))} sets of numbers, {len(b) / 1e6:.1f} MB, sizes add up: {at == len(b)}", flush=True)
    print(mid, tag, "hours", e["nh"], "| regions", [r["id"] for r in e["regions"]], "| base", e["base"], "| bad maps", bad, f"| {time.time() - t:.0f} s", flush=True)
gone = list(S.ls("")); assert P == "etest/"; S.rm(gone); print("removed", len(gone), "test files under", P)
