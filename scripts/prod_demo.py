"""Draw a few production maps (the real draw_map) for review: t2m and ptype on CONUS, a region and a state."""
import os, sys, pathlib, datetime as dt
os.environ.setdefault("MODEL_REGIONS", os.environ.get("DEMO_REGIONS") or "conus,central,s_va,s_co")
sys.path.insert(0, os.path.dirname(__file__))
import models as M
from PIL import Image
M.build_regions(); M.warm_cartopy()
out = pathlib.Path("prod"); os.makedirs("demo", exist_ok=True)
jobs = [(j.split(":")[0], int(j.split(":")[1])) for j in (os.environ.get("DEMO_JOBS") or "gfs:78,gfs:192,aifs:186").split(",")]
ids = (os.environ.get("DEMO_PARAMS") or "t2m,ptype").split(",")
import datetime as dt
for mid, f in jobs:
    S = M.SOURCES[mid]
    run = os.environ.get("DEMO_RUN") or S.latest_run(dt.datetime.utcnow()).isoformat()
    want = [p["id"] for p in M.model_params(S) if p["id"] in ids]
    done, notes, _ = M.work((mid, run, f, out, want))
    print(mid, f, done, notes[:5], flush=True)
for p in out.rglob("*.webp"):
    Image.open(p).convert("RGB").save(f"demo/{p.parts[-4]}-{p.parts[-3]}-{p.parts[-2]}-{p.stem}.png")
print(sorted(os.listdir("demo")))
