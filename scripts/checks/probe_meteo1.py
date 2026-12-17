"""Open specific meteogram charts and print what the chart area says, plus errors."""
import subprocess, sys, time, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
import r2route
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1400, "height": 900}); r2route.attach(ctx)
    for hsh in ("gfs/KLFI/dmr_t2m",):
        pg = ctx.new_page(); errs = []; bad = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:300] + " @ " + (e.stack or "")[:300].replace("\n", " ")))
        pg.on("response", lambda r: r.status >= 400 and bad.append(f"{r.status} {r.url[:120]}"))
        pg.on("console", lambda m: m.type in ("error", "warning") and errs.append("console " + m.type + ": " + m.text[:400]))
        pg.goto("https://communicatewx.com/meteograms.html#" + hsh, wait_until="domcontentloaded"); time.sleep(35)
        info = pg.evaluate("""(async()=>{const M=await loadManifest();const id=location.hash.slice(1).split('/')[0];const m=M.models.find(x=>x.id===id)||{};
            return {mruns:m.mruns,base:m.base,mbase:m.mbase,tag:m.tag,nh:m.nh,meteo:(m.meteo||[]).length,src:m.src}})()""")
        txt = pg.evaluate("(document.querySelector('.mstage, .stage')||document.body).innerText")
        for t in ("2026121700", "2026121618", "2026121612", "2026121606"):
            r = pg.evaluate("""async(u)=>{const t0=performance.now();const c=new AbortController();setTimeout(()=>c.abort(),20000);
                try{const r=await fetch(u,{signal:c.signal});const b=await r.text();return [r.status,b.length,Math.round(performance.now()-t0),b.slice(0,60)]}catch(e){return ['ERR',String(e),Math.round(performance.now()-t0)]}}""",
                f"https://maps.communicatewx.com/srv/meteo/gfs/{t}/VA.json")
            print("  FETCH", t, r)
        print("CHART", hsh, "| svg:", pg.evaluate("document.querySelectorAll('main svg').length"), "|", json.dumps(info))
        try: print("  DOM:", pg.evaluate("(document.querySelector('.mstage, .stage, main')||document.body).innerHTML.length"), pg.evaluate("[...document.querySelectorAll('main *')].filter(e=>e.children.length===0).slice(-8).map(e=>e.tagName+':'+(e.textContent||'').slice(0,40)).join(' / ')"))
        except Exception as e: print("  DOM err", e)
        print("  TEXT:", txt[:500].replace("\n", " | ")); print("  ERR:", errs[:3]); print("  HTTP:", bad[:5]); pg.close()
    b.close()
