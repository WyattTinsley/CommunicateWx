"""Read a file back from the map storage (Cloudflare R2).

Builds used to read through the public address (maps.communicatewx.com). Cloudflare's bot protection now answers
GitHub's machines there with a "Just a moment..." robot check (HTTP 403), so the builds couldn't see which hours were
already published, the server's heartbeat, or the running totals. When the storage keys are present (GitHub secrets,
/etc/cwx.env on the server) this reads straight from R2's own address, which has no robot check; otherwise it falls back
to the public address."""
import json, os, time

PUBLIC = (os.environ.get("R2_PUBLIC_URL") or "https://maps.communicatewx.com").rstrip("/")
_s3 = None

def _client():
    global _s3
    if _s3 is None:
        ep = os.environ.get("R2_ENDPOINT")       # GitHub uses AWS_* names, the server's /etc/cwx.env uses R2_* names
        k = os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("R2_ACCESS_KEY_ID"); s = os.environ.get("AWS_SECRET_ACCESS_KEY") or os.environ.get("R2_SECRET_ACCESS_KEY")
        if not (ep and k and s and os.environ.get("R2_BUCKET")): _s3 = False; return _s3
        try:
            import boto3
            from botocore.config import Config
            _s3 = boto3.client("s3", endpoint_url=ep, aws_access_key_id=k, aws_secret_access_key=s, region_name="auto",
                               config=Config(connect_timeout=15, read_timeout=60, retries={"max_attempts": 3},
                                             request_checksum_calculation="when_required", response_checksum_validation="when_required"))
        except Exception as e:
            print("r2read: no direct storage access:", type(e).__name__, e, flush=True); _s3 = False
    return _s3

def key_of(url_or_key):
    """'https://maps.communicatewx.com/h/gfs/x/index.json?v=1' -> 'h/gfs/x/index.json'."""
    k = url_or_key.split("?")[0]
    if k.startswith(PUBLIC + "/"): k = k[len(PUBLIC) + 1:]
    elif k.startswith("http"): k = k.split("/", 3)[3] if k.count("/") >= 3 else k
    return k.lstrip("/")

def get_bytes(url_or_key):
    """The file's bytes, or None if it doesn't exist or can't be read."""
    key = key_of(url_or_key); c = _client()
    if c:
        try: return c.get_object(Bucket=os.environ["R2_BUCKET"], Key=key)["Body"].read()
        except Exception as e:
            if "NoSuchKey" in type(e).__name__ or "NoSuchKey" in str(e) or "404" in str(e): return None
            print(f"r2read: {key}: {type(e).__name__}: {str(e)[:100]}", flush=True)
    import requests
    try:
        r = requests.get(f"{PUBLIC}/{key}", params={"t": time.time()}, timeout=30)
        if r.ok and "text/html" not in r.headers.get("content-type", ""): return r.content
    except Exception: pass
    return None

def get_json(url_or_key):
    b = get_bytes(url_or_key)
    if b is None: return None
    try: return json.loads(b)
    except Exception: return None


def live_manifest():
    """The site's current model list. communicatewx.com now sits behind Cloudflare, which robot-checks GitHub's machines,
    so read the copy each build saves to storage (site/manifest.json) first; then a recovery file; then the website."""
    m = get_json("site/manifest.json")
    if m and m.get("models"): return m
    f = os.environ.get("LIVE_MANIFEST_FILE")
    if f and os.path.exists(f):
        try:
            m = json.load(open(f))
            if m.get("models"): print("live manifest: from recovery file", f, flush=True); return m
        except Exception as e: print("live manifest file:", e, flush=True)
    import requests
    try:
        r = requests.get(os.environ.get("LIVE_MANIFEST", "https://communicatewx.com/data/manifest.json"), params={"t": time.time()}, timeout=30)
        if r.ok and "json" in r.headers.get("content-type", ""): return r.json()
        print("live manifest: website answered", r.status_code, flush=True)
    except Exception as e: print("live manifest:", type(e).__name__, e, flush=True)
    return None
