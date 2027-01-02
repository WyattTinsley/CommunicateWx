"""python server/test_plus.py     (made-up payments signed with made-up keys; nothing here talks to Stripe, Apple or an email server)"""
import base64, datetime as dt, hashlib, hmac, http.client, http.server, json, os, pathlib, tempfile, threading, time, unittest
os.environ["CWX_STATE"] = tempfile.mkdtemp(); os.environ["ALERTS_PORT"] = "18444"
import sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts" / "blend"))
import alerts, alerts_key, lock, plus, plus_key      # noqa: E402
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils

SECRET = "whsec_test"; NOW = int(time.time()); DAY = 86400
CONF = {"on": True, "stripe_product": "prod_plus", "stripe_links": ["plink_plus"], "widget_links": ["plink_widget"], "widget_prices": ["price_widget"], "apple_products": ["m", "y"], "google": "g-client", "apple": "a-client", "files": "ab" * 32, "stripe_secret": SECRET, "mail_host": "", "mail_port": 587, "mail_from": ""}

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
    def put_object(self, Bucket, Key, Body, **k): self.f[Bucket, Key] = Body
    def get_object(self, Bucket, Key): import io; return {"Body": io.BytesIO(self.f[Bucket, Key])}
    def delete_object(self, Bucket, Key): self.f.pop((Bucket, Key))
    def list_objects_v2(self, Bucket, Prefix): return {"Contents": [{"Key": k} for b, k in sorted(self.f) if b == Bucket and k.startswith(Prefix)]}

class Who:
    """Stands in for Google's and Apple's sign-in."""
    def __init__(self, kid="k1"): self.key = rsa.generate_private_key(65537, 2048); self.kid = kid; self.asked = 0
    def keys(self, url=None):
        self.asked += 1; n = self.key.public_key().public_numbers(); b = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=").decode(); return [{"kty": "RSA", "kid": self.kid, "n": b(n.n.to_bytes(256, "big")), "e": b(n.e.to_bytes(3, "big"))}]
    def sign(self, nonce, sub="1", w="google", head=None, **k):
        b = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=").decode(); now = int(time.time())
        j = {"iss": plus.IDP[w][0][0], "aud": CONF[w], "sub": sub, "iat": now, "exp": now + 600, "nonce": nonce, **k}; s = b(json.dumps({"alg": "RS256", "kid": self.kid, **(head or {})}).encode()) + "." + b(json.dumps(j).encode())
        return s + "." + b(self.key.sign(s.encode(), padding.PKCS1v15(), hashes.SHA256()))
WHO = Who()

def signed(ev, secret=SECRET, t=None):
    body, t = json.dumps(ev).encode(), str(t or int(time.time())); return body, f"t={t},v1={'0' * 64},v1={hmac.new(secret.encode(), t.encode() + b'.' + body, hashlib.sha256).hexdigest()},v0=x"

class T(unittest.TestCase):
    def setUp(self):
        self.s3 = R2(); self.p = p = plus.Plus(":memory:", CONF, self.s3, SHOP.root); self.sent = []; p.post = lambda to, c: self.sent.append((to, c)); p.keys.get = WHO.keys
    def no(self, why, f, *a):
        with self.assertRaises(plus.No) as e: f(*a)
        self.assertEqual(e.exception.why, why)
    def login(self, email="a@b.co"): self.p.code({"email": email}); return self.p.signin({"email": email, "code": self.sent[-1][1]})["token"]
    def tap(self, w="google", by=WHO, **k): a = self.p.start({}); return self.p.idp({"with": w, "key": a["key"], "id_token": by.sign(a["nonce"], w=w, **k)})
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

    # ---- Google and Apple
    def test_google(self):
        a = self.tap(email="A@gmail.com", email_verified=True); self.assertEqual((a["email"], a["with"], a["plus"]), ("a@gmail.com", ["google"], False)); self.assertEqual(self.tap(email="a@gmail.com", email_verified=True)["id"], a["id"]); self.assertEqual(self.sent, [])
        self.assertEqual(self.p.me({"token": self.login("a@gmail.com")})["id"], a["id"])      # the same address by code is the same account
        self.checkout("card@b.co", ref=a["id"]); self.plan(); self.assertTrue(self.on(a["token"])); self.assertTrue(self.tap()["plus"])
        self.assertTrue(self.p.apple({"jws": SHOP.buy(), "token": self.tap("google", sub="7")["token"]})["plus"])
    def test_google_doesnt_take_over(self):
        mine = self.p.me({"token": self.login("a@work.co")})["id"]
        for i, k in enumerate(({"email": "a@work.co", "email_verified": True}, {"email": "a@work.co", "email_verified": False, "hd": "work.co"}, {"email": "a@work.co"})): self.assertNotEqual(self.tap(sub=f"x{i}", **k)["id"], mine)
        self.assertEqual(self.tap(sub="y", email="a@work.co", email_verified=True, hd="work.co")["id"], mine)
    def test_apple_id(self):
        a = self.tap("apple"); self.assertEqual((a["email"], a["with"]), (None, ["apple"])); self.assertEqual(self.tap("apple")["id"], a["id"]); self.assertNotEqual(self.tap("google")["id"], a["id"])
        self.p.delete({"token": a["token"]}); self.no("signin", self.p.me, {"token": a["token"]}); self.assertNotIn("apple:1", "\n".join(self.p.db.iterdump())); self.assertNotEqual(self.tap("apple")["id"], a["id"])
    def test_idp_fakes(self):
        a = self.p.start({}); go = lambda t, **k: self.p.idp({"with": "google", "key": a["key"], "id_token": t, **k}); other = Who()
        for t in (other.sign(a["nonce"]), WHO.sign("x"), WHO.sign(a["key"]), WHO.sign(a["nonce"], w="apple"), WHO.sign(a["nonce"], aud="else"), WHO.sign(a["nonce"], aud=["g-client"]), WHO.sign(a["nonce"], iss="https://evil"), WHO.sign(a["nonce"], exp=NOW - 9), WHO.sign(a["nonce"], iat=NOW - 1000), WHO.sign(a["nonce"], iat=NOW + 999), WHO.sign(a["nonce"], sub=""), WHO.sign(a["nonce"], head={"alg": "none"}), WHO.sign(a["nonce"], head={"alg": "HS256"}), WHO.sign(a["nonce"], head={"kid": "zz"}), WHO.sign(a["nonce"])[:-5] + "AAAAA", "", "a.b.c", "x" * 9000): self.no("signature", go, t)
        good = WHO.sign(a["nonce"]); go(good); self.no("expired", go, good); self.no("with", self.p.idp, {"with": "facebook", "key": "x", "id_token": good}); self.p.conf = {**CONF, "google": ""}; self.no("with", go, good)
    def test_idp_keys(self):
        n = WHO.asked; self.tap(); self.tap(); self.assertEqual(WHO.asked, n + 1); new = Who("k2"); self.p.keys.get = new.keys
        self.no("signature", lambda: self.tap(by=new)); at, K = self.p.keys.have["google"]; self.p.keys.have["google"] = (at - 61, K); self.tap(by=new)      # new keys are looked up, at most once a minute
        def down(url): raise OSError
        self.p.keys.get = down; at, K = self.p.keys.have["google"]; self.p.keys.have["google"] = (at - 4000, K); self.tap(by=new); self.p.keys.have = {}; self.no("keys", lambda: self.tap(by=new))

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

    # ---- the website widget
    def shop(self, sub="sub_w", email="shop@b.co"): self.p.stripe(*signed({"type": "checkout.session.completed", "created": NOW, "data": {"object": {"payment_link": "plink_widget", "subscription": sub, "customer_details": {"email": email}}}}))
    def wplan(self, status="active", kind="updated", at=0, days=30, start=0, sub="sub_w", price="price_widget", **k): self.p.stripe(*signed({"type": "customer.subscription." + kind, "created": NOW + at, "data": {"object": {"id": sub, "status": status, "items": {"data": [{"price": {"id": price, "product": "prod_w"}, "current_period_end": NOW + days * DAY, "current_period_start": NOW + start * DAY}]}, **k}}}))
    def key(self): self.keys = []; self.p.post_key = lambda to, k: self.keys.append((to, k)); self.shop(); return self.keys[0][1]
    def up(self, k): return self.p.widget({"key": k})["on"]
    def test_widget_buys_and_cancels(self):
        k = self.key(); self.assertEqual(self.keys, [("shop@b.co", k)]); self.assertRegex(k, r"^[0-9a-f]{20}$"); self.assertTrue(self.up(k))
        self.wplan(kind="created"); self.shop(); self.assertEqual(len(self.keys), 1); self.assertTrue(self.up(k))      # Stripe may say it twice: one email
        self.wplan(at=5, cancel_at_period_end=True); self.assertTrue(self.up(k)); self.wplan("canceled", "deleted", at=9); self.assertFalse(self.up(k)); self.shop(); self.wplan(at=10); self.assertFalse(self.up(k))
        for x in ("", "x", None, 5, "%"): self.assertFalse(self.up(x))
        self.shop("sub_w2"); self.assertNotEqual(self.keys[1][1], k); self.assertTrue(self.up(self.keys[1][1])); self.assertFalse(self.up(k)); self.assertNotIn("shop@b.co", "\n".join(self.p.db.iterdump()))
    def test_widget_not_paid(self):
        self.wplan(kind="created"); k = self.key(); self.assertEqual(self.p.run("SELECT until FROM paid"), [(NOW + 30 * DAY,)])      # the plan's message came first: its date stays
        self.wplan("past_due", at=1, start=-1); self.assertTrue(self.up(k)); self.wplan("past_due", at=2, start=-8); self.assertFalse(self.up(k)); self.wplan(at=3); self.assertTrue(self.up(k)); self.wplan("unpaid", at=4); self.assertFalse(self.up(k))
        self.p.run("UPDATE paid SET until=?, stamp=0", NOW - 3 * DAY); self.assertFalse(self.up(k))
    def test_widget_isnt_plus(self):
        k = self.key(); self.wplan(); t = self.login("shop@b.co"); self.assertFalse(self.on(t)); self.checkout("shop@b.co"); self.plan(); self.assertTrue(self.on(t)); self.plan("canceled", "deleted", at=9); self.assertFalse(self.on(t)); self.assertTrue(self.up(k))
        self.wplan("canceled", "deleted", at=9, price="price_else"); self.assertTrue(self.up(k))
    def test_widget_email_fails(self):
        def down(to, k): raise OSError
        self.p.post_key = down; self.no("mail", self.shop); k = self.key(); self.assertTrue(self.up(k)); self.assertEqual(len(self.p.run("SELECT * FROM widget")), 1)      # Stripe tries again, and then it goes out
        sent = []; p = plus.Plus(":memory:", CONF); p.send = lambda *a: sent.append(a); p.post_key("a@b.co", "k1"); self.assertIn(plus.PAGE + "k1\n", sent[0][2])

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
        t = self.p.apple({"jws": SHOP.buy()})["token"]; k = "aimodel/h/cwxai/2026123100/a-1.pk"; self.assertEqual(self.p.files({"token": t, "keys": [k]})["urls"], {k: f"{plus.MAPS}/{lock.name(k, CONF['files'])}"})
        for K in (["backup/plus.sql"], ["aimodel/../backup/plus.sql"], ["srv/alerts/key.bin"], [], "aimodel/x", [k] * 201, [5]): self.no("keys", self.p.files, {"token": t, "keys": K})
    def test_free(self):
        self.p.conf = {**CONF, "free": ["me@gmail.com"]}; t = self.login("me@gmail.com"); m = self.p.me({"token": t}); self.assertEqual((m["plus"], m["via"], m["until"]), (True, "free", None)); self.p.delete({"token": t})
        self.assertFalse(self.on(self.login("you@gmail.com"))); self.assertTrue(self.tap(email="me@gmail.com", email_verified=True)["plus"])
        for x in (self.tap(sub="8", email="me@gmail.com", email_verified=False), self.tap("apple", sub="9", email="me@gmail.com", email_verified=True)): self.assertFalse(x["plus"])          # said, not proven
        self.p.conf = {**CONF, "free": ["me@b.co"]}; self.assertTrue(self.tap(sub="10", email="Me@b.co", email_verified=True)["plus"])      # an address of their own, in a Google account
        for x in (self.tap(sub="11", email="me@b.co", email_verified=False), self.tap("apple", sub="12", email="me@b.co", email_verified=True), self.tap(sub="13", email="you@b.co", email_verified=True)): self.assertFalse(x["plus"])
        self.assertFalse(self.p.state(None, "a:1")["plus"])
    def test_free_sealed(self):
        d = tempfile.mkdtemp(); k = rsa.generate_private_key(65537, 3072); (pathlib.Path(d) / "alerts-lock.pem").write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        x = plus_key.hide(k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo), " Tester@B.co "); self.assertEqual(plus_key.testers(d, [x, "bad", x[:-8] + "AAAAAAA="]), ["tester@b.co"])
        self.p.conf = {**CONF, "free": plus_key.testers(d, [x])}; self.assertTrue(self.on(self.login("tester@b.co"))); self.assertFalse(self.on(self.login("else@b.co")))
    def test_delete(self):
        t = self.login(); self.checkout(); self.plan(); self.no("cancel", self.p.delete, {"token": t}); self.p.delete({"token": t, "sure": True})
        self.no("signin", self.p.me, {"token": t}); self.assertNotIn("a@b.co", "\n".join(self.p.db.iterdump()))
        t = self.login(); self.p.tidy(); (b,) = [v for (_, k), v in self.s3.f.items() if k.startswith("srv/plus/")]; self.assertNotIn(b"a@b.co", b); self.assertIn(b"a@b.co", Fernet(base64.urlsafe_b64encode(bytes.fromhex(CONF["files"]))).decrypt(b)); self.p.run("UPDATE device SET at=1"); self.p.tidy(); self.no("signin", self.p.me, {"token": t})

    def test_backup(self):
        """One a day under a name nobody can guess, 14 days of them. The old public name goes, and nothing else does."""
        d = lambda n: f"{dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=n):%Y%m%d}"; put = lambda k: self.s3.put_object("wyattsweather", "srv/plus/" + k, b"x")
        for k in ("backup.bin", "key.bin", f"{d(14)}-{'a' * 32}.bin", f"{d(13)}-{'b' * 32}.bin"): put(k)
        self.p.tidy(); self.p.tidy(); K = [k[9:] for _, k in sorted(self.s3.f) if k.startswith("srv/plus/")]
        self.assertEqual([K[0], K[2]], [f"{d(13)}-{'b' * 32}.bin", "key.bin"]); self.assertEqual(len(K), 3); self.assertRegex(K[1], d(0) + r"-[0-9a-f]{32}\.bin")

    # ---- the switch, the secrets and the real server
    def test_switched_off(self):
        d = tempfile.mkdtemp(); plus.start(d, None, {**CONF, "on": False}); self.assertIsNone(plus.P); self.assertEqual(os.listdir(d), [])
    def test_secrets_sealed(self):
        d, s3 = tempfile.mkdtemp(), R2(); alerts_key.fetch(d, s3); self.assertIsNone(plus_key.fetch(d, s3)); keep, alerts_key.r2 = alerts_key.r2, lambda: s3
        os.environ.update(R2_SECRET_ACCESS_KEY="r2", STRIPE_SECRET="whsec_abc", MAIL_USER="u", MAIL_PASS="pw123")
        try: plus_key.main()
        finally: alerts_key.r2 = keep
        self.assertNotIn(b"whsec_abc", s3.f[alerts_key.BUCKET, plus_key.SEALED]); self.assertEqual(plus_key.fetch(d, s3), {"stripe_secret": "whsec_abc", "mail_user": "u", "mail_pass": "pw123", "files": lock.key()}); self.assertFalse(plus_key.sent(s3))
    def test_rehearsal(self):
        run = "aimodel/h/cwxai/2027010100/"; f = "120-ab"; B = "wyattsweather"; s3 = self.s3; L = []; keep = plus.HOOK, plus.log; s3.f[B, run + "index.json"] = json.dumps({"locked": 48, "h": {}, "more": {"60": ["060-x", [1]], "120": [f, [1]]}}).encode()
        s3.list_objects_v2 = lambda **k: {"CommonPrefixes": [{"Prefix": "aimodel/h/cwxai/2026123118/"}, {"Prefix": run}]}; s3.head_object = lambda Bucket, Key: s3.f[Bucket, Key]; plus.log = lambda *a: L.append(" ".join(map(str, a)))
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), alerts.Signup); threading.Thread(target=web.serve_forever, daemon=True).start(); plus.HOOK = f"http://127.0.0.1:{web.server_port}/v1/plus/stripe"; plus.P = self.p; before = "\n".join(self.p.db.iterdump())
        try:
            self.p.rehearse(); self.assertIn("the locked maps failed", L[0]); s3.f[B, lock.name(run + f + ".pk", CONF["files"])] = b"x"; self.p.rehearse(); self.assertIn("all work", L[2]); self.assertIn("got 200", L[3])
            self.p.conf = {**CONF, "stripe_secret": ""}; self.p.rehearse(); self.assertIn("buying failed", L[4]); self.assertIn("failed: 400", L[5]); self.assertEqual("\n".join(self.p.db.iterdump()), before); self.assertEqual(self.sent, [])
        finally: plus.HOOK, plus.log = keep; plus.P = None; web.shutdown(); web.server_close()
    def test_server(self):
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), alerts.Signup); threading.Thread(target=web.serve_forever, daemon=True).start()
        def post(path, body, **head):
            c = http.client.HTTPConnection("127.0.0.1", web.server_port); c.request("POST", "/v1/plus/" + path, body if isinstance(body, bytes) else json.dumps(body), head); r = c.getresponse(); return r.status, json.loads(r.read() or b"{}")
        try:
            self.assertEqual(post("code", {"email": "a@b.co"})[0], 404); plus.P = self.p      # off, then on
            self.assertEqual(post("code", {"email": "a@b.co"}), (200, {})); st, r = post("signin", {"email": "a@b.co", "code": self.sent[-1][1]}); self.assertEqual((st, r["plus"]), (200, False))
            self.assertEqual(post("files", {"token": r["token"], "keys": ["aimodel/x"]}), (402, {"no": "plus"})); self.assertEqual(post("me", {"token": "x"})[0], 401); self.assertEqual(post("widget", {"key": "x"}), (200, {"on": False}))
            b, s = signed({"type": "x", "data": {"object": {}}, "pad": "x" * 20000}); self.assertEqual(post("stripe", b, **{"Stripe-Signature": s})[0], 200); self.assertEqual(post("stripe", b)[0], 400)
            self.assertEqual([post(*x)[0] for x in (("me", b"["), ("me", []), ("me", {}), ("tidy", {}), ("person", {}), ("run", {}), ("signin", {"email": 5, "code": 5}))], [400, 400, 400, 404, 404, 404, 400])
            self.assertEqual([post("code", {"email": f"{i}@b.co"})[0] for i in range(10)][-1], 429)
        finally: plus.P = None; web.shutdown(); web.server_close()

if __name__ == "__main__": unittest.main()
