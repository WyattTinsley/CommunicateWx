"""US radar for the site: NOAA's MRMS mosaic (every NEXRAD, 1 km, a new scan every 2 minutes) turned into small tiles.

watcher.py starts this next to the model maps and starts it again if it stops. For every scan it writes one file,
R2 radar/{YYYYmmdd-HHMMSS}.pk, then the list radar/index.json that the page reads (site/smooth.js draws it):

  {"v": 1, "at": seconds, "s": [[scan time, file name, [length of each part]], ...]}      oldest first
  part 0      how fast the rain moves: a PNG, red = east, green = south, (value - 128) / 30 grid cells per minute,
              one pixel per STEP grid cells
  part 1 on   the tiles as gray WebP, level by level (LEVELS), west to east then north to south; length 0 = nothing there

A tile is TW x TH cells plus PAD on every side (so the page can slide it without seams), gray = (dBZ + 10) * 3.5. Under it
is the same area at a quarter of the size: white where NOAA says snow reaches the ground, black where it says rain.

If this stops, the list goes stale and the page goes back to the Iowa State radar by itself.
Try it without R2:  RADAR_OUT=/tmp/x RADAR_ONCE=1 python server/radar.py
"""
import datetime as dt, gzip, io, json, os, pathlib, re, signal, struct, time, traceback
import numpy as np, requests
from PIL import Image
from scipy import ndimage as nd

Image.MAX_IMAGE_PIXELS = None
SRC = "https://noaa-mrms-pds.s3.amazonaws.com/"
REFL, FLAG = "SeamlessHSR_00.00", "PrecipFlag_00.00"      # reflectivity near the ground, and what is falling there
NX, NY = 7000, 3500                                       # 0.01 degree cells, north-west corner 55N 130W
TW, TH, PAD = 1000, 700, 24
LEVELS = [(4, 1752, 876, 1, 1), (2, TW, TH, 4, 3), (1, TW, TH, 7, 5)]     # cells averaged, tile size, columns, rows
KEEP = 200 * 60                                           # seconds of scans kept: the page's longest loop is 3 hours
STEP, SPAN = 64, 600                                      # motion: grid spacing in cells, and seconds between the two scans compared
OUT = os.environ.get("RADAR_OUT")                         # write to this folder instead of R2 (tests)
ONCE = os.environ.get("RADAR_ONCE") == "1"
PREFIX = os.environ.get("CWX_PREFIX", "") + "radar/"
BUCKET = os.environ.get("R2_BUCKET", "wyattsweather")
WEB = requests.Session()


def log(*a): print(dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S"), "radar:", *a, flush=True)


# ------------------------------------------------------------------ storage
_s3 = None
def s3():
    global _s3
    if _s3 is None:
        import boto3
        from botocore.config import Config
        _s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                           aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto",
                           config=Config(connect_timeout=10, read_timeout=30, retries={"max_attempts": 3}))
    return _s3

def put(name, body, ctype, cache):
    if OUT: (pathlib.Path(OUT) / name).write_bytes(body); return
    s3().put_object(Bucket=BUCKET, Key=PREFIX + name, Body=body, ContentType=ctype, CacheControl=cache)

def saved():
    """The scans already online, so a restart carries on where it stopped. Files the list doesn't name are deleted."""
    if OUT:
        p = pathlib.Path(OUT); p.mkdir(parents=True, exist_ok=True); f = p / "index.json"
        return json.loads(f.read_text())["s"] if f.exists() else []
    try: S = json.loads(s3().get_object(Bucket=BUCKET, Key=PREFIX + "index.json")["Body"].read())["s"]
    except s3().exceptions.NoSuchKey: S = []
    have = {x[1] for x in S}
    for page in s3().get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=PREFIX):
        for o in page.get("Contents", []):
            n = o["Key"][len(PREFIX):]
            if n.endswith(".pk") and n[:-3] not in have: drop(n[:-3])
    return S

def drop(name):
    if OUT: (pathlib.Path(OUT) / f"{name}.pk").unlink(missing_ok=True)
    else: s3().delete_object(Bucket=BUCKET, Key=f"{PREFIX}{name}.pk")


# ------------------------------------------------------------------ NOAA's files
def scans(product, since, area="CONUS"):
    """{time: key} of a product's scans newer than `since`."""
    out = {}
    for day in {dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%Y%m%d") for x in (since, time.time())}:
        pre = f"{area}/{product}/{day}/"; mark = dt.datetime.fromtimestamp(since, dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
        r = WEB.get(SRC, params={"list-type": 2, "prefix": pre, "start-after": f"{pre}MRMS_{product}_{mark}"}, timeout=20); r.raise_for_status()
        for k, a, b in re.findall(r"<Key>([^<]+_(\d{8})-(\d{6})\.grib2\.gz)</Key>", r.text):
            out[int(dt.datetime.strptime(a + b, "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc).timestamp())] = k
    return out

def read(key, size=(NX, NY)):
    """One MRMS file as (whole numbers, reference, scale): value = (reference + number * 2^E) / 10^D. MRMS packs its grid as
    a PNG inside the GRIB file; opening that directly takes a quarter of the memory of a full GRIB decode."""
    r = WEB.get(SRC + key, timeout=40); r.raise_for_status(); b = gzip.decompress(r.content)
    if b[:4] != b"GRIB": raise ValueError("not a GRIB file")
    p = 16; ref = e = d = None
    while b[p:p + 4] != b"7777":
        n, sec = struct.unpack(">IB", b[p:p + 5])
        if sec == 3 and struct.unpack(">II", b[p + 30:p + 38]) != size: raise ValueError("the grid changed size")
        if sec == 5:
            if struct.unpack(">H", b[p + 9:p + 11])[0] != 41: raise ValueError("not packed as PNG any more")
            ref = struct.unpack(">f", b[p + 11:p + 15])[0]; e, d = [(-1 if x & 0x8000 else 1) * (x & 0x7FFF) for x in struct.unpack(">HH", b[p + 15:p + 19])]
        if sec == 7: a = np.asarray(Image.open(io.BytesIO(b[p + 5:p + n])))
        p += n
    return a, ref, e, d

def lut(ref, e, d): return (ref + np.arange(65536, dtype="f8") * 2.0 ** e) / 10.0 ** d

def refl(key):
    """Reflectivity as bytes, (dBZ + 10) * 3.5, with specks of fewer than 6 cells (about 2 square miles) removed."""
    a, *s = read(key); g = np.clip((lut(*s) + 10) * 3.5, 0, 255).astype("u1")[a]
    lab, n = nd.label(g > 42, structure=np.ones((3, 3)))
    if n: small = np.bincount(lab.ravel()) < 6; small[0] = False; g[small[lab]] = 0
    return g

def snow(key):
    """0 to 255 at a quarter of the grid: snow or not. Places with nothing falling take their nearest neighbour's answer."""
    a, *s = read(key); v = np.rint(np.clip(lut(*s), -999, 999)).astype("i2")[a[2::4, 2::4]]
    if not (v > 0).any(): return np.zeros(v.shape, "u1")
    y, x = nd.distance_transform_edt(v <= 0, return_distances=False, return_indices=True)
    return np.clip(nd.gaussian_filter((v[y, x] == 3).astype("f4"), 1.5) * 255, 0, 255).astype("u1")


# ------------------------------------------------------------------ how the rain moves
def small(g): return g.reshape(g.shape[0] // 2, 2, g.shape[1] // 2, 2).mean((1, 3), dtype="f4").astype("u1")

def motion(a, b, sec):
    """East and south speed (cells a minute) every STEP cells, by sliding pieces of the older picture over the newer one.
    Each radar only refreshes about every 5 minutes, so scans 2 minutes apart look mostly still; 10 minutes apart works."""
    W = 128; H = W // 2; st = STEP // 2; R = 22                                  # half-size pixels; R = the fastest that is believed
    pa, pb = (np.pad(nd.gaussian_filter(x.astype("f4"), 1.5), H) for x in (a, b))
    ny, nx = -(-a.shape[0] // st), -(-a.shape[1] // st); win = np.outer(np.hanning(W), np.hanning(W)).astype("f4")
    mv = np.zeros((ny, nx, 2), "f4"); wt = np.zeros((ny, nx), "f4"); jobs = []
    for i in range(ny):
        for j in range(nx):
            y, x = i * st + st // 2, j * st + st // 2; p, q = pa[y:y + W, x:x + W], pb[y:y + W, x:x + W]
            if p.shape == (W, W) and (p[::4, ::4] > 42).mean() > .02 and (q[::4, ::4] > 42).mean() > .02: jobs.append((i, j, y, x))
    for k in range(0, len(jobs), 32):
        J = jobs[k:k + 32]; P, Q = (np.stack([z[y:y + W, x:x + W] for _, _, y, x in J]) for z in (pa, pb))
        P, Q = ((z - z.mean((1, 2), keepdims=True)) * win for z in (P, Q))
        c = np.fft.irfft2(np.conj(np.fft.rfft2(P)) * np.fft.rfft2(Q), s=(W, W)) / (np.sqrt((P * P).sum((1, 2)) * (Q * Q).sum((1, 2))) + 1e-3)[:, None, None]
        c = np.fft.fftshift(c, (1, 2))[:, H - R - 1:H + R + 2, H - R - 1:H + R + 2]
        for (i, j, _, _), z in zip(J, c):
            y, x = np.unravel_index(z[1:-1, 1:-1].argmax(), (2 * R + 1, 2 * R + 1)); y += 1; x += 1; top = z[y, x]
            if top < .3: continue
            f = lambda l, r: .5 * (l - r) / min(l - 2 * top + r, -1e-6)
            mv[i, j] = x - R - 1 + f(z[y, x - 1], z[y, x + 1]), y - R - 1 + f(z[y - 1, x], z[y + 1, x]); wt[i, j] = top ** 2
    if not wt.any(): return mv
    # pieces that disagree with everything around them are bad matches; then smooth, filling the gaps from the neighbours
    near = nd.gaussian_filter(wt, 2) + 1e-9; avg = np.dstack([nd.gaussian_filter(mv[..., k] * wt, 2) / near for k in (0, 1)])
    wt = wt * (np.hypot(*(mv - avg).transpose(2, 0, 1)) < 5); s = nd.gaussian_filter(wt, 1.3); wide = nd.gaussian_filter(wt, 6)
    out = np.dstack([(nd.gaussian_filter(mv[..., k] * wt, 1.3) + .02 * nd.gaussian_filter(mv[..., k] * wt, 6)) / (s + .02 * wide + 1e-6) for k in (0, 1)])
    return out * 2 / (sec / 60)


# ------------------------------------------------------------------ one scan -> one file
def png(m):
    a = np.clip(np.rint(128 + m * 30), 0, 255).astype("u1"); o = io.BytesIO(); Image.fromarray(np.dstack([a, np.zeros(a.shape[:2], "u1")])).save(o, "PNG"); return o.getvalue()

def shrink(a, k):
    """Every k x k cells as one: half average, half strongest, so a small heavy storm still shows on the whole-country map."""
    h, w = a.shape[0] // k, a.shape[1] // k; b = a[:h * k, :w * k].reshape(h, k, w, k); return ((b.mean((1, 3)) + b.max((1, 3))) / 2).astype("u1")

def tiles(g, sn):
    out = []
    for k, w, h, cols, rows in LEVELS:
        a = shrink(g, k) if k > 1 else g; m = sn if k == 1 else np.asarray(Image.fromarray(sn).resize((sn.shape[1] // k, sn.shape[0] // k), Image.BOX))
        W, H, q = w + 2 * PAD, h + 2 * PAD, PAD // 4
        a = np.pad(a, ((PAD, rows * h + PAD - a.shape[0]), (PAD, cols * w + PAD - a.shape[1])))
        m = np.pad(m, ((q, rows * h // 4 + q - m.shape[0]), (q, cols * w // 4 + q - m.shape[1])), mode="edge")
        for r in range(rows):
            for c in range(cols):
                t = a[r * h:r * h + H, c * w:c * w + W]
                if k < 4 and t.max() <= 42: out.append(b""); continue                 # nothing over 2 dBZ. The whole-country tile is always there.
                z = np.zeros((H + H // 4, W), "u1"); z[:H] = t; z[H:, :W // 4] = m[r * h // 4:r * h // 4 + H // 4, c * w // 4:c * w // 4 + W // 4]; z[H:, W // 4:] = z[H:, W // 4 - 1:W // 4]
                o = io.BytesIO(); Image.fromarray(z).save(o, "WEBP", quality=82, method=2); out.append(o.getvalue())
    return out

_small = {}                                               # half-size copies of the last scans, for the motion
def make(t, R, F):
    t0 = time.time(); g = refl(R[t]); _small[t] = small(g)
    before = min((x for x in R if x < t - 240), key=lambda x: abs(t - x - SPAN), default=None)
    if before is None or t - before > 2 * SPAN: mv = np.zeros((-(-NY // STEP), -(-NX // STEP), 2))
    else:
        if before not in _small: _small[before] = small(refl(R[before]))
        mv = motion(_small[before], _small[t], t - before)
    for x in sorted(_small)[:-14]: del _small[x]
    fl = min(F, key=lambda x: abs(x - t), default=None)
    sn = snow(F[fl]) if fl is not None and abs(fl - t) < 1200 else np.zeros((NY // 4, NX // 4), "u1")
    parts = [png(mv)] + tiles(g, sn); name = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    put(name + ".pk", b"".join(parts), "application/octet-stream", "public, max-age=86400, immutable")
    log(name, f"{sum(map(len, parts)) / 1e3:.0f} KB in {time.time() - t0:.1f} s, online {time.time() - t:.0f} s after the scan")
    return [t, name, [len(p) for p in parts]]


def step(S):
    """Look for new scans and draw them, newest first. Returns True if anything was drawn."""
    now = time.time(); R = scans(REFL, now - KEEP - 900); F = scans(FLAG, now - KEEP - 900); have = {x[0] for x in S}
    # after a stop: the newest scans, then one about every 6 minutes further back (all the loops need)
    want = [t for t in R if t not in have and t > now - KEEP and (t > now - 600 or (t % 360 < 120 and not any(abs(t - x) < 180 for x in have)))]
    did = False
    for t in sorted(want, reverse=True)[:1 if S else 3]:
        try: S.append(make(t, R, F)); did = True
        except Exception as e: log("scan failed", t, type(e).__name__, str(e)[:200]); traceback.print_exc()
    old = [x for x in S if x[0] < now - KEEP]; S[:] = sorted(x for x in S if x[0] >= now - KEEP)
    if did or old:
        put("index.json", json.dumps({"v": 1, "at": int(time.time()), "s": S}, separators=(",", ":")).encode(), "application/json", "no-store")
        for x in old: drop(x[1])
    return did

def main():
    S = saved(); log(len(S), "scans online")
    while True:
        did = False; signal.alarm(300)                    # a pass takes seconds; if one hangs, end here and let watcher.py start afresh
        try: did = step(S)
        except Exception as e: log("error", type(e).__name__, str(e)[:200])
        if ONCE and not did: return
        time.sleep(1 if did else 15)

if __name__ == "__main__": main()
