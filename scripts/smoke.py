"""Smoke test: python scripts/smoke.py MODEL [HOUR]. Loads one hour, reports what loaded, renders sample maps into site/data/models."""
import datetime as dt, os, sys, pathlib
os.environ.setdefault("CWX_PICTURES", "1")                        # finished pictures, to look at (the site has had none since Jan 1, 2027)
if len(sys.argv) > 1 and not sys.argv[1].startswith("hafs"): os.environ.setdefault("MODEL_REGIONS", "conus,na,neast")     # (the hurricane model has only its own storm views)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import models
ROOT = pathlib.Path(__file__).resolve().parent.parent
mid = sys.argv[1]; f = int(sys.argv[2]) if len(sys.argv) > 2 else 24
S = models.SOURCES[mid]
now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
run = dt.datetime.fromisoformat(os.environ["SMOKE_RUN"]) if os.environ.get("SMOKE_RUN") else S.latest_run(now); print("run", run, flush=True)   # SMOKE_RUN: test an older run
models.use_run(S, run)
ps = models.model_params(S)
need = sorted({k for p in ps for k in p["need"]})
models.build_regions(); models.extra_regions(S, run)
F = S.load(run, f, need)
print("loaded:", {k: ({r: tuple(x.shape) for r, x in v.items()} if isinstance(v, models.ByRegion) else (tuple(v.shape), round(float(np.nanmean(v.values)), 3)) if hasattr(v, "shape") else type(v).__name__) for k, v in (F or {}).items()}, flush=True)
print("missing:", [k for k in need if not F or k not in F], flush=True)
if F and "t2m" in F:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    (ROOT / "site" / "data" / "models" / mid / "raw").mkdir(parents=True, exist_ok=True)
    plt.figure(figsize=(12, 6)); plt.imshow(F["t2m"].values, origin="lower", cmap="turbo"); plt.colorbar()
    plt.savefig(ROOT / "site" / "data" / "models" / mid / "raw" / "t2m.png", dpi=70)
    v = F["t2m"].values; print("t2m stats", float(np.nanmin(v)), float(np.nanmax(v)), "rowdiff", float(np.nanmean(np.abs(np.diff(v, axis=0)))), "coldiff", float(np.nanmean(np.abs(np.diff(v, axis=1)))), flush=True)
notes = models.render_hours(mid, ROOT / "site" / "data" / "models", run, [f], ROOT / "mcache", procs=2)
print("notes:", notes, flush=True)
# A contact sheet of the drawn maps printed into the log as text (SMOKE_SHEET = which maps, e.g. "conus/t2m,neast/ptype"),
# for checking a new model's maps from a place that can read the build log but not the storage.
if os.environ.get("SMOKE_SHEET"):
    import base64, io
    from PIL import Image
    root = ROOT / "site" / "data" / "models" / mid; want = [x for x in os.environ["SMOKE_SHEET"].split(",") if x]
    files = [p for w in want for p in sorted(root.glob(f"{w}/{f:03d}.webp"))][:9]
    if files:
        ims = [Image.open(p).convert("RGB") for p in files]; w = 620; ims = [i.resize((w, int(i.height * w / i.width))) for i in ims]
        cols = min(3, len(ims)); rows = -(-len(ims) // cols); h = max(i.height for i in ims); sheet = Image.new("RGB", (w * cols, h * rows), "white")
        for k, i in enumerate(ims): sheet.paste(i, ((k % cols) * w, (k // cols) * h))
        b = io.BytesIO(); sheet.save(b, "JPEG", quality=50); s = base64.b64encode(b.getvalue()).decode()
        print("-----SHEET-BEGIN", [str(p.relative_to(root)) for p in files]); [print(s[i:i + 200]) for i in range(0, len(s), 200)]; print("-----SHEET-END", flush=True)
