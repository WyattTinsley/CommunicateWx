"""Our own MJO forecast, once a day: tropical clouds and winds of the Euro ensemble (51 members, 15 days) and NOAA's climate model CFS
(4 members, 35 days) turned into the usual two-number MJO index (Wheeler and Hendon's recipe), each model's usual error taken out, then
learned weights. Writes aimodel/mjo/live.json for mjo.html. The GEFS is left out on purpose (Wyatt, Dec 29 2026)."""
import io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import numpy as np, requests, eccodes as ec
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mjo.npz"); EXT = DATA.replace("mjo.npz", "mjo-ext.npz"); EURO = "https://storage.googleapis.com/ecmwf-open-data"; CFS = "https://noaa-cfs-pds.s3.amazonaws.com"; CDR = "https://noaa-cdr-outgoing-longwave-radiation-daily-pds.s3.amazonaws.com"
NEED = 120; DE, DC, DO, DX = 15, 35, 30, 43      # days: Euro, CFS, ours, CFS for the Extended section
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
    k = sorted(re.findall(rf"<Key>([^<]*v02r00(?:-preliminary)?_s{y}0101_e{y}\d{{4}}\.nc)</Key>", get(f"{CDR}/?list-type=2&prefix=data/v02r00/&max-keys=1000").decode()), key=lambda s: s[-11:])[-1]
    d = netCDF4.Dataset("m", memory=get(f"{CDR}/{k}")); la, lo = np.asarray(d["lat"][:]), np.asarray(d["lon"][:]); q = np.flatnonzero(abs(la) <= 15); w = np.cos(np.deg2rad(la[q]))[None, :, None]; x = np.ma.filled(d["olr"][:, q[0]:q[-1] + 1].astype("f4"), np.nan)
    x = np.nansum(x * w, 1) / (w * ~np.isnan(x)).sum(1); return {date(y, 1, 1) + timedelta(days=i): np.array([r[abs((lo - c * 2.5 + 180) % 360 - 180) <= 1.25].mean() for c in range(144)]) for i, r in enumerate(x) if np.isfinite(r).any()}
def season(d): t = 2 * np.pi * (d - date(d.year, 1, 1)).days / 365.25; return np.array([1] + [g(k * t) for k in (1, 2, 3) for g in (np.cos, np.sin)])
def make(today, keep):
    """keep: {date: measured()} saved by earlier runs, so only new days are fetched."""
    Z = np.load(DATA); normal = lambda d: (season(d) @ Z["C"]).reshape(3, 144); D = [today - timedelta(days=i) for i in range(NEED + 45, 0, -1)]
    with ThreadPoolExecutor(16) as X:
        def fill(d):
            try: return d, measured(d)
            except (FileNotFoundError, KeyError): return d, None
        for d, v in X.map(fill, [d for d in D if d not in keep]):
            if v: keep[d] = v
        E = members(today, X)
        for back in (0, 1):                                     # the CFS lands about the same time; yesterday's stands in when it's late
            cday = today - timedelta(days=back); M = climate(cday, X)
            if np.isfinite(M[:, :DC]).all(): break
        else: raise SystemExit("no CFS run")
    X42, M = M, M[:, back:DC]
    C = clouds(today.year)
    if min(D) < date(today.year, 1, 1): C.update(clouds(today.year - 1))
    both = [d for d in D if d in keep and d in C]; gap = np.mean([C[d] - keep[d]["g"] for d in both], 0); real = []
    for d in D:
        v = keep.get(d); real.append(np.vstack([(C[d] if d in C else v["g"] + gap)[None], v["w"]]) - normal(d) if v else np.full((3, 144), np.nan))
    real = np.stack(real); bad = np.isnan(real[:, 0, 0])
    if bad.sum() > 8 or bad[-1]: raise SystemExit(f"{bad.sum()} days missing")
    for i in np.flatnonzero(bad): real[i] = real[i - 1]
    n = len(real); norm = np.stack([normal(today + timedelta(days=q)) for q in range(DC)])
    def field(f): line = np.concatenate([real, f]); return np.stack([((line[i] - line[i - NEED:i].mean(0)) / Z["s"][:, None]).ravel() for i in range(n - 40, len(line))])
    index = lambda f: field(f) @ Z["E"].T / Z["sd"]
    days = lambda f: f.transpose(1, 0, 2);
    a = index(days(E.mean(0)) - norm[:DE]); fx = field(days(E.mean(0)) - norm[:DE] - Z["euro"]); b = fx @ Z["E"].T / Z["sd"]; m = [index(days(e) - norm[:DE] - Z["euro"])[40:] for e in E]; c = index(days(M) - norm[:M.shape[1]] - Z["cfs"][back:])[40:]
    p = fx[40:] @ Z["pat"].T; p = np.concatenate([p[12:15].mean(0), p[5:8].mean(0)]); t = 2 * np.pi * ((today + timedelta(days=14)).timetuple().tm_yday - 1) / 365.25; on = np.concatenate([p, p * np.cos(t), p * np.sin(t)]) @ Z["step"]        # past day 15: how such a pattern moved on in 1998 to 2020
    j = lambda z: z[..., 0] + 1j * z[..., 1]; ours = []; past = j(a[:40])[-np.array([1, 3, 6, 10])]; e, c = j(b[40:]), j(c)
    for q in range(DO):                                         # learned: first the CFS and the last 10 days, then the Euro and its pattern moved on
        r = lambda L: min(max(L - back, 0), len(c) - 1); base = (np.concatenate([c[[r(L) for L in sorted({max(q - 3, 0), q, min(q + 3, DC - 1)})]], past]) * Z[f"a{q}"]).sum()
        ours.append((np.concatenate([[base], e[sorted({max(min(q, DE - 1) - 3, 0), min(q, DE - 1), min(q + 3, DE - 1)})], [j(on)[max(q - 14, 0)]]]) * Z[f"b{q}"]).sum())
    ours = np.array([[v.real, v.imag] for v in ours])
    try: ext = extended(cday, back, ours, real, X42, normal, field)
    except Exception as e: ext = None; print("no Extended section:", type(e).__name__, e, flush=True)      # the daily forecast goes out all the same
    r = lambda z: np.round(z.astype(float), 2).tolist()
    return dict(run=f"{today}", made=f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}", source="Euro", credit="Data: ECMWF open data (CC BY 4.0) and NOAA, modified.", past=r(a[:40]), plain=r(a[40:]), gefs=r(a[40:]), fixed=r(b[40:]), ours=r(ours), members=[r(x) for x in m], ext=ext, skill=str(Z["skill"])), keep
def extended(cday, back, ours, real, late, normal, field):
    """Weeks 3 to 6 as odds. The week's average place on the diagram (week 3: our daily forecast; 4 to 6: the CFS to day 42 and
    how today's pattern usually moved on, 1998 to 2018), then every miss of the past test forecasts added to it: the share that lands in a phase
    is its chance, pulled back to the usual odds of that time of year as far as those tests say (lean). Learned part: data/mjo-ext.npz. None when the CFS isn't complete."""
    x = np.load(EXT); L = 42
    if not np.isfinite(late[:, :L]).all(): return None
    today = cday + timedelta(days=back); n = len(real) - back; w = 2 * np.pi * ((cday - date(cday.year, 1, 1)).days + 25) / 365.25; f = late[:, :L].transpose(1, 0, 2) - np.stack([normal(cday + timedelta(days=q)) for q in range(L)]) - np.tensordot([1, np.cos(w), np.sin(w)], x["drift"], 1).transpose(1, 0, 2)
    Z = np.load(DATA); line = np.concatenate([real[:n], f]); c = np.stack([((line[i] - line[i - NEED:i].mean(0)) / Z["s"][:, None]).ravel() for i in range(n, n + L)]) @ Z["E"].T / Z["sd"]
    p = field(np.zeros((0, 3, 144)))[-10:] @ x["pat"].T; p = np.concatenate([p[7:10].mean(0), p[0:3].mean(0)]); t = 2 * np.pi * (today - timedelta(days=1) - date((today - timedelta(days=1)).year, 1, 1)).days / 365.25; s = np.concatenate([p, p * np.cos(t), p * np.sin(t)]) @ x["step"]
    j = lambda v: complex(*v); mean = [ours[14:21].mean(0) * x["scale"][0]]
    for i, a in enumerate((21, 28, 35)): v = np.array([j(c[a - back:a - back + 7].mean(0)), j(s[i])]) @ x["K"][i]; mean.append(np.array([v.real, v.imag]))
    place = lambda v: np.where(np.hypot(v[:, 0], v[:, 1]) < 1, 0, 1 + np.floor(((np.arctan2(v[:, 1], v[:, 0]) + np.pi) / (np.pi / 4)) % 8)).astype(int); pc = lambda v: np.round(np.asarray(v, float) * 100, 1).tolist(); G = json.loads(str(x["grade"])); W = []
    for i, m in enumerate(mean):
        a = today + timedelta(days=14 + 7 * i); r = x[f"r{i + 3}"]; u = x["usual"][max((a + timedelta(days=3)).timetuple().tm_yday - 2, 0)]; W.append({"week": i + 3, "from": f"{a}", "to": f"{a + timedelta(days=6)}", "mean": np.round(m.astype(float), 2).tolist(), "odds": pc(u + G[i]["lean"] * (np.bincount(place(m + r), minlength=9) / len(r) - u)), "usual": pc(u), **G[i]})
    return {"weeks": W, "cfs": f"{cday}"}
LOOK = (4, 9, 14, 19, 24)                                       # days 5, 10, 15, 20 and 25
def record(T, out, tests):
    """What the page needs to show our forecasts next to where the MJO went (track.json): real = {day: index}, from the newest measurements;
    runs = one forecast a day, never changed once made; scores = how far off they were. tests: runs made afterwards (data/mjo-tests.json)."""
    today = date.fromisoformat(out["run"]); day = lambda d, n: f"{date.fromisoformat(d) + timedelta(days=n)}"; real = {**tests["real"], **(T or {}).get("real", {})}
    for i, v in enumerate(out["past"]): real[f"{today - timedelta(days=len(out['past']) - i)}"] = v
    runs = {**{r["run"]: r for r in tests["runs"]}, **{r["run"]: r for r in (T or {}).get("runs", [])}}
    if out["run"] not in runs or runs[out["run"]].get("test"): runs[out["run"]] = {"run": out["run"], "made": out["made"], "ours": out["ours"], "plain": out["plain"]}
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
    out, keep = make(today, keep); print(json.dumps(out)[:600], flush=True)
    if st:
        k = sorted(keep)[-(NEED + 60):]; b = io.BytesIO(); np.savez_compressed(b, d=np.array([str(d) for d in k]), w=np.stack([keep[d]["w"] for d in k]).astype("f4"), g=np.stack([keep[d]["g"] for d in k]).astype("f4"))
        st.put("keep-euro.npz", b.getvalue(), "application/octet-stream", "private, max-age=0")
        T = record(json.loads(st.get("track.json") or b"null"), out, json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "mjo-tests.json")))); print(json.dumps(T["scores"]), flush=True)
        mine = f"runs/{today}.json"; st.get(mine) or st.put(mine, json.dumps(out, separators=(",", ":")))      # every forecast is kept for good, as it was first made
        st.put("track.json", json.dumps(T, separators=(",", ":")), cache="public, max-age=600"); st.put("live.json", json.dumps(out, separators=(",", ":")), cache="public, max-age=600"); print("saved")
