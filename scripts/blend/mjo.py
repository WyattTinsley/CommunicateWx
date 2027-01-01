"""Our own MJO forecast, once a day: tropical clouds and winds of the Euro ensemble (51 members, 15 days), the winds of ECMWF's AI ensemble (50 members)
and NOAA's climate model CFS (4 members, 43 days) turned into the usual two-number MJO index (Wheeler and Hendon's recipe), each model's usual error taken out,
then learned weights and small neural networks. Writes aimodel/mjo/live.json for mjo.html. The GEFS is left out on purpose (Wyatt, Dec 29 2026)."""
import io, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import numpy as np, requests, eccodes as ec
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mjo.npz"); EXT = DATA.replace("mjo.npz", "mjo-ext.npz"); EURO = "https://storage.googleapis.com/ecmwf-open-data"; CFS = "https://noaa-cfs-pds.s3.amazonaws.com"; CDR = "https://noaa-cdr-outgoing-longwave-radiation-daily-pds.s3.amazonaws.com"
NEED = 120; DE, DO, DL, DX = 15, 30, 42, 43      # days: Euro, ours, ours for the Extended section, CFS (one more, for when it is yesterday's)
S = requests.Session(); S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=32))
def get(u, r=None):
    for k in range(5):
        try:
            x = S.get(u, headers={"Range": f"bytes={r}"} if r else {}, timeout=60)
            if x.status_code == 404: raise FileNotFoundError(u)
            x.raise_for_status(); return x.content
        except FileNotFoundError: raise
        except Exception: time.sleep(3 * k + 1); u = u.replace(EURO, "https://ecmwf-forecasts.s3.amazonaws.com") if k == 2 else u      # ECMWF's copy at Google, then the one at Amazon
    raise IOError(u)
def tropics(b):
    """One field averaged from 15S to 15N, in 144 steps of longitude from 0 east. Works for even and Gaussian grids, starting at 0 or 180."""
    h = ec.codes_new_from_message(b); g = lambda k: ec.codes_get(h, k); n, m = g("Nj"), g("Ni"); v = ec.codes_get_values(h).reshape(n, m); la = np.linspace(g("latitudeOfFirstGridPointInDegrees"), g("latitudeOfLastGridPointInDegrees"), n); lo = g("longitudeOfFirstGridPointInDegrees") + np.arange(m) * 360 / m; ec.codes_release(h)
    q = abs(la) <= 15; w = np.cos(np.deg2rad(la[q])); x = (v[q] * w[:, None]).sum(0) / w.sum(); return np.array([x[abs((lo - c * 2.5 + 180) % 360 - 180) <= 1.25 + 1e-6].mean() for c in range(144)]) if m % 144 else np.roll(x, int(round(lo[0] / 360 * m)) + m // 288).reshape(144, m // 144).mean(1)
def euro(d, hh, s, k, h, want):
    """Fields of one Euro file: {(member, what): 144 values}; what is ttr, 850 or 200."""
    u = f"{EURO}/{d:%Y%m%d}/{hh}z/ifs/0p25/{s}/{d:%Y%m%d}{hh}0000-{h}h-{s}-{k}"; o = {}
    for i in (json.loads(l) for l in get(u + ".index").decode().split("\n") if l):
        w = "ttr" if i["param"] == "ttr" else i.get("levelist") if i["param"] == "u" and i["levtype"] == "pl" else None
        if w in want: o[int(i.get("number", 0)), w] = tropics(get(u + ".grib2", f"{i['_offset']}-{i['_offset'] + i['_length'] - 1}"))
    return o
def members(d, X):
    """Every Euro member of the 00Z run: (51, 3, 15, 144), clouds in W/m2 and the two winds."""
    def both(h): w = ("ttr",) if h % 24 == 0 else ("850", "200"); return {**euro(d, "00", "enfo", "ef", h, w), **euro(d, "00", "oper", "fc", h, w)}      # 0 is the main run
    J = list(X.map(both, range(12, 24 * DE + 1, 12))); N = sorted({n for o in J for n, _ in o})
    T = np.stack([np.stack([np.zeros(144)] + [J[2 * q + 1][n, "ttr"] for q in range(DE)]) for n in N]); return np.stack([-np.diff(T, axis=1) / 86400, *(np.stack([np.stack([J[2 * q][n, l] for q in range(DE)]) for n in N]) for l in ("850", "200"))], 1)
def aiwinds(d, X):
    """Winds of ECMWF's AI ensemble, the average of its 50 members on days 1 to 15: (2, 15, 144)."""
    def one(h):
        u = f"{EURO}/{d:%Y%m%d}/00z/aifs-ens/0p25/enfo/{d:%Y%m%d}000000-{h}h-enfo-pf"; L = [i for i in (json.loads(l) for l in get(u + ".index").decode().split("\n") if l) if i["param"] == "u" and i.get("levelist") in ("850", "200")]
        o = {k: [tropics(get(u + ".grib2", f"{i['_offset']}-{i['_offset'] + i['_length'] - 1}")) for i in L if i["levelist"] == k] for k in ("850", "200")}; return [np.mean(o[k], 0) for k in ("850", "200")]
    return np.array(list(X.map(one, range(12, 24 * DE, 24)))).transpose(1, 0, 2)
def climate(d, X):
    """The CFS average of its four 00Z members, (3, 43, 144). The last days may be missing (NaN), only extended() needs them."""
    def one(a):
        m, q = a; R = f"{CFS}/cfs.{d:%Y%m%d}/00/6hrly_grib_{m:02d}/"; t = lambda h: f"{datetime(d.year, d.month, d.day) + timedelta(hours=24 * q + h):%Y%m%d%H}.{m:02d}.{d:%Y%m%d}00.grb2"
        def f(u, want):
            L = [x.split(":") for x in get(u + ".idx").decode().split("\n") if x]; off = [int(x[1]) for x in L]; o = []
            for v, l in want: j = next(i for i, x in enumerate(L) if x[3] == v and x[4] == l); e = next((z for z in off[j + 1:] if z > off[j]), ""); o.append(tropics(get(u, f"{off[j]}-{e and e - 1}")))
            return o
        try: c = [f(R + "flxf" + t(h), [("ULWRF", "top of atmosphere")])[0] for h in (6, 18)]; return np.stack([(c[0] + c[1]) / 2, *f(R + "pgbf" + t(12), [("UGRD", "850 mb"), ("UGRD", "200 mb")])])
        except (FileNotFoundError, StopIteration): return np.full((3, 144), np.nan)
    a = np.stack(list(X.map(one, [(m, q) for m in range(1, 5) for q in range(DX)]))).reshape(4, DX, 3, 144); return np.nanmean(a, 0).transpose(1, 0, 2)
def measured(d):
    """The Euro's own analysis of the winds, and its clouds of the first 24 hours (stand in for the satellite record's last days)."""
    a = [euro(d, h, "oper", "fc", 0, ("850", "200")) for h in ("00", "12")]; return {"w": np.mean([[o[0, "850"], o[0, "200"]] for o in a], 0), "g": -euro(d, "00", "oper", "fc", 24, ("ttr",))[0, "ttr"] / 86400}
def clouds(y):
    """Measured outgoing longwave radiation so far this year (NOAA's daily record, about 9 days behind), {date: 144 values}."""
    import re, netCDF4
    k = sorted(re.findall(rf"<Key>([^<]*v02r00(?:-preliminary)?_s{y}0101_e{y}\d{{4}}\.nc)</Key>", get(f"{CDR}/?list-type=2&prefix=data/v02r00/&max-keys=1000").decode()), key=lambda s: s[-11:])
    if not k: return {}                                         # early January: the new year's file isn't out yet, so the Euro's clouds stand in
    k = k[-1]
    d = netCDF4.Dataset("m", memory=get(f"{CDR}/{k}")); la, lo = np.asarray(d["lat"][:]), np.asarray(d["lon"][:]); q = np.flatnonzero(abs(la) <= 15); w = np.cos(np.deg2rad(la[q]))[None, :, None]; x = np.ma.filled(d["olr"][:, q[0]:q[-1] + 1].astype("f4"), np.nan)
    x = np.nansum(x * w, 1) / (w * ~np.isnan(x)).sum(1); return {date(y, 1, 1) + timedelta(days=i): np.array([r[abs((lo - c * 2.5 + 180) % 360 - 180) <= 1.25].mean() for c in range(144)]) for i, r in enumerate(x) if np.isfinite(r).any()}
def season(d): t = 2 * np.pi * (d - date(d.year, 1, 1)).days / 365.25; return np.array([1] + [g(k * t) for k in (1, 2, 3) for g in (np.cos, np.sin)])
def lately(today, real, runs, days=90, calm=45):
    """How far off our own forecasts of the last 90 days have been, always the same way: that much comes off today's (days 1 to 18, fading out by day 26).
    Only days that have been measured count, and few of them count for little (calm). real: {day: index}, runs: track.json's, with raw = before this step."""
    o = np.zeros((DL, 2)); M = [(date.fromisoformat(r["run"]), r["raw"]) for r in runs if "raw" in r]; miss = [[] for _ in range(DO)]
    for d, f in M:
        for q in range(DO):
            t = d + timedelta(days=q); v = real.get(f"{t}")
            if v and today - timedelta(days=days) < t <= today - timedelta(days=2): miss[q].append(np.subtract(f[q], v))
    for q in range(26):
        near = [m for i in range(max(q - 2, 0), min(q + 3, DO)) for m in miss[i]]
        if near: o[q] = np.sum(near, 0) / (len(near) + calm * 5) * min((26 - q) / 8, 1)
    return o
def make(today, keep, real_=None, runs=()):
    """keep: {date: measured()} saved by earlier runs, so only new days are fetched. real_, runs: the track record so far, for lately()."""
    Z = np.load(DATA); normal = lambda d: (season(d) @ Z["C"]).reshape(3, 144); D = [today - timedelta(days=i) for i in range(NEED + 45, 0, -1)]
    with ThreadPoolExecutor(16) as X:
        def fill(d):
            try: return d, measured(d)
            except (FileNotFoundError, KeyError): return d, None
        for d, v in X.map(fill, [d for d in D if d not in keep]):
            if v: keep[d] = v
        E = members(today, X)
        try: A = aiwinds(today, X)
        except (FileNotFoundError, IOError) as e: A = None; print("no AI ensemble, going on without it:", e, flush=True)
        for back in (0, 1):                                     # the CFS lands about the same time; yesterday's stands in when it's late
            cday = today - timedelta(days=back); M = climate(cday, X)
            if np.isfinite(M[:, :DX - 1 + back]).all(): M = M[:, back:DX - 1 + back]; break
        else: M = None; print("no CFS run, going on without it", flush=True)
    C = clouds(today.year)
    if min(D) < date(today.year, 1, 1): C.update(clouds(today.year - 1))
    both = [d for d in D if d in keep and d in C]; gap = np.mean([C[d] - keep[d]["g"] for d in both], 0); real = []
    for d in D:
        v = keep.get(d); real.append(np.vstack([(C[d] if d in C else v["g"] + gap)[None], v["w"]]) - normal(d) if v else np.full((3, 144), np.nan))
    real = np.stack(real); bad = np.isnan(real[:, 0, 0])
    if bad.sum() > 8 or bad[-1]: raise SystemExit(f"{bad.sum()} days missing")
    for i in np.flatnonzero(bad): real[i] = real[i - 1]
    n = len(real); norm = np.stack([normal(today + timedelta(days=q)) for q in range(DL)])
    def field(f): line = np.concatenate([real, f]); return np.stack([((line[i] - line[i - NEED:i].mean(0)) / Z["s"][:, None]).ravel() for i in range(n - 40, len(line))])
    index = lambda f: field(f) @ Z["E"].T / Z["sd"]
    days = lambda f: f.transpose(1, 0, 2);
    drift = np.tensordot(season(today)[:3], Z["drift"], 1).transpose(1, 0, 2)      # the Euro's usual error for the time of year, from its 2006 to 2025 reforecasts
    a = index(days(E.mean(0)) - norm[:DE]); fx = field(days(E.mean(0)) - norm[:DE] - drift); b = fx @ Z["E"].T / Z["sd"]; m = [index(days(e) - norm[:DE] - drift)[40:] for e in E]
    c = index(days(M) - norm - np.tensordot(season(cday)[:3], Z["cfs"], 1)[:, back:back + DL].transpose(1, 0, 2))[40:] if M is not None else None
    f = days(E.mean(0)) - norm[:DE] - drift
    if A is not None: f[:, 1:] += Z["share"] * (days(A - Z["ai"]) - norm[:DE, 1:] - f[:, 1:])      # the AI ensemble's winds for a bit more than half
    f = field(f); full = learned(Z, today, f[40:] @ Z["pat"].T, a[:40], f[40:] @ Z["E"].T / Z["sd"], real, c); raw = full[:DO]; full = full - lately(today, real_ or {}, runs); ours = full[:DO]
    try: ext = extended(today, cday if c is not None else None, full)
    except Exception as e: ext = None; print("no Extended section:", type(e).__name__, e, flush=True)      # the daily forecast goes out all the same
    r = lambda z: np.round(z.astype(float), 2).tolist()
    return dict(run=f"{today}", made=f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}", source="Euro", credit="Our line is made from the Euro" + (", the Euro's AI ensemble" if A is not None else "") + (" and, past day 17, a little of NOAA's climate model (CFS)" if c is not None else "") + ", and learned from 20 years of the Euro's past forecasts. Data: ECMWF (CC BY 4.0; past forecasts through Planette) and NOAA, modified.", past=r(a[:40]), plain=r(a[40:]), gefs=r(a[40:]), fixed=r(b[40:]), ours=r(ours), raw=r(raw), members=[r(x) for x in m], ext=ext, skill=str(Z["skill"])), keep
def learned(Z, today, p, past, e, real, c):
    """Our forecast for days 1 to 42. Learned on the Euro's own 46-day reforecasts (2006 to 2025) against what the MJO did: how the state of days 6 to 15 moves on
    (step: a straight-line fit on the MJO since 1980; and small neural networks that studied every reforecast member), the daily index, the last 10 days and
    the slow background (El Nino and friends), then a little of the CFS (mix).
    p: the 20 patterns on each Euro day, past: the index so far, e: the Euro's index, real: measured fields, c: the CFS index or None."""
    j = lambda z: z[..., 0] + 1j * z[..., 1]; B = DE - 1; w = season(today + timedelta(days=B)); slow = Z["slow"] @ (real[-NEED:].mean(0) / Z["s"][:, None]).ravel(); near = p[B - 3:B].mean(0)
    x = np.concatenate([p[B], near, p[B - 9:B - 6].mean(0)]); on = j(np.concatenate([x, x * w[1], x * w[2]]) @ Z["step"])
    x = np.concatenate([p[B], near, p[B - 6:B - 3].mean(0), p[B - 9:B - 6].mean(0), w[1:5] * 1.4, slow]); bend = lambda v: v * .5 * np.array([1 + math.erf(q / 2 ** .5) for q in v]); y = []
    for i in range(int(Z["nets"])):
        h = x
        for k in range(3): h = h @ Z[f"n{i}{k}w"].astype("f8") + Z[f"n{i}{k}b"]; h = bend(h) if k < 2 else h
        y.append(h)
    net = j(np.mean(y, 0).reshape(-1, 2)); was, e = j(past)[[-1, -6, -10]], j(e)
    o = np.array([np.concatenate([[on[max(q - B, 0)], net[max(q - B, 0)]], e[sorted({max(min(q, B) - 3, 0), min(q, B), min(q + 3, B)})], was]) @ Z[f"w{q}"] for q in range(DL)])
    o = np.stack([o.real, o.imag], 1) + (slow @ Z["slowto"]).reshape(DL, 2)
    if c is None: return o
    v = (1 + Z["mix"][:, 0]) * j(o) + Z["mix"][:, 1] * j(c); return np.stack([v.real, v.imag], 1)
def extended(today, cday, full):
    """Weeks 3 to 6 as odds. The week's average place of our daily forecast on the diagram, then every miss of the past test forecasts added to it: the share
    that lands in a phase is its chance, pulled back to the usual odds of that time of year as far as those tests say (lean). Learned part: data/mjo-ext.npz."""
    x = np.load(EXT); mean = [full[14 + 7 * i:21 + 7 * i].mean(0) * x["scale"][i] for i in range(4)]
    place = lambda v: np.where(np.hypot(v[:, 0], v[:, 1]) < 1, 0, 1 + np.floor(((np.arctan2(v[:, 1], v[:, 0]) + np.pi) / (np.pi / 4)) % 8)).astype(int); pc = lambda v: np.round(np.asarray(v, float) * 100, 1).tolist(); G = json.loads(str(x["grade"])); W = []
    for i, m in enumerate(mean):
        a = today + timedelta(days=14 + 7 * i); r = x[f"r{i + 3}"]; u = x["usual"][max((a + timedelta(days=3)).timetuple().tm_yday - 2, 0)]; W.append({"week": i + 3, "from": f"{a}", "to": f"{a + timedelta(days=6)}", "mean": np.round(m.astype(float), 2).tolist(), "odds": pc(u + G[i]["lean"] * (np.bincount(place(m + r), minlength=9) / len(r) - u)), "usual": pc(u), **G[i]})
    return {"weeks": W, **({"cfs": f"{cday}"} if cday else {})}
LOOK = (4, 9, 14, 19, 24)                                       # days 5, 10, 15, 20 and 25
def record(T, out, tests):
    """What the page needs to show our forecasts next to where the MJO went (track.json): real = {day: index}, from the newest measurements;
    runs = one forecast a day, never changed once made; scores = how far off they were. tests: runs made afterwards (data/mjo-tests.json)."""
    today = date.fromisoformat(out["run"]); day = lambda d, n: f"{date.fromisoformat(d) + timedelta(days=n)}"; real = {**tests["real"], **(T or {}).get("real", {})}
    for i, v in enumerate(out["past"]): real[f"{today - timedelta(days=len(out['past']) - i)}"] = v
    runs = {r["run"]: r for r in tests["runs"] + [r for r in (T or {}).get("runs", []) if not r.get("test")]}      # test runs always from the repo's file, live ones as they were made
    if out["run"] not in runs or runs[out["run"]].get("test"): runs[out["run"]] = {"run": out["run"], "made": out["made"], "ours": out["ours"], "raw": out["raw"], "plain": out["plain"]}
    off = lambda p, q: float(np.hypot(p[0] - q[0], p[1] - q[1])); weak = lambda v: np.hypot(*v) < 1; phase = lambda v: int((np.arctan2(v[1], v[0]) + np.pi) / (np.pi / 4)) % 8; S = {}
    for kind in ("live", "test"):
        for L in LOOK:
            P = [(r, real[day(r["run"], L)], real.get(day(r["run"], -1))) for r in runs.values() if (kind == "test") == bool(r.get("test")) and day(r["run"], L) in real]
            if not P: continue
            m = lambda k: round(float(np.mean([off(r[k][L], q) for r, q, _ in P])), 2)
            S.setdefault(kind, []).append({"day": L + 1, "n": len(P), "ours": m("ours"), "euro": m("plain") if L < DE else None, "same": round(float(np.mean([off(b, q) for _, q, b in P if b])), 2), "right": sum(bool(weak(r["ours"][L]) and weak(q) or not weak(r["ours"][L]) and not weak(q) and phase(r["ours"][L]) == phase(q)) for r, q, _ in P)})
    return {"real": dict(sorted(real.items())), "runs": [runs[k] for k in sorted(runs)][-150:], "scores": S}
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
    for k in range(28):                                         # some nights the Euro is an hour or two late: wait for its last hour
        try: get(f"{EURO}/{today:%Y%m%d}/00z/ifs/0p25/enfo/{today:%Y%m%d}000000-{24 * DE}h-enfo-ef.index"); get(f"{EURO}/{today:%Y%m%d}/00z/ifs/0p25/oper/{today:%Y%m%d}000000-{24 * DE}h-oper-fc.index"); break
        except FileNotFoundError: print("waiting for the Euro", flush=True); time.sleep(300)
    if st:
        old = st.get("keep-euro.npz")
        if old: z = np.load(io.BytesIO(old)); keep = {date.fromisoformat(str(d)): {"w": w, "g": g} for d, w, g in zip(z["d"], z["w"], z["g"])}
    tests = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mjo-tests.json"))); T = json.loads(st.get("track.json") or b"null") if st else None; past = {r["run"]: r for r in tests["runs"] + [r for r in (T or {}).get("runs", []) if "raw" in r and r["run"] < f"{today}"]}
    out, keep = make(today, keep, {**tests["real"], **(T or {}).get("real", {})}, past.values()); print(json.dumps(out)[:600], flush=True)
    if st:
        k = sorted(keep)[-(NEED + 60):]; b = io.BytesIO(); np.savez_compressed(b, d=np.array([str(d) for d in k]), w=np.stack([keep[d]["w"] for d in k]).astype("f4"), g=np.stack([keep[d]["g"] for d in k]).astype("f4"))
        st.put("keep-euro.npz", b.getvalue(), "application/octet-stream", "private, max-age=0")
        T = record(T, out, tests); print(json.dumps(T["scores"]), flush=True)
        mine = f"runs/{today}.json"; st.get(mine) or st.put(mine, json.dumps(out, separators=(",", ":")))      # every forecast is kept for good, as it was first made
        st.put("track.json", json.dumps(T, separators=(",", ":")), cache="public, max-age=600"); st.put("live.json", json.dumps(out, separators=(",", ":")), cache="public, max-age=600"); print("saved")
