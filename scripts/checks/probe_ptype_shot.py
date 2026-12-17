# Screenshots of the Rain / Snow / Ice radar from the site files in this checkout (served locally),
# so the layer can be looked at before GitHub Pages publishes it. Pictures go to probe-out/.
import subprocess, sys, os, time, json, threading, functools, http.server
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright

os.makedirs("probe-out", exist_ok=True)
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory="site")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

VIEWS = [("conus", [38.5, -96], 4, "light-roads"), ("lakes", [43.5, -84], 6, "light-roads"),
         ("northeast", [42.5, -74], 6, "light-roads"), ("south", [32.5, -90], 6, "light-roads"),
         ("plains", [40, -100], 6, "dark-roads"), ("close", [42.9, -78.8], 8, "light-roads")]
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, c, z, bm in VIEWS:
        ctx = b.new_context(viewport={"width": 1400, "height": 900})
        st = json.dumps({"site": "KBUF", "prod": "PTYPE", "op": 1, "bm": bm, "warn": False, "n": 12, "speed": 1, "center": c, "zoom": z})
        ctx.add_init_script(f"try{{localStorage.setItem('radarScope',{json.dumps(st)});localStorage.setItem('cwxMode','expert')}}catch(e){{}}")
        pg = ctx.new_page(); errs = []; bad = []
        pg.on("pageerror", lambda e: errs.append("JS: " + str(e)[:200]))
        pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:200]))
        pg.on("response", lambda r: r.status >= 400 and bad.append(f"{r.status} {r.url[:130]}"))
        pg.goto("http://127.0.0.1:8765/radar.html#radar", wait_until="domcontentloaded", timeout=60000)
        time.sleep(25)
        # how many canvases on the shown frame have coloured pixels
        info = pg.evaluate("""()=>{const L=[...document.querySelectorAll('.rs-radar')];let out=[];for(const l of L){const cs=[...l.querySelectorAll('canvas')];let lit=0;
          for(const c of cs){try{const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;for(let i=3;i<d.length;i+=4)if(d[i]>0){lit++;break}}catch(e){}}
          out.push([getComputedStyle(l).opacity,cs.length,lit])}return out}""")
        print(f"== {name} z{z} {bm}: layers [opacity, tiles, tiles with echoes] {info}")
        print("   key:", pg.evaluate("document.querySelector('.rs-key, .rkey, [class*=key]')?.innerText?.slice(0,120)"))
        for e in errs[:8]: print("   ", e)
        for e in sorted(set(bad))[:10]: print("   HTTP", e)
        pg.screenshot(path=f"probe-out/ptype-{name}.png")
        ctx.close()
    b.close()
