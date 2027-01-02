"""Plus: who has paid for our own AI model. OFF until server/plus.json says "on": true; while it is off every /v1/plus/ address answers 404 and nothing is stored.

It runs inside alerts.py's HTTPS server (alerts.communicatewx.com:8443). Everything is a POST with JSON in and out:
  /v1/plus/start   {}                      a one-time number for a Google or Apple sign-in
  /v1/plus/idp     {"with", "key", "id_token"}   what Google or Apple signed about who this is; gives this phone or browser its token. Nothing is emailed, so a rush of people can't run into a limit
  /v1/plus/code    {"email"}               emails a 6-digit code that works for 10 minutes
  /v1/plus/signin  {"email", "code"}       gives this phone or browser its token
  /v1/plus/apple   {"jws", "token"?}       a purchase the iPhone app made (StoreKit 2's signed transaction). Works without an email; with a token it joins that account
  /v1/plus/me      {"token"}               is it paid, until when, and where it was bought
  /v1/plus/files   {"token", "keys"}       addresses for the locked map files (scripts/blend/lock.py), for people who have Plus
  /v1/plus/widget  {"key"}                 is the $15 website widget with this key paid for (site/mybox.js asks)
  /v1/plus/out     {"token"}               signs out
  /v1/plus/delete  {"token", "sure"?}      deletes the account
  /v1/plus/stripe, /v1/plus/apple-note     Stripe and Apple telling us about payments, renewals, cancelled plans and refunds

The website widget ($15 a month, "widget_links" and "widget_prices" in plus.json) has no account: whoever buys it gets a key by email, and the key goes in the widget's address. Its payments are kept with a "w:" in front, so they never give anyone Plus.

Kept in STATE/plus.db: an email address (none with Apple), Google's or Apple's number for the person, the payment's number at Stripe or Apple and until when it is paid. No names, no cards. Tokens and codes are kept only as hashes.
Money is only believed when Stripe's or Apple's signature on it is right. To refund someone on Stripe, cancel the subscription right away there too: that is what ends Plus.
The product numbers and the switch are in server/plus.json; the secrets come sealed through server/plus_key.py.
Tests: python server/test_plus.py"""
import base64, datetime as dt, hashlib, hmac, json, os, pathlib, re, secrets, smtplib, sqlite3, ssl, threading, time, urllib.request
from email.message import EmailMessage

HERE = pathlib.Path(__file__).parent
BUNDLE = "com.communicateweather.app"
APPLE_ROOT = "63343abfb89a6a03ebb57e9b3f5fa7be7c4f5c756f3017b3a8c488c3653e9179"      # Apple Root CA - G3, SHA-256, from support.apple.com/en-ae/149945
DAY = 86400; CODE_TIME = 600; TRIES = 5; CODES_HOUR = 5; MAILS_DAY = 400; FRESH = 900; DEVICES = 8; IDLE = 180 * DAY; LINK_TIME = 3600; KEPT = 14
KEYS = re.compile(r"(aimodel|aimodel-hr)/[A-Za-z0-9_./-]{1,200}\.(pk|json)")
MAPS = os.environ.get("R2_PUBLIC_URL", "https://maps.communicatewx.com").rstrip("/")
IDP = {"google": (("https://accounts.google.com", "accounts.google.com"), "https://www.googleapis.com/oauth2/v3/certs"), "apple": (("https://appleid.apple.com",), "https://appleid.apple.com/auth/keys")}      # who signs, and their public keys
HOOK = "https://alerts.communicatewx.com:8443/v1/plus/stripe"      # where Stripe sends its messages
PAGE = "https://communicatewx.com/pricing.html#website="      # the widget's key goes behind it (site/pricing.js)
CANCEL = "https://billing.stripe.com/p/login/9B6aEYa6RcUPc71e1TaEE00"
OVER = 1 << 62                                         # the time stamp of a Stripe plan that has ended: nothing later can bring that one back
P = None                                               # the running Plus, or None while it is off


def log(*a): print(dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S"), "alerts: plus:", *a, flush=True)
def h(x): return hashlib.sha256(x.encode()).hexdigest()

class No(Exception):
    """An answer other than yes: the HTTP code and a word the page can act on."""
    def __init__(self, code, why): super().__init__(why); self.code, self.why = code, why


# ------------------------------------------------------------------ is it really from Stripe or Apple?
def stripe_event(body, header, secret, now=None):
    """Stripe's message, once its signature is right and less than 5 minutes old."""
    parts = [x.strip().partition("=") for x in (header or "").split(",")]
    t = next((v for k, _, v in parts if k == "t"), ""); good = hmac.new(secret.encode(), t.encode() + b"." + body, hashlib.sha256).hexdigest().encode()
    if not secret or not re.fullmatch(r"[0-9]{1,12}", t) or not any(hmac.compare_digest(good, v.encode()) for k, _, v in parts if k == "v1"): raise No(400, "signature")
    if abs((now or time.time()) - int(t)) > 300: raise No(400, "old")
    return json.loads(body)

def apple_signed(jws, root=APPLE_ROOT):
    """What Apple signed. The three certificates that come with it must lead to Apple's own root, and the first two must be the App Store's kind."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, utils
    b = lambda x: base64.urlsafe_b64decode(x + "=" * (-len(x) % 4))
    try:
        head, body, sig = jws.split("."); H, J, sig = json.loads(b(head)), json.loads(b(body)), b(sig)
        if H["alg"] != "ES256" or len(H["x5c"]) != 3 or len(sig) != 64: raise ValueError("shape")
        leaf, mid, top = C = [x509.load_der_x509_certificate(base64.b64decode(x)) for x in H["x5c"]]
        if top.fingerprint(hashes.SHA256()).hex() != root: raise ValueError("root")
        leaf.verify_directly_issued_by(mid); mid.verify_directly_issued_by(top)
        if not mid.extensions.get_extension_for_class(x509.BasicConstraints).value.ca: raise ValueError("ca")
        leaf.extensions.get_extension_for_oid(x509.ObjectIdentifier("1.2.840.113635.100.6.11.1")); mid.extensions.get_extension_for_oid(x509.ObjectIdentifier("1.2.840.113635.100.6.2.1"))
        at = dt.datetime.fromtimestamp(J["signedDate"] / 1000, dt.timezone.utc)
        if not all(c.not_valid_before_utc <= at <= c.not_valid_after_utc for c in C) or at.timestamp() > time.time() + 600: raise ValueError("date")
        leaf.public_key().verify(utils.encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")), f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256()))
        return J
    except Exception: raise No(400, "signature")


class Keys:
    """Google's and Apple's public keys, kept for an hour. A key we haven't seen asks for them again, at most once a minute."""
    def __init__(self): self.have, self.lock = {}, threading.Lock()
    @staticmethod
    def get(url):
        with urllib.request.urlopen(url, timeout=8) as r: return json.loads(r.read(200000))["keys"]
    def find(self, who, kid):
        with self.lock:
            at, K = self.have.get(who, (0, {})); old = time.time() - at
            if old > 3600 or kid not in K and old > 60:
                try: K = {k["kid"]: k for k in self.get(IDP[who][1]) if k.get("kty") == "RSA"}; self.have[who] = (time.time(), K)
                except Exception as x:
                    log(f"{who}'s keys didn't load, failed:", type(x).__name__)
                    if kid not in K: raise No(503, "keys")
                    self.have[who] = (time.time() - 3540, K)      # the ones we have still work: try again in a minute
        if kid not in K: raise No(400, "signature")
        return K[kid]

def idp_signed(who, token, key, aud, keys):
    """What Google or Apple signed about a person: for this site, just now, and for the sign-in that was started with this key."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    b = lambda x: base64.urlsafe_b64decode(x + "=" * (-len(x) % 4))
    try:
        if len(token) > 8000: raise ValueError("size")
        head, body, sig = token.split("."); H, J = json.loads(b(head)), json.loads(b(body))
        if H["alg"] != "RS256": raise ValueError("alg")
        k = keys.find(who, str(H["kid"])); n, e = (int.from_bytes(b(k[x]), "big") for x in "ne")
        rsa.RSAPublicNumbers(e, n).public_key().verify(b(sig), f"{head}.{body}".encode(), padding.PKCS1v15(), hashes.SHA256()); now = time.time()
        if J["iss"] not in IDP[who][0] or not aud or J["aud"] != aud or not J["sub"] or J["exp"] < now or not now - FRESH < J["iat"] < now + 120: raise ValueError("claims")
        if not hmac.compare_digest(str(J["nonce"]).encode(), h(key).encode()): raise ValueError("nonce")
        return J
    except No: raise
    except Exception: raise No(400, "signature")


# ------------------------------------------------------------------ who has paid
class Plus:
    def __init__(self, path, conf, s3=None, root=APPLE_ROOT):
        self.conf, self.s3, self.root, self.lock, self.keys = conf, s3, root, threading.RLock(), Keys()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS person(id TEXT PRIMARY KEY, email TEXT UNIQUE, at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS way(id TEXT PRIMARY KEY, person TEXT NOT NULL, email TEXT);
            CREATE TABLE IF NOT EXISTS used(hash TEXT PRIMARY KEY, at INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS way_person ON way(person);
            CREATE TABLE IF NOT EXISTS code(email TEXT PRIMARY KEY, hash TEXT NOT NULL, at INTEGER NOT NULL, tries INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS mail(email TEXT, at INTEGER); CREATE INDEX IF NOT EXISTS mail_email ON mail(email, at);
            CREATE TABLE IF NOT EXISTS device(hash TEXT PRIMARY KEY, person TEXT, sub TEXT, at INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS sub(id TEXT PRIMARY KEY, person TEXT, renews INTEGER);
            CREATE TABLE IF NOT EXISTS paid(id TEXT PRIMARY KEY, sub TEXT NOT NULL, until INTEGER NOT NULL, stamp INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS widget(sub TEXT PRIMARY KEY, key TEXT NOT NULL UNIQUE, mailed INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS device_person ON device(person); CREATE INDEX IF NOT EXISTS device_sub ON device(sub); CREATE INDEX IF NOT EXISTS sub_person ON sub(person); CREATE INDEX IF NOT EXISTS paid_sub ON paid(sub);""")

    def run(self, sql, *a):
        with self.lock: return self.db.execute(sql, a).fetchall()

    # ---- people and their phones
    def person(self, email):
        self.run("INSERT OR IGNORE INTO person VALUES(?,?,?)", secrets.token_hex(12), email, int(time.time()))
        return self.run("SELECT id FROM person WHERE email=?", email)[0][0]

    def device(self, person=None, sub=None):
        """A new token. Someone's ninth device signs their oldest one out, so one payment can't be handed around."""
        t = secrets.token_urlsafe(32); now = int(time.time())
        with self.lock:
            self.run("INSERT INTO device VALUES(?,?,?,?)", h(t), person, sub, now); col, who = ("person", person) if person else ("sub", sub)
            self.run(f"DELETE FROM device WHERE {col}=? AND rowid NOT IN (SELECT rowid FROM device WHERE {col}=? ORDER BY at DESC, rowid DESC LIMIT {DEVICES})", who, who)
        return t

    def who(self, token):
        r = self.run("SELECT person, sub, at FROM device WHERE hash=?", h(token)) if isinstance(token, str) and token else []
        if not r: raise No(401, "signin")
        now = int(time.time())
        if now - r[0][2] > 3600: self.run("UPDATE device SET at=? WHERE hash=?", now, h(token))
        return r[0][:2]

    def state(self, person, sub):
        r = self.run("SELECT s.id, s.renews, MAX(p.until) FROM sub s JOIN paid p ON p.sub=s.id WHERE s.person=? OR s.id=? GROUP BY s.id ORDER BY 3 DESC LIMIT 1", person, sub)
        email = self.run("SELECT email FROM person WHERE id=? AND email IS NOT NULL UNION ALL SELECT email FROM way WHERE person=? AND email IS NOT NULL", person, person); W = self.run("SELECT id FROM way WHERE person=? ORDER BY rowid DESC", person); on = bool(r) and r[0][2] + (2 * DAY if r[0][0][0] == "s" else 0) > time.time()      # Stripe charges a renewal up to a day after the old month ends
        if not on:                                           # our own account ("free" in plus.json) and testers ("free_sealed", see plus_key.py). Only an address proven by an emailed code or by Google counts: the person table has those, and a Google sign-in with an address of another mail service keeps it in way
            own = self.run("SELECT email FROM person WHERE id=? UNION SELECT email FROM way WHERE person=? AND id LIKE 'google:%'", person, person); free = self.conf.get("free", []); on = any(e in free for e, in own if e)
            if on: r = [("free", None, None)]
        return {"plus": on, "until": r[0][2] if on else None, "renews": None if not on or r[0][1] is None else bool(r[0][1]), "via": {"a": "apple", "f": "free"}.get(r[0][0][0], "stripe") if on else None, "email": email[0][0] if email else None, "with": [w[0].partition(":")[0] for w in W], "id": person}      # the id goes with them to the payment page (client_reference_id)

    # ---- signing in
    @staticmethod
    def email(x):
        x = x.strip().lower() if isinstance(x, str) else ""
        if len(x) > 254 or not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", x): raise No(400, "email")
        return x

    def start(self, j):
        """The page keeps the key and sends the nonce along to Google or Apple, who sign it: a sign-in that somebody else started can't be used here."""
        k = secrets.token_urlsafe(32); return {"key": k, "nonce": h(k)}

    def idp(self, j):
        w, key = j["with"], str(j["key"])
        if w not in IDP or not self.conf.get(w): raise No(400, "with")
        J = idp_signed(w, str(j["id_token"]), key, self.conf[w], self.keys); now = int(time.time()); way = f"{w}:{J['sub']}"; e = None
        if J.get("email") and J.get("email_verified") in (True, "true"):
            try: e = self.email(J["email"])
            except No: pass
        with self.lock:
            if self.run("SELECT 1 FROM used WHERE hash=?", h(key)): raise No(400, "expired")
            self.run("INSERT INTO used VALUES(?,?)", h(key), now); r = self.run("SELECT person FROM way WHERE id=?", way)
            if r: p = r[0][0]
            elif e and w == "google" and (e.endswith("@gmail.com") or J.get("hd")): p = self.person(e)      # the only addresses Google runs itself, so only these join an account made with an emailed code
            else: p = secrets.token_hex(12); self.run("INSERT INTO person VALUES(?,NULL,?)", p, now)
            self.run("INSERT INTO way VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET email=COALESCE(excluded.email, email)", way, p, e)
        return {"token": self.device(person=p), **self.state(p, None)}

    def code(self, j):
        e = self.email(j["email"]); now = int(time.time()); c = f"{secrets.randbelow(10 ** 6):06d}"
        with self.lock:
            self.run("DELETE FROM mail WHERE at<?", now - DAY)
            if self.run("SELECT COUNT(*) FROM mail WHERE email=? AND at>?", e, now - 3600)[0][0] >= CODES_HOUR: raise No(429, "wait")
            if self.run("SELECT COUNT(*) FROM mail")[0][0] >= MAILS_DAY: log("failed: the most emails for one day was reached"); raise No(503, "mail")
            self.run("INSERT INTO mail VALUES(?,?)", e, now); self.run("INSERT OR REPLACE INTO code VALUES(?,?,?,0)", e, h(e + c), now)
        try: self.post(e, c)
        except Exception as x: log("a code couldn't be emailed, failed:", type(x).__name__); raise No(503, "mail")
        return {}

    def post(self, to, code):
        self.send(to, f"{code} is your CommunicateWeather code", f"Your sign-in code is {code}\n\nIt works for 10 minutes. If you didn't ask for it, you can ignore this email.\n\nCommunicateWeather\nhttps://communicatewx.com\n")

    def post_key(self, to, key):
        self.send(to, "Your website weather widget", f"""Thanks for buying the CommunicateWeather website widget.

Open this link to pick your town, name and color. Then copy the code it makes and paste it into your website:
{PAGE}{key}

Keep this email. The link works again whenever you want to change something, and only your widget should use it.

To cancel or change your card: {CANCEL}
Need a hand? Just reply to this email.

CommunicateWeather
https://communicatewx.com
""")

    def send(self, to, subject, text):
        m = EmailMessage(); m["Subject"] = subject; m["From"] = self.conf["mail_from"]; m["To"] = to; m.set_content(text)
        with self.mailer() as s: s.send_message(m)

    def mailer(self):
        s = smtplib.SMTP(self.conf["mail_host"], self.conf["mail_port"], timeout=15)
        try: s.starttls(context=ssl.create_default_context()); s.login(self.conf["mail_user"], self.conf["mail_pass"]); return s
        except Exception: s.close(); raise

    def mail_check(self):
        """Signs in to the email sender without sending anything, so the log says if codes can go out."""
        try:
            with self.mailer(): log("the code emails' sign-in works")
        except Exception as x: log("the code emails' sign-in failed:", type(x).__name__)

    def rehearse(self):
        """Buys and cancels Plus with this server's real secrets, in a list that is thrown away: no account, payment or email is touched. The log says if each step works."""
        import urllib.error
        t = Plus(":memory:", self.conf, self.s3, self.root); mail = []; t.post = t.post_key = lambda to, c: mail.append(c); now = int(time.time()); who = "rehearsal@example.com"; step = "the emailed code"
        def sign(ev): b = json.dumps(ev).encode(); return b, f"t={now},v1=" + hmac.new(self.conf.get("stripe_secret", "").encode(), b"%d." % now + b, hashlib.sha256).hexdigest()
        def plan(kind, at, price=None, **k): t.stripe(*sign({"type": "customer.subscription." + kind, "created": now + at, "data": {"object": {"id": "sub_rehearsal", "status": "active", "items": {"data": [{"price": {"id": price, "product": None if price else self.conf["stripe_product"]}, "current_period_start": now, "current_period_end": now + 30 * DAY}]}, **k}}}))
        def want(on, renews=None):
            m = t.me(me)
            if (m["plus"], m["renews"]) != (on, renews): raise ValueError("state")
        try:
            t.code({"email": who}); a = t.signin({"email": who, "code": mail[0]}); me = {"token": a["token"]}; want(False)
            step = "buying"
            for link in self.conf["stripe_links"]: t.stripe(*sign({"type": "checkout.session.completed", "created": now, "data": {"object": {"payment_link": link, "subscription": "sub_rehearsal", "client_reference_id": a["id"], "customer_details": {"email": "other@example.com"}}}}))
            plan("created", 0); want(True, True)
            step = "the locked maps"; top = "aimodel/h/cwxai/"; b = os.environ.get("R2_BUCKET", "wyattsweather")
            run = max(x["Prefix"] for x in self.s3.list_objects_v2(Bucket=b, Prefix=top, Delimiter="/")["CommonPrefixes"]); X = json.loads(self.s3.get_object(Bucket=b, Key=run + "index.json")["Body"].read())
            k = f"{run}{X['more'][max(X['more'], key=int)][0]}.pk"; self.s3.head_object(Bucket=b, Key=t.files({**me, "keys": [k]})["urls"][k][len(MAPS) + 1:])
            step = "cancelling"; plan("updated", 1, cancel_at_period_end=True); want(True, False); plan("deleted", 2, status="canceled"); want(False)
            try: t.files({**me, "keys": [k]}); raise ValueError("still open")
            except No as x:
                if x.why != "plus": raise
            step = "the website widget"
            for link, price in zip(self.conf.get("widget_links", []), self.conf.get("widget_prices", [])):
                t.stripe(*sign({"type": "checkout.session.completed", "created": now, "data": {"object": {"payment_link": link, "subscription": "sub_rehearsal", "customer_details": {"email": "shop@example.com"}}}})); key = {"key": mail[-1]}
                plan("created", 0, price); on = t.widget(key)["on"]; want(False); plan("deleted", 2, price, status="canceled")
                if not on or t.widget(key)["on"]: raise ValueError("state")
            step = "deleting"; t.delete(me); log("rehearsal: the emailed code, buying, the locked maps, cancelling, the website widget and deleting all work")
        except Exception as x: log(f"rehearsal: {step} failed:", type(x).__name__, x if isinstance(x, (No, ValueError, KeyError)) else "")
        finally: t.db.close()
        try:                                                 # a message signed like Stripe's, sent to the address Stripe uses. It is about nothing, so nothing changes
            body, sig = sign({"type": "rehearsal", "data": {"object": {}}})
            with urllib.request.urlopen(urllib.request.Request(HOOK, body, {"Stripe-Signature": sig, "User-Agent": "CommunicateWeather"}), timeout=15) as r: log("rehearsal: a signed message to Stripe's address got", r.status)
        except Exception as x: log("rehearsal: a signed message to Stripe's address failed:", x.code if isinstance(x, urllib.error.HTTPError) else type(x).__name__)

    def signin(self, j):
        e = self.email(j["email"]); c = re.sub(r"\s", "", str(j["code"])); now = int(time.time())
        with self.lock:                                       # counted before it is looked at, so guesses sent together don't get extra tries
            self.run("UPDATE code SET tries=tries+1 WHERE email=?", e); r = self.run("SELECT hash, at, tries FROM code WHERE email=?", e)
            if not r or now - r[0][1] > CODE_TIME or r[0][2] > TRIES: raise No(400, "expired")
            if not hmac.compare_digest(r[0][0], h(e + c)): raise No(400, "code")
            self.run("DELETE FROM code WHERE email=?", e); p = self.person(e)
        return {"token": self.device(person=p), **self.state(p, None)}

    def me(self, j): return self.state(*self.who(j["token"]))
    def out(self, j): self.run("DELETE FROM device WHERE hash=?", h(str(j["token"]))); return {}

    def delete(self, j):
        """Deletes the email, or the Google or Apple sign-in, and signs every device out. A Stripe plan would go on charging, so that has to be cancelled first, or the person has to say they are sure."""
        p, _ = self.who(j["token"])
        if not p: return self.out(j)
        s = self.state(p, None)
        if s["via"] == "stripe" and s["renews"] and j.get("sure") is not True: raise No(409, "cancel")
        with self.lock:
            e = self.run("SELECT email FROM person WHERE id=?", p)[0][0]
            for t in ("code", "mail"): self.run(f"DELETE FROM {t} WHERE email=?", e)
            self.run("UPDATE sub SET person=NULL WHERE person=?", p); self.run("DELETE FROM device WHERE person=?", p); self.run("DELETE FROM way WHERE person=?", p); self.run("DELETE FROM person WHERE id=?", p)
        return {}

    # ---- payments
    def put(self, i, sub, until, stamp, renews=None):
        """One payment's end date. Messages can come late or twice, so an older one never replaces a newer one."""
        with self.lock:
            self.run("INSERT OR IGNORE INTO sub VALUES(?,NULL,NULL)", sub)
            r = self.run("SELECT stamp, until FROM paid WHERE id=?", i)
            if r and (stamp, until) < r[0]: return
            self.run("INSERT OR REPLACE INTO paid VALUES(?,?,?,?)", i, sub, int(until), stamp)
            if renews is not None: self.run("UPDATE sub SET renews=? WHERE id=?", int(renews), sub)

    def stripe(self, body, header):
        ev = stripe_event(body, header, self.conf.get("stripe_secret", "")); o = ev["data"]["object"]; kind = ev["type"]
        if kind == "checkout.session.completed":              # who bought it: the account that opened the payment page, or the email typed there
            if o.get("payment_link") in self.conf.get("widget_links", []) and o.get("subscription"): return self.sold(o)
            if o.get("payment_link") not in self.conf["stripe_links"] or not o.get("subscription"): return {}
            sub = "s:" + o["subscription"]; ref = o.get("client_reference_id")
            with self.lock:
                p = ref if ref and self.run("SELECT 1 FROM person WHERE id=?", ref) else self.person(self.email((o.get("customer_details") or {}).get("email")))
                self.run("INSERT OR IGNORE INTO sub VALUES(?,NULL,NULL)", sub); self.run("UPDATE sub SET person=? WHERE id=? AND person IS NULL", p, sub)
        elif kind.startswith("customer.subscription."):
            items = [x for x in o["items"]["data"] if self.conf["stripe_product"] and x["price"]["product"] == self.conf["stripe_product"]]; shop = "s:"
            if not items: items = [x for x in o["items"]["data"] if x["price"].get("id") in self.conf.get("widget_prices", [])]; shop = "w:"
            if not items: return {}                           # something else sold from the same Stripe account
            end, start = (max(x.get(k) or o.get(k) or 0 for x in items) for k in ("current_period_end", "current_period_start"))      # newer Stripe versions keep these on the item
            sub, st = shop + o["id"], o["status"]
            if kind.endswith(".deleted") or st == "canceled": self.put(sub, sub, 0, OVER, False)
            else:
                until = end if st in ("active", "trialing") else start + 5 * DAY if st == "past_due" else 0      # with the 2 days in state(), a card that failed gets a week while Stripe tries it again
                self.put(sub, sub, until, ev["created"], not (o.get("cancel_at_period_end") or o.get("cancel_at")))
        return {}

    def sold(self, o):
        """Someone bought the website widget: makes its key and emails it. If the email can't go out Stripe gets an error, and sends its message again later."""
        sub = "w:" + o["subscription"]; to = self.email((o.get("customer_details") or {}).get("email"))
        self.put(sub, sub, time.time() + 3 * DAY, 0)           # works right away; Stripe's message about the plan itself, before or after this one, has the real date
        with self.lock:
            self.run("INSERT OR IGNORE INTO widget VALUES(?,?,0)", sub, secrets.token_hex(10)); key, mailed = self.run("SELECT key, mailed FROM widget WHERE sub=?", sub)[0]
            self.run("UPDATE widget SET mailed=1 WHERE sub=?", sub)
        if mailed: return {}
        try: self.post_key(to, key)
        except Exception as x: self.run("UPDATE widget SET mailed=0 WHERE sub=?", sub); log("a widget key couldn't be emailed, failed:", type(x).__name__); raise No(503, "mail")
        return {}

    def widget(self, j):
        r = self.run("SELECT p.until FROM widget w JOIN paid p ON p.sub=w.sub WHERE w.key=?", str(j["key"]))
        return {"on": bool(r) and r[0][0] + 2 * DAY > time.time()}      # the same two days as in state()

    def bought(self, jws):
        """Keeps one App Store payment. Returns its subscription's number."""
        t = apple_signed(jws, self.root)
        if t.get("bundleId") != BUNDLE or t.get("productId") not in self.conf["apple_products"] or t.get("environment") not in ("Production", "Sandbox"): raise No(400, "product")
        sub = "a:" + str(t["originalTransactionId"])          # Sandbox is TestFlight and Apple's own reviewers; those plans run out within minutes or days
        self.put(f"a:{t['transactionId']}", sub, 0 if t.get("revocationDate") else t["expiresDate"] // 1000, t["signedDate"]); return sub

    def apple(self, j):
        if len(str(j["jws"])) > 20000: raise No(400, "signature")
        p, tok = None, j.get("token")
        if tok:
            try: p, s0 = self.who(tok)
            except No: tok = None                             # signed out since: the purchase alone is enough
        sub = self.bought(str(j["jws"]))
        if p: self.run("UPDATE sub SET person=? WHERE id=?", p, sub)
        elif not tok or s0 != sub: tok = self.device(sub=sub)
        return {"token": tok, **self.state(p, None if p else sub)}

    def apple_note(self, j):
        n = apple_signed(str(j["signedPayload"]), self.root); d = n.get("data") or {}
        if n.get("notificationType") == "TEST" or not d.get("signedTransactionInfo"): return {}
        try: sub = self.bought(d["signedTransactionInfo"])
        except No as x:
            if x.why == "product": return {}
            raise
        if d.get("signedRenewalInfo"):
            r = apple_signed(d["signedRenewalInfo"], self.root)
            self.put("grace:" + sub, sub, (r.get("gracePeriodExpiresDate") or 0) // 1000, r["signedDate"], r.get("autoRenewStatus") == 1)
        return {}

    # ---- the locked files
    def files(self, j):
        if not self.state(*self.who(j["token"]))["plus"]: raise No(402, "plus")
        K = j["keys"]
        if not isinstance(K, list) or not 0 < len(K) <= 200 or not all(isinstance(k, str) and KEYS.fullmatch(k) and ".." not in k for k in K): raise No(400, "keys")
        key = self.conf.get("files")
        if not key: raise No(503, "files")
        def name(k): a, _, b = k.rpartition("."); return f"{a}.{hmac.new(key.encode(), k.encode(), hashlib.sha256).hexdigest()[:24]}.{b}"      # as in scripts/blend/lock.py
        return {"urls": {k: f"{MAPS}/{name(k)}" for k in K}, "for": LINK_TIME}

    def tidy(self):
        """Twice a day: drops what is no longer needed, and keeps a copy of the payments, encrypted with the key GitHub also has, in the map storage in case this machine is lost: one a day for KEPT days, under names nobody can guess.
        To read one: Fernet(base64.urlsafe_b64encode(bytes.fromhex(lock.key()))).decrypt(...)"""
        now = int(time.time()); self.run("DELETE FROM code WHERE at<?", now - CODE_TIME); self.run("DELETE FROM device WHERE at<?", now - IDLE); self.run("DELETE FROM used WHERE at<?", now - 2 * FRESH)
        if self.s3 and self.conf.get("files"):
            from cryptography.fernet import Fernet
            copy = sqlite3.connect(":memory:"); self.db.backup(copy); data = "\n".join(copy.iterdump()).encode(); copy.close()
            b = os.environ.get("R2_BUCKET", "wyattsweather"); day = f"{dt.datetime.now(dt.timezone.utc):%Y%m%d}"
            self.s3.put_object(Bucket=b, Key=f"srv/plus/{day}-{hmac.new(self.conf['files'].encode(), b'plus backup ' + day.encode(), hashlib.sha256).hexdigest()[:32]}.bin", Body=Fernet(base64.urlsafe_b64encode(bytes.fromhex(self.conf["files"]))).encrypt(data), CacheControl="no-store")
            old = f"{dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=KEPT):%Y%m%d}"
            for x in self.s3.list_objects_v2(Bucket=b, Prefix="srv/plus/").get("Contents", []):
                n = x["Key"].rpartition("/")[2]
                if n == "backup.bin" or re.fullmatch(r"\d{8}-[0-9a-f]{32}\.bin", n) and n[:8] <= old: self.s3.delete_object(Bucket=b, Key=x["Key"])      # backup.bin: the one copy there was until Jan 2 2027


# ------------------------------------------------------------------ the web part, called by alerts.py
LIMIT = {"start": 300, "idp": 300, "code": 10, "signin": 30, "apple": 60, "me": 600, "files": 600, "widget": 600, "out": 60, "delete": 20}      # an hour from one address

def answer(web, code, j):
    b = json.dumps(j, separators=(",", ":")).encode(); web.send_response(code)
    for k, v in (("Content-Type", "application/json"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("Access-Control-Allow-Origin", "*")): web.send_header(k, v)      # any page may ask, but only a token gets an answer
    web.end_headers(); web.wfile.write(b)

def post(web):
    """Answers one POST to /v1/plus/. alerts.py passes its request here."""
    if not P: return web.answer(404)
    what = web.path[len("/v1/plus/"):]
    try:
        try: n = int(web.headers.get("Content-Length", 0))
        except ValueError: n = 0
        if not 0 < n <= 131072: raise No(413, "size")
        if what in LIMIT and web.busy(LIMIT[what], f"plus {what} "): raise No(429, "wait")
        if what not in LIMIT and what not in ("stripe", "apple-note"): raise No(404, "path")
        body = web.rfile.read(n)
        if what == "stripe": r = P.stripe(body, web.headers.get("Stripe-Signature"))
        else: r = getattr(P, what.replace("-", "_"))(json.loads(body))
        answer(web, 200, r)
    except No as x: answer(web, x.code, {"no": x.why})
    except (ValueError, KeyError, TypeError, AttributeError) as x:
        if what in ("stripe", "apple-note"): log(what, "message not understood, failed:", type(x).__name__)
        answer(web, 400, {"no": "request"})
    except Exception as x: log(what, "failed:", type(x).__name__); answer(web, 500, {"no": "server"})

def client():
    import boto3
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto", config=Config(signature_version="s3v4"))

def start(state, s3, conf=None):
    """Turns Plus on if server/plus.json says so. Called when the server starts and again when new secrets arrive."""
    global P
    conf = conf or json.loads((HERE / "plus.json").read_text())
    if conf.get("on") is not True: P = None; return
    import plus_key
    db = pathlib.Path(state) / "plus.db"
    if not db.exists(): os.close(os.open(db, os.O_WRONLY | os.O_CREAT, 0o600))
    conf["free"] = [*conf.get("free", []), *plus_key.testers(state, conf.get("free_sealed", []))]
    P = Plus(db, {**conf, **(plus_key.fetch(state, s3) or {})}, client()); log("on,", len(conf["free"]), "free accounts")
    if P.conf.get("mail_host"): threading.Thread(target=lambda q=P: (q.mail_check(), time.sleep(20), q.rehearse()), daemon=True).start()      # by then the web server answers
