"""Copies the phone app (site/phone.*) into ios/www, the copy that ships inside the iPhone app.
Everything it runs is packed in, so it opens with no signal: Leaflet and the fonts come from ios/vendor instead of a CDN.
Each change below must match exactly once, so a change to the site that breaks one stops the build."""
import re, shutil
from pathlib import Path

HERE = Path(__file__).parent
SITE, WWW, VENDOR = HERE.parent / "site", HERE / "www", HERE / "vendor"
FILES = ["phone.css", "phone.js", "smooth.js", "forecast.js", "learn.js", "places.json", "zips.json", "logo-app.svg"]
CONNECT = "https://communicatewx.com/data/"
# "app:" is the app's own address (Web.swift). Its /_maps/ path is fetched by Swift, because the map server only answers web pages from communicatewx.com.
CSP = ("default-src 'none'; script-src app: 'self'; style-src app: 'self' 'unsafe-inline'; font-src app: 'self'; "
       "img-src app: 'self' data: blob: https://server.arcgisonline.com https://mesonet.agron.iastate.edu https://gibs.earthdata.nasa.gov; "
       f"connect-src app: 'self' {CONNECT} https://api.weather.gov https://mesonet.agron.iastate.edu https://gibs.earthdata.nasa.gov")


def sub(pattern, new, text):
    text, n = re.subn(pattern, lambda m: new, text, flags=re.S)
    if n != 1:
        raise SystemExit(f"prepare.py: expected one match for {pattern!r}, found {n}")
    return text


shutil.rmtree(WWW, ignore_errors=True)
WWW.mkdir()
for f in FILES:
    shutil.copy(SITE / f, WWW / f)
shutil.copytree(VENDOR, WWW, dirs_exist_ok=True)

h = (SITE / "phone.html").read_text()
h = sub(r'(?<=Content-Security-Policy" content=")[^"]*', CSP, h)
h = sub(r"<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->\n?", "", h)
h = sub(r'<link rel="preconnect".*?rel="stylesheet">', '<link rel="stylesheet" href="fonts.css">', h)
h = sub(r'<link rel="stylesheet" href="https://cdnjs[^>]*>', '<link rel="stylesheet" href="leaflet.css">', h)
h = sub(r'<script src="https://cdnjs[^>]*>', '<script src="leaflet.js">', h)
h = sub(r'<link rel="icon" href="favicon.ico".*?<link rel="manifest"[^>]*>', "", h)
h = sub(r'(?<=<link rel="stylesheet" href="phone.css">)', '<link rel="stylesheet" href="extras.css">', h)
(WWW / "index.html").write_text(h)

# extras.js goes inside phone.js's block, after its last function and before it starts drawing
t = (WWW / "phone.js").read_text()
extras = (HERE / "extras.js").read_text()
t = sub(r"(?=\n// ---- start: a town already picked)", "\n" + extras, t)
t = sub(r"\n    try\{const j=await J\(IEM\+\"/data/gis/images/4326/hrrr/refp_1080.*?(?=P\.now=P\.length-1;)", "\n    try{const F=await futureHours();", t)
t = sub(r"Your town stays on your phone\.", "Your town stays on your phone unless you turn on alerts.", t)
(WWW / "phone.js").write_text(t)
shutil.copy(HERE / "extras.css", WWW / "extras.css")

for f in ("smooth.js", "forecast.js"):
    t = (WWW / f).read_text()
    (WWW / f).write_text(sub(r"https://maps\.communicatewx\.com/", "/_maps/", t))
