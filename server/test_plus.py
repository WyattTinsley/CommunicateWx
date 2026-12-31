"""python server/test_plus.py     (made-up payments signed with made-up keys; nothing here talks to Stripe, Apple or an email server)"""
import base64, datetime as dt, hashlib, hmac, http.client, http.server, json, os, pathlib, tempfile, threading, time, unittest
os.environ["CWX_STATE"] = tempfile.mkdtemp(); os.environ["ALERTS_PORT"] = "18444"
import alerts, alerts_key, plus, plus_key
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

SECRET = "whsec_test"; NOW = int(time.time()); DAY = 86400
CONF = {"on": True, "stripe_product": "prod_plus", "stripe_links": ["plink_plus"], "apple_products": ["m", "y"], "bucket": "locked", "stripe_secret": SECRET, "mail_host": "", "mail_port": 587, "mail_from": ""}

def cert(name, key, by=None, bykey=None, ca=True, oid=None):
    n = lambda x: x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, x)]); at = dt.datetime.now(dt.timezone.utc)
    b = x509.CertificateBuilder().subject_name(n(name)).issuer_name(by or n(name)).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(at - dt.timedelta(days=30)).not_valid_after(at + dt.timedelta(days=30))
    b = b.add_extension(x509.BasicConstraints(ca, None), True)
    if oid: b = b.add_extension(x509.UnrecognizedExtension(x509.ObjectIdentifier("1.2.840.113635.100.6." + oid), b"\x05\x00"), False)
    return b.sign(bykey or key, hashes.SHA256())

class Shop:
    """Stands in for Apple: its own root, middle and signing certificates."""
    def __init__(self, leaf="11.1", mid="2.1", ca=True):
        r, m, self.key = (ec.generate_private_key(ec.SECP256R1()) for _ in range(3)); R = cert("root", r); M = cert("mid", m, R.subject, r, ca, mid); L = cert("leaf", self.key, M.subject, m, False, leaf)
        self.chain = [base64.b64encode(c.public_bytes(serialization.Encoding.DER)).decode() for c in (L, M, R)]; self.root = R.fingerprint(hashes.SHA256()).hex()
    def sign(self, j, **head):
        b = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=").decode(); s = b(json.dumps({"alg": "ES256", "x5c": self.chain, **head}).encode()) + "." + b(json.dumps(j).encode())
        r, t = utils.decode_dss_signature(self.key.sign(s.encode(), ec.ECDSA(hashes.SHA256()))); return s + "." + b(r.to_bytes(32, "big") + t.to_bytes(32, "big"))
    def buy(self, orig="1", tx=None, days=30, at=0, **k):
        return self.sign({"bundleId": plus.BUNDLE, "productId": "m", "environment": "Production", "originalTransactionId": orig, "transactionId": tx or orig, "expiresDate": (NOW + days * DAY) * 1000, "signedDate": (NOW + at) * 1000, **k})
    def note(self, tx, **renew):
        d = {"signedTransactionInfo": tx}
        if renew: d["signedRenewalInfo"] = self.sign({"signedDate": NOW * 1000, **renew})
        return {"signedPayload": self.sign({"notificationType": "DID_RENEW", "signedDate": NOW * 1000, "data": d})}

SHOP = Shop()
class R2:
    def __init__(self): self.f = {}
    def generate_presigned_url(self, op, Params, ExpiresIn): return f"https://r2/{Params['Bucket']}/{Params['Key']}?{ExpiresIn}"
    def put_object(self, Bucket, Key, Body, **k): self.f[Bucket, Key] = Body
    def get_object(self, Bucket, Key): import io; return {"Body": io.BytesIO(self.f[Bucket, Key])}
    def delete_object(self, Bucket, Key): self.f.pop((Bucket, Key))
    def list_objects_v2(self, Bucket, Prefix): return {"Contents": [1]} if (Bucket, Prefix) in self.f else {}

def signed(ev, secret=SECRET, t=None):
    body, t = json.dumps(ev).encode(), str(t or int(time.time())); return body, f"t={t},v1={'0' * 64},v1={hmac.new(secret.encode(), t.encode() + b'.' + body, hashlib.sha256).hexdigest()},v0=x"

class T(unittest.TestCase):
    def setUp(self):
        self.s3 = R2(); self.p = p = plus.Plus(":memory:", CONF, self.s3, SHOP.root); self.sent = []; p.post = lambda to, c: self.sent.append((to, c))
    def no(self, why, f, *a):
        with self.assertRaises(plus.No) as e: f(*a)
        self.assertEqual(e.exception.why, why)
    def login(self, email="a@b.co"): self.p.code({"email": email}); return self.p.signin({"email": email, "code": self.sent[-1][1]})["token"]
    def plan(self, status="active", kind="updated", at=0, days=30, product="prod_plus", start=0, **k):
        self.p.stripe(*signed({"type": "customer.subscription." + kind, "created": NOW + at, "data": {"object": {"id": "sub_1", "status": status, "items": {"data": [{"price": {"product": product}, "current_period_end": NOW + days * DAY, "current_period_start": NOW + start * DAY}]}, **k}}}))
    def checkout(self, email="a@b.co", link="plink_plus", ref=None):
        self.p.stripe(*signed({"type": "checkout.session.completed", "created": NOW, "data": {"object": {"payment_link": link, "subscription": "sub_1", "client_reference_id": ref, "customer_details": {"email": email}}}}))
    def on(self, t): return self.p.me({"token": t})["plus"]

    # ---- signing in
    def test_code(self):
        t = self.login(" A@b.co "); self.assertEqual(self.sent[0][0], "a@b.co"); self.assertEqual(self.p.me({"token": t})["email"], "a@b.co"); self.assertFalse(self.on(t))
        self.no("expired", self.p.signin, {"email": "a@b.co", "code": self.sent[-1][1]})      # a code works once
        self.no("plus", self.p.files, {"token": t, "keys": ["aimodel/x"]})
        dump = "\n".join(self.p.db.iterdump()); self.assertNotIn(t, dump); self.p.out({"token": t}); self.no("signin", self.p.me, {"token": t})
    def test_guessing(self):
        self.p.code({"email": "a@b.co"}); c = self.sent[-1][1]; bad = "000000" if c != "000000" else "111111"
        for _ in range(5): self.no("code", self.p.signin, {"email": "a@b.co", "code": bad})
        self.no("expired", self.p.signin, {"email": "a@b.co", "code": c})
        for _ in range(4): self.p.code({"email": "a@b.co"})
        self.no("wait", self.p.code, {"email": "a@b.co"}); self.p.run("UPDATE code SET at=at-601"); self.no("expired", self.p.signin, {"email": "a@b.co", "code": self.sent[-1][1]})
        for e in ("x", "a@b", "a@b.co\nBcc: c@d.co", "a b@c.co", None, "a@b.co,c@d.co"): self.no("email", self.p.code, {"email": e})
    def test_devices(self):
        a = self.p.person("a@b.co"); T = [self.p.device(person=a) for _ in range(9)]; self.no("signin", self.p.me, {"token": T[0]}); self.p.me({"token": T[1]}); self.p.me({"token": T[8]})
        for t in ("", None, 5, "x" * 43): self.no("signin", self.p.me, {"token": t})

    # ---- Stripe
    def test_stripe_buys_and_cancels(self):
        t = self.login(); self.checkout(); self.assertFalse(self.on(t)); self.plan(); m = self.p.me({"token": t}); self.assertEqual((m["plus"], m["via"], m["renews"]), (True, "stripe", True))
        self.plan(at=5, cancel_at_period_end=True); m = self.p.me({"token": t}); self.assertEqual((m["plus"], m["renews"]), (True, False))      # paid for, so it stays until the end
        self.plan(at=1); self.assertFalse(self.p.me({"token": t})["renews"])      # an older message that comes late changes nothing
        self.plan("canceled", "deleted", at=9); self.assertFalse(self.on(t)); self.plan(at=10); self.assertFalse(self.on(t))      # refunded and cancelled: over for good
    def test_stripe_any_order_and_other_email(self):
        t = self.login(); me = self.p.me({"token": t}); self.plan(kind="created"); self.assertFalse(self.on(t)); self.checkout("other@b.co", ref=me["id"]); self.assertTrue(self.on(t))
        self.checkout("thief@b.co"); self.assertTrue(self.on(t)); self.assertFalse(self.on(self.login("thief@b.co")))      # a plan stays with who bought it
    def test_stripe_card_fails(self):
        t = self.login(); self.checkout(); self.plan("past_due", start=-1); self.assertTrue(self.on(t)); self.plan("past_due", at=1, start=-8); self.assertFalse(self.on(t)); self.plan(at=2); self.assertTrue(self.on(t))
        self.plan("unpaid", at=3); self.assertFalse(self.on(t)); self.plan(at=4, days=-3); self.assertFalse(self.on(t))
    def test_stripe_fakes(self):
        t = self.login(); self.checkout(); ev = {"type": "customer.subscription.updated", "created": NOW, "data": {"object": {}}}
        for body, head in (signed(ev, "whsec_other"), (signed(ev)[0] + b" ", signed(ev)[1]), (b"{}", None), (b"{}", ""), (b"{}", "t=,v1="), (b"{}", "t=1,v1=é")): self.no("signature", self.p.stripe, body, head)
        self.no("old", self.p.stripe, *signed(ev, t=NOW - 400)); self.p.conf = {**CONF, "stripe_secret": ""}; self.no("signature", self.p.stripe, *signed(ev, "")); self.p.conf = CONF
        self.plan(product="prod_business"); self.assertFalse(self.on(t)); self.checkout("shop@b.co", link="plink_business"); self.assertFalse(self.p.run("SELECT 1 FROM person WHERE email='shop@b.co'"))

    # ---- Apple
    def test_apple_without_email(self):
        r = self.p.apple({"jws": SHOP.buy()}); self.assertEqual((r["plus"], r["via"], r["email"]), (True, "apple", None)); self.assertEqual(self.p.apple({"jws": SHOP.buy(), "token": r["token"]})["token"], r["token"])
        self.assertEqual(self.p.apple({"jws": SHOP.buy("2"), "token": "gone"})["plus"], True)
    def test_apple_joins_account(self):
        t = self.login(); self.assertTrue(self.p.apple({"jws": SHOP.buy(), "token": t})["plus"]); web = self.login(); self.assertTrue(self.on(web))      # bought on the phone, works on the website
        self.p.apple_note(SHOP.note(SHOP.buy(tx="9", days=60))); self.assertGreater(self.p.me({"token": web})["until"], NOW + 59 * DAY)
    def test_apple_refund_and_end(self):
        t = self.p.apple({"jws": SHOP.buy()})["token"]; self.p.apple_note(SHOP.note(SHOP.buy(at=5, revocationDate=NOW * 1000), autoRenewStatus=0)); self.assertFalse(self.on(t))
        self.p.apple({"jws": SHOP.buy(), "token": t}); self.assertFalse(self.on(t))      # sending the old receipt again doesn't bring it back
        t = self.p.apple({"jws": SHOP.buy("3", days=-1)})["token"]; self.assertFalse(self.on(t))
        self.p.apple_note(SHOP.note(SHOP.buy("3", days=-1), autoRenewStatus=1, gracePeriodExpiresDate=(NOW + DAY) * 1000)); self.assertTrue(self.on(t))
    def test_apple_fakes(self):
        good = SHOP.buy(); a, b, c = good.split("."); other = Shop(); x = json.loads(base64.urlsafe_b64decode(b + "==")); x["expiresDate"] += 1; b2 = base64.urlsafe_b64encode(json.dumps(x).encode()).rstrip(b"=").decode()
        for j in (other.buy(), f"{a}.{b2}.{c}", f"{a}.{b}.{'A' * 86}", "", "a.b.c", SHOP.sign({}, alg="none"), other.sign({}, x5c=SHOP.chain), other.sign({}, x5c=other.chain[:2] + SHOP.chain[2:]), SHOP.buy(at=9999), SHOP.buy(at=-40 * DAY)): self.no("signature", self.p.apple, {"jws": j})
        for k in ({"leaf": None}, {"mid": None}, {"ca": False}):
            s = Shop(**k); self.p.root = s.root; self.no("signature", self.p.apple, {"jws": s.buy()})
        self.p.root = SHOP.root
        for k in ({"bundleId": "com.other"}, {"productId": "z"}, {"environment": "Xcode"}): self.no("product", self.p.apple, {"jws": SHOP.buy(**k)})
        self.assertEqual(self.p.run("SELECT * FROM paid"), []); self.assertEqual(plus.Plus(":memory:", CONF).root, plus.APPLE_ROOT)

    # ---- files, deleting, tidying
    def test_files(self):
        t = self.p.apple({"jws": SHOP.buy()})["token"]; k = "aimodel/h/cwxai/2026123100/a-1.pk"; self.assertEqual(self.p.files({"token": t, "keys": [k]})["urls"], {k: f"https://r2/locked/{k}?3600"})
        for K in (["backup/plus.sql"], ["aimodel/../backup/plus.sql"], ["srv/alerts/key.bin"], [], "aimodel/x", [k] * 201, [5]): self.no("keys", self.p.files, {"token": t, "keys": K})
    def test_delete(self):
        t = self.login(); self.checkout(); self.plan(); self.no("cancel", self.p.delete, {"token": t}); self.p.delete({"token": t, "sure": True})
        self.no("signin", self.p.me, {"token": t}); self.assertNotIn("a@b.co", "\n".join(self.p.db.iterdump()))
        t = self.login(); self.p.tidy(); self.assertIn(b"a@b.co", self.s3.f["locked", "backup/plus.sql"]); self.p.run("UPDATE device SET at=1"); self.p.tidy(); self.no("signin", self.p.me, {"token": t})

    # ---- the switch, the secrets and the real server
    def test_switched_off(self):
        self.assertIs(json.loads((plus.HERE / "plus.json").read_text())["on"], False); d = tempfile.mkdtemp(); plus.start(d, None); self.assertIsNone(plus.P); self.assertEqual(os.listdir(d), [])
    def test_secrets_sealed(self):
        d, s3 = tempfile.mkdtemp(), R2(); alerts_key.fetch(d, s3); self.assertIsNone(plus_key.fetch(d, s3)); keep, alerts_key.r2 = alerts_key.r2, lambda: s3
        os.environ.update(STRIPE_SECRET="whsec_abc", MAIL_USER="u", MAIL_PASS="pw123")
        try: plus_key.main()
        finally: alerts_key.r2 = keep
        self.assertNotIn(b"whsec_abc", s3.f[alerts_key.BUCKET, plus_key.SEALED]); self.assertEqual(plus_key.fetch(d, s3), {"stripe_secret": "whsec_abc", "mail_user": "u", "mail_pass": "pw123"}); self.assertFalse(plus_key.sent(s3))
    def test_server(self):
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), alerts.Signup); threading.Thread(target=web.serve_forever, daemon=True).start()
        def post(path, body, **head):
            c = http.client.HTTPConnection("127.0.0.1", web.server_port); c.request("POST", "/v1/plus/" + path, body if isinstance(body, bytes) else json.dumps(body), head); r = c.getresponse(); return r.status, json.loads(r.read() or b"{}")
        try:
            self.assertEqual(post("code", {"email": "a@b.co"})[0], 404); plus.P = self.p      # off, then on
            self.assertEqual(post("code", {"email": "a@b.co"}), (200, {})); st, r = post("signin", {"email": "a@b.co", "code": self.sent[-1][1]}); self.assertEqual((st, r["plus"]), (200, False))
            self.assertEqual(post("files", {"token": r["token"], "keys": ["aimodel/x"]}), (402, {"no": "plus"})); self.assertEqual(post("me", {"token": "x"})[0], 401)
            b, s = signed({"type": "x", "data": {"object": {}}, "pad": "x" * 20000}); self.assertEqual(post("stripe", b, **{"Stripe-Signature": s})[0], 200); self.assertEqual(post("stripe", b)[0], 400)
            self.assertEqual([post(*x)[0] for x in (("me", b"["), ("me", []), ("me", {}), ("tidy", {}), ("person", {}), ("run", {}), ("signin", {"email": 5, "code": 5}))], [400, 400, 400, 404, 404, 404, 400])
            self.assertEqual([post("code", {"email": f"{i}@b.co"})[0] for i in range(10)][-1], 429)
        finally: plus.P = None; web.shutdown(); web.server_close()

if __name__ == "__main__": unittest.main()
