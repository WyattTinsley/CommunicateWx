"""Check the search landing pages and the home screen app files.
1) This branch's pages (served locally): no script errors, manifest + icons load, screenshots in the log.
2) Every models.html#... link on those pages, opened on the LIVE site: does that model/region/map exist and draw?"""
import subprocess, sys, time, os, json, re, glob, threading, functools, http.server, base64, io, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright", "pillow"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
from PIL import Image

os.makedirs("site/data", exist_ok=True)
if not os.path.exists("site/data/manifest.json"):
    json.dump({"models": [], "generated": "local test"}, open("site/data/manifest.json", "w"))
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), functools.partial(http.server.SimpleHTTPRequestHandler, directory="site"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
LOC = "http://127.0.0.1:8765/"
GUIDES = ["weather-model-maps.html", "aigfs-maps.html", "gfs-vs-euro.html", "euro-model-maps.html", "snowfall-forecast-maps.html", "hrrr-maps.html"]

def shot(pg, name, full=False):
    b = pg.screenshot(full_page=full); im = Image.open(io.BytesIO(b)).convert("RGB"); im.thumbnail((900, 1600))
    bio = io.BytesIO(); im.save(bio, "JPEG", quality=70); d = base64.b64encode(bio.getvalue()).decode()
    for i in range(0, len(d), 2000):          # short lines: one huge line blocks the log pipe
        print(f"IMGC {name} {i//2000:04d} {d[i:i+2000]}"); time.sleep(.01)

links = set()
for g in GUIDES:
    links |= set(re.findall(r'href="models\.html#([^"]+)"', open("site/" + g).read()))

with sync_playwright() as p:
    b = p.chromium.launch()
    # 1) local pages
    for g in GUIDES + ["index.html"]:
        pg = b.new_page(viewport={"width": 1280, "height": 900}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
        pg.goto(LOC + g, wait_until="domcontentloaded"); time.sleep(3)
        r = pg.evaluate("""(()=>({title:document.title,h1:(document.querySelector('h1')||{}).textContent,manifest:!!document.querySelector('link[rel=manifest]'),
            header:!!document.querySelector('header.top'),links:document.querySelectorAll('.guide-links a').length,getapp:(document.getElementById('getapp')||{}).hidden}))()""")
        print("PAGE", g, json.dumps(r), "errors:", errs[:3])
        if g == "index.html": pg.evaluate("document.querySelector('footer.homefoot').scrollIntoView()"); time.sleep(.5); shot(pg, "index-foot")
        if g in ("aigfs-maps.html", "index.html"): shot(pg, g)
        pg.close()
    pg = b.new_page()
    for f in ("manifest.webmanifest", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "sw.js", "offline.html", "sitemap.xml", "robots.txt"):
        r = pg.request.get(LOC + f); print("FILE", f, r.status, r.headers.get("content-type"), len(r.body()))
    # phone view of Home (install box shows for iPhone)
    ctx = b.new_context(**p.devices["iPhone 13"]); q = ctx.new_page(); q.goto(LOC + "index.html", wait_until="domcontentloaded"); time.sleep(3)
    print("IPHONE getapp hidden:", q.evaluate("(document.getElementById('getapp')||{}).hidden"), "| text:", q.evaluate("(document.querySelector('#getapp p')||{}).textContent"))
    q.evaluate("document.getElementById('getapp').scrollIntoView()"); time.sleep(.5); shot(q, "iphone-getapp"); ctx.close()
    # 2) live deep links
    import r2route; lc = b.new_context(viewport={"width": 1400, "height": 900}); r2route.attach(lc)   # maps + server list from storage
    for L in sorted(links):
        q = lc.new_page(); errs = []
        q.on("pageerror", lambda e: errs.append(str(e)[:150]))
        q.goto("https://communicatewx.com/models.html#" + L, wait_until="domcontentloaded"); time.sleep(10)
        r = q.evaluate("""(()=>{const c=document.querySelector('canvas.mapcv');let drawn=false;
          if(c&&c.width>50){const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;for(let i=0;i<d.length;i+=4000)if(d[i+3]>0){drawn=true;break}}
          return {drawn,hash:location.hash,lab:((document.querySelector('.hr')||{}).textContent||'').trim(),cap:((document.querySelector('.meta')||{}).textContent||'').slice(0,80)}})()""")
        want = L.split("/")[:3]; got = r["hash"].lstrip("#").split("/")[:3]
        print("LINK", "ok " if (r["drawn"] and want == got) else "BAD", L, "->", r["hash"], "|", r["lab"][:30], "|", r["cap"], errs[:2])
        q.close()
    b.close()
srv.shutdown()
