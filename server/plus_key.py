"""Gets Plus's secrets (Stripe's signing secret, the email sender's sign-in, and the key of the locked map files, scripts/blend/lock.py) from GitHub to the map server, sealed the way alerts_key.py seals Apple's push key.
  python server/plus_key.py     the GitHub side (.github/workflows/plus-key.yml); needs STRIPE_SECRET, MAIL_USER, MAIL_PASS and the R2 settings. BMC_TOKEN (Buy Me a Coffee, for server/week.py) goes along when it is there"""
import json, os, pathlib, sys
import alerts_key as K

SEALED = "srv/plus/key.bin"

def sent(s3): return bool(s3.list_objects_v2(Bucket=K.BUCKET, Prefix=SEALED).get("Contents"))

def fetch(state, s3):
    """On the server: {"stripe_secret", "mail_user", "mail_pass", "files", "coffee"?}, or None while GitHub hasn't sent them."""
    kept = pathlib.Path(state) / "plus-key.json"
    if sent(s3):
        K.private(kept, K.unseal((pathlib.Path(state) / "alerts-lock.pem").read_bytes(), s3.get_object(Bucket=K.BUCKET, Key=SEALED)["Body"].read())); s3.delete_object(Bucket=K.BUCKET, Key=SEALED)
    return json.loads(kept.read_text()) if kept.exists() else None

def main():
    v = {k: os.environ.get(e, "").strip() for k, e in (("stripe_secret", "STRIPE_SECRET"), ("mail_user", "MAIL_USER"), ("mail_pass", "MAIL_PASS"))}
    if not v["stripe_secret"].startswith("whsec_") or not v["mail_user"] or not v["mail_pass"]: sys.exit("::error::A secret is missing or not whole: PLUS_STRIPE_WEBHOOK (starts with whsec_), PLUS_MAIL_USER, PLUS_MAIL_PASS")
    if os.environ.get("BMC_TOKEN", "").strip(): v["coffee"] = "".join(os.environ["BMC_TOKEN"].split()).removeprefix("Bearer")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts" / "blend")); import lock; v["files"] = lock.key()
    s3 = K.r2(); s3.put_object(Bucket=K.BUCKET, Key=SEALED, Body=K.seal(s3.get_object(Bucket=K.BUCKET, Key=K.PUB)["Body"].read(), json.dumps(v).encode()), CacheControl="no-store")
    print("Sent. The server picks it up within about 10 minutes.")

if __name__ == "__main__": main()
