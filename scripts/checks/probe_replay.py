"""Builds the hurricane replay on GitHub (it needs ftp.nhc.noaa.gov) and prints it packed, to be saved in site/replay/."""
import base64, io, os, pathlib, sys, tarfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import replay
out = replay.build("al092026", "Isaias", [5, 7, 9, 11, 12, 13], "probe-out")
b = io.BytesIO()
with tarfile.open(fileobj=b, mode="w:xz") as t: t.add(out, arcname=out.name)
s = base64.b64encode(b.getvalue()).decode(); print("packed", len(s))
for i in range(0, len(s), 4000): print("PACK", s[i:i + 4000])
