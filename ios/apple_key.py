"""Signs the iPhone app through Apple's own web API (used by .github/workflows/ios-release.yml). Never prints a secret.
Xcode's built-in sign-in refuses this kind of key ("Authentication failed"), though the web API takes it, so Xcode gets everything ready made.
  apple_key.py check     looks over the four secrets, signs in, says what Apple has
  apple_key.py prepare   a certificate and two provisioning profiles for this run, put where Xcode looks (Mac only)
  apple_key.py done      takes them away again. Builds already sent to Apple are not affected."""
import base64, json, os, plistlib, re, secrets, subprocess, sys, time, urllib.error, urllib.request

APP = "com.communicateweather.app"
PARTS = {APP: ("CommunicateWeather", "ios/App/App.entitlements"), APP + ".widgets": ("CommunicateWeather widgets", "ios/Widgets/Widgets.entitlements")}
TMP = os.environ.get("RUNNER_TEMP", "/tmp")
KEY, CHAIN, STATE = f"{TMP}/key.p8", f"{TMP}/sign.keychain-db", f"{TMP}/apple.json"
SHELVES = [os.path.expanduser(p) for p in ("~/Library/MobileDevice/Provisioning Profiles", "~/Library/Developer/Xcode/UserData/Provisioning Profiles")]

def stop(msg): print("::error::" + msg); sys.exit(1)
def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def run(*a, **k):
    r = subprocess.run(a, capture_output=True, **k)
    if r.returncode: stop(f"{a[0]} {a[1]} failed: {r.stderr.decode()[-300:]}")
    return r.stdout
def private(path, data):
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f: f.write(data)

def four():
    team, kid, iss, p8 = (os.environ.get(k, "").strip() for k in ("TEAM", "KEY_ID", "ISSUER", "P8"))
    bad = [f"{n} {why}" for n, ok, why in (
        ("APPLE_TEAM_ID", re.fullmatch(r"[A-Z0-9]{10}", team), "should be 10 capital letters and numbers"),
        ("ASC_KEY_ID", re.fullmatch(r"[A-Z0-9]{10}", kid), "should be 10 capital letters and numbers"),
        ("ASC_ISSUER_ID", re.fullmatch(r"[0-9a-fA-F-]{36}", iss), "should be 36 characters with dashes")) if not ok]
    if team and team == kid: bad.append("APPLE_TEAM_ID and ASC_KEY_ID are the same value")
    # the BEGIN and END lines or the line breaks can get lost when it is pasted
    body = "".join(re.sub(r"-+\s*(BEGIN|END)[A-Z ]*-*", "", p8).replace("-", "").split())
    private(KEY, ("-----BEGIN PRIVATE KEY-----\n" + "\n".join(re.findall(".{1,64}", body)) + "\n-----END PRIVATE KEY-----\n").encode())
    if subprocess.run(["openssl", "pkey", "-in", KEY, "-noout"], capture_output=True).returncode:
        bad.append("ASC_KEY_P8 isn't a whole key" if body else "ASC_KEY_P8 is empty")
    if bad: stop("; ".join(bad))
    return team, kid, iss

def token(kid, iss):
    now = int(time.time())
    msg = ".".join(b64(json.dumps(x).encode()) for x in ({"alg": "ES256", "kid": kid, "typ": "JWT"}, {"iss": iss, "iat": now, "exp": now + 600, "aud": "appstoreconnect-v1"}))
    der, i, raw = run("openssl", "dgst", "-sha256", "-sign", KEY, input=msg.encode()), 2, b""
    for _ in "rs":   # Apple wants the two numbers side by side, openssl wraps them
        n = der[i + 1]; raw += der[i + 2:i + 2 + n].lstrip(b"\0").rjust(32, b"\0"); i += 2 + n
    return msg + "." + b64(raw)

def ask(what, send=None, method=None, need=""):
    """Apple's answer. With need, anything but a yes stops the run and says what was being done."""
    q = urllib.request.Request("https://api.appstoreconnect.apple.com/v1/" + what, send and json.dumps({"data": send}).encode(), {"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(q, timeout=30) as r: b = r.read(); return json.loads(b)["data"] if b else []
    except urllib.error.HTTPError as e:
        try: why = "; ".join(x.get("detail") or x.get("title", "") for x in json.load(e)["errors"])
        except Exception: why = ""
        if need: stop(f"{need}: Apple said no ({e.code}). {why}")
        return None
def link(kind, id): return {"data": {"type": kind, "id": id}}

def check(team):
    print("The four secrets look right.")
    app = ask(f"apps?filter[bundleId]={APP}&limit=5", need="Signing in with the key")
    print("Apple accepted the key. App record:", "there" if app else "not made yet")
    ask("users?limit=1", need="The key works, but not with Admin access")
    ids = {x["attributes"]["identifier"]: x for x in ask("bundleIds?limit=200", need="Listing the name tags")}
    for tag, (name, _) in PARTS.items():
        if tag not in ids:
            ids[tag] = ask("bundleIds", {"type": "bundleIds", "attributes": {"identifier": tag, "name": name, "platform": "IOS"}}, need=f"Registering {tag}")
            print("Registered", tag)
        print(tag, "can use:", ", ".join(sorted(x["attributes"]["capabilityType"] for x in ask(f"bundleIds/{ids[tag]['id']}/bundleIdCapabilities", need="Reading its settings"))) or "nothing")
    if ids[APP]["attributes"].get("seedId", team) != team: stop("APPLE_TEAM_ID isn't the team this key belongs to")
    return ids

def missing(want, have):
    """The permissions the app asks for that its profile doesn't give."""
    return [k + (f" ({', '.join(v)})" if isinstance(v, list) else "") for k, v in want.items() if (not set(v) <= set(have.get(k) or []) if isinstance(v, list) else have.get(k) != v)]

def prepare(ids, team):
    word, state = secrets.token_hex(16), {"profiles": []}
    def note(): private(STATE, json.dumps(state).encode())
    ssl = "/usr/bin/openssl"   # Apple's own, whose .p12 files Keychain can read
    run(ssl, "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", f"{TMP}/c.key", "-out", f"{TMP}/c.csr", "-subj", "/CN=CommunicateWeather GitHub")
    cert = ask("certificates", {"type": "certificates", "attributes": {"certificateType": "DISTRIBUTION", "csrContent": open(f"{TMP}/c.csr").read()}}, need="Making a certificate")
    state["cert"] = cert["id"]; note()
    private(f"{TMP}/c.cer", base64.b64decode(cert["attributes"]["certificateContent"]))
    run(ssl, "x509", "-inform", "DER", "-in", f"{TMP}/c.cer", "-out", f"{TMP}/c.pem")
    run(ssl, "pkcs12", "-export", "-inkey", f"{TMP}/c.key", "-in", f"{TMP}/c.pem", "-out", f"{TMP}/c.p12", "-passout", "pass:" + word)
    run("curl", "-fsS", "--retry", "3", "-o", f"{TMP}/apple.cer", "https://www.apple.com/certificateauthority/AppleWWDRCAG3.cer")
    run("security", "create-keychain", "-p", word, CHAIN); run("security", "set-keychain-settings", "-lut", "3600", CHAIN); run("security", "unlock-keychain", "-p", word, CHAIN)
    run("security", "import", f"{TMP}/apple.cer", "-k", CHAIN)
    run("security", "import", f"{TMP}/c.p12", "-k", CHAIN, "-P", word, "-T", "/usr/bin/codesign", "-T", "/usr/bin/security")
    run("security", "set-key-partition-list", "-S", "apple-tool:,apple:", "-s", "-k", word, CHAIN)
    run("security", "list-keychains", "-d", "user", "-s", CHAIN, *re.findall(r'"(.+?)"', run("security", "list-keychains", "-d", "user").decode()))
    for f in ("c.key", "c.p12"): os.remove(f"{TMP}/{f}")
    names, bad = {}, []
    for tag, (_, ent) in PARTS.items():
        name = f"{tag} {os.environ.get('GITHUB_RUN_ID', int(time.time()))}-{os.environ.get('GITHUB_RUN_ATTEMPT', 1)}"
        p = ask("profiles", {"type": "profiles", "attributes": {"name": name, "profileType": "IOS_APP_STORE"},
            "relationships": {"bundleId": link("bundleIds", ids[tag]["id"]), "certificates": {"data": [{"type": "certificates", "id": cert["id"]}]}}}, need=f"Making a profile for {tag}")
        state["profiles"].append(p["id"]); note(); names[tag] = name
        data = base64.b64decode(p["attributes"]["profileContent"])
        for d in SHELVES: os.makedirs(d, exist_ok=True); private(f"{d}/{p['attributes']['uuid']}.mobileprovision", data)
        have = plistlib.loads(data[data.index(b"<?xml"):data.index(b"</plist>") + 8])["Entitlements"]
        bad += [f"{tag}: {x}" for x in missing(plistlib.load(open(ent, "rb")), have)]
    if bad: stop("These still have to be turned on at developer.apple.com, Identifiers: " + "; ".join(bad))
    with open(f"{TMP}/export.plist", "wb") as f:
        plistlib.dump({"method": "app-store-connect", "destination": "export", "teamID": team, "signingStyle": "manual", "signingCertificate": "Apple Distribution",
            "provisioningProfiles": names, "manageAppVersionAndBuildNumber": False, "uploadSymbols": True}, f)
    print("Certificate and profiles are ready.")

def done():
    if os.path.exists(STATE):
        s = json.load(open(STATE))
        for what in [f"profiles/{p}" for p in s["profiles"]] + [f"certificates/{s['cert']}"]:   # only the ones this run made
            print(what.split("/")[0], "removed" if ask(what, method="DELETE") is not None else "NOT removed")
    if os.path.exists(CHAIN): subprocess.run(["security", "delete-keychain", CHAIN])
    if os.path.exists(KEY): os.remove(KEY)

if __name__ == "__main__":
    team, kid, iss = four(); TOKEN = token(kid, iss)
    if sys.argv[1] == "done": done()
    else:
        ids = check(team)
        if sys.argv[1] == "prepare": prepare(ids, team)
