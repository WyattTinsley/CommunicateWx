"""Copies the phone app (site/phone.*) into ios/www, the copy that ships inside the iPhone app.
Everything it runs is packed in, so it opens with no signal: Leaflet and the fonts come from ios/vendor instead of a CDN.
Each change below must match exactly once, so a change to the site that breaks one stops the build.

python ios/prepare.py --web   makes communicatewx.com/iphone-test.html instead: the same app for a phone's browser, hidden from search,
so it can be tried without an iPhone app. The site build runs it, so it always has the newest phone app. No real alerts from there.

python ios/prepare.py --plus   the iPhone copy with our AI model's screen and the paid plan, to try before they are switched on.

python ios/prepare.py --test   the same, but purchases, sign-in and our server are pretend (pretend.js), so all of it can be tried before any of it is real.

python ios/prepare.py --android   makes the copy inside the Android app (android/) instead."""
import hashlib, json, re, shutil, sys
from pathlib import Path

HERE = Path(__file__).parent
SITE, WWW, VENDOR = HERE.parent / "site", HERE / "www", HERE / "vendor"
FILES = ["phone.css", "phone.js", "smooth.js", "forecast.js", "learn.js", "places.json", "zips.json", "tides.json", "ak.json", "brief.js", "logo-app.svg", "wyatt-sm.jpg"]
SCANS = "https://unidata-nexrad-level3.s3.amazonaws.com"   # the nearest radar's own scans (scope.js)
MRMS = "https://noaa-mrms-pds.s3.amazonaws.com"             # radar for Alaska, Hawaii, Puerto Rico and Guam (north.js)
EPA = "https://data.epa.gov"                               # the UV index (more.js)
TIDES = "https://api.tidesandcurrents.noaa.gov"         # tides and water temperature (beach.js)
CANADA = "https://api.weather.gc.ca https://geo.weather.gc.ca"   # forecasts, warnings and radar for Canada (canada.js)
REPORTS = "https://alerts.communicatewx.com:8443"           # what people see outside (outside.js)
CONNECT = "https://communicatewx.com/data/"
# "app:" is the app's own address (Web.swift). Its /_maps/ path is fetched by Swift, because the map server only answers web pages from communicatewx.com.
CSP = ("default-src 'none'; script-src app: 'self'; style-src app: 'self' 'unsafe-inline'; font-src app: 'self'; "
       "img-src app: 'self' data: blob: https://iem.weather.im https://mesonet.agron.iastate.edu https://gibs.earthdata.nasa.gov; "
       f"connect-src app: 'self' {CONNECT} https://api.weather.gov https://iem.weather.im https://mesonet.agron.iastate.edu https://gibs.earthdata.nasa.gov {SCANS} {MRMS} {EPA} {TIDES} {CANADA} {REPORTS}")

ANDROID = "--android" in sys.argv
TEST = "--test" in sys.argv
PLUS = not ANDROID and (TEST or "--plus" in sys.argv or json.loads((SITE / "plus.json").read_text())["app"] is True)   # our AI model's screen and the paid plan (model.js): out until site/plus.json says so
if PLUS:
    CSP += "; frame-src app: 'self'"   # the CW One tab's map (onemap.html)
FILES += ["visnorm.json"]   # each month's usual visibility (more.js)
if ANDROID:
    # There the app's address is https://communicatewx.com/_app/ (MainActivity.kt answers it from the packed files), so the map server answers it directly.
    ROBOT = HERE.parent / "android"
    WWW = ROBOT / "app/src/main/assets/www"
    CSP = CSP.replace("app: 'self'", "https://communicatewx.com/_app/").replace("connect-src ", "connect-src https://maps.communicatewx.com ")


def add_canada(folder, name=""):
    """The US town list and map lines with Canada's added, and Canada's forecast places (canada.json, made by canada.py)."""
    ca = json.loads((HERE / "canada.json").read_text())
    put = lambda f, d: (folder / (name + f)).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
    put("places.json", sorted(json.loads((SITE / "places.json").read_text()) + ca["towns"], key=lambda p: -p[4]))   # biggest first
    lines = json.loads((VENDOR / "lines.json").read_text())
    for k in ("st", "hi", "rd"):
        lines[k] += ca[k]
    lines["tw"] = [[n, la, lo] for n, _, la, lo, size in ca["towns"] if size >= 20] + lines["tw"]
    put("lines.json", lines)
    put("ca.json", {"tz": ca["tz"], "sites": ca["sites"]})


def sub(pattern, new, text):
    text, n = re.subn(pattern, lambda m: new, text, flags=re.S)
    if n != 1:
        raise SystemExit(f"prepare.py: expected one match for {pattern!r}, found {n}")
    return text


def app_script():
    """phone.js with extras.js, picks.js, forecast-tab.js, touch.js, week.js, scope.js, north.js, more.js, beach.js, sun.js, score.js, outside.js, brief.js, drive.js and canada.js inside its block, after its last function and before it starts drawing."""
    t = (SITE / "phone.js").read_text()
    extras = "".join((HERE / f).read_text() for f in ("extras.js", "picks.js", "forecast-tab.js", "touch.js", "week.js", "../site/nexrad.js", "scope.js", "north.js", "more.js", "beach.js", "sun.js", "score.js", "outside.js", "brief.js", "drive.js", "canada.js", *(["../site/plusid.js", *(["pretend.js"] if TEST else []), "model.js", "trust.js"] if PLUS else [])))
    if PLUS:      # Google's and Apple's public numbers for our sign-in
        extras = "window.cwxIds=" + json.dumps({k: json.loads((SITE / "plus.json").read_text())[k] for k in ("google", "apple")}) + ";\n" + extras
    t = sub(r"(?=\n// ---- start: a town already picked)", "\n" + extras, t)
    t = sub(r"\n    try\{const j=await J\(IEM\+\"/data/gis/images/4326/hrrr/refp_1080.*?(?=P\.now=P\.length-1;)", "\n    try{const F=await futureHours();", t)
    # The website's map pictures are Esri's, which need a paid plan in an app: here the background is a plain color with state and county lines.
    t = sub(r',ESRI="https://server\.arcgisonline\.com[^"]*"', "", t)
    t = sub(r'L\.tileLayer\(ESRI\+"Base.*?pane:"lab"\}\)\.addTo\(m\)', 'if(!cr)for(const[k,o]of[["uscounties",.3],["usstates",.75]])L.tileLayer(TILE.replace("cache","c")+k+"/{z}/{x}/{y}.png",{maxZoom:12,pane:"lab",opacity:o,className:"wl"}).addTo(m)', t)
    t = sub(r"\?420:650\)", "?420:400)", t)   # an hour of future radar in 0.4 s: 48 hours in about 20
    t = sub(r'\["Rain","#40aa5d"\],\["Snow","#0080aa"\],\["Ice","#f7593f"\],\["Sleet","#8885be"\]', '["Rain","#0aa82c"],["Snow","#2896fa"],["Ice","#f05f82"],["Sleet","#9173d2"]', t)
    return sub(r"Your town stays on your phone\.", "Your town stays on your phone unless you turn on alerts or report what it's doing outside.", t)


def android_script():
    """The same script with the words an Android phone uses, and android/android.js at the end of the block."""
    t = app_script()
    t = sub(r'const MAPS="/_maps"', 'const MAPS="https://maps.communicatewx.com"', t)
    t = sub(r"Turn on Live Activities for this app in your iPhone's Settings\.", "Turn on notifications for this app in your phone's Settings.", t)
    t = t.replace("your iPhone's", "your phone's")
    t = sub(r"\nif\(\"serviceWorker\"in navigator[^\n]*", "", t)
    t = sub(r"(?=\n// ---- start: a town already picked)", "\n" + (ROBOT / "android.js").read_text(), t)
    for line in t.splitlines():
        if "iPhone" in re.sub(r"(^|\s)//.*", "", line) and "only runs in the iPhone app" not in line:   # that one is for the test page
            raise SystemExit(f"prepare.py: an iPhone line would be in the Android app: {line[:200]}")
    return t


if "--web" in sys.argv:
    h = (SITE / "phone.html").read_text()
    h = sub(r'<link rel="manifest"[^>]*>', "", h)
    h = sub(r"<title>.*?</title>", "<title>CommunicateWeather iPhone test</title>", h)
    h = sub(r"<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->\n?", "", h)
    shim = """window.cwxTest=1;try{localStorage.setItem("cwxapp1.added","test")}catch(e){}
window.webkit={messageHandlers:{native:{postMessage:async o=>o.k==="push"?"0".repeat(64):null}}};
"""
    h = sub(r"connect-src 'self'", f"connect-src 'self' {SCANS} {MRMS} {EPA} {TIDES} {CANADA} {REPORTS}", h)
    js = shim + sub(r'const MAPS="/_maps"', 'const MAPS="https://maps.communicatewx.com"', app_script())
    css = (HERE / "extras.css").read_text() + (SITE / "brief.css").read_text()
    # Named by what is in them, or a phone keeps the old files for up to 4 hours after an update.
    v = hashlib.sha256((js + css).encode()).hexdigest()[:10]
    h = sub(r'(?=</head>)', f'<link rel="stylesheet" href="iphone-test.css?v={v}">\n', h)
    h = sub(r'<script src="phone\.js[^"]*"></script>', f'<script src="iphone-test.js?v={v}"></script>', h)
    add_canada(SITE, "iphone-test.")
    lines = json.loads((SITE / "iphone-test.lines.json").read_text())   # the website's Storm view: small roads are a second file, loaded when zoomed in
    (SITE / "radar-roads.json").write_text(json.dumps({"rd": lines.pop("rd")}, separators=(",", ":")))
    (SITE / "radar-lines.json").write_text(json.dumps(lines, ensure_ascii=False, separators=(",", ":")))
    (SITE / "iphone-test.html").write_text(h)
    (SITE / "iphone-test.js").write_text(js)
    (SITE / "iphone-test.css").write_text(css)
    raise SystemExit

shutil.rmtree(WWW, ignore_errors=True)
WWW.mkdir(parents=True)
if not ANDROID:   # Apple bans hidden features, so the purchase code (App/Plus.swift) isn't built at all until then
    (HERE / "Plus.xcconfig").write_text("SWIFT_ACTIVE_COMPILATION_CONDITIONS = $(inherited)" + (" PLUS" if PLUS else "") + "\n")
for f in FILES:
    shutil.copy(SITE / f, WWW / f)
shutil.copytree(VENDOR, WWW, dirs_exist_ok=True)
add_canada(WWW)

h = (SITE / "phone.html").read_text()
h = sub(r'(?<=Content-Security-Policy" content=")[^"]*', CSP, h)
h = sub(r"<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->\n?", "", h)
h = sub(r'<link rel="preconnect".*?rel="stylesheet">', '<link rel="stylesheet" href="fonts.css">', h)
h = sub(r'<link rel="stylesheet" href="https://cdnjs[^>]*>', '<link rel="stylesheet" href="leaflet.css">', h)
h = sub(r'<script src="https://cdnjs[^>]*>', '<script src="leaflet.js">', h)
h = sub(r'<link rel="icon" href="favicon.ico".*?<link rel="manifest"[^>]*>', "", h)
h = sub(r'(?<=<link rel="stylesheet" href="phone.css">)', '<link rel="stylesheet" href="extras.css">', h)
if ANDROID:
    h = sub(r'(?<=<meta charset="utf-8">)', '<script src="bridge.js"></script>', h)
    shutil.copy(ROBOT / "bridge.js", WWW / "bridge.js")
(WWW / "index.html").write_text(h)

(WWW / "phone.js").write_text(android_script() if ANDROID else app_script())
(WWW / "extras.css").write_text((HERE / "extras.css").read_text() + (SITE / "brief.css").read_text() + ((HERE / "model.css").read_text() + (HERE / "trust.css").read_text() + (HERE / "bubbles.css").read_text() if PLUS else ""))
if PLUS:   # the CW One tab's map: the website's own (imap.js), with the pieces of the website's code it leans on
    learn, web = (SITE / "learn.js").read_text(), (SITE / "app.js").read_text()
    def piece(pattern, text):
        found = re.findall(pattern, text, flags=re.S | re.M)
        if len(found) != 1:
            raise SystemExit(f"prepare.py: expected one match for {pattern!r}, found {len(found)}")
        return found[0]
    pieces = [piece(r"^const SIMPLE_MAPS=.*?\]\];", learn), piece(r"^const SECTIONS=.*?\]\]\];", learn), piece(r"^const sectionOf=[^\n]*", learn), piece(r"^const AVGD=[^\n]*", web), piece(r"^function mapDay\(.*?\n  return null\}", web)]
    (WWW / "onemap.js").write_text("\n".join(pieces) + "\n" + (HERE / "onemap.js").read_text())
    (WWW / "onemap.html").write_text(sub('(?<=content=")CSP', CSP, (HERE / "onemap.html").read_text()))
    (WWW / "onemap.css").write_text((SITE / "imap.css").read_text() + (HERE / "onemap.css").read_text())
    shutil.copy(HERE / "onestart.js", WWW / "onestart.js"); (WWW / "imap.js").write_text(sub(r'cwxai:"CW One Global",cwxhr:"CW One Short Range",cwxaiens:"CW One Ensemble"', 'cwxai:"Global",cwxhr:"Short range",cwxaiens:"Ensemble"', (SITE / "imap.js").read_text())); shutil.copytree(SITE / "mapgeo", WWW / "mapgeo"); shutil.copy(SITE / "counties.json", WWW / "counties.json")
if ANDROID:   # MainActivity.kt measures the status bar and the gesture bar, because older Android web views don't tell the page
    for f in ("phone.css", "extras.css"):
        t = (WWW / f).read_text()
        (WWW / f).write_text(re.sub(r"env\(safe-area-inset-(top|bottom)\)", r"var(--safe-\1,0px)", t))
    raise SystemExit

for f in ("smooth.js", "forecast.js"):
    t = (WWW / f).read_text()
    (WWW / f).write_text(sub(r"https://maps\.communicatewx\.com/", "/_maps/", t))
