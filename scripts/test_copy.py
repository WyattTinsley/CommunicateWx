"""Publish a hidden test copy of the site at communicatewx.com/test/ (python scripts/test_copy.py <branch site folder> <out folder> [version]).

The copy is the branch's own pages and scripts, reading the live site's data. It is kept apart from the live pages:
no search engines, no visitor stats, no offline helper, its own saved settings (saved town, theme...), and a banner.
To stop publishing it, delete the "Test copy" step in .github/workflows/update.yml.
"""
import re
import shutil
import sys
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
ver = re.sub(r"\W", "", sys.argv[3]) if len(sys.argv) > 3 else "1"
if not (src / "index.html").exists(): sys.exit("no site in that branch")
shutil.rmtree(out, ignore_errors=True)
shutil.copytree(src, out, ignore=shutil.ignore_patterns("data", "robots.txt", "sitemap*", "CNAME", "sw.js"))

# settings saved on the test pages get their own names, so testing never changes what the live site remembers
STORE = '''const cwxTestStore={getItem:k=>window.localStorage.getItem("test:"+k),setItem:(k,v)=>window.localStorage.setItem("test:"+k,v),removeItem:k=>window.localStorage.removeItem("test:"+k)};
'''
BANNER = '''
{const b=document.createElement("div");b.className="testbar";const s=document.createElement("b");s.textContent="Test version";
const a=document.createElement("a");a.href="/";a.textContent="Go to the live site";b.append(s," Not published yet. ",a);document.body.append(b)}
'''
CSS = '''
.testbar{position:fixed;left:50%;bottom:8px;transform:translateX(-50%);z-index:3000;background:#7a1fa2;color:#fff;border-radius:999px;padding:5px 14px;font:600 13px Barlow,sans-serif;white-space:nowrap;box-shadow:0 3px 12px rgba(0,0,0,.35)}
.testbar a{color:#fff;text-decoration:underline;margin-left:4px}
'''
for f in out.rglob("*.js"):
    t = f.read_text(encoding="utf-8")
    t = re.sub(r"""(["'`])data/""", r"\1/data/", t)                          # the live site's data
    t = t.replace('"towns.html"', '"/towns.html"')                           # pages only the build makes
    t = re.sub(r"(?<!window\.)\blocalStorage\b", "cwxTestStore", t)
    t = t.replace('navigator.serviceWorker.register("sw.js")', "Promise.resolve()")
    t = t.replace('const src=f=>f+', 'const src=f=>(f.startsWith("data/")?"/":"")+f+')   # panel pictures named in the manifest
    if f.name == "learn.js": t = STORE + t                                   # learn.js loads first on every page
    if f.name == "app.js": t += BANNER
    f.write_text(t, encoding="utf-8")
css = out / "newlook.css"
css.write_text(css.read_text(encoding="utf-8") + CSS, encoding="utf-8")
for f in out.rglob("*.html"):
    t = f.read_text(encoding="utf-8")
    t = re.sub(r"<!-- Cloudflare Web Analytics -->.*?<!-- End Cloudflare Web Analytics -->", "", t, flags=re.S)
    t = re.sub(r'<link rel="canonical"[^>]*>|<meta name="robots"[^>]*>|<link rel="manifest"[^>]*>', "", t)
    t = t.replace('<meta charset="utf-8">', '<meta charset="utf-8"><meta name="robots" content="noindex,nofollow">', 1)
    t = t.replace('href="towns.html"', 'href="/towns.html"')
    t = re.sub(r'(src|href)="([\w-]+\.(?:js|css))"', rf'\1="\2?t={ver}"', t)
    f.write_text(t, encoding="utf-8")
print("test copy:", sum(1 for f in out.rglob("*") if f.is_file()), "files, version", ver)
