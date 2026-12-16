"""Draw a few production maps (the real draw_map) for review: t2m and ptype on CONUS, a region and a state."""
import os, sys, pathlib, datetime as dt
os.environ.setdefault("MODEL_REGIONS", "conus,central,s_va,s_co")
sys.path.insert(0, os.path.dirname(__file__))
import models as M
from PIL import Image
M.build_regions(); M.warm_cartopy()
out = pathlib.Path("prod"); os.makedirs("demo", exist_ok=True)
for mid, f in (("gfs", 78), ("gfs", 192), ("aifs", 186)):
    run = os.environ.get("DEMO_RUN", "2026-12-16T00:00")
    done, notes, _ = M.work((mid, run, f, out, ["t2m", "ptype"]))
    print(mid, f, done, notes[:5], flush=True)
for p in out.rglob("*.webp"):
    Image.open(p).convert("RGB").save(f"demo/{p.parts[-4]}-{p.parts[-3]}-{p.parts[-2]}-{p.stem}.png")
print(sorted(os.listdir("demo")))
