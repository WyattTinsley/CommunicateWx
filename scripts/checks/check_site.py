"""Finds mistakes that would break a page: python scripts/checks/check_site.py [site folder]. Needs Node, nothing else, takes a few seconds.
1) Every script and every piece of script inside a page can be read by a browser, alone and together with the page's other
   scripts (two scripts that both make "const x" stop the second one). 2) Every .json file is whole. 3) The scripts, styles and
   pictures a page asks for are there. The site build runs it before publishing, check.yml on every pull request."""
import json, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SITE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "site"
SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)
ATTR = lambda tag, name: (re.search(rf"\b{name}\s*=\s*[\"']([^\"']*)", tag, re.I) or [None, None])[1]
MADE = ("data/",)                       # made by the build, not in the repository
bad = []

def local(u):
    u = re.split(r"[?#]", u)[0]
    return u.lstrip("/") if u and not re.match(r"[a-z][a-z0-9+.-]*:|//", u, re.I) and not u.lstrip("/").startswith(MADE) else None

def readable(job):
    """Node's own reading of a script. Returns what is wrong, or None."""
    name, code, module = job
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / ("x.mjs" if module else "x.cjs"); f.write_text(code, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    if r.returncode: return f"{name}: " + " | ".join(x.strip()[:160] for x in r.stderr.replace(str(f), "line").splitlines()[:5] if x.strip())

def main():
    jobs = [(p.name, p.read_text(encoding="utf-8"), False) for p in sorted(SITE.glob("*.js"))]
    pages = sorted(SITE.glob("*.html")); together = {}
    if not pages or not jobs: bad.append(f"no pages or scripts in {SITE}")
    for p in pages:
        s = re.sub(r"<!--.*?-->", "", p.read_text(encoding="utf-8"), flags=re.S); order = []
        for tag, code in SCRIPT.findall(s):
            src, kind = ATTR(tag, "src"), (ATTR(tag, "type") or "").lower()
            if src:
                f = local(src)
                if f and (SITE / f).is_file() and kind != "module": order.append(f)
            elif kind == "application/ld+json":
                try: json.loads(code)
                except ValueError as e: bad.append(f"{p.name}: the search engine data isn't whole: {e}")
            elif kind in ("", "text/javascript", "module") and code.strip():
                jobs.append((f"{p.name}, script inside the page", code, kind == "module"))
        together.setdefault(tuple(order), p.name)
        for tag in re.findall(r"<(?:script|link|img|source)\b[^>]*>", s, re.I):
            f = local(ATTR(tag, "src") or ATTR(tag, "href") or "")
            if f and not (SITE / f).is_file() and not (SITE / f"{f}.html").is_file() and not (SITE / f / "index.html").is_file():
                bad.append(f"{p.name}: asks for {f}, which isn't there")
    jobs += [(f"{n} (its scripts together)", "\n;".join((SITE / f).read_text(encoding="utf-8") for f in o), False) for o, n in together.items() if len(o) > 1]
    for p in sorted(SITE.rglob("*.json")) + sorted(SITE.glob("*.webmanifest")):
        try: json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e: bad.append(f"{p.relative_to(SITE)}: not whole: {e}")
    with ThreadPoolExecutor(8) as ex: bad.extend(x for x in ex.map(readable, jobs) if x)
    for x in bad: print("PROBLEM", x)
    print(f"{len(pages)} pages and {len(jobs)} script checks: {'all good' if not bad else f'{len(bad)} problems'}")
    return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())
