"""Smoke test: python scripts/smoke.py MODEL [HOUR]. Loads one hour, reports what loaded, renders sample maps into site/data/models."""
import datetime as dt, os, sys, pathlib
os.environ.setdefault("MODEL_REGIONS", "conus,na,s_va")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import models
ROOT = pathlib.Path(__file__).resolve().parent.parent
mid = sys.argv[1]; f = int(sys.argv[2]) if len(sys.argv) > 2 else 24
S = models.SOURCES[mid]
now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
run = S.latest_run(now); print("run", run, flush=True)
ps = models.model_params(S)
need = sorted({k for p in ps for k in p["need"]})
F = S.load(run, f, need)
print("loaded:", {k: (tuple(v.shape), round(float(v.mean()), 2)) for k, v in (F or {}).items()}, flush=True)
print("missing:", [k for k in need if not F or k not in F], flush=True)
notes = models.render_hours(mid, ROOT / "site" / "data" / "models", run, [f], ROOT / "mcache", procs=2)
print("notes:", notes, flush=True)
