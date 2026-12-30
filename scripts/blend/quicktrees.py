"""The short-range model's trees as machine code: the same answers (to 14 digits) six times as fast.
Translating takes about 25 s a set, so the results are kept between runs, one file for each kind of processor.
Anything that goes wrong here only means LightGBM answers itself, as before."""
import gzip, hashlib, os
from multiprocessing import get_context
KEEP = os.environ.get("TREES_DIR") or os.path.expanduser("~/.cache/cwx-trees")

def cpu():
    """What this processor can do: machine code made for another kind could crash."""
    try: return "".join(sorted({l for l in open("/proc/cpuinfo") if l.startswith(("flags", "model name"))}))
    except OSError: return ""
def place(f): return f"{KEEP}/{hashlib.sha1(open(f, 'rb').read() + cpu().encode()).hexdigest()[:20]}"
class Trees:
    def __init__(s, f):
        """f: LightGBM's text, zipped. Needs its translation from translate()."""
        import lleaves
        p = place(f); s.names = s.many = None
        with open(p + ".txt") as t:
            for l in t:
                if l.startswith("feature_names="): s.names = l[14:].split()
                if l.startswith("num_tree_per_iteration="): s.many = int(l[23:])
                if l.startswith("Tree=0"): break
        if not s.names or not s.many or not os.path.exists(p + ".o"): raise FileNotFoundError(p)
        s.m = lleaves.Model(model_file=p + ".txt"); s.m.compile(cache=p + ".o")
    def feature_name(s): return s.names
    def num_model_per_iteration(s): return s.many
    def predict(s, X, num_threads=1): return s.m.predict(X, n_jobs=num_threads)
def one(f):
    try:
        import lleaves
        p = place(f)
        if os.path.exists(p + ".o"): return 0
        s = gzip.open(f, "rt").read()
        if "\nobjective=" not in s: s = s.replace("\nfeature_names=", "\nobjective=regression\nfeature_names=", 1)      # snowfall has its own goal, which LightGBM's text leaves out: the trees' plain sum, like this one
        with open(p + ".txt", "w") as t: t.write(s)
        lleaves.Model(model_file=p + ".txt").compile(cache=p + ".t.o"); os.replace(p + ".t.o", p + ".o"); return 1
    except Exception as e: print("not translated:", os.path.basename(f), type(e).__name__, str(e)[:120], flush=True); return 0
def translate(files, n=4):
    """Translates what isn't there yet."""
    os.makedirs(KEEP, exist_ok=True)
    with get_context("fork").Pool(n) as P: new = sum(P.map(one, sorted(files, key=os.path.getsize, reverse=True), chunksize=1))
    if new and os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"trees={new}\n")      # the workflow then keeps them
    return new
