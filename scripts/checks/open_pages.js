// Opens every page of the site on a desktop and a phone size and fails if a script crashes: node scripts/checks/open_pages.js [site folder] [folder for pictures]
// Nothing online is asked (weather requests fail on purpose, so this also checks the pages cope with that). Needs the npm packages playwright and leaflet@1.9.4.
// BROWSER_CHANNEL=chrome uses the Chrome that is already on the machine (GitHub has one).
const {chromium} = require("playwright"), fs = require("fs"), http = require("http"), path = require("path");
const SITE = path.resolve(process.argv[2] || path.join(__dirname, "../../site")), SHOTS = process.argv[3];
const LEAF = path.join(path.dirname(require.resolve("leaflet/package.json")), "dist");
const TYPE = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".webmanifest": "application/json", ".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg"};
const server = http.createServer((q, r) => {
  const f = path.join(SITE, path.normalize(decodeURIComponent(new URL(q.url, "http://x").pathname)).replace(/\/$/, "/index.html"));
  if (!f.startsWith(SITE) || !fs.existsSync(f) || !fs.statSync(f).isFile()) return r.writeHead(404).end();
  r.writeHead(200, {"content-type": TYPE[path.extname(f)] || "application/octet-stream"});
  if (f.endsWith(".html")) return r.end(fs.readFileSync(f, "utf8").replace(/ integrity="[^"]*"/g, ""));   // npm's Leaflet is the same version, packed differently
  fs.createReadStream(f).pipe(r);
});
server.listen(0, "127.0.0.1", async () => {
  const base = `http://127.0.0.1:${server.address().port}`, b = await chromium.launch({channel: process.env.BROWSER_CHANNEL}), pages = fs.readdirSync(SITE).filter(f => f.endsWith(".html"));
  const jobs = [["desktop", {viewport: {width: 1400, height: 900}}], ["phone", {viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}]].flatMap(([n, o]) => pages.map(f => [n, o, f]));
  const total = jobs.length; let bad = 0;
  if (SHOTS) fs.mkdirSync(SHOTS, {recursive: true});
  await Promise.all(Array.from({length: 6}, async () => {
    for (let j; (j = jobs.shift());) {
      const [n, o, f] = j, c = await b.newContext({...o, serviceWorkers: "block"}), p = await c.newPage(), err = [];
      await c.route("**/*", r => {
        const u = r.request().url(), l = u.match(/\/leaflet\/1\.9\.4\/(leaflet\.min\.js|leaflet\.min\.css)/);
        return u.startsWith(base) ? r.continue() : l ? r.fulfill({path: path.join(LEAF, l[1].replace(".min", "")), headers: {"access-control-allow-origin": "*"}}) : r.abort();
      });
      p.on("pageerror", e => err.push(String(e.stack || e).split("\n").slice(0, 2).join(" ").replaceAll(base, "")));
      try { await p.goto(`${base}/${f}`, {waitUntil: "load", timeout: 30000}); await p.waitForTimeout(1500); if (!(await p.evaluate(() => document.body.innerText.trim().length))) err.push("the page is empty"); }
      catch (e) { err.push(String(e).split("\n")[0]); }
      if (SHOTS) await p.screenshot({path: path.join(SHOTS, `${n}-${f}.png`), fullPage: true}).catch(() => {});
      await c.close(); if (err.length) { bad++; console.log(`PROBLEM ${f} (${n}): ${[...new Set(err)].join(" / ")}`); }
    }
  }));
  console.log(`${total} page views: ${bad ? bad + " with problems" : "all good"}`); await b.close(); server.close(); process.exit(bad ? 1 : 0);
});
