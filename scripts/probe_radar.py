"""Open the live radar page in a real browser and save screenshots of each product (after the site deploys)."""
import subprocess, sys, time, os
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
os.makedirs("probe-out", exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, hh, tag in ((1400, 850, "desk"), (390, 844, "phone")):
        pg = b.new_page(viewport={"width": w, "height": hh}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:200])); pg.on("console", lambda m: m.type == "error" and errs.append("console: " + m.text[:200]))
        pg.goto("https://communicatewx.com/radar.html?v=" + str(int(time.time())), wait_until="networkidle"); time.sleep(8)
        pg.screenshot(path=f"probe-out/{tag}-refl.png"); print(tag, "refl", pg.inner_text(".rs-site"), "|", pg.inner_text(".rs-when"), errs)
        if tag == "desk":
            for i, name in ((2, "vel"), (3, "srv"), (4, "mosaic"), (5, "hrrr")):
                pg.click(f".rs-prods button:nth-child({i})"); time.sleep(8); pg.screenshot(path=f"probe-out/desk-{name}.png"); print(name, pg.inner_text(".rs-when"), errs[-2:])
            pg.click(".rs-prods button:nth-child(1)"); time.sleep(3)
            pg.evaluate("_rmap.setView([37.05,-76.6],9)"); time.sleep(6); pg.screenshot(path="probe-out/desk-zoom.png")
    b.close()
