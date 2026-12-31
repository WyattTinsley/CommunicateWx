"""Wyatt's Facebook Page through Facebook's own API, for social.py. (Without a sign-in Facebook often sends the server to its sign-in page.)

The Page's key gets here the way the push key does (server/alerts_key.py): Wyatt puts FB_TOKEN in GitHub's secrets, .github/workflows/facebook-key.yml
asks Facebook for the Page's own key with it and seals that for this server. No key is ever printed: only error numbers and Facebook's reason are.
  python server/facebook.py     the GitHub side; needs FB_TOKEN and the R2 settings"""
import json, os, pathlib, re, sys, time
import datetime as dt
import requests

API = "https://graph.facebook.com/v25.0/"
PUB, SEALED = "srv/social/lock.pem", "srv/social/key.bin"
PAGE = "communicateweather"

class Refused(Exception): pass

def ask(path, key, **q):
    """One question to Facebook. The key goes in a header, so it can't show up in an address or an error."""
    try: r = requests.get(API + path, params=q, headers={"Authorization": "Bearer " + key}, timeout=20)
    except requests.RequestException as e: raise Refused(f"no answer ({type(e).__name__})") from None
    try: d = r.json()
    except ValueError: raise Refused(f"answer {r.status_code} isn't readable") from None
    if "error" in d:
        e = d["error"]; why = " ".join(str(e.get(k) or "") for k in ("error_user_title", "error_user_msg", "message")).replace(key, "***")
        why = re.sub(r"[A-Za-z0-9_|%-]{20,}|\d{6,}", "***", why)[:300]             # the log is public: nothing that looks like a key or an id
        raise Refused(f"{path.split('/')[-1] if '/' in path else 'page'}: error {e.get('code')}/{e.get('error_subcode')} ({e.get('type')}): {why}")
    return d

def read(key, title):
    """The Page's followers and its ten newest reels, in the shape social.py keeps."""
    f = ask(key["id"], key["token"], fields="followers_count")["followers_count"]; vids = []
    for x in ask(key["id"] + "/video_reels", key["token"], fields="id,description,created_time,views,published", limit=10).get("data", []):
        if x.get("published") is False: continue               # a scheduled reel stays off the public page
        if "views" not in x: raise Refused("reels came without views")
        vids.append({"id": x["id"], "t": title(x.get("description")), "u": f'https://www.facebook.com/reel/{int(x["id"])}', "v": int(x["views"]),
                     "at": int(dt.datetime.strptime(x["created_time"], "%Y-%m-%dT%H:%M:%S%z").timestamp())})
    r = {"f": int(f)}
    if vids: r.update(v=sum(x["v"] for x in vids), vids=vids)
    return r

def page_key(token):
    """The Page's own key from Wyatt's, or a plain reason why not."""
    want = "id,name,username,access_token"
    pages = ask("me/accounts", token, fields=want, limit=50).get("data", [])
    allowed = []
    if not pages:                                             # a Page inside a business portfolio is left out of that list, so ask for it itself
        info = ask("debug_token", token, input_token=token)["data"]; allowed = sorted(info.get("scopes", []))
        ids = sorted({i for g in info.get("granular_scopes", []) for i in g.get("target_ids", [])})
        print("Allowed:", ", ".join(allowed) or "nothing", "| Pages or businesses ticked:", len(ids))
        for i in ids + ["CommunicateWeather"]:
            try: p = ask(i, token, fields=want)
            except Refused as e: print("Asked for one by itself:", e); continue
            if p.get("access_token"): pages.append(p); break
    hit = [p for p in pages if PAGE in ((p.get("name") or "") + " " + (p.get("username") or "")).lower().replace(" ", "")] or (pages if len(pages) == 1 else [])
    if not hit: raise Refused(f"the token sees {len(pages)} Pages, and none is CommunicateWeather: the Page has to be ticked when Facebook asks which ones to allow (allowed now: {', '.join(allowed) or 'see the token'})")
    ends = ask("debug_token", token, input_token=hit[0]["access_token"])["data"].get("expires_at", 0)
    if ends: raise Refused(f"the Page's key would stop working in {max(0, ends - time.time()) / 3600:.0f} hours: the token wasn't extended first")
    return {"id": hit[0]["id"], "token": hit[0]["access_token"]}

def fetch(state, s3):
    """On the server: {"id", "token"}, or None while GitHub hasn't sent one."""
    import alerts_key as K
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric import rsa
    lock, kept = pathlib.Path(state) / "social-lock.pem", pathlib.Path(state) / "facebook.json"
    if not lock.exists(): K.private(lock, rsa.generate_private_key(65537, 3072).private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()))
    if s3.list_objects_v2(Bucket=K.BUCKET, Prefix=SEALED).get("Contents"):
        K.private(kept, K.unseal(lock.read_bytes(), s3.get_object(Bucket=K.BUCKET, Key=SEALED)["Body"].read())); s3.delete_object(Bucket=K.BUCKET, Key=SEALED)
    pub = s.load_pem_private_key(lock.read_bytes(), None).public_key().public_bytes(s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo)
    s3.put_object(Bucket=K.BUCKET, Key=PUB, Body=pub, ContentType="text/plain", CacheControl="no-store")
    return json.loads(kept.read_text()) if kept.exists() else None

def main():
    import alerts_key as K
    token = "".join(os.environ.get("FB_TOKEN", "").split())
    if not token: sys.exit("::error::The secret FB_TOKEN is missing")
    try: key = page_key(token); r = read(key, lambda t: (t or "")[:40])
    except Refused as e: sys.exit(f"::error::Facebook said no: {e}")
    print("Works:", r["f"], "followers,", len(r.get("vids", [])), "reels,", r.get("v"), "views")
    s3 = K.r2(); s3.put_object(Bucket=K.BUCKET, Key=SEALED, Body=K.seal(s3.get_object(Bucket=K.BUCKET, Key=PUB)["Body"].read(), json.dumps(key).encode()), CacheControl="no-store")
    print("Sent. The server picks it up within ten minutes.")

if __name__ == "__main__": main()
