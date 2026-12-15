"""Render one shard of forecast hours: python scripts/shard.py MODEL INDEX COUNT  (RUN env var = ISO run time)."""
import datetime as dt, os, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import models
ROOT = pathlib.Path(__file__).resolve().parent.parent
mid, i, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
run = dt.datetime.fromisoformat(os.environ["RUN"])
S = models.SOURCES[mid]
mine = [f for k, f in enumerate(S.hours) if k % n == i]
notes = models.render_hours(mid, ROOT / "site" / "data" / "models", run, mine, ROOT / "mcache")
print(f"shard {mid} {i}/{n}: {len(mine)} hours, {len(notes)} notes")
for x in notes[:20]: print(" -", x)
