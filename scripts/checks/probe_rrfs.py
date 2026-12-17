"""Open the live RRFS maps (and HRRR for comparison) in a real browser: errors, what's shown, small screenshots in the log."""
import subprocess, sys, time, json, base64, io
sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright", "pillow", "requests"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
from PIL import Image
import requests
man = requests.get("https://communicatewx.com/data/manifest.json", params={"t": time.time()}, timeout=30).json()
for m in man.get("models", []):
    if m["id"] in ("rrfs", "hrrr"):
        print("MANIFEST", m["id"], json.dumps({k: m.get(k) for k in ("tag", "run", "nh", "all_n", "hp", "pack", "base", "sig", "v")}), "regions:", list((m.get("regions") or {}).keys())[:8] if isinstance(m.get("regions"), dict) else type(m.get("regions")).__name__,
              "params:", [p.get("id") for p in (m.get("params") or [])][:12])
def shot(pg, name):
    im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB"); im.thumbnail((900, 900)); bio = io.BytesIO(); im.save(bio, "JPEG", quality=70)
    d = base64.b64encode(bio.getvalue()).decode()
    for i in range(0, len(d), 2000): print(f"IMGC {name} {i//2000:04d} {d[i:i+2000]}"); time.sleep(.01)
with sync_playwright() as p:
    b = p.chromium.launch()
    for h in ("rrfs", "rrfs/conus/refc", "rrfs/conus/t2m", "hrrr/conus/refc"):
        pg = b.new_page(viewport={"width": 1400, "height": 900}); errs = []; bad = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: m.type in ("error", "warning") and errs.append(m.type + ": " + m.text[:160]))
        pg.on("response", lambda r: r.status >= 400 and bad.append(f"{r.status} {r.url[:110]}"))
        pg.goto("https://communicatewx.com/models.html#" + h, wait_until="domcontentloaded"); time.sleep(12)
        r = pg.evaluate("""(()=>({hash:location.hash,lab:((document.querySelector('.hr')||{}).textContent||'').trim(),status:((document.querySelector('.ldg')||{}).textContent||''),
           cap:((document.querySelector('.meta')||{}).textContent||'').slice(0,140),cv:(()=>{const c=document.querySelector('canvas.mapcv');return c?[c.width,c.height]:null})()}))()""")
        print("PAGE", h, json.dumps(r)); print("  errors:", errs[:6]); print("  http errors:", bad[:8])
        shot(pg, h.replace("/", "_")); pg.close()
    b.close()
