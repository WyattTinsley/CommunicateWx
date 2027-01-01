"""The picture a shared map link shows (X, Facebook, iMessage), 1200 x 630, in the look of the interactive map: drawn from the same numbers
(grids.py), colours (models.color_keys) and borders (site/mapgeo). draw(map id, {numbers: file bytes}, keys, title, line under it) -> WebP bytes."""
import functools, io, json, math, os, struct, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import grids

W, H, BAR = 1200, 630, 92
HERE = os.path.dirname(os.path.abspath(__file__))
WEST, EAST = -132, -62
merc = lambda la: np.arctanh(np.sin(np.radians(la)))
K = (W - 1) / math.radians(EAST - WEST); TOP = float(merc(38.4)) + (H - BAR) / 2 / K
xy = lambda lo, la: ((np.radians(lo) - math.radians(WEST)) * K, BAR + (TOP - merc(la)) * K)

def read(b):
    """(values, west, north, step east, step south, precipitation types or None) of one file of numbers."""
    w, h, west, north, dx, dy, off, st, typed = struct.unpack_from("<2H6fB", b, 4); z = np.frombuffer(zlib.decompress(b[36:]), "u1"); n = w * h
    v = np.cumsum((z[:n].astype("u2") << 8 | z[n:2 * n]).reshape(h, w), axis=1, dtype="u2")
    return np.where(v == 65535, np.nan, v * st + off).astype("f4"), west, north, dx, dy, z[2 * n:].reshape(h, w) if typed else None

def spot(G):
    """Where every dot of the picture sits in the numbers."""
    a, west, north, dx, dy, _ = G
    lo = WEST + np.degrees(np.arange(W) / K); la = np.degrees(np.arcsin(np.tanh(TOP - np.arange(H - BAR) / K)))
    return np.meshgrid((lo - west) / dx, (north - la) / dy)

def value(G):
    a = G[0]; x, y = spot(G); inside = (x >= 0) & (y >= 0) & (x <= a.shape[1] - 1) & (y <= a.shape[0] - 1)
    i = np.clip(x.astype(int), 0, a.shape[1] - 2); j = np.clip(y.astype(int), 0, a.shape[0] - 2); u = x - i; t = y - j
    v = (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - t) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * t
    return np.where(inside, v, np.nan)

@functools.lru_cache(None)
def shapes(k):
    out = []
    for l in json.load(open(os.path.join(HERE, "..", "site", "mapgeo", "base.json")))[k]:
        p = np.cumsum(np.array(l, float).reshape(-1, 2), axis=0) / 1000; x, y = xy(p[:, 0], np.clip(p[:, 1], -80, 84)); out.append(list(zip(x.tolist(), y.tolist())))
    return out

@functools.lru_cache(None)
def base():
    """The land under the colours and the borders on top of them, the same in every picture."""
    big = lambda p: [(a * 2, b * 2) for a, b in p]; im = Image.new("RGB", (W * 2, H * 2), "#cfdce8"); top = Image.new("RGBA", im.size, "#3c485800"); d = ImageDraw.Draw(im); e = ImageDraw.Draw(top)
    for p in shapes("land"): d.polygon(big(p), fill="#fbfbf9")
    for p in shapes("lakes"): d.polygon(big(p), fill="#cfdce8")
    for k, w in (("states", 2), ("coast", 3)):
        for p in shapes(k): e.line(big(p), fill="#3c4858", width=w)
    return im.resize((W, H), Image.LANCZOS), top.resize((W, H), Image.LANCZOS)

@functools.lru_cache(None)
def font(size):
    try: import proof_card; return proof_card.font("BarlowCondensed-700", size)
    except Exception: import matplotlib; return ImageFont.truetype(os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf"), int(size * .72))

def colour(key, v, only=None):
    """RGBA of every value: the map's own bands; under a rain or snow scale nothing is drawn."""
    B = [k for k in key if only is None or k[3] == only]; lv = [k[0] for k in B]; n = np.searchsorted(lv, np.nan_to_num(v, nan=-1e9), side="right") - 1
    if lv[0] <= 0 or lv[0] >= 200: n = np.maximum(n, 0)
    C = np.array([[int(k[2][i:i + 2], 16) for i in (1, 3, 5)] + [255] for k in B] + [[0] * 4], "u1")
    return np.where((np.isnan(v) | (n < 0))[..., None], C[-1], C[np.where(n < 0, 0, n)])

def draw(pid, files, keys, title, under):
    names = grids.names(pid); G = [read(files[n]) for n in names]; v = value(G[0]); key = keys.get(pid + "@bc") or keys[pid]
    if len(G) > 1: v = np.hypot(v, value(G[1]))
    if G[0][5] is not None:
        t = 1 + np.argmax([np.nan_to_num(value(((G[0][5] == n).astype("f4"), *G[0][1:]))) for n in (1, 2, 3, 4)], axis=0)       # whichever type weighs most there
        c = colour(key, v, "rain")
        for n, k in ((2, "snow"), (3, "sleet"), (4, "frzr")): c = np.where((t == n)[..., None], colour(key, v, k), c)
    else: c = colour(key, v)
    im, lines = base(); im = im.copy(); c[..., 3] = (c[..., 3] * .85).astype("u1"); c = Image.fromarray(c, "RGBA"); im.paste(c, (0, BAR), c); im.paste(lines, (0, 0), lines)
    d = ImageDraw.Draw(im); d.rectangle((0, 0, W, BAR), fill="#0a1b30"); size = 50
    while d.textlength(title, font=font(size)) > 800: size -= 2
    d.text((30, 4 + (50 - size) // 2), title, font=font(size), fill="#ffffff"); d.text((31, 61), under, font=font(21), fill="#f2b230"); d.text((W - 30, 46), "communicatewx.com", font=font(34), fill="#f2b230", anchor="rm")
    b = io.BytesIO(); im.save(b, "WEBP", quality=84); return b.getvalue()
