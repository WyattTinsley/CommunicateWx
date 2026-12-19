"""Check IEM MRMS precipitation tile layers: which names answer, and whether no-rain pixels are transparent."""
import io, requests
from PIL import Image
B = "https://mesonet.agron.iastate.edu"
for base in ("cache/tile.py/1.0.0", "c/tile.py/1.0.0"):
    for lay in ("q2-p24h-900913", "q2-p48h-900913", "q2-p72h-900913", "q2-p24h", "q2-n1p-900913"):
        for z, x, y in ((4, 3, 6), (5, 8, 12), (6, 17, 24)):
            u = f"{B}/{base}/{lay}/{z}/{x}/{y}.png"
            try:
                r = requests.get(u, timeout=30)
                info = ""
                if r.ok and r.content[:4] == b"\x89PNG":
                    im = Image.open(io.BytesIO(r.content)).convert("RGBA"); px = im.getdata()
                    tr = sum(1 for p in px if p[3] == 0); cols = {}
                    for p in px:
                        if p[3]: cols[p[:3]] = cols.get(p[:3], 0) + 1
                    top = sorted(cols.items(), key=lambda kv: -kv[1])[:6]
                    info = f"mode={Image.open(io.BytesIO(r.content)).mode} transparent={tr}/{len(px)} top={top}"
                print(r.status_code, r.headers.get("content-type"), len(r.content), u, info, flush=True)
            except Exception as e: print("ERR", u, e)
for p in ("json/tms.py", "data/gis/images/4326/mrms/p24h.png", "data/gis/images/4326/mrms/p72h.png"):
    r = requests.get(f"{B}/{p}", timeout=30); print(r.status_code, p, r.headers.get("content-type"), r.text[:600] if "json" in (r.headers.get("content-type") or "") else len(r.content))
