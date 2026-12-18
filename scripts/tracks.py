"""Hurricane model tracks for the Tropical page, from the National Hurricane Center's public ATCF files.

a-deck (aal092026.dat.gz): every model's forecast track and intensity for a storm, every 6 hours.
b-deck (bal092026.dat): the storm's best track so far. Both are free at ftp.nhc.noaa.gov/atcf.
For each active storm this writes data/tracks/{id}.json with the newest cycle's tracks (plus the GEFS members).
"""
import gzip, io, json, re, requests

NHC = "https://ftp.nhc.noaa.gov/atcf"
# models shown, in legend order: (ATCF id, name, colour, kind)
MODELS = [("OFCL", "NHC official", "#111111", "official"), ("TVCN", "Consensus (TVCN)", "#e0408a", "consensus"), ("HCCA", "Consensus (HCCA)", "#b0306a", "consensus"),
          ("AVNO", "GFS", "#1f6fd1", "global"), ("EMX", "ECMWF (Euro)", "#d62a22", "global"), ("EMXI", "ECMWF (Euro)", "#d62a22", "global"),
          ("CMC", "Canadian (CMC)", "#2a9e3a", "global"), ("EGRR", "UK Met Office", "#7a4bc4", "global"), ("UKX", "UK Met Office", "#7a4bc4", "global"),
          ("NVGM", "Navy (NAVGEM)", "#8a6a3a", "global"), ("ICON", "ICON (German)", "#f0a020", "global"),
          ("HFSA", "HAFS-A", "#00a3a3", "hurricane"), ("HFSB", "HAFS-B", "#33c3d8", "hurricane"), ("HWRF", "HWRF", "#00a3a3", "hurricane"), ("HMON", "HMON", "#33c3d8", "hurricane"),
          ("CTCX", "COAMPS-TC", "#a06030", "hurricane"), ("AEMN", "GEFS mean", "#5aa0f0", "ensemble"), ("EEMN", "Euro ensemble mean", "#f07a6a", "ensemble"),
          ("SHIP", "SHIPS (intensity)", "#666666", "statistical"), ("LGEM", "LGEM (intensity)", "#999999", "statistical")]
KNOWN = {m[0] for m in MODELS}
MEMBER = re.compile(r"^AP\d\d$")                     # GEFS members (spaghetti)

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
        row = [tau, round(lat, 1), round(lon, 1), vmax, mslp]
        T = out.setdefault(cyc, {}).setdefault(tech, [])
        if not T or T[-1][0] != tau: T.append(row)
    return out

def get(url):
    r = requests.get(url, timeout=30); r.raise_for_status()
    b = r.content
    return gzip.decompress(b).decode("latin-1") if url.endswith(".gz") else b.decode("latin-1")

def storm_json(sid, name="", info=None, base=NHC + "/aid_public", bbase=NHC + "/btk", at=None):
    """sid like 'al092026'. Newest cycle with a GFS or official track, plus the best track."""
    A = parse(get(f"{base}/a{sid}.dat.gz"))
    if not A: return None
    cycles = sorted(A)
    if at and at in A: cycles = [c for c in cycles if c <= at]
    cyc = next((c for c in reversed(cycles) if any(t in A[c] for t in ("OFCL", "AVNO", "TVCN"))), cycles[-1])
    # late models (GFS, Euro, HAFS) come out a few hours after the cycle: take each one from the newest cycle that has it
    tracks = {}
    for c in reversed(cycles[-3:]):
        for tech, T in A[c].items():
            if (tech in KNOWN or MEMBER.match(tech)) and tech not in tracks and len(T) > 1: tracks[tech] = {"cycle": c, "pts": T}
    best = []
    try:
        B = parse(get(f"{bbase}/b{sid}.dat"))
        best = [[c, *B[c]["BEST"][0][1:]] for c in sorted(B) if "BEST" in B[c] and (not at or c <= cyc)]
    except Exception: pass
    return {"id": sid, "name": name, "info": info or {}, "cycle": cyc, "tracks": tracks, "best": best, "models": [list(m) for m in MODELS]}

def write_all(out_dir, current):
    """current: NHC CurrentStorms.json dict. Writes one file per storm and an index. Returns the index."""
    out_dir.mkdir(parents=True, exist_ok=True)
    idx = []
    for s in (current or {}).get("activeStorms", []):
        sid = (s.get("id") or "").lower()
        if not re.match(r"^(al|ep|cp)\d{6}$", sid): continue
        try:
            J = storm_json(sid, s.get("name", ""), {k: s.get(k) for k in ("classification", "intensity", "pressure", "latitudeNumeric", "longitudeNumeric", "movementDir", "movementSpeed", "lastUpdate")})
            if J: (out_dir / f"{sid}.json").write_text(json.dumps(J, separators=(",", ":"))); idx.append({"id": sid, "name": s.get("name"), "cls": s.get("classification"), "cycle": J["cycle"]})
        except Exception as e: print("tracks", sid, type(e).__name__, str(e)[:100])
    (out_dir / "index.json").write_text(json.dumps({"storms": idx}, separators=(",", ":")))
    return idx
