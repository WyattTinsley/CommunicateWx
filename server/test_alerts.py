"""python server/test_alerts.py"""
import json, os, pathlib, ssl, tempfile, time, unittest, urllib.error, urllib.request
os.environ["CWX_STATE"] = tempfile.mkdtemp(); os.environ["ALERTS_PORT"] = "18443"
import numpy as np, alerts

TOK = "ab" * 32
def phone(**k): return {"token": TOK, "tz": "America/New_York", "places": [{"id": "buffalo-ny", "n": "Buffalo", "st": "NY", "la": 42.886, "lo": -78.878}], "soon": True, "types": ["storm", "winter"], "more": False, "quiet": None, **k}
def warning(event="Tornado Warning", key="k1", **k): return {"event": event, "geo": {"type": "Polygon", "coordinates": [[[-79, 42.7], [-78.7, 42.7], [-78.7, 43], [-79, 43], [-79, 42.7]]]}, "zones": {"NYZ010"}, "key": key, "end": time.time() + 1800, "words": "TAKE COVER NOW", **k}

class Fake:
    def __init__(self, answer=True): self.out, self.answer = [], answer
    def send(self, token, note): self.out.append(note); return self.answer

class Sky:
    """A radar with rain west of `edge` minutes away, moving east one cell a minute."""
    def __init__(self, minutes, at=None, width=60): self.t, self.mv, self.m, self.w = at or time.time(), np.dstack([np.ones((55, 110)), np.zeros((55, 110))]), minutes, width
    def spot(self, la, lo): return 1200.0, 5100.0
    def around(self, y, x, r):
        d = 5100 - x; n = 5; return np.full((n, n), 30.0 if self.m <= d <= self.m + self.w else -10.0), False

class R2:
    def __init__(self): self.f = {}
    def put_object(self, Bucket, Key, Body, **k): self.f[Key] = Body
    def get_object(self, Bucket, Key): import io; return {"Body": io.BytesIO(self.f[Key])}
    def delete_object(self, Bucket, Key): self.f.pop(Key)
    def list_objects_v2(self, Bucket, Prefix): return {"Contents": [1]} if Prefix in self.f else {}

class T(unittest.TestCase):
    def test_key_gets_there_sealed(self):
        import subprocess, alerts_key as K
        d, s3 = tempfile.mkdtemp(), R2(); self.assertIsNone(K.fetch(d, s3))
        p8 = subprocess.run(["openssl", "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256"], capture_output=True, text=True).stdout
        K.r2, keep = (lambda: s3), K.r2; os.environ.update(P8="".join(x for x in p8.splitlines(True) if "---" not in x), KEY_ID="ABCDE12345", TEAM="ABCDE12346")
        try: K.main()
        finally: K.r2 = keep
        self.assertNotIn(p8.splitlines()[1].encode(), s3.f[K.SEALED])
        key = K.fetch(d, s3); self.assertEqual(key["p8"], p8); self.assertNotIn(K.SEALED, s3.f); self.assertEqual(K.fetch(d, s3), key)
        self.assertEqual(oct(os.stat(d + "/apns.json").st_mode & 0o777), "0o600"); self.assertEqual(alerts.Apple(key).token().count("."), 2)

    def setUp(self): self.store = alerts.Store(":memory:")

    def test_warning_once_and_quiet_hours(self):
        self.store.save(phone()); a = Fake(); s = alerts.Sender(self.store, a); now = time.time()
        s.alerts([warning()], now); s.alerts([warning()], now); self.assertEqual(len(a.out), 1)
        self.assertEqual(a.out[0]["title"], "Tornado Warning: Buffalo, NY"); self.assertIn("Take cover now", a.out[0]["body"])
        with_quiet = [warning("Winter Storm Warning", "k2"), warning("Tornado Warning", "k3")]
        alerts.quiet, keep = (lambda p, n: True), alerts.quiet
        try: s.alerts(with_quiet, now)
        finally: alerts.quiet = keep
        self.assertEqual([n["title"][:7] for n in a.out], ["Tornado", "Tornado"])
        self.store.save(phone()); s.alerts(with_quiet, now); self.assertEqual(a.out[-1]["title"][:12], "Winter Storm")      # sent once quiet hours end

    def test_choices(self):
        self.assertFalse(alerts.wanted("Winter Storm Watch", phone())); self.assertTrue(alerts.wanted("Winter Storm Watch", phone(more=True)))
        self.assertFalse(alerts.wanted("Flood Warning", phone())); self.assertFalse(alerts.wanted("Special Weather Statement", phone(more=True, types=list(alerts.TYPES))))
        for e, f in {"Severe Thunderstorm Warning": "storm", "Lake Effect Snow Warning": "winter", "Coastal Flood Advisory": "flood", "Heat Advisory": "other", "Wind Advisory": "other"}.items(): self.assertEqual(alerts.family(e), f)

    def test_quiet_clock(self):
        at = lambda h: __import__("datetime").datetime(2026, 12, 25, h, 30, tzinfo=alerts.ZoneInfo("America/New_York")).timestamp()
        q = phone(quiet=[22, 7]); self.assertEqual([alerts.quiet(q, at(h)) for h in (21, 22, 3, 6, 7)], [False, True, True, True, False])

    def test_outside_and_zone(self):
        self.store.save(phone()); a = Fake(); s = alerts.Sender(self.store, a); far = warning(); far["geo"] = {"type": "Polygon", "coordinates": [[[-90, 30], [-89, 30], [-89, 31], [-90, 30]]]}
        s.alerts([far], time.time()); self.assertEqual(a.out, [])
        self.store.run("INSERT INTO zone VALUES(?,?,?)", "42.886,-78.878", '["NYZ010"]', int(time.time())); s.alerts([warning("Winter Storm Warning", geo=None), warning("Winter Storm Warning", "k9", geo=None, zones={"NYZ011"})], time.time())
        self.assertEqual(len(a.out), 1)

    def test_gone_phone_is_forgotten(self):
        self.store.save(phone()); alerts.Sender(self.store, Fake(None)).alerts([warning()], time.time()); self.assertEqual(self.store.phones(), [])

    def test_failed_send_is_tried_again(self):
        self.store.save(phone()); a = Fake(False); s = alerts.Sender(self.store, a); s.alerts([warning()], time.time()); a.answer = True; s.alerts([warning()], time.time()); s.alerts([warning()], time.time()); self.assertEqual(len(a.out), 2)

    def test_soon(self):
        now = time.time(); self.assertIn(alerts.starts(Sky(18), 42.9, -78.9, now)[0], (20,)); self.assertIsNone(alerts.starts(Sky(60), 42.9, -78.9, now)); self.assertEqual(alerts.starts(Sky(0), 42.9, -78.9, now), ("wet",))
        self.store.save(phone()); a = Fake(); s = alerts.Sender(self.store, a)
        go = lambda minutes, sec: s.soon(Sky(minutes, now + sec), now + sec)
        go(60, 0); self.assertEqual(a.out, []); go(18, 240); self.assertEqual(len(a.out), 1); self.assertEqual(a.out[0]["title"], "Rain starting soon")
        go(10, 480); go(0, 900); go(20, 3000); self.assertEqual(len(a.out), 1)      # the same rain, or a short break in it
        go(20, 9000); self.assertEqual(len(a.out), 2)

    def test_hello_once(self):
        now = time.time(); self.store.save(phone()); a = Fake(); s = alerts.Sender(self.store, a)
        self.assertEqual((s.hello(now), s.hello(now)), (1, 0)); self.assertEqual(a.out[0]["title"], "Alerts are on")
        self.store.run("UPDATE sent SET at=0"); self.store.tidy(); self.store.save(phone()); self.assertEqual(s.hello(now), 0)      # saving again, or two weeks later

    def test_signup_server(self):
        import pathlib, subprocess
        s3 = R2(); alerts.request(s3); alerts.request(s3); d = str(alerts.STATE); self.assertIn(b"BEGIN CERTIFICATE REQUEST", s3.f["srv/alerts/request.pem"])
        self.assertEqual(oct(os.stat(d + "/alerts-tls.pem").st_mode & 0o777), "0o600"); alerts.CERT = pathlib.Path(d) / "cert.pem"
        subprocess.run(["openssl", "x509", "-req", "-in", d + "/alerts-tls.csr", "-signkey", d + "/alerts-tls.pem", "-out", str(alerts.CERT)], check=True, capture_output=True)
        alerts.serve(self.store); c = ssl.create_default_context(); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
        def post(path, j):
            try: return urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=c)).open(urllib.request.Request(f"https://127.0.0.1:18443/v1/{path}", json.dumps(j).encode())).status
            except urllib.error.HTTPError as e: return e.code
        self.assertEqual(post("signup", {**phone(), "extra": 1}), 200); self.assertNotIn("extra", self.store.phones()[0])
        for bad in ({**phone(), "token": "x"}, {**phone(), "tz": "Nowhere"}, {**phone(), "places": [{"id": "a b", "n": "", "st": "NY", "la": 1, "lo": -70}]}, [], {}): self.assertEqual(post("signup", bad), 400)
        self.assertEqual(post("remove", {"token": TOK}), 200); self.assertEqual(self.store.phones(), [])
        self.assertEqual([post("signup", phone()) for _ in range(45)][-1], 429)

    def test_apple_signature(self):
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec, utils
        import base64
        k = ec.generate_private_key(ec.SECP256R1()); f = pathlib.Path(os.environ["CWX_STATE"]) / "k.p8"; f.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        h, b, s = alerts.Apple({"p8": f.read_text(), "kid": "K", "team": "T"}).token().split("."); s = base64.urlsafe_b64decode(s + "==")
        k.public_key().verify(utils.encode_dss_signature(int.from_bytes(s[:32], "big"), int.from_bytes(s[32:], "big")), f"{h}.{b}".encode(), ec.ECDSA(hashes.SHA256()))

if __name__ == "__main__": unittest.main()
