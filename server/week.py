"""The Week Ahead: the members' Sunday email, sent by itself. OFF until server/week.json says "on": true; while it is off every /v1/week/ address answers 404, no list is fetched and nothing is sent.

It runs inside alerts.py, next to Plus (server/plus.py), and uses Plus's private database (so its encrypted backup too) and Plus's email sign-in.
  1. Buy Me a Coffee tells it about every membership that starts, changes, pauses or is cancelled (their "webhook"). The address they use ends in a key made from the one GitHub and this server share,
     so nobody else can add a member. The server emails that address to "report" once; Wyatt pastes it in at Buy Me a Coffee. Only "level" counts, because the $3 Supporter plan doesn't include the email.
     Every hour it also reads Buy Me a Coffee's "You have a new member!" emails in our inbox, so someone who joins is added even when no message came. Those emails don't tell who cancelled.
  2. A new member gets one welcome with their own private link to week.html, where they type their first name and town.
  3. When an issue for today (or yesterday) is in server/week-issue.bin, every member gets their own copy, once. A day's limit keeps us under Gmail's 500; the rest goes out the next day.
  4. A short report with numbers only goes to "report".
The issue: python server/week.py seal FOLDER     FOLDER has issue.json and the pictures. It is sealed with the server's public key, so this public repo never shows what members pay for.
     Cloudflare's robot check stops Buy Me a Coffee's messages (Wyatt, Jan 1 2027: keep the check on), so cancellations are looked up by hand each Sunday and go in issue.json as "people" (see people below).
Putting that file on main IS sending it, so only do that for a Sunday Wyatt has said yes to.

Kept: the membership's number, email, first name, town and its map position, and which issues were sent. Names, emails and towns never go in a log, a report or this repo.
  /v1/week/bmc/KEY     Buy Me a Coffee's messages
  /v1/week/me {"key"}     /v1/week/save {"key", "name", "town", "st", "lat", "lon"}     /v1/week/stop {"key", "stop"}
Tests: python server/test_week.py"""
import datetime as dt, email, email.policy, hashlib, hmac, html, imaplib, io, json, math, pathlib, re, secrets, smtplib, ssl, sys, threading, time, urllib.request, zipfile, zoneinfo
from email.message import EmailMessage
import alerts_key, plus, week_mail

HERE = pathlib.Path(__file__).parent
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
        for t in ("member(id TEXT PRIMARY KEY, email TEXT NOT NULL, name TEXT, town TEXT, lat REAL, lon REAL, link TEXT UNIQUE, at INTEGER, seen INTEGER DEFAULT 0, gone INTEGER, stop INTEGER DEFAULT 0, welcome INTEGER DEFAULT 0)",
                  "weeksent(issue TEXT, email TEXT, state TEXT, tries INTEGER DEFAULT 0, PRIMARY KEY(issue, email))", "weeknote(what TEXT PRIMARY KEY, at INTEGER)"): self.run("CREATE TABLE IF NOT EXISTS " + t)

    # ---- who is a member
    def key(self): return hmac.new(self.p.conf["files"].encode(), b"week bmc", hashlib.sha256).hexdigest()[:40]

    def add(self, i, mail, name, welcome):
        self.run("INSERT OR IGNORE INTO member(id, email, name, link, at, welcome) VALUES(?,?,?,?,?,?)", i, mail, name, secrets.token_urlsafe(24), int(time.time()), welcome)

    def event(self, j):
        """One message from Buy Me a Coffee. They can come late or twice: an older one never undoes a newer one."""
        if not str(j["type"]).startswith("membership."): return
        if j["live_mode"] is not True:
            if self.note("test", 600): threading.Thread(target=self.tell, args=("Buy Me a Coffee's test message arrived\n\nThe connection works. New members are added from now on.",), daemon=True).start()
            return
        d = j["data"]; miss = [k for k in ("id", "supporter_email", "membership_level_name", "status", "current_period_end") if d.get(k) in (None, "")]
        if miss: raise ValueError("missing " + ", ".join(miss) + "; it has " + ", ".join(sorted(d)))      # names of fields only, never what is in them
        i, mail, now, at = str(d["id"]), self.p.email(d["supporter_email"]), int(time.time()), int(j["created"]); end = int(d["current_period_end"])
        over = d["status"] != "active" or str(d.get("canceled")).lower() == "true" or str(d.get("cancel_at_period_end")).lower() == "true" or j["type"] in ("membership.cancelled", "membership.paused")
        gone = now if d["membership_level_name"].strip().lower() != self.c["level"].lower() else max(now, end) if over else None      # someone who cancels still gets what they paid for
        with self.p.lock:
            old = self.run("SELECT seen FROM member WHERE id=?", i)
            if old and at < old[0][0]: return
            if not old:
                if gone and gone <= now: self.run("DELETE FROM member WHERE id=?", "inbox " + mail); return
                n = str(d.get("supporter_name") or "").split(" ")[0]; self.add(i, mail, "" if n == "Someone" else first(n), 0)
                was = self.run("SELECT name, town, lat, lon, stop, welcome FROM member WHERE id=?", "inbox " + mail)      # the same person, known from the inbox until now: keeps their link's settings
                if was: link = self.run("SELECT link FROM member WHERE id=?", "inbox " + mail)[0][0]; self.run("DELETE FROM member WHERE id=?", "inbox " + mail); self.run("UPDATE member SET name=?, town=?, lat=?, lon=?, stop=?, welcome=?, link=? WHERE id=?", *was[0], link, i)
            self.run("UPDATE member SET email=?, gone=?, seen=? WHERE id=?", mail, gone, at, i)

    def inbox(self):
        """New members from Buy Me a Coffee's "You have a new member!" emails of the last 30 days (shorter than KEEP, so an old email never brings back someone who left). Reads only those emails and changes nothing there."""
        n = 0
        with imaplib.IMAP4_SSL("imap.gmail.com", timeout=60) as m:
            m.login(self.p.conf["mail_user"], self.p.conf["mail_pass"])
            if m.select("INBOX", readonly=True)[0] != "OK": raise OSError("inbox")
            for k in m.search(None, f'FROM "hello@buymeacoffee.com" SUBJECT "You have a new member" SINCE {dt.date.today() - dt.timedelta(days=30):%d-%b-%Y}')[1][0].split(): n += self.notice(m.fetch(k, "(BODY.PEEK[])")[1][0][1])
        return n
    def notice(self, raw):
        m = email.message_from_bytes(raw, policy=email.policy.default); proof = (m.get_all("Authentication-Results") or [""])[0]      # the topmost one is Gmail's own
        if not proof.strip().startswith("mx.google.com") or not re.search(r"dkim=pass[^;]*@buymeacoffee\.com", proof): return 0
        b = m.get_body(("html", "plain")); t = " ".join(html.unescape(re.sub(r"<(style|script|head).*?</\1>|<[^>]+>", " ", b.get_content(), flags=re.S | re.I)).split())
        x = re.search(r"new member\.? (.{0,80}?) ?([^\s<>()]+@[^\s<>()]+) " + re.escape(self.c["level"]) + r"\b", t, re.I)
        if not x: return 0
        mail = self.p.email(x[2])
        if self.run("SELECT 1 FROM member WHERE email=?", mail): return 0
        n = x[1].split(" ")[0]; self.add("inbox " + mail, mail, "" if n == "Someone" else first(n), int(not self.run("SELECT 1 FROM weeknote WHERE what='inbox'"))); return 1      # the ones from before this was switched on were welcomed by hand

    def clean(self):
        self.run("DELETE FROM member WHERE gone<?", int(time.time()) - KEEP); self.run("DELETE FROM weeksent WHERE email NOT IN (SELECT email FROM member)")

    def active(self): return self.run("SELECT email, MAX(name), MAX(town), MAX(lat), MAX(lon), MAX(link), MIN(welcome) FROM member WHERE (gone IS NULL OR gone>?) AND stop=0 GROUP BY email ORDER BY MIN(at), email", int(time.time()))

    # ---- the member's own page
    def who(self, j):
        r = self.run("SELECT email, name, town, stop FROM member WHERE link=? AND (gone IS NULL OR gone>?)", j["key"], int(time.time())) if isinstance(j.get("key"), str) else []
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
        try: self.mail(self.c["report"], "The Week Ahead: " + text.split("\n")[0], text); return True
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

    def people(self, P):
        """What was learned by hand since last Sunday, from issue.json's "people": {sha256 of the email: {"gone": true}} for someone who cancelled, or {"name", "town", "st", "lat", "lon"} for someone who answered by email. Once for each issue."""
        new = json.dumps(P, sort_keys=True)
        if not P or not self.note("people " + hashlib.sha256(new.encode()).hexdigest()): return
        for mail, link in self.run("SELECT email, MAX(link) FROM member GROUP BY email"):
            p = P.get(hashlib.sha256(mail.encode()).hexdigest())
            if p and p.get("gone"): self.run("UPDATE member SET gone=? WHERE email=?", int(time.time()), mail)
            elif p:
                try: self.save({"key": link, **p})
                except (No, KeyError, ValueError, TypeError) as x: log("a name or town from the issue didn't fit, failed:", type(x).__name__)

    def send(self):
        x = self.issue()
        if not x: return
        d, box = x; key = d["date"]; self.people(d.get("people") or {})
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
        for what, do, every in (("address", self.address, None), ("inbox", self.seed, 3500)):
            r = self.run("SELECT at FROM weeknote WHERE what=?", what)
            if (not r or every and time.time() - r[0][0] >= every) and do(): self.note(what, 0)
        self.clean()
        self.welcome(); self.send()

    def address(self):
        return self.tell(f"one address to paste into Buy Me a Coffee\n\n1. Open https://studio.buymeacoffee.com/webhooks, scroll to Webhooks at the bottom and press Create.\n2. Paste this address:\n\n{self.c['hook']}{self.key()}\n\n3. Choose all the membership events, and save.\n4. Press Send test event there. An email here will say it arrived.\n\nKeep this address to yourself: whoever has it can add members.")
    def seed(self):
        try: n = self.inbox(); self.run("DELETE FROM weeknote WHERE what='no inbox'")
        except Exception as x:
            log("the inbox couldn't be read, failed:", type(x).__name__)
            if self.note("no inbox", DAY): self.tell("new members couldn't be read from the inbox\n\nIt's tried again every 10 minutes.")
            return False
        if n: self.tell(f"{n} new member{'' if n == 1 else 's'}")
        return True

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
        bmc = bool(w) and what.startswith("bmc/") and hmac.compare_digest(what[4:].encode(), w.key().encode())
        if not w or not (bmc or what in LIMIT): raise No(404, "off")
        n = int(web.headers.get("Content-Length", 0))
        if not 0 < n <= (65536 if bmc else 4096): raise No(413, "size")
        if bmc:
            try: w.event(json.loads(web.rfile.read(n)))
            except (ValueError, KeyError, TypeError, AttributeError, No) as x:      # answered with a yes all the same: too many noes and Buy Me a Coffee stops telling us
                log("a message from Buy Me a Coffee wasn't understood, failed:", type(x).__name__)
                if w.note("odd", DAY): threading.Thread(target=w.tell, args=("a message from Buy Me a Coffee wasn't understood\n\nA member may be missing. " + (str(x)[:600] if str(x).startswith("missing") else type(x).__name__),), daemon=True).start()
            return plus.answer(web, 200, {})
        if web.busy(LIMIT[what], f"week {what} "): raise No(429, "wait")
        plus.answer(web, 200, getattr(w, what)(json.loads(web.rfile.read(n))))
    except No as x: plus.answer(web, x.code, {"no": x.why})
    except (ValueError, KeyError, TypeError, AttributeError): plus.answer(web, 400, {"no": "request"})
    except Exception as x: log(what, "failed:", type(x).__name__); plus.answer(web, 500, {"no": "server"})

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "seal": sys.exit(__doc__)
    seal(sys.argv[2])
