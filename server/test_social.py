"""python server/test_social.py   Checks server/social.py without the internet."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import social as s
D, H = s.DAY, 3600
NOW = 1798402471

assert [s.num(x) for x in ("67,993", "25K", "1.2M", "0")] == [67993, 25000, 1200000, 0]
for bad in ("", "a lot", "12 views"):
    try: s.num(bad); raise SystemExit(f"accepted {bad!r}")
    except ValueError: pass
assert s.title("Rain &amp; snow #shorts #weather\nmore") == "Rain & snow"

assert s.read_youtube('"subscriberCountText":"1 subscriber","viewCountText":"67,993 views","videoCountText":"24 videos"') == {"f": 1, "v": 67993, "n": 24}
reel = {"profile_reel_node": {"node": {"creation_time": 5, "short_form_video_context": {"video": {"id": "77"}, "play_count_reduced": "1.3K"}, "x": {"message": {"text": "Hi #a"}}}}}
got = s.read_facebook(f'<meta content="2,446 followers"><script type="application/json" x>{json.dumps([reel])}</script>')
assert got["f"] == 2446 and got["v"] == 1300 and got["vids"][0]["t"] == "Hi" and got["vids"][0]["u"].endswith("/reel/77"), got
tt = {"a": {"userInfo": {"followerCount": 9, "heartCount": 3}, "videoList": [{"id": str(100 << 32), "desc": "x", "playCount": 4, "privateItem": False}, {"id": "1", "playCount": 9, "privateItem": True}]}}
got = s.read_tiktok(f'<script id="__FRONTITY_CONNECT_STATE__" type="application/json">{json.dumps(tt)}</script>')
assert (got["f"], got["v"], got["vids"][0]["at"]) == (9, 4, 100), got
for f in (s.read_youtube, s.read_facebook, s.read_tiktok, s.read_feed):       # a sign-in or "try later" page must never become a 0
    try: f("<html>Log in</html>"); raise SystemExit(f"{f.__name__} accepted a sign-in page")
    except (ValueError, StopIteration): pass

V = {"at": NOW - D - 600, "v": 50, "pts": [[NOW - D + 60, 3]]}
assert s.gain(V, NOW) == 50 and s.gain({**V, "at": NOW - 2 * D}, NOW) is None
S = s.fresh(); old = {"id": "1", "t": "old", "u": "u", "at": NOW - 5 * D, "v": 100}
s.take(S, "yt", {"f": 5, "v": 9, "n": 1}, NOW); s.take(S, "ytv", {"vids": [dict(old), {**old, "id": "2", "at": NOW - H, "v": 7}]}, NOW)
d = {v["t"] + str(v["v"]): v["d"] for v in s.page(S, NOW)["vids"]}
assert d == {"old100": None, "old7": 7}, d                                    # a day hasn't been watched yet, and a new video
s.take(S, "ytv", {"vids": [{**old, "v": 160}]}, NOW + D + 60)
assert [v["d"] for v in s.page(S, NOW + D + 60)["vids"] if v["v"] == 160] == [60]
assert S["now"]["yt"]["f"] == 5 and S["now"]["yt"]["at"] == NOW               # the video list alone doesn't make the followers look newer

new = s.page(S, NOW + D + 60)["newest"]["yt"]
assert new["u"] == "u" and new["pts"][-1] == [NOW, 7], new

# a video that newer ones push off the list stays in the total; a deleted one doesn't
S = s.fresh(); x = lambda i, v: {"id": str(i), "t": "a", "u": "u", "at": NOW + i, "v": v}
def total(t, *vids): s.take(S, "fb", {"f": 1, "v": sum(q["v"] for q in vids), "vids": list(vids)}, t); return S["now"]["fb"]["v"]
assert [total(NOW, x(1, 900), x(2, 10)), total(NOW + 60, x(2, 11), x(3, 5)), total(NOW + 120, x(2, 12), x(3, 6)), total(NOW + 180, x(2, 12), x(4, 1)), total(NOW + 240, x(1, 950), x(2, 12))] == [910, 916, 918, 913, 962]
M = {"past": {"fb": [[10, 1, 900], [20, 1, 950], [30, 1, 60]], "tt": []}, "now": {"fb": {"v": 70, "at": 40}}, "vids": {"a": {"s": "fb", "v": 900, "seen": 20}, "b": {"s": "fb", "v": 70, "seen": 40}}}
s.mend(M); s.mend(M); assert M["whole"] == 2 and [p[2] for p in M["past"]["fb"]] == [900, 950, 960] and M["now"]["fb"]["v"] == 970, M
H1 = {"whole": 1, "past": {"tt": [[1, 1, 390], [2, 1, 395], [3, 1, 129], [4, 1, 131], [5, 1, 400], [6, 1, 401]]}, "now": {}, "vids": {}}
s.mend(H1); assert [p[2] for p in H1["past"]["tt"]] == [390, 395, 395, 397, 400, 401], H1

P = [[t, 1, None] for t in range(NOW - 100 * D, NOW, 600)]; T = s.thin(P, NOW)
assert T[-1] == P[-1] and T[0] == P[0] and 1700 < len(T) < 2000, len(T); assert s.thin(T, NOW) == T
# Facebook's own API
import facebook as fb
A = {"9": {"followers_count": 5}, "9/video_reels": {"data": [{"id": "77", "description": "Hi #a", "created_time": "2026-12-29T19:00:00+0000", "views": 1234}, {"id": "78", "published": False}]},
     "me/accounts": {"data": [{"id": "9", "name": "Communicate Weather", "access_token": "PAGEKEY"}, {"id": "8", "name": "Other", "access_token": "x"}]}, "debug_token": {"data": {"expires_at": 0}}}
real, fb.ask = fb.ask, lambda path, key, **q: A[path]
got = fb.read({"id": "9", "token": "k"}, s.title)
assert got == {"f": 5, "v": 1234, "vids": [{"id": "77", "t": "Hi", "u": "https://www.facebook.com/reel/77", "v": 1234, "at": 1798570800}]}, got
assert fb.page_key("t") == {"id": "9", "token": "PAGEKEY"}
A["9"].update(id="9", name="CommunicateWeather", access_token="PAGEKEY")       # a Page in a business portfolio is missing from the list
A["debug_token"]["data"]["granular_scopes"] = [{"scope": "pages_show_list", "target_ids": ["9"]}]
listed = A["me/accounts"]["data"]; A["me/accounts"]["data"] = []
assert fb.page_key("t") == {"id": "9", "token": "PAGEKEY"}
A["me/accounts"]["data"] = listed
A["debug_token"]["data"]["expires_at"] = NOW                                  # a key that would run out is turned down
try: fb.page_key("t"); raise SystemExit("accepted a key that runs out")
except fb.Refused as e: assert "extended" in str(e)
fb.ask = real
class R:                                                                      # an error never carries the key
    status_code = 400
    def json(self): return {"error": {"code": 190, "type": "OAuthException", "message": "Malformed access token SECRETKEY"}}
fb.requests.get = lambda *a, **k: R()
try: fb.ask("me/accounts", "SECRETKEY"); raise SystemExit("no error")
except fb.Refused as e: assert "190" in str(e) and "SECRETKEY" not in str(e), e

try: import cryptography
except ImportError: cryptography = None; print("(no cryptography here: the sealed key isn't checked)")
if cryptography:
    import io, tempfile, alerts_key as K
    class Box(dict):
        def put_object(self, Bucket, Key, Body, **k): self[Key] = Body
        def get_object(self, Bucket, Key): return {"Body": io.BytesIO(self[Key])}
        def delete_object(self, Bucket, Key): del self[Key]
        def list_objects_v2(self, Bucket, Prefix): return {"Contents": [1]} if Prefix in self else {}
    with tempfile.TemporaryDirectory() as d:
        b = Box(); assert fb.fetch(d, b) is None
        b[fb.SEALED] = K.seal(b[fb.PUB], b'{"id":"9","token":"k"}')
        assert fb.fetch(d, b) == {"id": "9", "token": "k"} == fb.fetch(d, b) and fb.SEALED not in b and (pathlib.Path(d) / "facebook.json").stat().st_mode & 0o77 == 0
print("social: all good")
