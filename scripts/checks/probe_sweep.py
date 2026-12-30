"""Whole-site sweep in a real browser: every page (desktop/phone, light/dark), every model map, every meteogram chart."""
import subprocess, sys, json, time, re, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
B = "https://communicatewx.com"; PART = os.environ.get("PART", "all")
BAD = re.compile(r"\b(null|undefined|NaN|Invalid Date|\[object Object\])\b")
fails = collections.Counter(); issues = []
def note(where, what): issues.append(f"{where}: {what}"); print("ISSUE", where, "::", what, flush=True)
def mk(b, w=1400, h=900, mode="expert", theme="light", phone="off"):
    ctx = b.new_context(viewport={"width": w, "height": h})
    import r2route; r2route.attach(ctx)
    ctx.add_init_script(f"try{{localStorage.setItem('cwxMode','{mode}');localStorage.setItem('theme','{theme}');localStorage.setItem('cwxPhone','{phone}')}}catch(e){{}}")
    pg = ctx.new_page(); pg._errs = []
    pg.on("pageerror", lambda e: pg._errs.append("JS: " + str(e)[:200]))
    pg.on("console", lambda m: m.type == "error" and pg._errs.append("console: " + m.text[:200]))
    def resp(r):
        if r.status >= 400: fails[f"{r.status} {re.sub(r'[?#].*', '', r.url)[:120]}"] += 1
    pg.on("response", resp)
    pg.on("requestfailed", lambda r: fails[f"FAILED {re.sub(r'[?#].*', '', r.url)[:120]} {r.failure}"] .__class__ and fails.update([f"FAILED {re.sub(r'[?#].*', '', r.url)[:120]}"]))
    return ctx, pg
def check(pg, where):
    t = pg.evaluate("document.body.innerText")
    for m in set(BAD.findall(t)):
        i = t.find(m); note(where, f"text shows '{m}': ...{t[max(0,i-60):i+30]!r}")
    ov = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
    if ov > 4: note(where, f"page wider than screen by {ov}px")
    for e in pg._errs: note(where, e)
    pg._errs.clear()
with sync_playwright() as p:
    b = p.chromium.launch()
    if PART in ("all", "pages"):
        pages = ["index.html", "forecast.html#ap=KLFI", "forecast.html#ap=KORD", "forecast.html#ap=KDEN", "forecast.html#ap=PANC", "forecast.html#ap=PHNL",
                 "radar.html", "radar.html#sat", "learn.html", "mjo.html", "mjo.html#Teleconnections", "about.html", "outlooks.html", "outlooks.html#rain", "tropical.html", "enso.html", "teleconnections.html", "models.html", "meteograms.html"]
        for w, h, phone in ((1400, 900, "off"), (390, 844, "auto")):
            for theme in ("light", "dark"):
                for mode in ("simple", "expert"):
                    if theme == "dark" and mode == "simple": continue
                    ctx, pg = mk(b, w, h, mode, theme, phone)
                    for u in pages:
                        try: pg.goto(f"{B}/{u}", wait_until="domcontentloaded", timeout=45000); time.sleep(7); check(pg, f"[{w} {theme} {mode}] {u}")
                        except Exception as e: note(u, "load failed " + str(e)[:120])
                    ctx.close()
        # radar products
        ctx, pg = mk(b); pg.goto(f"{B}/radar.html", wait_until="domcontentloaded"); time.sleep(6)
        for i in range(len(pg.query_selector_all(".rs-prods button"))):
            bs = pg.query_selector_all(".rs-prods button")
            if i >= len(bs): break
            name = bs[i].inner_text(); bs[i].click(); time.sleep(6); check(pg, f"radar product {name}")
            if not pg.query_selector_all(".rs-radar img, .rs-radar canvas"): note(f"radar {name}", "no radar tiles on the map")
        ctx.close()
    if PART in ("all", "models"):
        ctx, pg = mk(b); pg.goto(f"{B}/models.html#classic/gfs", wait_until="networkidle", timeout=60000); time.sleep(3)
        M = pg.evaluate("loadManifest().then(M=>M.models.map(m=>({id:m.id,params:m.params.map(p=>({id:p.id,r:Object.keys(p.regions||{})}))})))")
        for m in M:
            for prm in m["params"]:
                regs = [r for r in ("conus", "s_va", "midatl", "na", "nh") if r in prm["r"]][:2] or prm["r"][:1]
                if not regs: note(f"models {m['id']}/{prm['id']}", "map has no regions at all"); continue
                for r in regs:
                    pg.evaluate(f"location.hash='{m['id']}/{r}/{prm['id']}'"); 
                    ok = False
                    for _ in range(16):
                        time.sleep(.5)
                        ok = pg.evaluate("(()=>{const c=document.querySelector('.vstage canvas,canvas');if(!c||c.width<50)return false;const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;for(let i=3;i<d.length;i+=4003)if(d[i]>0)return true;return false})()")
                        if ok: break
                    got = pg.evaluate("location.hash")
                    if got.strip("#") != f"{m['id']}/{r}/{prm['id']}": note(f"models {m['id']}/{r}/{prm['id']}", f"page switched to {got}")
                    if not ok: note(f"models {m['id']}/{r}/{prm['id']}", "map stayed blank")
                    check(pg, f"models {m['id']}/{r}/{prm['id']}")
            print("done model", m["id"], flush=True)
        ctx.close()
    if PART in ("all", "meteo"):
        ctx, pg = mk(b); pg.goto(f"{B}/meteograms.html", wait_until="networkidle", timeout=60000); time.sleep(3)
        MM = pg.evaluate("loadManifest().then(M=>M.models.filter(m=>(m.meteo&&m.meteo.length)||m.ensmeteo).map(m=>({id:m.id,ens:!!m.ens})))")
        charts = pg.evaluate("CHARTS.map(c=>c[0])"); echarts = pg.evaluate("EFLAT.map(c=>c[0])")
        for m in MM:
            for ap in ("KLFI", "KDEN"):
                for c in (echarts if m["ens"] else charts):
                    pg.evaluate(f"location.hash='{m['id']}/{ap}/{c}'"); time.sleep(3.2)
                    w = f"meteo {m['id']}/{ap}/{c}"
                    has = pg.evaluate("!!document.querySelector('.mwrap svg, .editorial svg, svg.mchart')")
                    txt = pg.evaluate("(document.querySelector('.stage, .mstage, main')||document.body).innerText")
                    if not has: note(w, "no chart drawn: " + txt[:160].replace("\n", " | "))
                    if re.search(r"No (ensemble )?data|failed|error", txt, re.I): note(w, "message: " + re.search(r".{0,60}(No (ensemble )?data|failed|error).{0,80}", txt, re.I|re.S).group(0).replace("\n", " "))
                    check(pg, w)
            print("done meteo", m["id"], flush=True)
        ctx.close()
    b.close()
print("\n==== FAILED REQUESTS ====")
for k, v in fails.most_common(60): print(f"{v:4d}  {k}")
print(f"\n==== {len(issues)} ISSUES ====")
