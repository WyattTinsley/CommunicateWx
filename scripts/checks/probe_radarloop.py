"""Does the radar loop actually play? Watch the scrubber for 30 s on several products and report frame loading."""
import subprocess, sys, time, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    for h in ("", "#radar/MOSAIC", "#radar/PTYPE"):
        for prod in (["N0B", "MOSAIC", "PTYPE"] if not h else []) or [None]:
            ctx = b.new_context(viewport={"width": 1400, "height": 900}); pg = ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
            if prod: ctx.add_init_script("try{localStorage.setItem('radarScope',JSON.stringify({site:'AKQ',prod:'%s'}))}catch(e){}" % prod)
            pg.goto("https://communicatewx.com/radar.html", wait_until="domcontentloaded"); t0 = time.time(); seen = []
            for k in range(30):
                time.sleep(1)
                seen.append(pg.evaluate("+document.querySelector('.rs-scrub').value"))
            st = pg.evaluate("""(()=>({max:+document.querySelector('.rs-scrub').max,load:document.querySelector('.rs-load').textContent,
                  play:document.querySelector('.rs-play').textContent,when:document.querySelector('.rs-when').textContent,
                  layers:[...document.querySelectorAll('.rs-radar')].length,
                  imgs:[...document.querySelectorAll('.rs-radar')].map(c=>c.querySelectorAll('img,canvas').length)}))()""")
            print("PROD", prod, "scrub values over 30 s:", seen, json.dumps(st), "distinct:", len(set(seen)), "errors:", errs[:3])
            ctx.close()
        break
    b.close()
