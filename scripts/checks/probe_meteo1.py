"""Open specific meteogram charts and print what the chart area says, plus errors."""
import subprocess, sys, time, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
import r2route
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1400, "height": 900}); r2route.attach(ctx)
    for hsh in ("gfs/KLFI/dmr_t2m", "ifs/KDEN/dmr_qpf6", "aigfs/KLFI/dmr_t2m", "aifs/KLFI/glance", "aifs/KDEN/glance", "aifs/KLFI/dmr_snowt", "aifs/KLFI/temp"):
        pg = ctx.new_page(); errs = []; bad = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:300] + " @ " + (e.stack or "")[:300].replace("\n", " ")))
        pg.on("response", lambda r: r.status >= 400 and bad.append(f"{r.status} {r.url[:120]}"))
        pg.goto("https://communicatewx.com/meteograms.html#" + hsh, wait_until="domcontentloaded"); time.sleep(10)
        info = pg.evaluate("""(async()=>{const M=await loadManifest();const id=location.hash.slice(1).split('/')[0];const m=M.models.find(x=>x.id===id)||{};
            return {mruns:m.mruns,base:m.base,mbase:m.mbase,tag:m.tag,nh:m.nh,meteo:(m.meteo||[]).length,src:m.src}})()""")
        txt = pg.evaluate("(document.querySelector('.mstage, .stage')||document.body).innerText")
        print("CHART", hsh, "| svg:", pg.evaluate("document.querySelectorAll('main svg').length"), "|", json.dumps(info))
        print("  TEXT:", txt[:500].replace("\n", " | ")); print("  ERR:", errs[:3]); print("  HTTP:", bad[:5]); pg.close()
    b.close()
