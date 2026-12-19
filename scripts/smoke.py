"""Smoke test: python scripts/smoke.py MODEL [HOUR]. Loads one hour, reports what loaded, renders sample maps into site/data/models."""
import datetime as dt, os, sys, pathlib
os.environ.setdefault("MODEL_REGIONS", "conus,na,midatl")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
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
if F and "t2m" in F:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    (ROOT / "site" / "data" / "models" / mid / "raw").mkdir(parents=True, exist_ok=True)
    plt.figure(figsize=(12, 6)); plt.imshow(F["t2m"].values, origin="lower", cmap="turbo"); plt.colorbar()
    plt.savefig(ROOT / "site" / "data" / "models" / mid / "raw" / "t2m.png", dpi=70)
    v = F["t2m"].values; print("t2m stats", float(np.nanmin(v)), float(np.nanmax(v)), "rowdiff", float(np.nanmean(np.abs(np.diff(v, axis=0)))), "coldiff", float(np.nanmean(np.abs(np.diff(v, axis=1)))), flush=True)
if os.environ.get("PROFILE"):
    import cProfile, time as _t
    _orig = models.draw_map; _P = cProfile.Profile(); _T = {"n": 0, "s": 0.0}
    def _wrapped(*a, **k):
        t0 = _t.time(); _P.enable()
        try: return _orig(*a, **k)
        finally:
            _P.disable(); _T["n"] += 1; _T["s"] += _t.time() - t0
            _P.dump_stats(f"/tmp/prof_{os.getpid()}.out"); open(f"/tmp/prof_{os.getpid()}.txt", "w").write(f"{_T['n']} maps {_T['s']:.1f}s")
    models.draw_map = _wrapped
notes = models.render_hours(mid, ROOT / "site" / "data" / "models", run, [f], ROOT / "mcache", procs=int(os.environ.get("SMOKE_PROCS", "2")))
print("notes:", notes, flush=True)
