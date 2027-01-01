"""Frame bundles ("packs"): every forecast hour of one model/region/product in one file, so the site costs
one upload per map instead of one per hour.

Layout (little endian):  b"WWP1"  uint16 count  then count x (uint16 hour, uint32 offset, uint32 length)  then the WebP bytes.
The browser reads the index with one small Range request and then each hour's bytes with another."""
import json, struct
from pathlib import Path

MAGIC = b"WWP1"

# ----------------------------------------------------------------------------- hour packs (live runs)
# One file per model, run and forecast hour holding every (region, product) frame of that hour, plus one small
# index per run:  {"run", "tag", "sig", "keys": ["region/product", ...], "h": {"6": ["006-1a2b3c", [len, len, ...]]}}
# Lengths line up with "keys" (0 = frame missing) and the frames sit in that order, so an offset is the sum of the
# lengths before it. Keys are only ever appended within a run, so older hours keep their alignment.
# A finished hour is uploaded once and never changes (its file name carries a short hash), so it can be cached forever.
import hashlib
import grids

def frames_by_hour(entry, frames_root):
    out = {}
    for p in entry["params"]:
        for reg, hrs in p["regions"].items():
            for h in hrs:
                out.setdefault(h, {})[f"{reg}/{p['id']}"] = Path(frames_root) / entry["id"] / reg / p["id"] / f"{h:03d}.webp"
    for r in ("grid", "gridnh"):                                              # numbers for the Interactive map (grids.py)
        for g, hrs in entry.get(r, {}).items():
            for h in hrs: out.setdefault(h, {})[f"{r}/{g}"] = Path(frames_root) / entry["id"] / r / g / f"{h:03d}.webp"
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
    keys = index["keys"]
    entry.pop("grid", None); entry.pop("gridnh", None)                        # the page finds these in the index
    has = [n for n, k in (("nh", "gridnh/"), ("mem", "grid/x_snow_mem"), ("own", "grid/x_lows")) if any(x.startswith(k) for x in keys)]
    if has: entry["has"] = has                                                # what the Interactive map can show of it besides the US maps
    have = {}
    for hs, (name, lens) in index["h"].items():
        for i, n in enumerate(lens):
            if n: have.setdefault(keys[i], []).append(int(hs))
    got = grids.maps_in(have, entry["params"])
    for k, hours in have.items():                                             # finished pictures, while there still are any (models.PICTURES)
        reg, pid = k.split("/", 1)
        if not reg.startswith("grid"): got.setdefault(pid, {})[reg] = sorted(hours)
    params = [dict(p, regions=got[p["id"]]) for p in entry["params"] if p["id"] in got]
    known = {p["id"] for p in params}
    entry["params"] = params
    return known
