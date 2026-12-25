"""Checks a finished fast lane test under wtest/ (every hour there, every map a real picture, same maps as the live
copy) and removes the test files again. The live site is not touched."""
import os, sys
sys.path.insert(0, "scripts")
import lane, r2read
P = "wtest/"; M = os.environ["LANE_MODEL"]; assert os.environ["LANE_PREFIX"] == P
S = lane.Store(); tag = os.environ["RUN"].replace("-", "").replace("T", "")[:10]
e = S.get(f"live/lane-{M}.json")["models"][0]; X = S.get(f"lane/h/{M}/{tag}/index.json"); bad = 0
print("run", e["tag"], "hours", e["nh"], "of", e["all_n"], "| products", len(e["params"]), "| regions", len(e["regions"]), "| base", e["base"], "| sig", e["sig"], flush=True)
for h, (name, lens) in sorted(X["h"].items(), key=lambda x: int(x[0])):
    b = r2read.get_bytes(f"{P}lane/h/{M}/{tag}/{name}.pk"); at = 0
    for k, n in zip(X["keys"], lens):
        if n and not k.startswith("grid/") and (b[at:at + 4] != b"RIFF" or b[at + 8:at + 12] != b"WEBP"): bad += 1
        at += n
    print(f"F{h}: {sum(1 for n in lens if n)} maps, {len(b) / 1e6:.1f} MB, sizes add up: {at == len(b)}", flush=True)
print("maps at the wrong place:", bad, "| marker:", S.get(f"live/lane-{M}-v.json"))
for src, key in (("server", f"srv/h/{M}/{tag}/index.json"), ("site build", f"h/{M}/{tag}/index.json")):
    L = r2read.get_json(key)
    if not L: print(src, "has no copy"); continue
    miss = {}
    for h, (_, lens) in L["h"].items():
        mine = {k for k, n in zip(X["keys"], X["h"].get(h, [0, []])[1]) if n}
        for k, n in zip(L["keys"], lens):
            if n and k not in mine: miss.setdefault(k.split("/")[1], []).append(h + "/" + k.split("/")[0])
    print("maps the", src, "has and the lane does not:", {k: (len(v), v[:3]) for k, v in miss.items()} or "none")
gone = [k for p in (f"lane/h/{M}/", f"lane/part/{M}/", f"lane/claim/{M}/", f"live/lane-{M}", f"srv/acc/{M}/", f"acc/{M}/") for k in S.ls(p)]; S.rm(gone); print("removed", len(gone), "test files under", P)
