"""Open the live Models page for every model and a few regions in a real browser; report blank maps, errors and empty menus."""
import subprocess, sys, json, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
B = "https://communicatewx.com"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1400, "height": 900})
    pg.goto(f"{B}/models.html", wait_until="networkidle"); time.sleep(3)
    ids = pg.evaluate("loadManifest().then(M=>M.models.filter(m=>m.hp||m.pack).map(m=>({id:m.id,tag:m.tag,merged:!!m.alt,base:m.base})))")
    print("models", json.dumps(ids))
    for m in ids:
        for reg, prm in (("conus", "qpf_tot"), ("s_va", "t2m"), ("midatl", "ptype"), ("s_va", "qpf_tot"), ("midatl", "snow_tot")):
            q = b.new_page(viewport={"width": 1400, "height": 900}); errs = []
            q.on("pageerror", lambda e: errs.append(str(e)[:150]))
            q.goto(f"{B}/models.html#classic/{m['id']}/{reg}/{prm}", wait_until="domcontentloaded"); time.sleep(9)
            r = q.evaluate("""(()=>{const c=document.querySelector('canvas');let drawn=false;
              if(c&&c.width>50){const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;for(let i=0;i<d.length;i+=4000)if(d[i+3]>0){drawn=true;break}}
              const lab=(document.querySelector('.hr')||{}).textContent||'';const cap=(document.querySelector('.meta')||{}).textContent||'';
              return {drawn,lab,cap:cap.slice(0,90),prods:document.querySelectorAll('.side.prod button').length,hash:location.hash}})()""")
            bad = (not r["drawn"]) or "undefined" in r["lab"] or "Invalid" in r["cap"] or r["prods"] == 0 or errs
            print("BAD " if bad else "ok  ", m["id"], reg, prm, "->", r["hash"], r["lab"].strip()[:40], "|", r["cap"][:70], "| prods", r["prods"], errs[:2])
            q.close()
    b.close()
