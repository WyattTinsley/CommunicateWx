"""The public numbers of CommunicateWeather's social accounts, read once a minute for the page communicatewx.com/stats.html.

watcher.py starts this next to the radar and the alerts and starts it again if it stops. It opens the same public pages any
visitor sees, without signing in, and writes nothing private. Facebook goes through its own API once Wyatt's Page key is here (facebook.py):

  R2 social/now.json    every minute (Facebook every 10, unless its Page key is here): followers and views of each account, when each was last read, and the newest videos
  R2 social/past.json   every 10 minutes: {"yt": [[time, followers, views or null], ...], "fb": ..., "tt": ...}, oldest first;
                         TikTok's have a fourth number, likes, since Dec 28

What "views" is differs by site. YouTube shows a total for the whole channel. Facebook and TikTok only show the ten newest
videos, and Facebook rounds them (25K); a video that drops off that list stays in the total with its last count. A site that stops answering keeps its last numbers and their time, and is asked less
and less often until it answers again. X and Instagram turn away anyone who isn't signed in, so they aren't read.

This file watches itself: when an update changes it, it stops, and watcher.py starts the new one.
Try it without R2:  SOCIAL_OUT=/tmp/x SOCIAL_ONCE=1 python server/social.py        Tests: python server/test_social.py"""
import datetime as dt, html, json, os, pathlib, re, sys, time, traceback
import requests
import facebook

STATE = pathlib.Path(os.environ.get("CWX_STATE", "/var/lib/cwx"))
OUT = os.environ.get("SOCIAL_OUT")                        # write to this folder instead of R2 (tests)
ONCE = os.environ.get("SOCIAL_ONCE") == "1"
PREFIX = os.environ.get("CWX_PREFIX", "") + "social/"
BUCKET = os.environ.get("R2_BUCKET", "wyattsweather")
YT_CHANNEL = "UCZEMFHjVHOe25Yrnn6oNW6A"
HEAD = {"User-Agent": "Mozilla/5.0", "Accept": "text/html", "Accept-Language": "en-US,en;q=0.9"}
NO_COOKIES = {"SOCS": "CAI"}                             # the map server is in Europe, where YouTube asks about cookies first: this answers "reject all"
EVERY, FB_EVERY, FEED_EVERY, PAST_EVERY = 60, 600, 300, 600   # seconds between: account numbers, Facebook's (asked every minute, it began answering with its sign-in page on Dec 29), YouTube's video list, history points
KEY_EVERY = 600                                           # looking for a new Facebook key
SLOWEST = 900                                             # a site that keeps failing is asked this often
DAY = 86400

# Follower counts written down by hand before this started (UTC)
BEFORE = {"fb": [("2026-12-23T02:00", 1113), ("2026-12-24T06:35", 1156), ("2026-12-25T19:02", 1203)],
          "yt": [("2026-12-22T09:00", 28), ("2026-12-23T02:00", 32), ("2026-12-24T06:35", 53), ("2026-12-25T19:02", 81), ("2026-12-27T17:52", 149)],
          "tt": [("2026-12-22T09:00", 8), ("2026-12-23T02:00", 11), ("2026-12-24T06:35", 20), ("2026-12-25T19:02", 25)]}


def log(*a): print(dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S"), "social:", *a, flush=True)
def stamp(s): return int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).timestamp()) if len(s) == 16 else int(dt.datetime.fromisoformat(s).timestamp())


# ------------------------------------------------------------------ reading the pages
def num(s):
    """'67,993' -> 67993, '25K' -> 25000, '1.2M' -> 1200000"""
    m = re.fullmatch(r"([\d.,]+)\s*([KMB]?)", s.strip(), re.I)
    if not m: raise ValueError(f"not a number: {s[:20]!r}")
    return round(float(m[1].replace(",", "")) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m[2].upper()])

def find(pattern, text):
    m = re.search(pattern, text, re.S)
    if not m: raise ValueError("the page has changed or was refused")
    return m[1]

def walk(o, key):
    """Every value stored under `key`, anywhere inside."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key: yield v
            yield from walk(v, key)
    elif isinstance(o, list):
        for v in o: yield from walk(v, key)

def title(s, n=110):
    s = re.sub(r"\s*#\w+", "", html.unescape(s or "")).strip().split("\n")[0].strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0].rstrip(".,…!") + "…"

def read_youtube(t):
    return {"f": num(find(r'"subscriberCountText":"([\d.,KMB]+) subscribers?"', t)), "v": num(find(r'"viewCountText":"([\d.,KMB]+) views?"', t)),
            "n": num(find(r'"videoCountText":"([\d.,KMB]+) videos?"', t))}

def read_feed(t):
    out = []
    for e in t.split("<entry>")[1:]:
        out.append({"id": find(r"<yt:videoId>([\w-]+)<", e), "t": title(find(r"<title>(.*?)</title>", e)), "u": find(r'<link rel="alternate" href="(https://www\.youtube\.com/[^"]+)"', e),
                    "at": stamp(find(r"<published>([^<]+)<", e)), "v": int(find(r'<media:statistics views="(\d+)"', e))})
    if not out: raise ValueError("no videos in the feed")
    return out

def read_facebook(t):
    vids = []
    for s in re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', t, re.S):
        if "play_count_reduced" not in s: continue
        for reel in walk(json.loads(s), "profile_reel_node"):
            n = reel["node"]; c = n["short_form_video_context"]
            words = next((m["text"] for m in walk(reel, "message") if isinstance(m, dict) and m.get("text")), "")
            vids.append({"id": c["video"]["id"], "t": title(words), "u": f'https://www.facebook.com/reel/{int(c["video"]["id"])}', "at": n["creation_time"], "v": num(c["play_count_reduced"])})
    r = {"f": num(find(r"([\d.,]+[KMB]?) followers", t))}
    if vids: r.update(v=sum(x["v"] for x in vids), vids=vids)
    return r

def read_tiktok(t):
    d = json.loads(find(r'<script id="__FRONTITY[^>]*>(.*?)</script>', t))
    u = next(walk(d, "userInfo")); vids = []
    for x in next(walk(d, "videoList"), []):
        if x.get("privateItem"): continue
        # the first half of a TikTok video's id is the time it was made
        vids.append({"id": x["id"], "t": title(x.get("desc")), "u": f'https://www.tiktok.com/@communicatewx/video/{int(x["id"])}', "at": int(x["id"]) >> 32, "v": x["playCount"]})
    r = {"f": u["followerCount"], "l": u["heartCount"]}
    if vids: r.update(v=sum(x["v"] for x in vids), vids=vids)
    return r

SITES = {  # name: (address, reader, seconds between reads)
    "yt": ("https://www.youtube.com/@CommunicateWeather/about?hl=en&gl=US", read_youtube, EVERY),
    "ytv": (f"https://www.youtube.com/feeds/videos.xml?channel_id={YT_CHANNEL}", lambda t: {"vids": read_feed(t)}, FEED_EVERY),
    "fb": ("https://www.facebook.com/CommunicateWeather/reels/", read_facebook, FB_EVERY),
    "tt": ("https://www.tiktok.com/embed/@communicatewx", read_tiktok, EVERY)}


# ------------------------------------------------------------------ what is kept
def thin(pts, now):
    """History points: all of them for 3 days, one an hour for 60 days, then one a day."""
    out, last = [], None
    for p in pts:
        age = now - p[0]; slot = p[0] if age < 3 * DAY else (p[0] // 3600, "h") if age < 60 * DAY else (p[0] // DAY, "d")
        if slot != last: out.append(p)
        last = slot
    return out

def gain(v, now):
    """Views a video got in the last day: all of them if it's younger than that, None until it has been watched for a day."""
    old = [p for p in v["pts"] if now - DAY - 7200 <= p[0] <= now - DAY]
    return v["v"] - old[-1][1] if old else v["v"] if now - v["at"] <= DAY + 3600 else None      # the hour: a new video's first count comes a while after it is posted

def fresh():
    return {"now": {}, "past": {k: [[stamp(t), f, None] for t, f in v] for k, v in BEFORE.items()}, "vids": {}}

def take(S, name, r, now):
    """Put one site's new numbers into the state."""
    site = name[:2]; got = r.pop("vids", [])
    for x in got:
        k = f'{site}:{x["id"]}'; v = S["vids"].setdefault(k, {"pts": []})
        v.update(s=site, t=x["t"] or v.get("t", ""), u=x["u"], at=x["at"], v=x["v"], seen=now)
        if not v["pts"] or now - v["pts"][-1][0] >= (590 if now - x["at"] < DAY else 1790): v["pts"].append([now, x["v"]])
        v["pts"] = [p for p in v["pts"] if p[0] > now - 2 * DAY]
    if got and "v" in r: r["v"] += dropped(S, site, {f'{site}:{x["id"]}' for x in got})
    if r: S["now"][site] = {**S["now"].get(site, {}), **r, "at": now}

def dropped(S, site, shown):
    """The views of videos that were pushed off the site's list of ten by newer ones, at their last count."""
    off = S.setdefault("off", {}); oldest = min(S["vids"][k]["at"] for k in shown)
    for k, v in S["vids"].items():
        if v["s"] != site: continue
        gone = k not in shown and v["at"] < oldest       # a newer one that's missing was deleted, so it isn't counted
        new = v["v"] if gone else 0; off[site] = off.get(site, 0) + new - v.get("off", 0); v["off"] = new
    return off.get(site, 0)

def mend(S):
    """Once: puts the videos that had already dropped off the lists back into the totals written before Dec 30."""
    if S.get("whole") == 2: return
    for site in ("fb", "tt") if not S.get("whole") else ():
        vids = [v for v in S["vids"].values() if v["s"] == site]; last = max((v["seen"] for v in vids), default=0)
        gone = [v for v in vids if v["seen"] < last]; add = lambda t: sum(v["v"] for v in gone if v["seen"] < t)
        for p in S["past"].get(site, []):
            if p[2] is not None: p[2] += add(p[0])
        x = S["now"].get(site)
        if x and "v" in x: x["v"] += add(x["at"])
    for site in ("fb", "tt"):                             # TikTok's list grew back for a while, so a video that came back left a hole in the history
        add, last = 0, 0
        for p in S["past"].get(site, []):
            if p[2] is None: continue
            if last and p[2] + add < last * .9: add = last - p[2]
            elif add and p[2] >= last * .99: add = 0
            p[2] += add; last = p[2]
    S["whole"] = 2

def page(S, now):
    vids = sorted((v for v in S["vids"].values() if now - v["seen"] < 3 * DAY), key=lambda v: -v["at"])
    newest = {}                                           # each site's newest video (on YouTube the newest Short) also gets its views so far, for growth.html
    for v in vids:
        if "watch?v=" not in v["u"]: newest.setdefault(v["s"], {"u": v["u"], "pts": v["pts"] + ([[v["seen"], v["v"]]] if v["seen"] > v["pts"][-1][0] else [])})
    return {"at": now, "sites": S["now"], "newest": newest,
            "vids": [{"s": v["s"], "t": v["t"], "u": v["u"], "at": v["at"], "v": v["v"], "d": gain(v, now)} for v in vids]}


# ------------------------------------------------------------------ storage
_s3 = None
def r2():
    global _s3
    if _s3 is None:
        import boto3
        from botocore.config import Config
        _s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"], aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                           region_name="auto", config=Config(connect_timeout=10, read_timeout=30, retries={"max_attempts": 2}))
    return _s3

def put(name, obj):
    body = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode()
    if OUT: (pathlib.Path(OUT) / name).write_bytes(body); return
    r2().put_object(Bucket=BUCKET, Key=PREFIX + name, Body=body, ContentType="application/json", CacheControl="no-store")

def made(): return [pathlib.Path(m.__file__).stat().st_mtime for m in (sys.modules[__name__], facebook)]

def main():
    folder = pathlib.Path(OUT) if OUT else STATE; folder.mkdir(parents=True, exist_ok=True); keep = folder / "social-state.json"
    try: S = json.loads(keep.read_text())
    except FileNotFoundError: S = fresh()
    mend(S)
    mine = made()
    due = {k: 0 for k in SITES}; fails = dict.fromkeys(SITES, 0); web = requests.Session(); web.headers.update(HEAD); web.cookies.update(NO_COOKIES); last_past = 0; key, last_key, no_key = None, 0, 0
    while True:
        t0 = time.time()
        if made() != mine: log("updated, starting again"); return
        if not OUT and t0 - last_key >= KEY_EVERY:                 # a new Facebook key may be waiting
            last_key = t0
            try:
                new = facebook.fetch(STATE, r2())
                if new != key: key = new; due["fb"] = fails["fb"] = 0; log("fb: the Page's own key is in use")
            except Exception as e: log("fb: looking for the key failed:", type(e).__name__)
        for name, (url, reader, every) in SITES.items():
            if t0 < due[name] - 5: continue
            r = None
            try:
                if name == "fb" and key:
                    try: take(S, name, facebook.read(key, title), int(time.time())); fails[name] = no_key = 0; due[name] = t0 + EVERY; continue
                    except facebook.Refused as e:                  # the public page is the fallback, and the key is tried again next time
                        no_key += 1
                        if no_key == 1 or no_key % 24 == 0: log("fb: the key failed", no_key, "times:", str(e)[:120])
                        if no_key == 1: due[name] = t0 + EVERY; continue        # often just a hiccup, so once more first
                r = web.get(url, timeout=20); r.raise_for_status(); r.encoding = "utf-8"
                take(S, name, reader(r.text), int(time.time())); fails[name] = 0; due[name] = t0 + every
            except Exception as e:
                fails[name] += 1; due[name] = t0 + min(SLOWEST, every * 2 ** fails[name])
                if fails[name] in (1, 5) or fails[name] % 24 == 0: log(name, "failed", fails[name], "times:", type(e).__name__, str(e)[:80], f"[{r.status_code} {r.url.split('?')[0][:60]}]" if r is not None else "")
        try:
            now = int(time.time())
            if now - last_past >= PAST_EVERY - 5:
                for k, x in S["now"].items():
                    P = S["past"].setdefault(k, [])
                    if not P or x["at"] > P[-1][0]: P.append([x["at"], x["f"], x.get("v")] + ([x["l"]] if "l" in x else []))
                    S["past"][k] = thin(P, now)
                S["vids"] = {k: v for k, v in S["vids"].items() if now - v["seen"] < 30 * DAY}
                put("past.json", S["past"]); last_past = now
            put("now.json", page(S, now))
            tmp = keep.with_suffix(".new"); tmp.write_text(json.dumps(S)); tmp.replace(keep)
        except Exception: log("saving failed"); traceback.print_exc()
        if ONCE: return
        time.sleep(max(5, EVERY - (time.time() - t0)))


if __name__ == "__main__": main()
