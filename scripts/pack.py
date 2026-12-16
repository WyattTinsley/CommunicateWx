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

# ----------------------------------------------------------------------------- hour packs (live runs)
# One file per model, run and forecast hour holding every (region, product) frame of that hour, plus one small
# index per run:  {"run", "tag", "sig", "keys": ["region/product", ...], "h": {"6": ["006-1a2b3c", [len, len, ...]]}}
# Lengths line up with "keys" (0 = frame missing) and the frames sit in that order, so an offset is the sum of the
# lengths before it. Keys are only ever appended within a run, so older hours keep their alignment.
# A finished hour is uploaded once and never changes (its file name carries a short hash), so it can be cached forever.
import hashlib

def frames_by_hour(entry, frames_root):
    out = {}
    for p in entry["params"]:
        for reg, hrs in p["regions"].items():
            for h in hrs:
                out.setdefault(h, {})[f"{reg}/{p['id']}"] = Path(frames_root) / entry["id"] / reg / p["id"] / f"{h:03d}.webp"
    return out

def build_hour_packs(entry, frames_root, out_root, tag, prev=None):
    """Write the hours that are new (or gained frames) since `prev` (the live index, or None). Returns (index, written hours)."""
    replaced = []                                                             # pack files no longer used: deleted from R2 later (deletes are free)
    if prev and prev.get("sig") != entry.get("sig"):                         # restyled: rebuild every hour
        replaced = [v[0] for v in prev.get("h", {}).values()]; prev = None
    keys = list(prev["keys"]) if prev else []; H = {k: v for k, v in (prev or {}).get("h", {}).items()}
    kpos = {k: i for i, k in enumerate(keys)}
    written = []
    for h, items in sorted(frames_by_hour(entry, frames_root).items()):
        items = {k: p for k, p in items.items() if p.exists()}
        if not items: continue
        old = H.get(str(h))
        if old:
            have = {keys[i] for i, n in enumerate(old[1]) if n}
            if set(items) <= have: continue                                   # already live with every frame
            for i, n in enumerate(old[1]):                                    # keep frames that were live but are not on disk now
                if n and keys[i] not in items: break
            else: old = None
            if old: continue                                                  # cannot rebuild without losing frames; leave it
        for k in sorted(items):
            if k not in kpos: kpos[k] = len(keys); keys.append(k)
        lens, blobs = [], []
        for k in keys:
            b = items[k].read_bytes() if k in items else b""
            lens.append(len(b)); blobs.append(b)
        name = f"{h:03d}-" + hashlib.md5((tag + entry.get("sig", "") + ",".join(map(str, lens))).encode()).hexdigest()[:8]
        dest = Path(out_root) / "h" / entry["id"] / tag / f"{name}.pk"; dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "wb") as fh:
            for b in blobs: fh.write(b)
        if old and old[0] != name: replaced.append(old[0])
        H[str(h)] = [name, lens]; written.append(h)
    index = {"run": entry["run"], "tag": tag, "sig": entry.get("sig", ""), "keys": keys, "h": H}
    live = {v[0] for v in H.values()}
    return index, written, [n for n in replaced if n not in live]

def regions_from_index(entry, index):
    """Rebuild each product's {region: [hours]} from what is actually live in the index."""
    keys = index["keys"]; got = {}
    for hs, (name, lens) in index["h"].items():
        for i, n in enumerate(lens):
            if n:
                reg, pid = keys[i].split("/", 1); got.setdefault(pid, {}).setdefault(reg, []).append(int(hs))
    params = []
    for p in entry["params"]:
        rr = {reg: sorted(h) for reg, h in got.get(p["id"], {}).items()}
        if rr: params.append(dict(p, regions=rr))
    known = {p["id"] for p in params}
    entry["params"] = params
    return known
