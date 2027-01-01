"""The Week Ahead: the members' Sunday email, sent by itself. OFF until server/week.json says "on": true; while it is off every /v1/week/ address answers 404, no list is fetched and nothing is sent.

It runs inside alerts.py, next to Plus (server/plus.py), and uses Plus's private database (so its encrypted backup too) and Plus's email sign-in.
  1. Every hour it asks Buy Me a Coffee who the active members are: new ones are added, cancelled ones stop getting the email. Needs the secret BMC_TOKEN, sent with server/plus_key.py.
     Only plans of at least "month" dollars a month count, because the $3 Supporter plan doesn't include the email.
  2. A new member gets one welcome with their own private link to week.html, where they type their first name and town.
  3. When an issue for today (or yesterday) is in server/week-issue.bin, every member gets their own copy, once. A day's limit keeps us under Gmail's 500; the rest goes out the next day.
  4. A short report with numbers only goes to "report".
The issue: python server/week.py seal FOLDER     FOLDER has issue.json and the pictures. It is sealed with the server's public key, so this public repo never shows what members pay for.
Putting that file on main IS sending it, so only do that for a Sunday Wyatt has said yes to.

Kept: the membership's number, email, first name, town and its map position, and which issues were sent. Names, emails and towns never go in a log, a report or this repo.
  /v1/week/me {"key"}     /v1/week/save {"key", "name", "town", "st", "lat", "lon"}     /v1/week/stop {"key", "stop"}
Tests: python server/test_week.py"""
import datetime as dt, io, json, math, pathlib, re, secrets, smtplib, ssl, sys, threading, time, urllib.request, zipfile, zoneinfo
from email.message import EmailMessage
import alerts_key, plus, week_mail

HERE = pathlib.Path(__file__).parent
API = "https://developers.buymeacoffee.com/api/v1/subscriptions?status=active&page="
DAY = 86400; MAILS_DAY = 300; PACE = 1.5; TRIES = 3; KEEP = 60 * DAY      # sign-in codes share Gmail's limit, so this stays well under it
ET = zoneinfo.ZoneInfo("America/New_York")
LOCK = threading.Lock()
LIMIT = {"me": 60, "save": 30, "stop": 20}                                # an hour from one address
No = plus.No

def log(*a): print(dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S"), "alerts: week:", *a, flush=True)
def conf(): return json.loads((HERE / "week.json").read_text())
def first(x):
    """A first name that is only a name, or "". It goes into the subject line."""
    x = " ".join(x.split()) if isinstance(x, str) else ""
    return x if len(x) <= 30 and re.fullmatch(r"[^\W\d_]+([ .'’-]{1,2}[^\W\d_]+)*\.?", x) else ""

class NotYet(Exception):
    """The mail server couldn't be reached or didn't let us in, so nothing was sent."""

class Week:
    def __init__(self, p, c, state):
        self.p, self.c, self.run, self.lock = p, c, p.run, pathlib.Path(state) / "alerts-lock.pem"
        for t in ("member(id TEXT PRIMARY KEY, email TEXT NOT NULL, name TEXT, town TEXT, lat REAL, lon REAL, link TEXT UNIQUE, at INTEGER, gone INTEGER, stop INTEGER DEFAULT 0, welcome INTEGER DEFAULT 0)",
                  "weeksent(issue TEXT, email TEXT, state TEXT, tries INTEGER DEFAULT 0, PRIMARY KEY(issue, email))", "weeknote(what TEXT PRIMARY KEY, at INTEGER)"): self.run("CREATE TABLE IF NOT EXISTS " + t)

    # ---- who is a member
    def fetch(self, n):
        q = urllib.request.Request(API + str(n), headers={"Authorization": "Bearer " + self.p.conf["coffee"], "Accept": "application/json", "User-Agent": "CommunicateWeather/1.0"})
        with urllib.request.urlopen(q, timeout=30) as r: return json.loads(r.read())

    def members(self):
        """{membership number: (email, first name)}. Anything that doesn't look like a whole list raises, and the old list stays."""
        out = {}; n = last = 1
        while n <= last:
            j = self.fetch(n); rows = j.get("data")
            if not isinstance(rows, list): raise ValueError("no list, only: " + ", ".join(sorted(map(str, j))[:20]))
            last = min(int(j.get("last_page") or 1), 200); n += 1
            for r in rows:
                miss = [k for k in ("subscription_id", "payer_email", "subscription_coffee_price", "subscription_duration_type") if r.get(k) in (None, "")]
                if miss: raise ValueError("missing " + ", ".join(miss) + "; it has " + ", ".join(sorted(r)))      # names of fields only, never what is in them
                a = float(r["subscription_coffee_price"]) * int(r.get("subscription_coffee_num") or 1) / (12 if str(r["subscription_duration_type"]).lower().startswith("y") else 1)
                if a >= self.c["month"]: out[str(r["subscription_id"])] = (self.p.email(r["payer_email"]), first(str(r.get("payer_name") or "").split(" ")[0]))
        return out

    def sync(self):
        M = self.members(); now = int(time.time()); new = not self.run("SELECT 1 FROM member LIMIT 1")
        with self.p.lock:
            for i, (mail, name) in M.items():
                self.run("INSERT OR IGNORE INTO member(id, email, name, link, at, welcome) VALUES(?,?,?,?,?,?)", i, mail, name, secrets.token_urlsafe(24), now, int(new))      # the ones from before this was switched on were welcomed by hand
                self.run("UPDATE member SET email=?, gone=NULL WHERE id=?", mail, i)
            for (i,) in self.run("SELECT id FROM member WHERE gone IS NULL"):
                if i not in M: self.run("UPDATE member SET gone=? WHERE id=?", now, i)
            self.run("DELETE FROM member WHERE gone<?", now - KEEP); self.run("DELETE FROM weeksent WHERE email NOT IN (SELECT email FROM member)")
        return len(M)

    def active(self): return self.run("SELECT email, MAX(name), MAX(town), MAX(lat), MAX(lon), MAX(link), MIN(welcome) FROM member WHERE gone IS NULL AND stop=0 GROUP BY email ORDER BY MIN(at), email")

    # ---- the member's own page
    def who(self, j):
        r = self.run("SELECT email, name, town, stop FROM member WHERE link=? AND gone IS NULL", j["key"]) if isinstance(j.get("key"), str) else []
        if not r: raise No(404, "link")
        return r[0]
    def me(self, j): r = self.who(j); return {"name": r[1] or "", "town": r[2] or "", "stop": bool(r[3])}
    def save(self, j):
        mail = self.who(j)[0]; name, town, st = first(j["name"]), " ".join(str(j["town"]).split()), str(j["st"]); la, lo = float(j["lat"]), float(j["lon"])
        if not name: raise No(400, "name")
        if not re.fullmatch(r"[^\W\d_][^\d_<>@:/\\]{0,49}", town) or not re.fullmatch("[A-Z]{2}", st) or not (math.isfinite(la) and math.isfinite(lo) and -15 <= la <= 72 and -180 <= lo <= 180): raise No(400, "town")
        self.run("UPDATE member SET name=?, town=?, lat=?, lon=? WHERE email=?", name, f"{town}, {st}", round(la, 2), round(lo, 2), mail); return self.me(j)
    def stop(self, j): self.run("UPDATE member SET stop=? WHERE email=?", int(bool(j["stop"])), self.who(j)[0]); return self.me(j)

    # ---- sending
    def room(self): return MAILS_DAY - self.run("SELECT COUNT(*) FROM mail WHERE email='week' AND at>?", int(time.time()) - DAY)[0][0]
    def note(self, what, every=None):
        """True the first time for this, or again after so many seconds."""
        r = self.run("SELECT at FROM weeknote WHERE what=?", what)
        if r and (every is None or time.time() - r[0][0] < every): return False
        self.run("INSERT OR REPLACE INTO weeknote VALUES(?,?)", what, int(time.time())); return True

    def mail(self, to, subject, text, html=None, pics=(), link=None, box=None):
        c = self.p.conf; m = EmailMessage(); m["Subject"] = subject; m["From"] = c["mail_from"]; m["To"] = to
        if link: m["List-Unsubscribe"] = f"<{link}>"
        m.set_content(text)
        if html:
            m.add_alternative(html, subtype="html"); h = m.get_payload()[1]
            for n, f in enumerate(pics): h.add_related(box[f], "image", "jpeg" if f.endswith(".jpg") else "png", cid=f"<att{n}>", filename=f, disposition="inline")
        try: s = smtplib.SMTP(c["mail_host"], c["mail_port"], timeout=60); s.starttls(context=ssl.create_default_context()); s.login(c["mail_user"], c["mail_pass"])
        except (OSError, smtplib.SMTPException) as x: raise NotYet(type(x).__name__) from None
        s.send_message(m)
        try: s.quit()
        except (OSError, smtplib.SMTPException): pass
        self.run("INSERT INTO mail VALUES('week',?)", int(time.time()))

    def tell(self, text):
        try: self.mail(self.c["report"], "The Week Ahead: " + text.split("\n")[0], text)
        except Exception as x: log("the report couldn't be sent, failed:", type(x).__name__)

    def page(self, link): return self.c["page"] + "#" + link
    def welcome(self):
        for mail, name, town, la, lo, link, done in self.active():
            if done or self.room() <= 0: continue
            self.run("UPDATE member SET welcome=1 WHERE email=?", mail)      # first, so nobody can get it twice
            try: self.mail(mail, "Welcome to The Week Ahead", f"Hi{' ' + name if name else ''},\n\nThanks for joining The Week Ahead. Every Sunday morning I'll send you the week's weather in plain English, with the forecast for your own town at the top.\n\nTell me your first name and town here. It takes about 10 seconds:\n{self.page(link)}\n\nThat link is only for you. You can use it any time to change your town or stop these emails.\n\nWyatt\nCommunicateWeather\n\nCommunicateWeather LLC, 110 Coliseum Crossing Unit 790, Hampton, VA 23666\n", link=self.page(link))
            except NotYet as x: self.run("UPDATE member SET welcome=0 WHERE email=?", mail); log("no mail right now, failed:", x); return
            except Exception as x: log("a welcome failed:", type(x).__name__)
            time.sleep(PACE)

    def issue(self):
        """(issue.json, its files) when the sealed issue is for today or yesterday, else None."""
        f = HERE / "week-issue.bin"
        if not f.exists(): return None
        box = unpack(alerts_key.unseal(self.lock.read_bytes(), f.read_bytes())); d = json.loads(box["issue.json"]); day = dt.datetime.strptime(d["date"], "%A, %B %d, %Y").date()
        return (d, box) if 0 <= (dt.datetime.now(ET).date() - day).days <= 1 else None

    def send(self):
        x = self.issue()
        if not x: return
        d, box = x; key = d["date"]
        self.note("start " + key); late = time.time() - self.run("SELECT at FROM weeknote WHERE what=?", "start " + key)[0][0] > 3 * 3600; W = {}; waiting = 0
        for mail, name, town, la, lo, link, _ in self.active():
            r = self.run("SELECT state, tries FROM weeksent WHERE issue=? AND email=?", key, mail)
            if r and (r[0][0] != "no" or r[0][1] >= TRIES): continue
            if self.room() <= 0: waiting += 1; continue
            if town and (la, lo) not in W:
                try: W[la, lo] = week_mail.forecast(f"{la:g},{lo:g}", key)
                except Exception as e: log("a town's forecast failed:", type(e).__name__); W[la, lo] = None
            if town and not W[la, lo] and not late: waiting += 1; continue      # tried again in 10 minutes; after 3 hours it goes out saying the forecast didn't load
            m = week_mail.draw(d, name or "", town or "", W.get((la, lo)), self.page(link)); n = r[0][1] + 1 if r else 1
            self.run("INSERT OR REPLACE INTO weeksent VALUES(?,?,'going',?)", key, mail, n); state = "ok"      # written down first: if this machine stops half-way, nobody gets it twice
            try: self.mail(mail, m["subject"], m["text"], m["html"], m["pics"], self.page(link), box)
            except NotYet as e: self.run("DELETE FROM weeksent WHERE issue=? AND email=?", key, mail); log("no mail right now, failed:", e); return      # all of them are tried again in 10 minutes
            except (smtplib.SMTPResponseException, smtplib.SMTPRecipientsRefused) as e: state = "no"; log("one email was refused, failed:", type(e).__name__)
            except Exception as e: state = "unsure"; log("one email may not have gone out, failed:", type(e).__name__)
            self.run("UPDATE weeksent SET state=? WHERE issue=? AND email=?", state, key, mail); time.sleep(PACE)
        S = dict(self.run("SELECT state, COUNT(*) FROM weeksent WHERE issue=? GROUP BY state", key)); again = self.run("SELECT COUNT(*) FROM weeksent WHERE issue=? AND state='no' AND tries<?", key, TRIES)[0][0]
        if not waiting and not again and self.note("done " + key):
            bad = sum(v for k, v in S.items() if k != "ok"); self.tell(f"sent to {S.get('ok', 0)} members" + (f", {bad} didn't go through" if bad else "") + f"\n\n{key}")
        elif waiting and self.room() <= 0 and self.note("full " + key): self.tell(f"{S.get('ok', 0)} sent, {waiting} wait for tomorrow\n\nGmail only allows so many emails a day. With this many members it's time for a real email service.")

    def step(self):
        """Every 10 minutes."""
        if self.p.conf.get("coffee") and self.note("sync", 3500):
            try:
                n = self.sync(); self.run("DELETE FROM weeknote WHERE what='broken'")
                if self.note("first"): self.tell(f"the member list works, {n} members\n\nBuy Me a Coffee's list was read without trouble.")
            except Exception as x:
                why = str(x) if type(x) is ValueError else f"{type(x).__name__} {getattr(x, 'code', '')}"; log("the member list couldn't be read, failed:", why[:300])
                if self.note("broken", DAY): self.tell(f"the member list couldn't be read\n\nThe old list is still used. {why[:600]}")
        self.welcome(); self.send()

# ------------------------------------------------------------------ the sealed issue
def unpack(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z: return {n: z.read(n) for n in z.namelist()}

def seal(folder):
    """Draws the issue both ways first, so a missing picture or field stops here and not on Sunday morning."""
    folder = pathlib.Path(folder); d = json.loads((folder / "issue.json").read_text()); dt.datetime.strptime(d["date"], "%A, %B %d, %Y")
    days = [("Monday", t, 50, 60, 40) for t in ("Sunny", "Partly Sunny", "Cloudy", "Rain", "Snow", "Thunderstorms")]; pics = {*week_mail.draw(d)["pics"], *week_mail.draw(d, "A", "B, VA", (days, True))["pics"]}; b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n in ["issue.json", *sorted(pics)]: z.write(folder / n, n)
    pub = urllib.request.urlopen(urllib.request.Request(f"{plus.MAPS}/{alerts_key.PUB}", headers={"User-Agent": "CommunicateWeather/1.0"}), timeout=30).read()
    (HERE / "week-issue.bin").write_bytes(alerts_key.seal(pub, b.getvalue())); print("Sealed", d["date"], "with", len(pics), "pictures,", len(b.getvalue()) // 1024, "KB")

# ------------------------------------------------------------------ called by alerts.py
def now(state):
    """The running Week, or None while it or Plus is off."""
    c = conf(); return Week(plus.P, c, state) if c.get("on") is True and plus.P and plus.P.conf.get("mail_host") else None

def step(state):
    """In its own thread, one at a time, so a long Sunday never holds up the alerts."""
    def go():
        if not LOCK.acquire(blocking=False): return
        try:
            w = now(state)
            if w: w.step()
        except Exception as x: log("failed:", type(x).__name__)
        finally: LOCK.release()
    threading.Thread(target=go, daemon=True).start()

def post(web, state):
    """Answers one POST to /v1/week/."""
    what = web.path[len("/v1/week/"):]
    try:
        w = now(state)
        if not w or what not in LIMIT: raise No(404, "off")
        n = int(web.headers.get("Content-Length", 0))
        if not 0 < n <= 4096: raise No(413, "size")
        if web.busy(LIMIT[what], f"week {what} "): raise No(429, "wait")
        plus.answer(web, 200, getattr(w, what)(json.loads(web.rfile.read(n))))
    except No as x: plus.answer(web, x.code, {"no": x.why})
    except (ValueError, KeyError, TypeError, AttributeError): plus.answer(web, 400, {"no": "request"})
    except Exception as x: log(what, "failed:", type(x).__name__); plus.answer(web, 500, {"no": "server"})

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "seal": sys.exit(__doc__)
    seal(sys.argv[2])
