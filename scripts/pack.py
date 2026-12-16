"""Frame bundles ("packs"): every forecast hour of one model/region/product in one file, so the site costs
one upload per map instead of one per hour.

Layout (little endian):  b"WWP1"  uint16 count  then count x (uint16 hour, uint32 offset, uint32 length)  then the WebP bytes.
The browser reads the index with one small Range request and then each hour's bytes with another."""
import json, struct
from pathlib import Path

MAGIC = b"WWP1"

def write_pack(frames, dest):
    """frames: list of (hour, path to .webp). Returns bytes written (0 if nothing to pack)."""
    frames = [(h, Path(p)) for h, p in sorted(frames) if Path(p).exists()]
    if not frames: return 0
    blobs = [p.read_bytes() for _, p in frames]
    off = len(MAGIC) + 2 + 10 * len(frames)
    head = bytearray(MAGIC + struct.pack("<H", len(frames)))
    for (h, _), b in zip(frames, blobs):
        head += struct.pack("<HII", h, off, len(b)); off += len(b)
    dest = Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as fh:
        fh.write(head)
        for b in blobs: fh.write(b)
    return off

def read_index(path):
    d = Path(path).read_bytes()
    assert d[:4] == MAGIC
    n = struct.unpack("<H", d[4:6])[0]
    return [struct.unpack("<HII", d[6 + 10 * i:16 + 10 * i]) for i in range(n)], d

def hours_in(entry):
    hs = set()
    for p in entry.get("params", []):
        for h in p["regions"].values(): hs.update(h)
    return hs

def decide(entry, old, all_hours):
    """Publish this build's entry, or keep the one already live? Keeps uploads to about two per model run."""
    n, total = len(hours_in(entry)), len(all_hours)
    if not n: return False
    if not old or not old.get("pack"): return True                       # nothing bundled live yet
    if old.get("sig") != entry.get("sig"): return True                   # redrawn in a new style or with new regions
    complete = n >= total
    if old.get("run") != entry["run"]:
        return complete or n >= 0.4 * total                              # a new run goes live once 40% of it is drawn
    on = old.get("nh", 0)
    if n <= on: return False                                             # nothing new
    return complete or n - on >= 24

def build(entry, frames_root, out_root):
    """Write one pack per (region, product). Returns count."""
    mid, k = entry["id"], 0
    for p in entry["params"]:
        for reg, hrs in p["regions"].items():
            d = Path(frames_root) / mid / reg / p["id"]
            if write_pack([(h, d / f"{h:03d}.webp") for h in hrs], Path(out_root) / mid / reg / f"{p['id']}.pk"): k += 1
    return k
