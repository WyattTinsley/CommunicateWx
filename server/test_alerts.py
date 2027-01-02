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

    def test_same_alert_once_it_has_begun(self):
        """The Weather Service puts zeros for the start time in updates after an alert begins: still the same alert."""
        say = lambda v: {"event": "Winter Storm Warning", "id": "x", "parameters": {"VTEC": [f"/O.{v}-270102T0000Z/"]}}
        one, two = (alerts.event_key(say(v)) for v in ("NEW.KBUF.WS.W.0005.270101T0000Z", "CON.KBUF.WS.W.0005.000000T0000Z")); self.assertEqual(one, two)
        self.assertNotEqual(one, alerts.event_key(say("NEW.KBUF.WS.W.0006.270101T0000Z")))
        d = tempfile.mkdtemp() + "/a.db"; old = alerts.Store(d); [old.mark(TOK, w) for w in (f"buffalo-ny|{one}.27", "buffalo-ny|ca|Snowfall Warning|f1|red", "daily|2027-01-01")]
        new = alerts.Store(d); self.assertEqual([new.was_sent(TOK, w) for w in (f"buffalo-ny|{one}", "buffalo-ny|ca|Snowfall Warning|f1|red", "daily|2027-01-01")], [True] * 3)      # what was sent under the old names stays sent

    def test_cancelled_or_replaced_is_left_out(self):
        """Both stay on the Weather Service's list for a while, with their old end time."""
        end = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() + 7200))
        F = [{"geometry": None, "properties": {"event": "Winter Storm Watch", "id": k, "ends": end, "geocode": {"UGC": ["NYZ010"]}, "parameters": {"VTEC": [f"/O.{k}.KBUF.WS.A.0002.270101T0000Z-270102T0000Z/"]}}} for k in ("NEW", "CAN", "UPG")]
        keep = alerts.WEB; alerts.WEB = type("W", (), {"get": lambda s, *a, **k: type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: {"features": F}})()})()
        try: self.assertEqual(len(alerts.active()), 1)
        finally: alerts.WEB = keep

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

    def test_canada(self):
        now = time.time(); iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t)); box = {"type": "Polygon", "coordinates": [[[-80, 43], [-79, 43], [-79, 44], [-80, 44], [-80, 43]]]}
        f = lambda **k: {"geometry": box, "properties": {"alert_name_en": "snowfall warning", "feature_id": "fea1-1", "status_en": "issued", "event_end_datetime": iso(now + 7200), "expiration_datetime": iso(now + 3600), "alert_text_en": "Total  amounts\n15 cm.", "risk_colour_en": "yellow", **k}}
        F = [f(), f(status_en="ended", feature_id="x"), f(alert_name_en="special weather statement", feature_id="y"), f(event_end_datetime=iso(now - 60), expiration_datetime=None, feature_id="z")]
        class Web:
            def get(self, *a, **k): return type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: {"features": F}})()
        keep, alerts.WEB = alerts.WEB, Web(); a = Fake(); s = alerts.Sender(self.store, a)
        try:
            self.store.save(phone()); self.assertEqual(s.canada(now), 0)                      # nobody in Canada: not even asked for
            tor = {"id": "toronto-on", "n": "Toronto", "st": "ON", "la": 43.71, "lo": -79.4}; self.store.save(alerts.clean(phone(places=[tor])))
            self.assertEqual(s.canada(now), 1); self.assertEqual(a.out[0]["title"], "Snowfall Warning: Toronto, ON"); self.assertIn("Total amounts 15 cm.", a.out[0]["body"])
            self.assertEqual(s.canada(now + 120), 0); self.assertEqual(s.alerts([warning()], now), 0)   # once, and US alerts are never looked up for it
            F[0] = f(risk_colour_en="red"); self.assertEqual(s.canada(now + 240), 1); self.assertIn("Red level.", a.out[1]["body"])
            F[0] = f(status_en="ended"); s.canada(now + 400); s.canada(now + 8 * 3600); F[0] = f(event_end_datetime=iso(now + 90000)); self.assertEqual(s.canada(now + 9 * 3600), 1)
        finally: alerts.WEB = keep
        self.assertEqual(alerts.clean(phone(places=[{"id": "st-johns-nl", "n": "St. John's", "st": "NL", "la": 47.56, "lo": -52.71}]))["places"][0]["lo"], -52.71)

    def test_canada_forecast(self):
        import canada
        x = lambda n, c, T, s, long="": {"period": {"textForecastName": {"en": n}}, "temperatures": {"temperature": [{"class": {"en": c}, "value": {"en": T}}]}, "abbreviatedForecast": {"textSummary": {"en": s}}, "textSummary": {"en": long}}
        P = canada.periods({"forecastGroup": {"timestamp": {"en": "2026-12-29T21:00:00Z"}, "forecasts": [x("Tonight", "low", -10, "Clear"), x("Wednesday", "high", -2, "Chance of flurries", "Cloudy with 40 percent chance of flurries."), x("Wednesday night", "low", -5, "Snow")]}}, "America/Toronto")
        self.assertEqual([p["startTime"][:13] for p in P], ["2026-12-29T18", "2026-12-30T06", "2026-12-30T18"]); self.assertEqual([p["probabilityOfPrecipitation"]["value"] for p in P], [0, 40, 80])
        p = {"id": "toronto-on", "n": "Toronto", "st": "ON", "la": 43.71, "lo": -79.4}; self.assertEqual(canada.site(p), ("on-143", "America/Toronto"))
        n = alerts.daily_note(p, P, True, alerts.dt.datetime(2026, 12, 30, 12, tzinfo=alerts.dt.timezone.utc).timestamp())
        self.assertEqual(n["title"], "Toronto: high -2° today"); self.assertEqual(n["body"], "Wednesday: chance of flurries, high -2°, 40% chance of rain or snow. Wednesday night: snow, low -5°, 80% chance of rain or snow.")

    def test_soon_other_radars(self):
        self.store.save(phone(places=[{"id": "anchorage-ak", "n": "Anchorage", "st": "AK", "la": 61.22, "lo": -149.9}])); a = Fake(); s = alerts.Sender(self.store, a); now = time.time()
        s.soon(Sky(18), now); self.assertEqual(a.out, [])                            # the lower 48's radar says nothing about Alaska
        s.soon(Sky(18), now, "ALASKA"); self.assertEqual(len(a.out), 1); self.assertIn("Anchorage, AK", a.out[0]["body"])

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

    def test_daily(self):
        import datetime as dt
        z = alerts.ZoneInfo("America/New_York"); at = lambda h, m=5, d=27: dt.datetime(2026, 12, d, h, m, tzinfo=z).timestamp()
        per = lambda n, day, t, a, b, w, pop: {"name": n, "isDaytime": day, "temperature": t, "endTime": dt.datetime(2026, 12, b, 18 if day else 6, tzinfo=z).isoformat(), "shortForecast": w, "probabilityOfPrecipitation": {"value": pop}}
        class F: periods = staticmethod(lambda p: [per("Today", True, 43, 27, 27, "Partly Sunny", 5), per("Tonight", False, 29, 27, 28, "Rain And Snow Likely", 66), per("Monday", True, 39, 28, 28, "Cloudy", None)])
        self.store.save(alerts.clean(phone(daily=7))); a = Fake(); s = alerts.Sender(self.store, a)
        self.assertEqual([s.daily(F, at(*x)) for x in ((6, 59), (7, 0), (7, 1), (8, 0), (7, 0, 28))], [0, 1, 0, 0, 1])
        self.assertEqual(a.out[0]["title"], "Buffalo: high 43° today"); self.assertEqual(a.out[0]["body"], "Today: partly sunny, high 43°. Tonight: rain and snow likely, low 29°, 66% chance of rain or snow.")
        self.assertEqual(alerts.daily_note(phone()["places"][0], F.periods(0), True, at(18))["title"], "Buffalo: low -2° tonight")
        self.store.save(alerts.clean(phone())); self.assertEqual(s.daily(F, at(7, 0, 29)), 0)      # an older app doesn't send the choice

    def test_shift(self):
        import datetime as dt
        z = alerts.ZoneInfo("America/New_York"); at = lambda h, d=27: dt.datetime(2026, 12, d, h, 5, tzinfo=z).timestamp(); D = {27: (40, 0), 28: (40, 0), 29: (30, None)}
        class F: day = staticmethod(lambda p, day, tz: D[day.day])
        self.store.save(alerts.clean(phone(shift=True))); a = Fake(); s = alerts.Sender(self.store, a)
        self.assertEqual(s.shift(F, at(9)), 0); D[28] = (34, 1.5); self.assertEqual(s.shift(F, at(10)), 0); D[28] = (31, 5.2); self.assertEqual(s.shift(F, at(6)), 0)
        self.assertEqual((s.shift(F, at(11)), s.shift(F, at(12))), (1, 0)); self.assertEqual(a.out[0]["body"], "High 31°, was 40°. Snow 5 in, was none.")
        D[29] = (30, 3.0); s.shift(F, at(13)); D[29] = (30, .5); D[30] = (30, 0); self.assertEqual(s.shift(F, at(8, 28)), 1); self.assertEqual(a.out[1]["body"], "Snow under 1 in, was 3 in.")
        a.answer = False; D[29] = (45, .5); s.shift(F, at(9, 28)); a.answer = True; self.assertEqual(s.shift(F, at(10, 28)), 1)      # a failed send is tried again

    def test_forecast_grid(self):
        import datetime as dt
        z = alerts.ZoneInfo("America/New_York"); f = alerts.Forecasts(self.store); f.url = lambda p: "u"; v = lambda t, x: {"validTime": t, "value": x}
        f.kept["u"] = (time.time(), {"maxTemperature": [v("2026-12-27T12:00:00+00:00/PT13H", 0), v("2026-12-28T12:00:00+00:00/PT13H", 5)], "snowfallAmount": [v("2026-12-28T00:00:00+00:00/PT10H", 50.8), v("2026-12-28T10:00:00+00:00/P1DT2H", 0)]})
        hi, snow = f.day(None, dt.date(2026, 12, 28), z); self.assertAlmostEqual(hi, 41); self.assertAlmostEqual(snow, 1); self.assertEqual(f.day(None, dt.date(2026, 12, 29), z), (None, None))

    def test_only_cloudflare(self):
        v = lambda ip: alerts.Web.verify_request(None, None, (ip, 1)); self.assertEqual([v(x) for x in ("173.245.48.9", "172.71.2.3", "104.16.0.1", "127.0.0.1", "8.8.8.8", "172.15.0.1", "104.32.0.1", "5.161.1.1")], [True] * 4 + [False] * 4)
        class Gone:
            def get(self, *a, **k): raise OSError()
        n, keep, alerts.WEB = len(alerts.CLOUDFLARE), alerts.WEB, Gone(); alerts.newer(); alerts.WEB = keep; self.assertEqual(len(alerts.CLOUDFLARE), n)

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
        # what people see outside
        import json as js
        def get(): r = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=c)).open("https://127.0.0.1:18443/v1/reports"); self.assertEqual(r.headers["Access-Control-Allow-Origin"], "*"); return js.loads(r.read())["r"]
        rep = lambda **k: {"id": "a" * 32, "kind": "snow", "la": 42.8864, "lo": -78.8784, **k}
        self.assertEqual(get(), []); self.assertEqual(post("report", rep(name="Wyatt")), 200); self.assertEqual([x[:4] for x in get()], [[42.89, -78.88, "snow", 0]])
        self.assertEqual(post("report", rep(kind="rain")), 200); self.assertEqual([x[2] for x in get()], ["rain"])      # a change replaces it
        for bad in (rep(kind="tornado"), rep(id="x"), rep(la=52, lo=0), rep(la="a"), {"kind": "snow"}): self.assertEqual(post("report", bad), 400)
        self.assertEqual(post("report", rep(kind="")), 200); self.assertEqual(get(), [])
        post("report", rep()); self.store.run("UPDATE seen SET at=at-6000"); alerts.Signup.list = (0, b""); self.assertEqual(get(), []); self.assertEqual(self.store.run("SELECT * FROM seen"), [])
        self.assertEqual([post("tap", {"w": "visit", "f": "tt"}), post("tap", {"w": "store", "f": "tt"}), post("tap", {"w": "x", "f": "tt"}), post("tap", {"w": "visit", "f": "<b>"}), post("tap", [])], [200, 200, 400, 400, 400])
        self.assertEqual(self.store.taps()["from"], {"tt": 1})
        self.assertEqual([post("report", rep()) for _ in range(6)][-1], 429); self.assertEqual(post("signup", phone()), 200)
        self.assertEqual([post("signup", phone()) for _ in range(45)][-1], 429)

    def test_app_page_taps(self):
        s, put = self.store, {}
        class Box: put_object = staticmethod(lambda **k: put.update({k["Key"]: json.loads(k["Body"])}))
        for w, f in (("visit", "fb"), ("visit", "fb"), ("visit", "yt"), ("store", "fb")): s.tap(w, f)
        a = alerts.publish(s, Box, None); h = int(time.time()) // 3600 * 3600; self.assertEqual(a, {"hours": [[h, 3, 1]], "from": {"fb": 2, "yt": 1}})
        self.assertEqual(put["social/clicks.json"]["from"], {"fb": 2, "yt": 1}); put.clear(); alerts.publish(s, Box, a); self.assertEqual(put, {})      # nothing new, nothing written

    def test_flagged_report(self):
        s = self.store; r = {"id": "b" * 32, "kind": "hail", "la": 42.89, "lo": -78.88}; s.report(r); x = s.reports()[0][4]
        self.assertNotIn(x, r["id"]); s.flag("0" * 16, "p"); s.flag(x, "p1"); s.flag(x, "p1"); s.flag(x, "p2"); self.assertEqual(len(s.reports()), 1)      # the same person twice counts once
        s.flag(x, "p3"); self.assertEqual(s.reports(), []); s.report(r); self.assertEqual(s.reports(), [])
        s.report({**r, "id": "c" * 32}); self.assertEqual(len(s.reports()), 1)

    def test_flagged_then_picked_again(self):
        s = self.store; r = {"id": "d" * 32, "kind": "rain", "la": 42.89, "lo": -78.88}; s.report(r); s.run("UPDATE seen SET at=at-60"); x = s.reports()[0][4]; self.assertEqual(x, s.reports()[0][4]); s.flag(x, "p1")
        s.report({**r, "kind": "snow"}); y = s.reports()[0][4]; self.assertNotEqual(x, y)      # phones that hid the first pick show this one
        s.flag(x, "p2"); s.flag(y, "p2"); self.assertEqual(len(s.reports()), 1); s.flag(y, "p3"); self.assertEqual(s.reports(), [])      # but the count goes on

    def test_apple_signature(self):
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec, utils
        import base64
        k = ec.generate_private_key(ec.SECP256R1()); f = pathlib.Path(os.environ["CWX_STATE"]) / "k.p8"; f.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        h, b, s = alerts.Apple({"p8": f.read_text(), "kid": "K", "team": "T"}).token().split("."); s = base64.urlsafe_b64decode(s + "==")
        k.public_key().verify(utils.encode_dss_signature(int.from_bytes(s[:32], "big"), int.from_bytes(s[32:], "big")), f"{h}.{b}".encode(), ec.ECDSA(hashes.SHA256()))

if __name__ == "__main__": unittest.main()
