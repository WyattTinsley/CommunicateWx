"""Draws the observed snowfall maps (scripts/obs_snow.py) into the wtest/ test folder in storage, to check them (removed again at the end unless KEEP=1)."""
import os, sys, time
sys.path.insert(0, "scripts"); os.makedirs("probe-out", exist_ok=True); os.environ["LANE_PREFIX"] = "wtest/"
import obs_snow, lane
import datetime as dt, requests, tempfile, xarray as xr
u = f"{obs_snow.BASE}/202612/sfav2_CONUS_72h_2026122400"; open("/tmp/a.nc", "wb").write(requests.get(u + ".nc", timeout=40).content); print(xr.open_dataset("/tmp/a.nc"))
open("probe-out/noaa.png", "wb").write(requests.get(u + ".png", timeout=40).content)
t = time.time(); print(obs_snow.draw("probe-out"), round(time.time() - t), "s"); L = lane.Store()
for f in os.listdir("probe-out"): L.put("obs/" + f, open("probe-out/" + f, "rb").read(), "image/webp" if f.endswith("webp") else "application/json"); print("put", f)
if os.environ.get("KEEP") != "1": gone = L.ls("obs/"); L.rm(gone); print("removed", len(gone), "test files")
