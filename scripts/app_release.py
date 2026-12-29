"""One time only: turn the site's "iPhone app coming soon" into "it's out". Usage: python3 scripts/app_release.py <App Store address>
Every edit must match exactly once, so nothing is half done: files are only written at the end."""
import json, re, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

url = sys.argv[1].split("?")[0]
if not re.fullmatch(r"https://apps\.apple\.com/[\w%./-]*id\d+", url): sys.exit("That is not an App Store address: " + url)
site, out = Path(__file__).resolve().parent.parent / "site", {}

def sub(name, *pairs):
    s = (site / name).read_text()
    for old, new in pairs:
        n = len(re.findall(old, s, re.S))
        if n != 1: sys.exit(f"{name}: {n} matches for {old[:60]}")
        s = re.sub(old, lambda m: new, s, flags=re.S)
    out[site / name] = s

badge = lambda h: f'<img src="app-store-badge.svg" alt="Download on the App Store" width="{h * 3}" height="{h}">'
sub("app.js", (r'const APP_STORE="";', f'const APP_STORE="{url}";'))
sub("index.html",
    (r'    <span class="ha-soon">.*?</span>\n', ""),
    (r'(?<=<h1 id="hero-h">).*?(?=</h1>)', "Weather you can actually understand, now in your pocket."),
    (r'(?<=<p class="ha-sub">).*?(?=</p>)', "Live radar, your forecast and weather alerts in the free iPhone app. No ads, no sign-up."),
    (r'<a class="ha-btn" id="haBtn".*?</a>', f'<a class="ha-badge" id="haBtn" href="{url}">{badge(56)}</a>'),
    (r'(?<=id="haAlt" href="app\.html") hidden', ""))
s = (site / "app.html").read_text().replace("No app store, no account, no ads.", "On the App Store for iPhone, in your browser for everything else. No account, no ads.")
(old,) = re.findall(r'<div data-for="ios" hidden><h2>Add it in four taps</h2>(.*?)</div>\n', s, re.S)
s = s.replace("<h2>Add it in four taps</h2>" + old, f'<h2>Get it on the App Store</h2><p><a href="{url}">{badge(56)}</a></p><details><summary>Or add the web app instead</summary>{old}</details>')
for a, b in [('<div data-for="inapp" hidden><h2>One quick step first</h2><p>', f'<div data-for="inapp" hidden><h2>On an iPhone?</h2><p><a href="{url}">{badge(56)}</a></p><h2>On Android, one quick step first</h2><p>'),
             ("on your phone. Then add it:</p>", "on your phone.</p>"),
             ("The app shows alerts when you open it. It can't", "The web app shows alerts when you open it. It can't")]:
    if s.count(a) != 1: sys.exit("app.html: " + a[:60])
    s = s.replace(a, b)
out[site / "app.html"] = s
for f in ("app-privacy.html", "app-support.html"): sub(f, (r'<meta name="robots" content="noindex">', ""))

day, text = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d"), "The CommunicateWeather iPhone app is on the App Store. It's free, with no ads and no sign-up."
w = (site / "whatsnew.json").read_text()
items = [["new", text], ["improved", "A shorter Home page: the app first, then radar, models, meteograms and your forecast one tap away."], ["improved", "My Forecast has five tabs: Today, Hourly, 7 days, Plans and Models."]]
new = ", ".join(json.dumps(i, ensure_ascii=False) for i in items)
head = f'[\n {{\n  "date": "{day}",\n  "items": ['
w = w.replace(head, head + new + ", ", 1) if w.startswith(head) else w.replace("[\n", head + new + "]\n },\n", 1)
json.loads(w)
out[site / "whatsnew.json"] = w
c = site.parent / "CHANGELOG.md"
out[c] = c.read_text().replace(" (test page only until the iPhone app is out).**", ".**", 1).replace("- **The website, condensed.**", f"- **The iPhone app is out.** {text}\n- **The website, condensed.**", 1)
for f, t in out.items(): f.write_text(t); print("changed", f.name)
