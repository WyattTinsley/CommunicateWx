"""Alerts to iPhones that have the app closed: National Weather Service alerts (Environment Canada's in Canada, canada.py), and rain or snow about to start.

watcher.py keeps it running; it waits for Apple's push key (server/alerts_key.py). Two parts in one process:
  sign-up   a small HTTPS server on port 8443, behind Cloudflare as alerts.communicatewx.com. The app posts the phone's
            address, its places and its choices to /v1/signup, and /v1/remove deletes them.
  sending   once a minute it reads every active US alert, and every new radar scan (server/radar.py's own files), and sends
            what each phone asked for, once. A second loop beside it, so it can never hold up a warning, sends the morning
            summary and says when tomorrow's forecast has changed a lot.

It also counts visits to communicatewx.com/app and taps on its App Store button (/v1/tap): totals an hour and nothing about who,
put on R2 as social/clicks.json for communicatewx.com/stats.html.

Everything it keeps is in one SQLite file, STATE/alerts.db: no names, no accounts. A phone that deleted the app is removed
when Apple says so, and one that hasn't checked in for 60 days is removed too.
Tests: python server/test_alerts.py"""
import base64, collections, datetime as dt, hashlib, http.server, io, ipaddress, json, os, pathlib, re, sqlite3, ssl, struct, subprocess, sys, threading, time, traceback
from zoneinfo import ZoneInfo
import numpy as np, requests
from PIL import Image
import alerts_key, canada, plus, plus_key, radar, week

STATE = pathlib.Path(os.environ.get("CWX_STATE", "/var/lib/cwx"))
PORT = int(os.environ.get("ALERTS_PORT", "8443"))
RADAR = os.environ.get("R2_PUBLIC_URL", "https://maps.communicatewx.com").rstrip("/") + "/radar/"
NWS = "https://api.weather.gov"
TOPIC = "com.communicateweather.app"
TYPES = ("storm", "winter", "flood", "other")
WEB = requests.Session(); WEB.headers["User-Agent"] = "CommunicateWeather alerts (communicatewx.com)"


def log(*a): print(dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S"), "alerts:", *a, flush=True)


# ------------------------------------------------------------------ what is kept
class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None); self.lock = threading.RLock(); self.flags, self.gone = {}, {}
        self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS phone(token TEXT PRIMARY KEY, prefs TEXT NOT NULL, seen INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS sent(token TEXT, what TEXT, at INTEGER, PRIMARY KEY(token, what));
            CREATE TABLE IF NOT EXISTS zone(spot TEXT PRIMARY KEY, codes TEXT NOT NULL, at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS grid(spot TEXT PRIMARY KEY, url TEXT NOT NULL, at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS told(token TEXT, place TEXT, day TEXT, hi REAL, snow REAL, at INTEGER, PRIMARY KEY(token, place, day));
            CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY, kind TEXT NOT NULL, la REAL NOT NULL, lo REAL NOT NULL, at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS tap(hour INTEGER, what TEXT, src TEXT, n INTEGER NOT NULL, PRIMARY KEY(hour, what, src));""")
        # until Jan 1 2027 the names of sent alerts ended in a year: without it nobody hears about those again
        self.db.execute("UPDATE OR IGNORE sent SET what=substr(what, 1, length(what)-3) WHERE what GLOB '*|*|????.??.?.[0-9][0-9][0-9][0-9].[0-9][0-9]'")

    def run(self, sql, *a):
        with self.lock: return self.db.execute(sql, a).fetchall()

    def save(self, p): self.run("INSERT INTO phone VALUES(?,?,?) ON CONFLICT(token) DO UPDATE SET prefs=excluded.prefs, seen=excluded.seen", p["token"], json.dumps(p), int(time.time()))
    def forget(self, token): self.run("DELETE FROM phone WHERE token=?", token); self.run("DELETE FROM sent WHERE token=?", token); self.run("DELETE FROM told WHERE token=?", token)
    def phones(self): return [json.loads(x[0]) for x in self.run("SELECT prefs FROM phone")]
    def was_sent(self, token, what): return bool(self.run("SELECT 1 FROM sent WHERE token=? AND what=?", token, what))
    def mark(self, token, what): self.run("INSERT OR REPLACE INTO sent VALUES(?,?,?)", token, what, int(time.time()))

    def report(self, r):
        """What someone sees outside. Sending again replaces it, and an empty kind takes it back."""
        if r["kind"] and r["id"] in self.gone: return      # people said it was wrong
        if r["kind"]: self.run("INSERT OR REPLACE INTO seen VALUES(?,?,?,?,?)", r["id"], r["kind"], r["la"], r["lo"], int(time.time()))
        else: self.run("DELETE FROM seen WHERE id=?", r["id"])

    def flag(self, x, who):
        """Someone says a report looks wrong. The third person takes it off everyone's map. Who said so is only kept in memory, until the report is gone."""
        with self.lock:
            up = {ref(i, at): i for i, at in self.run("SELECT id, at FROM seen")}; self.flags = {k: v for k, v in self.flags.items() if k in up.values()}
            if x not in up: return
            i = up[x]; s = self.flags.setdefault(i, set()); s.add(who)      # counted for the report through all its changes, so picking again doesn't start over
            if len(s) >= FLAGS: self.run("DELETE FROM seen WHERE id=?", i); self.gone[i] = 1; log("a report was taken down after", len(s), "people said it was wrong")
            while len(self.gone) > 5000: self.gone.pop(next(iter(self.gone)))

    def reports(self):
        """[lat, lon, kind, minutes ago, its public name] of the last hour and a half, newest first. Older ones are deleted."""
        now = int(time.time()); self.run("DELETE FROM seen WHERE at<?", now - REPORTS_KEPT)
        return [[la, lo, k, (now - at) // 60, ref(i, at)] for la, lo, k, at, i in self.run("SELECT la, lo, kind, at, id FROM seen ORDER BY at DESC LIMIT 4000")]

    def tap(self, what, src): self.run("INSERT INTO tap VALUES(?,?,?,1) ON CONFLICT(hour, what, src) DO UPDATE SET n=n+1", int(time.time()) // 3600 * 3600, what, src)
    def taps(self):
        """{"hours": [[hour, visits, App Store taps], ...], "from": {where visits came from: how many}}, everything since counting began."""
        return {"hours": [list(x) for x in self.run("SELECT hour, SUM(CASE WHEN what='visit' THEN n ELSE 0 END), SUM(CASE WHEN what='store' THEN n ELSE 0 END) FROM tap GROUP BY hour ORDER BY hour")],
                "from": dict(self.run("SELECT src, SUM(n) FROM tap WHERE what='visit' GROUP BY src"))}

    def tidy(self):
        now = int(time.time()); self.run("DELETE FROM sent WHERE at<? AND what<>'hello'", now - 14 * 86400); self.run("DELETE FROM zone WHERE at<?", now - 30 * 86400)
        self.run("DELETE FROM grid WHERE at<?", now - 30 * 86400); self.run("DELETE FROM told WHERE at<?", now - 4 * 86400)
        for (t,) in self.run("SELECT token FROM phone WHERE seen<?", now - 60 * 86400): self.forget(t)


def clean(j):
    """The sign-up with only what is expected in it. Raises ValueError for anything odd."""
    try:
        if not re.fullmatch(r"[0-9a-f]{64,200}", j["token"]): raise ValueError("token")
        ZoneInfo(j["tz"]); places = []
        for p in j["places"][:12]:
            la, lo = float(p["la"]), float(p["lo"])
            if not (-20 < la < 84 and (-180 <= lo < -52 or 130 < lo <= 180)) or not re.fullmatch(r"[a-z0-9-]{1,80}", p["id"]) or not re.fullmatch(r"[A-Z]{2}", p["st"]): raise ValueError("place")
            places.append({"id": p["id"], "n": str(p["n"])[:60], "st": p["st"], "la": round(la, 2), "lo": round(lo, 2)})
        q = j.get("quiet"); q = [int(q[0]) % 24, int(q[1]) % 24] if q else None
        return {"token": j["token"], "tz": j["tz"], "places": places, "soon": bool(j["soon"]), "types": [t for t in TYPES if t in j["types"]], "more": bool(j["more"]), "quiet": q,
                "daily": int(j["daily"]) % 24 if j.get("daily") is not None else None, "shift": bool(j.get("shift")), "c": bool(j.get("c"))}      # an app from before these leaves them out
    except ValueError: raise
    except Exception as e: raise ValueError(type(e).__name__)


# ------------------------------------------------------------------ "What's it doing outside?"
OUTSIDE = ("none", "rain", "snow", "sleet", "ice", "hail"); REPORTS_KEPT = 90 * 60; FLAGS = 3
def ref(i, at): return hashlib.sha256(f"{i} {at}".encode()).hexdigest()[:16]      # the made-up number itself stays private: whoever has it can change the report.
# It is new each time someone picks again, because a phone hides what it flagged by this name and has to see the next pick

def clean_report(j):
    """A report with only what is expected in it: a number the phone made up for it, one of six choices and the middle of a town."""
    try:
        la, lo = float(j["la"]), float(j["lo"])
        if not re.fullmatch(r"[0-9a-f]{32}", j["id"]) or j["kind"] not in ("", *OUTSIDE) or not (-20 < la < 84 and (-180 <= lo < -52 or 130 < lo <= 180)): raise ValueError("report")
        return {"id": j["id"], "kind": j["kind"], "la": round(la, 2), "lo": round(lo, 2)}
    except ValueError: raise
    except Exception as e: raise ValueError(type(e).__name__)


# ------------------------------------------------------------------ the get-the-app page
FROM = ("fb", "ig", "yt", "tt", "x", "google", "site", "other")
def publish(store, s3, last):
    """The page's counts, on R2 whenever they changed. Returns what was put there."""
    now = store.taps()
    if now != last: s3.put_object(Bucket=alerts_key.BUCKET, Key="social/clicks.json", Body=json.dumps({"at": int(time.time()), **now}, separators=(",", ":")).encode(), ContentType="application/json", CacheControl="no-store")
    return now


# ------------------------------------------------------------------ sign-up
class Signup(http.server.BaseHTTPRequestHandler):
    store = None; hits = collections.defaultdict(collections.deque); lock = threading.Lock(); timeout = 15; list = (0, b"")

    def busy(self, most=40, what=""):
        """More than 40 posts an hour from one address."""
        who = what + (self.headers.get("CF-Connecting-IP") or self.client_address[0]); now = time.time()
        with self.lock:
            if len(self.hits) > 20000: self.hits.clear()
            q = self.hits[who]
            while q and q[0] < now - 3600: q.popleft()
            q.append(now); return len(q) > most

    def answer(self, code, text=b"{}"):
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(text)))
        if self.path.startswith(("/v1/report", "/v1/flag")): self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Cache-Control", "no-store")      # the app's page reads these itself
        self.end_headers(); self.wfile.write(text)

    def do_GET(self):
        if self.path != "/v1/reports": return self.answer(200 if self.path == "/v1/ok" else 404)
        with self.lock:                                       # one answer serves everyone for 15 seconds
            if time.time() - Signup.list[0] > 15: Signup.list = (time.time(), json.dumps({"r": self.store.reports()}, separators=(",", ":")).encode())
        self.answer(200, Signup.list[1])

    def do_POST(self):
        if self.path.startswith("/v1/plus/"): return plus.post(self)      # subscriptions, off for now (server/plus.py)
        if self.path.startswith("/v1/week/"): return week.post(self, STATE)      # the members' Sunday email (server/week.py)
        try: n = int(self.headers.get("Content-Length", 0))
        except ValueError: n = 0
        if not 0 < n <= 8192: return self.answer(413)
        body = self.rfile.read(n)
        if self.path == "/v1/tap":                            # its own limit, so visits never use up an address's sign-ups
            if self.busy(60, "tap "): return self.answer(429)
            try: j = json.loads(body); what, src = j["w"], j["f"]
            except (ValueError, KeyError, TypeError): return self.answer(400)
            if what not in ("visit", "store") or src not in FROM: return self.answer(400)
            self.store.tap(what, src); return self.answer(200)
        if self.busy(): return self.answer(429)
        try:
            j = json.loads(body)
            if self.path == "/v1/signup": self.store.save(clean(j))
            elif self.path == "/v1/report":
                if self.busy(12, "report "): return self.answer(429)
                self.store.report(clean_report(j)); Signup.list = (0, b"")
            elif self.path == "/v1/flag":
                if self.busy(30, "flag "): return self.answer(429)
                if not re.fullmatch(r"[0-9a-f]{16}", j["ref"]): raise ValueError("ref")
                self.store.flag(j["ref"], self.headers.get("CF-Connecting-IP") or self.client_address[0]); Signup.list = (0, b"")
            elif self.path == "/v1/remove": self.store.forget(str(j["token"]))
            else: return self.answer(404)
        except (ValueError, KeyError, TypeError): return self.answer(400)
        self.answer(200)

    def log_message(self, *a): pass                       # no addresses in the log


CERT = pathlib.Path(__file__).with_name("alerts-cert.pem")

def request(s3):
    """Makes this server's own key, and puts the request for its certificate on R2 (nothing secret in it). Cloudflare's Origin CA signs that, and
    the answer is kept in the repository as server/alerts-cert.pem."""
    k, r = STATE / "alerts-tls.pem", STATE / "alerts-tls.csr"
    if not r.exists():
        subprocess.run(["openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=alerts.communicatewx.com", "-keyout", str(k), "-out", str(r)], check=True, capture_output=True, umask=0o077)
    s3.put_object(Bucket=alerts_key.BUCKET, Key="srv/alerts/request.pem", Body=r.read_bytes(), ContentType="text/plain", CacheControl="no-store")

# Cloudflare's own addresses (www.cloudflare.com/ips-v4, Jan 2 2027; main() adds any newer ones), and this machine itself
CLOUDFLARE = {ipaddress.ip_network(x) for x in """173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 141.101.64.0/18 108.162.192.0/18 190.93.240.0/20 188.114.96.0/20
    197.234.240.0/22 198.41.128.0/17 162.158.0.0/15 104.16.0.0/13 104.24.0.0/14 172.64.0.0/13 131.0.72.0/22 127.0.0.0/8""".split()}
def newer():
    """Cloudflare's list as it is today. If it can't be read, the one above does."""
    try: r = WEB.get("https://www.cloudflare.com/ips-v4", timeout=10); r.raise_for_status(); CLOUDFLARE.update(ipaddress.ip_network(x) for x in r.text.split())
    except Exception as e: log("Cloudflare's addresses didn't load, using the saved ones:", type(e).__name__)

class Web(http.server.ThreadingHTTPServer):
    request_queue_size = 256                                  # Python's own 5 turns people away when many arrive in the same second
    away, told = 0, 0
    def verify_request(self, request, client):
        """Only Cloudflare may talk to us: it checks visitors first, and CF-Connecting-IP, which the limits count by, is only true when it comes from there."""
        if any(ipaddress.ip_address(client[0]) in n for n in tuple(CLOUDFLARE)): return True
        Web.away += 1
        if time.time() - Web.told > 3600: log(Web.away, "visits that didn't come through Cloudflare turned away since the start"); Web.told = time.time()
        return False

def serve(store):
    """Cloudflare talks to this over HTTPS and checks the certificate (its "Full (strict)" setting)."""
    Signup.store = store
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.minimum_version = ssl.TLSVersion.TLSv1_2; c.load_cert_chain(CERT, STATE / "alerts-tls.pem")
    for p in (PORT,) if "ALERTS_PORT" in os.environ else (PORT, 443):      # 443 too, because Buy Me a Coffee accepts no address with a port in it (server/week.py); server/update.sh lets us use it
        try: web = Web(("", p), Signup)
        except OSError as e:
            if p == PORT: raise
            log("port", p, "can't be used:", type(e).__name__); continue
        web.socket = c.wrap_socket(web.socket, server_side=True, do_handshake_on_connect=False); threading.Thread(target=web.serve_forever, daemon=True).start()
        if p != PORT: log("also answering on port", p)


# ------------------------------------------------------------------ Apple
class Apple:
    """Sends through Apple's push service. Needs the .p8 key from the developer account."""
    def __init__(self, key):
        import httpx
        self.key, self.kid, self.team = key["p8"].encode(), key["kid"], key["team"]
        self.hosts = ["https://api.push.apple.com", "https://api.sandbox.push.apple.com"]     # the second one serves test installs
        self.http = httpx.Client(http2=True, timeout=20); self.jwt = ("", 0)

    def token(self):
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec, utils
        if time.time() - self.jwt[1] > 2400:
            b = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=")
            head = b(json.dumps({"alg": "ES256", "kid": self.kid}).encode()) + b"." + b(json.dumps({"iss": self.team, "iat": int(time.time())}).encode())
            r, s = utils.decode_dss_signature(serialization.load_pem_private_key(self.key, None).sign(head, ec.ECDSA(hashes.SHA256())))
            self.jwt = ((head + b"." + b(r.to_bytes(32, "big") + s.to_bytes(32, "big"))).decode(), time.time())
        return self.jwt[0]

    def send(self, token, note):
        """True when Apple took it, None when the phone is gone, False to try again later."""
        body = {"aps": {"alert": {"title": note["title"], "body": note["body"]}, "sound": "default", "interruption-level": "time-sensitive" if note["urgent"] else "active", "thread-id": note["place"]}, "place": note["place"] + note.get("open", "")}
        head = {"authorization": "bearer " + self.token(), "apns-topic": TOPIC, "apns-push-type": "alert", "apns-priority": "10", "apns-expiration": str(int(note["until"]))}
        for host in self.hosts:
            r = self.http.post(f"{host}/3/device/{token}", json=body, headers=head)
            if r.status_code == 200: return True
            why = (r.json() if r.content else {}).get("reason", "")
            if why != "BadDeviceToken": break             # a test install's address is only known to the other host
        if r.status_code == 410 or why in ("BadDeviceToken", "Unregistered", "DeviceTokenNotForTopic"): return None
        log("Apple said", r.status_code, why); return False


# ------------------------------------------------------------------ National Weather Service alerts
def family(event):
    e = event.lower()
    if re.search(r"tornado|thunderstorm|hurricane|tropical|typhoon|storm surge|extreme wind", e): return "storm"
    if re.search(r"snow|blizzard|winter|ice storm|freezing|flash freeze|sleet", e): return "winter"
    if re.search(r"flood|hydrologic|rainfall", e): return "flood"
    return "other"

def urgent(event): return bool(re.search(r"Tornado Warning|Flash Flood Warning|Extreme Wind Warning|Hurricane Warning|Storm Surge Warning|Tsunami Warning", event))

def wanted(event, prefs):
    """Warnings always; watches and advisories if asked for. Statements and outlooks are never sent."""
    if family(event) not in prefs["types"]: return False
    return event.endswith(("Warning", "Emergency")) or prefs["more"] and event.endswith(("Watch", "Advisory"))

def quiet(prefs, now):
    if not prefs["quiet"]: return False
    a, b = prefs["quiet"]; h = dt.datetime.fromtimestamp(now, ZoneInfo(prefs["tz"])).hour
    return a <= h < b if a < b else h >= a or h < b if a != b else False

def inside(geo, la, lo):
    """Is the spot inside the alert's outline (GeoJSON Polygon or MultiPolygon)?"""
    def ring(R):
        hit = False
        for (x1, y1), (x2, y2) in zip(R, R[1:]):
            if (y1 > la) != (y2 > la) and lo < (x2 - x1) * (la - y1) / (y2 - y1) + x1: hit = not hit
        return hit
    polys = [geo["coordinates"]] if geo["type"] == "Polygon" else geo["coordinates"] if geo["type"] == "MultiPolygon" else []
    return any(ring(p[0]) and not any(ring(h) for h in p[1:]) for p in polys)

def zones(store, p):
    """The forecast zone, county and fire zone a place is in (weather.gov's own answer, kept for 30 days)."""
    spot = f"{p['la']},{p['lo']}"; got = store.run("SELECT codes FROM zone WHERE spot=?", spot)
    if got: return set(json.loads(got[0][0]))
    r = WEB.get(f"{NWS}/points/{spot}", timeout=20); r.raise_for_status(); q = r.json()["properties"]
    codes = sorted({q[k].rsplit("/", 1)[1] for k in ("forecastZone", "county", "fireWeatherZone") if q.get(k)})
    store.run("INSERT OR REPLACE INTO zone VALUES(?,?,?)", spot, json.dumps(codes), int(time.time())); return set(codes)

def event_key(a):
    """One name for an alert through all its updates: office, kind and number from its VTEC line, plus the event, so an upgrade is sent again.
    Not its start time: updates have zeros there once the alert has begun."""
    v = (a["parameters"].get("VTEC") or [""])[0].strip("/").split("."); tail = v[2:6] if len(v) >= 7 else [a["id"]]
    return a["event"] + "|" + ".".join(tail)

def active():
    r = WEB.get(f"{NWS}/alerts/active", params={"status": "actual", "message_type": "alert,update"}, timeout=40); r.raise_for_status(); out = []
    for f in r.json()["features"]:
        a = f["properties"]
        if re.match(r"/O\.(CAN|UPG)\.", (a["parameters"].get("VTEC") or [""])[0]): continue      # cancelled or replaced, but still on the list for a while
        end = a.get("ends") or a.get("expires")
        if end and dt.datetime.fromisoformat(end).timestamp() > time.time():
            out.append({"event": a["event"], "geo": f.get("geometry"), "zones": set(a["geocode"].get("UGC", [])), "key": event_key(a), "end": dt.datetime.fromisoformat(end).timestamp(),
                        "words": " ".join(((a["parameters"].get("NWSheadline") or [a.get("headline") or ""])[0]).split())})
    return out

def alert_notes(store, prefs, A, now):
    out = {}
    for p in prefs["places"]:
        mine = None
        for a in A:
            if canada.here(p) != bool(a.get("ca")): continue
            if not wanted(a["event"], prefs) or quiet(prefs, now) and not urgent(a["event"]): continue      # after quiet hours, one that still runs is sent then
            if a["geo"]: hit = inside(a["geo"], p["la"], p["lo"])
            else:
                if mine is None:
                    try: mine = zones(store, p)
                    except Exception as e: log("zone lookup failed:", type(e).__name__); mine = set()
                hit = bool(mine & a["zones"])
            what = f"{p['id']}|{a['key']}"
            if hit and what not in out and not store.was_sent(prefs["token"], what):
                end = dt.datetime.fromtimestamp(a["end"], ZoneInfo(prefs["tz"])); day = "" if end.date() == dt.datetime.fromtimestamp(now, ZoneInfo(prefs["tz"])).date() else end.strftime("%a ")
                words = a["words"][:1].upper() + a["words"][1:].lower() if a["words"].isupper() else a["words"]
                out[what] = {"title": f"{a['event']}: {p['n']}, {p['st']}", "body": f"Until {day}{end.strftime('%I:%M %p').lstrip('0')}. {words}"[:230].strip(), "place": p["id"], "urgent": a["event"].endswith(("Warning", "Emergency")), "until": a["end"], "what": what}
    return list(out.values())


# ------------------------------------------------------------------ rain or snow starting soon
NX, NY, TW, TH, PAD, STEP = 7000, 3500, 1000, 700, 24, 64      # as in radar.py
FIRST, COLS = 1 + 2 * 1 + 4 * 3, 7                            # where its full-detail tiles start in a scan's file

S3 = None                                                     # set by main()

def stored(name, a=None, b=None):
    """A radar file, or its bytes a to b. This server reads the storage itself: its own requests to maps.communicatewx.com come back as something other than the file."""
    part = {} if a is None else {"Range": f"bytes={a}-{b - 1}"}
    if S3: return S3.get_object(Bucket=alerts_key.BUCKET, Key=f"radar/{name}", **part)["Body"].read()
    r = WEB.get(RADAR + name, headers=part, timeout=20); r.raise_for_status(); return r.content[a:b] if part and r.status_code != 206 else r.content

class Radar:
    """The newest scan, read tile by tile from the same file the app's radar uses."""
    def __init__(self, scan, get=None):
        self.t, name, L = scan; self.at = np.concatenate([[0], np.cumsum(L)]); self.L = L; self.tiles = {}
        self.get = get or (lambda a, b: self._web(name, a, b))
        m = np.asarray(Image.open(io.BytesIO(self.get(int(self.at[0]), int(self.at[1])))).convert("RGB")).astype("f4"); self.mv = (m[..., :2] - 128) / 30

    def _web(self, name, a, b):
        return stored(f"{name}.pk", a, b)

    def tile(self, c, r):
        if (c, r) not in self.tiles:
            i = FIRST + r * COLS + c; z = None
            if self.L[i]: z = np.asarray(Image.open(io.BytesIO(self.get(int(self.at[i]), int(self.at[i + 1])))).convert("L"))
            self.tiles[c, r] = z
        return self.tiles[c, r]

    def around(self, y, x, r):
        """(dBZ of the cells within r, is it snow there)"""
        c, w = int(min(COLS - 1, max(0, x // TW))), int(min(4, max(0, y // TH))); z = self.tile(c, w)
        n = 2 * int(np.ceil(r)) + 1
        if z is None: return np.full((n, n), -10.0), None
        v, u = y - w * TH + PAD, x - c * TW + PAD; H = TH + 2 * PAD
        box = z[max(0, int(v - r)):min(H, int(v + r) + 1), max(0, int(u - r)):int(u + r) + 1] / 3.5 - 10
        return box, bool(z[min(z.shape[0] - 1, H + int(v) // 4), min((TW + 2 * PAD) // 4 - 1, int(u) // 4)] > 127)

    def spot(self, la, lo): return (55 - la) / .01 - .5, (lo + 130) / .01 - .5


# Alaska, Hawaii, Puerto Rico and Guam have their own mosaics, which only this program and the app (ios/north.js) read: NOAA's name, cells across and down, cells to a degree, west, north
AREAS = {"ALASKA": (5000, 2200, 100, -176, 72), "HAWAII": (2600, 2200, 200, -164, 26), "CARIB": (3000, 1500, 100, -90, 25), "GUAM": (2000, 1800, 200, 140, 18)}
AREA = {"AK": "ALASKA", "HI": "HAWAII", "PR": "CARIB", "VI": "CARIB", "GU": "GUAM", "MP": "GUAM"}

class AreaRadar:
    """The newest scan of one of AREAS, read from NOAA. The same questions as Radar."""
    REFL, FLAG = "MergedReflectivityQComposite_00.50", "PrecipFlag_00.00"

    def __init__(self, area, now):
        nx, ny, self.per, self.west, self.north = AREAS[area]; self.size, self.k = (ny, nx), self.per / 100
        K, F = (radar.scans(p, now - 2400, area) for p in (self.REFL, self.FLAG)); self.t = max(K, default=0)
        if now - self.t > 900: raise ValueError("the scans are late")
        old = min((x for x in K if x < self.t - 240), key=lambda x: abs(self.t - x - radar.SPAN), default=None); fl = min(F, key=lambda x: abs(x - self.t), default=None)
        def grid(key): a, *s = radar.read(key, (nx, ny)); return np.clip((radar.lut(*s) + 10) * 3.5, 0, 255).astype("u1")[a]
        g = grid(K[self.t]); self.mv = np.zeros((-(-ny // STEP), -(-nx // STEP), 2)) if old is None else radar.motion(radar.small(grid(K[old])), radar.small(g), self.t - old)
        a, *s = radar.read(F[fl], (nx, ny)); f = np.rint(np.clip(radar.lut(*s), -9, 200)).astype("i2")[a]
        g[f <= 0] = 0; self.g, self.f = g, f == 3                 # only what NOAA says reaches the ground

    def spot(self, la, lo): return (self.north - la) * self.per - .5, (lo - self.west) * self.per - .5

    def around(self, y, x, r):
        r *= self.k; c = np.s_[max(0, int(y - r)):max(0, int(y + r) + 1), max(0, int(x - r)):max(0, int(x + r) + 1)]
        b = self.g[c] / 3.5 - 10; return b, bool(b.size and self.f[c][self.g[c] > 0].mean() > .5) if (self.g[c] > 0).any() else None


def starts(R, la, lo, now):
    """(minutes until it starts, at most, "Rain" or "Snow", how hard), or None when nothing is coming in the next 35 minutes; ("wet",) when it already falls."""
    y, x = R.spot(la, lo)
    ny, nx = getattr(R, "size", (NY, NX))
    if not (60 <= y < ny - 60 and 60 <= x < nx - 60): return None
    vx, vy = R.mv[min(R.mv.shape[0] - 1, int(y // STEP)), min(R.mv.shape[1] - 1, int(x // STEP))]; age = (now - R.t) / 60
    def falls(m):
        b, sn = R.around(y - vy * (m + age), x - vx * (m + age), 1.5 + .08 * m); wet = b >= (8 if sn else 18)
        return (wet.size and wet.mean() >= .4) and (float(np.percentile(b, 75)), "Snow" if sn else "Rain")
    here, _ = R.around(y, x, 3)
    if falls(0) or here.size and (here >= 12).mean() > .15: return ("wet",)
    for m in range(5, 36, 5):
        a = falls(m)
        if a and falls(m + 5): return m, a[1], a[0]           # two steps in a row: a lone echo is often gone by then
    return None

def soon_note(p, hit, now):
    m, kind, z = hit; hard = "" if 20 <= z < 38 else "Light " if z < 20 else "Heavy "; k = hard + (kind.lower() if hard else kind)
    return {"title": f"{k} starting soon", "body": f"Within about {m} minutes in {p['n']}, {p['st']}, going by radar.", "place": p["id"], "urgent": False, "until": now + 1200, "what": None}


def hello_note(p, now):
    more = len(p["places"]) - 1; where = f"{p['places'][0]['n']}, {p['places'][0]['st']}" + (f" and {more} more place{'s' * (more > 1)}" if more else "")
    return {"title": "Alerts are on", "body": f"You'll hear from us here about {where}, even when the app is closed.", "place": p["places"][0]["id"], "urgent": False, "until": now + 86400, "what": "hello"}


# ------------------------------------------------------------------ the morning summary, and "tomorrow's forecast changed"
class Forecasts:
    """The weather service's forecast for a place, kept a while so phones in one town share a request."""
    def __init__(self, store): self.store, self.kept = store, {}

    def _json(self, url, keep):
        got = self.kept.get(url); now = time.time()
        if got and now - got[0] < keep: return got[1]
        if len(self.kept) > 3000: self.kept.clear()
        for last in (0, 1):                                  # weather.gov often fails once, then answers
            try: r = WEB.get(url, timeout=20); r.raise_for_status(); break
            except Exception:
                if last: raise
                time.sleep(1)
        q = r.json()["properties"]; q = {"periods": q["periods"]} if "periods" in q else {k: q.get(k, {}).get("values", []) for k in ("maxTemperature", "snowfallAmount")}
        self.kept[url] = (now, q); return q

    def url(self, p):
        spot = f"{p['la']},{p['lo']}"; got = self.store.run("SELECT url FROM grid WHERE spot=?", spot)
        if got: return got[0][0]
        r = WEB.get(f"{NWS}/points/{spot}", timeout=20); r.raise_for_status(); u = r.json()["properties"]["forecastGridData"]
        self.store.run("INSERT OR REPLACE INTO grid VALUES(?,?,?)", spot, u, int(time.time())); return u

    def periods(self, p): return self.canada(p) if canada.here(p) else self._json(self.url(p) + "/forecast", 1200)["periods"]

    def canada(self, p):
        i, tz = canada.site(p); got = self.kept.get(i); now = time.time()
        if got and now - got[0] < 1200: return got[1]
        for last in (0, 1):
            try: r = WEB.get(f"{canada.ECC}citypageweather-realtime/items/{i}?f=json", timeout=20); r.raise_for_status(); break
            except Exception:
                if last: raise
                time.sleep(1)
        self.kept[i] = (now, canada.periods(r.json()["properties"], tz)); return self.kept[i][1]

    def day(self, p, day, tz):
        """(high in F, snow in inches) for one local day; None for what the forecast doesn't reach, and for snow in Canada, where the forecast has no amounts to compare."""
        if canada.here(p): return next((x["temperature"] for x in self.canada(p) if x["isDaytime"] and dt.datetime.fromisoformat(x["startTime"]).date() == day), None), None
        q = self._json(self.url(p), 3000); a = dt.datetime.combine(day, dt.time(), tz).timestamp(); b = dt.datetime.combine(day + dt.timedelta(days=1), dt.time(), tz).timestamp()
        hi = next((v["value"] * 1.8 + 32 for v in q["maxTemperature"] if v["value"] is not None and dt.datetime.fromtimestamp(span(v)[0], tz).date() == day), None)
        S = [(*span(v), v["value"] or 0) for v in q["snowfallAmount"]]
        snow = sum(v * max(0, min(y, b) - max(x, a)) / (y - x) for x, y, v in S) / 25.4 if S and max(s[1] for s in S) >= b else None
        return hi, snow

def span(v):
    """(start, end) of "2026-12-27T06:00:00+00:00/PT6H"."""
    t, d = v["validTime"].split("/"); m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?", d); a = dt.datetime.fromisoformat(t).timestamp()
    return a, a + int(m[1] or 0) * 86400 + int(m[2] or 0) * 3600 + int(m[3] or 0) * 60

def deg(f, c): return f"{round((f - 32) / 1.8 if c else f)}°"

def daily_note(p, periods, c, now):
    """Today and tonight in two short sentences; from the evening on it's tonight and tomorrow."""
    L = [x for x in periods if dt.datetime.fromisoformat(x["endTime"]).timestamp() > now + 5400][:2]
    if not L: return None
    def say(x):
        w = x["shortForecast"]; pop = (x.get("probabilityOfPrecipitation") or {}).get("value") or 0
        return f"{x['name']}: {w[:1].lower() + w[1:].lower()}, {'high' if x['isDaytime'] else 'low'} {deg(x['temperature'], c)}" + (f", {pop}% chance of rain or snow." if pop >= 20 else ".")
    a = L[0]; return {"title": f"{p['n']}: {'high' if a['isDaytime'] else 'low'} {deg(a['temperature'], c)} {'today' if a['isDaytime'] else 'tonight'}", "body": " ".join(map(say, L))[:230], "place": p["id"], "open": "#forecast", "urgent": False, "until": now + 7200}

def shift_note(p, was, new, c, now):
    """A note when tomorrow's high moved 8°F or more, or its snow by 2 inches or more; None when it didn't."""
    say = []; amount = lambda s: "none" if s < .1 else (f"{s * 2.54:.0f} cm" if s * 2.54 >= 1 else "under 1 cm") if c else "under 1 in" if s < 1 else f"{s:.0f} in"
    if None not in (was[0], new[0]) and abs(new[0] - was[0]) >= 8: say.append(f"High {deg(new[0], c)}, was {deg(was[0], c)}.")
    if None not in (was[1], new[1]) and abs(new[1] - was[1]) >= 2: say.append(f"Snow {amount(new[1])}, was {amount(was[1])}.")
    return {"title": f"Tomorrow's forecast changed: {p['n']}, {p['st']}", "body": " ".join(say), "place": p["id"], "open": "#forecast#changed", "urgent": False, "until": now + 10800} if say else None


# ------------------------------------------------------------------ the loops
class Sender:
    def __init__(self, store, apple): self.store, self.apple, self.scan, self.areas, self.ca = store, apple, 0, {}, 0

    def deliver(self, token, note, what):
        ok = self.apple.send(token, note)
        if ok is None: self.store.forget(token)
        elif ok: self.store.mark(token, what)
        return ok

    def hello(self, now):
        """Once for a phone, right after alerts are turned on, so its owner sees that they work."""
        return sum(bool(self.deliver(f["token"], hello_note(f, now), "hello")) for f in self.store.phones() if f["places"] and not self.store.was_sent(f["token"], "hello"))

    def alerts(self, A, now):
        n = 0
        for f in self.store.phones():
            for note in alert_notes(self.store, f, A, now):
                ok = self.deliver(f["token"], note, note["what"]); n += bool(ok)
                if ok is None: break
        return n

    def canada(self, now):
        """Canada's alerts, every two minutes while a phone has a place there. Their names have no number in them, so one that has been over for 6 hours is forgotten and the next one is sent."""
        if now - self.ca < 110 or not any(canada.here(p) for f in self.store.phones() for p in f["places"]): return 0
        A = canada.active(WEB, now); self.ca = now; on = {a["key"] for a in A}
        for (what,) in self.store.run("SELECT DISTINCT what FROM sent WHERE what LIKE '%|ca|%'"):
            if what.split("|", 1)[1] in on: self.store.run("UPDATE sent SET at=? WHERE what=?", int(now), what)
        self.store.run("DELETE FROM sent WHERE what LIKE '%|ca|%' AND at<?", int(now) - 6 * 3600)
        return self.alerts(A, now)

    def soon(self, R, now, area=None):
        """Not sent again at that place until it has been dry for 90 minutes. Checked on Dec 25 2026 against what the radar showed next: it came
        true about 4 times in 5, usually a few minutes early. Waiting for a second scan to agree didn't make it righter and missed more."""
        n = 0; seen = {}
        for f in self.store.phones():
            if not f["soon"] or quiet(f, now): continue
            for p in f["places"]:
                if AREA.get(p["st"]) != area: continue
                k = (p["la"], p["lo"])
                if k not in seen: seen[k] = starts(R, *k, now)
                hit, what = seen[k], f"soon|{p['id']}"
                if not hit: continue
                last = self.store.run("SELECT at FROM sent WHERE token=? AND what=?", f["token"], what); recent = last and last[0][0] > now - 5400
                if hit[0] == "wet": self.store.run("INSERT OR REPLACE INTO sent VALUES(?,?,?)", f["token"], what, int(now)); continue
                if recent: self.store.run("UPDATE sent SET at=? WHERE token=? AND what=?", int(now), f["token"], what); continue
                if self.deliver(f["token"], soon_note(p, hit, now), what): n += 1
        return n

    def daily(self, F, now):
        """Once a day, in the hour the phone asked for, about its first place."""
        n = 0
        for f in self.store.phones():
            if f.get("daily") is None or not f["places"]: continue
            t = dt.datetime.fromtimestamp(now, ZoneInfo(f["tz"])); what = f"daily|{t.date()}"
            if t.hour != f["daily"] or self.store.was_sent(f["token"], what): continue
            try: note = daily_note(f["places"][0], F.periods(f["places"][0]), f.get("c"), now)
            except Exception as e: log("summary forecast failed:", type(e).__name__); continue       # tried again a minute later, for the rest of the hour
            if note: n += bool(self.deliver(f["token"], note, what))
        return n

    def shift(self, F, now):
        """Compares tomorrow with what this phone was last told, or with the first forecast seen for that day. From 7 AM to 9 PM only."""
        n = 0
        for f in self.store.phones():
            if not f.get("shift") or not f["places"] or quiet(f, now): continue
            tz = ZoneInfo(f["tz"]); t = dt.datetime.fromtimestamp(now, tz); p = f["places"][0]
            if not 7 <= t.hour < 21: continue
            for ahead in (1, 2):                              # the day after tomorrow is only remembered, so a change overnight counts
                day = t.date() + dt.timedelta(days=ahead)
                try: new = F.day(p, day, tz)
                except Exception as e: log("tomorrow's forecast failed:", type(e).__name__); break
                spot = f"{p['id']}|{p['la']},{p['lo']}"; got = self.store.run("SELECT hi, snow FROM told WHERE token=? AND place=? AND day=?", f["token"], spot, str(day)); was = got[0] if got else (None, None)
                note = shift_note(p, was, new, f.get("c"), now) if ahead == 1 else None
                if note:
                    ok = self.deliver(f["token"], note, f"shift|{day}"); n += bool(ok)
                    if ok is None: break
                    if not ok: continue
                keep = new if note else tuple(a if a is not None else b for a, b in zip(was, new))
                if keep != tuple(was): self.store.run("INSERT OR REPLACE INTO told VALUES(?,?,?,?,?,?)", f["token"], spot, str(day), *keep, int(now))
        return n

    def calm(self):
        """The loop for what isn't urgent."""
        F = Forecasts(self.store); k = 0
        while True:
            t = time.time()
            for name, go in (("morning summaries", self.daily), ("forecast changes", self.shift if k % 20 == 0 else None)):
                if not go: continue
                try:
                    n = go(F, t)
                    if n: log(n, name, "sent")
                except Exception as e: log(name, "failed:", type(e).__name__, str(e)[:200]); traceback.print_exc()
            k += 1; time.sleep(max(5, 60 - (time.time() - t)))

    def step(self):
        now = time.time()
        if not self.store.run("SELECT 1 FROM phone LIMIT 1"): return
        try:
            n = self.hello(now)
            if n: log(n, "new phones told that alerts are on")
        except Exception as e: log("first message failed:", type(e).__name__, str(e)[:200])
        try:
            n = self.alerts(active(), now)
            if n: log(n, "alerts sent")
        except Exception as e: log("alerts failed:", type(e).__name__, str(e)[:200])
        try:
            n = self.canada(now)
            if n: log(n, "alerts sent, Canada")
        except Exception as e: log("Canada's alerts failed:", type(e).__name__, str(e)[:200])
        try:
            S = json.loads(stored("index.json"))["s"]
            if S and S[-1][0] != self.scan and now - S[-1][0] < 900:
                self.scan = S[-1][0]; n = self.soon(Radar(S[-1]), now)
                if n: log(n, "rain or snow soon sent")
        except Exception as e: log("rain or snow soon failed:", type(e).__name__, str(e)[:200]); traceback.print_exc()
        for area in {AREA.get(p["st"]) for f in self.store.phones() if f["soon"] for p in f["places"]} - {None}:
            if now - self.areas.get(area, 0) < 230: continue
            self.areas[area] = now
            try:
                n = self.soon(AreaRadar(area, now), now, area)
                if n: log(n, "rain or snow soon sent,", area)
            except Exception as e: log("rain or snow soon failed:", area, type(e).__name__, str(e)[:200])


def subscriptions(s3, tidy=None):
    """Plus (server/plus.py) at the start, and every 10 minutes after it is on. Whatever goes wrong there never stops the alerts."""
    try:
        if tidy is None or plus_key.sent(s3): plus.start(STATE, s3)
        if tidy and plus.P: plus.P.tidy()
    except Exception as e: log("Plus failed:", type(e).__name__, str(e)[:200])

def main():
    global S3
    s3 = S3 = alerts_key.r2(); request(s3); key = alerts_key.fetch(STATE, s3)
    if not key: log("waiting for Apple's push key")
    while not key: time.sleep(60); key = alerts_key.fetch(STATE, s3) if alerts_key.sent(s3) else None
    if not CERT.exists(): log("waiting for the certificate")
    while not CERT.exists(): time.sleep(60)
    newer(); subscriptions(s3); store = Store(STATE / "alerts.db"); s = Sender(store, Apple(key)); serve(store); threading.Thread(target=s.calm, daemon=True).start(); log("running,", len(store.phones()), "phones"); k = 0; put = None
    while True:
        t = time.time(); s.step()
        if k % 720 == 0: store.tidy()
        if plus.P and k % 10 == 5: subscriptions(s3, k % 720 == 5)
        if plus.P and k % 10 == 7: week.step(STATE)
        try: put = publish(store, s3, put)
        except Exception as e: log("couldn't save the app page's counts:", type(e).__name__)
        try:
            if k % 10 == 9 and alerts_key.sent(s3): log("a new push key is here, starting again"); return
        except Exception as e: log("couldn't look for a new key:", type(e).__name__)
        k += 1; time.sleep(max(5, 60 - (time.time() - t)))

if __name__ == "__main__": main()
