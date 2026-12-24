"""Draws the observed snowfall maps (scripts/obs_snow.py) into the wtest/ test folder in storage, to look at them before they go live."""
import os, sys, time
sys.path.insert(0, "scripts"); os.makedirs("probe-out", exist_ok=True); os.environ["LANE_PREFIX"] = "wtest/"
import obs_snow, lane
t = time.time(); print(obs_snow.draw("probe-out"), round(time.time() - t), "s"); L = lane.Store()
for f in os.listdir("probe-out"): L.put("obs/" + f, open("probe-out/" + f, "rb").read(), "image/webp" if f.endswith("webp") else "application/json"); print("put", f)
