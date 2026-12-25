"""Numbers for the Interactive map, model by model: draws one forecast hour (CONUS only) of each model's newest run and lists
which sets of numbers came out, their size and the time they took. GRID_MODELS="gfs icon" checks only those."""
import os, sys, time, json, shutil, pathlib, subprocess, datetime as dt
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent))
os.environ["MODEL_REGIONS"] = "conus"

def one(m, f):
    import models, grids, pack
    S = models.SOURCES[m]
    for a in ("meteo", "ensmeteo", "hourly_points"):
        if hasattr(S, a): setattr(S, a, False)
    run = S.latest_run(dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)); models.use_run(S, run)
    W = pathlib.Path("probe-work") / m; shutil.rmtree(W, ignore_errors=True); W.mkdir(parents=True); mk = grids.make
    def timed(*a, **k):
        t = time.time(); b = mk(*a, **k)
        with open(W / "t.txt", "a") as fh: fh.write(f"{time.time() - t}\n")
        return b
    grids.make = timed; t0 = time.time()
    notes = models.render_hours(m, W / "frames", run, [f], W, procs=1); el = time.time() - t0
    entry, n2 = models.assemble(m, W / "site", run, W, [f]); ix, _, _ = pack.build_hour_packs(entry, W / "frames", W / "packs", f"{run:%Y%m%d%H}", None)
    got = {k.split("/")[1]: n for k, n in zip(ix["keys"], (ix["h"].get(str(f)) or [0, []])[1]) if k.startswith("grid/")}
    want = grids.ids(models.model_params(S), getattr(S, "GRID", (1,) * 5)[4] < .06); have = {k.split("@")[0] for k in got}
    spent = sum(map(float, (W / "t.txt").read_text().split())) if (W / "t.txt").exists() else 0
    print(f"RESULT {m} {run:%Y-%m-%d %HZ} f{f:03d}: {len(got)} sets, {sum(got.values()) / 1e6:.2f} MB, {spent:.1f} s of {el:.0f} s, {len(entry['params'])} maps, missing {[g for g in want if g not in have]}, notes {[str(x)[:120] for x in notes + n2][:4]}", flush=True)
    shutil.rmtree(W, ignore_errors=True)

if __name__ == "__main__":
    if len(sys.argv) > 1: one(sys.argv[1], int(sys.argv[2]))
    else:
        import models
        for m in (os.environ.get("GRID_MODELS") or " ".join(models.SOURCES)).split():
            hrs = list(models.SOURCES[m].hours); f = 24 if 24 in hrs else 12 if 12 in hrs else hrs[min(4, len(hrs) - 1)]
            try: r = subprocess.run([sys.executable, __file__, m, str(f)], timeout=600, capture_output=True, text=True); out = r.stdout + r.stderr
            except subprocess.TimeoutExpired: out = f"RESULT {m}: took over 10 minutes"
            print("\n".join([l for l in out.splitlines() if "RESULT" in l or "numbers" in l] or [f"RESULT {m} failed: " + out[-600:]]), flush=True)
