"""Gets Apple's push key from GitHub's secrets to the map server without anyone typing on the server.
The server makes a lock (an RSA key pair) and puts only its public half on R2. GitHub (.github/workflows/alerts-key.yml) seals the push key with
it, so the file on R2 is no use to anyone else. The server opens it, keeps it readable by itself only, and removes the file from R2.
  python server/alerts_key.py     the GitHub side; needs P8, KEY_ID, TEAM and the R2 settings"""
import json, os, pathlib, re, sys

PUB, SEALED = "srv/alerts/lock.pem", "srv/alerts/key.bin"
BUCKET = os.environ.get("R2_BUCKET", "wyattsweather")

def r2():
    import boto3
    return boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")

def _pad():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    return padding.OAEP(padding.MGF1(hashes.SHA256()), hashes.SHA256(), None)

def seal(pub, data):
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import serialization
    k = Fernet.generate_key(); return serialization.load_pem_public_key(pub).encrypt(k, _pad()) + b"|" + Fernet(k).encrypt(data)

def unseal(priv, blob):
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import serialization
    key = serialization.load_pem_private_key(priv, None); n = key.key_size // 8
    return Fernet(key.decrypt(blob[:n], _pad())).decrypt(blob[n + 1:])

def private(path, data):
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f: f.write(data)

def fetch(state, s3):
    """On the server: the push key as {"p8", "kid", "team"}, or None while GitHub hasn't sent one."""
    lock, kept = pathlib.Path(state) / "alerts-lock.pem", pathlib.Path(state) / "apns.json"
    if not lock.exists():
        from cryptography.hazmat.primitives import serialization as s
        from cryptography.hazmat.primitives.asymmetric import rsa
        private(lock, rsa.generate_private_key(65537, 3072).private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()))
    from cryptography.hazmat.primitives import serialization as s
    pub = s.load_pem_private_key(lock.read_bytes(), None).public_key().public_bytes(s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo)
    s3.put_object(Bucket=BUCKET, Key=PUB, Body=pub, ContentType="text/plain", CacheControl="no-store")
    if sent(s3):
        private(kept, unseal(lock.read_bytes(), s3.get_object(Bucket=BUCKET, Key=SEALED)["Body"].read())); s3.delete_object(Bucket=BUCKET, Key=SEALED)
    return json.loads(kept.read_text()) if kept.exists() else None

def sent(s3): return bool(s3.list_objects_v2(Bucket=BUCKET, Prefix=SEALED).get("Contents"))

def main():
    from cryptography.hazmat.primitives import serialization
    p8, kid, team = (os.environ.get(k, "").strip() for k in ("P8", "KEY_ID", "TEAM"))
    body = "".join(re.sub(r"-+\s*(BEGIN|END)[A-Z ]*-*", "", p8).replace("-", "").split())      # lines can get lost when it is pasted
    pem = "-----BEGIN PRIVATE KEY-----\n" + "\n".join(re.findall(".{1,64}", body)) + "\n-----END PRIVATE KEY-----\n"
    bad = [n for n, v in (("APNS_KEY_ID", kid), ("APPLE_TEAM_ID", team)) if not re.fullmatch(r"[A-Z0-9]{10}", v)]
    try: serialization.load_pem_private_key(pem.encode(), None)
    except Exception: bad.append("APNS_KEY_P8")
    if bad: sys.exit("::error::These secrets are missing or not whole: " + ", ".join(bad))
    s3 = r2(); pub = s3.get_object(Bucket=BUCKET, Key=PUB)["Body"].read()
    s3.put_object(Bucket=BUCKET, Key=SEALED, Body=seal(pub, json.dumps({"p8": pem, "kid": kid, "team": team}).encode()), CacheControl="no-store")
    print("Sent. The server picks it up within a minute or two.")

if __name__ == "__main__": main()
