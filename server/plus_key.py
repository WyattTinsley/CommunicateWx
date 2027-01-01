"""Gets Plus's secrets (Stripe's signing secret, the email sender's sign-in, and the key of the locked map files, scripts/blend/lock.py) from GitHub to the map server, sealed the way alerts_key.py seals Apple's push key.
  python server/plus_key.py     the GitHub side (.github/workflows/plus-key.yml); needs STRIPE_SECRET, MAIL_USER, MAIL_PASS and the R2 settings
  python server/plus_key.py someone@example.com     a line for "free_sealed" in plus.json: that account gets Plus for free. This code is public, so only the server can read who it is"""
import base64, json, os, pathlib, sys
import alerts_key as K

SEALED = "srv/plus/key.bin"

def sent(s3): return bool(s3.list_objects_v2(Bucket=K.BUCKET, Prefix=SEALED).get("Contents"))

def fetch(state, s3):
    """On the server: {"stripe_secret", "mail_user", "mail_pass", "files"}, or None while GitHub hasn't sent them."""
    kept = pathlib.Path(state) / "plus-key.json"
    if sent(s3):
        K.private(kept, K.unseal((pathlib.Path(state) / "alerts-lock.pem").read_bytes(), s3.get_object(Bucket=K.BUCKET, Key=SEALED)["Body"].read())); s3.delete_object(Bucket=K.BUCKET, Key=SEALED)
    return json.loads(kept.read_text()) if kept.exists() else None

def testers(state, lines):
    """On the server: the addresses behind "free_sealed". A line that doesn't open is left out."""
    out = []
    for x in lines:
        try: out.append(K.unseal((pathlib.Path(state) / "alerts-lock.pem").read_bytes(), base64.b64decode(x)).decode())
        except Exception as e: print("alerts: plus: a free account's line didn't open, failed:", type(e).__name__, flush=True)
    return out

def hide(pub, mail): return base64.b64encode(K.seal(pub, mail.strip().lower().encode())).decode()

def main():
    if sys.argv[1:]:
        from urllib.request import Request, urlopen
        pub = urlopen(Request("https://maps.communicatewx.com/" + K.PUB, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read(); print(*(hide(pub, m) for m in sys.argv[1:]), sep="\n"); return
    v = {k: os.environ.get(e, "").strip() for k, e in (("stripe_secret", "STRIPE_SECRET"), ("mail_user", "MAIL_USER"), ("mail_pass", "MAIL_PASS"))}
    if not v["stripe_secret"].startswith("whsec_") or not v["mail_user"] or not v["mail_pass"]: sys.exit("::error::A secret is missing or not whole: PLUS_STRIPE_WEBHOOK (starts with whsec_), PLUS_MAIL_USER, PLUS_MAIL_PASS")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts" / "blend")); import lock; v["files"] = lock.key()
    s3 = K.r2(); s3.put_object(Bucket=K.BUCKET, Key=SEALED, Body=K.seal(s3.get_object(Bucket=K.BUCKET, Key=K.PUB)["Body"].read(), json.dumps(v).encode()), CacheControl="no-store")
    print("Sent. The server picks it up within about 10 minutes.")

if __name__ == "__main__": main()
