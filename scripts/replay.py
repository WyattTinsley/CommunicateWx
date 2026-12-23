"""Builds the hurricane replay the Tropical page offers when no storm is active: real saved data, a few advisories of one storm.

python scripts/replay.py al092026 Isaias 5 7 9 11 12 13   ->  site/replay/al092026/{005,007,...}.json, recon.json, index.json
Run it on GitHub (scripts/checks/probe_replay.py): it needs ftp.nhc.noaa.gov for the model tracks.
"""
import datetime as dt, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tracks, recon

ZONE = {"EDT": 4, "EST": 5, "CDT": 5, "CST": 6, "MDT": 6, "MST": 7, "PDT": 7, "PST": 8, "HST": 10, "AST": 4, "UTC": 0}

def build(sid, name, advs, out):
    out = pathlib.Path(out) / sid; out.mkdir(parents=True, exist_ok=True); idx = []; last = None
    A = f"https://www.nhc.noaa.gov/archive/{sid[4:]}/{sid[:4]}/{sid}."
    for n in advs:
        J = tracks.advisory(tracks.get(f"{A}public.{n:03d}.shtml")); m = re.match(r"(\d{1,2})(\d\d) ([AP]M) (\w+) \w+ (\w+ \d+ \d+)", J["time"])
        t = dt.datetime.strptime(f"{m[1]}:{m[2]} {m[3]} {m[5]}", "%I:%M %p %b %d %Y") + dt.timedelta(hours=ZONE[m[4]])
        J = tracks.storm_json(sid, name, at=f"{t + dt.timedelta(hours=1):%Y%m%d%H}", texts={"fst": f"{A}fstadv.{n:03d}.shtml", "pub": f"{A}public.{n:03d}.shtml"},
                              cone_kmz=f"https://www.nhc.noaa.gov/gis/forecast/archive/{sid.upper()}_{n:03d}adv_CONE.kmz")
        J["at"] = recon.Z(t); (out / f"{n:03d}.json").write_text(json.dumps(J, separators=(",", ":"))); last = t
        idx.append({"n": n, "t": J["at"], "time": J["adv"]["time"], "mph": J["adv"]["mph"]}); print(n, t, sorted(J["tracks"]), {k: len(v["m"]) for k, v in J["ens"].items()}, "best", len(J["best"]), "cone", len(J.get("cone") or []), flush=True)
    R = recon.storm(sid, name, last, hours=int((idx[-1]["t"] - idx[0]["t"]) / 60) + 24, most=20)
    if R: (out / "recon.json").write_text(json.dumps(R, separators=(",", ":"))); print("flights", [(f["ac"], f["ms"], len(f["d"]), len(f["drops"])) for f in R["flights"]], "fixes", len(R["fixes"]))
    (out / "index.json").write_text(json.dumps({"id": sid, "name": name, "adv": idx, "recon": bool(R)}, separators=(",", ":")))
    return out

if __name__ == "__main__": build(sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]], pathlib.Path(__file__).resolve().parent.parent / "site" / "replay")
