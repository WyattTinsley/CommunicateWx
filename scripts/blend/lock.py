"""The part of CommunicateWeather One that is in Plus. Everything in map storage can be read by anyone who knows its name, so a file that is in
Plus gets an ending nobody can guess: 054-1a2b3c4d.pk goes online as 054-1a2b3c4d.{24 letters and digits}.pk. The ending is worked out from the
whole name and a key that only GitHub and our server have (server/plus.py gives subscribers the address). index.json lists those hours under
"more" instead of "h", without the ending. Nothing is locked until site/plus.json says "on": true."""
import functools, hashlib, hmac, json, os
from pathlib import Path

FREE = {"cwxai": 48, "cwxaiens": 48, "cwxhr": 48}              # the last free hour of each model

@functools.lru_cache(None)
def on(): return json.loads((Path(__file__).resolve().parents[2] / "site" / "plus.json").read_text()).get("on") is True

def key():
    """The key of the endings, made from the map storage's own secret, so there is nothing more to keep. plus_key.py sends it to the server."""
    s = os.environ.get("AWS_SECRET_ACCESS_KEY") or os.environ.get("R2_SECRET_ACCESS_KEY")
    if not s: raise RuntimeError("the storage key is missing")
    return hmac.new(s.encode(), b"communicateweather plus files", hashlib.sha256).hexdigest()

def name(path, k=None):
    """aimodel/h/cwxai/RUN/054-1a2b3c4d.pk: the name it goes online under."""
    a, dot, b = path.rpartition("."); return f"{a}.{hmac.new((k or key()).encode(), path.encode(), hashlib.sha256).hexdigest()[:24]}{dot}{b}"

def free(mid): return FREE[mid] if on() else None

def place(st, f, mid):
    """Where a pack file (h/cwxai/RUN/054-1a2b3c4d.pk) goes in the storage."""
    n = free(mid); return f if n is None or int(os.path.basename(f)[:3]) <= n else name(st.p + f)[len(st.p):]

def index(body, mid):
    """index.json as it goes online: the free hours, and the others apart."""
    n = free(mid)
    if n is None: return body
    X = json.loads(body); H = X["h"]; X["locked"] = n; X["h"] = {h: v for h, v in H.items() if int(h) <= n}; X["more"] = {h: v for h, v in H.items() if int(h) > n}
    return json.dumps(X, separators=(",", ":")).encode()

def old(st, k, body):
    """The pack files of run k (h/cwxai/RUN/) that its newest index (the whole one) doesn't use any more."""
    live = {k + v[0] + ".pk" for v in json.loads(body)["h"].values()}; mid = k.rstrip("/").split("/")[-2]; live = {place(st, f, mid) for f in live}
    return [x for x in st.keys(k) if x.endswith(".pk") and x not in live]

def towns(st, f, body, mid):
    """[(name, contents)] of one state's airport numbers: the free hours for everyone, all of them under the locked name."""
    n = free(mid)
    if n is None: return [(f, body)]
    D = json.loads(body); m = sum(h <= n for h in D["hours"]); D["hours"] = D["hours"][:m]; D["locked"] = n
    for a in D["airports"].values(): a["v"] = {k: v[:m] for k, v in a["v"].items()}
    return [(name(st.p + f)[len(st.p):], body), (f, json.dumps(D, separators=(",", ":")).encode())]
