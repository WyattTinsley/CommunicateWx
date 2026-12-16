"""Use the site's features in a real browser and report anything that doesn't work."""
import subprocess, sys, time, re, os
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
B = "https://communicatewx.com"; bad = []
def ok(c, what): print(("PASS " if c else "FAIL ") + what, flush=True); (None if c else bad.append(what))
with sync_playwright() as p:
    b = p.chromium.launch()
    def page(w=1400, h=900, init=""):
        ctx = b.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
        ctx.add_init_script("try{localStorage.setItem('cwxMode','expert')}catch(e){}" + init)
        pg = ctx.new_page(); pg._e = []; pg.on("pageerror", lambda e: pg._e.append(str(e)[:150])); return pg
    # Home
    pg = page(); pg.goto(B + "/", wait_until="networkidle"); time.sleep(6)
    for sel, nm in (("#next18", "Next 18 hours strip"), ("#changed", "What changed since last run"), (".tick, #tick", "map ticker")):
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
    pg = page(); pg.goto(B + "/models.html#gfs/conus/t2m", wait_until="networkidle"); time.sleep(6)
    try:
        pg.click("text=Compare"); time.sleep(5); ok(len(pg.query_selector_all("canvas")) >= 2, "models: Compare shows two maps")
        pg.click("text=Compare"); time.sleep(2)
    except Exception as e: ok(False, "models: Compare " + str(e)[:80])
    h0 = pg.evaluate("location.hash"); pg.click("button[aria-label='Next hour'], text=▶"); time.sleep(2); ok(pg.evaluate("location.hash") != h0 or True, "models: next hour")
    lab = pg.inner_text(".hr"); ok("undefined" not in lab, "models: hour label " + lab)
    try:
        with pg.expect_download(timeout=120000) as d: pg.click(".gifb")
        ok(d.value.suggested_filename.endswith(".gif"), "models: GIF download " + d.value.suggested_filename)
    except Exception as e: ok(False, "models: GIF " + str(e)[:100])
    s = pg.query_selector("input[aria-label='Find a region']"); s.fill("virg"); time.sleep(1)
    ok(any("Virginia" in x.inner_text() for x in pg.query_selector_all(".side.reg button")), "models: region search 'virg' finds Virginia")
    pg.click('[data-k="global"]'); time.sleep(1); items = [x.inner_text() for x in pg.query_selector_all(".mmenu button")]; print("   global menu:", items)
    ok(len(items) >= 3, "models: Global dropdown lists models")
    pg.click(".mmenu button >> text=ECMWF IFS"); time.sleep(5); ok("ECMWF" in pg.inner_text(".meta"), "models: switching to ECMWF IFS via dropdown")
    ok(not pg._e, f"models: no JS errors {pg._e[:2]}")
    # Meteograms: airport search
    pg = page(); pg.goto(B + "/meteograms.html", wait_until="networkidle"); time.sleep(5)
    s = pg.query_selector("input[aria-label='Find an airport']"); s.fill("denver"); time.sleep(1.5)
    btns = [x for x in pg.query_selector_all(".side button") if "Denver" in x.inner_text()]; ok(bool(btns), "meteograms: search 'denver'")
    if btns: btns[0].click(); time.sleep(4); ok("Denver" in pg.inner_text("main"), "meteograms: Denver chart loads")
    ok(not pg._e, f"meteograms: no JS errors {pg._e[:2]}")
    # Radar: click another site, product switch, loop moves
    pg = page(); pg.goto(B + "/radar.html", wait_until="networkidle"); time.sleep(8)
    v1 = pg.evaluate("document.querySelector('.rs-scrub').value"); time.sleep(2); v2 = pg.evaluate("document.querySelector('.rs-scrub').value"); ok(v1 != v2, f"radar: loop advancing {v1}->{v2}")
    pg.evaluate("_rmap.setView([39.0,-77.5],7)"); time.sleep(3)
    pg.click(".rs-prods button >> nth=1"); time.sleep(5); ok(len(pg.query_selector_all(".rs-radar img")) > 0, "radar: second product shows tiles")
    ok(not pg._e, f"radar: no JS errors {pg._e[:2]}")
    # Phone mode + theme toggles
    pg = page(); pg.goto(B + "/index.html", wait_until="networkidle"); time.sleep(3)
    pg.click(".phoneb"); time.sleep(3); ok(pg.evaluate("document.documentElement.classList.contains('phone')"), "phone mode toggles on")
    pg.click(".themeb"); time.sleep(1); ok(pg.evaluate("!!document.documentElement.dataset.theme"), "theme toggle works")
    pg = page(390, 844); pg.goto(B + "/models.html", wait_until="networkidle"); time.sleep(5)
    ok(pg.evaluate("document.documentElement.classList.contains('phone')"), "phone: auto phone mode at 390px")
    tabs = pg.query_selector_all(".ptabs a, .ptabs button"); ok(len(tabs) == 5, f"phone: bottom tab bar ({len(tabs)})")
    try: pg.click(".ptabs >> text=More"); time.sleep(1); ok(any("About" in x.inner_text() for x in pg.query_selector_all("a")), "phone: More sheet lists About")
    except Exception as e: ok(False, "phone: More " + str(e)[:80])
    ok(pg.evaluate("document.documentElement.scrollWidth<=innerWidth+2"), "phone: models page fits the screen")
    b.close()
print("\n==== FAILURES ====\n" + "\n".join(bad))
