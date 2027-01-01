"""Two more machines help draw a first or full version, because every region and state for 64 hours is about an hour's work for one.

The machine that made the forecast puts it in R2 (aimodel/team/), asks GitHub for the helpers, and draws its own third. Each helper
draws its hours and leaves the pictures there. Only when GitHub's machines have room: the US maps come first. Hours a helper
doesn't deliver are drawn by the first machine, so nothing depends on them."""
import io, json, os, pickle, tarfile, time, requests
from datetime import timedelta
from pathlib import Path
import maps, solo
N = 3
def api(path, **body):
    h = {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json"}; u = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}"
    r = requests.post(u, json=body, headers=h, timeout=30) if body else requests.get(u, headers=h, timeout=30); r.raise_for_status(); return r.json() if r.content else None
def key(J, part): return f"team/{J.run:%Y%m%d%H}-{J.stage}/{part}.tar"
def share(J, part): return J.hours[part::N]
def pack(files, root):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t:
        for f in files: t.add(f, os.path.relpath(f, root))
    return b.getvalue()
def unpack(b, root):
    with tarfile.open(fileobj=io.BytesIO(b)) as t: t.extractall(root, filter="data")

def ask(st, J, R, prefix):
    """Returns the parts that helpers will draw (none if GitHub is busy)."""
    try:
        if "GH_TOKEN" not in os.environ: return []
        busy = sum(api(f"actions/runs?status={s}&per_page=1")["total_count"] for s in ("queued", "requested")); print("runs waiting for a machine:", busy, flush=True)
        if busy: return []
        st.drop([k for k in st.keys("team/") if k.split("/")[1][:10] < f"{J.run - timedelta(days=1):%Y%m%d%H}"] + st.keys(key(J, 0)[:-5])); d = Path(J.dir) / "d"; pickle.dump(R, open(d / "R.pkl", "wb"))
        st.put(key(J, 0), pack([d / "R.pkl"] + [f for h in J.hours for f in (d / f"more{h}.npz", d / f"show{h}.npz", d / f"type{h}.npz", d / f"net{h}.npz") if f.exists()], d), "application/x-tar")
        for p in range(1, N): api("actions/workflows/aimodel.yml/dispatches", ref=os.environ.get("GITHUB_REF_NAME", "main"), inputs=dict(stage=J.stage, run=f"{J.run:%Y%m%d%H}", prefix=prefix, part=str(p)))
        return list(range(1, N))
    except Exception as e: print("drawing alone:", type(e).__name__, str(e)[:150], flush=True); return []
def help_out(st, J, part):
    """What a helper does."""
    d = Path(J.dir) / "d"; unpack(st.get(key(J, 0)), d); R = pickle.load(open(d / "R.pkl", "rb")); one = any(d.glob("show*.npz")); solo.show(maps, R if one else None, R); maps.Run.hours = J.hours; H = share(J, part); maps.draw(maps.Run, H)
    w = Path(J.dir) / "maps"; F = [f for f in w.rglob("*") if f.is_file() and f.name != "run.txt"]; st.put(key(J, part), pack(F, w), "application/x-tar"); print("delivered", len(H), "hours,", len(F), "files", flush=True)
def collect(st, J, parts, minutes=12):
    """Wait a little for the helpers' pictures. What doesn't come is drawn here afterwards."""
    end = time.time() + minutes * 60; left = list(parts)
    while left and time.time() < end:
        for p in list(left):
            if key(J, p) in st.keys(key(J, p)): unpack(st.get(key(J, p)), Path(J.dir) / "maps"); left.remove(p); print("got part", p, flush=True)
        if left: time.sleep(15)
    st.drop(st.keys(key(J, 0)[:-5])); return left
