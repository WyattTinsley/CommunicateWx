"""This branch's pages with live data, in a real browser: the ones that use Iowa's data site. Pictures go to probe-out/."""
import os, re, subprocess, sys, mimetypes, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(line_buffering=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True); subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, capture_output=True)
from playwright.sync_api import sync_playwright
import r2read, r2route
SITE = pathlib.Path("site"); OUT = pathlib.Path("probe-out"); OUT.mkdir(exist_ok=True)
def local(route, req):
    f = re.sub(r"[?#].*", "", req.url).split("communicatewx.com/", 1)[1] or "index.html"
    p = SITE / f
    if p.is_file(): return route.fulfill(body=p.read_bytes(), headers={"content-type": mimetypes.guess_type(f)[0] or "application/octet-stream"})
    if f == "data/manifest.json": b = r2read.get_bytes("site/manifest.json"); return route.fulfill(body=b, headers={"content-type": "application/json"})
    route.continue_()
JOBS = [("radar", "radar.html", 1400, None), ("radar-near", "radar.html#r=BUF", 1400, None), ("race", "race.html", 1400, None), ("phone", "phone.html", 390, None), ("phone-radar", "phone.html", 390, "radar"), ("obs", "obs.html", 1400, None), ("forecast", "forecast.html#ap=KBUF", 1400, None), ("sounding", "models.html", 1400, None)]
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, u, w, tab in JOBS:
        c = b.new_context(viewport={"width": w, "height": 900}, service_workers="block", timezone_id="America/New_York"); r2route.attach(c); c.route(re.compile(r"^https://communicatewx\.com/"), local)
        g = c.new_page(); got = {}; err = []
        g.on("response", lambda r: "iem.weather.im" in r.url and got.__setitem__(str(r.status), got.get(str(r.status), 0) + 1) or (r.status >= 400 and err.append(f"{r.status} {r.url[:130]}")))
        g.on("requestfailed", lambda r: "cloudflareinsights" not in r.url and err.append(f"failed {r.failure} {r.url[:130]}")); g.on("pageerror", lambda e: err.append("CRASH " + str(e)[:200])); g.on("console", lambda m: m.type == "error" and "iem" in m.text and err.append(m.text[:160]))
        try:
            g.goto("https://communicatewx.com/" + u, wait_until="load", timeout=40000); g.wait_for_timeout(5000)
            if name == "radar-near": g.get_by_text("Nearest radar").first.click(); g.wait_for_timeout(6000)
            if tab: g.evaluate("go({tab:'radar',sub:''})") if g.evaluate("typeof go") == "function" else None; g.wait_for_timeout(6000)
            g.screenshot(path=str(OUT / f"{name}.png"))
        except Exception as e: err.append("step: " + str(e)[:200])
        print("RESULT", name, "iem answers", got, "problems", len(err), sorted(set(err))[:8]); c.close()
