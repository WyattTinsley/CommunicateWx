"""Data for the Tropical page: hurricane model tracks, the official forecast and Hurricane Hunter flights.

a-deck (aal092026.dat.gz): every model's forecast track and intensity for a storm, every 6 hours.
b-deck (bal092026.dat): the storm's best track so far. Both are free at ftp.nhc.noaa.gov/atcf.
The Euro, the Euro AI and their ensembles come from ECMWF's own open data (NHC's copies of the Euro and UK Met Office
tracks are marked restricted, so those are left out). Hurricane Hunter reports are in scripts/recon.py.
For each active storm this writes data/tracks/{id}.json (and {id}-recon.json when planes have flown).
"""
import datetime as dt, gzip, html, io, json, re, requests, zipfile

NHC = "https://ftp.nhc.noaa.gov/atcf"
EC = "https://storage.googleapis.com/ecmwf-open-data"
HAFS = "https://noaa-nws-hafs-pds.s3.amazonaws.com"
# models shown, in legend order: (id, name, colour, kind)
MODELS = [("OFCL", "NHC forecast", "#0a1b30", "official"),
          ("HFSA", "HAFS-A", "#007f8a", "hurricane"), ("HFSB", "HAFS-B", "#33a7d8", "hurricane"), ("HWRF", "HWRF", "#6a8f1f", "hurricane"), ("HMON", "HMON", "#b07a10", "hurricane"),
          ("CTCX", "COAMPS-TC (Navy)", "#a0522d", "hurricane"),
          ("EC", "Euro (ECMWF)", "#d62a22", "global"), ("AVNO", "GFS", "#1f6fd1", "global"), ("CMC", "Canadian", "#2a9e3a", "global"), ("NVGM", "Navy NAVGEM", "#8a6a3a", "global"), ("ICON", "ICON (German)", "#e08a00", "global"),
          ("AIFS", "Euro AI (AIFS)", "#e0408a", "ai"), ("GDMN", "Google DeepMind", "#7a4bc4", "ai"),
          ("AEMN", "GFS ensemble average", "#5aa0f0", "ensemble"),
          ("TVCN", "TVCN", "#444444", "consensus"), ("HCCA", "HCCA", "#8a1c5a", "consensus"),
          ("SHIP", "SHIPS", "#666666", "statistical"), ("LGEM", "LGEM", "#999999", "statistical")]
ENS = [("ECENS", "Euro, 51 runs", "#8b6fd6"), ("AIFSENS", "Euro AI, 51 runs", "#5f9e8f"), ("GEFS", "GFS, 30 runs", "#8a94a0")]
KNOWN = {m[0] for m in MODELS} - {"OFCL", "EC", "AIFS"}
MEMBER = re.compile(r"^AP(0[1-9]|[12]\d|30)$")       # GEFS members (spaghetti)
UTC = lambda s: dt.datetime.strptime(s, "%Y%m%d%H")

def _ll(s, hemi_pos):
    v = int(s[:-1]) / 10.0
    return v if s[-1] in hemi_pos else -v

def parse(text):
    """{cycle: {tech: [[tau, lat, lon, vmax, mslp], ...]}} from a-deck or b-deck text."""
    out = {}
    for line in text.splitlines():
        f = [x.strip() for x in line.split(",")]
        if len(f) < 9 or not f[6] or not f[7]: continue
        try:
            cyc, tech, tau = f[2], f[4], int(f[5])
            lat, lon = _ll(f[6], "N"), _ll(f[7], "E")
            vmax = int(f[8]) if f[8] else None; mslp = int(f[9]) if len(f) > 9 and f[9] and f[9] != "0" else None
        except Exception: continue
        if len(f) > 11 and f[11] not in ("", "34", "0"): continue          # wind-radii rows repeat the point: keep the first one
        row = [tau, round(lat, 1), round(lon, 1), vmax if vmax and vmax > 0 else None, mslp if mslp and mslp > 800 else None]
        T = out.setdefault(cyc, {}).setdefault(tech, [])
        if not T or T[-1][0] != tau: T.append(row)
    return out

def get(url):
    r = requests.get(url, timeout=30); r.raise_for_status()
    b = r.content
    return gzip.decompress(b).decode("latin-1") if url.endswith(".gz") else b.decode("latin-1")

def _soft(what, fn, *a):
    """One missing source must never lose the rest of the storm's page."""
    try: return fn(*a)
    except Exception as e: print("  tracks", what, type(e).__name__, str(e)[:90], flush=True); return None

# ---- official forecast (NHC text products and the cone's KMZ)
def _plain(t): return html.unescape(re.sub(r"<[^>]+>", "", t))

def official(text, issued=None):
    """The forecast/advisory product (TCM): {"cycle", "pts": [[tau, lat, lon, kt, mb]]}."""
    t = _plain(text)
    c = re.search(r"CENTER LOCATED NEAR\s+([\d.]+)([NS])\s+([\d.]+)([EW]) AT (\d\d)/(\d\d)00Z", t)
    if not c: return None
    d = re.search(r"\b\d{4} UTC \w{3} (\w{3}) (\d\d) (\d{4})", t)
    ref = dt.datetime.strptime(f"{d[1].title()} {d[2]} {d[3]}", "%b %d %Y") if d else (issued or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))
    def when(day, hh):                                  # the text only gives the day of the month: take the one closest to the issue date
        best = None
        for m in (-1, 0, 1):
            y, mo = ref.year, ref.month + m; y, mo = (y - 1, 12) if mo < 1 else (y + 1, 1) if mo > 12 else (y, mo)
            try: x = dt.datetime(y, mo, day, hh)
            except ValueError: continue
            if best is None or abs(x - ref) < abs(best - ref): best = x
        return best
    sg = lambda v, h: float(v) * (1 if h in "NE" else -1)
    t0 = when(int(c[5]), int(c[6]))
    w0 = re.search(r"MAX SUSTAINED WINDS\s+(\d+) KT", t); p0 = re.search(r"MINIMUM CENTRAL PRESSURE\s+(\d+) MB", t)
    pts = [[0, sg(c[1], c[2]), sg(c[3], c[4]), int(w0[1]) if w0 else None, int(p0[1]) if p0 else None]]
    for m in re.finditer(r"(?:FORECAST|OUTLOOK) VALID (\d\d)/(\d\d)00Z\s+([\d.]+)([NS])\s+([\d.]+)([EW])[^\n]*\n(?:MAX WIND\s+(\d+) KT)?", t):
        pts.append([int((when(int(m[1]), int(m[2])) - t0).total_seconds() // 3600), sg(m[3], m[4]), sg(m[5], m[6]), int(m[7]) if m[7] else None, None])
    return {"cycle": f"{t0:%Y%m%d%H}", "pts": pts}

def advisory(text):
    """The public advisory (TCP): numbers for the banner and the watches and warnings, word for word."""
    t = _plain(text).replace("\r", ""); out = {"warn": []}
    m = re.search(r"^\s*(?:BULLETIN[^\n]*\n)?\s*([^\n]+?) (?:Intermediate |Special )?Advisory Number\s+(\w+)", t, re.M)
    if m: out["title"], out["num"] = m[1].strip(), m[2]
    m = re.search(r"^(\d{3,4} [AP]M \w{3,4} \w{3} \w{3} \d\d \d{4})\s*$", t, re.M)
    if m: out["time"] = m[1]
    for k, p in (("mph", r"MAXIMUM SUSTAINED WINDS\.\.\.(\d+) MPH"), ("mb", r"MINIMUM CENTRAL PRESSURE\.\.\.(\d+) MB")):
        m = re.search(p, t); out[k] = int(m[1]) if m else None
    m = re.search(r"PRESENT MOVEMENT\.\.\.([A-Z]+)(?: OR \d+ DEGREES AT (\d+) MPH)?", t)
    if m: out["move"] = f"{m[1]} {m[2]}" if m[2] else m[1].title()
    s = re.search(r"SUMMARY OF WATCHES AND WARNINGS IN EFFECT:(.*?)(?:\n\s*An? [A-Z][\w ]+ means |\n\s*For storm information|\n\s*Interests )", t, re.S)
    if s:
        for m in re.finditer(r"An? ([A-Z][\w ]+?(?:Warning|Watch)) is in effect for[^\n]*\n((?:\s*\*[^\n]*(?:\n(?!\s*\*|\s*\n|\s*A )[^\n]+)*\n?)+)", s[1]):
            out["warn"].append([m[1], [re.sub(r"\s+", " ", a).strip() for a in re.split(r"\n?\s*\*\s*", m[2]) if a.strip()]])
    return out

def cone(kmz):
    """Outline of the cone of uncertainty: [[lat, lon], ...] (thinned)."""
    z = zipfile.ZipFile(io.BytesIO(kmz)); k = z.read(next(n for n in z.namelist() if n.lower().endswith(".kml"))).decode("latin-1")
    best = []
    for m in re.finditer(r"<Polygon.*?<coordinates>(.*?)</coordinates>", k, re.S):
        P = [[round(float(b), 2), round(float(a), 2)] for a, b, *_ in (x.split(",") for x in m[1].split())]
        if len(P) > len(best): best = P
    return best[::max(1, len(best) // 160)] or None

# ---- ECMWF open data: storm tracks for the Euro, the Euro AI and both ensembles (BUFR)
def ec_tracks(run, model, stream, sid):
    """{member: [[tau, lat, lon, kt, mb]]} for one storm ('09L') from one ECMWF tropical cyclone track file."""
    import eccodes as E, numpy as np, tempfile
    body = None
    for step in (360, 240, 144):
        r = requests.get(f"{EC}/{run:%Y%m%d}/{run:%H}z/{model}/0p25/{stream}/{run:%Y%m%d%H}0000-{step}h-{stream}-tf.bufr", timeout=60)
        if r.status_code == 200: body = r.content; break
    if body is None: return None
    out = {}
    with tempfile.TemporaryFile() as fh:
        fh.write(body); fh.seek(0)
        while True:
            b = E.codes_bufr_new_from_file(fh)
            if b is None: break
            try:
                E.codes_set(b, "unpack", 1)
                if not E.codes_get(b, "stormIdentifier").strip().startswith(sid): continue
                n = E.codes_get(b, "numberOfSubsets")
                try: mem = list(E.codes_get_array(b, "ensembleMemberNumber"))
                except Exception: mem = [0]
                if len(mem) == 1: mem = mem * n
                def ga(k):
                    a = E.codes_get_array(b, k).astype(float); a[(a < -1e50) | (a > 1e10)] = np.nan
                    return np.repeat(a, n) if a.size == 1 else a
                hrs, k = [0], 1
                while True:
                    try: hrs.append(int(E.codes_get_array(b, f"#{k}#timePeriod")[0])); k += 1
                    except Exception: break
                T = [[] for _ in range(n)]
                for i, h in enumerate(hrs):             # position 1 is the observed centre, then two per step: the centre and the strongest wind
                    try: la, lo, p, w = ga(f"#{2*i+2}#latitude"), ga(f"#{2*i+2}#longitude"), ga(f"#{i+1}#pressureReducedToMeanSeaLevel"), ga(f"#{i+1}#windSpeedAt10M")
                    except Exception: break
                    for s in range(n):
                        if np.isfinite(la[s]) and np.isfinite(lo[s]):
                            T[s].append([h, round(float(la[s]), 1), round(float(lo[s]), 1), int(round(w[s] * 1.94384)) if np.isfinite(w[s]) else None, int(round(p[s] / 100)) if np.isfinite(p[s]) else None])
                for m, t in zip(mem, T):
                    if len(t) > 1 and len(t) > len(out.get(int(m), [])): out[int(m)] = t
            finally: E.codes_release(b)
    return out or None

def euro(J, sid, now):
    """Newest Euro and Euro AI tracks (each from the newest 00/12Z run that has this storm)."""
    st = f"{int(sid[2:4]):02d}{ {'al': 'L', 'ep': 'E', 'cp': 'C'}[sid[:2]] }"
    t = now.replace(minute=0, second=0, microsecond=0); t = t.replace(hour=(t.hour // 12) * 12)
    for key, model, stream in (("EC", "ifs", "oper"), ("AIFS", "aifs-single", "oper"), ("ECENS", "ifs", "enfo"), ("AIFSENS", "aifs-ens", "enfo")):
        for k in range(3):
            c = t - dt.timedelta(hours=12 * k); D = _soft(f"{key} {c:%d/%H}Z", ec_tracks, c, model, stream, st)
            if not D: continue
            if stream == "oper": J["tracks"][key] = {"cycle": f"{c:%Y%m%d%H}", "pts": max(D.values(), key=len)}
            else: J["ens"][key] = {"cycle": f"{c:%Y%m%d%H}", "m": [[p[:3] for p in T] for T in D.values()]}
            break

def hafs(J, sid, now):
    """HAFS straight from NOAA's open copy when NHC's file doesn't have it yet (it often lands there first)."""
    st = f"{int(sid[2:4]):02d}{ {'al': 'l', 'ep': 'e', 'cp': 'c'}[sid[:2]] }"
    t = now.replace(minute=0, second=0, microsecond=0); t = t.replace(hour=(t.hour // 6) * 6)
    for m, key in (("hfsa", "HFSA"), ("hfsb", "HFSB")):
        for k in range(1, 4):
            c = t - dt.timedelta(hours=6 * k); cy = f"{c:%Y%m%d%H}"
            if key in J["tracks"] and J["tracks"][key]["cycle"] >= cy: break
            r = requests.get(f"{HAFS}/{m}/{c:%Y%m%d}/{c:%H}/{st}.{cy}.{m}.trak.atcfunix", timeout=30)
            if r.status_code != 200: continue
            T = next((v for A in parse(r.text).values() for v in A.values()), [])
            if len(T) > 8 and T[-1][0] >= 60: J["tracks"][key] = {"cycle": cy, "pts": [p for p in T if p[0] % 6 == 0]}; break

def storm_json(sid, name="", info=None, base=NHC + "/aid_public", bbase=NHC + "/btk", at=None, texts=None, cone_kmz=None):
    """sid like 'al092026'. Each model from its newest cycle, the official forecast and cone, plus the best track.
    at: 'YYYYMMDDHH', the page as it would have looked then (for the replay)."""
    now = UTC(at) if at else dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    J = {"id": sid, "name": name, "info": info or {}, "tracks": {}, "ens": {}, "best": [], "models": [list(m) for m in MODELS], "ensm": [list(m) for m in ENS]}
    A = _soft("a-deck", lambda: parse(get(f"{base}/a{sid}.dat.gz"))) or {}
    lag = dt.timedelta(hours=6 if at else 0)            # a replay only shows runs that were out by then
    cycles = [c for c in sorted(A) if UTC(c) <= now - lag and UTC(c) > now - dt.timedelta(hours=30)]
    gefs = {}
    for c in reversed(cycles[-4:]):                     # late models come out a few hours after the cycle: take each one from the newest cycle that has it
        for tech, T in A[c].items():
            if tech in KNOWN and tech not in J["tracks"] and len(T) > 1: J["tracks"][tech] = {"cycle": c, "pts": T}
        if not gefs: gefs = {"cycle": c, "m": [[p[:3] for p in T] for t, T in A[c].items() if MEMBER.match(t) and len(T) > 1]} if any(MEMBER.match(t) for t in A[c]) else {}
    if gefs: J["ens"]["GEFS"] = gefs
    _soft("HAFS", hafs, J, sid, now - lag); _soft("Euro", euro, J, sid, now - (dt.timedelta(hours=8) if at else dt.timedelta(0)))
    B = _soft("best track", lambda: parse(get(f"{bbase}/b{sid}.dat"))) or {}
    J["best"] = [[c, *B[c]["BEST"][0][1:]] for c in sorted(B) if "BEST" in B[c] and UTC(c) <= now]
    tx = texts or {}
    if tx.get("fst"):
        o = _soft("forecast text", lambda: official(get(tx["fst"])))
        if o: J["tracks"]["OFCL"] = o
    if tx.get("pub"): J["adv"] = _soft("advisory text", lambda: advisory(get(tx["pub"])))
    if cone_kmz:
        def _c(): r = requests.get(cone_kmz, timeout=30); r.raise_for_status(); return cone(r.content)
        J["cone"] = _soft("cone", _c)
    for k, t in J["tracks"].items():                    # statistical models carry wind only, at a dummy 0,0 position; drop those points from the map
        t["pts"] = [[p[0], *( [None, None] if not p[1] and not p[2] else p[1:3]), *p[3:]] for p in t["pts"]]
    J["cycle"] = max([t["cycle"] for t in J["tracks"].values()] + [f"{now:%Y%m%d%H}"] * (not J["tracks"]))
    return J if J["tracks"] or J["best"] else None

def write_all(out_dir, current):
    """current: NHC CurrentStorms.json dict. Writes one file per storm and an index. Returns the index."""
    out_dir.mkdir(parents=True, exist_ok=True)
    idx = []
    for s in (current or {}).get("activeStorms", []):
        sid = (s.get("id") or "").lower()
        if not re.match(r"^(al|ep|cp)\d{6}$", sid): continue
        try:
            u = lambda k, f="url": (s.get(k) or {}).get(f)
            J = storm_json(sid, s.get("name", ""), {k: s.get(k) for k in ("classification", "intensity", "pressure", "latitudeNumeric", "longitudeNumeric", "movementDir", "movementSpeed", "lastUpdate")},
                           texts={"fst": u("forecastAdvisory"), "pub": u("publicAdvisory")}, cone_kmz=u("trackCone", "kmzFile"))
            if not J: continue
            import recon
            R = _soft("recon", recon.storm, sid, s.get("name", ""), dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))
            if R: (out_dir / f"{sid}-recon.json").write_text(json.dumps(R, separators=(",", ":")))
            (out_dir / f"{sid}.json").write_text(json.dumps(J, separators=(",", ":")))
            idx.append({"id": sid, "name": s.get("name"), "cls": s.get("classification"), "kt": s.get("intensity"), "cycle": J["cycle"], "recon": bool(R)})
        except Exception as e: print("tracks", sid, type(e).__name__, str(e)[:100])
    (out_dir / "index.json").write_text(json.dumps({"storms": idx, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}, separators=(",", ":")))
    return idx
