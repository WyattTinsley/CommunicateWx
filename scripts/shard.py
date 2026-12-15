"""Render one shard of forecast hours: python scripts/shard.py INDEX COUNT  (RUN env var = ISO run time)."""
import datetime as dt, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import models
ROOT = pathlib.Path(__file__).resolve().parent.parent
i, n = int(sys.argv[1]), int(sys.argv[2])
run = dt.datetime.fromisoformat(os.environ["RUN"])
S = models.SOURCES["gfs"]
hrs, kw = S.hours, {}
if (ROOT / "scripts" / "model_test").exists():
    hrs, kw = [0, 24, 48], dict(only={"t2m", "t2m_anom", "mslp", "z500_anom", "precip6", "wind10"})
mine = [f for k, f in enumerate(hrs) if k % n == i]
notes = models.render_hours("gfs", ROOT / "site" / "data" / "models", run, mine, ROOT / "mcache", **kw)
print(f"shard {i}/{n}: {len(mine)} hours, {len(notes)} notes")
for x in notes[:20]: print(" -", x)
