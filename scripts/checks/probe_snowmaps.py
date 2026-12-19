"""Save the newest total-snowfall frame (CONUS, and one region) of every model, from both copies (GitHub's and the
server's), into probe-out/ so they can be looked at: do they have the amounts at the big cities?"""
import os, sys, json, pathlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import r2read
out = pathlib.Path("probe-out"); out.mkdir(exist_ok=True)
c = r2read._client(); B = os.environ["R2_BUCKET"]
ents = [("gh", m) for m in (r2read.live_manifest() or {}).get("models", [])] + [("srv", m) for m in (r2read.get_json("live/models.json") or {}).get("models", [])]
for src, m in ents:
    if not m.get("hp"): continue
    for tagd in [m] + list(m.get("prev") or [])[:1]:
        tag, base = tagd.get("tag"), tagd.get("base") or m["base"]
        X = r2read.get_json(f"{base}/h/{m['id']}/{tag}/index.json")
        if not X: print(src, m["id"], tag, "no index"); continue
        for key in ("conus/snow_tot", "midatl/snow_tot", "conus/snow_kuch", "conus/snow7d"):
            if key not in X["keys"]: continue
            ki = X["keys"].index(key)
            hrs = sorted((int(h), v) for h, v in X["h"].items() if len(v[1]) > ki and v[1][ki])
            if not hrs: print(src, m["id"], tag, key, "no hours"); continue
            h, (name, lens) = hrs[-1]; off = sum(lens[:ki])
            b = c.get_object(Bucket=B, Key=r2read.key_of(f"{base}/h/{m['id']}/{tag}/{name}.pk"), Range=f"bytes={off}-{off + lens[ki] - 1}")["Body"].read()
            fn = out / f"{m['id']}_{src}_{tag}_{key.replace('/', '_')}_f{h:03d}.webp"; fn.write_bytes(b)
            print(src, m["id"], tag, "sig", X.get("sig"), key, f"f{h:03d}", len(b), "bytes", f"({len(hrs)} hours)")
