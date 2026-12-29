"""WeatherNext 3: when did the last runs arrive, and does scripts/blend/wnext.py read them? Never prints the key."""
import json, os, sys, numpy as np, gcsfs
from datetime import datetime, timedelta
sys.path.insert(0, "scripts/blend"); import wnext
fs = gcsfs.GCSFileSystem(token=json.loads(os.environ["WEATHERNEXT_KEY"]), access="read_only"); S = "weathernext3_statistics_spatial/weathernext_3_0_0_statistics/zarr/2026_to_present"
D = sorted(fs.ls(S)); print(len(D), [d.split("/")[-1] for d in D[-6:]], flush=True)
for d in D[-6:]:
    F = fs.find(d, detail=True); T = sorted(f["updated"][:19] for f in F.values()) if F else ["none"]; print(d.split("/")[-1], len(F), T[0], T[-1], flush=True)
now = datetime.utcnow(); r = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=now.hour % 6)
for k in range(5): d = r - timedelta(hours=6 * k); print(d, "in the big file:", wnext.out(d), flush=True)
os.makedirs("probe-out", exist_ok=True)
d = next(r - timedelta(hours=6 * k) for k in range(8) if wnext.out(r - timedelta(hours=6 * k))); print(d, wnext.read(d, "probe-out", list(range(6, 385, 6))), flush=True)
z = np.load("probe-out/x-wn-24.npz"); print({k: (z[k].shape, float(z[k].mean()), float(z[k].max())) for k in z.files}, len(os.listdir("probe-out")))
