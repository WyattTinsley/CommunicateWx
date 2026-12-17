"""Test the radar Share menu from this branch's own files (served locally) in a real browser:
shared links open the right view, and Download image / Save loop as GIF give real pictures with the credit bar.
Pictures land in probe-out/ (uploaded as the workflow's artifact)."""
import subprocess, sys, time, os, json, threading, functools, http.server
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright", "pillow"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
from PIL import Image

os.makedirs("probe-out", exist_ok=True)
# the pages wait for data/manifest.json, which only a site build writes: give the local copy a stand-in
os.makedirs("site/data", exist_ok=True)
if not os.path.exists("site/data/manifest.json"):
    json.dump({"models": [], "generated": "local test"}, open("site/data/manifest.json", "w"))
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory="site")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8765/radar.html"

CASES = [("ptype", "#radar/PTYPE/AKQ/39.50,-90.00,5", "Rain / Snow / Ice"),
         ("mosaic", "#radar/MOSAIC/AKQ/38.00,-95.00,4.5", "mosaic"),
         ("single", "#radar/N0B/LOT/41.60,-88.08,7.5", "KLOT")]

def info(path):
    im = Image.open(path); n = getattr(im, "n_frames", 1); im.seek(0); rgb = im.convert("RGB")
    W, Hh = rgb.size; cols = len(set(rgb.resize((200, 140)).getdata()))
    return f"{W}x{Hh} frames={n} colours~{cols} bytes={os.path.getsize(path)}"

with sync_playwright() as p:
    b = p.chromium.launch()
    for name, hsh, expect in CASES:
        ctx = b.new_context(viewport={"width": 1280, "height": 800}, accept_downloads=True)
        pg = ctx.new_page(); errs = []; fails = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:200]))
        pg.on("requestfailed", lambda r: fails.append(r.url[:90]))
        pg.goto(B + hsh, wait_until="domcontentloaded"); time.sleep(14)
        st = pg.evaluate("""(()=>({hash:location.hash,title:(document.querySelector('.rs-site')||{}).textContent,
              when:(document.querySelector('.rs-when')||{}).textContent,items:[...document.querySelectorAll('.rs-smenu .mi')].map(b=>b.textContent)}))()""")
        print(f"\n== {name}: {json.dumps(st)}")
        print("   opened right view:", expect.lower() in (st["title"] or "").lower() or name == "single" and "KLOT" in (st["title"] or ""))
        pg.screenshot(path=f"probe-out/{name}-page.png")
        for label, ext in (("Download image", "png"), ("Save loop as GIF", "gif")):
            try:
                pg.click(".rs-shb"); time.sleep(.5)
                with pg.expect_download(timeout=120000) as dl:
                    pg.click(f".rs-smenu .mi:has-text('{label}')")
                out = f"probe-out/{name}.{ext}"; dl.value.save_as(out)
                print(f"   {label}: ok {dl.value.suggested_filename} {info(out)}")
            except Exception as e:
                print(f"   {label}: FAILED {str(e)[:200]}")
        # copy link text = the address bar
        print("   link:", pg.evaluate("location.href"))
        # small JPEG copies in the log (base64) so the pictures can be checked without downloading the artifact
        import base64, io
        for f in (f"probe-out/{name}.png", f"probe-out/{name}.gif"):
            if not os.path.exists(f): continue
            im = Image.open(f); n = getattr(im, "n_frames", 1)
            for k in sorted({0, n - 1}):
                im.seek(k); fr = im.convert("RGB"); fr.thumbnail((900, 900))
                bio = io.BytesIO(); fr.save(bio, "JPEG", quality=72)
                print(f"IMG {os.path.basename(f)}-{k} " + base64.b64encode(bio.getvalue()).decode())
        print("   errors:", [e for e in errs if "communicatewx.com/live" not in e and "cloudflareinsights" not in e and "ERR_FAILED" not in e and "404" not in e][:6])
        print("   failed requests:", len(fails), fails[:6])
        ctx.close()
    b.close()
srv.shutdown()
