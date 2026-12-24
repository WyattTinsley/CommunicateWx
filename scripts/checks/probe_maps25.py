"""Which files NOAA's observed snowfall analysis offers, and a real ICON run through the new totals (total precipitation and snowfall)."""
import datetime as dt, os, re, sys, requests, numpy as np
sys.path.insert(0, "scripts"); os.environ["CWX_PREFIX"] = "wtest/"          # records go to a test folder, removed at the end
now = dt.datetime.utcnow(); os.makedirs("probe-out", exist_ok=True)
for ym in {f"{now:%Y%m}"}:
    try:
        r = requests.get(f"https://www.nohrsc.noaa.gov/snowfall/data/{ym}/", timeout=40); names = sorted(set(re.findall(r'href="(sfav2_CONUS_[^"]+)"', r.text)))
        print(r.status_code, len(names), names[-24:], flush=True)
        for n in names[-400:]:
            if re.search(r"24h_\d+\.(nc|tif|grb2|png)$", n) and n in [x for x in names if "24h" in x][-5:]:
                b = requests.get(f"https://www.nohrsc.noaa.gov/snowfall/data/{ym}/{n}", timeout=60); print(n, b.status_code, len(b.content)); open("probe-out/" + n, "wb").write(b.content)
    except Exception as e: print("nohrsc", type(e).__name__, e)
import models, accum
S = models.SOURCES["icon"]; run = S.latest_run(now - dt.timedelta(hours=2)); H = [h for h in S.hours if h <= 48]
print("icon", run, "products", [p["id"] for p in models.model_params(S) if p["id"] in accum.KEYS], flush=True)
print("records", accum.ensure("icon", run, H, procs=2), flush=True)
tot, la, lo = accum.totals("icon", run, S.hours, 48)
raw = S.grid(run, S.get(run, 48, "TOT_PREC")); sn = S.grid(run, S.get(run, 48, "SNOW_GSP") + S.get(run, 48, "SNOW_CON")); c = lambda d: accum._crop(d).values
print("total precip: ours vs DWD's running total, biggest difference (mm):", float(np.nanmax(np.abs(tot["qpf_tot"] - c(raw)))), "max", float(tot["qpf_tot"].max()))
print("total snow water: ours vs DWD, biggest difference (mm):", float(np.nanmax(np.abs(tot["snow_tot"] - c(sn)))), "max", float(tot["snow_tot"].max()))
os.environ["CWX_ACC_DIR"] = os.environ.get("CWX_ACC_DIR", "/tmp/cwx-acc")
print(models.render_hours("icon", "probe-out/icon", run, [48], "/tmp/pc", only=["qpf_tot", "snow_tot", "snow24", "pwat"], procs=2))
os.environ["LANE_PREFIX"] = "wtest/"
import lane; L = lane.Store(); gone = L.ls("acc/icon/"); L.rm(gone); print("removed", len(gone), "test files")
