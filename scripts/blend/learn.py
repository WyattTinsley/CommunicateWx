"""Once a month our AI learns from its own newest month (.github/workflows/aimodel-learn.yml): python learn.py [test/ folder prefix]

score.py keeps what every model said for 35 days after a run is fully graded. Here the trained temperature and precipitation
models get some extra trees fitted to what they still got wrong in those runs. The newest week is kept out of the training and
used as the exam: a model only goes live (R2 aimodel/learned/, read by run.py) if it did better there than the one in use now.
data/ in the repo stays the starting point; deleting aimodel/learned/ goes back to it."""
import gzip, io, json, os, sys, tempfile, time, numpy as np, lightgbm as lgb
from datetime import datetime, timedelta
from functools import lru_cache
from multiprocessing import Pool
os.environ.setdefault("OMP_NUM_THREADS", "1")
import model, score
from feeds import IN, LAT
SETS = ("gfs-aifs", "gfs-ifs-aifs", "gfs", "gfs-hrrr", "gfs-aifs-hrrr", "gfs-ifs-aifs-hrrr"); KEEP = .04; EXAM = 7; MAX = 12       # MAX: months of extra trees before it starts over from the repo's
WT = np.cos(np.deg2rad(LAT[IN[0]]))[:, None]
OBJ = {"t2": dict(objective="l2", num_leaves=31), "pr": dict(objective="tweedie", num_leaves=15)}; TREES = 40

def cases(z, h, k, T):
    """Every set of models this run has at this hour: features, starting value, single forecasts, where all of it is there."""
    v = T["v"]; ens = {m: z[f"{m}_{h}_{k}"][IN] / 50 + (273.15 if k == "t2" else 0) for m in ("gfs", "ifs", "aifs", "hrrr") if f"{m}_{h}_{k}" in z}
    t = T[k][IN] + (273.15 if k == "t2" else 0)
    for n in SETS:
        M = n.split("-")
        if any(m not in ens for m in M) or (n == "gfs" and k == "pr"): continue
        F = [ens[m].astype("f4") for m in M]; ok = np.isfinite(t) & (F[-1] > -1 if k == "pr" else F[-1] > 100); F = [np.where(ok, f, F[0]) for f in F]; X, b = model.feats(k, F, h, v, model.learned(n)[1]); yield n, X, b, F, ok, t
@lru_cache(None)
def loaded(f): return lgb.Booster(model_file=f)
def one(a):
    """Training rows of one run, or its exam marks when the new trees are given."""
    f, truths, new = a; tag = datetime.strptime(os.path.basename(f)[:10], "%Y%m%d%H"); z = dict(np.load(f)); R = []
    for h in score.HOURS:
        T = truths.get(tag + timedelta(hours=h))
        if T is None or h > 360: continue
        for k in ("t2", "pr"):
            for n, X, b, F, ok, t in cases(z, h, k, T):
                if new is None:
                    i = np.flatnonzero(ok.ravel() & (np.random.default_rng(int(tag.timestamp()) + h).random(ok.size) < KEEP)); R.append((n, k, np.c_[X[i], (t - b).ravel()[i] if k == "t2" else t.ravel()[i]].astype("f4"))); continue
                if not os.path.exists(g := f"{new}/{k}-{n}.txt"): continue
                w = (WT * ok); t = np.where(ok, t, 0)
                for who, g in (("old", model.learned(n)[0][k]), ("new", loaded(g))):
                    p = model.guess(g, X).reshape(b.shape); p = b + p if k == "t2" else model.sm(model.pmm(model.sm(np.maximum(p, 0), 3), F), 3); A, B = (p >= 1.27) & ok, (t >= 1.27) & ok
                    R.append((n, k, who, float((w * abs(p - t)).sum()), float(w.sum()), int((A & B).sum()), int((A | B).sum())))
    return R
def grow(old, k, D):
    """The model in use plus TREES more, fitted to what it still misses."""
    X, y = D[:, :old.num_feature()], D[:, -1]; p = dict(OBJ[k], learning_rate=.03, min_child_samples=2000, subsample=.6, subsample_freq=1, colsample_bytree=.5, reg_lambda=50, verbose=-1, num_threads=4, max_bin=127)
    return lgb.train(p, lgb.Dataset(X, y, free_raw_data=False), TREES, init_model=old)
def fresh(st, folder):
    """Fetch the models learned since (run.py calls this too). Without them the repo's own are used."""
    os.makedirs(folder, exist_ok=True)
    for k in st.keys("learned/"):
        if k.endswith(".txt.gz"): open(f"{folder}/{os.path.basename(k)}", "wb").write(st.get(k))
    model.NEW = folder + "/"; model.learned.cache_clear()

def study(files, truths):
    """files: packed runs. Returns {(set, field): (new model, marks)}, marks = miss and overlap, old then new."""
    days = sorted({os.path.basename(f)[:10] for f in files}); cut = datetime.strptime(days[-1], "%Y%m%d%H") - timedelta(days=EXAM); at = lambda f: datetime.strptime(os.path.basename(f)[:10], "%Y%m%d%H")
    gap = timedelta(days=2); early = [f for f in files if at(f) < cut - gap]; late = [f for f in files if at(f) >= cut]; print(len(early), "runs to learn from,", len(late), "for the exam", flush=True)
    before = {v: T for v, T in truths.items() if v < cut}      # nothing measured during the exam week may be learned from
    D = {}; S = {}; tmp = tempfile.mkdtemp()
    with Pool(4) as P:                                         # one pool for both halves: LightGBM hangs in processes started after it has trained
        for R in P.imap_unordered(one, [(f, {v: T for v, T in before.items() if timedelta(0) < v - at(f) <= timedelta(days=15)}, None) for f in early]):
            for n, k, d in R: D.setdefault((n, k), []).append(d)
        new = {q: grow(model.learned(q[0])[0][q[1]], q[1], np.concatenate(d)) for q, d in D.items() if sum(map(len, d)) > 60000 and q[1] in model.learned(q[0])[0]}
        for (n, k), g in new.items(): g.save_model(f"{tmp}/{k}-{n}.txt")
        for R in P.imap_unordered(one, [(f, {v: T for v, T in truths.items() if timedelta(0) < v - at(f) <= timedelta(days=15)}, tmp) for f in late]):
            for n, k, who, *x in R: S[n, k, who] = S.get((n, k, who), 0) + np.array(x)
    out = {}
    for q, g in new.items():
        if (*q, "new") not in S: continue
        o, w = S[(*q, "old")], S[(*q, "new")]; out[q] = g, [round(float(x), 4) for x in (o[0] / o[1], w[0] / w[1], o[2] / max(o[3], 1), w[2] / max(w[3], 1))]
    return out
def better(k, m): return m[1] < .997 * m[0] if k == "t2" else m[3] > m[2] + .001 and m[1] <= m[0] * 1.01

def main():
    import run
    st = run.Store(sys.argv[1] if len(sys.argv) > 1 else ""); t = time.time(); tmp = tempfile.mkdtemp(); fresh(st, tmp + "/now"); log = json.loads(st.get("learned/log.json") or b"[]"); K = {}
    if sum(1 for x in log if x.get("live")) >= MAX: print("a year of extra trees: starting over from the repo's models", flush=True); st.drop([k for k in st.keys("learned/") if k.endswith(".txt.gz")]); model.NEW = None; model.learned.cache_clear(); log = [dict(x, live=[]) for x in log]
    for k in st.keys("score/"):
        tag, stage = k[6:].split(".")[0].split("-")
        if stage not in ("early", "live", "trial"): K[tag] = k if tag not in K or stage == "full" else K[tag]
    if len(K) < 60: print("only", len(K), "runs kept so far, it takes 60 (two weeks)"); return
    F = []
    for tag, k in sorted(K.items()): f = f"{tmp}/{tag}.npz"; open(f, "wb").write(st.get(k)); F.append(f)
    V = sorted({datetime.strptime(tag, "%Y%m%d%H") + timedelta(hours=h) for tag in K for h in score.HOURS if h <= 360}); V = [v for v in V if v < datetime.utcnow() - timedelta(hours=9)]
    with Pool(8) as P: truths = {v: dict(T, v=v) for v, T in zip(V, P.map(quiet, V, chunksize=1)) if T}
    print(len(F), "runs,", len(truths), "of", len(V), "measured maps", round(time.time() - t), "s", flush=True); live = []
    marks = {}
    for (n, k), (g, m) in study(F, truths).items():
        ok = better(k, m); marks[f"{k}-{n}"] = m; print(f"{k}-{n}", "miss %.3f to %.3f, overlap %.3f to %.3f" % tuple(m), "-> goes live" if ok else "-> not better, left as it is", flush=True)
        if ok: st.put(f"learned/{k}-{n}.txt.gz", gzip.compress(g.model_to_string().encode(), 9), "application/gzip"); live.append(f"{k}-{n}")
    st.put("learned/log.json", json.dumps(log + [dict(when=f"{datetime.utcnow():%Y-%m-%d}", runs=len(F), live=live, marks=marks)])); print("done", round(time.time() - t), "s", flush=True)
def quiet(v):
    try: return score.truth(v)
    except Exception as e: print("no measured map", v, type(e).__name__, flush=True)
if __name__ == "__main__": main()
