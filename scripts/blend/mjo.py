"""Our own MJO forecast, once a day: the GEFS average's tropical clouds and winds turned into the usual two-number MJO index
(Wheeler and Hendon's recipe), then corrected for the habits the GEFS showed in its 2020 to 2026 forecasts (its usual error at each day and longitude, then learned weights). Writes aimodel/mjo/live.json for mjo.html.
Days 1 to 16 come from today's 00Z GEFS; the days after that finish a day later at NOAA, so they come from yesterday's 00Z run."""
import io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import numpy as np, requests, eccodes as ec
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mjo.npz"); GEFS = "https://noaa-gefs-pds.s3.amazonaws.com"; CDR = "https://noaa-cdr-outgoing-longwave-radiation-daily-pds.s3.amazonaws.com"
CLOUD = [("ULWRF", "top of atmosphere")]; WIND = [("UGRD", "850 mb"), ("UGRD", "200 mb")]; NEED = 120; S = requests.Session(); S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=24))
def get(u, r=None):
    for k in range(5):
        try:
            x = S.get(u, headers={"Range": f"bytes={r}"} if r else {}, timeout=60)
            if x.status_code == 404: raise FileNotFoundError(u)
            x.raise_for_status(); return x.content
        except FileNotFoundError: raise
        except Exception: time.sleep(2 * k + 1)
    raise IOError(u)
def tropics(b):
    """One field averaged from 15S to 15N, in 144 steps of longitude."""
    h = ec.codes_new_from_message(b); n, m = ec.codes_get(h, "Nj"), ec.codes_get(h, "Ni"); v = ec.codes_get_values(h).reshape(n, m); la0 = ec.codes_get(h, "latitudeOfFirstGridPointInDegrees"); d = 180 / (n - 1); ec.codes_release(h)
    la = la0 - np.arange(n) * d if la0 > 0 else la0 + np.arange(n) * d; q = abs(la) <= 15; w = np.cos(np.deg2rad(la[q])); x = (v[q] * w[:, None]).sum(0) / w.sum(); k = m // 144; return np.roll(x, k // 2).reshape(144, k).mean(1)
def pick(d, hh, mem, f, want):
    u = f"{GEFS}/gefs.{d:%Y%m%d}/{hh}/atmos/pgrb2ap5/{mem}.t{hh}z.pgrb2a.0p50.f{f:03d}"; L = [x.split(":") for x in get(u + ".idx").decode().split("\n") if x]; off = [int(x[1]) for x in L] + [""]; o = []
    for v, l in want: j = next(i for i, x in enumerate(L) if x[3] == v and x[4] == l); o.append(tropics(get(u, f"{off[j]}-{off[j + 1] and off[j + 1] - 1}")))
    return o
def ahead(d, q):
    """Day q (0 = the first 24 hours) of the 00Z GEFS average of one date."""
    a, b, w = pick(d, "00", "geavg", 24 * q + 6, CLOUD), pick(d, "00", "geavg", 24 * q + 18, CLOUD), pick(d, "00", "geavg", 24 * q + 12, WIND); return np.stack([(a[0] + b[0]) / 2, *w])
def wind(d): return np.mean([pick(d, h, "gec00", 0, WIND) for h in ("00", "12")], 0)
def clouds(y):
    """Measured outgoing longwave radiation so far this year (NOAA's daily record, about 9 days behind), {date: 144 values}."""
    import re, netCDF4
    k = sorted(re.findall(rf"<Key>([^<]*v02r00(?:-preliminary)?_s{y}0101_e{y}\d{{4}}\.nc)</Key>", get(f"{CDR}/?list-type=2&prefix=data/v02r00/&max-keys=1000").decode()), key=lambda s: s[-11:])[-1]
    d = netCDF4.Dataset("m", memory=get(f"{CDR}/{k}")); la, lo = np.asarray(d["lat"][:]), np.asarray(d["lon"][:]); q = np.flatnonzero(abs(la) <= 15); w = np.cos(np.deg2rad(la[q]))[None, :, None]; x = np.ma.filled(d["olr"][:, q[0]:q[-1] + 1].astype("f4"), np.nan)
    x = np.nansum(x * w, 1) / (w * ~np.isnan(x)).sum(1); return {date(y, 1, 1) + timedelta(days=i): np.array([r[abs((lo - c * 2.5 + 180) % 360 - 180) <= 1.25].mean() for c in range(144)]) for i, r in enumerate(x) if np.isfinite(r).any()}
def season(d): t = 2 * np.pi * (d - date(d.year, 1, 1)).days / 365.25; return np.array([1] + [g(k * t) for k in (1, 2, 3) for g in (np.cos, np.sin)])
def make(today, keep):
    """keep: {date: {"w": wind, "g": the GEFS's own first-day clouds}} saved by earlier runs, so only new days are fetched."""
    Z = np.load(DATA); normal = lambda d: (season(d) @ Z["C"]).reshape(3, 144); D = [today - timedelta(days=i) for i in range(NEED + 45, 0, -1)]
    with ThreadPoolExecutor(12) as X:
        def fill(d):
            try: return d, {"w": wind(d), "g": ahead(d, 0)[0]}
            except (FileNotFoundError, StopIteration): return d, None
        for d, v in X.map(fill, [d for d in D if d not in keep]):
            if v: keep[d] = v
        F = np.stack(list(X.map(lambda q: ahead(today, q) if q < 16 else ahead(today - timedelta(days=1), min(q + 1, 34)), range(34))))
    C = clouds(today.year)
    if min(D) < date(today.year, 1, 1): C.update(clouds(today.year - 1))
    both = [d for d in D if d in keep and d in C]; gap = np.mean([C[d] - keep[d]["g"] for d in both], 0); real = []
    for d in D:
        v = keep.get(d); real.append(np.vstack([(C[d] if d in C else v["g"] + gap)[None], v["w"]]) - normal(d) if v else np.full((3, 144), np.nan))
    real = np.stack(real); bad = np.isnan(real[:, 0, 0])
    if bad.sum() > 8 or bad[-1]: raise SystemExit(f"{bad.sum()} days missing")
    for i in np.flatnonzero(bad): real[i] = real[i - 1]
    n = len(real); raw = np.stack([F[q] - normal(today + timedelta(days=q)) for q in range(34)])
    def index(f):
        line = np.concatenate([real, f]); return np.stack([((line[i] - line[i - NEED:i].mean(0)) / Z["s"][:, None]).ravel() @ Z["E"].T / Z["sd"] for i in range(n - 40, len(line))])
    a, b = index(raw), index(raw - Z["drift"][[q if q < 16 else min(q + 1, 34) for q in range(34)]])
    c = b[:, 0] + 1j * b[:, 1]; ours = []; past = a[:40, 0] + 1j * a[:40, 1]
    for q in range(30):                                         # then small learned weights on nearby days and the last 10 days
        w = sorted({max(q - 3, 0), q, min(q + 3, 34)}); ours.append((np.concatenate([c[40 + np.array(w)], past[-np.array([1, 3, 6, 10])]]) * Z[f"k{q}"]).sum())
    ours = np.array([[v.real, v.imag] for v in ours])
    r = lambda z: np.round(z.astype(float), 2).tolist()
    return dict(run=f"{today}", made=f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}", past=r(a[:40]), gefs=r(a[40:70]), ours=r(ours), skill=str(Z["skill"])), keep
class Store:
    def __init__(s, prefix):
        import boto3; from botocore.config import Config
        s.b = os.environ["R2_BUCKET"]; s.p = prefix + "aimodel/mjo/"; s.c = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], region_name="auto", config=Config(retries={"max_attempts": 6}, request_checksum_calculation="when_required", response_checksum_validation="when_required"))
    def get(s, k):
        try: return s.c.get_object(Bucket=s.b, Key=s.p + k)["Body"].read()
        except s.c.exceptions.NoSuchKey: return None
    def put(s, k, body, ctype="application/json", cache="no-store"): s.c.put_object(Bucket=s.b, Key=s.p + k, Body=body, ContentType=ctype, CacheControl=cache)
if __name__ == "__main__":
    today = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else datetime.now(timezone.utc).date(); st = Store(sys.argv[2] if len(sys.argv) > 2 else "") if os.environ.get("R2_ENDPOINT") else None; keep = {}
    if st:
        old = st.get("keep.npz")
        if old: z = np.load(io.BytesIO(old)); keep = {date.fromisoformat(str(d)): {"w": w, "g": g} for d, w, g in zip(z["d"], z["w"], z["g"])}
    out, keep = make(today, keep); print(json.dumps(out)[:600], flush=True)
    if st:
        k = sorted(keep)[-(NEED + 60):]; b = io.BytesIO(); np.savez_compressed(b, d=np.array([str(d) for d in k]), w=np.stack([keep[d]["w"] for d in k]).astype("f4"), g=np.stack([keep[d]["g"] for d in k]).astype("f4"))
        st.put("keep.npz", b.getvalue(), "application/octet-stream", "private, max-age=0"); st.put("live.json", json.dumps(out, separators=(",", ":")), cache="public, max-age=600"); print("saved")
