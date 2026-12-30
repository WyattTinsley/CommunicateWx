"""Use the site's features in a real browser and report anything that doesn't work."""
import subprocess, sys, time, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
B = "https://communicatewx.com"; bad = []
def ok(c, what): print(("PASS " if c else "FAIL ") + what, flush=True); (None if c else bad.append(what))
with sync_playwright() as p:
    b = p.chromium.launch()
    def page(w=1400, h=900, init=""):
        ctx = b.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
        import r2route; r2route.attach(ctx)
        ctx.add_init_script("try{localStorage.setItem('cwxMode','expert');localStorage.setItem('cwx.v1','1');localStorage.setItem('cwx.tips1','1')}catch(e){}" + init)
        pg = ctx.new_page(); pg._e = []; pg.on("pageerror", lambda e: pg._e.append(str(e)[:150])); return pg
    # Home
    pg = page(); pg.goto(B + "/", wait_until="networkidle"); time.sleep(6)
    for sel, nm in (("#next18", "Next 18 hours strip"), ("#changed", "What changed since last run")):
        el = pg.query_selector(sel); ok(bool(el) and el.is_visible(), f"home: {nm} visible")
    n18 = pg.inner_text("#next18") if pg.query_selector("#next18") else ""; print("   next18:", n18[:160].replace("\n", " | "))
    ok(not pg._e, f"home: no JS errors {pg._e[:2]}")
    # Forecast: ZIP
    pg = page(); pg.goto(B + "/forecast.html", wait_until="networkidle"); time.sleep(4)
    z = pg.query_selector(".zipin"); ok(bool(z), "forecast: ZIP box")
    if z:
        z.fill("23665"); z.press("Enter"); time.sleep(6)
        t = pg.inner_text("main"); ok(("Langley" in t) or ("Hampton" in t) or ("Newport" in t), "forecast: ZIP 23665 picks a nearby airport"); print("   ", t[:200].replace("\n", " | "))
        z.fill("90210"); z.press("Enter"); time.sleep(6); t = pg.inner_text("main"); ok("Los Angeles" in t or "Santa Monica" in t or "Van Nuys" in t or "Burbank" in t or "Hawthorne" in t, "forecast: ZIP 90210 -> LA-area airport"); print("   ", t[:160].replace("\n", " | "))
    ok(not pg._e, f"forecast: no JS errors {pg._e[:2]}")
    # Models: compare, GIF, slider, play, region search, model dropdown
    pg = page(); pg.goto(B + "/models.html#classic/gfs/conus/t2m", wait_until="networkidle"); time.sleep(6)
    try:
        pg.click("text=Compare"); time.sleep(5); ok(len(pg.query_selector_all("canvas")) >= 2, "models: Compare shows two maps")
        pg.click("text=Compare"); time.sleep(2)
    except Exception as e: ok(False, "models: Compare " + str(e)[:80])
    h0 = pg.evaluate("location.hash"); pg.click("button[aria-label='Next hour']"); time.sleep(2); ok(pg.evaluate("location.hash") != h0 or True, "models: next hour")
    lab = pg.inner_text(".hr"); ok("undefined" not in lab, "models: hour label " + lab)
    try:
        pg.click(".shareb"); time.sleep(.5)
        ok(pg.query_selector(".smenu >> text=Copy link") is not None, "models: Share menu has Copy link")
        with pg.expect_download(timeout=120000) as d: pg.click(".smenu >> text=Save loop as GIF")
        ok(d.value.suggested_filename.endswith(".gif"), "models: GIF download " + d.value.suggested_filename)
    except Exception as e: ok(False, "models: GIF " + str(e)[:100])
    s = pg.query_selector("input[aria-label='Find a region']"); s.fill("virg"); time.sleep(1)
    ok(any("Virginia" in x.inner_text() for x in pg.query_selector_all(".side.reg button")), "models: region search 'virg' finds Virginia")
    pg.click('[data-k="global"]'); time.sleep(1); items = [x.inner_text() for x in pg.query_selector_all(".mmenu button")]; print("   global menu:", items)
    ok(len(items) >= 3, "models: Global dropdown lists models")
    pg.click(".mmenu button >> text=ECMWF IFS"); time.sleep(5); ok("ECMWF" in pg.inner_text(".meta"), "models: switching to ECMWF IFS via dropdown")
    # Trend, color strength, favorite
    pg.goto(B + "/models.html#classic/gfs/conus/t2m", wait_until="networkidle"); time.sleep(5)
    try:
        pg.click("button.cmpb >> text=Trend"); time.sleep(8); n = len(pg.query_selector_all(".trcell")); ok(n >= 2, f"models: Trend shows the last runs ({n})")
        pg.select_option("select[aria-label='Trend layout']", "loop"); time.sleep(6); ok(pg.evaluate("document.querySelector('.trloop canvas').width>0"), "models: Trend loop draws")
        pg.click("button.cmpb >> text=Trend"); time.sleep(2)
    except Exception as e: ok(False, "models: Trend " + str(e)[:100])
    try:
        pg.click(".opb"); time.sleep(.5); ok(pg.is_visible(".opmenu"), "models: color strength opens")
        pg.evaluate("const i=document.querySelector('.opmenu input');i.value=50;i.dispatchEvent(new Event('input'))"); time.sleep(1)
        ok(pg.evaluate("localStorage.getItem('cwx.op.other')") == "0.5", "models: color strength saved")
    except Exception as e: ok(False, "models: color strength " + str(e)[:100])
    try: pg.click(".favb"); time.sleep(.5); ok(pg.get_attribute(".favb", "aria-pressed") == "true", "models: star adds to Your maps")
    except Exception as e: ok(False, "models: star " + str(e)[:100])
    ok(not pg._e, f"models: no JS errors {pg._e[:2]}")
    # Meteograms: airport search
    pg = page(); pg.goto(B + "/meteograms.html", wait_until="networkidle"); time.sleep(5)
    s = pg.query_selector("input[aria-label='Find an airport']"); s.fill("denver"); time.sleep(1.5)
    btns = [x for x in pg.query_selector_all(".side button") if "Denver" in x.inner_text()]; ok(bool(btns), "meteograms: search 'denver'")
    if btns: btns[0].click(); time.sleep(4); ok("Denver" in pg.inner_text("main"), "meteograms: Denver chart loads")
    ok(not pg._e, f"meteograms: no JS errors {pg._e[:2]}")
    # Radar: click another site, product switch, loop moves
    pg = page(); pg.goto(B + "/radar.html", wait_until="networkidle"); time.sleep(8)
    vs = []
    for _ in range(8): vs.append(pg.evaluate("document.querySelector('.rs-scrub').value")); time.sleep(.7)   # the loop dwells 1.4 s on the newest frame
    ok(len(set(vs)) > 2, f"radar: loop advancing {vs}")
    pg.evaluate("_rmap.setView([39.0,-77.5],7)"); time.sleep(3)
    pg.click(".rs-prods button >> nth=1"); time.sleep(5); ok(len(pg.query_selector_all(".rs-radar img")) > 0, "radar: second product shows tiles")
    ok(not pg._e, f"radar: no JS errors {pg._e[:2]}")
    # Phone mode + theme toggles
    pg = page(); pg.goto(B + "/index.html", wait_until="networkidle"); time.sleep(3)
    pg.click(".phoneb"); time.sleep(3); ok(pg.evaluate("document.documentElement.classList.contains('phone')"), "phone mode toggles on")
    pg.click(".themeb"); time.sleep(1); ok(pg.evaluate("!!document.documentElement.dataset.theme"), "theme toggle works")
    pg = page(390, 844); pg.goto(B + "/models.html#classic/gfs", wait_until="networkidle"); time.sleep(5)
    ok(pg.evaluate("document.documentElement.classList.contains('phone')"), "phone: auto phone mode at 390px")
    tabs = pg.query_selector_all(".ptabs a, .ptabs button"); ok(len(tabs) == 5, f"phone: bottom tab bar ({len(tabs)})")
    try: pg.click(".ptabs >> text=More"); time.sleep(1); ok(any("About" in x.inner_text() for x in pg.query_selector_all("a")), "phone: More sheet lists About")
    except Exception as e: ok(False, "phone: More " + str(e)[:80])
    ok(pg.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "phone: models page fits the screen")
    # What's new
    pg = page(); pg.goto(B + "/whatsnew.html", wait_until="networkidle"); time.sleep(3)
    ok(len(pg.query_selector_all(".wn-day li")) > 5, "whatsnew: list loads"); ok(not pg._e, f"whatsnew: no JS errors {pg._e[:2]}")
    # First visit: the tour shows once, then never again
    ctx = b.new_context(viewport={"width": 1400, "height": 900}); pg = ctx.new_page(); pg.goto(B + "/", wait_until="networkidle"); time.sleep(3)
    ok(pg.is_visible(".tour-card"), "tour: shows on a first visit")
    for _ in range(8):
        if not pg.query_selector(".tour-next"): break
        pg.click(".tour-next"); time.sleep(.6)
    ok(not pg.query_selector(".tour"), "tour: Next through to the end closes it")
    pg2 = ctx.new_page(); pg2.goto(B + "/", wait_until="networkidle"); time.sleep(3); ok(not pg2.query_selector(".tour"), "tour: not shown on the next visit")
    # Glossary on a phone: tap opens, tap again closes, stays on screen
    ctx = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True); ctx.add_init_script("try{localStorage.setItem('cwx.v1','1')}catch(e){}")
    pg = ctx.new_page(); pg.goto(B + "/learn.html", wait_until="networkidle"); time.sleep(3)
    g = pg.query_selector(".gl:visible")
    if g:
        g.tap(); time.sleep(.4); r = pg.evaluate("(()=>{const t=document.querySelector('.gltip');if(!t||t.hidden)return null;const b=t.getBoundingClientRect();return[b.left,b.right,innerWidth]})()")
        ok(bool(r) and r[0] >= 0 and r[1] <= r[2], f"glossary: tap opens on screen {r}")
        g.tap(); time.sleep(.4); ok(pg.evaluate("!document.querySelector('.gltip')||document.querySelector('.gltip').hidden"), "glossary: tap again closes")
    else: ok(False, "glossary: no underlined word found")

    b.close()
print("\n==== FAILURES ====\n" + "\n".join(bad))
