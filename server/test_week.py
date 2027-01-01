"""python server/test_week.py     (made-up members; nothing here talks to Buy Me a Coffee, the Weather Service or an email server)"""
import datetime as dt, io, json, os, pathlib, re, tempfile, time, unittest, zipfile
os.environ.setdefault("CWX_STATE", tempfile.mkdtemp())
import smtplib
import alerts_key, plus, week, week_mail
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa

week.PACE = 0; week.log = lambda *a: LOG.append(" ".join(map(str, a))); LOG = []
LOCK = rsa.generate_private_key(65537, 2048); PRIV = LOCK.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()); PUB = LOCK.public_key().public_bytes(ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo)
DAYS = [("Sunday", "Sunny", 0, 50, 35), ("Monday", "Rain", 70, 48, 40)]
story = {"head": "H", "when": "Monday", "text": "T", "sure": "High", "why": "W"}
ISSUE = {"number": 1, "subject": "rain out West", "intro": "I", "lead": {**story, "text": ["T"], "img": "map-rain", "alt": "a", "cap": "c"}, "also": [story, story], "number_big": "5", "number_text": "n", "number_img": "map-temp", "number_alt": "a", "number_cap": "c", "then": "t", "now": "n", "later_head": "h", "later": "l", "sources": "Your town’s forecast: National Weather Service."}

def event(i, mail, kind="started", live=True, at=100, **k):
    return {"event_id": 7, "type": "membership." + kind, "live_mode": live, "created": at, "attempt": 1, "data": {"object": "membership", "id": i, "supporter_email": mail, "supporter_name": "Person Last", "membership_level_name": "The Week Ahead", "status": "active", "canceled": "false", "cancel_at_period_end": "false", "amount": 5, "current_period_end": int(time.time()) + 9 * 86400, **k}}

def notice(mail, auth="mx.google.com; dkim=pass header.i=@buymeacoffee.com header.s=x; spf=pass", level="The Week Ahead"):
    return f"Authentication-Results: {auth}\r\nFrom: hello@buymeacoffee.com\r\nSubject: You have a new member!\r\nContent-Type: text/html\r\n\r\n<style>a{{}}</style><p>Someone just joined as a new member.</p><td>Someone</td><td><a href='mailto:{mail}'>{mail}</a></td><td>{level}</td> $5 per month".encode()

class Members(unittest.TestCase):
    def setUp(self):
        LOG.clear(); self.dir = pathlib.Path(tempfile.mkdtemp()); (self.dir / "alerts-lock.pem").write_bytes(PRIV); week.HERE = self.dir
        self.p = plus.Plus(self.dir / "plus.db", {"files": "ab" * 32, "mail_from": "a@b.co", "mail_host": "x", "mail_port": 1, "mail_user": "", "mail_pass": ""})
        self.w = week.Week(self.p, {"on": True, "level": "The Week Ahead", "hook": "https://x/bmc/", "page": "https://x/week.html", "report": "boss@example.com"}, self.dir); self.out = []; test = self
        self.smtp = None; self.login = None
        class S:
            def __init__(s, *a, **k): pass
            def starttls(s, **k): pass
            def login(s, *a):
                if test.login: raise test.login
            def quit(s): pass
            def send_message(s, m):
                if test.smtp and m["To"] != "boss@example.com": raise test.smtp
                test.out.append(m)
        week.smtplib = type("M", (), {**{k: getattr(smtplib, k) for k in dir(smtplib) if k.startswith("SMTP")}, "SMTP": S}); week_mail.forecast = lambda at, date: (DAYS, False)
    def to(self): return [m["To"] for m in self.out]
    def issue(self, back=0, **more):
        day = dt.datetime.now(week.ET).date() - dt.timedelta(days=back); b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("issue.json", json.dumps({**ISSUE, **more, "date": f"{day:%A, %B %d, %Y}"}))
            for n in ("mast.png", "map-rain.png", "map-temp.png", "sun.png", "rain.png", "wyatt.jpg"): z.writestr(n, b"picture")
        (self.dir / "week-issue.bin").write_bytes(alerts_key.seal(PUB, b.getvalue()))
    def join(self, *who): [self.w.event(event(i + 1, m)) for i, m in enumerate(who or ["a@example.com"])]; self.p.run("UPDATE member SET welcome=1")
    def key(self, mail): return self.p.run("SELECT link FROM member WHERE email=?", mail)[0][0]

    def test_joins_changes_and_cancels(self):
        on = lambda: {m[0] for m in self.w.active()}; E = self.w.event; now = int(time.time())
        E(event(1, "a@example.com")); E(event(1, "a@example.com")); E(event(2, "three@example.com", membership_level_name="Supporter")); self.assertEqual(on(), {"a@example.com"})
        self.w.welcome(); self.w.welcome(); self.assertEqual(self.to(), ["a@example.com"]); self.assertIn(self.key("a@example.com"), self.out[0].get_content())
        E(event(1, "a@example.com", "cancelled", at=200, status="canceled", canceled="true")); self.assertEqual(on(), {"a@example.com"})      # paid until the end of the month
        E(event(1, "a@example.com", "updated", at=150)); self.p.run("UPDATE member SET gone=gone-?", 10 * 86400); self.assertEqual(on(), set())      # an older message changes nothing
        E(event(1, "a@example.com", "updated", at=300)); self.assertEqual(on(), {"a@example.com"}); E(event(1, "a@example.com", "updated", at=400, membership_level_name="Supporter")); self.assertEqual(on(), set())
        E(event(3, "late@example.com", "cancelled", status="canceled", current_period_end=now - 5)); self.assertEqual(on(), set()); E({**event(4, "x@example.com"), "type": "donation.created"}); self.assertEqual(on(), set())
        self.w.tell = lambda t: LOG.append(t); E(event(5, "test@example.com", live=False)); self.assertEqual(on(), set())

    def test_members_from_the_inbox(self):
        W = self.w; self.assertEqual([W.notice(notice("a@example.com")), W.notice(notice("a@example.com")), W.notice(notice("b@example.com", "mx.google.com; dkim=pass header.i=@evil.com")), W.notice(notice("c@example.com", level="Supporter"))], [1, 0, 0, 0])
        W.welcome(); self.assertEqual(self.out, []); k = self.key("a@example.com"); self.assertEqual(W.me({"key": k})["name"], ""); W.save({"key": k, "name": "Alex", "town": "Hampton", "st": "VA", "lat": 37, "lon": -76})
        W.event(event(9, "a@example.com", "updated")); self.assertEqual(W.me({"key": k})["town"], "Hampton, VA"); self.assertEqual(len(self.p.run("SELECT 1 FROM member")), 1); W.welcome(); self.assertEqual(self.out, [])
        W.note("inbox"); W.notice(notice("new@example.com")); W.welcome(); W.welcome(); self.assertEqual(self.to(), ["new@example.com"])      # from now on they get the welcome

    def test_the_address(self):
        W = self.w; W.inbox = lambda: 1; W.step(); W.step(); self.assertEqual(self.to(), ["boss@example.com"] * 2); W.inbox = lambda: 0; self.p.run("UPDATE weeknote SET at=at-4000"); W.step(); W.step(); self.assertEqual(len(self.out), 2); self.assertIn("https://x/bmc/" + W.key(), self.out[0].get_content())
        class Web:
            def __init__(s, key, b): s.path = "/v1/week/bmc/" + key; s.rfile = io.BytesIO(b); s.headers = {"Content-Length": str(len(b))}
        got = []; old = plus.answer, week.now; plus.answer = lambda w, code, j: got.append(code); week.now = lambda s: W; W.tell = lambda t: got.append(t)
        try:
            week.post(Web(W.key(), json.dumps(event(1, "a@example.com")).encode()), 0); week.post(Web("x" * 40, b"{}"), 0); self.assertEqual(got, [200, 404]); self.assertEqual(len(W.active()), 1)
            bad = event(2, "secret@example.com"); del bad["data"]["status"]; week.post(Web(W.key(), json.dumps(bad).encode()), 0); time.sleep(.1); self.assertEqual(got[2:].count(200), 1); self.assertIn("missing status", str(got)); self.assertNotIn("secret", str(got) + str(LOG))
        finally: plus.answer, week.now = old

    def test_everyone_gets_their_own_once(self):
        self.join("a@example.com", "b@example.com", "b@example.com"); self.p.run("UPDATE member SET name=NULL")
        self.w.save({"key": self.key("a@example.com"), "name": "Alex", "town": "Hampton", "st": "VA", "lat": 37.03, "lon": -76.35}); self.issue(); self.w.send(); self.w.send()
        self.assertEqual(sorted(self.to()), ["a@example.com", "b@example.com", "boss@example.com"]); a, b = (next(m for m in self.out if m["To"] == f"{x}@example.com") for x in "ab")
        h = a.get_body(("html",)).get_content(); self.assertEqual(a["Subject"], "Alex, rain out West"); self.assertIn("Your week in Hampton, VA", h); self.assertIn(self.key("a@example.com"), h); self.assertNotIn("Alex", b.as_string()); self.assertIn("Pick my town", b.get_body(("html",)).get_content())
        pics = {x["Content-ID"][1:-1] for x in a.walk() if x["Content-ID"]}; self.assertEqual(pics, set(re.findall("cid:(att[0-9]+)", h)))
        self.assertIn("sent to 2 members", self.out[-1]["Subject"]); self.assertNotIn("example", self.out[-1].get_content() + str(LOG))

    def test_learned_by_hand(self):
        import hashlib; n = lambda m: hashlib.sha256(m.encode()).hexdigest(); self.join("a@example.com", "b@example.com", "c@example.com")
        self.issue(people={n("a@example.com"): {"gone": True}, n("b@example.com"): {"name": "Bo", "town": "Hampton", "st": "VA", "lat": 37, "lon": -76}, n("c@example.com"): {"name": "9"}, n("who@example.com"): {"gone": True}})
        self.w.send(); self.assertEqual(sorted(self.to()), ["b@example.com", "boss@example.com", "c@example.com"]); self.assertIn("Your week in Hampton, VA", next(m for m in self.out if m["To"] == "b@example.com").get_body(("html",)).get_content())

    def test_only_this_weekend(self):
        self.join(); self.w.send(); self.issue(2); self.w.send(); self.issue(-1); self.w.send(); self.assertEqual(self.out, []); self.issue(1); self.w.send(); self.assertEqual(len(self.to()), 2)

    def test_day_limit(self):
        self.join(*[f"m{i}@example.com" for i in range(5)]); self.issue(); week.MAILS_DAY = 3
        try: self.w.send(); self.assertEqual(len([x for x in self.to() if x != "boss@example.com"]), 3); self.assertIn("2 wait", self.out[-1]["Subject"]); self.p.run("DELETE FROM mail"); self.w.send()
        finally: week.MAILS_DAY = 300
        self.assertEqual(len({x for x in self.to()}), 6)

    def test_trouble_sending(self):
        self.join(); self.issue(); self.login = OSError(); self.w.send(); self.assertEqual(self.out, []); self.login = None; self.smtp = smtplib.SMTPServerDisconnected(); self.w.send(); self.smtp = None; self.w.send()
        self.assertEqual(self.to(), ["boss@example.com"]); self.assertIn("1 didn't go through", self.out[0]["Subject"])      # maybe delivered, so never again
        self.p.run("DELETE FROM weeksent"); self.smtp = smtplib.SMTPRecipientsRefused({}); self.w.send(); self.smtp = None; self.w.send(); self.assertEqual(self.to()[1:], ["a@example.com"])

    def test_no_forecast_waits_then_says_so(self):
        def no(*a): raise OSError
        self.join(); self.w.save({"key": self.key("a@example.com"), "name": "Alex", "town": "Hampton", "st": "VA", "lat": 37, "lon": -76}); self.issue(); week_mail.forecast = no; self.w.send(); self.assertEqual(self.out, [])
        self.p.run("UPDATE weeknote SET at=at-20000"); self.w.send(); self.assertIn("didn’t load", self.out[0].get_body(("html",)).get_content())

    def test_members_page(self):
        self.join(); k = self.key("a@example.com"); ok = {"key": k, "name": "José", "town": "O'Fallon", "st": "MO", "lat": 38.8, "lon": -90.7}
        self.assertEqual(self.w.save(ok)["town"], "O'Fallon, MO"); self.assertNotIn("a@example.com", json.dumps(self.w.me({"key": k})))
        for bad in ({"name": "Win $5 http://x.co"}, {"name": "A\nBcc: x"[:0]}, {"town": "<b>x"}, {"st": "va"}, {"lat": "nan"}, {"lat": 99}):
            with self.assertRaises(plus.No): self.w.save({**ok, **bad})
        for bad in ("nope", None, ""):
            with self.assertRaises(plus.No): self.w.me({"key": bad})
        self.w.stop({"key": k, "stop": True}); self.w.event(event(1, "a@example.com", "updated", at=200)); self.assertEqual(self.w.active(), []); self.w.stop({"key": k, "stop": False}); self.assertEqual(len(self.w.active()), 1)
        self.p.run("UPDATE member SET gone=1")
        with self.assertRaises(plus.No): self.w.me({"key": k})

    def test_shipped_settings(self):
        c = json.loads((pathlib.Path(__file__).parent / "week.json").read_text()); self.assertIn(c["on"], (True, False)); self.assertEqual(c["level"], "The Week Ahead")
        class Web: path = "/v1/week/me"; headers = {}
        got = []; old = plus.answer; plus.answer = lambda w, code, j: got.append(code); (self.dir / "week.json").write_text('{"on": false}')
        try: week.post(Web(), self.dir)
        finally: plus.answer = old
        self.assertEqual(got, [404])

if __name__ == "__main__": unittest.main()
