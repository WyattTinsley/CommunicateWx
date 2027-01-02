"""Makes one hour of the world numbers (scripts/areas.py, area "wd") of each global model on this machine, nothing is uploaded: what is in it, how big, how long."""
import datetime as dt, json, os, pathlib, subprocess, sys, time
S = pathlib.Path(__file__).resolve().parents[1]; now = dt.datetime.utcnow()
env = {k: v for k, v in os.environ.items() if not k.startswith(("AWS_", "R2_E"))}; env.update(CWX_AREA="wd", CWX_NUMBERS="1", LANE_PREFIX="wd/", CWX_PREFIX="wd/", LANE_SHARE="1", LANE_KEEP="1", LANE_MINUTES="7", PYTHONPATH=str(S))
only = os.environ.get("ONLY", "gdps eps geps aigefs aifsens gefsx cfs icon ukmo").split()
for m in only:
    code = f"import models, datetime as d\nS = models.SOURCES['{m}']; r = d.datetime.fromisoformat('{now - dt.timedelta(hours=14 if m != 'gefsx' else 40):%Y-%m-%dT%H:%M}'); st = 24 if '{m}' in ('gefsx', 'cfs') else 12; r = r.replace(hour=r.hour // st * st, minute=0); models.use_run(S, r); print(r.isoformat(), [h for h in S.hours if h][1])"
    try: run, h = subprocess.check_output([sys.executable, "-c", code], env=env, text=True).split()[-2:]
    except Exception as e: print(m, "no run", e); continue
    t = time.time(); d = pathlib.Path("/tmp/wd"); d.mkdir(exist_ok=True)
    q = subprocess.run([sys.executable, "-u", str(S / "lane.py"), m, "0", "1"], env=dict(env, RUN=run, LANE_HOURS=h, LANE_DIR=str(d), LANE_WORK="/tmp/wdw/" + m), capture_output=True, text=True, timeout=600)
    try:
        p = json.loads(next((d / "wd/lane/part" / m).rglob("*.json")).read_text()); print(f"{m} {run} F{h}: {time.time() - t:.0f} s, {sum(p['lens']) / 1e6:.1f} MB, {len(p['keys'])} sets: {' '.join(k[5:] for k in p['keys'])}", flush=True)
    except StopIteration: print(m, run, h, "NOT MADE\n", (q.stdout + q.stderr)[-1500:], flush=True)
