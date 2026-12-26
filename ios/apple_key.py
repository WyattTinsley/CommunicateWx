"""Checks the four Apple secrets before the long Mac build. Never prints a value.
  apple_key.py FILE           writes the .p8 key to FILE, tidied up
  apple_key.py FILE --ask     also signs in to App Store Connect with it
  apple_key.py FILE --ask --register TEAMFILE   also registers the app's two name tags and writes the team ID Apple gives them"""
import base64, json, os, re, subprocess, sys, time, urllib.error, urllib.request

def stop(msg): print("::error::" + msg); sys.exit(1)
def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

team, kid, iss, p8 = (os.environ.get(k, "").strip() for k in ("TEAM", "KEY_ID", "ISSUER", "P8"))
bad = [f"{n} {why}" for n, ok, why in (
    ("APPLE_TEAM_ID", re.fullmatch(r"[A-Z0-9]{10}", team), "should be 10 capital letters and numbers"),
    ("ASC_KEY_ID", re.fullmatch(r"[A-Z0-9]{10}", kid), "should be 10 capital letters and numbers"),
    ("ASC_ISSUER_ID", re.fullmatch(r"[0-9a-fA-F-]{36}", iss), "should be 36 characters with dashes")) if not ok]
if team and team == kid: bad.append("APPLE_TEAM_ID and ASC_KEY_ID are the same value")
# the BEGIN and END lines or the line breaks can get lost when it is pasted
body = "".join(re.sub(r"-+\s*(BEGIN|END)[A-Z ]*-*", "", p8).replace("-", "").split())
path = sys.argv[1]
with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write("-----BEGIN PRIVATE KEY-----\n" + "\n".join(re.findall(".{1,64}", body)) + "\n-----END PRIVATE KEY-----\n")
if subprocess.run(["openssl", "pkey", "-in", path, "-noout"], capture_output=True).returncode:
    bad.append("ASC_KEY_P8 isn't a whole key" if body else "ASC_KEY_P8 is empty")
if bad: stop("; ".join(bad))
print("The four secrets look right.")

if "--ask" in sys.argv:
    now = int(time.time())
    msg = ".".join(b64(json.dumps(x).encode()) for x in ({"alg": "ES256", "kid": kid, "typ": "JWT"}, {"iss": iss, "iat": now, "exp": now + 600, "aud": "appstoreconnect-v1"}))
    der, i, raw = subprocess.run(["openssl", "dgst", "-sha256", "-sign", path], input=msg.encode(), capture_output=True, check=True).stdout, 2, b""
    for _ in "rs":   # Apple wants the two numbers side by side, openssl wraps them
        n = der[i + 1]; raw += der[i + 2:i + 2 + n].lstrip(b"\0").rjust(32, b"\0"); i += 2 + n
    def ask(what, send=None):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.appstoreconnect.apple.com/v1/" + what, send and json.dumps({"data": send}).encode(), {"Authorization": f"Bearer {msg}.{b64(raw)}", "Content-Type": "application/json"}), timeout=30) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            try: why = "; ".join(x.get("detail") or x.get("title", "") for x in json.load(e)["errors"])
            except Exception: why = ""
            return e.code, why
    code, ans = ask("apps?filter[bundleId]=com.communicateweather.app&limit=5")
    if code != 200: stop(f"Apple said no to the key ({code}). {ans}")
    print("Apple accepted the key. App record:", "there" if ans["data"] else "not made yet")
    code, ans = ask("users?limit=1")
    if code != 200: stop(f"The key works, but it doesn't have Admin access ({code}). {ans}")
    print("The key has Admin access.")
    code, ans = ask("bundleIds?limit=200")
    if code != 200: stop(f"Apple didn't list the name tags ({code}). {ans}")
    tags = {x["attributes"]["identifier"]: x["attributes"] for x in ans["data"]}
    if "--register" in sys.argv:
        for name, tag in (("CommunicateWeather", "com.communicateweather.app"), ("CommunicateWeather widgets", "com.communicateweather.app.widgets")):
            if tag not in tags:
                code, ans = ask("bundleIds", {"type": "bundleIds", "attributes": {"identifier": tag, "name": name, "platform": "IOS"}})
                if code not in (200, 201): stop(f"Apple didn't register {tag} ({code}). {ans}")
                tags[tag] = ans["data"]["attributes"]; print("Registered", tag)
    real = (tags.get("com.communicateweather.app") or {}).get("seedId") or ""
    if real: print("APPLE_TEAM_ID", "matches Apple's." if real == team else "is NOT the one Apple has for this key. Using Apple's.")
    if "--register" in sys.argv:
        with open(sys.argv[sys.argv.index("--register") + 1], "w") as f: f.write(real or team)
